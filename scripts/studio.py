#!/usr/bin/env python3
"""Render Blender proofs and publish verified MP4s."""
import argparse
from fractions import Fraction
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile


def run(*command):
    subprocess.run(command, check=True)


def quality_report(path, audio):
    video = subprocess.run(
        ("ffmpeg", "-nostdin", "-hide_banner", "-i", str(path), "-an",
         "-vf", "blackdetect=d=0.10:pix_th=0.05,freezedetect=n=-55dB:d=0.35", "-f", "null", "-"),
        check=True, capture_output=True, text=True,
    ).stderr
    report = {
        "black_intervals_seconds": [[float(start), float(end)] for start, end in
                                    re.findall(r"black_start:([\d.]+) black_end:([\d.]+)", video)],
        "freeze_starts_seconds": [float(start) for start in re.findall(r"lavfi\.freezedetect\.freeze_start: ([\d.]+)", video)],
    }
    if audio:
        logs = subprocess.run(
            ("ffmpeg", "-nostdin", "-hide_banner", "-i", str(path), "-vn",
             "-af", "volumedetect,silencedetect=n=-50dB:d=0.5", "-f", "null", "-"),
            check=True, capture_output=True, text=True,
        ).stderr
        report["audio_peak_dbfs"] = next(iter(re.findall(r"max_volume: ([-.\d]+) dB", logs)), None)
        report["audio_silence_starts_seconds"] = [float(start) for start in
                                                 re.findall(r"silence_start: ([\d.]+)", logs)]
    return report


def inspect(path, expected=None, audio_required=False, quality=False):
    probe = subprocess.run(
        ("ffprobe", "-v", "error", "-count_frames", "-show_streams", "-of", "json", str(path)),
        check=True, capture_output=True, text=True,
    )
    streams = json.loads(probe.stdout)["streams"]
    video = next((stream for stream in streams if stream["codec_type"] == "video"), None)
    audio = next((stream for stream in streams if stream["codec_type"] == "audio"), None)
    if video is None:
        raise ValueError("Output has no video stream")
    report = {
        "frames": int(video.get("nb_read_frames") or 0),
        "fps": video["avg_frame_rate"],
        "size": [video["width"], video["height"]],
        "duration_seconds": float(video["duration"]),
        "audio_codec": audio["codec_name"] if audio else None,
    }
    if not report["frames"] or Fraction(report["fps"]) <= 0:
        raise ValueError("Output has no readable frames or a valid cadence")
    if expected:
        if report["frames"] != expected["end"] - expected["start"] + 1:
            raise ValueError(f"Unexpected decoded frame count: {report['frames']}")
        cadence = Fraction(expected["fps"])
        if abs(float(Fraction(report["fps"]) - cadence)) > 0.0001:
            raise ValueError("Output cadence differs from the Blender scene")
        if report["size"] != expected["size"]:
            raise ValueError("Output dimensions differ from the Blender scene")
    if audio_required and audio is None:
        raise ValueError("Requested audio is missing from the output")
    run("ffmpeg", "-nostdin", "-v", "error", "-xerror", "-i", str(path),
        "-map", "0:v:0", "-map", "0:a:0?", "-f", "null", "-")
    if quality:
        report["quality"] = quality_report(path, audio)
    print(json.dumps(report, indent=2))


def render(args, folder):
    scene_file = args.blend.resolve(strict=True)
    worker = Path(__file__).with_name("blender_render.py")
    options = {
        "directory": str(folder), "scale": args.scale,
        "frames": getattr(args, "frames", None),
        "start": getattr(args, "start", None), "end": getattr(args, "end", None),
        "mix": getattr(args, "scene_audio", False),
    }
    run("blender", "--background", "--disable-autoexec", str(scene_file),
        "--python-exit-code", "1", "--python", str(worker), "--", json.dumps(options))
    return json.loads((folder / "render.json").read_text())


def movie(args):
    target = args.output.resolve()
    if target.suffix.lower() != ".mp4":
        raise ValueError("Output filename must end in .mp4")
    if target.exists():
        raise ValueError(f"Output already exists: {target}")
    target.parent.mkdir(parents=True, exist_ok=True)
    audio_path = args.audio.resolve(strict=True) if args.audio else None
    with tempfile.TemporaryDirectory(prefix=".studio-", dir=target.parent) as temporary:
        folder = Path(temporary)
        info = render(args, folder)
        if args.scene_audio:
            audio_path = folder / "mix.wav"
        staging = folder / "verified.mp4"
        command = [
            "ffmpeg", "-nostdin", "-v", "error", "-xerror", "-framerate", info["fps"],
            "-start_number", str(info["start"]), "-i", str(folder / "frame-%06d.png"),
        ]
        if audio_path:
            command.extend(("-i", str(audio_path), "-map", "0:v:0", "-map", "1:a:0",
                            "-af", "apad", "-c:a", "aac", "-b:a", "160k", "-shortest"))
        command.extend(("-c:v", "libx264", "-crf", "17", "-pix_fmt", "yuv420p",
                        "-movflags", "+faststart", str(staging)))
        run(*command)
        inspect(staging, info, audio_path is not None)
        os.link(staging, target)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    proof = commands.add_parser("proof")
    full = commands.add_parser("render")
    for command in (proof, full):
        command.add_argument("blend", type=Path)
        command.add_argument("output", type=Path)
        command.add_argument("--scale", type=int, choices=range(1, 101), metavar="1…100")
    proof.add_argument("--frames", required=True, type=lambda value: [int(x) for x in value.split(",")])
    full.add_argument("--start", type=int)
    full.add_argument("--end", type=int)
    audio = full.add_mutually_exclusive_group()
    audio.add_argument("--audio", type=Path)
    audio.add_argument("--scene-audio", action="store_true")
    verify = commands.add_parser("verify")
    verify.add_argument("movie", type=Path)
    verify.add_argument("--quality", action="store_true", help="Report black, freeze, and audio measurements")
    args = parser.parse_args()
    try:
        if args.command == "proof":
            folder = args.output.resolve()
            folder.mkdir(parents=True)
            render(args, folder)
        elif args.command == "render":
            movie(args)
        else:
            inspect(args.movie.resolve(strict=True), quality=args.quality)
    except (OSError, ValueError, subprocess.CalledProcessError) as error:
        parser.exit(1, f"{error}\n")


if __name__ == "__main__":
    main()
