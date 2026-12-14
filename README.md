# AjaSchedule

Agendador desktop para Windows que executa comutações programadas em matrizes de vídeo AJA KUMO 64x64
pela API HTTP do equipamento.

## Funcionalidades

- Agendamentos recorrentes (dias da semana) ou de data única, com janela de tolerância de 60 s.
- Comutação com até 3 tentativas e confirmação lendo o estado da matriz.
- Senha da matriz opcional (para KUMO com login habilitado), com falhas de autenticação registradas
  separadamente das falhas de conexão.
- Status de execução e de falha por agendamento, monitoramento das saídas e log mensal.
- Aviso de conflito (mesmo destino e horário) e confirmação antes de excluir.
- Rótulos personalizados para as 64 entradas e 64 saídas.
- Interface em português, inglês e espanhol.

## Requisitos

- Windows 10 ou 11
- Python 3.12 ou superior
- Acesso de rede à matriz KUMO

## Como executar

```bash
pip install -r requirements.txt
python AjaSchedule.py
```

Na primeira abertura, escolha o idioma e informe o endereço da matriz (IP ou nome de host, aceita
`:porta`) e, se a KUMO tiver login habilitado, a senha. A conexão é testada antes de salvar. Endereço,
senha e idioma podem ser alterados depois na aba Configurações.

A senha fica no `config.json` protegida pelo Windows (DPAPI): só o mesmo usuário, no mesmo computador,
consegue lê-la. Ao levar o `config.json` para outro computador, informe a senha de novo.

Os arquivos gerados em uso (`config.json`, `agendamentos.json`, `labels.json` e a pasta `logs/`) ficam na
pasta do programa (a do `.exe` ou do `AjaSchedule.py`), qualquer que seja a pasta de trabalho, e não vão
para o repositório. Para usar outra pasta, defina a variável de ambiente `AJASCHEDULE_PASTA`. Só uma cópia
do programa pode ficar aberta por pasta de dados.

## Testes

```bash
pip install -r requirements-dev.txt
python -m pytest
```

Os testes não precisam da matriz: `tools/simulador_kumo.py` emula a API HTTP da KUMO. Para usar o
simulador manualmente com a aplicação:

```bash
python tools/simulador_kumo.py --porta 8080
```

Depois configure o IP da matriz como `127.0.0.1:8080`. Para simular uma KUMO com login, use
`--senha <senha>`; `--sem-login 401|redirect|html` escolhe como ela recusa pedidos sem login.

## Gerar o executável

```bash
pip install -r requirements-dev.txt
compilar.bat
```

Gera dois arquivos:

- `dist/AjaSchedule.exe`: executável único, que pode ser copiado para qualquer pasta gravável.
- `dist/instalador/AjaSchedule-<versão>-instalador.exe`: instalador, gerado se o
  [Inno Setup 6](https://jrsoftware.org/isinfo.php) estiver instalado. Instala por usuário, sem pedir
  administrador, em `%LOCALAPPDATA%\Programs\AjaSchedule`, com atalho no menu Iniciar e opções de atalho
  na área de trabalho e de iniciar com o Windows. Atualizar ou desinstalar não apaga agendamentos,
  rótulos, configuração nem logs.

A versão fica em `config.py` (`VERSAO`) e aparece no título da janela e no nome do instalador.

## Estrutura

| Arquivo | Conteúdo |
| --- | --- |
| `AjaSchedule.py` | Aplicação e interface (Tkinter) |
| `kumo.py` | Cliente HTTP da KUMO, regras de disparo e validações, sem dependência da interface |
| `persistencia.py` | Pasta de dados e gravação atômica dos arquivos JSON |
| `segredo.py` | Proteção da senha da matriz (DPAPI) |
| `popups.py`, `componentes.py` | Janelas auxiliares e componentes visuais |
| `tema.py` | Paleta de cores e fontes |
| `locales.py` | Traduções |
| `config.py` | Versão e valores padrão |
| `instalador/AjaSchedule.iss` | Script do instalador (Inno Setup) |
| `tools/simulador_kumo.py` | Simulador da API da KUMO |
| `tests/` | Testes automatizados |

## Marcas

Projeto independente, sem vínculo com a AJA Video Systems. AJA e KUMO são marcas
de seus respectivos proprietários e são citadas apenas para indicar compatibilidade.

## Licença

Todos os direitos reservados. Veja [LICENSE](LICENSE).
