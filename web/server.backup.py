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
async def api_tts(text: str = Form(...)):
    # MP3 ģenerācija ar edge-tts (bez atskaņošanas)
    import edge_tts, asyncio
    async def synth():
        com = edge_tts.Communicate(text, "lv-LV-EveritaNeural")
        mp3 = bytearray()
        async for ch in com.stream():
            if ch["type"] == "audio": mp3.extend(ch["data"])
        return bytes(mp3)
    mp3_bytes = asyncio.run(synth())
    return StreamingResponse(io.BytesIO(mp3_bytes), media_type="audio/mpeg")

# Statiskie faili (index.html u.c.)
STATIC_DIR = ROOT / "web" / "static"
STATIC_DIR.mkdir(parents=True, exist_ok=True)
app.mount("/", StaticFiles(directory=str(STATIC_DIR), html=True), name="static")
