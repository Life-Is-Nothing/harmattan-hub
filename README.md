# ◆ HARMATTAN-HUB — Suite Control Panel

[![Python](https://img.shields.io/badge/Python-3.12-blue?logo=python&logoColor=white)](https://python.org)
[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)

Unified **control panel** for the HARMATTAN cybersecurity suite: live health checks and **Telegram / Discord** alert routing.

> Part of the [HARMATTAN Suite](https://github.com/Life-Is-Nothing/harmattan-suite)

---

## Features

- Status cards for Network (8088), PT (8090), Locate (8095)  
- Configure Telegram bot + Discord webhook  
- `POST /api/alert` ingest used by suite tools  
- Test alert button  

---

## Quick start

```bash
git clone https://github.com/Life-Is-Nothing/harmattan-hub.git
cd harmattan-hub
python3 -m venv venv && source venv/bin/activate
pip install -r requirements.txt
./hub.sh
```

Open **http://127.0.0.1:8077**

### Alert integration (other tools)

```bash
export HARMATTAN_HUB_URL=http://127.0.0.1:8077
export HARMATTAN_HUB_TOKEN=<hub-token-shown-at-start>
```

---

## Suite

| Service | Port | Repo |
|---|---|---|
| Hub | 8077 | this repo |
| Network | 8088 | [harmattan](https://github.com/Life-Is-Nothing/harmattan) |
| PT | 8090 | [harmattan-pt](https://github.com/Life-Is-Nothing/harmattan-pt) |
| Locate | 8095 | [harmattan-locate](https://github.com/Life-Is-Nothing/harmattan-locate) |

---

## Author

**Mohamed Adoungouss Ibrahim** · NACF · Niger  
[@Life-Is-Nothing](https://github.com/Life-Is-Nothing)

## License

MIT — see [LICENSE](LICENSE)
