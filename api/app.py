import os
import time
import logging
import signal
from flask import Flask, jsonify, request
import psycopg

app = Flask(__name__)
logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")

def connect():
    return psycopg.connect(host=os.environ["DB_HOST"], dbname=os.environ["DB_NAME"],
                           user=os.environ["DB_USER"], password=os.environ["DB_PASSWORD"],
                           connect_timeout=2, options="-c statement_timeout=2000")

def query(sql, args=(), delays=(0, 1, 2, 4)):
    for i, delay in enumerate(delays, 1):
        if delay:
            time.sleep(delay)
        try:
            with connect() as conn:
                with conn.cursor() as cur:
                    cur.execute("CREATE TABLE IF NOT EXISTS notes (id TEXT PRIMARY KEY, body TEXT NOT NULL)")
                    cur.execute(sql, args)
                    return cur.fetchall() if cur.description else []
        except psycopg.OperationalError:
            app.logger.warning("Database unavailable; attempt %s/%s", i, len(delays))
    raise psycopg.OperationalError("Database unavailable")

@app.errorhandler(psycopg.OperationalError)
def unavailable(_error):
    return jsonify(error="Database temporarily unavailable"), 503

@app.get("/health")
def health():
    try:
        with connect() as conn:
            conn.execute("SELECT 1")
        return jsonify(status="healthy")
    except psycopg.OperationalError:
        return unavailable(None)

@app.put("/notes/<note_id>")
def put_note(note_id):
    payload = request.get_json(silent=True) or {}
    body = payload.get("body")
    if not isinstance(body, str) or not body or len(body) > 500:
        return jsonify(error="body must be 1-500 characters"), 400
    query("INSERT INTO notes(id, body) VALUES (%s, %s) ON CONFLICT (id) DO UPDATE SET body = EXCLUDED.body", (note_id, body))
    return jsonify(id=note_id, body=body), 200

@app.get("/notes/<note_id>")
def get_note(note_id):
    rows = query("SELECT id, body FROM notes WHERE id = %s", (note_id,))
    if not rows:
        return jsonify(error="Not found"), 404
    return jsonify(id=rows[0][0], body=rows[0][1])

if __name__ == "__main__":
    # Controlled lab-only process failure signal (not exposed via HTTP).
    signal.signal(signal.SIGUSR1, lambda *_: os._exit(1))
    app.run(host="0.0.0.0", port=8000, threaded=True)
