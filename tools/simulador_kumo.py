# ==============================================================================
# Simulador da API HTTP da AJA KUMO 64x64 para testes sem a matriz.
#
# Uso manual:
#     python tools/simulador_kumo.py --porta 8080
# e configure o IP da matriz no AjaSchedule como 127.0.0.1:8080
#
# Emula:
#     GET /config?action=get&paramid=eParamID_SysName
#     GET /config?action=get&paramid=eParamID_XPT_Destination<N>_Status
#     GET /config?action=set&paramid=eParamID_XPT_Destination<N>_Status&value=<origem>
# ==============================================================================

import argparse
import json
import re
import threading
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

_RE_DESTINO = re.compile(r"^eParamID_XPT_Destination(\d+)_Status$")


class EstadoKumo:
    def __init__(self, tamanho=64, nome="KUMO-SIMULADA"):
        self.tamanho = tamanho
        self.nome = nome
        self.roteamento = {d: d for d in range(1, tamanho + 1)}  # padrão: 1->1, 2->2...
        self.comandos = []  # histórico de 'set' recebidos: (destino, origem, horario)
        self.ignorar_set = False  # simula matriz que responde 200 mas não comuta
        self.status_forcado = None  # simula erro HTTP (ex.: 500)
        self.lock = threading.Lock()


def _criar_handler(estado, verbose):
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, fmt, *args):
            if verbose:
                super().log_message(fmt, *args)

        def _responder(self, status, corpo):
            dados = json.dumps(corpo).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(dados)))
            self.end_headers()
            self.wfile.write(dados)

        def do_GET(self):
            url = urlparse(self.path)
            if url.path != "/config":
                return self._responder(404, {"error": "not found"})

            if estado.status_forcado:
                return self._responder(estado.status_forcado, {"error": "simulated"})

            q = {k: v[0] for k, v in parse_qs(url.query).items()}
            acao, param = q.get("action"), q.get("paramid", "")

            if param == "eParamID_SysName" and acao == "get":
                return self._responder(200, {"paramid": param, "value": estado.nome})

            m = _RE_DESTINO.match(param)
            if not m:
                return self._responder(400, {"error": f"paramid desconhecido: {param}"})

            destino = int(m.group(1))
            if not 1 <= destino <= estado.tamanho:
                return self._responder(400, {"error": f"destino fora da faixa: {destino}"})

            with estado.lock:
                if acao == "get":
                    valor = estado.roteamento[destino]
                    return self._responder(200, {"paramid": param, "value": str(valor)})

                if acao == "set":
                    try:
                        origem = int(q.get("value", ""))
                    except ValueError:
                        return self._responder(400, {"error": "value invalido"})
                    if not 1 <= origem <= estado.tamanho:
                        return self._responder(400, {"error": f"origem fora da faixa: {origem}"})
                    estado.comandos.append((destino, origem, datetime.now()))
                    if not estado.ignorar_set:
                        estado.roteamento[destino] = origem
                    if verbose:
                        print(f"[SIMULADOR] SET Destino {destino:02d} <- Origem {origem:02d}")
                    return self._responder(200, {"paramid": param, "value": str(origem)})

            return self._responder(400, {"error": f"action desconhecida: {acao}"})

    return Handler


class SimuladorKumo:
    """Servidor HTTP em thread; use como context manager nos testes."""

    def __init__(self, host="127.0.0.1", porta=0, verbose=False):
        self.estado = EstadoKumo()
        self.servidor = ThreadingHTTPServer((host, porta), _criar_handler(self.estado, verbose))
        self.thread = threading.Thread(target=self.servidor.serve_forever, daemon=True)

    @property
    def endereco(self):
        host, porta = self.servidor.server_address[:2]
        return f"{host}:{porta}"

    def iniciar(self):
        self.thread.start()
        return self

    def parar(self):
        self.servidor.shutdown()
        self.servidor.server_close()

    def __enter__(self):
        return self.iniciar()

    def __exit__(self, *exc):
        self.parar()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Simulador da AJA KUMO para testes")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--porta", type=int, default=8080)
    args = parser.parse_args()

    sim = SimuladorKumo(args.host, args.porta, verbose=True)
    print(f"Simulador KUMO ouvindo em http://{sim.endereco}/config")
    print(f"No AjaSchedule, configure o IP da matriz como: {sim.endereco}")
    try:
        sim.servidor.serve_forever()
    except KeyboardInterrupt:
        print("\nEncerrado.")
