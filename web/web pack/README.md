# Elza-Mini Web

Minimāls **balss ⇄ GPT** prototips pārlūkā ar FastAPI serveri.

## Ātra palaišana (Windows)
1) Uzstādi **FFmpeg** un pievieno PATH.
2) Nokopē `.env.example` uz `.env` un aizpildi:
   - `OPENAI_API_KEY`, `OPENAI_PROJECT`
   - `TTS_VOICE=lv-LV-EveritaNeural`
3) Palaiž `run_dev.ps1` vai `run_dev.cmd`.

Serveris: `http://127.0.0.1:8000`  
Komanda: `uvicorn web.server:app --reload --port 8000`

## API (kopsavilkums)
- `GET /health` → `{"status":"OK"}`
- `POST /stt` → audio (`webm/opus` vai `wav`) → LV transkripts
- `POST /chat` → { text, session_id? } → GPT atbilde ar īslaicīgu kontekstu
- `POST /tts` → { text } → `audio/mpeg`

## VAD (ieteikumi)
- `RMS=0.015`, `SILENCE=1000 ms`, `MIN_SPEECH=2200 ms`, `TAIL=600 ms`
- Histerēze: beidz tikai pēc 2–3 klusuma logiem + aste.
