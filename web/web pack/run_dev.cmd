@echo off
setlocal
if not exist .venv (
  py -3 -m venv .venv
)
call .venv\Scripts\activate
python -m pip install --upgrade pip wheel
if exist requirements.txt (
  pip install -r requirements.txt
)
uvicorn web.server:app --reload --port 8000
endlocal
