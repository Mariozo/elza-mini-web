# FILE: elza_mini/stt/engine.py |20:59 sestdiena, 2025. gada 16. augusts
import os, json, time, wave, logging, datetime, pathlib
from typing import Optional, Dict, Any
import numpy as np
import webrtcvad
import requests

from core.env import ensure_env
ensure_env()

# ---------- Ceļi / konfigurācija ----------
ROOT = pathlib.Path(__file__).resolve().parents[1]
CFG_PATH = ROOT / "config" / "stt.json"
LOG_DIR = ROOT / "logs"; LOG_DIR.mkdir(parents=True, exist_ok=True)

with open(CFG_PATH, "r", encoding="utf-8") as f:
    CFG = json.load(f)

log_fn = LOG_DIR / f"stt-{datetime.datetime.now():%Y%m%d}.log"
logging.basicConfig(
    filename=str(log_fn),
    level=getattr(logging, CFG.get("log_level", "INFO")),
    format="%(asctime)s [%(levelname)s] %(message)s"
)
logger = logging.getLogger("stt")

OPENAI_API_KEY = os.environ.get("OPENAI_API_KEY")

# ---------- Palīgs: float32 -> PCM16 ----------
def _pcm16_from_float(x: np.ndarray) -> bytes:
    x = np.asarray(x, dtype=np.float32)
    x = np.clip(x, -1.0, 1.0)
    return (x * 32767).astype(np.int16).tobytes()

# ---------- WAV rakstītājs ----------
def _write_wav(pcm16: bytes, sample_rate: int, path: pathlib.Path):
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(1); wf.setsampwidth(2); wf.setframerate(sample_rate)
        wf.writeframes(pcm16)

# ---------- VAD + klusuma detekcija ----------
def _vad_segment(samples: np.ndarray, sr: int, frame_ms: int, silence_ms: int,
                 vad_mode: int, energy_thr: int) -> bytes:
    """
    WebRTC VAD + vienkāršs enerģijas slieksnis.
    Atgriež vienas frāzes PCM16 baitu virkni vai b''.
    """
    vad = webrtcvad.Vad(vad_mode)
    frame_len = int(sr * frame_ms / 1000)
    bytes_per_frame = frame_len * 2  # 2 baiti/PCM16
    pcm = _pcm16_from_float(samples)
    frames = [pcm[i:i+bytes_per_frame] for i in range(0, len(pcm), bytes_per_frame)]

    out = bytearray()
    last_voice_ms = None
    now = 0
    for fr in frames:
        if len(fr) < bytes_per_frame:
            break
        is_speech = vad.is_speech(fr, sr)
        if not is_speech:
            # papildus: vienkāršs enerģijas slieksnis, lai neizkristu uz klusām zilbēm
            e = np.mean(np.frombuffer(fr, dtype=np.int16).astype(np.int32)**2)
            is_speech = e > energy_thr
        if is_speech:
            out.extend(fr); last_voice_ms = now
        else:
            if last_voice_ms is not None and (now - last_voice_ms) >= silence_ms:
                break
        now += frame_ms
        if now >= int(CFG.get("max_utterance_ms", 10000)):
            break
    return bytes(out)

# ---------- OpenAI Whisper API ----------
def _openai_transcribe_wav(wav_path: pathlib.Path, model: str, language: str) -> str:
    if not OPENAI_API_KEY:
        raise RuntimeError("OPENAI_API_KEY nav iestatīts (.env).")
    url = "https://api.openai.com/v1/audio/transcriptions"
    headers = {"Authorization": f"Bearer {OPENAI_API_KEY}"}
    with open(wav_path, "rb") as f:
        files = {"file": (wav_path.name, f, "audio/wav")}
        data = {"model": model, "language": language}
        r = requests.post(url, headers=headers, data=data, files=files, timeout=60)
    r.raise_for_status()
    return (r.json().get("text") or "").strip()

# ---------- Publiskā API ----------
def transcribe(stream: Optional[np.ndarray], language: Optional[str] = None) -> Dict[str, Any]:
    """
    Ieeja: 1D float32 numpy [-1..1] (mono). Tukšs/None -> {"text": ""}.
    Atgriež: {"text", "confidence": None, "timestamps": []}
    Visi parametri ņemti no config/stt.json (nekas nav iecepts kodā).
    """
    t0 = time.time()
    if stream is None or len(stream) == 0:
        logger.info("Transcribe: tukša ieeja.")
        return {"text": "", "confidence": None, "timestamps": []}

    lang = language or CFG.get("language", "lv")
    sr = int(CFG["sample_rate"])
    frame_ms = int(CFG["frame_ms"])
    silence_ms = int(CFG["silence_ms"])
    vad_mode = int(CFG["vad_mode"])
    energy_thr = int(CFG["energy_threshold"])
    model = CFG.get("openai_model", "whisper-1")

    # VAD
    voiced = _vad_segment(stream, sr, frame_ms, silence_ms, vad_mode, energy_thr)
    if len(voiced) == 0:
        logger.info("VAD: balss netika detektēta.")
        return {"text": "", "confidence": None, "timestamps": []}

    # Rakstām uz disku (vienkārši un stabili). Debug WAV paturam pēc konfigurācijas.
    tmpdir = ROOT / CFG.get("temp_wav_dir", "logs")
    tmpdir.mkdir(parents=True, exist_ok=True)
    wav_path = tmpdir / f"stt-{int(time.time()*1000)}.wav"

    text = ""
    try:
        _write_wav(voiced, sr, wav_path)

        retries = int(CFG.get("retry", {}).get("retries", 1))
        backoff = int(CFG.get("retry", {}).get("backoff_ms", 200)) / 1000.0

        last_err = None
        for _ in range(retries + 1):
            try:
                text = _openai_transcribe_wav(wav_path, model, lang)
                last_err = None
                break
            except Exception as e:
                last_err = e
                time.sleep(backoff)
        if last_err:
            logger.error(f"Transcription failed: {last_err}")
            text = ""

        dt = time.time() - t0
        logger.info(f"OK {dt:.3f}s -> {text[:80]!r}")
        return {"text": text, "confidence": None, "timestamps": []}
    finally:
        if not CFG.get("save_debug_wav", False):
            try:
                wav_path.unlink(missing_ok=True)
            except Exception:
                pass
