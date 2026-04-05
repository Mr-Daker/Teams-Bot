import sounddevice as sd

print("Testing Stereo Mix device 29...\n")
d = sd.query_devices(29)
print(f"Device info: {d}")
print(f"Default samplerate: {d['default_samplerate']}")
print(f"Max input channels: {d['max_input_channels']}")