"""
Teste ponta a ponta: a aplicação Tkinter real dispara os agendamentos e envia
os comandos para o simulador HTTP da KUMO (sem matriz física).
"""
import json
import logging
import threading
import time
from datetime import datetime, timedelta

import pytest

from simulador_kumo import SimuladorKumo

tk = pytest.importorskip("tkinter")


app_respostas = []


def responder(*respostas):
    """Próximas respostas de messagebox.askyesno (True = Sim)."""
    app_respostas[0][:] = list(respostas)


@pytest.fixture(scope="module")
def app_compartilhado(tmp_path_factory):
    # Uma única instância de Tk por módulo: criar várias em sequência falha
    # de forma intermitente no Windows ("Can't find a usable init.tcl").
    pasta = tmp_path_factory.mktemp("app")
    erros = []
    with pytest.MonkeyPatch.context() as mp:
        # Os dados ficam na pasta do programa; nos testes, numa pasta temporária
        mp.setenv("AJASCHEDULE_PASTA", str(pasta))
        import AjaSchedule

        mp.setattr(AjaSchedule, "JSON_AGENDAMENTOS_FILE", str(pasta / "agendamentos.json"))
        mp.setattr(AjaSchedule, "JSON_LABELS_FILE", str(pasta / "labels.json"))
        mp.setattr(AjaSchedule, "ARQUIVO_CONFIG", str(pasta / "config.json"))
        mp.setattr(AjaSchedule.messagebox, "showerror", lambda *a, **k: erros.append(a))
        mp.setattr(AjaSchedule.messagebox, "showwarning", lambda *a, **k: erros.append(a))
        mp.setattr(AjaSchedule.messagebox, "showinfo", lambda *a, **k: None)
        respostas_sim_nao = []
        mp.setattr(AjaSchedule.messagebox, "askyesno",
                   lambda *a, **k: (erros.append(("pergunta",) + a), respostas_sim_nao.pop(0))[1])
        app_respostas[:] = []
        app_respostas.append(respostas_sim_nao)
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
    app.senha_matriz = ""
    app.uuid_em_edicao = None
    app.tree.selection_set(())
    erros.clear()
    responder()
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

    amanha = datetime.now() + timedelta(days=1)
    app.config_frequencia = {"tipo": "unico", "data": amanha.strftime("%d/%m/%Y")}
    app.adicionar_agendamento()
    assert app.agendamentos[0]["data_unica"] == amanha.strftime("%Y-%m-%d")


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
        kw.update(timeout=0.3, espera_entre_tentativas=0)
        original(self, ip, **kw)
    return init


# ---------------------------------------------------------------- correções de 14/12/2026

def _preencher_formulario(app, destino, origem, hora="10", minuto="00", freq=None):
    app.destino_selecionado = f"[{destino:02d}] D"
    app.origem_selecionada = f"[{origem:02d}] O"
    app.hora_selecionada, app.minuto_selecionado = hora, minuto
    app.config_frequencia = freq or {"tipo": "recorrente", "dias": ["seg", "ter"]}


def test_evento_unico_no_passado_e_rejeitado(ambiente):
    app, _, erros, _ = ambiente
    ontem = datetime.now() - timedelta(days=1)
    _preencher_formulario(app, 1, 2, freq={"tipo": "unico", "data": ontem.strftime("%d/%m/%Y")})

    app.adicionar_agendamento()

    assert app.agendamentos == []
    assert len(erros) == 1


def test_conflito_de_destino_e_horario_pede_confirmacao(ambiente):
    app, _, erros, _ = ambiente
    _preencher_formulario(app, 5, 1)
    app.adicionar_agendamento()

    responder(False)  # "Não": não salva o conflitante
    _preencher_formulario(app, 5, 2, freq={"tipo": "recorrente", "dias": ["ter", "qua"]})
    app.adicionar_agendamento()
    assert len(app.agendamentos) == 1
    assert erros[-1][0] == "pergunta"

    responder(True)  # "Sim": salva mesmo assim
    _preencher_formulario(app, 5, 2, freq={"tipo": "recorrente", "dias": ["ter", "qua"]})
    app.adicionar_agendamento()
    assert len(app.agendamentos) == 2

    # outro destino no mesmo horário não é conflito
    _preencher_formulario(app, 6, 2)
    app.adicionar_agendamento()
    assert len(app.agendamentos) == 3


def test_edicao_usa_uuid_mesmo_se_os_ids_mudarem(ambiente, monkeypatch):
    """Antes a edição era guardada pelo ID visual, que é renumerado ao remover itens."""
    app, _, _, _ = ambiente
    monkeypatch.setattr(app, "abrir_seletor_destino", lambda: None)  # sem popups no teste
    novo_item(app, "primeiro", destino=1, origem=1, horario="08:00:00")
    novo_item(app, "segundo", destino=2, origem=2, horario="09:00:00")
    app.atualizar_tabela_e_agendamentos()

    app.tree.selection_set("segundo")
    app.carregar_agendamento_para_edicao()
    assert app.uuid_em_edicao == "segundo"

    # o primeiro some (ex.: evento único executado): "segundo" passa a ter ID 1
    app.remover_agendamento("primeiro")
    assert app.agendamentos[0]["id"] == 1

    _preencher_formulario(app, 2, 33, hora="09")
    app.adicionar_agendamento()

    assert [(a["uuid"], a["origem_num"]) for a in app.agendamentos] == [("segundo", 33)]


def test_edicao_de_item_removido_nao_altera_outro(ambiente):
    app, _, erros, _ = ambiente
    novo_item(app, "fica", destino=1, origem=1)
    _preencher_formulario(app, 1, 40)
    app.uuid_em_edicao = "nao-existe-mais"

    app.adicionar_agendamento()

    assert app.agendamentos[0]["origem_num"] == 1
    assert len(erros) == 1


def test_exclusao_pela_interface_pede_confirmacao(ambiente):
    app, _, _, _ = ambiente
    novo_item(app, "a", destino=1, origem=1)
    novo_item(app, "b", destino=2, origem=2)
    app.atualizar_tabela_e_agendamentos()
    app.tree.selection_set("a")

    responder(False)
    app.remover_agendamento()
    assert len(app.agendamentos) == 2

    responder(True)
    app.remover_agendamento()
    assert [a["uuid"] for a in app.agendamentos] == ["b"]
    assert app.tree.selection() == ("b",)


def test_tabela_preserva_selecao_ao_atualizar(ambiente):
    app, _, _, _ = ambiente
    novo_item(app, "a", destino=1, origem=1)
    novo_item(app, "b", destino=2, origem=2)
    app.atualizar_tabela_e_agendamentos()
    app.tree.selection_set("b")

    app._registrar_resultado("a", "status_connection_error")  # redesenha a tabela

    assert app.tree.selection() == ("b",)


def test_status_volta_a_aguardando_na_virada_do_dia(ambiente):
    app, _, _, _ = ambiente
    hoje = datetime.now()
    novo_item(app, "a", destino=1, origem=1, ultimo_dia_executado=hoje.strftime("%Y-%m-%d"))
    app.atualizar_tabela_e_agendamentos()
    assert app.tree.item("a", "values")[5] == app.tr("status_done_today")

    # simula a tela aberta desde ontem; os dados de "hoje" passam a ser de ontem
    app.agendamentos[0]["ultimo_dia_executado"] = (hoje - timedelta(days=1)).strftime("%Y-%m-%d")
    app._dia_exibido = (hoje - timedelta(days=1)).strftime("%Y-%m-%d")
    app._virada_do_dia(hoje)

    assert app.tree.item("a", "values")[5] == app.tr("status_waiting_time")


def test_log_de_outra_thread_chega_na_aba_sem_tocar_no_tk(ambiente):
    app, _, _, _ = ambiente
    raiz = logging.getLogger()
    nivel = raiz.level
    raiz.setLevel(logging.INFO)
    try:
        t = threading.Thread(target=lambda: logging.info("mensagem-da-thread-xyz"))
        t.start()
        t.join()
        assert esperar(app, lambda: "mensagem-da-thread-xyz" in app.txt_logs.get("1.0", "end"))
    finally:
        raiz.setLevel(nivel)
    assert str(app.txt_logs.cget("state")) == "disabled"


def test_arquivo_de_agendamentos_corrompido_e_preservado(ambiente):
    app, _, _, pasta = ambiente
    arquivo = pasta / "agendamentos.json"
    arquivo.write_text('[{"id": 1, "destino_num": 3', encoding="utf-8")  # gravação interrompida
    app._avisos_inicio = []

    app.carregar_agendamentos()

    assert app.agendamentos == []
    assert len(app._avisos_inicio) == 1
    backups = list(pasta.glob("agendamentos.json.corrompido-*"))
    assert backups and backups[0].read_text(encoding="utf-8").startswith('[{"id": 1')
    for b in backups:
        b.unlink()


def test_agendamento_invalido_no_arquivo_e_ignorado(ambiente):
    app, _, _, pasta = ambiente
    (pasta / "agendamentos.json").write_text(json.dumps([
        {"destino_num": 1, "origem_num": 2, "horario": "10:00:00", "dias_lista": ["seg"]},
        {"origem_num": 2, "horario": "10:00:00"},  # sem destino
        {"destino_num": "99", "origem_num": 2, "horario": "10:00:00"},  # fora da matriz
    ]), encoding="utf-8")

    app.carregar_agendamentos()

    assert len(app.agendamentos) == 1
    assert app.agendamentos[0]["uuid"] and app.agendamentos[0]["id"] == 1


def test_rotulos_padrao_sao_salvos_como_chave_de_traducao(ambiente):
    app, _, _, pasta = ambiente
    original = app.origens_nomes[3]
    try:
        app.origens_nomes[3] = "Câmera 3"
        app.salvar_labels()
        salvo = json.loads((pasta / "labels.json").read_text(encoding="utf-8"))
        assert salvo["origens"]["3"] == "Câmera 3"
        assert salvo["origens"]["1"] == "default_input_label:1"
        app.carregar_labels()
        assert app.origens_nomes[3] == "Câmera 3"
    finally:
        app.origens_nomes[3] = original
        app.salvar_labels()


# ---------------------------------------------------------------- senha da matriz

def test_matriz_com_senha_comuta_com_a_senha_configurada(app_compartilhado):
    app, erros, _ = app_compartilhado
    app.agendamentos, app.senha_matriz = [], "segredo"
    erros.clear()
    with SimuladorKumo(senha="segredo") as sim:
        app.ip_matriz = sim.endereco
        novo_item(app, "s1", destino=2, origem=40)
        app.verificar_agendamentos(datetime(2026, 11, 23, 10, 0, 0))
        assert esperar(app, lambda: sim.estado.roteamento[2] == 40)
        esperar(app, lambda: False, timeout=0.2)
    assert erros == []
    assert sim.estado.logins and all(ok for _, ok in sim.estado.logins)
    app.senha_matriz = ""


@pytest.mark.parametrize("senha,motivo", [("errada", "status_auth_error"), ("", "status_auth_error")])
def test_falha_de_autenticacao_e_diferente_de_falha_de_conexao(app_compartilhado, senha, motivo):
    app, erros, _ = app_compartilhado
    app.agendamentos, app.senha_matriz = [], senha
    erros.clear()
    with SimuladorKumo(senha="segredo") as sim:
        app.ip_matriz = sim.endereco
        novo_item(app, "s2", destino=2, origem=40)
        app.verificar_agendamentos(datetime(2026, 11, 23, 10, 0, 0))
        assert esperar(app, lambda: len(erros) == 1)
        assert esperar(app, lambda: app.agendamentos[0].get("falha_status") == motivo)
    assert sim.estado.roteamento[2] == 2  # nada foi comutado
    assert erros[0][0] == app.tr("msg_auth_alert_title")
    status = app.tree.item("s2", "values")[5]
    assert status == app.tr("status_auth_error").upper()
    app.senha_matriz = ""


def test_rotulo_com_dois_pontos_e_chaves_sobrevive_ao_reinicio(ambiente):
    app, _, _, _ = ambiente
    original = app.destinos_nomes[5]
    try:
        app.destinos_nomes[5] = "PGM {0}: Estúdio A"
        app.salvar_labels()
        app.carregar_labels()  # antes: IndexError na inicialização
        assert app.destinos_nomes[5] == "PGM {0}: Estúdio A"
    finally:
        app.destinos_nomes[5] = original
        app.salvar_labels()
