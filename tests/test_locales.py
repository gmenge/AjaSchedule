import pytest

import locales
from locales import I18n, obter_nome_porta


@pytest.mark.parametrize("rotulo", [
    "Estúdio A: Câmera 1",   # antes era cortado em "Estúdio A"
    "PGM {0}: 1",            # antes derrubava a inicialização (IndexError)
    "{num.__class__}:x",     # não pode ser interpretado como formato
    "default_input_label:abc",
    "Câmera 1",
])
def test_rotulo_personalizado_e_mantido_como_digitado(rotulo):
    assert obter_nome_porta(rotulo) == rotulo


def test_rotulo_padrao_e_traduzido():
    I18n.set_language("pt_BR")
    assert obter_nome_porta("default_input_label:3") == "Origem 3"
    assert obter_nome_porta("default_output_label:64") == "Destino 64"


def test_chave_desconhecida_nao_e_formatada():
    assert I18n.t("{0} texto", num=1) == "{0} texto"


def test_todas_as_linguas_tem_as_mesmas_chaves():
    chaves = set(locales.LOCALES["pt_BR"])
    for idioma, textos in locales.LOCALES.items():
        assert set(textos) == chaves, idioma
