# Changelog

## Registro de correções

### Versão 1.07 - revisão de segurança: 14/12/2026

- **Crítico:** um rótulo de porta com `{}` antes de `:` (ex.: `PGM {0}: 1`) era salvo sem erro, mas na abertura seguinte derrubava o programa (IndexError ao carregar os rótulos), a cada inicialização, até o `labels.json` ser corrigido à mão. Agora só os rótulos padrão (`default_input_label:N`/`default_output_label:N`) são traduzidos; os personalizados ficam exatamente como foram digitados.
- Rótulos com `:` eram cortados (`Estúdio A: Câmera 1` virava `Estúdio A`) e salvos assim.
- Traduções: chave desconhecida não é mais interpretada como formato, e erros de formatação não derrubam a interface.
- **Testado com:** `python -m pytest` (154 testes).

### Versão 1.06 - senha da matriz: 14/12/2026

- **Novo:** suporte a KUMO com login habilitado. O AjaSchedule nunca teve campo de senha (nada foi removido); agora a senha pode ser informada no primeiro prompt e na aba Configurações.
- Login conforme o módulo Bitfocus Companion para KUMO: `POST /authenticator/login` com `password_provided`, resposta `{"login": "success"}` e cookie de sessão nos pedidos seguintes. O login só é feito quando a matriz pede, então uma senha preenchida numa KUMO sem login não atrapalha. Sessão expirada faz login de novo automaticamente.
- Pedidos sem login são reconhecidos como 401, redirecionamento ou página HTML de login com HTTP 200. Sem esse último caso, a página de login seria tomada como comutação bem-sucedida. Um 403 de destino travado (lock) não é confundido com senha.
- O prompt inicial testa a matriz antes de salvar e pergunta se deve salvar mesmo assim quando falha.
- Log, tabela e alertas distinguem **falha de AUTENTICAÇÃO** (senha recusada ou senha exigida e não configurada) de **falha de CONEXÃO** (rede/endereço). Nesse caso o status do agendamento fica "Erro de Autenticação".
- Configurações mostra o estado da conexão (Conectado / Falha de autenticação / Sem conexão) e refaz o teste ao salvar.
- A senha fica no `config.json` protegida com DPAPI do Windows (`segredo.py`) e nunca vai para o log.
- Removido o cookie fixo `session=invalid` enviado em todos os pedidos (poderia sobrescrever o cookie de sessão real).
- Simulador: `--senha` e `--sem-login`, e destinos travados (`bloqueados`) para teste.
- **Testado com:** `python -m pytest` (145 testes) e o prompt e a aba Configurações abertos contra o simulador com senha. **Ainda não testado numa KUMO física com login habilitado.**

### Versão 1.05 e instalador: 14/12/2026

- Versão em `config.py` (`VERSAO = "1.05"`), exibida no título da janela.
- `compilar.bat` gera também o instalador (`instalador/AjaSchedule.iss`, Inno Setup 6): instalação por usuário em `%LOCALAPPDATA%\Programs\AjaSchedule` (pasta gravável, necessária porque os dados ficam junto do programa), atalhos opcionais, opção de iniciar com o Windows e bloqueio de instalação/desinstalação com o programa aberto.
- Removidos do build o `--add-data locales.py` e o `--hidden-import` desnecessários.
- **Testado com:** `python -m pytest` (117 testes) e o `.exe` gerado aberto a partir de `C:\Windows\System32` contra o simulador (dados e logs criados na pasta do `.exe`, segunda instância recusada).

### Revisão geral: 14/12/2026

- **Crítico:** os JSON eram gravados direto no arquivo; uma queda de energia no meio da gravação deixava o `agendamentos.json` pela metade, a leitura falhava em silêncio e o próximo save apagava todos os agendamentos. Agora a gravação é atômica (`persistencia.py`) e um arquivo ilegível é preservado como `*.corrompido-<data>`, com aviso ao abrir.
- **Crítico:** dados e logs ficavam na pasta de trabalho atual. Iniciado pelo Agendador de Tarefas (pasta `System32`), o programa não abria ou gravava a configuração em outro lugar. Agora ficam sempre na pasta do programa.
- A edição era guardada pelo ID visual; se um evento único executasse durante a edição, os IDs eram renumerados e a alteração ia para o agendamento errado. Edição, exclusão e status usam o UUID.
- A aba de Logs era atualizada a partir das threads de rede (acesso ao Tkinter fora da thread principal), crescia sem limite e aceitava digitação. Agora usa fila, guarda as últimas 2000 linhas, é somente leitura e destaca avisos e erros em cores.
- "Executado hoje" continuava na tela depois da meia-noite; o status agora volta a "Aguardando" na virada do dia.
- Duas cópias abertas disparavam cada comutação duas vezes; agora só uma instância por pasta de dados.
- Evento único com data/horário já passados era aceito e nunca disparava; agora é recusado ao salvar.
- O IP da primeira execução não era validado; Configurações não aceitava nome de host nem validava a porta. Validação única em `kumo.validar_endereco` (aceita colar `http://...`).
- O log mensal não trocava de arquivo na virada do mês com o programa aberto.
- Ícone: removida a janela Tk temporária criada na inicialização; os popups herdam o ícone do programa.
- Rótulos não editados são salvos como chave de tradução e acompanham o idioma; `labels.json` em formato de lista ou com agendamentos inválidos não derrubam mais a inicialização.
- **Melhorias:** confirmação antes de excluir; aviso de conflito (mesmo destino e horário num dia em comum); troca de idioma em Configurações; seleção e rolagem da tabela preservadas quando ela se atualiza; cards do monitoramento em ordem de destino; data do evento único exibida como DD/MM/AAAA; teste de conexão refeito ao salvar um novo IP.
- Removido código morto (fallbacks de import, conversões lista/dicionário nunca usadas, `_formatar_frequencia_exibicao`, `_normalizar_64_portas`).
- **Testado com:** `python -m pytest` (117 testes), `python -m pyflakes` e abertura real contra o simulador.

### Agendador: 23/11/2026

- **Crítico:** agendamentos recorrentes nunca disparavam. O popup salva os dias como `seg`, `ter`... e o loop procurava `Segunda-feira`. Os dias agora são normalizados (aceita códigos e nomes em pt/en/es, inclusive agendamentos já salvos).
- O disparo exigia o segundo exato (`HH:MM:SS ==`); qualquer atraso do loop perdia o agendamento. Agora há uma janela de 60 s, sem repetir no mesmo dia.
- Evento único com data digitada como `DD/MM/AAAA` nunca disparava; datas são normalizadas e validadas ao salvar. Agendamento recorrente sem nenhum dia é rejeitado.
- Comutação com até 3 tentativas e confirmação lendo o estado da matriz de volta.
- Threads de rede não acessam mais o Tkinter diretamente (fila processada na thread principal); o loop do agendador roda na thread da interface.
- Evento único removido pelo UUID após executar (antes pelo ID visual, que muda ao reordenar). Execução manual não remove mais o evento único agendado.
- Alterar o IP na aba Configurações não era salvo no `config.json`; agora é salvo, e o campo aceita `IP:porta`.
- Removidas definições duplicadas de `salvar_configuracao_ip` e `_criar_lista_gerenciador_64`; corrigido o número da porta exibido ao editar um rótulo.
- Adicionadas 21 chaves de tradução que apareciam como texto cru (ex.: `log_scheduled_auto`).
- Novo `kumo.py` (núcleo testável), `tools/simulador_kumo.py` (simulador da API HTTP da KUMO) e testes ponta a ponta sem a matriz.
- **Testado com:** `python -m pytest` (54 testes).

### Interface: 25/11/2026

- Paleta centralizada em `tema.py` (antes eram 20 cores fixas espalhadas em ~250 pontos). Contraste de texto verificado em `tests/test_tema.py` (mínimo WCAG AA 4,5:1); superfícies com separação visível; fonte Segoe UI.
- Logo: removida a margem transparente do PNG, "VIDEO SYSTEMS" clareado para aparecer no fundo escuro, altura fixa no cabeçalho.
- Tabela: texto sem caixa-alta/negrito forçados, coluna Status sem corte, status "Executado hoje" em verde, frequência calculada dos dias salvos (no idioma atual) e data única em DD/MM/AAAA.
- Barras de rolagem e borda da tabela no tema escuro; botão Remover com contraste legível.
- Monitoramento: cards em 3 colunas que acompanham a largura da janela (o terceiro saía da tela) e nomes de origem atualizados.
- Status não mostra mais "Executado hoje" quando a comutação falhou: fica "Erro de conexão" / "Erro na matriz" em vermelho (tabela e monitoramento), salvo no agendamento; uma execução manual bem-sucedida limpa o erro.
- Ambiente: `requirements-dev.txt` inclui o PyInstaller; `compilar.bat` funciona com o Python padrão (`py`).

### Repositório: 25/11/2026

- `.gitignore` lista explicitamente os arquivos locais da aplicação (`config.json`, `agendamentos.json`, `labels.json`, `logs/`); adicionado `.gitattributes` para padronizar finais de linha.
- IP padrão da matriz vem de um único ponto (`config.py`); removidos imports sem uso.
- README atualizado (simulador, testes, compilação e estrutura).
- **Testado com:** `python -m pytest` e `python -m pyflakes`.

### GL-01 a GL-06: 01/11/2026

- **GL-01:** nomes de empresas removidos do código e de todo o histórico.
- **GL-03:** adicionados `README.md` e `LICENSE`.
- **GL-04:** adicionados testes básicos, verificação no GitHub Actions e Dependabot.
- **GL-06:** versões fixadas; `requirements.txt` e `.gitignore` alinhados entre `main` e `test`.
- **Testado com:** `python -m pytest` e `python -m compileall`.
