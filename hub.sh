#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
export PYTHONDONTWRITEBYTECODE=1
PYTHON=./venv/bin/python
[ -x "$PYTHON" ] || python3 -m venv venv
"$PYTHON" -c "import flask" 2>/dev/null || ./venv/bin/pip install -r requirements.txt
mkdir -p data
echo "[*] HARMATTAN-HUB → http://127.0.0.1:8077"
exec "$PYTHON" app.py
