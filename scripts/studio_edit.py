"""Assemble an editable Blender picture and sound timeline from a cut list."""
import argparse
import json
import math
from pathlib import Path
import sys

import bpy


def trim(strip, start, end):
    strip.frame_final_start = start
    strip.frame_final_end = end
    if (strip.frame_final_start, strip.frame_final_end) != (start, end):
        raise ValueError(f"Could not trim {strip.name} to frames [{start}, {end})")


def assemble(spec, base):
    name = spec.get("name", "Studio Edit")
    if bpy.data.scenes.get(name):
        raise ValueError(f"Scene {name} already exists")
    cuts = spec["cuts"]
    if not cuts:
        raise ValueError("Add at least one picture cut")
    first = bpy.data.scenes[cuts[0]["scene"]]
    settings = first.render
    cadence = settings.fps / settings.fps_base
    edit = bpy.data.scenes.new(name)
    render = edit.render
    render.resolution_x = settings.resolution_x
    render.resolution_y = settings.resolution_y
    render.resolution_percentage = settings.resolution_percentage
    render.fps, render.fps_base = settings.fps, settings.fps_base
    render.use_sequencer = True
    render.image_settings.file_format = "PNG"
    edit.view_settings.view_transform = first.view_settings.view_transform
    edit.view_settings.look = first.view_settings.look
    editor = edit.sequence_editor_create()
    cursor = int(spec.get("start", 1))
    if cursor < 0:
        raise ValueError("Edit start must be nonnegative")
    edit.frame_start = cursor
    for index, cut in enumerate(cuts, 1):
        source = bpy.data.scenes[cut["scene"]]
        if source == edit or not math.isclose(source.render.fps / source.render.fps_base, cadence):
            raise ValueError(f"Picture source must be independent and match edit frame rate: {source.name}")
        camera = source.objects.get(cut["camera"]) if "camera" in cut else source.camera
        if camera is None or camera.type != "CAMERA":
            raise ValueError(f"Picture source has no matching camera: {source.name}")
        frame_in = int(cut["in"])
        frame_count = int(cut["frames"])
        if frame_count < 1 or frame_in < source.frame_start or frame_in + frame_count - 1 > source.frame_end:
            raise ValueError(f"Picture source range is outside {source.name}")
        label = cut.get("name", f"{index:02d} · {camera.name}")
        strip = editor.strips.new_scene(label, source, 1, cursor - (frame_in - source.frame_start))
        strip.scene_input = "CAMERA"
        strip.scene_camera = camera
        trim(strip, cursor, cursor + frame_count)
        edit.timeline_markers.new(label, frame=cursor)
        cursor += frame_count
    edit.frame_end = cursor - 1
    for track in spec.get("audio", []):
        path = (base / track["file"]).resolve(strict=True)
        start = int(track["at"])
        channel = int(track.get("channel", 2))
        volume = float(track.get("volume", 1))
        if not (edit.frame_start <= start <= edit.frame_end and 2 <= channel <= 128 and 0 <= volume <= 2):
            raise ValueError("Sound needs a position inside the film, channel 2–128, and volume 0–2")
        strip = editor.strips.new_sound(track.get("name", path.stem), str(path), channel, start)
        if strip.frame_final_start != start or strip.channel != channel:
            raise ValueError("Sound strips on the same channel must have room to play")
        if strip.frame_final_end > cursor:
            trim(strip, start, cursor)
        strip.volume = volume
        strip.sound.pack()
        strip.sound.filepath = f"//{path.name}"
    if bpy.context.window:
        bpy.context.window.scene = edit
    edit.frame_set(edit.frame_start)
    return edit


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("cut_list", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args(sys.argv[sys.argv.index("--") + 1:])
    output = args.output.resolve()
    if output.suffix.lower() != ".blend" or output.exists():
        raise ValueError("Output must be a new .blend file")
    assemble(json.loads(args.cut_list.read_text()), args.cut_list.parent)
    bpy.ops.wm.save_as_mainfile(filepath=str(output))


if __name__ == "__main__":
    main()
