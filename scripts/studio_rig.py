"""Rig upright humanoids and bake original locomotion and performance clips in Blender."""
import argparse
import json
import math
from pathlib import Path
import sys

import bpy
from mathutils import Matrix, Quaternion, Vector


CLIPS = {
    "idle": (1.8, 0, 0, 1),
    "walk": (1.0, 0.38, 0.085, 0.62),
    "run": (0.68, 0.45, 0.15, 0.40),
    "dance": (1.6, 0, 0, 1),
    "wave": (1.3, 0, 0, 1),
}


def humanoid_guides(meshes):
    points = [mesh.matrix_world @ Vector(corner) for mesh in meshes for corner in mesh.bound_box]
    low = min(point.z for point in points)
    high = max(point.z for point in points)
    height = high - low
    if height <= 0.01:
        raise ValueError("A humanoid guide needs meshes with nonzero world height")
    x = (min(point.x for point in points) + max(point.x for point in points)) / 2
    y = (min(point.y for point in points) + max(point.y for point in points)) / 2
    guides = {}
    for name, z in (("ground", 0), ("hips", .53), ("chest", .74), ("neck", .82), ("head", .94)):
        guides[name] = (x, y, low + z * height)
    for side, outward in (("L", 1), ("R", -1)):
        for joint, dx, dy, dz in (
            ("shoulder", .14, 0, .76), ("elbow", .25, 0, .65),
            ("wrist", .32, -.015, .55), ("fingers", .37, -.02, .51),
            ("hip", .075, 0, .53), ("knee", .083, -.027, .30),
            ("ankle", .087, 0, .070), ("toe", .087, -.13, .047),
        ):
            guides[f"{joint}.{side}"] = (x + outward * dx * height, y + dy * height, low + dz * height)
    return guides


def skeleton(guides, name="Studio Rig"):
    points = {key: Vector(value) for key, value in guides.items()}
    data = bpy.data.armatures.new(name)
    rig = bpy.data.objects.new(name, data)
    bpy.context.collection.objects.link(rig)
    bpy.context.view_layer.objects.active = rig
    rig.show_in_front = True
    bpy.ops.object.mode_set(mode="EDIT")

    def add(bone_name, head, tail, parent=None):
        if (points[head] - points[tail]).length < 0.0001:
            raise ValueError(f"Coincident guide points for {bone_name}")
        bone = data.edit_bones.new(bone_name)
        bone.head, bone.tail = points[head], points[tail]
        if parent:
            bone.parent = data.edit_bones[parent]

    try:
        add("root", "ground", "hips")
        data.edit_bones["root"].use_deform = False
        add("spine", "hips", "chest", "root")
        add("neck", "chest", "neck", "spine")
        add("head", "neck", "head", "neck")
        for side in "LR":
            def limb(name, first, last, parent):
                add(f"{name}.{side}", f"{first}.{side}", f"{last}.{side}", parent)

            limb("upper_arm", "shoulder", "elbow", "spine")
            limb("forearm", "elbow", "wrist", f"upper_arm.{side}")
            limb("hand", "wrist", "fingers", f"forearm.{side}")
            limb("thigh", "hip", "knee", "root")
            limb("shin", "knee", "ankle", f"thigh.{side}")
            limb("foot", "ankle", "toe", f"shin.{side}")
    finally:
        bpy.ops.object.mode_set(mode="OBJECT")
    rig["studio_height"] = (points["head"] - points["ground"]).z / .94
    return rig


def segment_distance(point, bone):
    delta = bone.tail_local - bone.head_local
    along = max(0.0, min(1.0, (point - bone.head_local).dot(delta) / delta.length_squared))
    return (point - bone.head_local - delta * along).length


def bind(mesh, rig, bone_name=None):
    if mesh.type != "MESH" or any(mod.type == "ARMATURE" for mod in mesh.modifiers):
        raise ValueError(f"Expected an unskinned mesh: {mesh.name}")
    bones = [bone for bone in rig.data.bones if bone.use_deform and (bone_name is None or bone.name == bone_name)]
    if not bones:
        raise ValueError(f"No deform bone named {bone_name}")
    groups = {}
    # Preserve artist-authored groups. Dedicated output rig names must be available.
    if any(mesh.vertex_groups.get(bone.name) for bone in bones):
        raise ValueError(f"Remove or rename overlapping deform groups on {mesh.name}")
    bpy.context.view_layer.update()
    previous_world = mesh.matrix_world.copy()
    if bone_name:
        group = mesh.vertex_groups.new(name=bone_name)
        group.add(list(range(len(mesh.data.vertices))), 1.0, "REPLACE")
    else:
        world_to_rig = rig.matrix_world.inverted() @ previous_world
        falloff = max(.0001, rig["studio_height"] * .015)
        for vertex in mesh.data.vertices:
            point = world_to_rig @ vertex.co
            nearby = sorted((segment_distance(point, bone), bone.name) for bone in bones)[:4]
            distances = [(name, 1 / (distance + falloff) ** 4) for distance, name in nearby]
            total = sum(weight for _, weight in distances)
            for name, weight in distances:
                if name not in groups:
                    groups[name] = mesh.vertex_groups.new(name=name)
                groups[name].add([vertex.index], weight / total, "REPLACE")
    modifier = mesh.modifiers.new("Studio deformation", "ARMATURE")
    modifier.object = rig
    modifier.use_deform_preserve_volume = True
    mesh.parent = rig
    mesh.matrix_world = previous_world


def rotate(bone, axis, amount):
    local_axis = bone.bone.matrix_local.to_quaternion().inverted() @ Vector(axis)
    bone.rotation_quaternion = Quaternion(local_axis, amount)


def target_foot(bone, phase, phase_offset, stance, stride, lift):
    phase += phase_offset
    cycle = math.floor(phase)
    progress = phase - cycle
    travel_per_cycle = stride / stance
    touchdown = -travel_per_cycle * (cycle - phase_offset) - stride / 2
    altitude = 0.0
    if progress > stance:
        swing = (progress - stance) / (1 - stance)
        touchdown -= travel_per_cycle * (swing * swing * (3 - 2 * swing))
        altitude = lift * math.sin(math.pi * swing) ** 1.5
    return bone.bone.head_local + Vector((0, touchdown, altitude))


def orient(bone, head, tail):
    rest = bone.bone.tail_local - bone.bone.head_local
    current = tail - head
    quat = rest.rotation_difference(current) @ bone.bone.matrix_local.to_quaternion()
    return Matrix.Translation(head) @ quat.to_matrix().to_4x4()


def solve_leg(rig, side, target, root, matrices):
    thigh, shin, foot = (rig.pose.bones[f"{name}.{side}"] for name in ("thigh", "shin", "foot"))
    hip = thigh.bone.head_local + root
    upper, lower = thigh.length, shin.length
    vector = target - hip
    reach = max(abs(upper - lower) + .0001, min(vector.length, upper + lower - .0001))
    direction = vector.normalized()
    forward = Vector((0, -1, 0))
    pole = forward - direction.dot(forward) * direction
    if pole.length < .001:
        pole = Vector((1, 0, 0))
    axis = (upper ** 2 - lower ** 2 + reach ** 2) / (2 * reach)
    bend = math.sqrt(max(0, upper ** 2 - axis ** 2))
    knee = hip + direction * axis + pole.normalized() * bend
    ankle = hip + direction * reach
    matrices[thigh.name] = orient(thigh, hip, knee)
    matrices[shin.name] = orient(shin, knee, ankle)
    matrices[foot.name] = Matrix.Translation(ankle - foot.bone.head_local) @ foot.bone.matrix_local
    for bone in (thigh, shin, foot):
        bone.matrix_basis = bone.bone.convert_local_to_pose(
            matrices[bone.name], bone.bone.matrix_local,
            parent_matrix=matrices[bone.parent.name],
            parent_matrix_local=bone.parent.bone.matrix_local, invert=True,
        )


def bake(rig, name, start, end, fps, *, initial_y=0.0):
    seconds, stride, lift, stance = CLIPS[name]
    height = rig["studio_height"]
    stride *= height
    lift *= height
    bones = rig.pose.bones
    for bone in bones:
        bone.rotation_mode = "QUATERNION"
    for frame in range(start, end + 1):
        phase = (frame - start) / (fps * seconds)
        tempo = math.tau * phase
        lowered = .047 if name == "run" else .027
        bounce = (.045 if name == "run" else .017) * (1 - math.cos(2 * tempo))
        if not stride:
            bounce = .007 * (1 - math.cos(tempo))
        root = Vector((0, initial_y - stride / stance * phase, height * (bounce - lowered)))
        targets = {}
        for index, side in enumerate("LR"):
            foot = bones[f"foot.{side}"]
            target = target_foot(foot, phase, index * .5, stance, stride, lift) if stride else foot.bone.head_local.copy()
            target.y += initial_y
            if name == "dance":
                target.z += max(0, math.sin(tempo + index * math.pi)) ** 2 * height * .065
            targets[side] = target
            if not stride or (phase + index * .5) % 1 <= stance:
                thigh = bones[f"thigh.{side}"]
                shin = bones[f"shin.{side}"]
                hip = thigh.bone.head_local + root
                flat_distance = math.hypot(hip.x - target.x, hip.y - target.y)
                reach = thigh.length + shin.length - .001
                vertical = math.sqrt(max(0.0, reach ** 2 - flat_distance ** 2))
                root.z = min(root.z, target.z + vertical - thigh.bone.head_local.z)
        root_matrix = Matrix.Translation(root) @ bones["root"].bone.matrix_local
        bones["root"].matrix_basis = bones["root"].bone.matrix_local.inverted() @ root_matrix
        pitch = .11 if name == "run" else (.04 if stride else 0)
        rotate(bones["spine"], (1, 0, 0), pitch)
        rotate(bones["neck"], (0, 1, 0), (.13 if name == "dance" else .04) * math.sin(tempo))
        rotate(bones["head"], (0, 0, 1), (.21 if name == "dance" else .08) * math.sin(tempo))
        matrices = {"root": root_matrix}
        for index, side in enumerate("LR"):
            sign = 1 if index == 0 else -1
            solve_leg(rig, side, targets[side], root, matrices)
            arm = (.60 if name == "run" else .34) * sign * math.sin(tempo) if stride else .035 * sign * math.sin(tempo)
            if name in {"dance", "wave"} and side == "L":
                arm = -.93 + .24 * math.sin(tempo * 2)
            rotate(bones[f"upper_arm.{side}"], (0, 1, 0) if name in {"dance", "wave"} else (1, 0, 0), arm)
            elbow = (.64 if name == "run" else .23) + .1 * sign * math.sin(tempo)
            if name == "wave" and side == "L":
                elbow = .42 + .25 * math.sin(tempo * 2)
            rotate(bones[f"forearm.{side}"], (1, 0, 0), elbow)
            rotate(bones[f"hand.{side}"], (0, 0, 1), .07 * sign * math.sin(tempo))
        for bone in bones:
            for channel in ("location", "rotation_quaternion"):
                bone.keyframe_insert(channel, frame=frame, group=bone.name)


def library(rig, fps):
    animation = rig.animation_data_create()
    clips = {}
    for clip, (seconds, *_rest) in CLIPS.items():
        action = bpy.data.actions.new(f"{rig.name} · {clip.title()}")
        animation.action = action
        bake(rig, clip, 1, round(seconds * fps) + 1, fps)
        action.use_fake_user = True
        action.asset_mark()
        action.asset_data.description = f"Original {clip} action for {rig.name} at {fps:g} fps"
        clips[clip] = action
    return clips


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args(sys.argv[sys.argv.index("--") + 1:])
    output = args.output.resolve()
    if output.suffix.lower() != ".blend" or output.exists():
        raise ValueError("Output must be a new .blend file")
    spec = json.loads(args.manifest.read_text())
    objects = {name: bpy.data.objects[name] for name in spec["meshes"]}
    if not objects:
        raise ValueError("Supply one or more humanoid meshes")
    guides = humanoid_guides(objects.values())
    guides.update(spec.get("landmarks", {}))
    rig = skeleton(guides, spec.get("rig_name", "Studio Rig"))
    for name, mesh in objects.items():
        bind(mesh, rig, spec["meshes"][name])
    scene = bpy.context.scene
    clips = library(rig, scene.render.fps / scene.render.fps_base)
    rig.animation_data.action = clips[spec.get("preview", "walk")]
    scene.frame_start, scene.frame_end = 1, round(rig.animation_data.action.frame_range[1])
    scene.frame_set(1)
    bpy.ops.wm.save_as_mainfile(filepath=str(output))


if __name__ == "__main__":
    main()
