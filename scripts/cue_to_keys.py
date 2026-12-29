"""Apply timed mouth cues to an editable copy of a rigged Blender scene."""
import argparse
import json
import math
from pathlib import Path
import sys

import bpy


def timeline(raw):
    intervals = []
    cursor = 0.0
    for cue in raw:
        start, end, code = float(cue["start"]), float(cue["end"]), cue["value"]
        if not (math.isfinite(start) and math.isfinite(end) and cursor <= start < end):
            raise ValueError("Mouth cues need ordered, nonoverlapping time ranges")
        if start > cursor:
            intervals.append((cursor, start, "X"))
        intervals.append((start, end, code))
        cursor = end
    if not intervals:
        raise ValueError("No timed mouth cues were supplied")
    return intervals


def animate(mesh, mapping, intervals, origin, fps):
    key_data = mesh.data.shape_keys if mesh.type == "MESH" else None
    if key_data is None or not key_data.use_relative:
        raise ValueError("Target needs relative Blender shape keys")
    used = {code for _, _, code in intervals}
    unknown = used.difference(mapping)
    if unknown:
        raise ValueError(f"Viseme codes have no mapping: {sorted(unknown)}")
    names = {mapping[code] for code in used if mapping[code] is not None}
    keys = {name: key_data.key_blocks.get(name) for name in sorted(names)}
    if not keys or any(key is None or key == key_data.reference_key for key in keys.values()):
        raise ValueError("Map cues to existing non-Basis shape keys")
    edit = bpy.context.preferences.edit
    previous_interpolation = edit.keyframe_new_interpolation_type
    edit.keyframe_new_interpolation_type = "LINEAR"

    def apply(time, code):
        selected = mapping[code]
        for name, key in keys.items():
            key.value = float(name == selected)
            if not key.keyframe_insert("value", frame=origin + time * fps, group="Dialogue visemes"):
                raise RuntimeError(f"Could not keyframe {name}")

    try:
        apply(-1 / fps, "X")
        apply(0, intervals[0][2])
        for earlier, later in zip(intervals, intervals[1:]):
            if mapping[earlier[2]] == mapping[later[2]]:
                continue
            boundary = later[0]
            half = min(0.5 / fps, (earlier[1] - earlier[0]) / 4, (later[1] - later[0]) / 4)
            apply(boundary - half, earlier[2])
            apply(boundary + half, later[2])
        apply(intervals[-1][1], intervals[-1][2])
        apply(intervals[-1][1] + 1 / fps, "X")
    finally:
        edit.keyframe_new_interpolation_type = previous_interpolation


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("object_name")
    parser.add_argument("cues", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--mapping", type=Path)
    parser.add_argument("--origin", type=int)
    args = parser.parse_args(sys.argv[sys.argv.index("--") + 1:])
    output = args.output.resolve()
    if output.suffix.lower() != ".blend" or output.exists():
        raise ValueError("Output must be a new .blend file")
    mapping = {code: f"viseme_{code}" for code in "ABCDEFGH"}
    mapping["X"] = None
    if args.mapping:
        mapping.update(json.loads(args.mapping.read_text()))
    intervals = timeline(json.loads(args.cues.read_text())["mouthCues"])
    scene = bpy.context.scene
    origin = scene.frame_start if args.origin is None else args.origin
    animate(bpy.data.objects[args.object_name], mapping, intervals, origin,
            scene.render.fps / scene.render.fps_base)
    scene.frame_set(scene.frame_start)
    bpy.ops.wm.save_as_mainfile(filepath=str(output))


if __name__ == "__main__":
    main()
