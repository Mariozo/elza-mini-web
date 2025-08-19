if (-not (Test-Path ".venv")) {
  py -3 -m venv .venv
}
. .\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip wheel
if (Test-Path "requirements.txt") {
  pip install -r requirements.txt
}
uvicorn web.server:app --reload --port 8000
