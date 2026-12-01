# Rede por pacotes PRN com retransmissão

Trabalho prático de **Redes Móveis** — Engenharia de Software, IFG Câmpus Inhumas, 2026/2 (Prof. Rogério Sousa e Silva).

Um sensor **S** envia leituras fictícias de temperatura a um coletor **C** por **dois caminhos redundantes**, cada um com dois retransmissores (3 saltos por caminho). Emulação com Python e sockets UDP: seis processos no mesmo computador, uma porta UDP fixa por nó.

```
            ┌─► R1 ──► R2 ─┐
   S ───────┤              ├──► C
            └─► R3 ──► R4 ─┘
   (caminho superior: R1,R2 | caminho inferior: R3,R4)
```

| Nó | Porta | Recebe de | Envia para |
|----|------:|-----------|------------|
| S  | 5000 | — | R1 e R3 |
| R1 | 5001 | S | R2 |
| R2 | 5002 | R1 | C |
| R3 | 5003 | S | R4 |
| R4 | 5004 | R3 | C |
| C  | 5005 | R2 e R4 | — |

A configuração (portas, vizinhos, TTL inicial, intervalo) está em [`config.json`](config.json).

## Requisitos

- Python **3.10 ou superior** (testado com 3.13). **Somente biblioteca padrão** — não há dependências a instalar (`requirements.txt` apenas documenta isso).
- Linux ou macOS (os testes usam `SIGTERM` para desligar nós). No Windows, use WSL.
- Portas UDP 5000–5005 livres em `127.0.0.1`.

## Reproduzir todos os testes (T1 a T7)

```bash
python3 executar_testes.py        # ~5 min; cria logs/T1 ... logs/T7
python3 analisar.py               # cria resultados/tabela_resultados.{csv,md} e trace_leitura.txt
```

Opções úteis:

```bash
python3 executar_testes.py T2 T4                 # só alguns testes
python3 analisar.py --trace-teste T2 --trace-seq 7   # percurso da leitura 7 do T2
# depuração rápida (NÃO usar para entregar; o enunciado exige 2 s e espera final >= 5 s):
python3 executar_testes.py --intervalo 0.2 --espera-final 1 --saida /tmp/logs_rapido
```

O executor, para cada teste: apaga a pasta `logs/<Tn>/`, inicia **os receptores antes do sensor**, roda o sensor, e (em T3–T5) **pausa o sensor após enviar as duas cópias da leitura 10**, espera 3 s as mensagens em trânsito, **desliga os nós indicados**, registra a interrupção em `execucao.log` e retoma a partir da leitura 11. Ao final espera 6 s (≥ 5 s exigidos) antes de encerrar os receptores.

| Teste | Configuração | Leituras |
|-------|--------------|---------:|
| T1 | S, R1, R2, C (um caminho) | 10 |
| T2 | Seis nós | 10 |
| T3 | Seis nós; desliga R1 após a leitura 10 | 20 |
| T4 | Seis nós; desliga R2 após a leitura 10 | 20 |
| T5 | Seis nós; desliga R2 e R4 após a leitura 10 | 20 |
| T6 | Seis nós com TTL inicial 2 | 10 |
| T7 | S, R1, R2, C; S envia 2 cópias idênticas de 1 leitura a R1 | 1 |

## Execução manual (um terminal por nó)

Inicie **primeiro** os receptores, depois o sensor, todos com o mesmo `--run-id` e `--pasta`:

```bash
python3 rede_prn.py --papel C  --run-id demo --pasta logs/demo
python3 rede_prn.py --papel R2 --run-id demo --pasta logs/demo
python3 rede_prn.py --papel R4 --run-id demo --pasta logs/demo
python3 rede_prn.py --papel R1 --run-id demo --pasta logs/demo
python3 rede_prn.py --papel R3 --run-id demo --pasta logs/demo
python3 rede_prn.py --papel S  --run-id demo --pasta logs/demo --leituras 10
```

Opções do sensor: `--leituras N`, `--intervalo SEG` (padrão 2), `--ttl-inicial N` (padrão 3), `--pausar-apos K` (pausa após a leitura K até existir o arquivo `retomar` na pasta), `--modo-repetido` (T7). Para desligar um nó, use `Ctrl+C` (ele registra `NO_ENCERRADO`).

## Pacote (JSON)

```json
{"origem": "S", "destino": "C", "sequencia": 42, "ttl": 2, "temperatura_c": 27.4}
```

O sensor monta o pacote com `ttl = 3` (registrado na geração) e envia **cópias independentes** com `ttl = 2` a R1 e R3. A identificação de uma leitura é o par `(origem, sequencia)`; a sequência começa em 1.

## Regras implementadas

- **Remetente do salto** identificado por endereço e porta de origem do datagrama; só são aceitos os remetentes da tabela. Cada nó usa a mesma porta para receber e enviar.
- **Validação** (retransmissores e coletor): JSON válido, exatamente os cinco campos, tipos corretos (`sequencia` e `ttl` inteiros — `bool` é rejeitado —, `temperatura_c` numérico), `origem = S`, `destino = C`.
- **Retransmissor:** descarta pacote inválido, com TTL negativo, com identificador já encaminhado ou com TTL = 0 (limite de saltos). Caso contrário, envia a cópia com `ttl − 1` ao próximo nó. O identificador só é guardado **depois que o socket aceita o envio**; erro de envio é registrado e o nó continua recebendo.
- **Coletor:** aceita TTL = 0; salva a primeira cópia válida de cada identificador em `leituras_C.csv` (com horário e último retransmissor) e registra as demais como `DUPLICATA`.
- **Sem confirmação nem reenvio:** um `ENVIO_ACEITO` só indica que o socket aceitou o datagrama; a chegada se verifica no `RECEPCAO` do nó seguinte.

## Logs

Cada teste gera `logs/<Tn>/`:

- `S.log.csv`, `R1..R4.log.csv`, `C.log.csv` — colunas: `run_id, horario, no, origem, sequencia, remetente, proximo, ttl, acao, detalhe`;
- `leituras_C.csv` — leituras salvas pelo coletor;
- `execucao.log` — eventos do executor (início, pausa, **interrupção dos nós**, encerramento).

Ações: `GERACAO_LEITURA`, `ENVIO_TENTATIVA`, `ENVIO_ACEITO`, `ENVIO_ERRO`, `RECEPCAO`, `ENTREGA_UNICA`, `DUPLICATA`, `DESCARTE_TTL_ZERO`, `DESCARTE_TTL_NEGATIVO`, `DESCARTE_DUPLICATA`, `DESCARTE_FORMATO`, `DESCARTE_REMETENTE`, `DESCARTE_DESTINO`, `PAUSA_SENSOR`, `RETOMADA_SENSOR`, `NO_INICIADO`, `NO_ENCERRADO`.

## Resultados (execução incluída neste repositório)

Veja [`resultados/tabela_resultados.md`](resultados/tabela_resultados.md). Taxa de entrega = 100 × leituras únicas entregues ÷ leituras geradas.

| Teste | Geradas | Únicas em C | Duplicatas em C | Taxa | Total de envios |
|-------|--------:|------------:|----------------:|-----:|----------------:|
| T1 | 10 | 10 | 0 | 100% | 40 |
| T2 | 10 | 10 | 10 | 100% | 60 |
| T3 | 20 | 20 | 10 | 100% | 100 |
| T4 | 20 | 20 | 10 | 100% | 110 |
| T5 | 20 | 10 | 10 | 50% | 100 |
| T6 | 10 | 0 | 0 | 0% | 40 |
| T7 | 1 | 1 | 0 | 100% | 4 |

`resultados/trace_leitura.txt` mostra o percurso completo da leitura 5 do T2, reconstruído dos logs de cada nó.

## Limitações da emulação

Sem modelo de rádio (alcance, atenuação, colisões, interferência); a perda de pacotes só ocorre quando um nó é desligado, porque o UDP em `localhost` praticamente não perde datagramas. Topologia e rotas fixas, sem descoberta de rotas, sem confirmação (ACK) nem retransmissão; relógio único (mesma máquina), sem sincronização entre nós.

## Estrutura

```
rede_prn.py          programa único (seis papéis)
config.json          portas, vizinhos, TTL, intervalo
executar_testes.py   executa T1..T7
analisar.py          tabela de resultados e trace
logs/T1..T7/         logs e leituras de cada teste
resultados/          tabela e trace
```
