# FILE: elza_mini/tts_bench.py | TIMESTAMP: 2025-08-15T21:28:00+03:00
import time
from tts.engine import speak

def run_once(txt):
    t0 = time.time()
    p = speak(txt)
    dt = time.time() - t0
    print(f"Starta aizture: {dt:.3f}s")
    # nepiespēlē pilnībā — mūs interesē tikai starts
    time.sleep(0.2)
    p.stop()
    return dt

if __name__ == "__main__":
    times = []
    for i in range(3):
        print(f"[{i+1}/3]")
        times.append(run_once("Sveiki! Šis ir Elza-Mini tests."))
        time.sleep(0.3)
    print(f"Vidējais: {sum(times)/len(times):.3f}s")
