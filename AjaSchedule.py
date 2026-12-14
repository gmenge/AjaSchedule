# ==============================================================================
# Autor: Gabriel Menge
# Aplicação: AjaSchedule - Controle e Agendador AJA KUMO 64x64 (versão em config.py)
# ==============================================================================

import logging
import os
import queue
import re
import sys
import threading
import time
import tkinter as tk
import uuid
from datetime import datetime
from tkinter import messagebox, ttk

from PIL import Image, ImageTk

import persistencia
import segredo
import tema
from componentes import HoverButton
from config import DESTINOS_NOMES_DEFAULT, MATRIX_IP as KUMO_IP_DEFAULT, ORIGENS_NOMES_DEFAULT, VERSAO
from kumo import (
    CODIGOS_DIAS,
    KumoClient,
    agendamento_deve_executar,
    agendamentos_conflitantes,
    diagnosticar_conexao,
    evento_unico_expirado,
    normalizar_data,
    normalizar_dias,
    validar_endereco,
)
from kumo import ErroAutenticacao
from locales import I18n, LOCALES, obter_nome_porta
from popups import SeletorCanalPopup, SeletorDiasPopup

# Arquivos de dados: sempre na pasta do programa (ver persistencia.py)
ARQUIVO_CONFIG = persistencia.caminho_dados("config.json")
JSON_AGENDAMENTOS_FILE = persistencia.caminho_dados("agendamentos.json")
JSON_LABELS_FILE = persistencia.caminho_dados("labels.json")
PASTA_LOGS = persistencia.caminho_dados("logs")

# A aba de Logs guarda só as últimas linhas (o arquivo de log guarda tudo):
# sem limite, o widget cresce para sempre num app que fica aberto 24/7.
MAX_LINHAS_LOG_TELA = 2000


class ArquivoLogMensal(logging.FileHandler):
    """Grava em logs/agendador_AAAA_MM.log e troca de arquivo na virada do mês."""

    def __init__(self, pasta):
        self.pasta = pasta
        self.mes = datetime.now().strftime("%Y_%m")
        os.makedirs(pasta, exist_ok=True)
        super().__init__(self._caminho(), encoding="utf-8")

    def _caminho(self):
        return os.path.join(self.pasta, f"agendador_{self.mes}.log")

    def emit(self, record):
        mes = datetime.fromtimestamp(record.created).strftime("%Y_%m")
        if mes != self.mes:
            self.acquire()
            try:
                self.mes = mes
                self.close()
                self.baseFilename = os.path.abspath(self._caminho())
                self.stream = None  # reaberto no próximo emit
            finally:
                self.release()
        super().emit(record)


def configurar_logging():
    handlers = []
    try:
        handlers.append(ArquivoLogMensal(PASTA_LOGS))
    except OSError as err:
        print(f"Não foi possível abrir o arquivo de log em {PASTA_LOGS}: {err}", file=sys.stderr)
    if sys.stdout is not None:  # no .exe --windowed não há console
        handlers.append(logging.StreamHandler(sys.stdout))
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
        handlers=handlers,
    )
    logging.info("==================================================")


class GuiLogHandler(logging.Handler):
    """
    Envia as mensagens de log para a aba de Logs.
    emit() é chamado também pelas threads de rede, que não podem tocar no
    Tkinter: as mensagens vão para uma fila que a thread da interface esvazia.
    """
    def __init__(self):
        super().__init__()
        self.fila = queue.Queue()

    def emit(self, record):
        try:
            self.fila.put_nowait(self.format(record))
        except Exception:
            self.handleError(record)


def resource_path(relative_path):
    """Arquivos empacotados junto ao programa (logo, ícone)."""
    base_path = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
    return os.path.join(base_path, relative_path)


def ler_config():
    try:
        return persistencia.ler_json(ARQUIVO_CONFIG, {}, dict)
    except persistencia.ArquivoCorrompido as err:
        logging.error(f"config.json ilegível ({err.erro}); cópia preservada em {err.backup}")
        return {}


def salvar_config(**valores):
    try:
        persistencia.atualizar_config(ARQUIVO_CONFIG, **valores)
        return True
    except OSError as err:
        logging.error(f"Falha ao salvar {ARQUIVO_CONFIG}: {err}")
        return False


def ler_senha_salva(config_data):
    """Senha da matriz salva (protegida) no config.json; "" se não houver."""
    senha = segredo.revelar(config_data.get("senha_matriz", ""))
    if senha is None:
        logging.error(I18n.t("log_password_unreadable"))
        return ""
    return senha


def mensagem_diagnostico(codigo, ip, detalhe=""):
    """
    Texto e nível de log para o resultado de kumo.diagnosticar_conexao.
    Autenticação e conexão têm mensagens próprias, para não se confundirem no log.
    """
    if codigo == "ok":
        return logging.INFO, I18n.t("log_init_conn_success", ip=ip)
    if codigo == ErroAutenticacao.SENHA_NECESSARIA:
        return logging.ERROR, I18n.t("log_auth_required", ip=ip)
    if codigo == ErroAutenticacao.SENHA_RECUSADA:
        return logging.ERROR, I18n.t("log_auth_rejected", ip=ip)
    if codigo == "timeout":
        return logging.ERROR, I18n.t("log_init_conn_timeout", ip=ip)
    if codigo == "sem_conexao":
        return logging.ERROR, I18n.t("log_init_conn_failed", ip=ip, err=detalhe)
    return logging.WARNING, I18n.t("log_init_conn_status", ip=ip, status=detalhe)


def registrar_diagnostico(codigo, ip, detalhe=""):
    nivel, texto = mensagem_diagnostico(codigo, ip, detalhe)
    logging.log(nivel, texto)
    return nivel, texto


_mutex_instancia = None
_mutex_instalador = None

# Nome fixo consultado pelo instalador (AppMutex em instalador/AjaSchedule.iss)
# para não substituir o .exe com o programa aberto.
MUTEX_INSTALADOR = "AjaScheduleApp"


def garantir_instancia_unica():
    """
    Impede duas cópias do agendador abertas ao mesmo tempo: cada uma
    dispararia as mesmas comutações e sobrescreveria o agendamentos.json
    da outra. Usa um mutex nomeado do Windows (liberado pelo sistema ao sair).
    Retorna False se já houver outra instância.
    """
    global _mutex_instancia, _mutex_instalador
    if sys.platform != "win32":
        return True
    import ctypes

    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel32.CreateMutexW.restype = ctypes.c_void_p
    _mutex_instalador = kernel32.CreateMutexW(None, False, MUTEX_INSTALADOR)
    nome = "Local\\AjaSchedule-" + re.sub(r"[^A-Za-z0-9]", "_", persistencia.pasta_aplicacao())[-180:]
    _mutex_instancia = kernel32.CreateMutexW(None, False, nome)
    return ctypes.get_last_error() != 183  # ERROR_ALREADY_EXISTS


def sanitizar_tempo(valor):
    if not valor:
        return "00"
    match = re.search(r"\d+", str(valor))
    if match:
        num = int(match.group())
        return f"{num:02d}"
    return "00"

def preparar_logo(img, altura=72, cor_texto_escuro=tema.TEXTO_SECUNDARIO):
    """
    Ajusta a logo ao tema escuro: remove a margem transparente (o PNG é um
    quadrado com a marca só no meio), clareia partes escuras (ex.: o texto
    'VIDEO SYSTEMS', preto) e redimensiona para a altura do cabeçalho.
    """
    img = img.convert("RGBA")
    caixa = img.getchannel("A").getbbox()
    if caixa:
        img = img.crop(caixa)

    r_t, g_t, b_t = (int(cor_texto_escuro[i:i + 2], 16) for i in (1, 3, 5))
    pixels = img.load()
    for y in range(img.height):
        for x in range(img.width):
            r, g, b, a = pixels[x, y]
            if a and (0.299 * r + 0.587 * g + 0.114 * b) < 90:
                pixels[x, y] = (r_t, g_t, b_t, a)

    largura = max(1, round(img.width * altura / img.height))
    return img.resize((largura, altura), Image.LANCZOS)


def aplicar_icone(janela):
    """
    Aplica o ícone na janela e o define como padrão das janelas filhas
    (popups Toplevel), que de outro modo mostrariam o ícone do Tk.
    """
    try:
        caminho = resource_path("logo.ico")
        if os.path.exists(caminho):
            janela.iconbitmap(caminho)
            janela.iconbitmap(default=caminho)
    except Exception as e:
        logging.warning(f"Não foi possível aplicar o ícone: {e}")


def obter_ou_perguntar_idioma():
    idioma_salvo = ler_config().get("idioma")
    if idioma_salvo in LOCALES:
        return idioma_salvo

    root_lang = tk.Tk()
    root_lang.title("AjaSchedule - Language / Idioma")
    root_lang.geometry("450x190")
    root_lang.configure(bg=tema.CAMPO)
    root_lang.resizable(False, False)
    
    # Aplica o ícone e força o foco no topo
    aplicar_icone(root_lang)
    root_lang.attributes("-topmost", True)
    root_lang.lift()
    root_lang.focus_force()

    root_lang.update_idletasks()
    largura, altura = 450, 190
    pos_x = (root_lang.winfo_screenwidth() // 2) - (largura // 2)
    pos_y = (root_lang.winfo_screenheight() // 2) - (altura // 2)
    root_lang.geometry(f"{largura}x{altura}+{pos_x}+{pos_y}")

    idioma_escolhido = ["pt_BR"]

    root_lang.protocol("WM_DELETE_WINDOW", root_lang.destroy)

    tk.Label(
        root_lang,
        text="SELECT SYSTEM LANGUAGE\nSELECIONE O IDIOMA DO SISTEMA",
        font=(tema.FONTE, 11, "bold"),
        fg=tema.DESTAQUE,
        bg=tema.CAMPO,
        pady=15,
    ).pack()

    frame_botoes = tk.Frame(root_lang, bg=tema.CAMPO)
    frame_botoes.pack(pady=10)

    def selecionar(lang):
        idioma_escolhido[0] = lang
        salvar_config(idioma=lang)
        root_lang.destroy()

    HoverButton(
        frame_botoes, text="Português", font=(tema.FONTE, 9, "bold"),
        bg_normal=tema.PAINEL, bg_hover=tema.HOVER, fg_normal=tema.TEXTO, fg_hover=tema.DESTAQUE,
        padx=10, pady=8, command=lambda: selecionar("pt_BR")
    ).pack(side="left", padx=5)

    HoverButton(
        frame_botoes, text="English", font=(tema.FONTE, 9, "bold"),
        bg_normal=tema.PAINEL, bg_hover=tema.HOVER, fg_normal=tema.TEXTO, fg_hover=tema.DESTAQUE,
        padx=10, pady=8, command=lambda: selecionar("en_US")
    ).pack(side="left", padx=5)

    HoverButton(
        frame_botoes, text="Español", font=(tema.FONTE, 9, "bold"),
        bg_normal=tema.PAINEL, bg_hover=tema.HOVER, fg_normal=tema.TEXTO, fg_hover=tema.DESTAQUE,
        padx=10, pady=8, command=lambda: selecionar("es_ES")
    ).pack(side="left", padx=5)

    root_lang.mainloop()
    return idioma_escolhido[0]

def obter_ou_perguntar_ip_matriz():
    """Endereço e senha da matriz. Pergunta (e testa) só na primeira execução."""
    config_data = ler_config()
    # Aceita as duas chaves para manter compatibilidade com versões antigas
    ip_salvo = str(config_data.get("ip_matriz") or config_data.get("ip") or "").strip()
    if ip_salvo:
        return ip_salvo, ler_senha_salva(config_data)

    ip_padrao = KUMO_IP_DEFAULT
    escolhido = [ip_padrao, ""]
    largura, altura = 470, 330

    root_ip = tk.Tk()
    root_ip.title(I18n.t("ip_title"))
    root_ip.configure(bg=tema.CAMPO)
    root_ip.resizable(False, False)

    # Aplica o ícone e força o foco no topo
    aplicar_icone(root_ip)
    root_ip.attributes("-topmost", True)
    root_ip.lift()
    root_ip.focus_force()

    root_ip.update_idletasks()
    pos_x = (root_ip.winfo_screenwidth() // 2) - (largura // 2)
    pos_y = (root_ip.winfo_screenheight() // 2) - (altura // 2)
    root_ip.geometry(f"{largura}x{altura}+{pos_x}+{pos_y}")
    root_ip.protocol("WM_DELETE_WINDOW", root_ip.destroy)

    def campo(**extra):
        return tk.Entry(
            root_ip,
            font=(tema.FONTE, 11),
            bg=tema.PAINEL,
            fg=tema.DESTAQUE,
            insertbackground=tema.TEXTO,
            bd=0,
            highlightthickness=1,
            highlightbackground=tema.BORDA,
            justify="center",
            width=28,
            **extra,
        )

    tk.Label(
        root_ip, text=I18n.t("ip_instruction"), fg=tema.DESTAQUE, bg=tema.CAMPO,
        font=(tema.FONTE, 11, "bold"),
    ).pack(pady=(15, 5))
    entry_ip = campo()
    entry_ip.insert(0, ip_padrao)
    entry_ip.pack(pady=(0, 10))

    tk.Label(
        root_ip, text=I18n.t("ip_password_label"), fg=tema.TEXTO_SECUNDARIO, bg=tema.CAMPO,
        font=(tema.FONTE, 10),
    ).pack(pady=(5, 5))
    entry_senha = campo(show="•")
    entry_senha.pack()

    lbl_status = tk.Label(root_ip, text="", fg=tema.TEXTO_SECUNDARIO, bg=tema.CAMPO,
                          font=(tema.FONTE, 9, "italic"), wraplength=largura - 40)
    lbl_status.pack(pady=(8, 0))

    entry_ip.focus_set()
    entry_ip.select_range(0, tk.END)

    def salvar_ip():
        valor = validar_endereco(entry_ip.get() or ip_padrao)
        if not valor:
            messagebox.showerror(
                I18n.t("msg_invalid_ip_title"), I18n.t("msg_invalid_ip_text"), parent=root_ip
            )
            entry_ip.focus_set()
            entry_ip.select_range(0, tk.END)
            return
        senha = entry_senha.get()

        # Testa antes de salvar: diferencia senha errada de matriz inacessível
        lbl_status.config(text=I18n.t("settings_conn_testing"), fg=tema.TEXTO_SECUNDARIO)
        root_ip.config(cursor="watch")
        root_ip.update()
        logging.info(I18n.t("log_init_testing_conn", ip=valor))
        codigo, detalhe = diagnosticar_conexao(valor, senha)
        root_ip.config(cursor="")
        nivel, texto = registrar_diagnostico(codigo, valor, detalhe)
        lbl_status.config(text=texto, fg=tema.SUCESSO if codigo == "ok" else tema.ERRO)

        if codigo != "ok" and not messagebox.askyesno(
            I18n.t("msg_check_title"),
            I18n.t("msg_check_save_anyway", problema=texto),
            icon="warning",
            parent=root_ip,
        ):
            return

        escolhido[:] = [valor, senha]
        salvar_config(ip_matriz=valor, senha_matriz=segredo.proteger(senha))
        root_ip.destroy()

    HoverButton(
        root_ip,
        text=I18n.t("btn_save_continue"),
        command=salvar_ip,
        bg_normal=tema.PAINEL,
        bg_hover=tema.HOVER,
        fg_normal=tema.TEXTO,
        fg_hover=tema.DESTAQUE,
        font=(tema.FONTE, 9, "bold"),
        padx=12,
        pady=6,
    ).pack(side="bottom", pady=14)

    root_ip.bind("<Return>", lambda event: salvar_ip())
    root_ip.mainloop()

    return escolhido[0], escolhido[1]


class AgendadorKumo64x64(tk.Tk):

    def __init__(self, idioma_atual="en_US", ip_matriz=None, senha_matriz=""):
        super().__init__()

        # UUID (e não o ID visual, que muda ao remover/reordenar) do item em edição
        self.uuid_em_edicao = None
        self.arquivo_config = ARQUIVO_CONFIG

        # Define o idioma ativo recebido da inicialização
        self.idioma_atual = idioma_atual

        # Define o título traduzido
        self.title(f"{self.tr('app_title')} - AjaSchedule {VERSAO}")

        aplicar_icone(self)
        # geometry antes de "zoomed": depois, desfaria a janela maximizada
        self.geometry("1350x800")
        self.minsize(1024, 680)
        try:
            self.state("zoomed")
        except Exception:
            pass
        self.configure(bg=tema.FUNDO)

        # Threads de rede nunca tocam no Tkinter: enfileiram callbacks que a
        # thread principal executa em _processar_fila_ui.
        self._fila_ui = queue.Queue()
        self._avisos_inicio = []  # mostrados depois que a janela abre

        # Define o IP recebido da inicialização (se não vier nenhum, usa o padrão)
        self.ip_matriz = ip_matriz if ip_matriz else KUMO_IP_DEFAULT
        self.senha_matriz = senha_matriz or ""


        self.config_frequencia = {"tipo": "recorrente", "dias": list(CODIGOS_DIAS)}

        self.origens_nomes = {}
        self.destinos_nomes = {}
        self.carregar_labels()

        self.destino_selecionado = None
        self.origem_selecionada = None
        self.hora_selecionada = "00"
        self.minuto_selecionado = "00"

        self.agendamentos = []
        self.agendador_ativo = True
        self._dia_exibido = datetime.now().strftime("%Y-%m-%d")

        self.img_logo = None
        self.carregar_logo()

        self.style = ttk.Style()
        temas_disponiveis = self.style.theme_names()
        for nome_tema_ttk in ("clam", "alt", "default"):
            if nome_tema_ttk in temas_disponiveis:
                try:
                    self.style.theme_use(nome_tema_ttk)
                    break
                except Exception:
                    pass

        # Visual das tabelas e barras de rolagem (definido em tema.py)
        tema.aplicar_estilo_ttk(self.style)

        self.navbar = tk.Frame(self, bg=tema.CAMPO, height=45)
        self.navbar.pack(fill="x", side="top")

        # Rodapé empacotado antes do conteúdo (expand) para nunca ser cortado
        self.footer_label = tk.Label(
            self,
            text=self.tr("footer_engineering_team"),
            font=(tema.FONTE, 10),
            bg=tema.FUNDO,
            fg=tema.TEXTO_FRACO,
        )
        self.footer_label.pack(side="bottom", fill="x", pady=(0, 5))

        self.botoes_nav = {}
        self.abas_frames = {}

        abas_config = [
            ("agendar", self.tr("tab_schedule")),
            ("monitor", self.tr("tab_monitor")),
            ("logs", self.tr("tab_logs")),
            ("config", self.tr("tab_config")),
        ]

        self.container_principal = tk.Frame(self, bg=tema.FUNDO)
        self.container_principal.pack(expand=True, fill="both")

        for key, titulo in abas_config:
            frame_aba = tk.Frame(self.container_principal, bg=tema.FUNDO)
            self.abas_frames[key] = frame_aba

            btn_frame = tk.Frame(self.navbar, bg=tema.CAMPO)
            btn_frame.pack(side="left")

            btn = tk.Button(
                btn_frame,
                text=titulo,
                font=(tema.FONTE, 13, "bold"),
                bg=tema.CAMPO,
                fg=tema.TEXTO_SECUNDARIO,
                activebackground=tema.CAMPO,
                activeforeground=tema.TEXTO,
                bd=0,
                padx=20,
                pady=10,
                cursor="hand2",
                command=lambda k=key: self.trocar_aba(k),
            )
            btn.pack(side="top")

            indicator = tk.Frame(btn_frame, bg=tema.CAMPO, height=3)
            indicator.pack(fill="x", side="bottom")

            btn.bind(
                "<Enter>", lambda e, b=btn, k=key: self._hover_nav(b, k, True)
            )
            btn.bind(
                "<Leave>", lambda e, b=btn, k=key: self._hover_nav(b, k, False)
            )

            self.botoes_nav[key] = {"button": btn, "indicator": indicator}

        self.tab_agendador = self.abas_frames["agendar"]
        self.tab_monitoramento = self.abas_frames["monitor"]
        self.tab_logs = self.abas_frames["logs"]
        self.tab_config = self.abas_frames["config"]

        # 1. Primeiro lê do JSON para self.agendamentos
        self.carregar_agendamentos()

        # 2. Constrói a interface e a Treeview (self.tree)
        self.criar_aba_agendador()
        self.criar_aba_monitoramento()
        self.criar_aba_logs()
        self.criar_aba_configuracoes()

        # 3. Chama explicitamente a função exata de atualizar e desenhar a tabela
        self.atualizar_tabela_e_agendamentos()

        # Checagem de conexão depois da aba de Logs existir, para aparecer nela
        self.testar_conexao_inicial()

        # 4. Ativa a aba inicial
        self.aba_ativa = None
        self.trocar_aba("agendar")

        # O agendador roda na thread da interface (via after) para não disputar
        # self.agendamentos com a UI; só o envio HTTP vai para uma thread separada.
        self.after(500, self.loop_agendador)
        self.after(100, self._processar_fila_ui)
        logging.info(self.tr("log_initialized"))

        for titulo, texto in self._avisos_inicio:
            self.after(300, lambda t=titulo, m=texto: messagebox.showwarning(t, m, parent=self))

    def tr(self, key, **kwargs):
        """Busca e traduz a chave com base no idioma ativo."""
        lang_dict = LOCALES.get(self.idioma_atual, LOCALES["en_US"])
        text = lang_dict.get(key, key)
        if kwargs:
            try:
                return text.format(**kwargs)
            except (KeyError, ValueError, IndexError, AttributeError):
                return text
        return text

    def testar_conexao_inicial(self):
        """
        Testa a matriz em segundo plano e registra no log se deu certo, se a
        falha foi de AUTENTICAÇÃO (senha) ou de CONEXÃO (rede/endereço).
        """
        ip, senha = self.ip_matriz, self.senha_matriz
        if getattr(self, "lbl_status_conexao", None):
            self.lbl_status_conexao.config(text=self.tr("settings_conn_testing"), fg=tema.TEXTO_SECUNDARIO)

        def worker():
            logging.info(self.tr("log_init_testing_conn", ip=ip))
            codigo, detalhe = diagnosticar_conexao(ip, senha)
            registrar_diagnostico(codigo, ip, detalhe)
            self._fila_ui.put(lambda: self._mostrar_status_conexao(codigo, detalhe))

        threading.Thread(target=worker, daemon=True).start()

    def _mostrar_status_conexao(self, codigo, detalhe=""):
        if not getattr(self, "lbl_status_conexao", None):
            return
        if codigo == "ok":
            texto, cor = self.tr("settings_conn_ok"), tema.SUCESSO
        elif codigo in (ErroAutenticacao.SENHA_NECESSARIA, ErroAutenticacao.SENHA_RECUSADA):
            texto, cor = self.tr("settings_conn_auth"), tema.ERRO
        elif codigo == "http":
            texto, cor = self.tr("settings_conn_http", status=detalhe), tema.ALERTA
        else:
            texto, cor = self.tr("settings_conn_fail"), tema.ERRO
        self.lbl_status_conexao.config(text=texto, fg=cor)

    def criar_aba_configuracoes(self):
        """Cria e configura o painel de configurações na aba correspondente."""
        frame_config = tk.Frame(self.tab_config, bg=tema.FUNDO)
        frame_config.pack(expand=True, fill="both", padx=20, pady=20)

        # --- SEÇÃO 1: CONFIGURAÇÃO DE IP DA MATRIZ KUMO ---
        frame_ip = tk.LabelFrame(
            frame_config,
            text=f" {self.tr('settings_net_config_title')} ",
            font=(tema.FONTE, 12, "bold"),
            fg=tema.DESTAQUE,
            bg=tema.PAINEL,
            bd=0,
            padx=15,
            pady=15,
        )
        frame_ip.pack(fill="x", pady=(0, 15))

        tk.Label(
            frame_ip,
            text=self.tr("settings_ip_label"),
            font=(tema.FONTE, 11, "bold"),
            fg=tema.TEXTO,
            bg=tema.PAINEL,
        ).pack(side="left", padx=(0, 10))

        self.entry_ip = tk.Entry(
            frame_ip,
            font=(tema.FONTE, 12),
            bg=tema.CAMPO,
            fg=tema.SUCESSO,
            bd=0,
            highlightthickness=1,
            highlightbackground=tema.BORDA,
            insertbackground=tema.TEXTO,
            width=20,
        )
        self.entry_ip.pack(side="left", padx=(0, 15))
        self.entry_ip.insert(0, self.ip_matriz)
        self.entry_ip.bind("<Return>", lambda e: self.salvar_configuracao_ip())

        tk.Label(
            frame_ip,
            text=self.tr("settings_password_label"),
            font=(tema.FONTE, 11, "bold"),
            fg=tema.TEXTO,
            bg=tema.PAINEL,
        ).pack(side="left", padx=(0, 10))

        self.entry_senha = tk.Entry(
            frame_ip,
            font=(tema.FONTE, 12),
            bg=tema.CAMPO,
            fg=tema.SUCESSO,
            bd=0,
            highlightthickness=1,
            highlightbackground=tema.BORDA,
            insertbackground=tema.TEXTO,
            width=16,
            show="•",
        )
        self.entry_senha.pack(side="left", padx=(0, 15))
        self.entry_senha.insert(0, self.senha_matriz)
        self.entry_senha.bind("<Return>", lambda e: self.salvar_configuracao_ip())

        btn_salvar_ip = HoverButton(
            frame_ip,
            text=self.tr("settings_btn_save_ip"),
            bg_normal=tema.DESTAQUE,
            bg_hover=tema.DESTAQUE_HOVER,
            fg_normal=tema.TEXTO_SOBRE_DESTAQUE,
            fg_hover=tema.TEXTO_SOBRE_DESTAQUE,
            font=(tema.FONTE, 10, "bold"),
            padx=12,
            pady=4,
            command=self.salvar_configuracao_ip,
        )
        btn_salvar_ip.pack(side="left")

        self.lbl_status_ip = tk.Label(
            frame_ip,
            text=f"{self.tr('settings_ip_in_use')} {self.ip_matriz}",
            font=(tema.FONTE, 10, "italic"),
            fg=tema.TEXTO_SECUNDARIO,
            bg=tema.PAINEL,
        )
        self.lbl_status_ip.pack(side="right", padx=10)

        self.lbl_status_conexao = tk.Label(
            frame_ip, text="", font=(tema.FONTE, 10, "bold"), fg=tema.TEXTO_SECUNDARIO, bg=tema.PAINEL,
        )
        self.lbl_status_conexao.pack(side="right", padx=10)

        # --- IDIOMA (aplicado na próxima abertura) ---
        frame_idioma = tk.Frame(frame_config, bg=tema.PAINEL, padx=15, pady=10)
        frame_idioma.pack(fill="x", pady=(0, 15))
        tk.Label(
            frame_idioma,
            text=self.tr("settings_language_label"),
            font=(tema.FONTE, 11, "bold"),
            fg=tema.TEXTO,
            bg=tema.PAINEL,
        ).pack(side="left", padx=(0, 10))

        for codigo, nome in (("pt_BR", "Português"), ("en_US", "English"), ("es_ES", "Español")):
            ativo = codigo == self.idioma_atual
            HoverButton(
                frame_idioma,
                text=nome,
                bg_normal=tema.DESTAQUE if ativo else tema.CAMPO,
                bg_hover=tema.DESTAQUE_HOVER if ativo else tema.HOVER,
                fg_normal=tema.TEXTO_SOBRE_DESTAQUE if ativo else tema.TEXTO,
                fg_hover=tema.TEXTO_SOBRE_DESTAQUE if ativo else tema.DESTAQUE,
                font=(tema.FONTE, 10, "bold"),
                padx=10,
                pady=3,
                command=lambda c=codigo: self.alterar_idioma(c),
            ).pack(side="left", padx=3)

        # --- SEÇÃO 2: RÓTULOS DAS PORTAS (64 ENTRADAS E 64 SAÍDAS) ---
        frame_listas = tk.Frame(frame_config, bg=tema.FUNDO)
        frame_listas.pack(fill="both", expand=True)

        frame_origens = tk.LabelFrame(
            frame_listas,
            text=f" {self.tr('settings_inputs_title')} ",
            font=(tema.FONTE, 11, "bold"),
            fg=tema.DESTAQUE,
            bg=tema.PAINEL,
            bd=0,
            padx=10,
            pady=10,
        )
        frame_origens.pack(side="left", fill="both", expand=True, padx=(0, 10))

        frame_destinos = tk.LabelFrame(
            frame_listas,
            text=f" {self.tr('settings_outputs_title')} ",
            font=(tema.FONTE, 11, "bold"),
            fg=tema.DESTAQUE,
            bg=tema.PAINEL,
            bd=0,
            padx=10,
            pady=10,
        )
        frame_destinos.pack(
            side="right", fill="both", expand=True, padx=(10, 0)
        )

        self._criar_lista_gerenciador_64(
            frame_origens, self.origens_nomes, "Origem"
        )
        self._criar_lista_gerenciador_64(
            frame_destinos, self.destinos_nomes, "Destino"
        )


    def carregar_labels(self):
        dados = {}
        try:
            dados = persistencia.ler_json(JSON_LABELS_FILE, {}, dict)
        except persistencia.ArquivoCorrompido as err:
            logging.error(f"Falha ao carregar rótulos ({err.erro}); cópia preservada em {err.backup}")

        def normalizar(bruto, padrao):
            # Aceita dicionário {"1": "nome"} ou lista ["nome1", "nome2", ...]
            if isinstance(bruto, list):
                bruto = {i: nome for i, nome in enumerate(bruto, start=1)}
            if not isinstance(bruto, dict):
                bruto = {}
            nomes = {}
            for i in range(1, 65):
                nome = bruto.get(str(i)) or bruto.get(i) or padrao[i]
                nomes[i] = obter_nome_porta(str(nome).strip()) or obter_nome_porta(padrao[i])
            return nomes

        self.origens_nomes = normalizar(dados.get("origens"), ORIGENS_NOMES_DEFAULT)
        self.destinos_nomes = normalizar(dados.get("destinos"), DESTINOS_NOMES_DEFAULT)

    def salvar_labels(self):
        def para_disco(nomes, padrao):
            # Rótulo não editado é salvo como chave de tradução, para
            # acompanhar o idioma se ele for trocado depois.
            return {
                str(i): padrao[i] if nome == obter_nome_porta(padrao[i]) else nome
                for i, nome in nomes.items()
            }

        try:
            persistencia.salvar_json(JSON_LABELS_FILE, {
                "origens": para_disco(self.origens_nomes, ORIGENS_NOMES_DEFAULT),
                "destinos": para_disco(self.destinos_nomes, DESTINOS_NOMES_DEFAULT),
            })
        except OSError as e:
            logging.error(f"Falha ao salvar rótulos no disco: {e}")

    def trocar_aba(self, chave_aba):
        if self.aba_ativa == chave_aba:
            return

        for k, f in self.abas_frames.items():
            f.pack_forget()

        self.abas_frames[chave_aba].pack(expand=True, fill="both")
        self.aba_ativa = chave_aba

        for k, item in self.botoes_nav.items():
            if k == chave_aba:
                item["button"].configure(fg=tema.DESTAQUE)
                item["indicator"].configure(bg=tema.DESTAQUE)
            else:
                item["button"].configure(fg=tema.TEXTO_SECUNDARIO)
                item["indicator"].configure(bg=tema.CAMPO)

    def _hover_nav(self, btn, key, entrada):
        if key != self.aba_ativa:
            btn.configure(fg=tema.TEXTO if entrada else tema.TEXTO_SECUNDARIO)

    def carregar_logo(self):
        caminho_logo = resource_path("logo.png")
        if os.path.exists(caminho_logo):
            try:
                self.img_logo = ImageTk.PhotoImage(preparar_logo(Image.open(caminho_logo)))
            except Exception as e:
                logging.error(f"Erro ao carregar imagem da logo: {e}")
                self.img_logo = None

    def carregar_agendamentos(self):
        try:
            dados = persistencia.ler_json(JSON_AGENDAMENTOS_FILE, [], list)
        except persistencia.ArquivoCorrompido as err:
            # Não começa com a lista vazia em silêncio: o próximo save apagaria
            # tudo. O arquivo original fica preservado com outro nome.
            logging.error(f"agendamentos.json ilegível ({err.erro}); cópia preservada em {err.backup}")
            self._avisos_inicio.append((
                self.tr("msg_schedules_corrupted_title"),
                self.tr("msg_schedules_corrupted_text", backup=err.backup or "-"),
            ))
            dados = []

        self.agendamentos = []
        houve_alteracao = False
        for item in dados:
            try:
                item["destino_num"] = int(item["destino_num"])
                item["origem_num"] = int(item["origem_num"])
                if not (1 <= item["destino_num"] <= 64 and 1 <= item["origem_num"] <= 64):
                    raise ValueError("porta fora de 1..64")
                str(item["horario"])
            except (KeyError, TypeError, ValueError) as err:
                logging.error(f"Agendamento inválido ignorado ({err}): {item!r}")
                houve_alteracao = True
                continue
            if not item.get("uuid"):
                item["uuid"] = str(uuid.uuid4())
                houve_alteracao = True
            item.setdefault("destino_nome", "")
            item.setdefault("origem_nome", "")
            item.setdefault("frequencia", "")
            self.agendamentos.append(item)

        # IDs visuais em sequência (1, 2, 3...)
        for idx, item in enumerate(self.agendamentos, start=1):
            if item.get("id") != idx:
                item["id"] = idx
                houve_alteracao = True

        if houve_alteracao:
            self.salvar_agendamentos()

    def salvar_agendamentos(self):
        try:
            persistencia.salvar_json(JSON_AGENDAMENTOS_FILE, self.agendamentos)
        except OSError as e:
            logging.error(f"Falha ao salvar agendamentos no disco: {e}")
            messagebox.showerror(self.tr("error"), f"{self.tr('msg_schedules_save_failed')}\n{e}", parent=self)

    def definir_horario_atual(self):
        agora = time.localtime()
        self.hora_selecionada = f"{agora.tm_hour:02d}"
        self.minuto_selecionado = f"{agora.tm_min:02d}"
        self.btn_hora.config(text=f"{self.hora_selecionada} h")
        self.btn_minuto.config(text=f"{self.minuto_selecionado} m")

    def redefinir_campos_interface(self):
        self.btn_destino.config(
            text=self.tr("placeholder_select_destination")
        )
        self.btn_origem.config(text=self.tr("placeholder_select_source"))

        txt_freq = self.formatar_texto_frequencia(
            self.config_frequencia.get("dias", [])
        )
        self.btn_dias.config(text=txt_freq)

        self.btn_hora.config(text=f"00 {self.tr('unit_hours')}")
        self.btn_minuto.config(text=f"00 {self.tr('unit_minutes')}")

    def resetar_formulario(self):
        self.destino_selecionado = None
        self.origem_selecionada = None
        self.hora_selecionada = "00"
        self.minuto_selecionado = "00"
        self.config_frequencia = {"tipo": "recorrente", "dias": list(CODIGOS_DIAS)}
        self.uuid_em_edicao = None
        self.btn_add.config(text=self.tr("btn_add_schedule_action"))
        self.redefinir_campos_interface()

    def _definir_destino(self, valor):
        self.destino_selecionado = valor
        self.btn_destino.config(
            text=valor if valor else self.tr("placeholder_select_destination")
        )

    def _definir_origem(self, valor):
        self.origem_selecionada = valor
        self.btn_origem.config(
            text=valor if valor else self.tr("placeholder_select_source")
        )

    def _definir_hora(self, valor):
        hora_num = sanitizar_tempo(valor)
        self.hora_selecionada = hora_num
        self.btn_hora.config(text=f"{hora_num} {self.tr('unit_hours')}")

    def _definir_minuto(self, valor):
        minuto_num = sanitizar_tempo(valor)
        self.minuto_selecionado = minuto_num
        self.btn_minuto.config(text=f"{minuto_num} {self.tr('unit_minutes')}")

    def criar_aba_agendador(self):
        topo_frame = tk.Frame(self.tab_agendador, bg=tema.FUNDO)
        topo_frame.pack(fill="x", pady=(18, 8))

        if self.img_logo:
            lbl = tk.Label(topo_frame, image=self.img_logo, bg=tema.FUNDO)
            lbl.pack()
        else:
            lbl = tk.Label(
                topo_frame,
                text="AjaSchedule",
                font=(tema.FONTE, 18, "bold"),
                bg=tema.FUNDO,
                fg=tema.TEXTO,
            )
            lbl.pack()

        frame_top = tk.LabelFrame(
            self.tab_agendador,
            text=f" {self.tr('frame_new_schedule')} ",
            font=(tema.FONTE, 13, "bold"),
            fg=tema.DESTAQUE,
            bg=tema.PAINEL,
            bd=0,
            padx=15,
            pady=15,
        )
        frame_top.pack(fill="x", padx=20, pady=10)

        tk.Label(
            frame_top,
            text=self.tr("lbl_destination"),
            bg=tema.PAINEL,
            fg=tema.TEXTO,
            font=(tema.FONTE, 11, "bold"),
        ).grid(row=0, column=0, padx=5, pady=5, sticky="e")

        self.btn_destino = HoverButton(
            frame_top,
            text=self.tr("placeholder_select_destination"),
            bg_normal=tema.CAMPO,
            bg_hover=tema.HOVER,
            fg_normal=tema.DESTAQUE,
            fg_hover=tema.DESTAQUE,
            font=(tema.FONTE, 11, "bold"),
            width=22,
            pady=4,
            command=self.abrir_seletor_destino,
        )
        self.btn_destino.grid(row=0, column=1, padx=5, pady=5)

        tk.Label(
            frame_top,
            text=self.tr("lbl_source"),
            bg=tema.PAINEL,
            fg=tema.TEXTO,
            font=(tema.FONTE, 11, "bold"),
        ).grid(row=0, column=2, padx=5, pady=5, sticky="e")

        self.btn_origem = HoverButton(
            frame_top,
            text=self.tr("placeholder_select_source"),
            bg_normal=tema.CAMPO,
            bg_hover=tema.HOVER,
            fg_normal=tema.DESTAQUE,
            fg_hover=tema.DESTAQUE,
            font=(tema.FONTE, 11, "bold"),
            width=22,
            pady=4,
            command=self.abrir_seletor_origem,
        )
        self.btn_origem.grid(row=0, column=3, padx=5, pady=5)

        tk.Label(
            frame_top,
            text=self.tr("lbl_frequency"),
            bg=tema.PAINEL,
            fg=tema.TEXTO,
            font=(tema.FONTE, 11, "bold"),
        ).grid(row=0, column=4, padx=5, pady=5, sticky="e")

        self.btn_dias = HoverButton(
            frame_top,
            text=self.formatar_texto_frequencia(
                self.config_frequencia.get("dias", [])
            ),
            bg_normal=tema.CAMPO,
            bg_hover=tema.HOVER,
            fg_normal=tema.DESTAQUE,
            fg_hover=tema.DESTAQUE,
            font=(tema.FONTE, 11, "bold"),
            padx=8,
            pady=4,
            command=self.abrir_seletor_dias,
        )
        self.btn_dias.grid(row=0, column=5, padx=5, pady=5)

        tk.Label(
            frame_top,
            text=self.tr("lbl_time"),
            bg=tema.PAINEL,
            fg=tema.TEXTO,
            font=(tema.FONTE, 11, "bold"),
        ).grid(row=0, column=6, padx=5, pady=5, sticky="e")

        frame_horario = tk.Frame(frame_top, bg=tema.PAINEL)
        frame_horario.grid(row=0, column=7, padx=5, pady=5)

        self.btn_hora = HoverButton(
            frame_horario,
            text=f"00 {self.tr('unit_hours')}",
            bg_normal=tema.CAMPO,
            bg_hover=tema.HOVER,
            fg_normal=tema.DESTAQUE,
            fg_hover=tema.DESTAQUE,
            font=(tema.FONTE, 11, "bold"),
            width=5,
            pady=4,
            command=self.abrir_seletor_hora,
        )
        self.btn_hora.pack(side="left")

        tk.Label(
            frame_horario,
            text=":",
            bg=tema.PAINEL,
            fg=tema.TEXTO,
            font=(tema.FONTE, 12, "bold"),
        ).pack(side="left", padx=2)

        self.btn_minuto = HoverButton(
            frame_horario,
            text=f"00 {self.tr('unit_minutes')}",
            bg_normal=tema.CAMPO,
            bg_hover=tema.HOVER,
            fg_normal=tema.DESTAQUE,
            fg_hover=tema.DESTAQUE,
            font=(tema.FONTE, 11, "bold"),
            width=5,
            pady=4,
            command=self.abrir_seletor_minuto,
        )
        self.btn_minuto.pack(side="left", padx=(0, 5))

        btn_agora = HoverButton(
            frame_horario,
            text=self.tr("btn_now"),
            bg_normal=tema.HOVER,
            bg_hover=tema.HOVER_FORTE,
            fg_normal=tema.DESTAQUE,
            fg_hover=tema.TEXTO,
            font=(tema.FONTE, 11, "bold"),
            padx=4,
            pady=4,
            command=self.definir_horario_atual,
        )
        btn_agora.pack(side="left")

        self.btn_add = HoverButton(
            frame_top,
            text=self.tr("btn_add_schedule_action"),
            bg_normal=tema.DESTAQUE,
            bg_hover=tema.DESTAQUE_HOVER,
            fg_normal=tema.TEXTO_SOBRE_DESTAQUE,
            fg_hover=tema.TEXTO_SOBRE_DESTAQUE,
            font=(tema.FONTE, 11, "bold"),
            padx=14,
            pady=5,
            command=self.adicionar_agendamento,
        )
        self.btn_add.grid(row=0, column=8, padx=15, pady=5)
        self.btn_add.bind(
            "<Return>", lambda event: self.adicionar_agendamento()
        )

        # Container Isolado para Tabela e Scrollbar
        frame_tabela = tk.Frame(self.tab_agendador, bg=tema.FUNDO)
        frame_tabela.pack(expand=True, fill="both", padx=20, pady=(0, 5))

        cols = ("ID", "Destino", "Origem", "Frequencia", "Horario", "Status")
        self.tree = ttk.Treeview(
            frame_tabela,
            columns=cols,
            show="headings",
            height=10,
            selectmode="extended",
        )

        # Configuração dos cabeçalhos das colunas
        self.tree.heading("ID", text="ID")
        self.tree.heading("Destino", text=self.tr("col_destination"))
        self.tree.heading("Origem", text=self.tr("col_source"))
        self.tree.heading("Frequencia", text=self.tr("col_frequency"))
        self.tree.heading("Horario", text=self.tr("col_time"))
        self.tree.heading("Status", text=self.tr("col_status"))

        # Configuração das larguras e alinhamentos
        self.tree.column("ID", width=50, minwidth=40, anchor="center", stretch=False)
        self.tree.column("Destino", width=260, minwidth=160, anchor="w")
        self.tree.column("Origem", width=260, minwidth=160, anchor="w")
        self.tree.column("Frequencia", width=230, minwidth=150, anchor="center")
        self.tree.column("Horario", width=100, minwidth=90, anchor="center", stretch=False)
        self.tree.column("Status", width=190, minwidth=170, anchor="center", stretch=False)

        scrollbar = ttk.Scrollbar(
            frame_tabela, orient="vertical", command=self.tree.yview
        )
        self.tree.configure(yscrollcommand=scrollbar.set)

        self.tree.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")

        self.tree.bind(
            "<Double-1>", lambda event: self.carregar_agendamento_para_edicao()
        )

        self.tree.bind("<Delete>", lambda event: self.remover_agendamento())
        self.tree.bind("<BackSpace>", lambda event: self.remover_agendamento())

        # RODAPÉ COM OS BOTÕES DE AÇÃO
        frame_botoes_acoes = tk.Frame(self.tab_agendador, bg=tema.FUNDO)
        frame_botoes_acoes.pack(fill="x", padx=20, pady=(0, 15))

        self.btn_editar = HoverButton(
            frame_botoes_acoes,
            text=self.tr("btn_edit_selected"),
            bg_normal=tema.PAINEL,
            bg_hover=tema.HOVER,
            fg_normal=tema.TEXTO,
            fg_hover=tema.TEXTO,
            font=(tema.FONTE, 10, "bold"),
            padx=15,
            pady=5,
            command=self.carregar_agendamento_para_edicao,
        )
        self.btn_editar.pack(side="left", padx=(0, 5))

        self.btn_remover = HoverButton(
            frame_botoes_acoes,
            text=self.tr("btn_remove_selected"),
            bg_normal=tema.PERIGO,
            bg_hover=tema.PERIGO_HOVER,
            fg_normal=tema.TEXTO,
            fg_hover=tema.TEXTO,
            font=(tema.FONTE, 10, "bold"),
            padx=15,
            pady=5,
            command=self.remover_agendamento,
        )
        self.btn_remover.pack(side="left", padx=5)

        self.btn_executar = HoverButton(
            frame_botoes_acoes,
            text=self.tr("btn_run_now"),
            bg_normal=tema.DESTAQUE,
            bg_hover=tema.DESTAQUE_HOVER,
            fg_normal=tema.TEXTO_SOBRE_DESTAQUE,
            fg_hover=tema.TEXTO_SOBRE_DESTAQUE,
            font=(tema.FONTE, 10, "bold"),
            padx=15,
            pady=5,
            command=self.forcar_execucao_agora,
        )
        self.btn_executar.pack(side="right", padx=(5, 0))

    def carregar_agendamento_para_edicao(self):
        selected_items = self.tree.selection()
        if not selected_items:
            messagebox.showwarning(
                self.tr("msg_select_item_title"),
                self.tr("msg_select_item_edit")
            )
            return

        # O iid da linha é o UUID do agendamento (estável; o ID visual muda)
        agendamento = self._buscar_por_uuid(selected_items[0])
        if not agendamento:
            return

        self.uuid_em_edicao = agendamento["uuid"]

        self.destino_selecionado = f"[{agendamento['destino_num']:02d}] {agendamento['destino_nome']}"
        self.origem_selecionada = f"[{agendamento['origem_num']:02d}] {agendamento['origem_nome']}"

        horario_partes = agendamento["horario"].split(":")
        self.hora_selecionada = sanitizar_tempo(horario_partes[0])
        self.minuto_selecionado = sanitizar_tempo(horario_partes[1])

        if agendamento.get("tipo") == "unico":
            self.config_frequencia = {
                "tipo": "unico",
                "data": agendamento.get("data_unica", "")
            }
        else:
            self.config_frequencia = {
                "tipo": "recorrente",
                "dias": agendamento.get("dias_lista", [])
            }

        self.redefinir_campos_interface()
        self.btn_add.config(text=self.tr("btn_save_changes"))

        self.after(150, self.abrir_seletor_destino)

    def _buscar_por_uuid(self, item_uuid):
        return next((a for a in self.agendamentos if a.get("uuid") == item_uuid), None)

    @staticmethod
    def _lista_portas(nomes):
        return [f"[{porta:02d}] {nome}" for porta, nome in sorted(nomes.items())]

    def abrir_seletor_destino(self):
        def callback_confirmar(valor):
            if valor is not None:
                self._definir_destino(valor)
                self.after(120, self.abrir_seletor_origem)

        def callback_cancelar():
            self.resetar_formulario()

        SeletorCanalPopup(
            self,
            "destino",
            self._lista_portas(self.destinos_nomes),
            callback_confirmar,
            callback_cancelar=callback_cancelar,
            valor_inicial=self.destino_selecionado
        )

    def abrir_seletor_origem(self):
        def callback_confirmar(valor):
            if valor is not None:
                self._definir_origem(valor)
                self.after(120, self.abrir_seletor_dias)

        def callback_cancelar():
            self.resetar_formulario()

        SeletorCanalPopup(
            self,
            "origem",
            self._lista_portas(self.origens_nomes),
            callback_confirmar,
            callback_cancelar=callback_cancelar,
            valor_inicial=self.origem_selecionada
        )

    def abrir_seletor_dias(self):
        def callback_confirmar(nova_config):
            if nova_config is not None:
                self.atualizar_config_frequencia(nova_config)
                self.after(120, self.abrir_seletor_hora)

        def callback_cancelar():
            self.resetar_formulario()

        if self.uuid_em_edicao is None:
            if not getattr(self, "config_frequencia", None) or not self.config_frequencia.get("dias"):
                self.config_frequencia = {
                    "tipo": "recorrente",
                    "dias": list(CODIGOS_DIAS)
                }

        SeletorDiasPopup(
            self,
            self.config_frequencia,
            callback_confirmar,
            callback_cancelar=callback_cancelar
        )

    def abrir_seletor_hora(self):
        def callback_confirmar(valor):
            if valor is not None:
                self._definir_hora(valor)
                self.after(120, self.abrir_seletor_minuto)

        def callback_cancelar():
            self.resetar_formulario()

        val_sanitizado = sanitizar_tempo(getattr(self, "hora_selecionada", "00"))
        valor_ini = f"{val_sanitizado} {self.tr('unit_hours_plural')}"
        horas_traduzidas = [f"{h:02d} {self.tr('unit_hours_plural')}" for h in range(24)]

        SeletorCanalPopup(
            self,
            "hora",
            horas_traduzidas,
            callback_confirmar,
            callback_cancelar=callback_cancelar,
            valor_inicial=valor_ini
        )

    def abrir_seletor_minuto(self):
        def callback_confirmar(valor):
            if valor is not None:
                self._definir_minuto(valor)
                self.after(50, lambda: self.btn_add.focus_set())

        def callback_cancelar():
            self.resetar_formulario()

        val_sanitizado = sanitizar_tempo(self.minuto_selecionado)
        valor_ini = f"{val_sanitizado} {self.tr('unit_minutes_plural')}"
        minutos_traduzidos = [f"{m:02d} {self.tr('unit_minutes_plural')}" for m in range(60)]

        SeletorCanalPopup(
            self,
            "minuto",
            minutos_traduzidos,
            callback_confirmar,
            callback_cancelar=callback_cancelar,
            valor_inicial=valor_ini
        )

    def atualizar_config_frequencia(self, nova_config):
        self.config_frequencia = nova_config
        txt = self.formatar_texto_frequencia(nova_config)
        self.btn_dias.config(text=txt)

    def formatar_texto_frequencia(self, config_freq):
        if isinstance(config_freq, dict):
            # Aceita tanto 'unico' quanto 'unica'
            if config_freq.get("tipo") in ("unico", "unica"):
                return self.tr("freq_once")
            config_freq = config_freq.get("dias", [])

        if isinstance(config_freq, (list, set, tuple)) and len(config_freq) == 7:
            return self.tr("freq_everyday")

        if config_freq in ("Todos os Dias", "Every Day"):
            return self.tr("freq_everyday")

        if config_freq in ("Apenas Uma Vez", "Once Only", "Single Date"):
            return self.tr("freq_once")

        dias_map = {
            "Segunda-feira": "day_monday", "Terça-feira": "day_tuesday",
            "Quarta-feira": "day_wednesday", "Quinta-feira": "day_thursday",
            "Sexta-feira": "day_friday", "Sábado": "day_saturday", "Domingo": "day_sunday",
            "Monday": "day_monday", "Tuesday": "day_tuesday",
            "Wednesday": "day_wednesday", "Thursday": "day_thursday",
            "Friday": "day_friday", "Saturday": "day_saturday", "Sunday": "day_sunday",
            "seg": "day_mon_short", "ter": "day_tue_short",
            "qua": "day_wed_short", "qui": "day_thu_short",
            "sex": "day_fri_short", "sab": "day_sat_short", "sáb": "day_sat_short", "dom": "day_sun_short",
            "mon": "day_mon_short", "tue": "day_tue_short",
            "wed": "day_wed_short", "thu": "day_thu_short",
            "fri": "day_fri_short", "sat": "day_sat_short", "sun": "day_sun_short"
        }

        if isinstance(config_freq, str) and "," in config_freq:
            config_freq = [d.strip() for d in config_freq.split(",")]

        if isinstance(config_freq, (list, set, tuple)):
            dias_traduzidos = []
            for d in config_freq:
                d_str = str(d).strip()
                chave_map = dias_map.get(d_str) or dias_map.get(d_str.lower())
                if chave_map:
                    dias_traduzidos.append(self.tr(chave_map))
                else:
                    dias_traduzidos.append(d_str)
            return ", ".join(dias_traduzidos)

        if isinstance(config_freq, str):
            chave_map = dias_map.get(config_freq) or dias_map.get(config_freq.lower())
            if chave_map:
                return self.tr(chave_map)

        return str(config_freq)
    
    def adicionar_agendamento(self):
        try:
            # 1. Validação de seleção de Destino e Origem
            if not getattr(self, "destino_selecionado", None):
                messagebox.showwarning(
                    self.tr("msg_select_item_title"), 
                    self.tr("placeholder_select_destination")
                )
                return

            if not getattr(self, "origem_selecionada", None):
                messagebox.showwarning(
                    self.tr("msg_select_item_title"), 
                    self.tr("placeholder_select_source")
                )
                return

            # 2. Validação de Horário e Frequência
            if not getattr(self, "hora_selecionada", None) or not getattr(self, "minuto_selecionado", None):
                messagebox.showwarning(
                    self.tr("msg_select_item_title"), 
                    self.tr("title_select_hour")
                )
                return

            if not getattr(self, "config_frequencia", None):
                messagebox.showwarning(
                    self.tr("msg_select_item_title"), 
                    self.tr("header_freq_routine")
                )
                return

            # Item em edição removido nesse meio-tempo (ex.: evento único executado)
            if self.uuid_em_edicao is not None and not self._buscar_por_uuid(self.uuid_em_edicao):
                messagebox.showwarning(
                    self.tr("msg_select_item_title"), self.tr("msg_schedule_not_found")
                )
                self.resetar_formulario()
                return

            # 3. Extração dos índices numéricos de Destino e Origem
            m_dest = re.search(r"\[(\d+)\]", str(self.destino_selecionado))
            m_orig = re.search(r"\[(\d+)\]", str(self.origem_selecionada))

            dest_num = int(m_dest.group(1)) if m_dest else 1
            orig_num = int(m_orig.group(1)) if m_orig else 1

            dest_nome = self.destinos_nomes.get(dest_num, f"Destino {dest_num:02d}")
            orig_nome = self.origens_nomes.get(orig_num, f"Origem {orig_num:02d}")

            # 4. Formatação de tempo e frequência
            hora_fmt = sanitizar_tempo(self.hora_selecionada)
            minuto_fmt = sanitizar_tempo(self.minuto_selecionado)
            horario = f"{hora_fmt}:{minuto_fmt}:00"

            frequencia_fmt = self.formatar_texto_frequencia(self.config_frequencia)

            tipo_agendamento = self.config_frequencia.get("tipo", "recorrente")
            dias_lista = self.config_frequencia.get("dias", []) if tipo_agendamento == "recorrente" else []
            data_unica = self.config_frequencia.get("data", "") if tipo_agendamento == "unico" else ""

            # Sem estas validações o agendamento era salvo mas nunca disparava
            if tipo_agendamento == "unico":
                data_normalizada = normalizar_data(data_unica)
                if not data_normalizada:
                    messagebox.showwarning(
                        self.tr("msg_select_item_title"),
                        self.tr("msg_invalid_date", data=data_unica),
                    )
                    return
                data_unica = data_normalizada
                # Data/horário já passados: seria salvo mas nunca dispararia
                if evento_unico_expirado(data_unica, horario):
                    a, m, d = data_unica.split("-")
                    messagebox.showwarning(
                        self.tr("msg_select_item_title"),
                        self.tr("msg_date_in_past", data=f"{d}/{m}/{a}", hora=horario[:5]),
                    )
                    return
            elif not normalizar_dias(dias_lista):
                messagebox.showwarning(
                    self.tr("msg_select_item_title"),
                    self.tr("msg_no_days_selected"),
                )
                return

            # Mesmo destino, mesmo horário, dia em comum: provável engano
            conflitos = agendamentos_conflitantes(
                {"destino_num": dest_num, "horario": horario, "tipo": tipo_agendamento,
                 "dias_lista": dias_lista, "data_unica": data_unica},
                self.agendamentos,
                ignorar_uuid=self.uuid_em_edicao,
            )
            if conflitos:
                lista = "\n".join(
                    f"• ID {c['id']}: {c['horario'][:5]} -> [{c['origem_num']:02d}] {c.get('origem_nome', '')}"
                    for c in conflitos
                )
                if not messagebox.askyesno(
                    self.tr("msg_conflict_title"),
                    self.tr("msg_conflict_text", dest=f"[{dest_num:02d}] {dest_nome}", lista=lista),
                    icon="warning",
                ):
                    return

            str_time_at = self.tr("log_time_at")

            # 5. Fluxo de Edição ou Criação
            if self.uuid_em_edicao is not None:
                item = self._buscar_por_uuid(self.uuid_em_edicao)
                if item:
                    # Dados anteriores
                    ant_dest = f"[{item['destino_num']:02d}] {item['destino_nome']}"
                    ant_orig = f"[{item['origem_num']:02d}] {item['origem_nome']}"
                    ant_freq = item.get("frequencia", "")
                    ant_hora = item.get("horario", "")
                    
                    time_old_str = f"{ant_freq} {ant_hora}"

                    # Novos dados
                    novo_dest = f"[{dest_num:02d}] {dest_nome}"
                    novo_orig = f"[{orig_num:02d}] {orig_nome}"
                    time_new_str = f"{frequencia_fmt} {horario}"

                    if "uuid" not in item or not item["uuid"]:
                        item["uuid"] = str(uuid.uuid4())

                    horario_mudou = item.get("horario") != horario or item.get("frequencia") != frequencia_fmt

                    item.update({
                        "destino_num": dest_num,
                        "destino_nome": dest_nome,
                        "origem_num": orig_num,
                        "origem_nome": orig_nome,
                        "tipo": tipo_agendamento,
                        "dias_lista": list(dias_lista),
                        "data_unica": data_unica,
                        "frequencia": frequencia_fmt,
                        "horario": horario,
                        "ultimo_dia_executado": "" if horario_mudou else item.get("ultimo_dia_executado", ""),
                    })

                    # Log de Atualização (Protegido contra exceções de formatação)
                    try:
                        msg_log = self.tr(
                            "log_routine_updated",
                            id=str(item["id"]),
                            uuid=str(item["uuid"])[:8],
                            dest_old=ant_dest,
                            src_old=ant_orig,
                            time_at=str_time_at,
                            time_old=time_old_str,
                            dest_new=novo_dest,
                            src_new=novo_orig,
                            time_new=time_new_str
                        )
                        logging.info(msg_log)
                    except Exception as log_err:
                        logging.warning(f"Falha ao gerar log de edição: {log_err}")
            else:
                # Criação de novo agendamento
                item_id = max([a["id"] for a in self.agendamentos], default=0) + 1
                item_uuid = str(uuid.uuid4())

                item_data = {
                    "id": item_id,
                    "uuid": item_uuid,
                    "destino_num": dest_num,
                    "destino_nome": dest_nome,
                    "origem_num": orig_num,
                    "origem_nome": orig_nome,
                    "tipo": tipo_agendamento,
                    "dias_lista": list(dias_lista),
                    "data_unica": data_unica,
                    "frequencia": frequencia_fmt,
                    "horario": horario,
                    "ultimo_dia_executado": "",
                }

                self.agendamentos.append(item_data)

                # Log de Criação (Protegido contra exceções de formatação)
                try:
                    str_dest = f"[{dest_num:02d}] {dest_nome}"
                    str_orig = f"[{orig_num:02d}] {orig_nome}"

                    msg_log = self.tr(
                        "log_routine_added",
                        id=str(item_id),
                        uuid=str(item_uuid)[:8],
                        dest=str_dest,
                        src=str_orig,
                        time_at=str_time_at,
                        time=horario,
                        freq=frequencia_fmt
                    )
                    logging.info(msg_log)
                except Exception as log_err:
                    logging.warning(f"Falha ao gerar log de criação: {log_err}")

            # 6. Finalização e persistência
            self.salvar_agendamentos()
            self.atualizar_tabela_e_agendamentos()
            self.atualizar_painel_monitoramento()
            self.resetar_formulario()

        except Exception as e:
            logging.error(f"Erro inesperado ao salvar agendamento: {e}", exc_info=True)
            messagebox.showerror(
                self.tr("titulo_erro"),
                f"{self.tr('msg_schedule_save_error')}\n{type(e).__name__}: {e}"
            )

    def remover_agendamento(self, item_ids=None):
        # Se for um evento enviado pelo Tkinter (.bind do teclado), ignora o objeto Event
        if hasattr(item_ids, "widget") or type(item_ids).__name__ == "Event":
            item_ids = None

        str_time_at = self.tr("log_time_at")

        # =========================================================================
        # CASO 1: Remoção direta via código (ex: passando ID, UUID ou lista deles)
        # =========================================================================
        if item_ids is not None:
            if isinstance(item_ids, (int, str)):
                item_ids = [item_ids]

            for id_ou_uuid in item_ids:
                # Procura o item tanto por ID numérico quanto por UUID
                item_removido = next(
                    (a for a in self.agendamentos if str(a.get("id")) == str(id_ou_uuid) or str(a.get("uuid")) == str(id_ou_uuid)),
                    None
                )
                if item_removido:
                    target_uuid = item_removido.get("uuid", "")
                    str_dest = f"[{item_removido['destino_num']:02d}] {item_removido['destino_nome']}"
                    str_orig = f"[{item_removido['origem_num']:02d}] {item_removido['origem_nome']}"

                    try:
                        msg_log = self.tr(
                            "log_single_event_removed",
                            id=str(item_removido['id']),
                            uuid=str(target_uuid[:8]),
                            dest=str_dest,
                            src=str_orig,
                            time_at=str_time_at,
                            time=item_removido['horario'],
                            freq=item_removido['frequencia']
                        )
                        logging.info(msg_log)
                    except Exception as log_err:
                        logging.warning(f"Falha ao gerar log de remoção: {log_err}")

                    # Exclui usando estritamente o UUID único
                    self.agendamentos = [a for a in self.agendamentos if a.get("uuid") != target_uuid]

            # Reordena a numeração visual sequencial (1, 2, 3...)
            for idx, item in enumerate(self.agendamentos, start=1):
                item["id"] = idx

            self.salvar_agendamentos()
            self.atualizar_tabela_e_agendamentos()
            self.atualizar_painel_monitoramento()
            return

        # =========================================================================
        # CASO 2: Remoção via Seleção da Interface (Botão "Excluir" ou tecla Delete)
        # =========================================================================
        selected_items = self.tree.selection()
        if not selected_items:
            messagebox.showwarning(
                self.tr("msg_select_item_title"),
                self.tr("msg_select_item_delete")
            )
            return

        if not messagebox.askyesno(
            self.tr("msg_confirm_delete_title"),
            self.tr("msg_confirm_delete_text") if len(selected_items) == 1
            else self.tr("msg_confirm_delete_many", n=len(selected_items)),
            icon="warning",
        ):
            return

        todos_itens = self.tree.get_children()
        ultimo_selecionado = selected_items[-1]
        idx_ultimo = todos_itens.index(ultimo_selecionado)

        uuids_para_remover = set()

        for sel in selected_items:
            item_removido = self._buscar_por_uuid(sel)
            if item_removido:
                item_id_visual = item_removido["id"]
                target_uuid = item_removido.get("uuid", "")
                if target_uuid:
                    uuids_para_remover.add(target_uuid)

                str_dest = f"[{item_removido['destino_num']:02d}] {item_removido['destino_nome']}"
                str_orig = f"[{item_removido['origem_num']:02d}] {item_removido['origem_nome']}"

                try:
                    msg_log = self.tr(
                        "log_routine_removed",
                        id=str(item_id_visual),
                        uuid=str(target_uuid[:8]),
                        dest=str_dest,
                        src=str_orig,
                        time_at=str_time_at,
                        time=item_removido['horario'],
                        freq=item_removido['frequencia']
                    )
                    logging.info(msg_log)
                except Exception as log_err:
                    logging.warning(f"Falha ao gerar log de remoção: {log_err}")

        # Remove todos os selecionados da memória de uma só vez pelo UUID
        if uuids_para_remover:
            self.agendamentos = [a for a in self.agendamentos if a.get("uuid") not in uuids_para_remover]

        # Reordena os IDs numéricos visuais após a exclusão
        for idx, item in enumerate(self.agendamentos, start=1):
            item["id"] = idx

        # Salva e recria os itens visuais da Treeview
        self.salvar_agendamentos()
        self.atualizar_tabela_e_agendamentos()
        self.atualizar_painel_monitoramento()

        # Seleciona o próximo item disponível após a reconstrução da tabela
        novos_itens_restantes = self.tree.get_children()
        if novos_itens_restantes:
            novo_idx = max(0, min(idx_ultimo, len(novos_itens_restantes) - 1))
            proximo_item = novos_itens_restantes[novo_idx]

            self.tree.selection_set(proximo_item)
            self.tree.focus(proximo_item)
            self.tree.see(proximo_item)

    def forcar_execucao_agora(self):
        selected_item = self.tree.selection()
        if not selected_item:
            messagebox.showwarning(
                self.tr("msg_select_item_title"),
                self.tr("msg_select_item_run")
            )
            return

        itens_selecionados = selected_item if isinstance(selected_item, (list, tuple)) else [selected_item]

        origem_acao_traduzida = self.tr("log_forced_manual")

        for sel in itens_selecionados:
            item = self._buscar_por_uuid(sel)

            # Dispara a comutação usando fallbacks localizados
            if item:
                nome_dest_default = f"{self.tr('label_destination')} {item['destino_num']:02d}"
                nome_orig_default = f"{self.tr('label_source')} {item['origem_num']:02d}"
                tipo_agendamento_default = self.tr("type_recurrent")

                self.comutar_input(
                    item_id=item.get("id"),
                    posicao_destino=item["destino_num"],
                    entrada_origem=item["origem_num"],
                    nome_destino=item.get("destino_nome", nome_dest_default),
                    nome_origem=item.get("origem_nome", nome_orig_default),
                    origem_acao=origem_acao_traduzida,
                    tipo_agendamento=item.get("tipo", tipo_agendamento_default),
                    item_uuid=item.get("uuid"),
                    manual=True,
                )
            else:
                logging.warning(f"Item selecionado na tabela ({sel}) não foi localizado na memória.")

    def criar_aba_monitoramento(self):
        frame_info = tk.Frame(self.tab_monitoramento, bg=tema.FUNDO)
        frame_info.pack(fill="x", padx=20, pady=10)

        lbl_tit = tk.Label(
            frame_info,
            text=self.tr("rt_panel_title"),
            font=(tema.FONTE, 14, "bold"),
            fg=tema.DESTAQUE,
            bg=tema.FUNDO,
        )
        lbl_tit.pack(side="left")

        self.frame_cards_scroll = tk.Frame(self.tab_monitoramento, bg=tema.FUNDO)
        self.frame_cards_scroll.pack(expand=True, fill="both", padx=20, pady=10)

        self.canvas = tk.Canvas(
            self.frame_cards_scroll, bg=tema.FUNDO, highlightthickness=0
        )
        scrollbar_mon = ttk.Scrollbar(
            self.frame_cards_scroll, orient="vertical", command=self.canvas.yview
        )

        self.container_cards = tk.Frame(self.canvas, bg=tema.FUNDO)
        self.container_cards.bind(
            "<Configure>",
            lambda e: self.canvas.configure(scrollregion=self.canvas.bbox("all")),
        )

        self.canvas_window_id = self.canvas.create_window((0, 0), window=self.container_cards, anchor="nw")
        self.canvas.configure(yscrollcommand=scrollbar_mon.set)

        self.canvas.pack(side="left", expand=True, fill="both")
        scrollbar_mon.pack(side="right", fill="y")

        self._largura_cards = 0
        self._redesenho_cards = None

        def ao_redimensionar(event):
            self.canvas.itemconfig(self.canvas_window_id, width=event.width)
            # redesenha os cards (quebra de linha) só quando a largura muda de verdade
            if abs(event.width - self._largura_cards) > 40:
                self._largura_cards = event.width
                if self._redesenho_cards:
                    self.after_cancel(self._redesenho_cards)
                self._redesenho_cards = self.after(150, self.atualizar_painel_monitoramento)

        self.canvas.bind("<Configure>", ao_redimensionar)

        self._bind_mousewheel_area(self.canvas)
        self._bind_mousewheel_area(self.container_cards)

        self.atualizar_painel_monitoramento()

    def _on_mousewheel(self, event):
        if sys.platform == "win32":
            self.canvas.yview_scroll(int(-1 * (event.delta / 120)), "units")
        elif sys.platform == "darwin":
            self.canvas.yview_scroll(int(-1 * event.delta), "units")
        else:
            if event.num == 4:
                self.canvas.yview_scroll(-1, "units")
            elif event.num == 5:
                self.canvas.yview_scroll(1, "units")

    def _bind_mousewheel_area(self, widget):
        widget.bind("<Enter>", lambda e: self._ativar_mousewheel())
        widget.bind("<Leave>", lambda e: self._desativar_mousewheel())

    def _ativar_mousewheel(self):
        self.bind_all("<MouseWheel>", self._on_mousewheel)
        self.bind_all("<Button-4>", self._on_mousewheel)
        self.bind_all("<Button-5>", self._on_mousewheel)

    def _desativar_mousewheel(self):
        self.unbind_all("<MouseWheel>")
        self.unbind_all("<Button-4>")
        self.unbind_all("<Button-5>")

    def atualizar_painel_monitoramento(self):
        try:
            for widget in self.container_cards.winfo_children():
                widget.destroy()

            destinos_agendados = {}
            for item in self.agendamentos:
                destinos_agendados.setdefault(item.get("destino_num", 1), []).append(item)

            if not destinos_agendados:
                lbl_vazio = tk.Label(
                    self.container_cards,
                    text=self.tr("rt_no_schedules_msg"),
                    font=(tema.FONTE, 13, "italic"),
                    fg=tema.TEXTO_FRACO,
                    bg=tema.FUNDO,
                    pady=20,
                )
                lbl_vazio.pack()
                return

            col = 0
            row = 0
            hoje_str = time.strftime("%Y-%m-%d")
            largura_canvas = self.canvas.winfo_width()
            if largura_canvas < 300:  # janela ainda não desenhada
                largura_canvas = max(self.winfo_screenwidth() - 80, 900)
            largura_texto_card = max(220, largura_canvas // 3 - 70)

            prefixo_dest = self.tr("rt_destination_prefix")
            for d_num, agendados in sorted(destinos_agendados.items()):
                nome_dest = self.destinos_nomes.get(d_num) or f"{self.tr('label_destination')} {d_num:02d}"

                card = tk.LabelFrame(
                    self.container_cards,
                    text=f" {prefixo_dest} [{d_num:02d}] {nome_dest} ",
                    font=(tema.FONTE, 12, "bold"),
                    fg=tema.DESTAQUE,
                    bg=tema.PAINEL,
                    bd=0,
                    padx=12,
                    pady=12,
                )
                card.grid(row=row, column=col, padx=10, pady=10, sticky="nsew")
                self._bind_mousewheel_area(card)

                for a in sorted(agendados, key=lambda x: x.get("horario", "")):
                    if self._falhou_hoje(a):
                        status_color = tema.ERRO
                        status_txt = self.tr(a.get("falha_status") or "status_failed")
                    elif a.get("ultimo_dia_executado", "") == hoje_str:
                        status_color, status_txt = tema.SUCESSO, self.tr("rt_status_executed")
                    else:
                        status_color, status_txt = tema.ALERTA, self.tr("rt_status_waiting")

                    freq_exibicao = self.texto_frequencia_item(a)

                    orig_num = a.get("origem_num", 1)
                    orig_nome = self.origens_nomes.get(orig_num) or a.get("origem_nome") or f"{self.tr('label_source')} {orig_num:02d}"
                    horario = a.get("horario", "--:--:--")

                    txt_evento = f"• [{freq_exibicao}] {horario} -> [{orig_num:02d}] {orig_nome} ({status_txt})"
                    lbl_ev = tk.Label(
                        card,
                        text=txt_evento,
                        font=(tema.FONTE, 11, "bold"),
                        fg=status_color,
                        bg=tema.PAINEL,
                        anchor="w",
                        justify="left",
                        wraplength=largura_texto_card,
                    )
                    lbl_ev.pack(fill="x", pady=2)
                    self._bind_mousewheel_area(lbl_ev)

                col += 1
                if col > 2:
                    col = 0
                    row += 1

            # 3 colunas de mesma largura que acompanham a largura da janela
            for c in range(3):
                self.container_cards.grid_columnconfigure(c, weight=1, uniform="cards")

        except Exception as e:
            logging.error(f"Erro ao atualizar painel de monitoramento: {e}", exc_info=True)

    def criar_aba_logs(self):
        """Cria e conecta a caixa de logs na interface de maneira segura."""
        frame_logs = tk.Frame(self.tab_logs, bg=tema.FUNDO)
        frame_logs.pack(expand=True, fill="both", padx=20, pady=15)

        self.txt_logs = tk.Text(
            frame_logs,
            bg=tema.FUNDO_LOG,
            fg=tema.SUCESSO,
            font=(tema.FONTE_MONO, 12),
            bd=0,
            highlightthickness=1,
            highlightbackground=tema.BORDA,
            state="disabled",  # somente leitura (texto continua selecionável)
        )
        self.txt_logs.tag_configure("WARNING", foreground=tema.ALERTA)
        self.txt_logs.tag_configure("ERROR", foreground=tema.ERRO)
        self.txt_logs.tag_configure("CRITICAL", foreground=tema.ERRO)
        scrollbar_log = ttk.Scrollbar(
            frame_logs, orient="vertical", command=self.txt_logs.yview
        )
        self.txt_logs.configure(yscrollcommand=scrollbar_log.set)

        self.txt_logs.pack(side="left", expand=True, fill="both")
        scrollbar_log.pack(side="right", fill="y")

        self._gui_log_handler = GuiLogHandler()
        self._gui_log_handler.setFormatter(
            logging.Formatter("[%(asctime)s] [%(levelname)s] %(message)s", datefmt="%H:%M:%S")
        )
        logging.getLogger().addHandler(self._gui_log_handler)

    def _descarregar_logs_na_tela(self):
        """Executado na thread da interface: move as mensagens da fila para a aba de Logs."""
        linhas = []
        while True:
            try:
                linhas.append(self._gui_log_handler.fila.get_nowait())
            except queue.Empty:
                break
        if not linhas:
            return
        no_fim = self.txt_logs.yview()[1] >= 0.999
        self.txt_logs.configure(state="normal")
        for linha in linhas:
            nivel = next((n for n in ("CRITICAL", "ERROR", "WARNING") if f"[{n}]" in linha), "")
            self.txt_logs.insert(tk.END, linha + "\n", nivel)
        excesso = int(self.txt_logs.index("end-1c").split(".")[0]) - MAX_LINHAS_LOG_TELA
        if excesso > 0:
            self.txt_logs.delete("1.0", f"{excesso + 1}.0")
        self.txt_logs.configure(state="disabled")
        if no_fim:
            self.txt_logs.see(tk.END)

    def destroy(self):
        handler = getattr(self, "_gui_log_handler", None)
        if handler:
            logging.getLogger().removeHandler(handler)
        self.agendador_ativo = False
        super().destroy()

    def _recriar_interface_apos_edicao(self):
        self.salvar_labels()
        self.atualizar_tabela_e_agendamentos()
        self.atualizar_painel_monitoramento()

    def _registrar_resultado(self, item_uuid, chave_falha=None):
        """
        Guarda se a última comutação do dia falhou (e por quê), para o status
        não mostrar "executado" quando a matriz não respondeu.
        chave_falha=None significa sucesso.
        """
        item = self._buscar_por_uuid(item_uuid)
        if not item:
            return
        antes = (item.get("falha_dia"), item.get("falha_status"))
        if chave_falha is None:
            item.pop("falha_dia", None)
            item.pop("falha_status", None)
        else:
            item["falha_dia"] = time.strftime("%Y-%m-%d")
            item["falha_status"] = chave_falha
        if (item.get("falha_dia"), item.get("falha_status")) == antes:
            return  # nada mudou: preserva o status exibido (ex.: "Executado manualmente")
        self.salvar_agendamentos()
        self.atualizar_tabela_e_agendamentos()
        self.atualizar_painel_monitoramento()

    @staticmethod
    def _falhou_hoje(item):
        return item.get("falha_dia", "") == time.strftime("%Y-%m-%d")

    @classmethod
    def _executado_hoje(cls, item):
        return (
            item.get("ultimo_dia_executado", "") == time.strftime("%Y-%m-%d")
            and not cls._falhou_hoje(item)
        )

    def texto_frequencia_item(self, item):
        """Frequência para exibição, calculada a partir dos dados (não do texto salvo)."""
        if item.get("tipo") in ("unico", "unica"):
            data = normalizar_data(item.get("data_unica", ""))
            if data:
                a, m, d = data.split("-")
                return f"{self.tr('freq_once')} ({d}/{m}/{a})"
            return self.tr("freq_once")

        indices = sorted(normalizar_dias(item.get("dias_lista", [])))
        if len(indices) == 7:
            return self.tr("freq_everyday")
        if not indices:
            return str(item.get("frequencia", ""))
        chaves = ["day_mon_short", "day_tue_short", "day_wed_short", "day_thu_short",
                  "day_fri_short", "day_sat_short", "day_sun_short"]
        return ", ".join(self.tr(chaves[i]).capitalize() for i in indices)

    def atualizar_tabela_e_agendamentos(self):
        if getattr(self, "tree", None):
            self.tree.tag_configure("fonte_tabela", font=(tema.FONTE, 11))
            self.tree.tag_configure("executado", foreground=tema.SUCESSO)
            self.tree.tag_configure("falhou", foreground=tema.ERRO)

        # Nomes atuais das portas (os rótulos podem ter sido editados)
        for item in self.agendamentos:
            d_num, o_num = item["destino_num"], item["origem_num"]
            item["destino_nome"] = self.destinos_nomes.get(
                d_num, f"{self.tr('label_destination')} {d_num:02d}"
            )
            item["origem_nome"] = self.origens_nomes.get(
                o_num, f"{self.tr('label_source')} {o_num:02d}"
            )

        # A tabela é recriada a cada mudança (ex.: um disparo agendado):
        # preserva seleção e rolagem para não atrapalhar quem está usando.
        selecao = self.tree.selection()
        foco = self.tree.focus()
        rolagem = self.tree.yview()[0]
        self.tree.delete(*self.tree.get_children())

        # Popula a Treeview com os dados atualizados
        for item in self.agendamentos:
            if "uuid" not in item or not item["uuid"]:
                item["uuid"] = str(uuid.uuid4())

            d_num = item["destino_num"]
            o_num = item["origem_num"]

            executado_hoje = self._executado_hoje(item)
            falhou_hoje = self._falhou_hoje(item)
            if falhou_hoje:
                status_str = self.tr(item.get("falha_status") or "status_failed").upper()
                tag_status = "falhou"
            elif executado_hoje:
                status_str, tag_status = self.tr("status_done_today"), "executado"
            else:
                status_str, tag_status = self.tr("status_waiting_time"), "aguardando"

            self.tree.insert(
                "",
                "end",
                iid=item["uuid"],
                values=(
                    item["id"],
                    f"[{d_num:02d}] {item['destino_nome']}",
                    f"[{o_num:02d}] {item['origem_nome']}",
                    self.texto_frequencia_item(item),
                    item["horario"],
                    status_str,
                ),
                tags=("fonte_tabela", tag_status),
            )

        existentes = [i for i in selecao if self.tree.exists(i)]
        if existentes:
            self.tree.selection_set(existentes)
        if foco and self.tree.exists(foco):
            self.tree.focus(foco)
        self.tree.yview_moveto(rolagem)

    def _criar_lista_gerenciador_64(self, frame_pai, lista_dados, tipo):
        # Localização dinâmica do título da lista
        lbl_tipo = self.tr("label_destination") if tipo.lower().startswith("dest") else self.tr("label_source")
        txt_titulo = self.tr("lbl_list_64_pattern", tipo=lbl_tipo)

        lbl = tk.Label(
            frame_pai,
            text=txt_titulo,
            bg=tema.PAINEL,
            fg=tema.TEXTO,
            font=(tema.FONTE, 11, "bold")
        )
        lbl.pack(anchor="w")

        frame_top_search = tk.Frame(frame_pai, bg=tema.PAINEL)
        frame_top_search.pack(fill="x", pady=5)

        tk.Label(
            frame_top_search,
            text=self.tr("lbl_filter"),
            bg=tema.PAINEL,
            fg=tema.TEXTO_SECUNDARIO,
            font=(tema.FONTE, 11)
        ).pack(side="left", padx=(0, 5))

        entry_filtro = tk.Entry(
            frame_top_search,
            bg=tema.CAMPO,
            fg=tema.DESTAQUE,
            font=(tema.FONTE, 12),
            bd=0,
            highlightthickness=1,
            highlightbackground=tema.BORDA,
            insertbackground=tema.TEXTO
        )
        entry_filtro.pack(side="left", fill="x", expand=True, padx=(0, 5))

        btn_editar = HoverButton(
            frame_top_search,
            text=self.tr("btn_edit_label"),
            bg_normal=tema.DESTAQUE,
            bg_hover=tema.DESTAQUE_HOVER,
            fg_normal=tema.TEXTO_SOBRE_DESTAQUE,
            fg_hover=tema.TEXTO_SOBRE_DESTAQUE,
            font=(tema.FONTE, 10, "bold"),
            padx=10,
            pady=3
        )
        btn_editar.pack(side="right")

        frame_list = tk.Frame(frame_pai, bg=tema.PAINEL)
        frame_list.pack(fill="both", expand=True, pady=5)

        listbox = tk.Listbox(
            frame_list,
            bg=tema.CAMPO,
            fg=tema.TEXTO,
            bd=0,
            activestyle="none",
            highlightthickness=0,
            selectbackground=tema.DESTAQUE,
            selectforeground=tema.TEXTO_SOBRE_DESTAQUE,
            font=(tema.FONTE_MONO, 12),
            exportselection=False
        )
        scrollbar = ttk.Scrollbar(frame_list, orient="vertical", command=listbox.yview)
        listbox.configure(yscrollcommand=scrollbar.set)

        listbox.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")

        mapeamento_indices = list(range(64))

        def popular_listbox(termo_busca=""):
            listbox.delete(0, tk.END)
            mapeamento_indices.clear()
            termo = termo_busca.lower().strip()

            for i in range(1, 65):
                nome = lista_dados.get(i, f"Porta {i}")
                string_exibicao = f"[{i:02d}] {nome}"

                if not termo or termo in string_exibicao.lower():
                    listbox.insert(tk.END, string_exibicao)
                    mapeamento_indices.append(i)

        popular_listbox()

        def ao_digitar_filtro(event):
            self.after(10, lambda: popular_listbox(entry_filtro.get()))

        entry_filtro.bind("<KeyRelease>", ao_digitar_filtro)

        def abrir_janela_edicao():
            # Define o nome legível conforme o tipo (Destino / Origem) usando as chaves corretas do locales: 'lbl_destination' e 'lbl_source'
            if tipo.lower() in ("destino", "destination", "output"):
                titulo_tipo = self.tr("lbl_destination").rstrip(":")
            else:
                titulo_tipo = self.tr("lbl_source").rstrip(":")

            selecao = listbox.curselection()
            if not selecao:
                msg_aviso = f"{self.tr('msg_select_item_edit')} ({titulo_tipo})"
                messagebox.showwarning(self.tr("msg_select_item_title"), msg_aviso)
                return

            idx_filtrado = selecao[0]
            idx_real = mapeamento_indices[idx_filtrado]  # já é o número da porta (1..64)
            num_porta = idx_real
            nome_atual = lista_dados[idx_real]

            pop = tk.Toplevel(self)
            pop.title(f"{self.tr('btn_edit_selected')} - {titulo_tipo} [{num_porta:02d}]")
            pop.configure(bg=tema.CAMPO)
            pop.geometry("380x150")
            pop.resizable(False, False)
            pop.transient(self)
            pop.grab_set()

            pop.update_idletasks()
            x = self.winfo_x() + (self.winfo_width() // 2) - (380 // 2)
            y = self.winfo_y() + (self.winfo_height() // 2) - (150 // 2)
            pop.geometry(f"+{x}+{y}")

            tk.Label(
                pop,
                text=f"{self.tr('btn_edit_selected')} {titulo_tipo} [{num_porta:02d}]:",
                font=(tema.FONTE, 12, "bold"),
                fg=tema.DESTAQUE,
                bg=tema.CAMPO
            ).pack(pady=(15, 5))

            entry_novo_nome = tk.Entry(
                pop,
                font=(tema.FONTE, 12),
                bg=tema.PAINEL,
                fg=tema.TEXTO,
                insertbackground=tema.TEXTO,
                bd=0,
                highlightthickness=1,
                highlightbackground=tema.BORDA,
                width=35
            )
            entry_novo_nome.pack(pady=5, padx=20)
            entry_novo_nome.insert(0, nome_atual)
            entry_novo_nome.select_range(0, tk.END)
            entry_novo_nome.focus_set()

            def confirmar(event=None):
                novo_nome = entry_novo_nome.get().strip()
                if novo_nome.startswith("[") and "]" in novo_nome:
                    novo_nome = novo_nome.split("]", 1)[1].strip()

                if not novo_nome:
                    novo_nome = f"{titulo_tipo} {num_porta:02d}"

                lista_dados[idx_real] = novo_nome
                
                # Log formatado
                logging.info(f"CONFIG: {titulo_tipo} [{num_porta:02d}] -> '{novo_nome}'")

                popular_listbox(entry_filtro.get())
                self._recriar_interface_apos_edicao()
                
                pop.destroy()

            def fechar_popup(event=None):
                pop.destroy()

            btn_confirmar = HoverButton(
                pop,
                text=self.tr("btn_save_changes"),
                bg_normal=tema.DESTAQUE,
                bg_hover=tema.DESTAQUE_HOVER,
                fg_normal=tema.TEXTO_SOBRE_DESTAQUE,
                fg_hover=tema.TEXTO_SOBRE_DESTAQUE,
                font=(tema.FONTE, 11, "bold"),
                padx=15,
                pady=4,
                command=confirmar
            )
            btn_confirmar.pack(pady=10)

            # ATALHOS DE TECLADO:
            # Fechar ao pressionar ESC
            pop.bind("<Escape>", fechar_popup)
            
            # Confirmar ao pressionar ENTER (no Entry ou na janela toda)
            entry_novo_nome.bind("<Return>", confirmar)
            pop.bind("<Return>", confirmar)

        btn_editar.config(command=abrir_janela_edicao)
        listbox.bind("<Double-Button-1>", lambda e: abrir_janela_edicao())
        listbox.bind("<Return>", lambda e: abrir_janela_edicao())

    def salvar_configuracao_ip(self):
        novo_ip = validar_endereco(self.entry_ip.get())
        if not novo_ip:
            messagebox.showerror(self.tr("msg_invalid_ip_title"), self.tr("msg_invalid_ip_text"))
            return

        nova_senha = self.entry_senha.get()
        if not salvar_config(ip_matriz=novo_ip, senha_matriz=segredo.proteger(nova_senha)):
            messagebox.showerror(self.tr("error"), self.tr("msg_ip_save_failed"))
            return

        if nova_senha != self.senha_matriz:
            logging.info(self.tr("log_password_changed" if nova_senha else "log_password_removed"))
        self.senha_matriz = nova_senha
        ip_anterior = self.ip_matriz
        self.ip_matriz = novo_ip
        self.entry_ip.delete(0, tk.END)
        self.entry_ip.insert(0, novo_ip)
        self.lbl_status_ip.config(text=f"{self.tr('settings_ip_in_use')} {self.ip_matriz}")

        if ip_anterior != self.ip_matriz:
            logging.info(self.tr("log_ip_changed", old=ip_anterior, new=self.ip_matriz))
        messagebox.showinfo(
            self.tr("msg_success_title"),
            f"{self.tr('msg_ip_updated_success')}\n{self.tr('lbl_current_ip')} {self.ip_matriz}",
        )
        self.testar_conexao_inicial()

    def alterar_idioma(self, codigo):
        if codigo == self.idioma_atual:
            return
        if not salvar_config(idioma=codigo):
            messagebox.showerror(self.tr("error"), self.tr("msg_language_save_failed"))
            return
        # Mensagem no idioma escolhido: é ele que a pessoa vai ler
        textos = LOCALES.get(codigo, LOCALES["en_US"])
        messagebox.showinfo(textos["msg_success_title"], textos["msg_language_restart"])

    def verificar_agendamentos(self, agora=None):
        """
        Dispara os agendamentos vencidos. Separado do loop para poder ser
        chamado diretamente em testes com um 'agora' simulado.
        Retorna a lista de agendamentos disparados.
        """
        agora = agora or datetime.now()
        hoje_data = agora.strftime("%Y-%m-%d")
        disparados = []

        for item in list(self.agendamentos):
            if not agendamento_deve_executar(item, agora):
                continue

            item["ultimo_dia_executado"] = hoje_data
            disparados.append(item)

            self.comutar_input(
                item_id=item["id"],
                posicao_destino=item["destino_num"],
                entrada_origem=item["origem_num"],
                nome_destino=item.get("destino_nome", ""),
                nome_origem=item.get("origem_nome", ""),
                origem_acao=self.tr("log_scheduled_auto"),
                tipo_agendamento=item.get("tipo", "recorrente"),
                item_uuid=item.get("uuid"),
            )

        if disparados:
            self.salvar_agendamentos()
            self.atualizar_painel_monitoramento()
        return disparados

    def _processar_fila_ui(self):
        try:
            self._descarregar_logs_na_tela()
        except Exception:
            pass
        while True:
            try:
                func = self._fila_ui.get_nowait()
            except queue.Empty:
                break
            try:
                func()
            except Exception as e:
                logging.error(f"Erro ao atualizar a interface: {e}", exc_info=True)
        self.after(100, self._processar_fila_ui)

    def loop_agendador(self):
        if not self.agendador_ativo:
            return
        try:
            self._virada_do_dia()
            self.verificar_agendamentos()
        except Exception as e:
            logging.error(f"Erro no loop do agendador: {e}", exc_info=True)
        self.after(500, self.loop_agendador)

    def _virada_do_dia(self, agora=None):
        """Após a meia-noite, "Executado hoje"/erros de ontem voltam a "Aguardando"."""
        hoje = (agora or datetime.now()).strftime("%Y-%m-%d")
        if hoje != self._dia_exibido:
            self._dia_exibido = hoje
            self.atualizar_tabela_e_agendamentos()
            self.atualizar_painel_monitoramento()

    def atualizar_status_tree(self, item_uuid, novo_status, tag=None):
        try:
            if not item_uuid or not self.tree.exists(item_uuid):
                return
            values = list(self.tree.item(item_uuid, "values"))
            values[5] = novo_status
            self.tree.item(item_uuid, values=values)
            if tag:
                self.tree.item(item_uuid, tags=("fonte_tabela", tag))
        except Exception as e:
            logging.error(f"Erro ao atualizar status na Treeview: {e}")

    def comutar_input(
        self,
        item_id,
        posicao_destino,
        entrada_origem,
        nome_destino="",
        nome_origem="",
        origem_acao="SISTEMA",
        tipo_agendamento="recorrente",
        item_uuid=None,
        manual=False,
    ):
        """Envia a comutação para a KUMO em uma thread e atualiza a UI com o resultado."""
        cliente = KumoClient(self.ip_matriz, senha=self.senha_matriz)
        posicao_destino = int(posicao_destino)
        entrada_origem = int(entrada_origem)

        def safe_after(_ms, func):
            self._fila_ui.put(func)

        def descrever_origem(num):
            if num is None:
                return self.tr("status_unknown")
            nome = self.origens_nomes.get(num) or f"{self.tr('label_source')} {num:02d}"
            return f"[{num:02d}] {nome}"

        def worker():
            resultado = cliente.comutar(posicao_destino, entrada_origem)
            if resultado.sucesso:
                chave_falha = None
            elif resultado.falha_autenticacao:
                chave_falha = "status_auth_error"
            elif resultado.falha_conexao:
                chave_falha = "status_connection_error"
            else:
                chave_falha = "status_server_error"
            safe_after(0, lambda: self._registrar_resultado(item_uuid, chave_falha))

            if resultado.sucesso:
                st_txt = self.tr("status_done_manual") if manual else self.tr("status_done_today")
                safe_after(0, lambda: self.atualizar_status_tree(item_uuid, st_txt, "executado"))
                safe_after(0, self.atualizar_painel_monitoramento)

                logging.info(
                    f"[{origem_acao}] KUMO -> {self.tr('label_destination')} [{posicao_destino:02d}] {nome_destino} | "
                    f"{self.tr('log_previous_state')}: {descrever_origem(resultado.origem_anterior)} -> "
                    f"{self.tr('log_new_state')}: [{entrada_origem:02d}] {nome_origem}"
                )
                if resultado.tentativas > 1:
                    logging.warning(self.tr("log_switch_retried", n=resultado.tentativas))

                if tipo_agendamento in ("unico", "unica") and not manual and item_uuid:
                    safe_after(0, lambda: self.remover_agendamento(item_uuid))
                return

            if resultado.falha_autenticacao:
                exige = resultado.motivo_autenticacao == ErroAutenticacao.SENHA_NECESSARIA
                err_msg = self.tr(
                    "err_auth_switch_required" if exige else "err_auth_switch_rejected",
                    ip=self.ip_matriz, dest=posicao_destino,
                )
                logging.error(f"[{origem_acao}] {err_msg}")
                texto_alerta = self.tr(
                    "msg_auth_required_text" if exige else "msg_auth_rejected_text", ip=self.ip_matriz
                )
                safe_after(0, lambda: messagebox.showerror(self.tr("msg_auth_alert_title"), texto_alerta))
                safe_after(0, lambda: self._mostrar_status_conexao(resultado.motivo_autenticacao))
            elif resultado.falha_conexao:
                err_msg = self.tr("err_connection_switch", ip=self.ip_matriz)
                logging.error(f"{err_msg} ({resultado.erro})")
                safe_after(0, lambda: messagebox.showerror(
                    self.tr("msg_connection_alert_title"),
                    f"{self.tr('msg_connection_alert_text', ip=self.ip_matriz)}\n\n{self.tr('msg_check_cable')}"
                ))
            else:
                if resultado.status_http and resultado.status_http != 200:
                    err_msg = self.tr("err_http_switch", code=resultado.status_http, dest=posicao_destino)
                else:
                    err_msg = self.tr(
                        "err_switch_not_confirmed",
                        dest=posicao_destino,
                        src=entrada_origem,
                        got=resultado.origem_confirmada,
                    )
                logging.error(err_msg)
                safe_after(0, lambda: messagebox.showerror(self.tr("msg_matrix_failure"), err_msg))

        threading.Thread(target=worker, daemon=True).start()
        
def main():
    configurar_logging()

    # 1. Idioma (perguntado só na primeira execução)
    idioma_definido = obter_ou_perguntar_idioma()
    I18n.set_language(idioma_definido)

    # 2. Uma única instância por pasta de dados
    if not garantir_instancia_unica():
        logging.warning("Outra instância do AjaSchedule já está aberta; encerrando.")
        aviso = tk.Tk()
        aviso.withdraw()
        messagebox.showwarning(I18n.t("app_title"), I18n.t("msg_already_running"), parent=aviso)
        aviso.destroy()
        return

    # 3. IP da matriz (perguntado só na primeira execução, já no idioma escolhido)
    ip_matriz_definido, senha_matriz = obter_ou_perguntar_ip_matriz()

    app = AgendadorKumo64x64(
        idioma_atual=idioma_definido, ip_matriz=ip_matriz_definido, senha_matriz=senha_matriz
    )
    app.mainloop()


if __name__ == "__main__":
    main()
