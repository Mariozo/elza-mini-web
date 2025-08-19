# ## elza_mini/core/env.py | 16:55 - 16. aug. 2025.
import os, pathlib
from dotenv import load_dotenv, find_dotenv

ROOT = pathlib.Path(__file__).resolve().parents[1]

def ensure_env() -> None:
    """
    Ielādē .env vienu reizi no drošiem kandidātiem:
      - elza_mini/.env
      - projekta sakne (.env blakus elza_mini)
      - find_dotenv(usecwd=True) – ja palaiž no citas mapes
    Nekrīt, ja nav atrodams; tikai ielādē to, kas ir.
    """
    # jau iestatīts? netērējam laiku
    if os.environ.get("_ELZA_ENV_LOADED") == "1":
        return

    candidates = [
        ROOT / ".env",
        ROOT.parent / ".env",
        pathlib.Path(find_dotenv(usecwd=True) or ""),
    ]

    for p in candidates:
        try:
            if p and p.exists():
                load_dotenv(p, override=False)
        except Exception:
            pass

    os.environ["_ELZA_ENV_LOADED"] = "1"
