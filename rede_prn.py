#!/usr/bin/env python3
"""Rede por pacotes PRN com retransmissão (emulação com sockets UDP).

Um único programa, seis papéis: S (sensor), R1, R2, R3, R4 (retransmissores)
e C (coletor).  Cada nó é um processo, com uma porta UDP fixa usada tanto
para receber quanto para enviar.  A configuração (portas e vizinhos) fica
em config.json.

Exemplos:
    python3 rede_prn.py --papel C  --run-id demo --pasta logs/demo
    python3 rede_prn.py --papel R1 --run-id demo --pasta logs/demo
    python3 rede_prn.py --papel S  --run-id demo --pasta logs/demo --leituras 10
"""
import argparse
import csv
import json
import os
import random
import signal
import socket
import sys
import time
from datetime import datetime

CAMPOS_LOG = ["run_id", "horario", "no", "origem", "sequencia",
              "remetente", "proximo", "ttl", "acao", "detalhe"]
CAMPOS_LEITURAS = ["run_id", "origem", "sequencia", "temperatura_c",
                   "ttl_recebido", "horario", "ultimo_retransmissor"]

# Ações registradas nos logs (vocabulário fixo, usado também pela análise)
GERACAO = "GERACAO_LEITURA"
ENVIO_TENTATIVA = "ENVIO_TENTATIVA"
ENVIO_ACEITO = "ENVIO_ACEITO"
ENVIO_ERRO = "ENVIO_ERRO"
RECEPCAO = "RECEPCAO"
ENTREGA_UNICA = "ENTREGA_UNICA"
DUPLICATA = "DUPLICATA"
DESCARTE_TTL_ZERO = "DESCARTE_TTL_ZERO"
DESCARTE_TTL_NEGATIVO = "DESCARTE_TTL_NEGATIVO"
DESCARTE_DUPLICATA = "DESCARTE_DUPLICATA"
DESCARTE_FORMATO = "DESCARTE_FORMATO"
DESCARTE_REMETENTE = "DESCARTE_REMETENTE"
DESCARTE_DESTINO = "DESCARTE_DESTINO"
PAUSA = "PAUSA_SENSOR"
RETOMADA = "RETOMADA_SENSOR"
INICIO = "NO_INICIADO"
FIM = "NO_ENCERRADO"


def agora():
    return datetime.now().isoformat(timespec="microseconds")


class Registro:
    """Log CSV com flush a cada evento (sobrevive a um kill do processo)."""

    def __init__(self, caminho, run_id, no):
        self.run_id, self.no = run_id, no
        novo = not os.path.exists(caminho)
        self.f = open(caminho, "a", newline="", encoding="utf-8")
        self.w = csv.writer(self.f)
        if novo:
            self.w.writerow(CAMPOS_LOG)
        self.f.flush()

    def evento(self, acao, origem="", sequencia="", remetente="", proximo="",
               ttl="", detalhe=""):
        self.w.writerow([self.run_id, agora(), self.no, origem, sequencia,
                         remetente, proximo, ttl, acao, detalhe])
        self.f.flush()


def validar_pacote(bruto):
    """Devolve (pacote, None) se válido, ou (None, motivo)."""
    try:
        p = json.loads(bruto.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError):
        return None, "JSON inválido"
    if not isinstance(p, dict):
        return None, "pacote não é um objeto JSON"
    esperado = {"origem", "destino", "sequencia", "ttl", "temperatura_c"}
    if set(p.keys()) != esperado:
        return None, "campos ausentes ou extras"
    if not isinstance(p["origem"], str) or not isinstance(p["destino"], str):
        return None, "origem/destino devem ser texto"
    # bool é subclasse de int em Python: precisa ser rejeitado explicitamente
    for campo in ("sequencia", "ttl"):
        if isinstance(p[campo], bool) or not isinstance(p[campo], int):
            return None, f"{campo} deve ser inteiro"
    if isinstance(p["temperatura_c"], bool) or \
            not isinstance(p["temperatura_c"], (int, float)):
        return None, "temperatura_c deve ser numérica"
    if p["origem"] != "S":
        return None, "origem diferente de S"
    if p["sequencia"] < 1:
        return None, "sequencia deve ser >= 1"
    return p, None


class No:
    def __init__(self, args, cfg):
        self.args, self.cfg = args, cfg
        self.papel = args.papel
        self.info = cfg["nos"][self.papel]
        self.host = cfg["host"]
        self.porta_para_no = {n["porta"]: nome for nome, n in cfg["nos"].items()}
        os.makedirs(args.pasta, exist_ok=True)
        self.log = Registro(os.path.join(args.pasta, f"{self.papel}.log.csv"),
                            args.run_id, self.papel)
        self.sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self.sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        self.sock.bind((self.host, self.info["porta"]))   # mesma porta p/ rx e tx
        self.sock.settimeout(0.3)
        self.encaminhados = set()          # identificadores já encaminhados
        self.vistos_c = set()              # identificadores já salvos (coletor)
        self.rodando = True
        signal.signal(signal.SIGTERM, self._parar)
        signal.signal(signal.SIGINT, self._parar)
        self.log.evento(INICIO, detalhe=f"porta={self.info['porta']}")

    def _parar(self, *_):
        self.rodando = False

    # ---------------------------------------------------------------- envio
    def enviar(self, destino, pacote):
        """Tentativa -> aceito/erro, registrados separadamente."""
        o, s, t = pacote["origem"], pacote["sequencia"], pacote["ttl"]
        self.log.evento(ENVIO_TENTATIVA, o, s, proximo=destino, ttl=t)
        try:
            dados = json.dumps(pacote).encode("utf-8")
            self.sock.sendto(dados, (self.host, self.cfg["nos"][destino]["porta"]))
        except OSError as e:
            self.log.evento(ENVIO_ERRO, o, s, proximo=destino, ttl=t,
                            detalhe=str(e))
            return False
        self.log.evento(ENVIO_ACEITO, o, s, proximo=destino, ttl=t,
                        detalhe="aceito pelo socket (não garante chegada)")
        return True

    # -------------------------------------------------------------- recepção
    def receber(self):
        """Devolve (bruto, remetente_nome_ou_None, addr) ou None no timeout."""
        try:
            bruto, addr = self.sock.recvfrom(65535)
        except socket.timeout:
            return None
        except ConnectionResetError:        # Windows: ICMP de porta fechada
            return None
        except OSError:
            return None
        rem = None
        if addr[0] == self.host:
            rem = self.porta_para_no.get(addr[1])
        return bruto, rem, addr

    # ------------------------------------------------------------ retransmissor
    def laco_retransmissor(self):
        permitidos = set(self.info["recebe_de"])
        prox = self.info["envia_para"][0]
        while self.rodando:
            r = self.receber()
            if r is None:
                continue
            bruto, rem, addr = r
            if rem not in permitidos:
                self.log.evento(DESCARTE_REMETENTE, remetente=rem or f"{addr[0]}:{addr[1]}",
                                detalhe="remetente não previsto")
                continue
            p, erro = validar_pacote(bruto)
            if p is None:
                self.log.evento(DESCARTE_FORMATO, remetente=rem, detalhe=erro)
                continue
            o, s, t = p["origem"], p["sequencia"], p["ttl"]
            self.log.evento(RECEPCAO, o, s, remetente=rem, ttl=t)
            if p["destino"] != "C":
                self.log.evento(DESCARTE_DESTINO, o, s, rem, ttl=t,
                                detalhe=f"destino={p['destino']}")
                continue
            if t < 0:
                self.log.evento(DESCARTE_TTL_NEGATIVO, o, s, rem, ttl=t)
                continue
            if (o, s) in self.encaminhados:
                self.log.evento(DESCARTE_DUPLICATA, o, s, rem, ttl=t,
                                detalhe="identificador já encaminhado")
                continue
            if t == 0:
                self.log.evento(DESCARTE_TTL_ZERO, o, s, rem, ttl=t,
                                detalhe="limite de saltos")
                continue
            saida = dict(p)
            saida["ttl"] = t - 1
            if self.enviar(prox, saida):          # só marca após o socket aceitar
                self.encaminhados.add((o, s))

    # ----------------------------------------------------------------- coletor
    def laco_coletor(self):
        permitidos = set(self.info["recebe_de"])
        caminho = os.path.join(self.args.pasta, "leituras_C.csv")
        novo = not os.path.exists(caminho)
        arq = open(caminho, "a", newline="", encoding="utf-8")
        w = csv.writer(arq)
        if novo:
            w.writerow(CAMPOS_LEITURAS)
            arq.flush()
        while self.rodando:
            r = self.receber()
            if r is None:
                continue
            bruto, rem, addr = r
            if rem not in permitidos:
                self.log.evento(DESCARTE_REMETENTE, remetente=rem or f"{addr[0]}:{addr[1]}",
                                detalhe="remetente não previsto")
                continue
            p, erro = validar_pacote(bruto)
            if p is None:
                self.log.evento(DESCARTE_FORMATO, remetente=rem, detalhe=erro)
                continue
            o, s, t = p["origem"], p["sequencia"], p["ttl"]
            self.log.evento(RECEPCAO, o, s, remetente=rem, ttl=t)
            if p["destino"] != "C":
                self.log.evento(DESCARTE_DESTINO, o, s, rem, ttl=t,
                                detalhe=f"destino={p['destino']}")
                continue
            if t < 0:
                self.log.evento(DESCARTE_TTL_NEGATIVO, o, s, rem, ttl=t)
                continue
            if (o, s) in self.vistos_c:
                self.log.evento(DUPLICATA, o, s, rem, ttl=t,
                                detalhe="cópia repetida registrada")
                continue
            self.vistos_c.add((o, s))
            w.writerow([self.args.run_id, o, s, p["temperatura_c"], t, agora(), rem])
            arq.flush()
            self.log.evento(ENTREGA_UNICA, o, s, rem, ttl=t,
                            detalhe=f"temperatura_c={p['temperatura_c']}")
        arq.close()

    # ------------------------------------------------------------------ sensor
    def laco_sensor(self):
        a, cfg = self.args, self.cfg
        rng = random.Random(cfg["semente_temperatura"])
        ttl_ini = a.ttl_inicial if a.ttl_inicial is not None else cfg["ttl_inicial"]
        intervalo = a.intervalo if a.intervalo is not None else cfg["intervalo_s"]
        destinos = self.info["envia_para"]
        arq_pausa = os.path.join(a.pasta, "sensor_pausado")
        arq_retomar = os.path.join(a.pasta, "retomar")

        if a.modo_repetido:                      # Teste T7: uma leitura, 2 cópias a R1
            temp = round(rng.uniform(20.0, 35.0), 1)
            base = {"origem": "S", "destino": "C", "sequencia": 1,
                    "ttl": ttl_ini, "temperatura_c": temp}
            self.log.evento(GERACAO, "S", 1, ttl=ttl_ini,
                            detalhe=f"temperatura_c={temp} (modo repetido)")
            for _ in range(2):
                cop = dict(base)
                cop["ttl"] = ttl_ini - 1        # TTL recebido em R1 = 2 (com ttl_ini=3)
                self.enviar("R1", cop)
            return

        for seq in range(a.inicio, a.inicio + a.leituras):
            if not self.rodando:
                break
            temp = round(rng.uniform(20.0, 35.0), 1)
            base = {"origem": "S", "destino": "C", "sequencia": seq,
                    "ttl": ttl_ini, "temperatura_c": temp}
            self.log.evento(GERACAO, "S", seq, ttl=ttl_ini,
                            detalhe=f"temperatura_c={temp}")
            for d in destinos:                  # cópia independente por caminho
                cop = dict(base)
                cop["ttl"] = ttl_ini - 1
                self.enviar(d, cop)
            if a.pausar_apos and seq == a.pausar_apos:
                self.log.evento(PAUSA, "S", seq, detalhe="aguardando arquivo 'retomar'")
                open(arq_pausa, "w").close()
                while self.rodando and not os.path.exists(arq_retomar):
                    time.sleep(0.2)
                self.log.evento(RETOMADA, "S", seq + 1, detalhe="retomando a partir da leitura seguinte")
                continue
            time.sleep(intervalo)

    # --------------------------------------------------------------------- run
    def executar(self):
        try:
            if self.papel == "S":
                self.laco_sensor()
                if self.args.permanecer:           # mantém o processo vivo até o SIGTERM
                    while self.rodando:
                        time.sleep(0.2)
            elif self.papel == "C":
                self.laco_coletor()
            else:
                self.laco_retransmissor()
        finally:
            self.log.evento(FIM)
            self.sock.close()


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--papel", required=True, choices=["S", "R1", "R2", "R3", "R4", "C"])
    ap.add_argument("--config", default=os.path.join(os.path.dirname(os.path.abspath(__file__)), "config.json"))
    ap.add_argument("--run-id", default=datetime.now().strftime("run%Y%m%d%H%M%S"))
    ap.add_argument("--pasta", default="logs/manual", help="pasta de logs/leituras da execução")
    # opções do sensor
    ap.add_argument("--leituras", type=int, default=10)
    ap.add_argument("--inicio", type=int, default=1, help="primeira sequência (padrão 1)")
    ap.add_argument("--intervalo", type=float, default=None, help="segundos entre leituras (padrão: config)")
    ap.add_argument("--ttl-inicial", type=int, default=None, help="TTL inicial (padrão: config = 3)")
    ap.add_argument("--pausar-apos", type=int, default=0,
                    help="pausa após enviar as duas cópias desta leitura e espera o arquivo 'retomar'")
    ap.add_argument("--modo-repetido", action="store_true", help="T7: duas cópias idênticas de 1 leitura a R1")
    ap.add_argument("--permanecer", action="store_true", help="sensor não encerra ao terminar as leituras")
    args = ap.parse_args()
    with open(args.config, encoding="utf-8") as f:
        cfg = json.load(f)
    No(args, cfg).executar()


if __name__ == "__main__":
    sys.exit(main())
