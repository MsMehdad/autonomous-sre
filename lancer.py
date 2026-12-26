"""Lance tout : accès Loki et Prometheus, agents A2A, puis le Coordinator en boucle."""
import socket      # pour vérifier si un port est ouvert
import subprocess  # exécute les commandes comme un terminal
import sys
import time
from pathlib import Path

from communication.a2a.client import AGENTS

ROOT = Path(__file__).resolve().parent
ACCES = {
    3100: "service/loki 3100:3100",
    9090: "service/prometheus-server 9090:80",
}
PAUSE = 60  # secondes entre deux surveillances


def ouvert(port):
    with socket.socket() as s:
        s.settimeout(1)
        return s.connect_ex(("127.0.0.1", port)) == 0


def pid_ecoutant(port):
    """Numéro d'un processus qui écoute sur ce port (ou None)."""
    resultat = subprocess.run(["netstat", "-ano", "-p", "tcp"],
                              capture_output=True, text=True, encoding="oem", errors="replace")
    for ligne in resultat.stdout.splitlines():
        parties = ligne.split()
        if len(parties) >= 5 and parties[3] == "LISTENING" and parties[1].endswith(f":{port}"):
            return parties[4]
    return None


def arreter_ancien_agent(nom, pid):
    """Arrête le processus seulement si c'est bien server.py de cet agent."""
    commande = (
        f"$p = Get-CimInstance Win32_Process -Filter 'ProcessId = {pid}'; "
        f"if ($p -and $p.CommandLine -match 'server\\.py\\s+{nom}(\\s|$)') "
        f"{{ Stop-Process -Id {pid} -Force; exit 0 }} else {{ exit 2 }}"
    )
    if subprocess.run(["powershell", "-NoProfile", "-Command", commande]).returncode != 0:
        raise RuntimeError(f"Le port {AGENTS[nom]} est occupé par un autre programme (PID {pid}).")
    print(f"{nom} : ancien processus {pid} arrêté.")
    time.sleep(1)


def main():
    logs = ROOT / "logs"
    logs.mkdir(exist_ok=True)
    processus = []  # les programmes lancés, pour les arrêter à la fin

    def demarrer(nom, commande):
        """Lance une commande en arrière-plan. Ses messages vont dans logs\\<nom>.log."""
        journal = open(logs / f"{nom}.log", "w", encoding="utf-8")
        processus.append(subprocess.Popen(commande, cwd=ROOT, stdout=journal, stderr=journal))

    def ouvrir_acces():
        """Ouvre (ou rouvre) les accès à Loki et Prometheus."""
        for port, cible in ACCES.items():
            if not ouvert(port):
                demarrer(f"acces-{port}",
                         ["kubectl", "port-forward", "-n", "monitoring", *cible.split()])
                for _ in range(15):
                    if ouvert(port):
                        break
                    time.sleep(1)
                if not ouvert(port):
                    print(f"Attention : le port {port} ne s'ouvre pas, voir logs\\acces-{port}.log")

    try:
        # Étape 1 : ouvrir Loki et Prometheus
        ouvrir_acces()

        # Étape 2 : arrêter les anciens agents (tous les doublons), puis démarrer les 6
        for nom, port in AGENTS.items():
            while pid := pid_ecoutant(port):
                arreter_ancien_agent(nom, pid)

        for nom in AGENTS:
            print(f"Démarrage de {nom}...")
            demarrer(nom, [sys.executable, "communication/a2a/server.py", nom])

        for nom, port in AGENTS.items():
            debut = time.time()
            while not ouvert(port) and time.time() - debut < 20:
                time.sleep(1)
            if not ouvert(port):
                raise RuntimeError(f"{nom} ne démarre pas, voir logs\\{nom}.log")
            print(f"{nom} : prêt sur le port {port}")
        # Mode test automatique
        if "--test" in sys.argv:
            subprocess.run([sys.executable, "evaluation/campagne.py", *sys.argv[2:]], cwd=ROOT)
            return
        # Étape 3 : surveiller en boucle
        while True:
            ouvrir_acces()
            print(f"\n--- Surveillance {time.strftime('%H:%M:%S')} ---")
            subprocess.run([sys.executable, "agents/coordinator/coordinator.py"], cwd=ROOT)
            time.sleep(PAUSE)
    except KeyboardInterrupt:  # Ctrl + C
        print("\nArrêt.")
    finally:
        for p in processus:  # fermer tout ce qu'on a lancé
            if p.poll() is None:
                p.terminate()


if __name__ == "__main__":
    main()