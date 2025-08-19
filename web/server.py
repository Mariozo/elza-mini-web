from fastapi.responses import PlainTextResponse
from fastapi import Form
import datetime
# ## web/server.py | 21:45 - 16. aug. 2025.
import io, os, subprocess, wave, pathlib, sys
from fastapi import FastAPI, UploadFile, File, Form
from fastapi.responses import JSONResponse, StreamingResponse
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
import numpy as np

# ļaujam importēt elza_mini moduļus
ROOT = pathlib.Path(__file__).resolve().parents[1]
PKG  = ROOT / "elza_mini"
if str(PKG) not in sys.path:
    sys.path.insert(0, str(PKG))

from core.env import ensure_env; ensure_env()
from stt.engine import transcribe
from core.chat import ask

app = FastAPI(title="Elza-Mini Web API")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])

def _ffmpeg_to_wav16k_bytes(data: bytes) -> bytes:
    """FFmpeg -> 16 kHz mono WAV (stdout). FFmpeg jābūt PATHā."""
    p = subprocess.run(
        ["ffmpeg", "-hide_banner", "-loglevel", "error", "-i", "pipe:0",
         "-ac", "1", "-ar", "16000", "-f", "wav", "pipe:1"],
        input=data, stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=True
    )
    return p.stdout

def _wav_bytes_to_float(x: bytes) -> np.ndarray:
    with wave.open(io.BytesIO(x), "rb") as wf:
        n, ch, sr = wf.getnframes(), wf.getnchannels(), wf.getframerate()
        raw = wf.readframes(n)
    arr = np.frombuffer(raw, dtype=np.int16).astype(np.float32) / 32768.0
    if ch > 1: arr = arr.reshape(-1, ch).mean(axis=1)
    return np.clip(arr, -1.0, 1.0)

@app.post("/api/stt")
async def api_stt(audio: UploadFile = File(...), lang: str = Form("lv")):
    data = await audio.read()
    wav16 = _ffmpeg_to_wav16k_bytes(data)
    x = _wav_bytes_to_float(wav16)
    out = transcribe(x, language=lang)  # izmanto TAVU STT dzini
    return JSONResponse(out)

@app.post("/api/ask")
async def api_ask(prompt: str = Form(...)):
    reply = ask(prompt)
    return {"reply": reply}

@app.post("/api/tts")
async def api_tts(
    text: str = Form(...),
    rate: str = Form("-5%"),
    pitch: str = Form("+2Hz"),
    volume: str = Form("+0%")
):
    # Pilnībā async – BEZ asyncio.run
    import io, html
    import edge_tts

    # Ja gribēsi SSML, vari šeit ievietot <prosody> utt.; pagaidām aizsargājam HTML
    safe_text = html.escape(text)

    com = edge_tts.Communicate(
        text=safe_text,
        voice="lv-LV-EveritaNeural",
        rate=rate,
        pitch=pitch,
        volume=volume
    )

    mp3 = bytearray()
    async for ch in com.stream():
        if ch["type"] == "audio":
            mp3.extend(ch["data"])

    # Īss diag. žurnāls – redzēsi servera konsolē MP3 izmēru baitos
    try:
        print(f"[TTS] mp3_bytes={len(mp3)}")
    except Exception:
        pass

    return StreamingResponse(io.BytesIO(bytes(mp3)), media_type="audio/mpeg")
@app.post("/api/ask_smart")
async def api_ask_smart(prompt: str = Form(...)):
    import os
    user = (prompt or "").strip()
    if not user:
        return {"reply": ""}

    # Skarbs, bet draudzīgs sistēmas stils
    sysmsg = (
        "Tu esi Elza-Mini — latviska, laipna un ļoti īsa asistente. "
        "Atbildi latviešu valodā 1–2 teikumos, bez sarakstiem un bez scenārijiem. "
        "Neraksti 'Persona A/B', nedezgan skatuves norādes, neformatē ar **bold** vai sarakstiem. "
        "Ja ievade ir nepabeigta vai neskaidra, uzdod vienu īsu precizējošu jautājumu."
    )

    messages = [
        {"role": "system", "content": sysmsg},
        {"role": "user",   "content": user}
    ]

    # Izsaucam LLM caur _chat (jau pieejams iepriekšējā ielāpā)
    raw = _chat(messages, temperature=0.3, model=os.environ.get("OPENAI_MODEL", "gpt-4o-mini"))
    # Sanitizācija (izmet klišejas) + pēcapstrāde (bez scenārijiem, īsi)
    clean = _sanitize_ai(raw, "lv")
    clean = _post_sanitize(clean)
    return {"reply": clean}# ## addon: static+root | 13:55 - 17. aug. 2025.
from pathlib import Path
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles

BASE_DIR = Path(__file__).resolve().parent
STATIC_DIR = BASE_DIR / "static"

# Uzmontē statiku /static (ja jau uzmontēts – ignorējam)
try:
    app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")
except Exception:
    pass

# Saknes lapa: atdod index.html no web/static
@app.get("/", response_class=HTMLResponse)
async def ui_index():
    index_path = STATIC_DIR / "index.html"
    return HTMLResponse(index_path.read_text(encoding="utf-8"), status_code=200)

# ## addon: ask_smart_helpers | 17:05 - 17. aug. 2025.
# Idempotenti: ja _chat jau ir, šo bloku izlaižam.
try:
    _chat  # noqa
except NameError:
    import os, re
    try:
        import openai  # vecais SDK
    except Exception:
        openai = None

    def _model_name():
        return os.environ.get("OPENAI_MODEL", "gpt-4o-mini")

    def _chat(messages, temperature=0.3, model=None):
        """Mēģina jaunā OpenAI SDK ceļu; ja nav – krīt uz veco; vēl – atgriež pēdējā lietotāja saturu."""
        model = model or _model_name()
        api_key = os.environ.get("OPENAI_API_KEY")
        # Jaunais SDK (OpenAI client)
        try:
            from openai import OpenAI
            if api_key:
                client = OpenAI(api_key=api_key, project=os.environ.get("OPENAI_PROJECT"))
                resp = client.chat.completions.create(model=model, messages=messages, temperature=temperature)
                return resp.choices[0].message.content.strip()
        except Exception:
            pass
        # Vecais SDK (openai.ChatCompletion)
        if openai and api_key:
            try:
                openai.api_key = api_key
                r = openai.ChatCompletion.create(model=model, messages=messages, temperature=temperature)
                return r.choices[0].message["content"].strip()
            except Exception as e:
                return f"[API error: {e}]"
        # Fallback (demo)
        return messages[-1]["content"]

    _AI_CLICHE_EN = [
        r"\bAs an AI\b.*?(?=[\.\!\?]|$)",
        r"\bAs a (large )?language model\b.*?(?=[\.\!\?]|$)",
        r"\bI (do not|don't) have (real[- ]?time|access to real[- ]?time) data\b.*?(?=[\.\!\?]|$)",
        r"\bI (cannot|can't) browse (the )?internet\b.*?(?=[\.\!\?]|$)",
    ]
    _AI_CLICHE_LV = [
        r"\bKā mākslīgais intelekts\b.*?(?=[\.\!\?]|$)",
        r"\b(nevaru|man nav iesp[eē]jas) pārlūkot (internetu|tīmekli)\b.*?(?=[\.\!\?]|$)",
        r"\bnav pieejami reāllaika dati\b.*?(?=[\.\!\?]|$)",
    ]
    def _sanitize_ai(text: str, lang: str):
        if not text: return text
        pats = _AI_CLICHE_LV if lang.lower().startswith("lv") else _AI_CLICHE_EN
        out = text
        for p in pats: out = re.sub(p, "", out, flags=re.IGNORECASE | re.DOTALL)
        out = re.sub(r"\s+\n", "\n", out)
        out = re.sub(r"\n{3,}", "\n\n", out)
        out = re.sub(r"[ \t]{2,}", " ", out)
        out = re.sub(r"\s+([,\.!\?:;])", r"\1", out)
        return out.strip()
# ## addon: favicon | 17:20 - 17. aug. 2025.
@app.get("/favicon.ico")
async def _favicon():
    """Kluss 1x1 PNG, lai izvairītos no 404."""
    import base64
    from fastapi.responses import Response
    data = base64.b64decode("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAOQf8lEAAAAASUVORK5CYII=")
    return Response(content=data, media_type="image/png")
# ## addon: tests-dir+api | 18:40 - 17. aug. 2025.
from pathlib import Path
from fastapi import HTTPException
from fastapi.staticfiles import StaticFiles

BASE_DIR = Path(__file__).resolve().parent
TESTS_DIR = BASE_DIR / "tests"
TESTS_DIR.mkdir(parents=True, exist_ok=True)

# Statika testiem (pieejami kā /tests/<nosaukums>)
try:
    app.mount("/tests", StaticFiles(directory=str(TESTS_DIR)), name="tests")
except Exception:
    pass

# API: atgriež pieejamo testa failu sarakstu
@app.get("/api/tests")
async def api_tests():
    try:
        files = []
        for p in TESTS_DIR.iterdir():
            if p.is_file() and p.suffix.lower() in (".mp3",".wav",".webm",".m4a"):
                files.append(p.name)
        files.sort()
        return {"files": files}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
# ## addon: upload_test | 19:10 - 17. aug. 2025.
from fastapi import UploadFile, File, HTTPException
from pathlib import Path
TESTS_DIR = Path(__file__).resolve().parent / "tests"
TESTS_DIR.mkdir(parents=True, exist_ok=True)

def _safe_name(name:str)->str:
    bad = '<>:"/\\|?*'
    for ch in bad: name = name.replace(ch, "_")
    return name.strip() or "test"
    
@app.post("/api/upload_test")
async def api_upload_test(file: UploadFile = File(...)):
    try:
        ext = (Path(file.filename).suffix or "").lower()
        if ext not in (".mp3",".wav",".webm",".m4a"):
            raise HTTPException(status_code=400, detail="Atļauti: mp3, wav, webm, m4a")
        name = _safe_name(Path(file.filename).name)
        dst  = TESTS_DIR / name
        # ja vārds aizņemts – pieaudzē sufiksu
        i = 1
        while dst.exists():
            dst = TESTS_DIR / (f"{Path(name).stem}-{i}{ext}")
            i += 1
        data = await file.read()
        dst.write_bytes(data)
        return {"ok": True, "file": dst.name}
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


# ## addon: reply_sanitizers
try:
    _post_sanitize  # noqa
except NameError:
    import re
    def _strip_dialogue_markup(text: str) -> str:
        if not text: return text
        # Noņem **Persona X:** un iekavu/pārsātinātas skatuves norādes
        t = re.sub(r'\*\*Persona\s+[A-ZĀČĒĢĪĶĻŅŠŪŽA-Za-z]+\s*:\*\*\s*', '', text)
        t = re.sub(r'\(\s*(garš|vēl viens|klusums|ilga pauze|stage|aside).*?\)', '', t, flags=re.IGNORECASE)
        t = re.sub(r'–{2,}|—{1,}', '–', t)  # normalize garās domuzīmes
        return re.sub(r'\s{2,}', ' ', t).strip()

    def _first_sentences(text: str, max_sentences: int = 2, max_chars: int = 280) -> str:
        if not text: return text
        parts = re.split(r'(?<=[\.\!\?])\s+', text.strip())
        out = ' '.join(parts[:max_sentences]).strip()
        if len(out) > max_chars:
            out = out[:max_chars].rsplit(' ', 1)[0].rstrip(',.!?:;') + '…'
        return out

    def _post_sanitize(text: str) -> str:
        t = _strip_dialogue_markup(text)
        t = re.sub(r'[\*\_]{2,}', '', t)     # izņem **bold**/***
        t = re.sub(r'`{1,3}[^`]+`{1,3}', '', t)  # izņem kodblokus/inline
        t = re.sub(r'\n{2,}', '\n', t).strip()
        t = _first_sentences(t, 2, 280)
        return t



# ## diag & sessions endpoints — added by Elza-Mini, 2025-08-18
BASE_DIR = Path(__file__).resolve().parent

# sessions statika
SESS_DIR = BASE_DIR / "sessions"
SESS_DIR.mkdir(parents=True, exist_ok=True)
try:
    if not any(getattr(r, "path", "") == "/sessions" for r in getattr(app, "routes", [])):
        app.mount("/sessions", StaticFiles(directory=str(SESS_DIR)), name="sessions")
except Exception:
    pass

CHANGELOG = BASE_DIR / "CHANGELOG.md"

@app.get("/api/ping")
def api_ping():
    return {"ok": True, "server_file": __file__, "routes": [getattr(r,"path","?") for r in getattr(app,"routes",[])]}

@app.get("/changelog", response_class=PlainTextResponse)
def changelog_txt():
    try:
        return CHANGELOG.read_text(encoding="utf-8")
    except Exception:
        return "# Changelog nav atrodams."

@app.get("/api/sessions")
def api_sessions_list():
    items = []
    for p in sorted(SESS_DIR.glob("*.txt"), key=lambda x: x.stat().st_mtime, reverse=True):
        st = p.stat()
        items.append({"file": p.name, "url": f"/sessions/{p.name}", "size": st.st_size, "mtime": datetime.datetime.fromtimestamp(st.st_mtime).isoformat()})
    return {"items": items}

@app.post("/api/save_session")
async def api_save_session(text: str = Form(...), title: str = Form(None)):
    t = (text or "").strip()
    if not t: raise HTTPException(status_code=400, detail="Tukšs saturs.")
    ts = datetime.datetime.now().strftime("%Y%m%d-%H%M%S")
    stem = re.sub(r'[<>:"/\\|?*]+', "_", (title or "elza-session")).strip()
    stem = re.sub(r'\s+', '_', stem)[:40] or "elza-session"
    fname = f"{stem}-{ts}.txt"
    path = SESS_DIR / fname
    path.write_text(t, encoding="utf-8")
    return {"ok": True, "file": fname, "url": f"/sessions/{fname}"}


@app.get("/changelog", response_class=PlainTextResponse)
def changelog_txt():
    try:
        return CHANGELOG.read_text(encoding="utf-8")
    except Exception:
        return "# Changelog nav atrodams."

@app.get("/api/changelog")
def changelog_api():
    try:
        txt = CHANGELOG.read_text(encoding="utf-8")
        return {"ok": True, "markdown": txt}
    except Exception as e:
        return {"ok": False, "error": str(e)}
