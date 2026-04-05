import numpy as np
import noisereduce as nr

SAMPLE_RATE = 16000

# Lowered threshold to capture Team audio which is quieter than live speech
# Real speech is 0.0005+, Teams meeting audio is often 0.0002+
SILENCE_THRESHOLD = 0.00015

def is_silent(audio: np.ndarray) -> bool:
    rms = float(np.sqrt(np.mean(audio ** 2)))
    if rms < SILENCE_THRESHOLD:
        print(f"[Audio] Skipping low-energy chunk (RMS: {rms:.6f})")
        return True
    print(f"[Audio] Processing chunk (RMS: {rms:.6f})")
    return False

def amplify_audio(audio: np.ndarray, gain_db: float = 6.0) -> np.ndarray:
    """Amplify quiet audio to improve Whisper accuracy. Gain in dB."""
    gain_linear = 10.0 ** (gain_db / 20.0)
    amplified = audio * gain_linear
    # Prevent clipping
    return np.clip(amplified, -1.0, 1.0).astype(np.float32)

def reduce_noise(audio: np.ndarray) -> np.ndarray:
    try:
        denoised = nr.reduce_noise(y=audio, sr=SAMPLE_RATE, stationary=False).astype(np.float32)
        # Amplify after denoising to compensate for volume loss
        return amplify_audio(denoised, gain_db=6.0)
    except Exception:
        return amplify_audio(audio, gain_db=3.0)

def preprocess(audio: np.ndarray):
    if is_silent(audio):
        return None
    return reduce_noise(audio)