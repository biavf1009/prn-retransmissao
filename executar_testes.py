#!/usr/bin/env python3
"""Executa os testes obrigatórios T1..T7 do trabalho PRN.

Cada teste: pasta própria em logs/<Tn>/, todos os processos novos (registros
de duplicatas reiniciados), receptores iniciados antes do sensor, espera final
de pelo menos 5 s antes de encerrar os receptores.

Uso:
    python3 executar_testes.py                # todos os testes (T1..T7)
    python3 executar_testes.py T2 T4          # apenas alguns
    python3 executar_testes.py --intervalo 0.2 --espera-final 1   # modo rápido (só para depurar)
"""
import argparse
import os
import shutil
import signal
import subprocess
import sys
import time
from datetime import datetime

AQUI = os.path.dirname(os.path.abspath(__file__))
PROGRAMA = os.path.join(AQUI, "rede_prn.py")

TODOS = ["S", "R1", "R2", "R3", "R4", "C"]

# nome: dict(nos=..., leituras=..., desligar=[...], ttl=..., repetido=bool)
TESTES = {
    "T1": dict(desc="Um caminho (S R1 R2 C)", nos=["S", "R1", "R2", "C"], leituras=10),
    "T2": dict(desc="Dois caminhos (6 nós)", nos=TODOS, leituras=10),
    "T3": dict(desc="Falha de R1", nos=TODOS, leituras=20, desligar=["R1"]),
    "T4": dict(desc="Falha de R2", nos=TODOS, leituras=20, desligar=["R2"]),
    "T5": dict(desc="Dois caminhos interrompidos (R2 e R4)", nos=TODOS, leituras=20, desligar=["R2", "R4"]),
    "T6": dict(desc="TTL inicial 2 (insuficiente)", nos=TODOS, leituras=10, ttl=2),
    "T7": dict(desc="Pacote repetido (2 cópias idênticas a R1)", nos=["S", "R1", "R2", "C"], repetido=True),
}


def log(msg, arq):
    linha = f"{datetime.now().isoformat(timespec='microseconds')} {msg}"
    print(linha, flush=True)
    arq.write(linha + "\n")
    arq.flush()


def iniciar(papel, run_id, pasta, extras=()):
    cmd = [sys.executable, PROGRAMA, "--papel", papel, "--run-id", run_id,
           "--pasta", pasta, *extras]
    return subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)


def encerrar(proc):
    if proc.poll() is None:
        proc.send_signal(signal.SIGTERM)
        try:
            proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            proc.kill()


def rodar_teste(nome, t, intervalo, espera_final, espera_transito, raiz):
    pasta = os.path.join(raiz, nome)
    shutil.rmtree(pasta, ignore_errors=True)        # estado limpo a cada teste
    os.makedirs(pasta)
    run_id = f"{nome}-{datetime.now().strftime('%Y%m%d-%H%M%S')}"
    with open(os.path.join(pasta, "execucao.log"), "w", encoding="utf-8") as ev:
        log(f"=== {nome}: {t['desc']} | run_id={run_id}", ev)
        procs = {}
        # receptores antes do sensor
        for papel in [n for n in t["nos"] if n != "S"]:
            procs[papel] = iniciar(papel, run_id, pasta)
        time.sleep(1.0)
        log(f"receptores iniciados: {sorted(procs)}", ev)

        extras = ["--intervalo", str(intervalo)]
        if "ttl" in t:
            extras += ["--ttl-inicial", str(t["ttl"])]
        if t.get("repetido"):
            extras += ["--modo-repetido"]
        else:
            extras += ["--leituras", str(t["leituras"])]
            if t.get("desligar"):
                extras += ["--pausar-apos", "10"]
        sensor = iniciar("S", run_id, pasta, extras)
        log(f"sensor iniciado ({' '.join(extras)})", ev)

        if t.get("desligar"):
            marca = os.path.join(pasta, "sensor_pausado")
            while not os.path.exists(marca):
                if sensor.poll() is not None:
                    raise RuntimeError("sensor terminou antes da pausa")
                time.sleep(0.1)
            log("sensor pausado após enviar as duas cópias da leitura 10", ev)
            time.sleep(espera_transito)               # mensagens em trânsito
            for papel in t["desligar"]:
                encerrar(procs[papel])
                log(f"INTERRUPCAO: nó {papel} desligado (após leitura 10)", ev)
            open(os.path.join(pasta, "retomar"), "w").close()
            log("sensor retomado a partir da leitura 11", ev)

        sensor.wait()
        log("sensor terminou", ev)
        log(f"aguardando {espera_final}s para pacotes pendentes", ev)
        time.sleep(espera_final)
        for papel, p in procs.items():
            encerrar(p)
        log("todos os nós encerrados", ev)
        for papel, p in list(procs.items()) + [("S", sensor)]:
            err = p.stderr.read().decode(errors="replace") if p.stderr else ""
            if err.strip():
                log(f"STDERR de {papel}: {err.strip()}", ev)
    for nomearq in ("sensor_pausado", "retomar"):
        caminho = os.path.join(pasta, nomearq)
        if os.path.exists(caminho):
            os.remove(caminho)


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("testes", nargs="*", help="ex.: T1 T3 (padrão: todos)")
    ap.add_argument("--intervalo", type=float, default=2.0, help="s entre leituras (enunciado: 2)")
    ap.add_argument("--espera-final", type=float, default=6.0, help="s antes de encerrar receptores (enunciado: >= 5)")
    ap.add_argument("--espera-transito", type=float, default=3.0, help="s de espera antes de desligar nós")
    ap.add_argument("--saida", default=os.path.join(AQUI, "logs"))
    a = ap.parse_args()
    escolhidos = a.testes or list(TESTES)
    for nome in escolhidos:
        rodar_teste(nome, TESTES[nome], a.intervalo, a.espera_final, a.espera_transito, a.saida)
    print("Concluído. Rode: python3 analisar.py")


if __name__ == "__main__":
    main()
