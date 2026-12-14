from datetime import datetime

import pytest

import kumo
from kumo import KumoClient, agendamento_deve_executar, normalizar_data, normalizar_dia
from simulador_kumo import SimuladorKumo

# 2026-11-23 é uma segunda-feira
SEGUNDA_10H = datetime(2026, 11, 23, 10, 0, 0)


def recorrente(dias, horario="10:00:00", **extra):
    return {"tipo": "recorrente", "dias_lista": dias, "horario": horario, **extra}


# ---------------------------------------------------------------- dias / datas

@pytest.mark.parametrize("valor", ["seg", "Segunda-feira", "Monday", "mon", "Lunes", "SEG", 0])
def test_normaliza_segunda_em_qualquer_formato(valor):
    assert normalizar_dia(valor) == 0


@pytest.mark.parametrize("valor,esperado", [
    ("sab", 5), ("Sábado", 5), ("sáb", 5), ("Saturday", 5),
    ("ter", 1), ("Terça-feira", 1), ("Martes", 1),
    ("qua", 2), ("Miércoles", 2), ("mié", 2),
    ("dom", 6), ("Sunday", 6),
])
def test_normaliza_outros_dias(valor, esperado):
    assert normalizar_dia(valor) == esperado


def test_dia_invalido():
    assert normalizar_dia("feriado") is None
    assert normalizar_dia("") is None
    assert normalizar_dia(9) is None


@pytest.mark.parametrize("valor", ["2026-11-23", "23/11/2026", "23-11-2026", " 2026-11-23 "])
def test_normaliza_data(valor):
    assert normalizar_data(valor) == "2026-11-23"


def test_data_invalida():
    assert normalizar_data("31/02/2026") is None
    assert normalizar_data("amanhã") is None
    assert normalizar_data("") is None


# ---------------------------------------------------------------- regras de disparo

def test_regressao_dias_salvos_pelo_popup_disparam():
    """BUG original: o popup salva ['seg','ter',...] e o loop procurava 'Segunda-feira'."""
    item = recorrente(["seg", "ter", "qua", "qui", "sex", "sab", "dom"])
    assert agendamento_deve_executar(item, SEGUNDA_10H)


def test_dias_salvos_em_portugues_ou_ingles_continuam_funcionando():
    assert agendamento_deve_executar(recorrente(["Segunda-feira"]), SEGUNDA_10H)
    assert agendamento_deve_executar(recorrente(["Monday"]), SEGUNDA_10H)


def test_nao_dispara_em_outro_dia_da_semana():
    assert not agendamento_deve_executar(recorrente(["ter", "qua"]), SEGUNDA_10H)


def test_nao_dispara_sem_dias():
    assert not agendamento_deve_executar(recorrente([]), SEGUNDA_10H)


def test_dispara_mesmo_se_o_loop_atrasar_alguns_segundos():
    """Antes exigia o segundo exato (HH:MM:SS ==); um atraso de 1s perdia o agendamento."""
    atrasado = SEGUNDA_10H.replace(second=7)
    assert agendamento_deve_executar(recorrente(["seg"]), atrasado)


def test_nao_dispara_antes_do_horario():
    antes = SEGUNDA_10H.replace(hour=9, minute=59, second=59)
    assert not agendamento_deve_executar(recorrente(["seg"]), antes)


def test_nao_dispara_fora_da_tolerancia():
    tarde = SEGUNDA_10H.replace(minute=1, second=kumo.TOLERANCIA_DISPARO_S % 60 + 1)
    assert not agendamento_deve_executar(recorrente(["seg"]), tarde)


def test_nao_dispara_duas_vezes_no_mesmo_dia():
    item = recorrente(["seg"], ultimo_dia_executado="2026-11-23")
    assert not agendamento_deve_executar(item, SEGUNDA_10H)


def test_dispara_de_novo_no_dia_seguinte():
    item = recorrente(["seg", "ter"], ultimo_dia_executado="2026-11-23")
    assert agendamento_deve_executar(item, datetime(2026, 11, 24, 10, 0, 0))


def test_horario_sem_segundos():
    assert agendamento_deve_executar(recorrente(["seg"], horario="10:00"), SEGUNDA_10H)


def test_evento_unico():
    item = {"tipo": "unico", "data_unica": "2026-11-23", "horario": "10:00:00"}
    assert agendamento_deve_executar(item, SEGUNDA_10H)
    assert not agendamento_deve_executar(item, datetime(2026, 11, 24, 10, 0, 0))


def test_evento_unico_com_data_no_formato_brasileiro():
    item = {"tipo": "unico", "data_unica": "23/11/2026", "horario": "10:00:00"}
    assert agendamento_deve_executar(item, SEGUNDA_10H)


# ---------------------------------------------------------------- formato do comando

class _Resp:
    def __init__(self, status, text=""):
        self.status_code = status
        self.text = text


class _SessaoGravadora:
    def __init__(self):
        self.chamadas = []

    def get(self, url, params=None, **kw):
        self.chamadas.append((url, dict(params)))
        if params["action"] == "get":
            return _Resp(200, '{"paramid":"x","value":"7"}')
        return _Resp(200, "{}")


def test_formato_exato_do_comando_enviado_para_a_kumo():
    sessao = _SessaoGravadora()
    KumoClient("10.0.0.5", session=sessao).comutar(12, 7)

    url, params = next(c for c in sessao.chamadas if c[1]["action"] == "set")
    assert url == "http://10.0.0.5/config"
    assert params == {
        "action": "set",
        "configid": "0",
        "paramid": "eParamID_XPT_Destination12_Status",
        "value": "7",
    }


@pytest.mark.parametrize("corpo", ['{"value":"3"}', '{"value":3}', '{"paramid":"a", "value" : "3", "x":1}'])
def test_le_valor_em_formatos_variados(corpo):
    assert kumo._extrair_valor(corpo) == 3


# ---------------------------------------------------------------- contra o simulador HTTP

@pytest.fixture
def simulador():
    with SimuladorKumo() as sim:
        yield sim


def test_comuta_e_confirma_no_simulador(simulador):
    cliente = KumoClient(simulador.endereco, espera_entre_tentativas=0)
    r = cliente.comutar(5, 33)

    assert r.sucesso
    assert r.origem_anterior == 5  # estado de fábrica do simulador: 5 -> 5
    assert r.origem_confirmada == 33
    assert simulador.estado.roteamento[5] == 33
    assert [(d, o) for d, o, _ in simulador.estado.comandos] == [(5, 33)]


def test_le_origem_atual(simulador):
    simulador.estado.roteamento[64] = 2
    assert KumoClient(simulador.endereco).ler_origem(64) == 2


def test_erro_http_tenta_novamente_e_falha(simulador):
    simulador.estado.status_forcado = 500
    r = KumoClient(simulador.endereco, espera_entre_tentativas=0).comutar(1, 2, tentativas=3)

    assert not r.sucesso
    assert r.status_http == 500
    assert r.tentativas == 3
    assert not r.falha_conexao


def test_matriz_que_nao_comuta_e_detectada(simulador):
    simulador.estado.ignorar_set = True
    r = KumoClient(simulador.endereco, espera_entre_tentativas=0).comutar(1, 9, tentativas=2)

    assert not r.sucesso
    assert r.origem_confirmada == 1
    assert "9" not in str(r.origem_confirmada)


def test_matriz_offline():
    with SimuladorKumo() as sim:
        endereco = sim.endereco  # porta que ficará fechada
    r = KumoClient(endereco, timeout=0.5, espera_entre_tentativas=0).comutar(1, 2, tentativas=2)

    assert not r.sucesso
    assert r.falha_conexao
    assert r.tentativas == 2


# ---------------------------------------------------------------- endereço da matriz

@pytest.mark.parametrize("valor,esperado", [
    ("192.168.0.2", "192.168.0.2"),
    (" 10.0.0.5 ", "10.0.0.5"),
    ("127.0.0.1:8080", "127.0.0.1:8080"),
    ("http://192.168.0.2/", "192.168.0.2"),
    ("kumo-estudio.local", "kumo-estudio.local"),
    ("kumo:81", "kumo:81"),
])
def test_endereco_valido(valor, esperado):
    assert kumo.validar_endereco(valor) == esperado


@pytest.mark.parametrize("valor", [
    "", "256.1.1.1", "192.168.0", "192.168.0.2:0", "192.168.0.2:70000",
    "192.168.0.2:abc", "host com espaco", "-kumo", "192.168.0.2/config", ":8080",
])
def test_endereco_invalido(valor):
    assert kumo.validar_endereco(valor) is None


# ---------------------------------------------------------------- evento único expirado

def test_evento_unico_expirado():
    assert kumo.evento_unico_expirado("2026-11-22", "23:59:00", SEGUNDA_10H)
    assert kumo.evento_unico_expirado("2026-11-23", "09:00:00", SEGUNDA_10H)
    assert not kumo.evento_unico_expirado("2026-11-23", "10:00:00", SEGUNDA_10H)  # dentro da tolerância
    assert not kumo.evento_unico_expirado("2026-11-23", "11:00:00", SEGUNDA_10H)
    assert not kumo.evento_unico_expirado("24/11/2026", "00:00:00", SEGUNDA_10H)
    assert kumo.evento_unico_expirado("data ruim", "10:00:00", SEGUNDA_10H)


# ---------------------------------------------------------------- conflitos

def _ag(uuid, destino, horario, dias=None, data=None):
    if data:
        return {"uuid": uuid, "destino_num": destino, "horario": horario, "tipo": "unico", "data_unica": data}
    return {"uuid": uuid, "destino_num": destino, "horario": horario, "tipo": "recorrente", "dias_lista": dias}


def test_conflito_mesmo_destino_horario_e_dia():
    existentes = [_ag("a", 1, "10:00:00", ["seg", "ter"])]
    assert kumo.agendamentos_conflitantes(_ag(None, 1, "10:00", ["ter"]), existentes) == existentes


def test_sem_conflito_em_dias_horarios_ou_destinos_diferentes():
    existentes = [_ag("a", 1, "10:00:00", ["seg"])]
    assert kumo.agendamentos_conflitantes(_ag(None, 1, "10:00:00", ["ter"]), existentes) == []
    assert kumo.agendamentos_conflitantes(_ag(None, 1, "10:01:00", ["seg"]), existentes) == []
    assert kumo.agendamentos_conflitantes(_ag(None, 2, "10:00:00", ["seg"]), existentes) == []


def test_conflito_entre_evento_unico_e_recorrente():
    existentes = [_ag("a", 1, "10:00:00", ["seg"])]
    # 2026-11-23 é segunda
    assert kumo.agendamentos_conflitantes(_ag(None, 1, "10:00:00", data="23/11/2026"), existentes)
    assert not kumo.agendamentos_conflitantes(_ag(None, 1, "10:00:00", data="24/11/2026"), existentes)


def test_conflito_ignora_o_proprio_item_em_edicao():
    existentes = [_ag("a", 1, "10:00:00", ["seg"])]
    assert kumo.agendamentos_conflitantes(_ag("a", 1, "10:00:00", ["seg"]), existentes, ignorar_uuid="a") == []


# ---------------------------------------------------------------- autenticação

@pytest.mark.parametrize("sem_login", ["401", "redirect", "html"])
def test_comuta_com_senha_correta(sem_login):
    with SimuladorKumo(senha="segredo", sem_login=sem_login) as sim:
        r = KumoClient(sim.endereco, senha="segredo", espera_entre_tentativas=0).comutar(7, 21)
        assert r.sucesso, r.erro
        assert sim.estado.roteamento[7] == 21
        assert sim.estado.logins == [("segredo", True)]  # um login, reaproveitado


@pytest.mark.parametrize("sem_login", ["401", "redirect", "html"])
def test_senha_errada_e_falha_de_autenticacao(sem_login):
    """No modo 'html' a página de login vem com HTTP 200: não pode virar sucesso."""
    with SimuladorKumo(senha="segredo", sem_login=sem_login) as sim:
        r = KumoClient(sim.endereco, senha="errada", espera_entre_tentativas=0).comutar(7, 21)
        assert not r.sucesso
        assert r.falha_autenticacao and not r.falha_conexao
        assert r.motivo_autenticacao == kumo.ErroAutenticacao.SENHA_RECUSADA
        assert sim.estado.roteamento[7] == 7
        assert sim.estado.comandos == []


@pytest.mark.parametrize("sem_login", ["401", "redirect", "html"])
def test_matriz_exige_senha_e_nenhuma_configurada(sem_login):
    with SimuladorKumo(senha="segredo", sem_login=sem_login) as sim:
        r = KumoClient(sim.endereco, espera_entre_tentativas=0).comutar(7, 21)
        assert r.falha_autenticacao
        assert r.motivo_autenticacao == kumo.ErroAutenticacao.SENHA_NECESSARIA
        assert sim.estado.logins == []


def test_senha_configurada_em_matriz_sem_autenticacao_nao_atrapalha(simulador):
    r = KumoClient(simulador.endereco, senha="qualquer", espera_entre_tentativas=0).comutar(3, 9)
    assert r.sucesso
    assert simulador.estado.logins == []  # só faz login se a matriz pedir


def test_sessao_expirada_faz_login_de_novo():
    with SimuladorKumo(senha="segredo") as sim:
        cliente = KumoClient(sim.endereco, senha="segredo", espera_entre_tentativas=0)
        assert cliente.comutar(1, 5).sucesso
        sim.estado.encerrar_sessoes()
        assert cliente.comutar(1, 6).sucesso
        assert len(sim.estado.logins) == 2


def test_destino_bloqueado_403_nao_e_confundido_com_senha():
    with SimuladorKumo(senha="segredo") as sim:
        sim.estado.bloqueados.add(4)
        r = KumoClient(sim.endereco, senha="segredo", espera_entre_tentativas=0).comutar(4, 9, tentativas=2)
        assert not r.sucesso
        assert not r.falha_autenticacao and not r.falha_conexao
        assert r.status_http == 403


def test_destino_bloqueado_sem_autenticacao_na_matriz(simulador):
    simulador.estado.bloqueados.add(4)
    r = KumoClient(simulador.endereco, espera_entre_tentativas=0).comutar(4, 9, tentativas=1)
    assert r.status_http == 403 and not r.falha_autenticacao


@pytest.mark.parametrize("senha,esperado", [
    ("segredo", "ok"), ("errada", "senha_recusada"), ("", "senha_necessaria"),
])
def test_diagnostico_de_conexao(senha, esperado):
    with SimuladorKumo(senha="segredo") as sim:
        assert kumo.diagnosticar_conexao(sim.endereco, senha)[0] == esperado


def test_diagnostico_matriz_offline():
    with SimuladorKumo() as sim:
        endereco = sim.endereco
    assert kumo.diagnosticar_conexao(endereco, "x", timeout=0.5)[0] in ("sem_conexao", "timeout")


def test_senha_nao_aparece_no_erro():
    with SimuladorKumo(senha="segredo") as sim:
        r = KumoClient(sim.endereco, senha="minha-senha-secreta", espera_entre_tentativas=0).comutar(1, 2)
        assert "minha-senha-secreta" not in r.erro
