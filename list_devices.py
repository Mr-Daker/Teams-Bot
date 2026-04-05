#!/usr/bin/env python3
"""List all available audio devices on your system."""

import sounddevice as sd

print("\n=== Available Audio Devices ===\n")

devices = sd.query_devices()
for i, device in enumerate(devices):
    max_in = device.get('max_input_channels', 0)
    max_out = device.get('max_output_channels', 0)
    
    if max_in > 0 or max_out > 0:
        print(f"[{i}] {device['name']}")
        if max_in > 0:
            print(f"    ├─ Input channels: {max_in}")
        if max_out > 0:
            print(f"    ├─ Output channels: {max_out}")
        print(f"    └─ Sample rate: {device['default_samplerate']} Hz\n")

print("\nTo use a specific device, update AUDIO_DEVICE in config.py to the device index [N]")
