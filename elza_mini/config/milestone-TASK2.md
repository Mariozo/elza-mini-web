# Milestone – TASK2 (TTS)

**Ko izdarīju**
- TTS ar edge-tts (balss: `lv-LV-EveritaNeural`) → MP3 → WAV (pydub + FFmpeg) → atskaņošana ar `winsound`.
- `barge_in` režīms: `ptt` (PTT/Interrupt izsauc `player.stop()`).
- Pastāvīga asyncio cilpa + warmup, lai samazinātu cold-start.

**Konfigurācija**
- `config/tts.json`: backend = `winsound`, warmup.enabled = true, rate/pitch = 0.

**Testi un mērījumi**
- tts_bench.py (3x):
  - 0.802 s
  - 0.605 s
  - 1.147 s
- Vidējais: **0.851 s** (≤ 1.0 s) ✅
- Tukšs teksts → nekas netiek atskaņots, bez kļūdām ✅
- PTT interrupt → `stop()` nekavējoties apklusina ✅

**Riski / piezīmes**
- Dažreiz vienreizēji pīķi (tīkla vai FFmpeg “wake”) var pacelt 1. izsaukumu. Warmup to mazināja.
- Ja parādās brīdinājumi par FFmpeg PATH, engine.py augšā ir tieša ceļu nofiksēšana.

**Nākamie soļi**
- Task-3 (UI): PTT → STT → GPT → TTS vienā logā ar statusa indikatoriem un PTT barge-in.
