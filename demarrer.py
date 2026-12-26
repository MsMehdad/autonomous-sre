"""
Démarre les accès (port-forward) et les 6 agents, lance le Coordinator,
puis arrête tout.

Usage (à la racine du projet) : python demarrer.py
"""
import socket
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.append(str(ROOT / "communication/a2a"))
from client import AGENTS

# port local : commande port-forward
ACCES = {
    9090: ["kubectl", "port-forward", "-n", "monitoring", "svc/prometheus-server", "9090:80"],
    3100: ["kubectl", "port-forward", "-n", "monitoring", "svc/loki", "3100:3100"],
}


def ouvert(port):
    """True si un programme écoute déjà sur ce port."""
    with socket.socket() as s:
        s.settimeout(1)
        return s.connect_ex(("127.0.0.1", port)) == 0


def attendre(port, secondes=30):
    for _ in range(secondes):
        if ouvert(port):
            return True
        time.sleep(1)
    return False


def main():
    logs = ROOT / "logs"
    logs.mkdir(exist_ok=True)
    commandes = dict(ACCES)
    for nom, port in AGENTS.items():
        commandes[port] = [sys.executable, str(ROOT / "communication/a2a/server.py"), nom]

    processus, fichiers = [], []
    try:
        for port, commande in commandes.items():
            if ouvert(port):
                print(f"Port {port} déjà utilisé : je ne relance rien.")
                continue
            journal = open(logs / f"{port}.log", "w", encoding="utf-8")
            fichiers.append(journal)
            processus.append(subprocess.Popen(commande, cwd=ROOT,
                                              stdout=journal, stderr=subprocess.STDOUT))
            etat = "ok" if attendre(port) else f"ÉCHEC, voir logs/{port}.log"
            print(f"Port {port} : {etat}")

        subprocess.run([sys.executable, str(ROOT / "agents/coordinator/agent_coordinator.py")], cwd=ROOT)
    finally:
        for p in processus:
            p.terminate()
        for f in fichiers:
            f.close()
        print("Tout est arrêté.")


if __name__ == "__main__":
    main()