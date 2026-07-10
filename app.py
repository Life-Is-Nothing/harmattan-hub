#!/usr/bin/env python3
"""
HARMATTAN-HUB — Unified control panel for the HARMATTAN suite.
Ports: Hub 8077 | Network 8088 | Sahel 8099 | Cortex 8100 | PT 8090 | Locate 8095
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
VERSION = "1.2.0"
DATA = Path(os.environ.get("HHUB_DATA", Path(__file__).parent / "data"))
DATA.mkdir(parents=True, exist_ok=True)
# Prefer env override, then user sidecar if main is unreadable/unwritable
_cfg_main = DATA / "hub_config.json"
_cfg_user = DATA / "hub_config.user.json"
if os.environ.get("HHUB_CFG"):
    CFG_PATH = Path(os.environ["HHUB_CFG"])
elif _cfg_main.exists() and not os.access(_cfg_main, os.R_OK):
    CFG_PATH = _cfg_user if _cfg_user.exists() else _cfg_main
elif _cfg_main.exists() and not os.access(_cfg_main, os.W_OK) and _cfg_user.exists():
    CFG_PATH = _cfg_user
else:
    CFG_PATH = _cfg_main

# Core suite first (fluidity), then companions
SERVICES = [
    {
        "id": "network",
        "name": "HARMATTAN Network",
        "desc": "Recon LAN · topologie · trafic · scan maison",
        "url": os.environ.get("HARMATTAN_URL", "http://127.0.0.1:8088"),
        "health": "/api/health",
        "port": 8088,
        "links": [
            {"label": "Dashboard", "path": "/"},
            {"label": "Trafic", "path": "/#traffic"},
            {"label": "Topologie", "path": "/#topology"},
        ],
    },
    {
        "id": "sahel",
        "name": "SAHEL SHIELD",
        "desc": "SOC · alertes · playbooks · corrélation",
        "url": os.environ.get("SAHEL_URL", "http://127.0.0.1:8099"),
        "health": "/api/health",
        "port": 8099,
        "links": [
            {"label": "Dashboard", "path": "/"},
            {"label": "Alertes", "path": "/alerts"},
            {"label": "Paquets", "path": "/packets"},
            {"label": "Corrélation", "path": "/correlation"},
        ],
    },
    {
        "id": "cortex",
        "name": "HARMATTAN Cortex",
        "desc": "IA · pipeline · phishing · NIDS · malware",
        "url": os.environ.get("CORTEX_URL", "http://127.0.0.1:8100"),
        "health": "/api/health",
        "port": 8100,
        "links": [
            {"label": "Pipeline", "path": "/#pipeline"},
            {"label": "Historique", "path": "/#history"},
        ],
    },
    {
        "id": "pt",
        "name": "HARMATTAN-PT",
        "desc": "Pentest full cycle · wizard · retest",
        "url": os.environ.get("HPT_URL", "http://127.0.0.1:8090"),
        "health": "/api/health",
        "port": 8090,
        "links": [
            {"label": "Dashboard", "path": "/"},
            {"label": "Opérations", "path": "/#ops"},
        ],
    },
    {
        "id": "locate",
        "name": "HARMATTAN-LOCATE",
        "desc": "Localisation consentie",
        "url": os.environ.get("HLOC_URL", "http://127.0.0.1:8095"),
        "health": "/api/health",
        "port": 8095,
        "links": [{"label": "Ouvrir", "path": "/"}],
    },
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
    """Write config; if root-owned file blocks us, write a user fallback."""
    text = json.dumps(cfg, indent=2)
    try:
        CFG_PATH.write_text(text)
        return
    except PermissionError:
        pass
    # Fallback: user-writable sidecar (same dir if possible, else /tmp)
    alt = CFG_PATH.with_name("hub_config.user.json")
    try:
        alt.write_text(text)
        # Prefer loading this next time
        try:
            if CFG_PATH.exists() and not os.access(CFG_PATH, os.W_OK):
                # point runtime at alt via env for this process
                os.environ["HHUB_CFG"] = str(alt)
        except Exception:
            pass
        return
    except Exception:
        tmp = Path(os.environ.get("TMPDIR", "/tmp")) / "hhub_config.json"
        tmp.write_text(text)


def check_service(svc: dict) -> dict:
    url = svc["url"].rstrip("/") + svc["health"]
    try:
        r = requests.get(url, timeout=2)
        ok = r.status_code == 200
        ver = None
        extra = {}
        try:
            body = r.json()
            ver = body.get("version")
            if body.get("service"):
                extra["service"] = body["service"]
            if body.get("stats"):
                extra["stats"] = body["stats"]
        except Exception:
            pass
        return {
            "id": svc["id"],
            "name": svc["name"],
            "desc": svc.get("desc", ""),
            "url": svc["url"],
            "port": svc.get("port"),
            "links": svc.get("links") or [],
            "ok": ok,
            "version": ver,
            "status": r.status_code,
            **extra,
        }
    except Exception as e:
        return {
            "id": svc["id"],
            "name": svc["name"],
            "desc": svc.get("desc", ""),
            "url": svc["url"],
            "port": svc.get("port"),
            "links": svc.get("links") or [],
            "ok": False,
            "version": None,
            "error": str(e)[:80],
        }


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
        t = (
            request.headers.get("X-Hub-Token")
            or request.headers.get("X-HLOC-Token")
            or request.headers.get("X-HPT-Token")
            or request.headers.get("X-Harmattan-Token")
            or request.headers.get("X-Cortex-Token")
        )
        hub_t = load_cfg().get("ingest_token") or TOKEN
        if t and t == hub_t:
            return None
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
    services = [check_service(s) for s in SERVICES]
    up = sum(1 for s in services if s.get("ok"))
    core_ids = {"network", "sahel", "cortex"}
    core = [s for s in services if s["id"] in core_ids]
    core_up = sum(1 for s in core if s.get("ok"))
    return jsonify(
        {
            "services": services,
            "version": VERSION,
            "summary": {
                "up": up,
                "total": len(services),
                "core_up": core_up,
                "core_total": len(core),
                "suite_ok": core_up == len(core),
            },
        }
    )


@app.route("/api/scan-suite", methods=["POST"])
def scan_suite():
    """Trigger Network full-chain home scan if Network is up (best-effort)."""
    net = next((s for s in SERVICES if s["id"] == "network"), None)
    if not net:
        return jsonify({"ok": False, "error": "network service missing"}), 500
    base = net["url"].rstrip("/")
    try:
        r = requests.post(
            base + "/api/home-scan",
            json={"nmap_gateway": True, "nmap_profile": "quick", "async": True, "full_chain": True},
            timeout=5,
            headers={"Content-Type": "application/json"},
        )
        try:
            body = r.json()
        except Exception:
            body = {"raw": r.text[:200]}
        return jsonify({"ok": r.status_code < 400, "network": body, "status": r.status_code})
    except Exception as e:
        return jsonify({"ok": False, "error": str(e)[:120]}), 502


@app.route("/api/mission", methods=["POST"])
def mission_full():
    """
    Mission bout-en-bout (best-effort):
    1) Network full-chain home-scan (+ push Sahel)
    2) optional PT pipeline if eng_id provided
    3) Hub alert summary
    Body: { pt_engagement_id?, pt_target?, pt_profile?, notify? }
    """
    data = request.get_json(force=True, silent=True) or {}
    results = {"steps": {}}
    # 1 Network
    net = next((s for s in SERVICES if s["id"] == "network"), None)
    if net:
        try:
            r = requests.post(
                net["url"].rstrip("/") + "/api/home-scan",
                json={
                    "nmap_gateway": True,
                    "nmap_profile": "quick",
                    "async": True,
                    "full_chain": True,
                },
                timeout=6,
                headers={"Content-Type": "application/json"},
            )
            results["steps"]["network"] = r.json() if r.headers.get("content-type", "").startswith("application/json") else {"status": r.status_code}
            results["network_ok"] = r.status_code < 400
        except Exception as e:
            results["steps"]["network"] = {"error": str(e)[:120]}
            results["network_ok"] = False
    else:
        results["network_ok"] = False

    # 2 PT pipeline
    pt = next((s for s in SERVICES if s["id"] == "pt"), None)
    eng_id = data.get("pt_engagement_id") or data.get("engagement_id")
    if pt and eng_id:
        try:
            url = pt["url"].rstrip("/") + f"/api/engagements/{int(eng_id)}/run/full"
            body = {
                "profile": data.get("pt_profile") or data.get("profile") or "standard",
                "target": data.get("pt_target") or data.get("target"),
            }
            headers = {"Content-Type": "application/json"}
            # cookie-less: try without token first (local)
            r = requests.post(url, json=body, timeout=8, headers=headers)
            results["steps"]["pt"] = r.json() if "json" in (r.headers.get("content-type") or "") else {"status": r.status_code, "text": r.text[:200]}
            results["pt_ok"] = r.status_code < 400
        except Exception as e:
            results["steps"]["pt"] = {"error": str(e)[:120]}
            results["pt_ok"] = False
    else:
        results["pt_skipped"] = True

    # 3 notify
    if data.get("notify", True):
        msg = (
            f"Mission suite: network={'OK' if results.get('network_ok') else 'KO'}"
            f" · pt={'OK' if results.get('pt_ok') else ('skip' if results.get('pt_skipped') else 'KO')}"
        )
        results["alert"] = send_alert(f"[HARMATTAN/mission] {msg}")

    results["ok"] = bool(results.get("network_ok") or results.get("pt_ok"))
    return jsonify(results)


@app.route("/api/config", methods=["GET"])
def cfg_get():
    cfg = load_cfg()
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
