# Elza-Mini (Web)
Mikrofons → STT → GPT → TTS (latviski).

## Palaišana (Windows, PowerShell)
py -m venv .venv
.\.venv\Scripts\Activate.ps1
py -m pip install -r requirements.txt
py -m uvicorn web.server:app --reload --port 8000

Pārlūks: http://localhost:8000/
