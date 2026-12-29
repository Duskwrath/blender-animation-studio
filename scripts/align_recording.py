"""Force-align a recorded English line and export timed visemes for Blender."""
import argparse
import json
from pathlib import Path
import re
import subprocess

PHONE_SHAPES = {
    "A": "P B M", "B": "T D K G N S Z SH ZH NG R Y CH JH TH DH IY IH",
    "C": "EH ER AH EY", "D": "AA AE AW AY", "E": "AO OW OY",
    "F": "UH UW W", "G": "F V", "H": "L",
}


def align(path, transcript):
    try:
        from pocketsphinx import Decoder
    except ImportError as error:
        raise RuntimeError("Use a Python interpreter with PocketSphinx 5 installed") from error
    words = " ".join(re.findall(r"[a-z]+(?:'[a-z]+)?", transcript.lower().replace("’", "'")))
    if not words:
        raise ValueError("Supply the exact spoken English words")
    sample_rate, frame_rate = 16000, 100
    pcm = subprocess.run(
        ("ffmpeg", "-nostdin", "-v", "error", "-xerror", "-i", str(path), "-map", "0:a:0",
         "-ac", "1", "-ar", str(sample_rate), "-f", "s16le", "-"),
        check=True, capture_output=True,
    ).stdout
    duration = len(pcm) / (2 * sample_rate)
    if duration < .10:
        raise ValueError("The recording needs at least 100 ms of audio")
    # Give the state aligner space for leading and trailing silence. Strip
    # the padding from the resulting timestamps so the edit stays in sync.
    padding = .20
    silence = bytes(round(2 * sample_rate * padding))
    padded = silence + pcm + silence
    decoder = Decoder(samprate=sample_rate, frate=frame_rate, loglevel="ERROR")
    unknown = {word for word in words.split() if not decoder.lookup_word(word)}
    if unknown:
        raise ValueError(f"Spell out numbers and use recognized transcript words: {', '.join(sorted(unknown))}")
    decoder.set_align_text(words)

    def decode():
        decoder.start_utt()
        decoder.process_raw(padded, full_utt=True)
        decoder.end_utt()

    decode()
    if decoder.hyp() is None:
        raise ValueError("The transcript could not be aligned to the recording")
    decoder.set_alignment()
    decode()
    result = decoder.get_alignment()
    if result is None:
        raise ValueError("The recording has no phoneme alignment")
    shapes = {phone: code for code, phones in PHONE_SHAPES.items() for phone in phones.split()}
    intervals = []
    cursor = 0.0
    for word in result:
        for phone in word:
            start = max(cursor, phone.start / frame_rate - padding)
            end = min(duration, (phone.start + phone.duration) / frame_rate - padding)
            if end <= start:
                continue
            code = shapes.get(phone.name, "X")
            if intervals and intervals[-1]["value"] == code and abs(cursor - start) < 0.0001:
                intervals[-1]["end"] = end
            else:
                intervals.append({"start": start, "end": end, "value": code})
            cursor = end
    if not any(cue["value"] != "X" for cue in intervals):
        raise ValueError("The aligner found no spoken phonemes")
    return {"metadata": {"duration": duration}, "mouthCues": intervals}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("recording", type=Path)
    parser.add_argument("transcript", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    try:
        result = align(args.recording.resolve(strict=True), args.transcript.read_text())
        with args.output.open("x") as output:
            json.dump(result, output, indent=2)
    except (OSError, RuntimeError, ValueError, subprocess.CalledProcessError) as error:
        parser.exit(1, f"{error}\n")


if __name__ == "__main__":
    main()
