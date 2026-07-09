# HARMATTAN-HUB

Unified control panel for the HARMATTAN cybersecurity suite (network recon, pentest, consent locate).

## Run

```bash
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
./hub.sh
```

Open http://127.0.0.1:8077

## Features

- Health checks for suite services
- Telegram / Discord alert configuration
- Shared `/api/alert` ingest endpoint

## Ethics

Authorized security testing and lab use only.
