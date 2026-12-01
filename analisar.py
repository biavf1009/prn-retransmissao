#!/usr/bin/env python3
"""Consolida os logs de logs/T1..T7 e gera resultados/.

Saídas:
  resultados/tabela_resultados.csv   métricas por teste
  resultados/tabela_resultados.md    mesma tabela em Markdown + conferência do T2
  resultados/trace_leitura.txt       percurso de uma leitura reconstruído dos logs
Uso:
    python3 analisar.py                 # trace da leitura 5 de T2
    python3 analisar.py --trace-teste T2 --trace-seq 7
"""
import argparse
import csv
import glob
import os
from collections import Counter, defaultdict

AQUI = os.path.dirname(os.path.abspath(__file__))
NOS = ["S", "R1", "R2", "R3", "R4", "C"]
MOTIVOS = ["DESCARTE_TTL_ZERO", "DESCARTE_DUPLICATA", "DESCARTE_TTL_NEGATIVO",
           "DESCARTE_FORMATO", "DESCARTE_REMETENTE", "DESCARTE_DESTINO"]
DESCRICAO = {
    "T1": "Um caminho", "T2": "Dois caminhos", "T3": "Falha de R1",
    "T4": "Falha de R2", "T5": "R2 e R4 desligados", "T6": "TTL inicial 2",
    "T7": "Pacote repetido",
}


def ler_eventos(pasta):
    ev = []
    for arq in glob.glob(os.path.join(pasta, "*.log.csv")):
        with open(arq, newline="", encoding="utf-8") as f:
            ev.extend(csv.DictReader(f))
    ev.sort(key=lambda e: e["horario"])
    return ev


def metricas(pasta):
    ev = ler_eventos(pasta)
    c = Counter(e["acao"] for e in ev)
    envios = Counter(e["no"] for e in ev if e["acao"] == "ENVIO_ACEITO")
    tentativas = Counter(e["no"] for e in ev if e["acao"] == "ENVIO_TENTATIVA")
    erros = Counter(e["no"] for e in ev if e["acao"] == "ENVIO_ERRO")
    descartes = Counter(e["acao"] for e in ev if e["acao"].startswith("DESCARTE"))
    descartes_no = defaultdict(Counter)
    for e in ev:
        if e["acao"].startswith("DESCARTE"):
            descartes_no[e["no"]][e["acao"]] += 1
    geradas = c["GERACAO_LEITURA"]
    unicas = c["ENTREGA_UNICA"]
    return dict(
        geradas=geradas, unicas=unicas, duplicatas_c=c["DUPLICATA"],
        taxa=(100.0 * unicas / geradas) if geradas else 0.0,
        envios=envios, tentativas=tentativas, erros=erros,
        total_envios=sum(envios.values()), descartes=descartes,
        descartes_no=descartes_no,
        recepcoes=Counter(e["no"] for e in ev if e["acao"] == "RECEPCAO"),
    )


def trace(pasta, seq):
    ev = [e for e in ler_eventos(pasta)
          if e["sequencia"] == str(seq) or (e["acao"] in ("PAUSA_SENSOR",) and False)]
    linhas = [f"Percurso da leitura (S, {seq}) — pasta {os.path.basename(pasta)}",
              "horario | nó | remetente | próximo | ttl | ação | detalhe", "-" * 100]
    for e in ev:
        linhas.append(" | ".join([e["horario"][11:], e["no"], e["remetente"] or "-",
                                  e["proximo"] or "-", e["ttl"] or "-", e["acao"],
                                  e["detalhe"]]))
    return "\n".join(linhas)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--logs", default=os.path.join(AQUI, "logs"))
    ap.add_argument("--saida", default=os.path.join(AQUI, "resultados"))
    ap.add_argument("--trace-teste", default="T2")
    ap.add_argument("--trace-seq", type=int, default=5)
    a = ap.parse_args()
    os.makedirs(a.saida, exist_ok=True)

    testes = [t for t in sorted(DESCRICAO) if os.path.isdir(os.path.join(a.logs, t))]
    res = {t: metricas(os.path.join(a.logs, t)) for t in testes}

    cab = ["teste", "descricao", "geradas", "unicas_entregues", "duplicatas_em_C",
           "taxa_entrega_pct", "envios_S", "envios_R1", "envios_R2", "envios_R3",
           "envios_R4", "total_envios", "desc_ttl_zero", "desc_duplicata",
           "desc_outros", "erros_envio"]
    linhas = []
    for t in testes:
        m = res[t]
        outros = sum(v for k, v in m["descartes"].items()
                     if k not in ("DESCARTE_TTL_ZERO", "DESCARTE_DUPLICATA"))
        linhas.append([t, DESCRICAO[t], m["geradas"], m["unicas"], m["duplicatas_c"],
                       f"{m['taxa']:.1f}", *[m["envios"][n] for n in NOS[:5]],
                       m["total_envios"], m["descartes"]["DESCARTE_TTL_ZERO"],
                       m["descartes"]["DESCARTE_DUPLICATA"], outros,
                       sum(m["erros"].values())])
    with open(os.path.join(a.saida, "tabela_resultados.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(cab)
        w.writerows(linhas)

    md = ["# Tabela de resultados", "",
          "| Teste | Cenário | Geradas | Únicas em C | Duplicatas em C | Taxa de entrega | Envios S/R1/R2/R3/R4 | Total de envios | Descartes TTL=0 | Descartes duplicata | Outros descartes |",
          "|---|---|--:|--:|--:|--:|---|--:|--:|--:|--:|"]
    for l in linhas:
        md.append(f"| {l[0]} | {l[1]} | {l[2]} | {l[3]} | {l[4]} | {l[5]}% | "
                  f"{l[6]}/{l[7]}/{l[8]}/{l[9]}/{l[10]} | {l[11]} | {l[12]} | {l[13]} | {l[14]} |")
    if "T2" in res:
        m = res["T2"]
        md += ["", "## Conferência do T2 (enunciado, seção 10)", "",
               "| Item | Esperado | Obtido |", "|---|--:|--:|",
               f"| Leituras únicas em C | 10 | {m['unicas']} |",
               f"| Duplicatas em C | 10 | {m['duplicatas_c']} |",
               f"| Envios do sensor | 20 | {m['envios']['S']} |",
               f"| Envios em cada retransmissor | 10 | {', '.join(f'{n}={m['envios'][n]}' for n in NOS[1:5])} |",
               f"| Encaminhamentos nos 4 retransmissores | 40 | {sum(m['envios'][n] for n in NOS[1:5])} |",
               f"| Total de envios da rede | 60 | {m['total_envios']} |"]
    md += ["", "## Tentativas, envios aceitos e recepções por nó", "",
           "| Teste | Nó | Tentativas | Aceitos pelo socket | Erros | Recepções |", "|---|---|--:|--:|--:|--:|"]
    for t in testes:
        m = res[t]
        for n in NOS:
            if m["tentativas"][n] or m["recepcoes"][n]:
                md.append(f"| {t} | {n} | {m['tentativas'][n]} | {m['envios'][n]} | {m['erros'][n]} | {m['recepcoes'][n]} |")
    with open(os.path.join(a.saida, "tabela_resultados.md"), "w", encoding="utf-8") as f:
        f.write("\n".join(md) + "\n")

    pasta_tr = os.path.join(a.logs, a.trace_teste)
    if os.path.isdir(pasta_tr):
        with open(os.path.join(a.saida, "trace_leitura.txt"), "w", encoding="utf-8") as f:
            f.write(trace(pasta_tr, a.trace_seq) + "\n")

    print("\n".join(md))
    print(f"\nArquivos gerados em {a.saida}")


if __name__ == "__main__":
    main()
