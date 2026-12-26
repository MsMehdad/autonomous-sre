"""injecte une panne exemple:python chaos-engine/chaos.py postgres"""
import json 
import subprocess
import sys
from datetime import datetime
from pathlib import Path

PANNES={
    "postgres":["scale","deployment","postgres","--replicas=0"],
    "kafka-consumer":["scale","deployment","inventory-consumer","--replicas=0"],
    "panier":["scale","deployment","cartservice","--replicas=0"],
    "reseau":["patch","service","cartservice","-p",json.dumps({"spec":{"selector":{"app":"panne"}}})],
}
if len(sys.argv)!=2 or sys.argv[1] not in PANNES:
    raise SystemExit(f"Choisir:{','.join(PANNES)}")
nom=sys.argv[1]
subprocess.run(["kubectl",*PANNES[nom]],check=True)
with open(Path(__file__).with_name("pannes.jsonl"), "a", encoding="utf-8") as f:
    f.write(json.dumps({"panne": nom, "heure": datetime.now().isoformat(timespec="seconds")}) + "\n")