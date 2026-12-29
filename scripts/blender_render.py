"""Blender worker for studio.py. Run inside Blender."""
from fractions import Fraction
import json
from pathlib import Path
import sys

import bpy


def main():
    options = json.loads(sys.argv[sys.argv.index("--") + 1])
    folder = Path(options["directory"])
    scene = bpy.context.scene
    start = scene.frame_start if options["start"] is None else options["start"]
    end = scene.frame_end if options["end"] is None else options["end"]
    proof = options["frames"]
    if start < 0 or end < start:
        raise ValueError("Use a nonnegative, increasing frame range")
    if proof and any(frame < start or frame > end for frame in proof):
        raise ValueError("Proof frames must be within the saved scene range")
    editor = scene.sequence_editor
    has_visual_edit = bool(editor and any(strip.type != "SOUND" and not strip.mute for strip in editor.strips))
    scene.render.use_sequencer = scene.render.use_sequencer and has_visual_edit
    if not scene.camera and not scene.render.use_sequencer:
        raise ValueError("The active scene needs a render camera or a visual edit")
    if options["scale"] is not None:
        scene.render.resolution_percentage = options["scale"]
    if has_visual_edit:
        # Scene-strip source scenes render at their saved dimensions unless the
        # proof scale is applied to them too.
        for strip in editor.strips:
            if strip.type == "SCENE" and options["scale"] is not None:
                strip.scene.render.resolution_percentage = options["scale"]
    scale = scene.render.resolution_percentage
    width = scene.render.resolution_x * scale // 100
    height = scene.render.resolution_y * scale // 100
    if not proof and (width % 2 or height % 2):
        raise ValueError("Use even render dimensions for H.264")
    scene.frame_start, scene.frame_end, scene.frame_step = start, end, 1
    scene.render.image_settings.file_format = "PNG"
    scene.render.use_file_extension = True
    scene.render.image_settings.color_mode = "RGB"
    if options["mix"]:
        if not editor or not any(strip.type == "SOUND" and not strip.mute for strip in editor.strips_all):
            raise ValueError("The active scene has no unmuted timeline audio strip")
        bpy.ops.sound.mixdown(filepath=str(folder / "mix.wav"), container="WAV", codec="PCM")
    if proof:
        for frame in dict.fromkeys(proof):
            scene.frame_set(frame)
            scene.render.filepath = str(folder / f"frame-{frame:06d}.png")
            bpy.ops.render.render(write_still=True)
    else:
        scene.render.filepath = str(folder / "frame-######")
        bpy.ops.render.render(animation=True)
        for frame in range(start, end + 1):
            if not (folder / f"frame-{frame:06d}.png").is_file():
                raise ValueError(f"Missing rendered frame {frame}")
    fps = Fraction(scene.render.fps / scene.render.fps_base).limit_denominator(100000)
    (folder / "render.json").write_text(json.dumps({
        "start": start, "end": end, "fps": str(fps), "size": [width, height],
    }))


main()
