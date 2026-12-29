#!/usr/bin/env python3
"""Build the original SIGNAL / 07 sample and its packed voice and foley."""
from array import array
from pathlib import Path
import math
import os
import subprocess
import sys
import tempfile
import wave


def audio_mix(folder):
    voice = folder / "voice.wav"
    subprocess.run(("espeak-ng", "-v", "en-us", "-s", "145", "-p", "46",
                    "-w", str(voice), "Signal acquired."), check=True)
    with wave.open(str(voice), "rb") as source:
        rate = source.getframerate()
        samples = array("h", source.readframes(source.getnframes()))
    if sys.byteorder != "little":
        samples.byteswap()
    onset = round(rate * 1.54)
    result = array("h")
    envelope = []
    for frame in range(96):
        start = round(frame * rate / 24) - onset
        end = round((frame + 1) * rate / 24) - onset
        chunk = samples[max(0, start):max(0, end)]
        rms = math.sqrt(sum((sample / 32768) ** 2 for sample in chunk) / (len(chunk) or 1))
        envelope.append(min(1, rms * 6))
    for index in range(rate * 4):
        time = index / rate
        sample = 0.0
        voice_index = index - onset
        if 0 <= voice_index < len(samples):
            sample = samples[voice_index] / 32768 * 0.71
        for trigger, frequency, strength in ((0.64, 172, 0.17), (1.23, 894, 0.14), (3.07, 292, 0.11)):
            age = time - trigger
            if 0 <= age <= 0.4:
                sample += strength * min(age * 150, 1) * math.exp(-age * 17) * math.sin(
                    math.tau * (frequency * age - 78 * age ** 2)
                )
        result.append(round(32767 * max(-1, min(sample, 1))))
    if sys.byteorder != "little":
        result.byteswap()
    mix = folder / "signal-mix.wav"
    with wave.open(str(mix), "wb") as target:
        target.setparams((1, 2, rate, 0, "NONE", "not compressed"))
        target.writeframes(result.tobytes())
    (folder / "envelope.txt").write_text("\n".join(map(str, envelope)))
    return mix


def main():
    if len(sys.argv) != 2:
        raise SystemExit("Usage: python3 demo.py NEW_OUTPUT_DIRECTORY")
    output = Path(sys.argv[1]).resolve()
    if output.exists():
        raise SystemExit(f"Sample output already exists: {output}")
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".signal-build-", dir=output.parent) as temporary:
        folder = Path(temporary)
        mix = audio_mix(folder)
        source = folder / "signal.blend"
        asset = Path(__file__).resolve().parents[1] / "assets" / "signal_scene.py"
        subprocess.run(("blender", "--background", "--factory-startup", "--python-exit-code",
                        "1", "--python", str(asset), "--", str(source), str(mix)), check=True)
        output.mkdir()
        os.link(source, output / source.name)


if __name__ == "__main__":
    main()
