# ==============================================================================
# Paleta e fontes centralizadas do AjaSchedule.
# Para ajustar o visual, altere apenas este arquivo.
# Contrastes (WCAG) verificados em tests/test_tema.py.
# ==============================================================================

FONTE = "Segoe UI"
FONTE_MONO = "Consolas"

# Superfícies (do mais escuro ao mais claro, com separação visível entre elas)
FUNDO = "#0F141A"          # fundo da janela
FUNDO_LOG = "#0B1016"      # caixa de logs
CAMPO = "#18202A"          # barra de abas, tabelas, campos e botões de seleção
PAINEL = "#212B37"         # quadros (Novo agendamento, cards, configurações)
HOVER = "#2D3A49"          # botão sob o mouse
HOVER_FORTE = "#3A4A5D"
BORDA = "#3A4757"

# Texto
TEXTO = "#EEF2F7"          # principal
TEXTO_SECUNDARIO = "#C5CFDB"  # rótulos, abas inativas
TEXTO_FRACO = "#A9B4C2"    # rodapé, mensagens de lista vazia

# Destaque (azul da marca)
DESTAQUE = "#00E5FF"
DESTAQUE_HOVER = "#66F0FF"
TEXTO_SOBRE_DESTAQUE = "#04121A"

# Estados
SUCESSO = "#4ADE80"
ALERTA = "#FACC15"
ERRO = "#FF8A8A"           # texto de erro sobre fundos escuros
PERIGO = "#C93030"         # fundo do botão remover (texto branco legível)
PERIGO_HOVER = "#A82626"   # escurece no hover para manter o contraste
TEXTO_SOBRE_PERIGO = "#FFFFFF"


def aplicar_estilo_ttk(style):
    """Aplica o tema às tabelas (Treeview) e barras de rolagem do ttk."""
    style.configure(
        "Treeview",
        background=CAMPO,
        foreground=TEXTO,
        fieldbackground=CAMPO,
        borderwidth=1,
        bordercolor=BORDA,
        lightcolor=BORDA,
        darkcolor=BORDA,
        rowheight=32,
        font=(FONTE, 11),
    )
    style.layout("Treeview", [("Treeview.field", {"sticky": "nswe", "border": "1", "children": [
        ("Treeview.padding", {"sticky": "nswe", "children": [("Treeview.treearea", {"sticky": "nswe"})]})
    ]})])
    style.configure("Treeview.field", bordercolor=BORDA, lightcolor=BORDA, darkcolor=BORDA)
    style.configure(
        "Treeview.Heading",
        background=PAINEL,
        foreground=DESTAQUE,
        font=(FONTE, 11, "bold"),
        borderwidth=0,
        relief="flat",
        padding=(6, 6),
    )
    style.map("Treeview.Heading", background=[("active", HOVER)])
    style.map(
        "Treeview",
        background=[("selected", DESTAQUE)],
        foreground=[("selected", TEXTO_SOBRE_DESTAQUE)],
    )
    for orient in ("Vertical", "Horizontal"):
        style.configure(
            f"{orient}.TScrollbar",
            background=HOVER_FORTE,
            troughcolor=CAMPO,
            bordercolor=CAMPO,
            arrowcolor=TEXTO_SECUNDARIO,
            lightcolor=HOVER_FORTE,
            darkcolor=HOVER_FORTE,
            gripcount=0,
        )
        style.map(
            f"{orient}.TScrollbar",
            background=[("active", TEXTO_FRACO), ("pressed", TEXTO_FRACO)],
        )
