# ==============================================================================
# Leitura e gravação dos arquivos de dados do AjaSchedule.
#
# - Os arquivos ficam na pasta do programa (do .exe ou do script), e não na
#   pasta de trabalho atual: iniciado pelo Agendador de Tarefas do Windows, por
#   exemplo, a pasta atual costuma ser C:\Windows\System32.
# - A gravação é atômica (arquivo temporário + os.replace): uma queda de
#   energia no meio da gravação não deixa o agendamentos.json pela metade.
# - Um arquivo corrompido é preservado com outro nome em vez de ser
#   sobrescrito na próxima gravação.
# ==============================================================================

import json
import os
import sys
import tempfile
from datetime import datetime

VARIAVEL_PASTA = "AJASCHEDULE_PASTA"


def pasta_aplicacao():
    """Pasta onde ficam config.json, agendamentos.json, labels.json e logs/."""
    pasta = os.environ.get(VARIAVEL_PASTA)
    if pasta:
        return os.path.abspath(pasta)
    if getattr(sys, "frozen", False):  # executável do PyInstaller
        return os.path.dirname(os.path.abspath(sys.executable))
    return os.path.dirname(os.path.abspath(__file__))


def caminho_dados(nome):
    return os.path.join(pasta_aplicacao(), nome)


class ArquivoCorrompido(Exception):
    """O arquivo existia mas não pôde ser lido; 'backup' é a cópia preservada."""

    def __init__(self, caminho, backup, erro):
        super().__init__(f"{caminho}: {erro}")
        self.caminho = caminho
        self.backup = backup
        self.erro = erro


def ler_json(caminho, padrao=None, tipo=None):
    """
    Lê um JSON. Se o arquivo não existir, devolve 'padrao'.
    Se estiver ilegível (ou não for do 'tipo' esperado), renomeia para
    '<nome>.corrompido-AAAAMMDD-HHMMSS' e levanta ArquivoCorrompido.
    """
    if not os.path.exists(caminho):
        return padrao
    try:
        with open(caminho, "r", encoding="utf-8") as f:
            dados = json.load(f)
        if tipo is not None and not isinstance(dados, tipo):
            raise ValueError(f"esperado {tipo.__name__}, encontrado {type(dados).__name__}")
        return dados
    except (OSError, ValueError) as erro:
        backup = f"{caminho}.corrompido-{datetime.now().strftime('%Y%m%d-%H%M%S')}"
        try:
            os.replace(caminho, backup)
        except OSError:
            backup = None
        raise ArquivoCorrompido(caminho, backup, erro) from erro


def salvar_json(caminho, dados):
    """Grava o JSON de forma atômica (nunca deixa o arquivo pela metade)."""
    pasta = os.path.dirname(os.path.abspath(caminho))
    os.makedirs(pasta, exist_ok=True)
    fd, temporario = tempfile.mkstemp(prefix=".tmp-", suffix=".json", dir=pasta)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(dados, f, ensure_ascii=False, indent=4)
            f.flush()
            os.fsync(f.fileno())
        os.replace(temporario, caminho)
    except BaseException:
        try:
            os.remove(temporario)
        except OSError:
            pass
        raise


def atualizar_config(caminho, **valores):
    """Altera chaves do config.json preservando as demais."""
    try:
        dados = ler_json(caminho, {}, dict)
    except ArquivoCorrompido:
        dados = {}
    dados.update(valores)
    salvar_json(caminho, dados)
    return dados
