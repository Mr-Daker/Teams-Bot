import sounddevice as sd
import numpy as np

# List all devices so we can confirm
print("All input devices:")
for i, d in enumerate(sd.query_devices()):
    if d["max_input_channels"] > 0:
        print(f"  [{i}] {d['name']}")

print("\nListening on device [1] CABLE Output for 5 seconds...")
print("Play some audio or speak now!\n")

audio = sd.rec(
    int(5 * 16000),
    samplerate=16000,
    channels=1,
    device=1,       # use index directly, no ambiguity
    dtype="float32"
)
sd.wait()

rms = float(np.sqrt(np.mean(audio**2)))
peak = float(np.max(np.abs(audio)))

print(f"RMS level : {rms:.5f}")
print(f"Peak level: {peak:.5f}")

if rms > 0.001:
    print("\n✅ Audio detected! VB-Cable is working correctly.")
elif rms > 0.0001:
    print("\n⚠️  Very faint audio. Check volume levels.")
else:
    print("\n❌ Silent — check the mmsys.cpl Listen tab step.")