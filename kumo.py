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


def evento_unico_expirado(data_unica, horario, agora=None, tolerancia_s=TOLERANCIA_DISPARO_S):
    """
    True se um evento único com esta data/horário já não pode mais disparar
    (data no passado, ou hoje mas depois da janela de tolerância).
    """
    agora = agora or datetime.now()
    data = normalizar_data(data_unica)
    if not data:
        return True
    dia = datetime.strptime(data, "%Y-%m-%d")
    alvo = _horario_alvo(horario, dia)
    if alvo is None:
        return True
    return (agora - alvo).total_seconds() >= tolerancia_s


def _dias_do_agendamento(item):
    """Dias da semana (0..6) e data (se for único) em que o agendamento roda."""
    if item.get("tipo", "recorrente") in ("unico", "unica"):
        data = normalizar_data(item.get("data_unica", ""))
        if not data:
            return set(), None
        return {datetime.strptime(data, "%Y-%m-%d").weekday()}, data
    return normalizar_dias(item.get("dias_lista", [])), None


def _hora_minuto(horario):
    partes = [int(p) for p in re.findall(r"\d+", str(horario))]
    return tuple(partes[:2]) if len(partes) >= 2 else None


def agendamentos_conflitantes(novo, existentes, ignorar_uuid=None):
    """
    Agendamentos já cadastrados que comutam o mesmo destino no mesmo horário
    (HH:MM) em pelo menos um dia em comum com 'novo'.
    """
    hm = _hora_minuto(novo.get("horario"))
    dias_novo, data_novo = _dias_do_agendamento(novo)
    if hm is None or not dias_novo:
        return []

    conflitos = []
    for item in existentes:
        if ignorar_uuid and item.get("uuid") == ignorar_uuid:
            continue
        if int(item.get("destino_num", 0)) != int(novo.get("destino_num", -1)):
            continue
        if _hora_minuto(item.get("horario")) != hm:
            continue
        dias_item, data_item = _dias_do_agendamento(item)
        if data_novo and data_item:
            coincide = data_novo == data_item
        else:
            coincide = bool(dias_novo & dias_item)
        if coincide:
            conflitos.append(item)
    return conflitos


# ------------------------------------------------------------------------------
# Endereço da matriz
# ------------------------------------------------------------------------------

_RE_IPV4 = re.compile(r"^(25[0-5]|2[0-4]\d|1\d\d|[1-9]?\d)(\.(25[0-5]|2[0-4]\d|1\d\d|[1-9]?\d)){3}$")
_RE_ROTULO_HOST = re.compile(r"^(?!-)[A-Za-z0-9-]{1,63}(?<!-)$")


def validar_endereco(valor):
    """
    Valida o endereço da matriz: IPv4 ou nome de host, com porta opcional
    (ex.: '192.168.0.2', 'kumo.local', '127.0.0.1:8080'). Aceita e remove
    'http://' e '/' no final, comuns ao colar do navegador.
    Devolve o endereço normalizado ou None se for inválido.
    """
    texto = str(valor or "").strip()
    texto = re.sub(r"^https?://", "", texto, flags=re.IGNORECASE).rstrip("/")
    if not texto or "/" in texto:
        return None

    host, sep, porta = texto.rpartition(":")
    if not sep:
        host, porta = texto, ""
    elif not porta.isdigit() or not 1 <= int(porta) <= 65535:
        return None

    if re.fullmatch(r"[\d.]+", host):
        if not _RE_IPV4.match(host):
            return None
    elif len(host) > 253 or not all(_RE_ROTULO_HOST.match(r) for r in host.split(".")):
        return None

    return f"{host}:{int(porta)}" if porta else host


# ------------------------------------------------------------------------------
# Comunicação HTTP com a AJA KUMO
# ------------------------------------------------------------------------------

class ErroAutenticacao(Exception):
    """A matriz exige login e ele não foi possível (diferente de falha de rede)."""

    SENHA_NECESSARIA = "senha_necessaria"  # matriz pede senha e nenhuma foi configurada
    SENHA_RECUSADA = "senha_recusada"  # a senha configurada não foi aceita

    def __init__(self, motivo, detalhe=""):
        super().__init__(f"{motivo}: {detalhe}" if detalhe else motivo)
        self.motivo = motivo
        self.detalhe = detalhe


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
    falha_autenticacao: bool = False
    motivo_autenticacao: str = ""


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


def resposta_exige_login(res):
    """
    A KUMO com autenticação ligada recusa pedidos sem sessão. O formato exato
    não é documentado pela AJA, então aceita os três comportamentos possíveis:
    HTTP 401, redirecionamento (para a tela de login) ou a página HTML de login
    com HTTP 200. Sem este último caso, um "200" da página de login seria
    tomado como comutação bem-sucedida.
    """
    status = res.status_code
    if status == 401 or 300 <= status < 400:
        return True
    if status == 200:
        corpo = (getattr(res, "text", "") or "").lstrip()[:4000].lower()
        return corpo.startswith("<") and ("login" in corpo or "password" in corpo)
    return False


class KumoClient:
    """
    Cliente da API HTTP da AJA KUMO:
        GET http://<ip>/config?action=get&configid=0&paramid=eParamID_XPT_Destination<N>_Status
        GET http://<ip>/config?action=set&configid=0&paramid=eParamID_XPT_Destination<N>_Status&value=<origem>
    O 'ip' pode conter porta (ex.: '127.0.0.1:8080'), útil para o simulador.

    Autenticação (opcional na KUMO, desligada de fábrica): quando a matriz
    recusa um pedido por falta de login e há senha configurada, faz
        POST http://<ip>/authenticator/login   password_provided=<senha>
    (resposta JSON {"login": "success"}) e repete o pedido com o cookie de
    sessão recebido. Formato conforme o módulo Bitfocus Companion para KUMO.
    """

    def __init__(self, ip, senha=None, timeout=2.5, session=None, espera_entre_tentativas=1.0):
        self.ip = str(ip).strip()
        self.senha = senha or None
        self.timeout = timeout
        self.http = session or requests.Session()  # guarda o cookie de sessão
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

    def login(self):
        """Faz login na matriz. Levanta ErroAutenticacao se a senha for recusada."""
        if not self.senha:
            raise ErroAutenticacao(ErroAutenticacao.SENHA_NECESSARIA)
        res = self.http.post(
            f"http://{self.ip}/authenticator/login",
            data={"password_provided": self.senha},
            headers=self.headers,
            timeout=self.timeout,
            allow_redirects=False,
        )
        resposta = ""
        try:
            dados = json.loads(res.text)
            if isinstance(dados, dict):
                resposta = str(dados.get("login", "")).strip().lower()
        except (ValueError, TypeError):
            pass
        if res.status_code != 200 or resposta != "success":
            raise ErroAutenticacao(
                ErroAutenticacao.SENHA_RECUSADA,
                f"HTTP {res.status_code}, login={resposta or '?'}",
            )

    def _requisitar(self, params):
        return self.http.get(
            self.url,
            params=params,
            headers=self.headers,
            timeout=self.timeout,
            allow_redirects=False,  # um redirecionamento aqui é a tela de login
        )

    def _precisa_login(self, res):
        if resposta_exige_login(res):
            return True
        if res.status_code == 403:
            # 403 também é a resposta a um destino bloqueado (lock). Se uma
            # leitura simples também é recusada, o problema é autenticação.
            sonda = self._requisitar({"action": "get", "configid": "0", "paramid": "eParamID_SysName"})
            return sonda.status_code in (401, 403) or resposta_exige_login(sonda)
        return False

    def _get(self, params):
        res = self._requisitar(params)
        if not self._precisa_login(res):
            return res
        # Sem sessão (primeiro pedido ou sessão expirada): login e nova tentativa
        self.login()
        res = self._requisitar(params)
        if resposta_exige_login(res) or (res.status_code == 403 and self._precisa_login(res)):
            raise ErroAutenticacao(
                ErroAutenticacao.SENHA_RECUSADA, "login aceito, mas a sessão foi recusada"
            )
        return res

    def testar_conexao(self):
        """
        Status HTTP da leitura do nome do sistema. Levanta
        requests.exceptions.RequestException (rede) ou ErroAutenticacao (senha).
        """
        res = self._get({"action": "get", "configid": "0", "paramid": "eParamID_SysName"})
        return res.status_code

    def ler_origem(self, destino):
        """
        Origem atualmente roteada para o destino, ou None se não foi possível
        ler (rede/HTTP). Falha de autenticação levanta ErroAutenticacao.
        """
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
        Falha de autenticação encerra na hora (repetir não adianta).
        """
        destino, origem = int(destino), int(origem)
        resultado = ResultadoComutacao(sucesso=False, destino=destino, origem=origem)
        try:
            return self._comutar(resultado, tentativas, verificar)
        except ErroAutenticacao as err:
            resultado.sucesso = False
            resultado.falha_conexao = False
            resultado.falha_autenticacao = True
            resultado.motivo_autenticacao = err.motivo
            resultado.erro = str(err)
            return resultado
        except requests.exceptions.RequestException as err:  # rede caiu durante o login
            resultado.sucesso = False
            resultado.falha_conexao = True
            resultado.erro = str(err)
            return resultado

    def _comutar(self, resultado, tentativas, verificar):
        destino, origem = resultado.destino, resultado.origem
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


def diagnosticar_conexao(ip, senha=None, timeout=3.0):
    """
    Testa a matriz e classifica o resultado para o log e para a interface:
        ("ok", "") | ("senha_necessaria", d) | ("senha_recusada", d)
        | ("timeout", d) | ("sem_conexao", d) | ("http", "<status>")
    """
    try:
        status = KumoClient(ip, senha=senha, timeout=timeout).testar_conexao()
    except ErroAutenticacao as err:
        return err.motivo, err.detalhe
    except requests.exceptions.ConnectTimeout as err:
        return "timeout", str(err)
    except requests.exceptions.RequestException as err:
        return "sem_conexao", str(err)
    if status == 200:
        return "ok", ""
    return "http", str(status)
