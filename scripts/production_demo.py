"""Build the editable Signal / 08 demo with packed local dialogue and foley."""
import argparse
from pathlib import Path
import subprocess
import tempfile

from studio_audio import foley, voice_files


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    output = args.output.resolve()
    if output.suffix.lower() != ".blend" or output.exists():
        parser.error("Use a new .blend output path")
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="studio-audio-") as temporary:
        audio = Path(temporary)
        voice_files("Signal confirmed.", "en-us", audio / "dialogue.wav", audio / "dialogue.json", 132, 39)
        for effect in ("footstep", "servo", "activation"):
            foley(effect, audio / f"{effect}.wav")
        asset = Path(__file__).resolve().parents[1] / "assets" / "studio_scene.py"
        subprocess.run(("blender", "--background", "--factory-startup", "--python-exit-code", "1",
                        "--python", str(asset), "--", str(output), str(audio)), check=True)


if __name__ == "__main__":
    main()
