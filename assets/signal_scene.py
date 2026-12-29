"""Editable sample scene for Blender 5.0+."""
import math
from pathlib import Path
import sys

import bpy
from mathutils import Vector, Quaternion


def shader(name, color, metal=0.0, roughness=0.32, emission=0.0):
    material = bpy.data.materials.new(name)
    material.diffuse_color = (*color, 1)
    material.use_nodes = True
    node = material.node_tree.nodes.get("Principled BSDF")
    node.inputs["Base Color"].default_value = (*color, 1)
    node.inputs["Metallic"].default_value = metal
    node.inputs["Roughness"].default_value = roughness
    node.inputs["Emission Color"].default_value = (*color, 1)
    node.inputs["Emission Strength"].default_value = emission
    return material


def finish(name, material):
    obj = bpy.context.object
    obj.name = name
    obj.data.materials.append(material)
    return obj


def cube(name, location, dimensions, material, radius=0.08):
    bpy.ops.mesh.primitive_cube_add(size=1, location=location)
    obj = finish(name, material)
    obj.dimensions = dimensions
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    if radius:
        bevel = obj.modifiers.new("Rounded edges", "BEVEL")
        bevel.width, bevel.segments = radius, 4
        obj.modifiers.new("Face normals", "WEIGHTED_NORMAL")
    return obj


def sphere(name, position, size, material):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=24, ring_count=12, location=position)
    obj = finish(name, material)
    obj.scale = size
    for polygon in obj.data.polygons:
        polygon.use_smooth = True
    return obj


def cylinder(name, position, radius, height, material):
    bpy.ops.mesh.primitive_cylinder_add(vertices=64, radius=radius, depth=height, location=position)
    obj = finish(name, material)
    bevel = obj.modifiers.new("Machined rim", "BEVEL")
    bevel.width = min(height / 5, 0.05)
    bevel.segments = 3
    obj.modifiers.new("Face normals", "WEIGHTED_NORMAL")
    for polygon in obj.data.polygons:
        polygon.use_smooth = len(polygon.vertices) == 4
    return obj


def torus(name, position, outer, thickness, material):
    bpy.ops.mesh.primitive_torus_add(location=position, major_radius=outer,
                                   minor_radius=thickness, major_segments=80, minor_segments=8)
    return finish(name, material)


def armature():
    arms = bpy.data.armatures.new("Scout skeleton")
    obj = bpy.data.objects.new("Scout rig", arms)
    bpy.context.collection.objects.link(obj)
    bpy.context.view_layer.objects.active = obj
    obj.show_in_front = True
    bpy.ops.object.mode_set(mode="EDIT")
    definitions = [
        ("body", (0, 0, 0.65), (0, 0, 1.25), None),
        ("head", (0, 0, 1.28), (0, 0, 1.95), "body"),
        ("emitter_arm", (0.35, 0, 1.13), (0.73, 0, 0.88), "body"),
        ("emitter_hand", (0.73, 0, 0.88), (0.96, 0, 0.76), "emitter_arm"),
        ("rest_arm", (-0.35, 0, 1.13), (-0.70, 0, 0.86), "body"),
    ]
    for name, start, end, parent in definitions:
        bone = arms.edit_bones.new(name)
        bone.head, bone.tail = start, end
        if parent:
            bone.parent = arms.edit_bones[parent]
    bpy.ops.object.mode_set(mode="OBJECT")
    return obj


def skin(obj, rig, bone):
    group = obj.vertex_groups.new(name=bone)
    group.add(list(range(len(obj.data.vertices))), 1, "REPLACE")
    modifier = obj.modifiers.new("Scout skeleton", "ARMATURE")
    modifier.object = rig
    obj.parent = rig
    return obj


def pose(rig, name, frame, degrees, axis=(0, 1, 0)):
    bone = rig.pose.bones[name]
    local_axis = bone.bone.matrix_local.to_quaternion().inverted() @ Vector(axis)
    bone.rotation_mode = "QUATERNION"
    bone.rotation_quaternion = Quaternion(local_axis, math.radians(degrees))
    bone.keyframe_insert("rotation_quaternion", frame=frame)


def aim(obj, point):
    obj.rotation_euler = (Vector(point) - obj.location).to_track_quat("-Z", "Y").to_euler()


def area(name, position, target, power, size, color):
    bpy.ops.object.light_add(type="AREA", location=position)
    obj = bpy.context.object
    obj.name = name
    obj.data.energy, obj.data.shape, obj.data.size, obj.data.color = power, "DISK", size, color
    aim(obj, target)


def label(text, position, size, material):
    bpy.ops.object.text_add(location=position)
    obj = bpy.context.object
    obj.name = text
    obj.data.body = text
    obj.data.size = size
    obj.data.align_x = "CENTER"
    obj.data.space_character = 1.15
    obj.data.materials.append(material)


def build(target, mix):
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.object.delete(use_global=False)
    scene = bpy.context.scene
    scene.render.engine = "BLENDER_EEVEE"
    scene.eevee.taa_render_samples = 24
    scene.render.resolution_x, scene.render.resolution_y = 1920, 1080
    scene.render.resolution_percentage = 100
    scene.render.fps = 24
    scene.render.threads_mode = "FIXED"
    scene.render.threads = 6
    scene.frame_start, scene.frame_end = 1, 96
    scene.view_settings.view_transform = "AgX"
    scene.world.color = (0.09, 0.09, 0.09)
    bpy.context.preferences.filepaths.save_version = 0

    slate = shader("Midnight enamel", (0.023, 0.047, 0.062), 0.32)
    rubber = shader("Graphite elastomer", (0.018, 0.032, 0.037), 0.04, 0.56)
    copper = shader("Burnished amber alloy", (0.81, 0.285, 0.051), 0.57, 0.32)
    ivory = shader("Warm ceramic shell", (0.77, 0.67, 0.48), 0.13, 0.30)
    glass = shader("Obsidian faceplate", (0.008, 0.025, 0.034), 0.52, 0.15)
    mint = shader("Mint phosphor", (0.03, 0.82, 0.61), 0.08, 0.27, 2.0)
    dim = shader("Dull copper inlay", (0.39, 0.15, 0.042), 0.6, 0.4)
    floor = shader("Studio floor", (0.026, 0.045, 0.060), 0.15, 0.44)
    crystal = shader("Ceramic crystal", (0.08, 0.62, 0.52), 0.42, 0.24, 0.45)

    cube("Cyclorama floor", (0, 0, -0.49), (210, 210, 0.16), floor)
    cylinder("Octagonal flight platform", (0.18, 0, -0.24), 2.04, 0.30, slate)
    cylinder("Raised landing deck", (0.18, 0, -0.065), 1.98, 0.13, rubber)
    torus("Deck copper rim", (0.18, 0, -0.035), 1.92, 0.012, dim)
    cube("Deck identifier plate", (0.18, -1.33, 0.010), (1.15, 0.24, 0.023), slate, 0.018)
    label("S I G N A L   /   0 7", (0.18, -1.37, 0.023), 0.093, ivory)
    for i in range(7):
        angle = math.radians(-140 + i * 17)
        mark = cube("Deck landing stripe", (0.18 + 1.82 * math.cos(angle), 1.82 * math.sin(angle), 0.005),
                    (0.055, 0.022, 0.008), dim, 0)
        mark.rotation_euler.z = angle

    rig = armature()
    def part(bone, obj):
        return skin(obj, rig, bone)

    for sign in (-1, 1):
        x = sign * 0.234
        cube("Anchored foot", (x, -0.065, 0.115), (0.31, 0.45, 0.23), slate)
        cube("Boot toe", (x, -0.253, 0.14), (0.24, 0.075, 0.105), copper, 0.024)
        cube("Stilt housing", (x, 0.014, 0.36), (0.19, 0.22, 0.38), ivory, 0.06)
        sphere("Knee", (x, -0.055, 0.5), (0.10, 0.09, 0.10), rubber)
    part("body", cube("Body shell", (0, 0.035, 0.9), (0.68, 0.57, 0.68), ivory, 0.16))
    part("body", cube("Copper service hatch", (0, -0.255, 0.91), (0.40, 0.045, 0.29), copper, 0.048))
    for x in (-0.10, 0, 0.10):
        part("body", cube("Status bar", (x, -0.282, 0.94), (0.044, 0.013, 0.073), mint, 0.012))
    part("head", sphere("Head swivel", (0, 0, 1.29), (0.16, 0.16, 0.13), rubber))
    part("head", cube("Helmet", (0, 0, 1.63), (0.93, 0.73, 0.63), copper, 0.18))
    part("head", cube("Visor", (0, -0.38, 1.62), (0.75, 0.105, 0.44), glass, 0.10))
    for sign in (-1, 1):
        eye = part("head", sphere("Vision sensor", (sign * 0.157, -0.437, 1.674), (0.055, 0.022, 0.078), mint))
        for frame, openness in ((1, 1), (18, 1), (20, 0.10), (23, 1),
                                (77, 1), (79, 0.10), (82, 1), (96, 1)):
            eye.scale.z = 0.078 * openness
            eye.keyframe_insert("scale", index=2, frame=frame)
        part("head", sphere("Helmet pivots", (sign * 0.46, 0.008, 1.61), (0.085, 0.14, 0.14), slate))
    for z in (1.77, 1.82, 1.87):
        part("head", cube("Ceramic helmet trim", (0.296, -0.33, z), (0.069, 0.025, 0.018), ivory, 0.007))
    part("head", cube("Antenna stalk", (-0.23, 0.085, 2.00), (0.028, 0.028, 0.22), slate, 0.008))
    part("head", sphere("Antenna tip", (-0.23, 0.085, 2.11), (0.044, 0.044, 0.044), mint))
    mouth = part("head", cube("Speech indicator", (0, -0.436, 1.524), (0.182, 0.021, 0.042), mint, 0.01))
    for frame, level in enumerate((mix.parent / "envelope.txt").read_text().splitlines(), 1):
        mouth.scale.z = 0.22 + 1.4 * float(level)
        mouth.keyframe_insert("scale", index=2, frame=frame)

    for sign, arm in ((1, "emitter_arm"), (-1, "rest_arm")):
        part(arm, sphere("Shoulder bearing", (sign * 0.373, 0, 1.125), (0.137, 0.153, 0.14), slate))
        upper = cube("Arm casing", (sign * 0.55, 0, 0.998), (0.38, 0.18, 0.19), ivory, 0.07)
        upper.rotation_euler.y = sign * math.radians(32)
        part(arm, upper)
        part(arm, sphere("Elbow bearing", (sign * 0.72, 0, 0.885), (0.101, 0.10, 0.10), rubber))
        hand = "emitter_hand" if sign > 0 else arm
        part(hand, sphere("Scout gripper", (sign * 0.85, -0.008, 0.787), (0.125, 0.13, 0.10), copper))
        part(hand, sphere("Palm diode", (sign * 0.929, -0.082, 0.801), (0.036, 0.032, 0.035), mint))

    for frame, head, arm, hand, rest in (
        (1, -10, 12, -4, 6), (13, -4, 4, 0, 5), (30, 12, -66, -15, 13),
        (41, 16, -77, -6, 10), (58, 9, -71, -10, 13), (73, -3, -30, 4, 5),
        (85, -6, 10, 0, 3), (96, -5, 12, -4, 6),
    ):
        pose(rig, "head", frame, head)
        pose(rig, "emitter_arm", frame, arm)
        pose(rig, "emitter_hand", frame, hand)
        pose(rig, "rest_arm", frame, rest)
    for frame, degrees in ((1, -2), (28, 6), (44, 10), (70, 3), (96, -2)):
        pose(rig, "body", frame, degrees, axis=(0, 0, 1))

    cylinder("Beacon pedestal", (1.30, 0.11, 0.31), 0.31, 0.59, slate)
    cylinder("Beacon copper cap", (1.30, 0.11, 0.606), 0.327, 0.075, copper)
    torus("Beacon base indicator", (1.30, 0.11, 0.654), 0.251, 0.012, mint)
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=1, radius=0.25, location=(1.30, 0.11, 0.77))
    gem = finish("Signal crystal", crystal)
    for frame, height, angle in ((1, 0.76, -10), (16, 0.79, 4), (34, 1.30, 83),
                                  (52, 1.45, 148), (73, 1.28, 241), (96, 1.36, 357)):
        gem.location.z = height
        gem.rotation_euler = (0.13, 0.23, math.radians(angle))
        gem.keyframe_insert("location", frame=frame)
        gem.keyframe_insert("rotation_euler", frame=frame)
    for index, tilt in enumerate((0.42, -0.62)):
        ring = torus("Holographic flux ring", (0, 0, 0), 0.335 + index * 0.057, 0.009, mint)
        follow = ring.constraints.new("COPY_LOCATION")
        follow.target = gem
        ring.rotation_euler.x, ring.rotation_euler.y = tilt, tilt * 0.65
        for frame, radius in ((1, 0.002), (21, 0.002), (37, 1.02), (52, 0.92), (96, 1.03)):
            ring.scale = (radius,) * 3
            ring.rotation_euler.z = math.radians(frame * (2 if index else -2))
            ring.keyframe_insert("scale", frame=frame)
            ring.keyframe_insert("rotation_euler", frame=frame)

    area("Warm key", (-3, -4, 5), (0, 0, 1), 610, 3.0, (1, 0.80, 0.65))
    area("Cool fill", (4, -3, 3.2), (0, 0, 1), 380, 3.1, (0.48, 0.79, 1))
    area("Mint backlight", (2, 2.5, 4), (0, 0, 1.25), 840, 2.45, (0.36, 0.95, 0.82))
    area("Warm edge", (-2, 1.4, 3), (0, 0, 1), 335, 2.2, (1, 0.56, 0.28))
    bpy.ops.object.camera_add()
    camera = bpy.context.object
    camera.name = "Slow lateral reveal"
    scene.camera = camera
    camera.data.lens = 44
    camera.data.dof.use_dof = True
    camera.data.dof.aperture_fstop = 6.3
    for frame, position, focus in (
        (1, (2.7, -7.6, 3.55), (0.49, 0, 0.77)),
        (48, (1.12, -7.40, 3.32), (0.52, 0, 0.78)),
        (96, (-0.74, -7.36, 3.00), (0.52, 0, 0.79)),
    ):
        camera.location = position
        aim(camera, focus)
        camera.data.dof.focus_distance = (Vector(focus) - camera.location).length
        camera.keyframe_insert("location", frame=frame)
        camera.keyframe_insert("rotation_euler", frame=frame)
        camera.data.dof.keyframe_insert("focus_distance", frame=frame)

    for frame, name in ((1, "Survey"), (30, "Acquire"), (38, "Voice"), (74, "Hold")):
        scene.timeline_markers.new(name, frame=frame)
    editor = scene.sequence_editor_create()
    sting = editor.strips.new_sound("Signal voice and foley", str(mix), 1, 1)
    sting.sound.pack()
    sting.sound.filepath = "//signal-mix.wav"
    scene.frame_set(1)
    bpy.ops.wm.save_as_mainfile(filepath=str(target))


if __name__ == "__main__":
    output, audio = sys.argv[sys.argv.index("--") + 1:]
    build(Path(output), Path(audio))
