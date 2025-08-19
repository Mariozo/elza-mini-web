# FILE: elza_mini/tts_quick_test.py | TIMESTAMP: 2025-08-15T19:22:00+03:00
import time
from tts.engine import speak

t0 = time.time()
p = speak("Sveiki! Šis ir Elzas Mini skaņas tests latviešu valodā.")
print(f"Starta aizture līdz atskaņošanai: {time.time()-t0:.3f}s")

time.sleep(0.8)
print("Apturu ar stop()...")
p.stop()
print(f"Spēlē? {p.is_playing()}")
