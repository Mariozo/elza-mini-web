# FILE: elza_mini/tts/engine.py | TIMESTAMP: 2025-08-15T21:28:00+03:00
import io, json, time, wave, threading, pathlib, logging, datetime, asyncio
from dataclasses import dataclass

from core.env import ensure_env
ensure_env()

import os, json, time, wave, logging, datetime, pathlib
# ↓↓↓ Pievieno šīs 2 rindas zem importiem:
from dotenv import load_dotenv
# ielādē .env no projekta saknes
load_dotenv(pathlib.Path(__file__).resolve().parents[1] / ".env")


ROOT = pathlib.Path(__file__).resolve().parents[1]
CFG = json.loads((ROOT/"config"/"tts.json").read_text(encoding="utf-8"))

LOG_DIR = ROOT/"logs"; LOG_DIR.mkdir(parents=True, exist_ok=True)
log_fn = LOG_DIR/f"tts-{datetime.datetime.now():%Y%m%d}.log"
logging.basicConfig(filename=str(log_fn), level=getattr(logging, CFG.get("log_level","INFO")),
                    format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger("tts")

# -- Pydub + FFmpeg (nodrošinām ceļus, ja PATH niķojas)
from pydub import AudioSegment
from shutil import which
AudioSegment.converter = which("ffmpeg") or "ffmpeg"
AudioSegment.ffprobe   = which("ffprobe") or "ffprobe"

# -- Backend: winsound
import winsound

# =============== Pastāvīga asyncio cilpa (taupa ~0.1–0.2s uz izsaukumu) ===============
_loop = None
_loop_thread = None

def _loop_worker(loop: asyncio.AbstractEventLoop):
    asyncio.set_event_loop(loop)
    loop.run_forever()

def _ensure_loop():
    global _loop, _loop_thread
    if _loop is None or _loop.is_closed():
        _loop = asyncio.new_event_loop()
        _loop_thread = threading.Thread(target=_loop_worker, args=(_loop,), daemon=True)
        _loop_thread.start()

def _run_async(coro):
    _ensure_loop()
    fut = asyncio.run_coroutine_threadsafe(coro, _loop)
    return fut.result()

# =============== Spēlēšanas stāvoklis ===============
_playing_lock = threading.Lock()
_playing_flag = False
def _set_playing(v: bool):
    global _playing_flag
    with _playing_lock: _playing_flag = v
def _is_playing() -> bool:
    with _playing_lock: return _playing_flag

@dataclass
class TTSPlayer:
    duration: float
    def stop(self):
        winsound.PlaySound(None, 0)  # tūlīt apklusina
        _set_playing(False)
    def is_playing(self) -> bool:
        return _is_playing()

# =============== Sintēze: edge-tts → MP3 → WAV (FFmpeg/pydub) ===============
async def _synthesize_mp3_bytes(text: str) -> bytes:
    if not text:
        return b""
    from edge_tts import Communicate
    com = Communicate(text=text, voice=CFG["voice"], rate=CFG["rate"], pitch=CFG["pitch"])
    buf = io.BytesIO()
    async for chunk in com.stream():  # MP3 by default
        if chunk["type"] == "audio":
            buf.write(chunk["data"])
    return buf.getvalue()

def _mp3_to_wav_bytes(mp3_bytes: bytes, target_sr=16000, mono=True) -> bytes:
    seg = AudioSegment.from_file(io.BytesIO(mp3_bytes), format="mp3")
    if mono: seg = seg.set_channels(1)
    if target_sr: seg = seg.set_frame_rate(target_sr)
    out = io.BytesIO()
    seg.export(out, format="wav")
    return out.getvalue()

def _wav_duration_sec(wav_bytes: bytes) -> float:
    try:
        with wave.open(io.BytesIO(wav_bytes), "rb") as wf:
            sr = wf.getframerate() or 1
            return wf.getnframes()/float(sr)
    except Exception:
        return 0.0

def speak(text: str) -> TTSPlayer:
    """MP3 (edge-tts) → WAV (pydub/ffmpeg) → atskaņošana (winsound)."""
    if not text:
        logger.info("TTS: tukšs teksts — nekas netiek atskaņots.")
        return TTSPlayer(0.0)

    t0 = time.time()
    mp3_bytes = _run_async(_synthesize_mp3_bytes(text))   # ← bez asyncio.run overhead
    gen_dt = time.time() - t0

    try:
        wav_bytes = _mp3_to_wav_bytes(mp3_bytes, target_sr=16000, mono=True)
    except Exception as e:
        logger.exception("TTS MP3→WAV konversijas kļūda: %s", e)
        raise

    dur = _wav_duration_sec(wav_bytes)

    def _play_mem(data: bytes):
        try:
            winsound.PlaySound(data, winsound.SND_MEMORY)  # bloķē šajā pavedienā
        finally:
            _set_playing(False)

    _set_playing(True)
    threading.Thread(target=_play_mem, args=(wav_bytes,), daemon=True).start()
    logger.info(f"TTS startēts pēc {gen_dt:.3f}s; ilgums ~{dur:.2f}s; backend=winsound(pydub/ffmpeg).")
    return TTSPlayer(dur)

# =============== Warm-up (samazina 1. izsaukuma cold-start) ===============
def _warmup():
    wcfg = CFG.get("warmup", {})
    if not wcfg or not wcfg.get("enabled", False): return
    text = str(wcfg.get("text", "."))
    n = int(wcfg.get("repeat", 1))
    try:
        for _ in range(max(1, n)):
            _ = _run_async(_synthesize_mp3_bytes(text))
        logger.info("TTS warmup pabeigts.")
    except Exception as e:
        logger.warning(f"TTS warmup neizdevās: {e}")

# Warm-up izsaukums moduļa ielādes brīdī (nekas netiek atskaņots)
_warmup()

