# ==============================================================================
# Autor: Gabriel Menge
# Núcleo sem interface do AjaSchedule: comunicação com a AJA KUMO e regras de
# disparo dos agendamentos. Fica separado do Tkinter para poder ser testado
# sem a matriz conectada (ver tools/simulador_kumo.py e tests/).
# ==============================================================================

import json
import re
import time
import unicodedata
from dataclasses import dataclass
from datetime import datetime

import requests

# Janela (em segundos) após o horário agendado em que o disparo ainda é aceito.
# Evita perder um agendamento se o loop atrasar (PC carregado, UI travada etc.).
TOLERANCIA_DISPARO_S = 60

# Código canônico salvo no agendamentos.json -> índice de datetime.weekday()
CODIGOS_DIAS = ["seg", "ter", "qua", "qui", "sex", "sab", "dom"]

# Prefixo (3 letras, sem acento, minúsculo) -> índice 0..6 (segunda..domingo)
_PREFIXOS_DIAS = {
    # pt_BR
    "seg": 0, "ter": 1, "qua": 2, "qui": 3, "sex": 4, "sab": 5, "dom": 6,
    # en_US
    "mon": 0, "tue": 1, "wed": 2, "thu": 3, "fri": 4, "sat": 5, "sun": 6,
    # es_ES
    "lun": 0, "mar": 1, "mie": 2, "jue": 3, "vie": 4,
}


def _sem_acento(texto):
    return "".join(
        c for c in unicodedata.normalize("NFKD", texto) if not unicodedata.combining(c)
    )


def normalizar_dia(valor):
    """Converte 'seg', 'Segunda-feira', 'Monday', 'mié', 3... no índice 0..6."""
    if isinstance(valor, int):
        return valor if 0 <= valor <= 6 else None
    texto = _sem_acento(str(valor)).strip().lower()
    if not texto:
        return None
    return _PREFIXOS_DIAS.get(texto[:3])


def normalizar_dias(lista):
    """Converte uma lista de dias (qualquer formato/idioma) em um conjunto de índices."""
    indices = set()
    for d in lista or []:
        idx = normalizar_dia(d)
        if idx is not None:
            indices.add(idx)
    return indices


def normalizar_data(valor):
    """Aceita 'AAAA-MM-DD', 'DD/MM/AAAA' ou 'DD-MM-AAAA'; devolve 'AAAA-MM-DD' ou None."""
    texto = str(valor or "").strip()
    for formato in ("%Y-%m-%d", "%d/%m/%Y", "%d-%m-%Y", "%d.%m.%Y"):
        try:
            return datetime.strptime(texto, formato).strftime("%Y-%m-%d")
        except ValueError:
            continue
    return None


def _horario_alvo(horario, agora):
    partes = [int(p) for p in re.findall(r"\d+", str(horario))]
    if len(partes) < 2:
        return None
    h, m = partes[0], partes[1]
    s = partes[2] if len(partes) > 2 else 0
    try:
        return agora.replace(hour=h, minute=m, second=s, microsecond=0)
    except ValueError:
        return None


def agendamento_deve_executar(item, agora=None, tolerancia_s=TOLERANCIA_DISPARO_S):
    """
    Decide se um agendamento deve disparar agora.

    Regras:
      - nunca dispara duas vezes no mesmo dia;
      - dispara se 'agora' estiver entre o horário agendado e horário + tolerância;
      - recorrente: o dia da semana atual precisa estar em 'dias_lista';
      - único: 'data_unica' precisa ser hoje.
    """
    agora = agora or datetime.now()
    hoje = agora.strftime("%Y-%m-%d")

    if item.get("ultimo_dia_executado", "") == hoje:
        return False

    alvo = _horario_alvo(item.get("horario", ""), agora)
    if alvo is None:
        return False

    atraso = (agora - alvo).total_seconds()
    if not (0 <= atraso < tolerancia_s):
        return False

    if item.get("tipo", "recorrente") in ("unico", "unica"):
        return normalizar_data(item.get("data_unica", "")) == hoje

    return agora.weekday() in normalizar_dias(item.get("dias_lista", []))


# ------------------------------------------------------------------------------
# Comunicação HTTP com a AJA KUMO
# ------------------------------------------------------------------------------

@dataclass
class ResultadoComutacao:
    sucesso: bool
    destino: int
    origem: int
    origem_anterior: int = None
    origem_confirmada: int = None
    status_http: int = None
    erro: str = ""
    tentativas: int = 0
    falha_conexao: bool = False


def _extrair_valor(texto):
    """Lê o campo 'value' da resposta da KUMO (JSON, com ou sem aspas no número)."""
    try:
        dados = json.loads(texto)
        if isinstance(dados, dict) and "value" in dados:
            return int(str(dados["value"]).strip())
    except (ValueError, TypeError):
        pass
    match = re.search(r'"value"\s*:\s*"?(\d+)"?', texto or "")
    return int(match.group(1)) if match else None


class KumoClient:
    """
    Cliente da API HTTP da AJA KUMO:
        GET http://<ip>/config?action=get&configid=0&paramid=eParamID_XPT_Destination<N>_Status
        GET http://<ip>/config?action=set&configid=0&paramid=eParamID_XPT_Destination<N>_Status&value=<origem>
    O 'ip' pode conter porta (ex.: '127.0.0.1:8080'), útil para o simulador.
    """

    def __init__(self, ip, timeout=2.5, session=None, espera_entre_tentativas=1.0):
        self.ip = str(ip).strip()
        self.timeout = timeout
        self.http = session or requests
        self.espera_entre_tentativas = espera_entre_tentativas

    @property
    def url(self):
        return f"http://{self.ip}/config"

    @property
    def headers(self):
        return {
            "Accept": "*/*",
            "Referer": f"http://{self.ip}/index.tmpl",
            "User-Agent": "Mozilla/5.0",
            "X-Requested-With": "XMLHttpRequest",
        }

    @staticmethod
    def param_destino(destino):
        return f"eParamID_XPT_Destination{int(destino)}_Status"

    def _get(self, params):
        return self.http.get(
            self.url,
            params=params,
            headers=self.headers,
            cookies={"session": "invalid"},
            timeout=self.timeout,
        )

    def testar_conexao(self):
        """Retorna o status HTTP da leitura do nome do sistema (levanta exceção se offline)."""
        res = self._get({"action": "get", "configid": "0", "paramid": "eParamID_SysName"})
        return res.status_code

    def ler_origem(self, destino):
        """Origem atualmente roteada para o destino, ou None se não foi possível ler."""
        try:
            res = self._get(
                {"action": "get", "configid": "0", "paramid": self.param_destino(destino)}
            )
        except requests.exceptions.RequestException:
            return None
        if res.status_code != 200:
            return None
        return _extrair_valor(res.text)

    def comutar(self, destino, origem, tentativas=3, verificar=True):
        """
        Envia a comutação e (opcionalmente) confirma lendo o estado de volta.
        Tenta novamente em caso de erro de rede, HTTP != 200 ou leitura divergente.
        """
        destino, origem = int(destino), int(origem)
        resultado = ResultadoComutacao(sucesso=False, destino=destino, origem=origem)
        resultado.origem_anterior = self.ler_origem(destino)

        params_set = {
            "action": "set",
            "configid": "0",
            "paramid": self.param_destino(destino),
            "value": str(origem),
        }

        for tentativa in range(1, max(1, tentativas) + 1):
            resultado.tentativas = tentativa
            if tentativa > 1 and self.espera_entre_tentativas:
                time.sleep(self.espera_entre_tentativas)
            try:
                res = self._get(params_set)
            except requests.exceptions.RequestException as err:
                resultado.falha_conexao = True
                resultado.status_http = None
                resultado.erro = str(err)
                continue

            resultado.falha_conexao = False
            resultado.status_http = res.status_code
            if res.status_code != 200:
                resultado.erro = f"HTTP {res.status_code}"
                continue

            if not verificar:
                resultado.sucesso = True
                resultado.erro = ""
                return resultado

            confirmada = self.ler_origem(destino)
            resultado.origem_confirmada = confirmada
            if confirmada is None or confirmada == origem:
                # None = a matriz aceitou o comando mas não deu para reler; confia no HTTP 200
                resultado.sucesso = True
                resultado.erro = ""
                return resultado

            resultado.erro = f"leitura de confirmação retornou origem {confirmada}"

        return resultado
