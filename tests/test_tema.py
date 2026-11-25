import pytest

import tema


def _luminancia(cor):
    canais = [int(cor[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    lin = [c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4 for c in canais]
    return 0.2126 * lin[0] + 0.7152 * lin[1] + 0.0722 * lin[2]


def contraste(a, b):
    la, lb = sorted((_luminancia(a), _luminancia(b)), reverse=True)
    return (la + 0.05) / (lb + 0.05)


# (texto, fundo) efetivamente usados na interface
PARES = [
    (tema.TEXTO, tema.FUNDO),
    (tema.TEXTO, tema.CAMPO),
    (tema.TEXTO, tema.PAINEL),
    (tema.TEXTO, tema.HOVER),
    (tema.TEXTO_SECUNDARIO, tema.CAMPO),
    (tema.TEXTO_SECUNDARIO, tema.PAINEL),
    (tema.TEXTO_SECUNDARIO, tema.FUNDO),
    (tema.TEXTO_FRACO, tema.FUNDO),
    (tema.TEXTO_FRACO, tema.PAINEL),
    (tema.DESTAQUE, tema.CAMPO),
    (tema.DESTAQUE, tema.PAINEL),
    (tema.DESTAQUE, tema.HOVER),
    (tema.TEXTO_SOBRE_DESTAQUE, tema.DESTAQUE),
    (tema.TEXTO_SOBRE_DESTAQUE, tema.DESTAQUE_HOVER),
    (tema.TEXTO, tema.PERIGO),
    (tema.TEXTO, tema.PERIGO_HOVER),
    (tema.SUCESSO, tema.CAMPO),
    (tema.SUCESSO, tema.PAINEL),
    (tema.ALERTA, tema.PAINEL),
    (tema.ERRO, tema.CAMPO),
    (tema.ERRO, tema.PAINEL),
    (tema.SUCESSO, tema.FUNDO_LOG),
]


@pytest.mark.parametrize("texto,fundo", PARES)
def test_contraste_minimo_wcag_aa(texto, fundo):
    assert contraste(texto, fundo) >= 4.5, f"{texto} sobre {fundo}: {contraste(texto, fundo):.2f}:1"


def test_superficies_distinguiveis():
    # cada nível de superfície precisa se destacar do anterior
    assert contraste(tema.PAINEL, tema.FUNDO) >= 1.25
    assert contraste(tema.HOVER, tema.PAINEL) >= 1.15
