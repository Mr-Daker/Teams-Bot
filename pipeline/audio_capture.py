import sounddevice as sd
import numpy as np
import queue
import time

SAMPLE_RATE = 16000

class AudioCapture:
    def __init__(self, audio_queue: queue.Queue, device, chunk_seconds: int = 10):
        self.audio_queue = audio_queue
        self.device = device
        self.chunk_seconds = chunk_seconds
        self.chunk_samples = SAMPLE_RATE * chunk_seconds
        self._buffer = []
        self._running = False
        self.max_buffer_size = SAMPLE_RATE * 60  # Max 60 seconds of audio in buffer
        self.frames_dropped = 0

    def _find_device_index(self):
        if isinstance(self.device, int):
            try:
                d = sd.query_devices()[self.device]
                print(f"[Audio] Using device [{self.device}]: {d['name']}")
                return self.device, int(d["default_samplerate"]), int(d["max_input_channels"])
            except (IndexError, TypeError):
                print(f"[Audio] Device {self.device} not found!")
                print("[Audio] Available devices:")
                for i, d in enumerate(sd.query_devices()):
                    if d["max_input_channels"] > 0:
                        print(f"  [{i}] {d['name']}")
                print("[Audio] Falling back to default device...")
                return None, int(sd.query_devices(kind="input")["default_samplerate"]), 1

        for i, d in enumerate(sd.query_devices()):
            if self.device.lower() in d["name"].lower() and d["max_input_channels"] > 0:
                print(f"[Audio] Using device [{i}]: {d['name']}")
                return i, int(d["default_samplerate"]), int(d["max_input_channels"])

        print(f"[Audio] Device '{self.device}' not found. Using default.")
        d = sd.query_devices(kind="input")
        return None, int(d["default_samplerate"]), int(d["max_input_channels"])

    def _callback(self, indata, frames, time, status):
        if status:
            # Only print non-overflow status messages
            if "overflow" not in str(status).lower():
                print(f"[Audio] {status}")
        
        # Mix down to mono if stereo
        if indata.shape[1] > 1:
            audio = indata.mean(axis=1).copy()
        else:
            audio = indata[:, 0].copy()

        # Resample to 16kHz if needed
        if self._native_rate != SAMPLE_RATE:
            import scipy.signal as signal
            ratio = SAMPLE_RATE / self._native_rate
            audio = signal.resample(audio, int(len(audio) * ratio)).astype(np.float32)

        # If buffer is too large, discard oldest audio to prevent memory buildup
        if len(self._buffer) > self.max_buffer_size:
            excess = len(self._buffer) - self.max_buffer_size
            self._buffer = self._buffer[excess:]
            self.frames_dropped += excess

        self._buffer.extend(audio.tolist())

        # Queue chunk when ready
        if len(self._buffer) >= self.chunk_samples:
            chunk = np.array(self._buffer[:self.chunk_samples], dtype=np.float32)
            self._buffer = self._buffer[self.chunk_samples:]
            
            # Don't block - skip if queue is full to prevent slowdown
            if not self.audio_queue.full():
                self.audio_queue.put_nowait(chunk)

    def start(self):
        self._running = True
        device_idx, native_rate, channels = self._find_device_index()
        self._native_rate = native_rate

        print(f"[Audio] Native rate: {native_rate}Hz, Channels: {channels}")
        print("[Audio] Starting capture...")

        # Try different configurations, prioritizing stability over features
        configs = [
            {"channels": 1, "blocksize": 4096},   # Most stable: mono, larger blocks
            {"channels": 1, "blocksize": 2048},
            {"channels": 2, "blocksize": 4096},
            {"channels": channels, "blocksize": 2048},
        ]

        for attempt, config in enumerate(configs, 1):
            try:
                print(f"[Audio] Attempt {attempt}: channels={config['channels']}, blocksize={config['blocksize']}")
                with sd.InputStream(
                    samplerate=native_rate,
                    channels=config["channels"],
                    dtype="float32",
                    device=device_idx,
                    callback=self._callback,
                    blocksize=config["blocksize"],
                    latency="low",  # Reduce latency to prevent buffer buildup
                ):
                    print("[Audio] [OK] Stream started successfully!")
                    while self._running:
                        sd.sleep(500)
                return  # Success
            except Exception as e:
                print(f"[Audio] Attempt {attempt} failed: {e}")
                if attempt < len(configs):
                    time.sleep(0.5)
                    continue
                else:
                    print(f"[Audio] [ERROR] All attempts failed. Check audio device drivers.")
                    self._running = False
                    return

    def stop(self):
        self._running = False