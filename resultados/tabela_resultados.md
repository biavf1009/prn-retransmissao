# Tabela de resultados

| Teste | Cenário | Geradas | Únicas em C | Duplicatas em C | Taxa de entrega | Envios S/R1/R2/R3/R4 | Total de envios | Descartes TTL=0 | Descartes duplicata | Outros descartes |
|---|---|--:|--:|--:|--:|---|--:|--:|--:|--:|
| T1 | Um caminho | 10 | 10 | 0 | 100.0% | 20/10/10/0/0 | 40 | 0 | 0 | 0 |
| T2 | Dois caminhos | 10 | 10 | 10 | 100.0% | 20/10/10/10/10 | 60 | 0 | 0 | 0 |
| T3 | Falha de R1 | 20 | 20 | 10 | 100.0% | 40/10/10/20/20 | 100 | 0 | 0 | 0 |
| T4 | Falha de R2 | 20 | 20 | 10 | 100.0% | 40/20/10/20/20 | 110 | 0 | 0 | 0 |
| T5 | R2 e R4 desligados | 20 | 10 | 10 | 50.0% | 40/20/10/20/10 | 100 | 0 | 0 | 0 |
| T6 | TTL inicial 2 | 10 | 0 | 0 | 0.0% | 20/10/0/10/0 | 40 | 20 | 0 | 0 |
| T7 | Pacote repetido | 1 | 1 | 0 | 100.0% | 2/1/1/0/0 | 4 | 0 | 1 | 0 |

## Conferência do T2 (enunciado, seção 10)

| Item | Esperado | Obtido |
|---|--:|--:|
| Leituras únicas em C | 10 | 10 |
| Duplicatas em C | 10 | 10 |
| Envios do sensor | 20 | 20 |
| Envios em cada retransmissor | 10 | R1=10, R2=10, R3=10, R4=10 |
| Encaminhamentos nos 4 retransmissores | 40 | 40 |
| Total de envios da rede | 60 | 60 |

## Tentativas, envios aceitos e recepções por nó

| Teste | Nó | Tentativas | Aceitos pelo socket | Erros | Recepções |
|---|---|--:|--:|--:|--:|
| T1 | S | 20 | 20 | 0 | 0 |
| T1 | R1 | 10 | 10 | 0 | 10 |
| T1 | R2 | 10 | 10 | 0 | 10 |
| T1 | C | 0 | 0 | 0 | 10 |
| T2 | S | 20 | 20 | 0 | 0 |
| T2 | R1 | 10 | 10 | 0 | 10 |
| T2 | R2 | 10 | 10 | 0 | 10 |
| T2 | R3 | 10 | 10 | 0 | 10 |
| T2 | R4 | 10 | 10 | 0 | 10 |
| T2 | C | 0 | 0 | 0 | 20 |
| T3 | S | 40 | 40 | 0 | 0 |
| T3 | R1 | 10 | 10 | 0 | 10 |
| T3 | R2 | 10 | 10 | 0 | 10 |
| T3 | R3 | 20 | 20 | 0 | 20 |
| T3 | R4 | 20 | 20 | 0 | 20 |
| T3 | C | 0 | 0 | 0 | 30 |
| T4 | S | 40 | 40 | 0 | 0 |
| T4 | R1 | 20 | 20 | 0 | 20 |
| T4 | R2 | 10 | 10 | 0 | 10 |
| T4 | R3 | 20 | 20 | 0 | 20 |
| T4 | R4 | 20 | 20 | 0 | 20 |
| T4 | C | 0 | 0 | 0 | 30 |
| T5 | S | 40 | 40 | 0 | 0 |
| T5 | R1 | 20 | 20 | 0 | 20 |
| T5 | R2 | 10 | 10 | 0 | 10 |
| T5 | R3 | 20 | 20 | 0 | 20 |
| T5 | R4 | 10 | 10 | 0 | 10 |
| T5 | C | 0 | 0 | 0 | 20 |
| T6 | S | 20 | 20 | 0 | 0 |
| T6 | R1 | 10 | 10 | 0 | 10 |
| T6 | R2 | 0 | 0 | 0 | 10 |
| T6 | R3 | 10 | 10 | 0 | 10 |
| T6 | R4 | 0 | 0 | 0 | 10 |
| T7 | S | 2 | 2 | 0 | 0 |
| T7 | R1 | 1 | 1 | 0 | 2 |
| T7 | R2 | 1 | 1 | 0 | 1 |
| T7 | C | 0 | 0 | 0 | 1 |
