"""Synthesize dialogue with phoneme timing and original, nonmusical foley."""
from array import array
import argparse
import ctypes as ct
from ctypes.util import find_library
import json
import math
from pathlib import Path
import random
import sys
import wave


class EventValue(ct.Union):
    _fields_ = [("number", ct.c_int), ("name", ct.c_char_p), ("phoneme", ct.c_char * 8)]


class SpeechEvent(ct.Structure):
    _fields_ = [
        ("kind", ct.c_int), ("identifier", ct.c_uint), ("text_position", ct.c_int),
        ("length", ct.c_int), ("milliseconds", ct.c_int), ("sample", ct.c_int),
        ("user_data", ct.c_void_p), ("value", EventValue),
    ]


CALLBACK = ct.CFUNCTYPE(ct.c_int, ct.POINTER(ct.c_short), ct.c_int, ct.POINTER(SpeechEvent))
VOICE_SHAPES = {
    "A": set("bmp"), "B": set("dtgknszhʃʒŋɲɹjrθð"),
    "C": set("eɛəɜɚɝ"), "D": set("aɑæɐʌ"), "E": set("oɔɒ"),
    "F": set("uʊw"), "G": set("fv"), "H": set("lɫ"),
}


def mouth_shape(phoneme):
    first = next((symbol for symbol in phoneme.lower() if symbol.isalpha()), "")
    if not first:
        return "X"
    if first in "iɪy":
        return "B"
    for code, symbols in VOICE_SHAPES.items():
        if first in symbols:
            return code
    return "B"


def speech(text, voice, rate=145, pitch=46):
    """Return sample rate, mono int16 PCM, and cues derived from the same synthesis run."""
    if not text.strip() or "\0" in text:
        raise ValueError("Dialogue needs nonempty text without NUL characters")
    library = find_library("espeak-ng")
    if library is None:
        raise RuntimeError("The local speech engine needs the eSpeak NG shared library")
    engine = ct.CDLL(library)
    engine.espeak_Initialize.argtypes = [ct.c_int, ct.c_int, ct.c_char_p, ct.c_int]
    engine.espeak_SetVoiceByName.argtypes = [ct.c_char_p]
    engine.espeak_SetParameter.argtypes = [ct.c_int, ct.c_int, ct.c_int]
    engine.espeak_SetSynthCallback.argtypes = [CALLBACK]
    engine.espeak_SetSynthCallback.restype = None
    engine.espeak_Synth.argtypes = [ct.c_void_p, ct.c_size_t, ct.c_uint, ct.c_int,
                                   ct.c_uint, ct.c_uint, ct.c_void_p, ct.c_void_p]
    pcm = array("h")
    events = []

    @CALLBACK
    def capture(samples, count, pending):
        if samples and count:
            pcm.frombytes(ct.string_at(samples, count * ct.sizeof(ct.c_short)))
        if pending:
            index = 0
            while pending[index].kind:
                event = pending[index]
                if event.kind == 7:
                    phoneme = event.value.phoneme.decode("utf-8", errors="replace")
                    events.append((event.milliseconds / 1000, mouth_shape(phoneme)))
                index += 1
        return 0

    sample_rate = engine.espeak_Initialize(2, 0, None, 3)
    if sample_rate <= 0:
        raise RuntimeError("The eSpeak NG engine did not initialize")
    try:
        if engine.espeak_SetVoiceByName(voice.encode()):
            raise ValueError(f"eSpeak NG voice unavailable: {voice}")
        engine.espeak_SetParameter(1, rate, 0)
        engine.espeak_SetParameter(3, pitch, 0)
        engine.espeak_SetSynthCallback(capture)
        encoded = ct.create_string_buffer(text.encode("utf-8"))
        if engine.espeak_Synth(encoded, len(encoded), 0, 1, 0, 1, None, None):
            raise RuntimeError("Speech synthesis failed")
        if engine.espeak_Synchronize():
            raise RuntimeError("Speech synthesis did not complete")
    finally:
        engine.espeak_Terminate()
    if not pcm or not events:
        raise RuntimeError("Speech has no samples or phoneme timing")
    duration = len(pcm) / sample_rate
    changes = {0.0: "X"}
    changes.update((time, value) for time, value in events if 0 <= time < duration)
    compact = []
    for time, value in sorted(changes.items()):
        if not compact or compact[-1][1] != value:
            compact.append((time, value))
    cues = [{"start": start, "end": end, "value": value}
            for (start, value), (end, _) in zip(compact, compact[1:] + [(duration, "X")])]
    return sample_rate, pcm, {"metadata": {"duration": duration}, "mouthCues": cues}


def write_wav(path, sample_rate, pcm):
    if sys.byteorder != "little":
        pcm = array("h", pcm)
        pcm.byteswap()
    with wave.open(str(path), "wb") as output:
        output.setparams((1, 2, sample_rate, 0, "NONE", "not compressed"))
        output.writeframes(pcm.tobytes())


def voice_files(text, voice, path, cues_path, rate=145, pitch=46):
    sample_rate, pcm, cues = speech(text, voice, rate, pitch)
    peak = max(abs(value) for value in pcm)
    if not peak:
        raise ValueError("Synthesized dialogue is silent")
    gain = 24600 / peak
    write_wav(path, sample_rate, array("h", (round(value * gain) for value in pcm)))
    cues_path.write_text(json.dumps(cues, indent=2))
    return cues


EFFECTS = {
    "footstep": (0.24, 112, 30, 0.36),
    "servo": (0.48, 270, 6, 0.12),
    "activation": (0.55, 520, 7, 0.08),
    "impact": (0.30, 76, 23, 0.68),
    "whoosh": (0.38, 190, 7, 0.84),
}


def foley(name, path):
    duration, pitch, damping, grit = EFFECTS[name]
    sample_rate = 48000
    generator = random.Random(17)
    smoothed_noise = 0.0
    samples = array("h")
    for index in range(round(sample_rate * duration)):
        time = index / sample_rate
        phase = math.tau * pitch * (time + (0.4 if name == "activation" else -0.65) * time ** 2)
        smoothed_noise += 0.18 * (generator.uniform(-1, 1) - smoothed_noise)
        attack = 0.075 if name == "whoosh" else 0.009
        window = min(time / attack, 1, (duration - time) / 0.035)
        tone = 0.68 * math.sin(phase) + 0.22 * math.sin(phase * 2.17)
        mixed = (1 - grit) * tone + grit * 1.75 * smoothed_noise
        samples.append(round(19500 * window * math.exp(-time * damping) * mixed))
    write_wav(path, sample_rate, samples)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="mode", required=True)
    voice = sub.add_parser("voice")
    voice.add_argument("text", help="UTF-8 text file")
    voice.add_argument("wav", type=Path)
    voice.add_argument("cues", type=Path)
    voice.add_argument("--voice", default="en-us")
    voice.add_argument("--rate", type=int, default=145)
    voice.add_argument("--pitch", type=int, default=46)
    effect = sub.add_parser("effect")
    effect.add_argument("name", choices=EFFECTS)
    effect.add_argument("wav", type=Path)
    args = parser.parse_args()
    paths = [args.wav] + ([args.cues] if args.mode == "voice" else [])
    if len({path.resolve() for path in paths}) != len(paths) or any(path.exists() for path in paths):
        parser.error("Use distinct new output files")
    try:
        if args.mode == "voice":
            voice_files(Path(args.text).read_text(), args.voice, args.wav, args.cues, args.rate, args.pitch)
        else:
            foley(args.name, args.wav)
    except (OSError, ValueError, RuntimeError) as error:
        parser.exit(1, f"{error}\n")


if __name__ == "__main__":
    main()
