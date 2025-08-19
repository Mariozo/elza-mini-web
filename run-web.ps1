# ## run-web.ps1 | 22:05 - 16. aug. 2025.
Set-Location $PSScriptRoot
$env:PYTHONIOENCODING="utf-8"
Start-Process http://localhost:8000/
py -m uvicorn web.server:app --reload --port 8000 --app-dir .
