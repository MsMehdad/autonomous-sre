import json
import os

from kafka import KafkaConsumer

ROLE = os.environ["ROLE"]
MESSAGES = {
    "notification": "client prévenu pour la commande",
    "inventory": "stock mis à jour (simulation) pour la commande",
}

consumer = KafkaConsumer(
    "orders",
    bootstrap_servers="kafka:9092",
    group_id=ROLE,
    auto_offset_reset="earliest",
)
print(f"{ROLE} : en attente de commandes", flush=True)

for message in consumer:
    try:
        order = json.loads(message.value)
        print(f"{ROLE} : {MESSAGES[ROLE]} {order['id']}", flush=True)
    except (ValueError, KeyError, TypeError):
        print(f"{ROLE} : message ignoré", flush=True)