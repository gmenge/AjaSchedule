# AjaSchedule

Agendador desktop para Windows que executa comutações programadas em matrizes de vídeo AJA KUMO 64x64
pela API HTTP do equipamento.

## Funcionalidades

- Agendamentos recorrentes (dias da semana) ou de data única, com janela de tolerância de 60 s.
- Comutação com até 3 tentativas e confirmação lendo o estado da matriz.
- Status de execução e de falha por agendamento, monitoramento das saídas e log diário.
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

Na primeira abertura, escolha o idioma e informe o IP da matriz (aceita `IP:porta`). O IP pode ser
alterado depois na aba Configurações.

Os arquivos gerados em uso (`config.json`, `agendamentos.json`, `labels.json` e a pasta `logs/`) ficam na
pasta de execução e não vão para o repositório.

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

Depois configure o IP da matriz como `127.0.0.1:8080`.

## Gerar o executável

```bash
pip install -r requirements-dev.txt
compilar.bat
```

O executável é gerado em `dist/AjaSchedule.exe`.

## Estrutura

| Arquivo | Conteúdo |
| --- | --- |
| `AjaSchedule.py` | Aplicação e interface (Tkinter) |
| `kumo.py` | Cliente HTTP da KUMO e regras de disparo, sem dependência da interface |
| `popups.py`, `componentes.py` | Janelas auxiliares e componentes visuais |
| `tema.py` | Paleta de cores e fontes |
| `locales.py` | Traduções |
| `config.py` | Valores padrão |
| `tools/simulador_kumo.py` | Simulador da API da KUMO |
| `tests/` | Testes automatizados |

## Marcas

Projeto independente, sem vínculo com a AJA Video Systems. AJA e KUMO são marcas
de seus respectivos proprietários e são citadas apenas para indicar compatibilidade.

## Licença

Todos os direitos reservados. Veja [LICENSE](LICENSE).
