import json

import pytest

import persistencia


def test_arquivo_inexistente_devolve_padrao(tmp_path):
    assert persistencia.ler_json(tmp_path / "nao.json", []) == []


def test_salva_e_le(tmp_path):
    arquivo = tmp_path / "dados.json"
    persistencia.salvar_json(arquivo, [{"nome": "Câmera 1"}])

    assert persistencia.ler_json(arquivo, []) == [{"nome": "Câmera 1"}]
    assert "Câmera" in arquivo.read_text(encoding="utf-8")
    assert [p.name for p in tmp_path.iterdir()] == ["dados.json"]  # sem temporários


def test_falha_na_gravacao_nao_estraga_o_arquivo_anterior(tmp_path):
    arquivo = tmp_path / "dados.json"
    persistencia.salvar_json(arquivo, [1, 2, 3])

    with pytest.raises(TypeError):
        persistencia.salvar_json(arquivo, [object()])  # não serializável: falha no meio

    assert json.loads(arquivo.read_text(encoding="utf-8")) == [1, 2, 3]
    assert [p.name for p in tmp_path.iterdir()] == ["dados.json"]


@pytest.mark.parametrize("conteudo", ['[{"id": 1', "", '{"nao": "lista"}'])
def test_arquivo_corrompido_e_preservado(tmp_path, conteudo):
    arquivo = tmp_path / "agendamentos.json"
    arquivo.write_text(conteudo, encoding="utf-8")

    with pytest.raises(persistencia.ArquivoCorrompido) as info:
        persistencia.ler_json(arquivo, [], list)

    assert not arquivo.exists()  # o próximo save não sobrescreve o original
    assert open(info.value.backup, encoding="utf-8").read() == conteudo


def test_atualizar_config_preserva_outras_chaves(tmp_path):
    arquivo = tmp_path / "config.json"
    persistencia.salvar_json(arquivo, {"idioma": "pt_BR"})

    persistencia.atualizar_config(arquivo, ip_matriz="10.0.0.1")

    assert persistencia.ler_json(arquivo) == {"idioma": "pt_BR", "ip_matriz": "10.0.0.1"}


def test_pasta_da_aplicacao_nao_depende_da_pasta_atual(tmp_path, monkeypatch):
    monkeypatch.delenv(persistencia.VARIAVEL_PASTA, raising=False)
    antes = persistencia.pasta_aplicacao()
    monkeypatch.chdir(tmp_path)
    assert persistencia.pasta_aplicacao() == antes

    monkeypatch.setenv(persistencia.VARIAVEL_PASTA, str(tmp_path))
    assert persistencia.pasta_aplicacao() == str(tmp_path)
