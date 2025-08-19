# ## elza_mini/ui/app.py | 19:05 - 16. aug. 2025.
import tkinter as tk
from tkinter import ttk
import tkinter.font as tkfont
import json, pathlib, threading, time, datetime, logging
import numpy as np

ROOT = pathlib.Path(__file__).resolve().parents[1]

# === Resursu palīgi (s, t) ar drošu fallback =================================
try:
    from core.resources import load_theme_strings, s, t
except Exception:
    def s(strings: dict, key: str, default: str = ""): return strings.get(key, default)
    def t(theme: dict, key: str, default: str = ""):   return theme.get(key, default)
    def load_theme_strings(_path): return ({}, {})

# ---------- DROŠA KONFIGURĀCIJAS IELĀDE (VIENA REIZE) ------------------------
DEFAULT_UI = {
    "state_machine": {"initial": "idle"},
    "window": {"width": 1200, "height": 800, "center": True},
    "font": {"family": "Segoe UI", "size": 20},
    "keys": {"ptt_toggle": "Space", "interrupt": "Escape"},
    "mouse_ptt": True,
    "quiet_mode": False,
    "indicators": {"barge_in_flash_ms": 150},
    "resources": {"theme_file": "resources/elza-theme.txt"}
}
DEFAULT_STT = {
    "device_index": 0,
    "sample_rate": 16000,
    "frame_ms": 10,
    "silence_ms": 350,
    "vad_mode": 0,
    "energy_threshold": 250,
    "max_utterance_ms": 10000,
    "openai_model": "whisper-1",
    "language": "lv",
    "log_level": "INFO",
    "temp_wav_dir": "logs",
    "retry": { "retries": 1, "backoff_ms": 200 },
    "save_debug_wav": True,
    "fallback_raw_if_no_speech": True
}
DEFAULT_TTS = { "voice": "lv-LV-EveritaNeural" }

def _load_json(path: pathlib.Path, default_obj: dict):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception as e:
        print(f"[WARN] {path.name} bojāts ({e}); izmantoju noklusējumu.")
        return default_obj

def _load_ui_cfg():
    return _load_json(ROOT / "config" / "ui.json", DEFAULT_UI)

CFG_UI  = _load_ui_cfg()                                   # UI lasām vienreiz
CFG_STT = _load_json(ROOT / "config" / "stt.json", DEFAULT_STT)
CFG_TTS = _load_json(ROOT / "config" / "tts.json", DEFAULT_TTS)

# ---- Resursi (tēma / teksti) ----
THEME, STRINGS = load_theme_strings(
    ROOT / CFG_UI.get("resources", {}).get("theme_file", "resources/elza-theme.txt")
)

# ---- Logi ----
LOG_DIR = ROOT / "logs"; LOG_DIR.mkdir(parents=True, exist_ok=True)
log_fn = LOG_DIR / f"ui-{datetime.datetime.now():%Y%m%d}.log"
logging.basicConfig(filename=str(log_fn), level=logging.INFO,
                    format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger("ui")

# ---- Moduļi (STT/TTS/GPT/Web) ----
from stt.engine import transcribe
from tts.engine import speak
from core.chat import ask
from core.web import wiki_search

# STT ierakstam
try:
    import sounddevice as sd
except Exception as e:
    sd = None
    logger.warning(f"sounddevice nav pieejams: {e}")


class ElzaUI(tk.Tk):
    """Tkinter UI: mikrofona peles režīms (🎤 Runā → ✅ Beigt), Space ar debounce,
    pilns transkripts, ■ Stop poga, 🌐 Meklēt, lielāks logs un 20pt fonts."""
    def __init__(self):
        super().__init__()
        self._apply_window()
        self._apply_fonts()

        self.state = CFG_UI.get("state_machine", {}).get("initial", "idle")
        self.quiet = tk.BooleanVar(value=bool(CFG_UI.get("quiet_mode", False)))
        self.player = None
        self._ptt_active = False
        self._rec_buf = []
        self._last_user_text = ""

        # Space “debounce” karogi
        self._space_down = False
        self._space_release_job = None

        # Fokus indikācija
        self.bind("<FocusIn>",  lambda e: self._set_focus(True))
        self.bind("<FocusOut>", lambda e: self._set_focus(False))
        self._focused = True

        # ---- UI ----
        top = ttk.Frame(self); top.pack(fill="x", pady=(4,2))
        mid = ttk.Frame(self); mid.pack(fill="both", expand=True, pady=(2,6))
        bot = ttk.Frame(self); bot.pack(fill="x")

        # Mikrofona peles režīms: 🎤 Runā → ✅ Beigt
        self.btn_mic  = ttk.Button(top, text=s(STRINGS,"button-mic","🎤 Runā"), command=self._mic_start)
        self.btn_ok   = ttk.Button(top, text="✅ Beigt", command=self._mic_stop, state="disabled")
        self.btn_stop = ttk.Button(top, text=s(STRINGS,"button-stop","■ Stop"), command=self._stop_speaking, state="disabled")
        self.btn_mic.pack(side="left", padx=4)
        self.btn_ok.pack(side="left", padx=4)
        self.btn_stop.pack(side="left", padx=4)

        ttk.Checkbutton(top, text="Quiet mode", variable=self.quiet).pack(side="left", padx=8)

        self.entry = ttk.Entry(top); self.entry.pack(side="left", fill="x", expand=True, padx=6)
        ttk.Button(top, text="Sūtīt tekstu", command=self._send_text).pack(side="left", padx=4)
        self.btn_web = ttk.Button(top, text=s(STRINGS,"button-web","🌐 Meklēt"), command=self._web_search)
        self.btn_web.pack(side="left", padx=4)

        # Sarunas logs (read-only)
        self.chat = tk.Text(mid, height=20, wrap="word", state="disabled")
        self.chat.pack(fill="both", expand=True)
        self._chat_write("Elza-Mini UI startēts.\n")

        # Statuss
        self.status = ttk.Label(bot, text=f"Statuss: {self.state}")
        self.status.pack(side="left")
        ttk.Label(bot, text="Space = PTT, Esc = Interrupt").pack(side="right")

        # Taustiņi (ar debounce)
        self.bind_all("<space>", self._on_space_down)
        self.bind_all("<KeyRelease-space>", self._on_space_up)
        self.bind_all("<Escape>", self._on_interrupt)

        self._refresh_controls()

    # -------------------- Izkārtojumi --------------------
    def _apply_window(self):
        w = int(CFG_UI.get("window",{}).get("width", 1200))
        h = int(CFG_UI.get("window",{}).get("height", 800))
        self.title("Elza-Mini")
        if bool(CFG_UI.get("window",{}).get("center", True)):
            self.update_idletasks()
            ws, hs = self.winfo_screenwidth(), self.winfo_screenheight()
            x, y = (ws - w)//2, (hs - h)//2
            self.geometry(f"{w}x{h}+{x}+{y}")
        else:
            self.geometry(f"{w}x{h}")

    def _apply_fonts(self):
        fam = CFG_UI.get("font",{}).get("family", "Segoe UI")
        size = int(CFG_UI.get("font",{}).get("size", 20))
        base = tkfont.Font(family=fam, size=size)
        self.option_add("*Font", base)

    # -------------------- UI helpers --------------------
    def _chat_write(self, text: str):
        self.chat.configure(state="normal")
        self.chat.insert("end", text)
        self.chat.see("end")
        self.chat.configure(state="disabled")

    def _set_state(self, s: str):
        self.state = s
        self.status.config(text=f"Statuss: {s}")
        self.update_idletasks()
        logger.info(f"STATE={s}")
        self._refresh_controls()

    def _set_focus(self, focused: bool):
        self._focused = focused
        self.title(f"Elza-Mini [{'aktīvs' if focused else 'neaktīvs'}]")
        self.status.config(foreground=("#0a7" if focused else "#777"))

    def _refresh_controls(self):
        # vadības pogu stāvokļi
        self.btn_stop.config(state=("normal" if self.state=="speaking" else "disabled"))
        self.btn_mic.config(state=("disabled" if self.state in ("speaking","listening") else "normal"))
        self.btn_ok.config(state=("normal" if self.state=="listening" else "disabled"))

    def _entry_has_focus(self) -> bool:
        return self.focus_get() is self.entry

    # -------------------- Peles PTT --------------------
    def _mic_start(self):
        if self.state == "listening":
            return  # jau klausās
        if self.state == "speaking" and self.player:
            try: self.player.stop()
            except Exception: pass
        self._ptt_active = True
        self._rec_buf = []
        self.entry.configure(state="disabled")
        self._set_state("listening")
        self._chat_write("[UI] Klausos… runā!\n")
        threading.Thread(target=self._record_loop, daemon=True).start()

    def _mic_stop(self):
        if self.state != "listening":
            return  # nav ko beigt
        self._ptt_active = False
        self.entry.configure(state="normal")
        self._chat_write("[UI] Klausīšanos beidzu. Transkribēju…\n")

    # -------------------- Klaviatūras PTT (debounce) --------------------
    def _on_space_down(self, e):
        if self._entry_has_focus():
            return  # ļaujam rakstīt atstarpes ievades laukā
        # atceļam ieplānoto “release”
        if self._space_release_job:
            try: self.after_cancel(self._space_release_job)
            except Exception: pass
            self._space_release_job = None
        if not self._space_down:
            self._space_down = True
            self._mic_start()
        return "break"

    def _on_space_up(self, e):
        if self._entry_has_focus():
            return
        self._space_down = False
        # neliela aizture, lai nofiltrētu autorepeatu
        self._space_release_job = self.after(80, self._confirm_space_up)
        return "break"

    def _confirm_space_up(self):
        self._space_release_job = None
        if not self._space_down:
            self._mic_stop()

    def _on_interrupt(self, _e=None):
        if self.state == "speaking" and self.player:
            try: self.player.stop()
            except Exception: pass
            self._chat_write("[UI] Pārtraucu TTS.\n")
        self._set_state("idle")
        return "break"

    # -------------------- Ieraksts + STT + GPT + TTS --------------------
    def _record_loop(self):
        if sd is None:
            self._chat_write("[KĻŪDA] sounddevice nav pieejams.\n")
            self._set_state("idle"); return

        sr = int(CFG_STT["sample_rate"]); dev = int(CFG_STT["device_index"])
        frame = int(sr * CFG_STT.get("frame_ms",20) / 1000)

        def cb(indata, frames, time_info, status):
            if self._ptt_active: self._rec_buf.append(indata.copy())
            else: raise sd.CallbackStop()

        try:
            with sd.InputStream(samplerate=sr, channels=1, dtype="float32",
                                blocksize=frame, device=dev, callback=cb):
                while self._ptt_active: time.sleep(0.01)
        except sd.CallbackStop:
            pass
        except Exception as e:
            logger.exception(f"Ieraksta kļūda: {e}")
            self._chat_write(f"[KĻŪDA] Ieraksta kļūda: {e}\n")
            self._set_state("idle"); return

        if not self._rec_buf:
            self._chat_write("[UI] Nekas netika ierunāts (tukšs).\n")
            self._set_state("idle"); return

        stream = np.concatenate(self._rec_buf, axis=0)[:,0]
        rms = float(np.sqrt(np.mean(stream**2))) if len(stream) else 0.0
        self._chat_write(f"[Diag] RMS={rms:.4f}\n")

        t0 = time.time()
        out = transcribe(stream, language=CFG_STT.get("language","lv"))
        dt = time.time()-t0
        text = (out.get("text") or "").strip()
        err  = out.get("error")
        voiced_ms = out.get("voiced_ms")
        fallback  = out.get("fallback")
        logger.info(f"STT done {dt:.3f}s -> {text!r}")
        if voiced_ms is not None:
            self._chat_write(f"[Diag] STT voiced={voiced_ms}ms fallback={fallback}\n")
        if err:
            self._chat_write(f"[KĻŪDA] STT: {err}\n")

        # PILNS transkripts
        self._chat_write(f"[Tu] {text}\n")
        self._last_user_text = text

        if not text:
            self._set_state("idle"); return

        self._set_state("thinking")
        reply = ask(text)
        self._chat_write(f"[Elza] {reply}\n")

        if not self.quiet.get() and reply:
            self._set_state("speaking")
            self.player = speak(reply)
            threading.Thread(target=self._await_tts_end, daemon=True).start()
        else:
            self._set_state("idle")

    def _await_tts_end(self):
        # droši gaidām līdz atskaņošana beidzas
        while True:
            p = self.player
            if not p: break
            try:
                if not p.is_playing(): break
            except Exception: break
            time.sleep(0.1)
        self._set_state("idle")

    # -------------------- TTS Stop poga --------------------
    def _stop_speaking(self):
        if self.player:
            try:
                self.player.stop()
            except Exception as e:
                self._chat_write(f"[Sistēma] Nevar apturēt TTS: {e}\n")
        self._set_state("idle")

    # -------------------- Teksts → GPT → (ja nav Quiet) TTS --------------------
    def _send_text(self):
        txt = self.entry.get().strip()
        if not txt:
            self._chat_write("[UI] Tukša ievade.\n"); return
        self.entry.delete(0, "end")

        if self.state == "speaking" and self.player:
            try: self.player.stop()
            except Exception: pass

        self._last_user_text = txt
        self._chat_write(f"[Tu] {txt}\n")

        self._set_state("thinking")
        reply = ask(txt)
        self._chat_write(f"[Elza] {reply}\n")

        if not self.quiet.get() and reply:
            self._set_state("speaking")
            self.player = speak(reply)
            threading.Thread(target=self._await_tts_end, daemon=True).start()
        else:
            self._set_state("idle")

    # -------------------- 🌐 Vikipēdijas kopsavilkums --------------------------
    def _web_search(self):
        q = (self.entry.get().strip() or self._last_user_text or "")
        if not q:
            self._chat_write("[Web] Nav, ko meklēt. Ievadi frāzi laukā augšā.\n")
            return
        lang = CFG_STT.get("language", "lv")
        try:
            self._chat_write(f"[Web] Meklēju Vikipēdijā: {q!r}…\n")
            res = wiki_search(q, lang=lang)
            if not res:
                self._chat_write("[Web] Nekas netika atrasts.\n")
                return
            self._chat_write(f"[Web] {res['title']}\n{res['extract']}\n{res['url']}\n")
            if not self.quiet.get():
                say = (res["extract"][:300] + ("…" if len(res["extract"]) > 300 else ""))
                self.player = speak(say)
                self._set_state("speaking")
                threading.Thread(target=self._await_tts_end, daemon=True).start()
        except Exception as e:
            self._chat_write(f"[Web] Kļūda: {e}\n")


def run():
    app = ElzaUI()
    app.mainloop()


if __name__ == "__main__":
    run()
