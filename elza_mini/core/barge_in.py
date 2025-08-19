# core/barge_in.py
import threading, time, numpy as np, sounddevice as sd, webrtcvad

class VoiceInterrupt:
    def __init__(self, cfg):
        self.cfg = cfg; self.vad = webrtcvad.Vad(2)
        self.stop_flag = False; self.trigger_cb = None

    def start(self, trigger_cb):
        self.trigger_cb = trigger_cb
        threading.Thread(target=self._loop, daemon=True).start()

    def _loop(self):
        sr = 16000
        frame_ms = self.cfg["vad_frame_ms"]
        frame_len = int(sr * frame_ms / 1000)
        min_ms = self.cfg["min_speech_ms"]
        energy_thr = self.cfg["energy_threshold"]
        buf_ms = 0

        with sd.InputStream(samplerate=sr, channels=1, dtype="int16", device=self.cfg["device_index_in"]) as stream:
            while not self.stop_flag:
                data, _ = stream.read(frame_len)
                fr = data.tobytes()
                is_speech = self.vad.is_speech(fr, sr)
                if not is_speech:
                    e = np.mean(np.frombuffer(fr, dtype=np.int16).astype(np.int32)**2)
                    is_speech = e > energy_thr
                if is_speech:
                    buf_ms += frame_ms
                    if buf_ms >= min_ms:
                        if self.trigger_cb: self.trigger_cb()  # -> UI: interrupt
                        buf_ms = 0; time.sleep(0.1)  # neliels “debounce”
                else:
                    buf_ms = 0
