#!/usr/bin/env python3
"""
HARMATTAN-HUB — Unified control panel for the HARMATTAN suite.
Ports: Hub 8077 | Network 8088 | PT 8090 | Locate 8095
"""
from __future__ import annotations

import json
import os
import secrets
from pathlib import Path

import requests
from flask import Flask, jsonify, render_template, request

HOST = os.environ.get("HHUB_HOST", "127.0.0.1")
PORT = int(os.environ.get("HHUB_PORT", "8077"))
VERSION = "1.0.0"
DATA = Path(os.environ.get("HHUB_DATA", Path(__file__).parent / "data"))
DATA.mkdir(parents=True, exist_ok=True)
CFG_PATH = DATA / "hub_config.json"

SERVICES = [
    {"id": "network", "name": "HARMATTAN", "desc": "Recon LAN / Wi‑Fi", "url": os.environ.get("HARMATTAN_URL", "http://127.0.0.1:8088"), "health": "/api/health", "port": 8088},
    {"id": "pt", "name": "HARMATTAN-PT", "desc": "Pentest full cycle", "url": os.environ.get("HPT_URL", "http://127.0.0.1:8090"), "health": "/api/health", "port": 8090},
    {"id": "locate", "name": "HARMATTAN-LOCATE", "desc": "Localisation consentie", "url": os.environ.get("HLOC_URL", "http://127.0.0.1:8095"), "health": "/api/health", "port": 8095},
]

app = Flask(__name__)
app.config["SECRET_KEY"] = os.environ.get("HHUB_SECRET", secrets.token_hex(16))
TOKEN = os.environ.get("HHUB_TOKEN", "").strip() or secrets.token_urlsafe(20)


def load_cfg() -> dict:
    if CFG_PATH.exists():
        try:
            return json.loads(CFG_PATH.read_text())
        except Exception:
            pass
    return {"telegram_bot_token": "", "telegram_chat_id": "", "discord_webhook": "", "enabled": True}


def save_cfg(cfg: dict) -> None:
    CFG_PATH.write_text(json.dumps(cfg, indent=2))


def check_service(svc: dict) -> dict:
    url = svc["url"].rstrip("/") + svc["health"]
    try:
        r = requests.get(url, timeout=2)
        ok = r.status_code == 200
        ver = None
        try:
            ver = r.json().get("version")
        except Exception:
            pass
        return {"id": svc["id"], "name": svc["name"], "url": svc["url"], "ok": ok, "version": ver, "status": r.status_code}
    except Exception as e:
        return {"id": svc["id"], "name": svc["name"], "url": svc["url"], "ok": False, "version": None, "error": str(e)[:80]}


def send_alert(text: str) -> dict:
    cfg = load_cfg()
    if not cfg.get("enabled", True):
        return {"ok": False, "message": "alerts disabled"}
    results = {}
    token = cfg.get("telegram_bot_token") or ""
    chat = cfg.get("telegram_chat_id") or ""
    if token and chat:
        try:
            r = requests.post(
                f"https://api.telegram.org/bot{token}/sendMessage",
                json={"chat_id": chat, "text": text[:4000]},
                timeout=10,
            )
            results["telegram"] = r.status_code == 200
        except Exception as e:
            results["telegram"] = str(e)
    wh = cfg.get("discord_webhook") or ""
    if wh:
        try:
            r = requests.post(wh, json={"content": text[:1900]}, timeout=10)
            results["discord"] = r.status_code in (200, 204)
        except Exception as e:
            results["discord"] = str(e)
    if not results:
        return {"ok": False, "message": "Configure Telegram ou Discord dans le Hub"}
    return {"ok": True, "results": results}


@app.before_request
def auth():
    if request.path in ("/",) or request.path.startswith("/static"):
        return None
    if request.path == "/api/health":
        return None
    if request.path == "/api/alert" and request.method == "POST":
        # allow suite tools with shared hub token or any of suite tokens
        t = request.headers.get("X-Hub-Token") or request.headers.get("X-HLOC-Token") or request.headers.get("X-HPT-Token") or request.headers.get("X-Harmattan-Token")
        hub_t = load_cfg().get("ingest_token") or TOKEN
        if t and t == hub_t:
            return None
        # also accept configured ingest
        if t == TOKEN:
            return None
    if not request.path.startswith("/api"):
        return None
    t = request.headers.get("X-Hub-Token") or request.args.get("token") or request.cookies.get("hhub_token")
    if t != TOKEN:
        return jsonify({"ok": False, "error": "unauthorized"}), 401
    return None


@app.after_request
def cookies(resp):
    if request.path == "/":
        resp.set_cookie("hhub_token", TOKEN, httponly=True, samesite="Strict", max_age=86400 * 14)
    resp.headers["X-HARMATTAN-Hub"] = VERSION
    return resp


@app.route("/")
def index():
    return render_template("index.html", version=VERSION, token=TOKEN, services=SERVICES)


@app.route("/api/health")
def health():
    return jsonify({"ok": True, "version": VERSION, "service": "hub"})


@app.route("/api/status")
def status():
    return jsonify({"services": [check_service(s) for s in SERVICES], "version": VERSION})


@app.route("/api/config", methods=["GET"])
def cfg_get():
    cfg = load_cfg()
    # mask secrets
    safe = dict(cfg)
    if safe.get("telegram_bot_token"):
        safe["telegram_bot_token"] = safe["telegram_bot_token"][:6] + "…"
    return jsonify(safe)


@app.route("/api/config", methods=["POST"])
def cfg_set():
    data = request.get_json(force=True, silent=True) or {}
    cfg = load_cfg()
    for k in ("telegram_bot_token", "telegram_chat_id", "discord_webhook", "enabled", "ingest_token"):
        if k in data:
            cfg[k] = data[k]
    if not cfg.get("ingest_token"):
        cfg["ingest_token"] = TOKEN
    save_cfg(cfg)
    return jsonify({"ok": True})


@app.route("/api/alert", methods=["POST"])
def alert():
    data = request.get_json(force=True, silent=True) or {}
    text = (data.get("text") or data.get("message") or "").strip()
    source = data.get("source") or "hub"
    if not text:
        return jsonify({"ok": False, "error": "empty"}), 400
    msg = f"[HARMATTAN/{source}] {text}"
    return jsonify(send_alert(msg))


@app.route("/api/alert/test", methods=["POST"])
def alert_test():
    return jsonify(send_alert("[HARMATTAN/hub] Test alerte — configuration OK ✓"))


if __name__ == "__main__":
    cfg = load_cfg()
    if not cfg.get("ingest_token"):
        cfg["ingest_token"] = TOKEN
        save_cfg(cfg)
    print("=" * 60)
    print(f"  HARMATTAN-HUB v{VERSION}")
    print(f"  http://{HOST}:{PORT}")
    print(f"  Token: {TOKEN}")
    print("=" * 60)
    app.run(host=HOST, port=PORT, debug=False, threaded=True)
