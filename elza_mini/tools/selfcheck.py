# ## elza_mini/tools/selfcheck.py | 16:55 - 16. aug. 2025.
import os, sys, json, shutil, subprocess, pathlib

ROOT = pathlib.Path(__file__).resolve().parents[1]
CONFIG_DIR = ROOT / "config"
RES_DIR = ROOT / "resources"
PROJ_ROOT = ROOT.parent

def hdr(msg): print("\n=== " + msg + " ===")

def check_jsons():
    hdr("JSON validācija (config/)")
    ok = True
    if not CONFIG_DIR.exists():
        print("Nav mapes:", CONFIG_DIR); return False
    for p in sorted(CONFIG_DIR.glob("*.json")):
        try:
            s = p.read_text(encoding="utf-8")
            json.loads(s)
            print(f"[OK]  {p.relative_to(ROOT)}")
        except Exception as e:
            print(f"[X]   {p.relative_to(ROOT)} -> {e}")
            ok = False
    return ok

def check_env():
    hdr(".env pieejamība")
    candidates = [ROOT/".env", PROJ_ROOT/".env"]
    found = None
    for c in candidates:
        if c.exists():
            found = c; break
    print("Atrasts .env:", found or "(nav)")
    # nelasa .env, bet pārbauda mainīgos procesā
    k = os.environ.get("OPENAI_API_KEY")
    print("OPENAI_API_KEY set?", bool(k))
    if not k:
        print("Piezīme: ja .env ir failā, bet nav ielādēts, ieslēdzam ensure_env() visos slāņos.")

def check_ensure_env_usage():
    hdr("ensure_env() izmantošana")
    targets = [ROOT/"stt"/"engine.py", ROOT/"tts"/"engine.py", ROOT/"core"/"chat.py"]
    for t in targets:
        if not t.exists():
            print(f"[?] {t.relative_to(ROOT)} nav atrasts"); continue
        s = t.read_text(encoding="utf-8", errors="ignore")
        has = "ensure_env()" in s
        print(f"[{'OK' if has else 'X '}] {t.relative_to(ROOT)} -> ensure_env() {'ir' if has else 'NAV'}")

def check_ffmpeg():
    hdr("FFmpeg pieejamība")
    exe = shutil.which("ffmpeg")
    print("ffmpeg:", exe or "(nav PATH)")
    exe2 = shutil.which("ffprobe")
    print("ffprobe:", exe2 or "(nav PATH)")

def check_audio_device(stt_cfg):
    try:
        import sounddevice as sd
    except Exception as e:
        print("[!] sounddevice importēšanas problēma:", e)
        return
    dev_index = int(stt_cfg.get("device_index", 0))
    devs = sd.query_devices()
    ok = False
    for i, d in enumerate(devs):
        if i == dev_index:
            ok = d["max_input_channels"] > 0
            print(f"Konfigurētais device_index={dev_index}: '{d['name']}' (in={d['max_input_channels']}, out={d['max_output_channels']})")
            break
    if not ok:
        print("[X] Izvēlētais ieraksta dev_index nestrādās vai nav mikrofons. Izvēlies citu ar in>0.")

def check_resources(ui_cfg):
    hdr("Resursu faili (theme/strings)")
    theme_rel = ui_cfg.get("resources", {}).get("theme_file", "resources/elza-theme.txt")
    theme_path = ROOT / theme_rel
    print("Theme faila ceļš:", theme_path)
    if theme_path.exists():
        print("[OK] Theme fails atrodams.")
    else:
        print("[X] Theme fails nav atrodams. Izveido:", theme_path)

def check_duplicates():
    hdr("Dublikātu meklēšana (ui.json utt.)")
    hits = list(PROJ_ROOT.glob("**/ui.json"))
    for h in hits:
        print("atrasts:", h)
    if len(hits) > 1:
        print("[!] Ir vairāki ui.json. Pārliecinies, ka programma lasa tieši elza_mini/config/ui.json")

def main():
    print("Self-check Elza-Mini @", ROOT)
    all_ok = True

    # 1) JSON validācija
    ok = check_jsons(); all_ok &= ok

    # 2) .env pieejamība (procesā)
    check_env()

    # 3) ensure_env() klātbūtne
    check_ensure_env_usage()

    # 4) FFmpeg/ffprobe
    check_ffmpeg()

    # 5) Audio ierīce no stt.json
    stt_p = ROOT/"config"/"stt.json"
    if stt_p.exists():
        try:
            stt_cfg = json.loads(stt_p.read_text(encoding="utf-8"))
            hdr("Mikrofona ierīce")
            check_audio_device(stt_cfg)
        except Exception as e:
            print("[X] Neizdevās nolasīt stt.json:", e)
            all_ok = False

    # 6) Resursi pēc ui.json
    ui_p = ROOT/"config"/"ui.json"
    if ui_p.exists():
        try:
            ui_cfg = json.loads(ui_p.read_text(encoding="utf-8"))
            check_resources(ui_cfg)
        except Exception as e:
            print("[X] ui.json bojāts:", e)
            all_ok = False

    # 7) Dublikāti
    check_duplicates()

    hdr("REZULTĀTS")
    print("OK ✅" if all_ok else "Ir jautājumi ⚠ — skaties rindas augstāk.")

if __name__ == "__main__":
    main()
