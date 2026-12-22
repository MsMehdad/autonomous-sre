import json
import os

import psycopg
from flask import Flask, jsonify, request
from kafka import KafkaProducer

app = Flask(__name__)


def connect_db():
    # Le mot de passe vient de la variable PGPASSWORD (secret Kubernetes)
    return psycopg.connect(host="postgres", dbname="orders", user="postgres", connect_timeout=5)


@app.get("/health")
def health():
    return jsonify(status="ok")


@app.post("/orders")
def create_order():
    data = request.get_json(silent=True) or {}
    try:
        order = {"id": int(data["id"]), "client": str(data["client"]), "montant": float(data["montant"])}
    except (KeyError, TypeError, ValueError):
        return jsonify(error="champs requis : id, client, montant"), 400

    try:
        # 1. Enregistrer dans PostgreSQL
        with connect_db() as conn:
            conn.execute("""CREATE TABLE IF NOT EXISTS orders (
                id INTEGER PRIMARY KEY,
                client TEXT NOT NULL,
                montant NUMERIC(10,2) NOT NULL,
                cree_le TIMESTAMP DEFAULT now())""")
            conn.execute(
                "INSERT INTO orders (id, client, montant) VALUES (%s, %s, %s) ON CONFLICT (id) DO NOTHING",
                (order["id"], order["client"], order["montant"]),
            )

        # 2. Publier l'événement dans Kafka
        producer = KafkaProducer(
            bootstrap_servers=os.getenv("KAFKA_SERVER", "kafka:9092"),
            value_serializer=lambda v: json.dumps(v).encode("utf-8"),
        )
        try:
            producer.send("orders", order).get(timeout=10)
        finally:
            producer.close(timeout=5)
    except Exception as error:
        app.logger.error("Commande %s en erreur : %s", order["id"], error)
        return jsonify(error="échec, voir les logs"), 500

    app.logger.warning("Commande %s enregistrée et publiée", order["id"])
    return jsonify(order), 201


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=8000)
