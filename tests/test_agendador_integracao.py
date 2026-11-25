"""
Teste ponta a ponta: a aplicação Tkinter real dispara os agendamentos e envia
os comandos para o simulador HTTP da KUMO (sem matriz física).
"""
import json
import time
from datetime import datetime

import pytest

from simulador_kumo import SimuladorKumo

tk = pytest.importorskip("tkinter")


@pytest.fixture(scope="module")
def app_compartilhado(tmp_path_factory):
    # Uma única instância de Tk por módulo: criar várias em sequência falha
    # de forma intermitente no Windows ("Can't find a usable init.tcl").
    pasta = tmp_path_factory.mktemp("app")
    erros = []
    with pytest.MonkeyPatch.context() as mp:
        mp.chdir(pasta)
        import AjaSchedule

        mp.setattr(AjaSchedule.messagebox, "showerror", lambda *a, **k: erros.append(a))
        mp.setattr(AjaSchedule.messagebox, "showwarning", lambda *a, **k: erros.append(a))
        try:
            app = AjaSchedule.AgendadorKumo64x64(idioma_atual="pt_BR", ip_matriz="127.0.0.1:9")
        except tk.TclError as err:
            pytest.skip(f"Tk indisponível: {err}")
        app.agendador_ativo = False  # o teste controla o relógio via verificar_agendamentos
        app.withdraw()
        try:
            yield app, erros, pasta
        finally:
            app.destroy()


@pytest.fixture
def ambiente(app_compartilhado):
    app, erros, pasta = app_compartilhado
    app.agendamentos = []
    erros.clear()
    with SimuladorKumo() as sim:
        app.ip_matriz = sim.endereco
        yield app, sim, erros, pasta
        esperar(app, lambda: False, timeout=0.2)  # drena callbacks pendentes


def esperar(app, condicao, timeout=5.0):
    limite = time.time() + timeout
    while time.time() < limite:
        app.update()
        if condicao():
            return True
        time.sleep(0.02)
    return False


def novo_item(app, uuid, destino, origem, **campos):
    item = {
        "id": len(app.agendamentos) + 1,
        "uuid": uuid,
        "destino_num": destino,
        "destino_nome": f"Destino {destino}",
        "origem_num": origem,
        "origem_nome": f"Origem {origem}",
        "tipo": "recorrente",
        "dias_lista": ["seg", "ter", "qua", "qui", "sex", "sab", "dom"],
        "data_unica": "",
        "frequencia": "Todos os Dias",
        "horario": "10:00:00",
        "ultimo_dia_executado": "",
    }
    item.update(campos)
    app.agendamentos.append(item)
    return item


def test_agendamento_recorrente_chega_na_matriz(ambiente):
    app, sim, erros, pasta = ambiente
    novo_item(app, "aaa", destino=10, origem=42)

    disparados = app.verificar_agendamentos(datetime(2026, 11, 23, 10, 0, 3))

    assert [i["uuid"] for i in disparados] == ["aaa"]
    assert esperar(app, lambda: sim.estado.roteamento[10] == 42)
    assert erros == []

    salvo = json.loads((pasta / "agendamentos.json").read_text(encoding="utf-8"))
    assert salvo[0]["ultimo_dia_executado"] == "2026-11-23"

    # não repete no mesmo dia
    assert app.verificar_agendamentos(datetime(2026, 11, 23, 10, 0, 4)) == []


def test_fluxo_do_formulario_ate_a_matriz(ambiente):
    """Reproduz o bug original: agendamento criado pela interface nunca disparava."""
    app, sim, erros, _ = ambiente
    app.destino_selecionado = "[20] Destino 20"
    app.origem_selecionada = "[11] Origem 11"
    app.hora_selecionada, app.minuto_selecionado = "10", "00"
    # exatamente o que SeletorDiasPopup.confirmar() devolve
    app.config_frequencia = {"tipo": "recorrente", "dias": ["seg", "qua", "sex"]}

    app.adicionar_agendamento()
    assert len(app.agendamentos) == 1

    assert app.verificar_agendamentos(datetime(2026, 11, 24, 10, 0, 0)) == []  # terça
    assert len(app.verificar_agendamentos(datetime(2026, 11, 23, 10, 0, 0))) == 1  # segunda
    assert esperar(app, lambda: sim.estado.roteamento[20] == 11)
    assert erros == []


def test_formulario_rejeita_data_invalida_e_sem_dias(ambiente):
    app, _, erros, _ = ambiente
    app.destino_selecionado, app.origem_selecionada = "[01] A", "[02] B"
    app.hora_selecionada, app.minuto_selecionado = "10", "00"

    app.config_frequencia = {"tipo": "unico", "data": "amanhã"}
    app.adicionar_agendamento()
    app.config_frequencia = {"tipo": "recorrente", "dias": []}
    app.adicionar_agendamento()

    assert app.agendamentos == []
    assert len(erros) == 2

    app.config_frequencia = {"tipo": "unico", "data": "25/12/2026"}
    app.adicionar_agendamento()
    assert app.agendamentos[0]["data_unica"] == "2026-12-25"


def test_evento_unico_e_removido_depois_de_executar(ambiente):
    app, sim, erros, _ = ambiente
    novo_item(app, "unico-1", destino=3, origem=7, tipo="unico", dias_lista=[],
              data_unica="2026-11-23", frequencia="Apenas Uma Vez")
    novo_item(app, "fica", destino=4, origem=8, horario="22:00:00")

    app.verificar_agendamentos(datetime(2026, 11, 23, 10, 0, 0))

    assert esperar(app, lambda: [a["uuid"] for a in app.agendamentos] == ["fica"])
    assert sim.estado.roteamento[3] == 7
    assert sim.estado.roteamento[4] == 4  # o outro não foi tocado
    assert erros == []


def test_varios_destinos_no_mesmo_horario(ambiente):
    app, sim, erros, _ = ambiente
    for d in range(1, 9):
        novo_item(app, f"u{d}", destino=d, origem=64 - d)

    app.verificar_agendamentos(datetime(2026, 11, 23, 10, 0, 1))

    assert esperar(app, lambda: all(sim.estado.roteamento[d] == 64 - d for d in range(1, 9)))
    assert erros == []


def test_matriz_offline_mostra_erro(ambiente, monkeypatch):
    app, sim, erros, _ = ambiente
    sim.parar()
    import kumo
    monkeypatch.setattr(kumo.KumoClient, "__init__",
                        _init_rapido(kumo.KumoClient.__init__))
    novo_item(app, "x", destino=1, origem=2)

    app.verificar_agendamentos(datetime(2026, 11, 23, 10, 0, 0))

    # No Windows, conexão recusada leva ~2s por tentativa (1 leitura + 3 envios)
    assert esperar(app, lambda: len(erros) == 1, timeout=20)
    assert "Conexão" in erros[0][0]

    # o status não pode dizer "executado" quando a comutação falhou
    assert esperar(app, lambda: app.agendamentos[0].get("falha_dia") == time.strftime("%Y-%m-%d"))
    status = app.tree.item(app.agendamentos[0]["uuid"], "values")[5]
    assert status == app.tr("status_connection_error").upper()
    assert "falhou" in app.tree.item(app.agendamentos[0]["uuid"], "tags")

    # uma execução manual bem-sucedida limpa a falha
    app._registrar_resultado(app.agendamentos[0]["uuid"], None)
    assert "falha_dia" not in app.agendamentos[0]


def _init_rapido(original):
    def init(self, ip, **kw):
        original(self, ip, timeout=0.3, espera_entre_tentativas=0)
    return init
