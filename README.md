# Elza Web (Burtnieks)

Lokāla Elzas (balss asistenta) UI / servera saknes mape.

## Īsā palaišana (Windows, PowerShell)

```powershell
# No elza_web/ mapes
.\run_ui.ps1 -Port 8000
```

- `-Port` (pēc izvēles): noklusējums `8000`.
- Pirmā palaišana izveidos virtuālo vidi (`.venv`) un uzstādīs atkarības no `requirements.txt`, ja tāds fails ir.

Ja projekts izmanto FastAPI:
- skripts automātiski mēģinās startēt ar `uvicorn web.server:app --reload`

Ja projekts ir Flask vai vienkāršs `server.py`, skripts mēģinās palaist `python web\server.py --port <PORT>`.

## GitHub pievienošana (projekta saknē)

1. Izveido jaunu **tukšu** repozitoriju GitHub (bez README/License), piemēram, `Elza-Agent`.
2. Nokopē `setup_git.ps1` uz projekta **saknes** mapi (vienu līmeni virs `elza_web/`).
3. Palaid PowerShell:

```powershell
# Projekta saknē
.\setup_git.ps1 -RepoUrl "https://github.com/<lietotājvārds>/<repo-nosaukums>.git" -DefaultBranch "main" -CommitMessage "Init: Elza web MVP"
```

- Ja vajag “tukšu” komitu, pievieno `-Force`.

## Mapi ieteikums

```
E:\Burtnieks\Elza_Agent\
  ├─ elza_web\
  │   ├─ run_ui.ps1
  │   ├─ requirements.txt (pēc izvēles)
  │   └─ web\
  │       ├─ server.py  (FastAPI/Flask)
  │       └─ ...
  ├─ setup_git.ps1
  ├─ .gitignore
  └─ README.md
```

---

**Piezīme:** Ja sākumā ieraudzīsi kļūdu par `param([int]$Port = 8000)`, pārliecinies, ka `run_ui.ps1` pirmajā rindā ir tieši šāds parametru bloks ar **$Port** mainīgo nosaukumu.
# Elza-Mini (Web)
Mikrofons → STT → GPT → TTS (latviski).

## Palaišana (Windows, PowerShell)
py -m venv .venv
.\.venv\Scripts\Activate.ps1
py -m pip install -r requirements.txt
py -m uvicorn web.server:app --reload --port 8000

Pārlūks: http://localhost:8000/
