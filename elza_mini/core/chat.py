# FILE: elza_mini/core/chat.py | TIMESTAMP: 2025-08-15T21:58:00+03:00
import os, json, datetime, pathlib, logging
from dotenv import load_dotenv

from core.env import ensure_env
ensure_env()

ROOT = pathlib.Path(__file__).resolve().parents[1]
LOG_DIR = ROOT / "logs"; LOG_DIR.mkdir(parents=True, exist_ok=True)
log_fn = LOG_DIR / f"chat-{datetime.datetime.now():%Y%m%d}.log"
logging.basicConfig(filename=str(log_fn), level=logging.INFO,
                    format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger("chat")

# .env
load_dotenv(ROOT / ".env")
OPENAI_API_KEY = os.environ.get("OPENAI_API_KEY")
OPENAI_PROJECT = os.environ.get("OPENAI_PROJECT")

# OpenAI klients (python-openai 1.x interfeiss)
try:
    from openai import OpenAI
    _client = OpenAI(api_key=OPENAI_API_KEY)
except Exception as e:
    _client = None
    logger.exception(f"OpenAI klients nav pieejams: {e}")

SYSTEM_PROMPT = (
    "Tu esi Elza-Mini – latviešu valodas tehniskais aģents. Runā skaidri, "
    "īsi un praktiski. Ja rodas kļūda vai dati trūkst, paskaidro to un "
    "piedāvā stabilu minimumu, ko izdarīt tālāk."
)

def ask(user_text: str, model: str = "gpt-4o-mini") -> str:
    """
    Vienkāršs čata aploksnis. Atgriež tikai 'content' tekstu.
    Kļūdas gadījumā atgriež drošu ziņu.
    """
    if not user_text.strip():
        return ""
    if _client is None or not OPENAI_API_KEY:
        logger.error("OPENAI_API_KEY nav iestatīts vai klients nav pieejams.")
        return "Nevaru sazināties ar GPT – pārbaudi .env (OPENAI_API_KEY)."

    try:
        resp = _client.chat.completions.create(
            model=model,
            temperature=0.5,
            messages=[
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": user_text},
            ],
        )
        out = (resp.choices[0].message.content or "").strip()
        logger.info(f"ASK: {user_text[:80]!r} → {out[:80]!r}")
        return out
    except Exception as e:
        logger.exception(f"GPT kļūda: {e}")
        return "GPT atbilde neizdevās (skat. logs/chat-*.log)."
