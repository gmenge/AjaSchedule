# Changelog

## Registro de correções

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
