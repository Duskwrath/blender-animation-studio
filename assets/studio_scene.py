"""Build the integrated Signal / 08 production example inside Blender."""
import json
import math
from pathlib import Path
import sys

import bpy
from mathutils import Vector

here = Path(__file__).resolve()
sys.path[:0] = [str(here.parent), str(here.parents[1] / "scripts")]

from signal_scene import aim, area, cube, cylinder, label, shader, sphere, torus
from cue_to_keys import animate, timeline
from studio_edit import assemble
from studio_rig import bake, bind, library, skeleton


def pose_guides():
    layout = {
        "ground": (0, 0, 0), "hips": (0, 0, 1.00), "chest": (0, 0, 1.38),
        "neck": (0, 0, 1.55), "head": (0, 0, 2.00),
    }
    for side, sign in (("L", 1), ("R", -1)):
        for name, (x, y, z) in {
            "hip": (.174, 0, 1.00), "knee": (.180, -.035, .54), "ankle": (.18, 0, .125),
            "toe": (.18, -.21, .09), "shoulder": (.39, 0, 1.39), "elbow": (.60, 0, 1.12),
            "wrist": (.72, -.01, .87), "fingers": (.76, -.025, .77),
        }.items():
            layout[f"{name}.{side}"] = (sign * x, y, z)
    return layout


def face_keys(mouth):
    basis = mouth.shape_key_add(name="Basis", from_mix=False)
    for code, width, height, offset in (
        ("A", .85, .50, -.008), ("B", 1.18, .82, .006), ("C", .85, 1.64, 0),
        ("D", .68, 2.6, -.006), ("E", .56, 2.08, 0), ("F", .44, 1.84, 0),
        ("G", .92, .6, .009), ("H", 1.05, 1.42, 0),
    ):
        key = mouth.shape_key_add(name=f"viseme_{code}", from_mix=False)
        for vertex, origin in zip(key.data, basis.data):
            x, y, z = origin.co
            vertex.co = (x * width, y, z * height + offset)
        key.value = 0


def character(rig, ivory, copper, dark, glass, mint):
    def part(bone, obj):
        bind(obj, rig, bone)
        return obj

    for side, sign in (("L", 1), ("R", -1)):
        x = .18 * sign
        part(f"foot.{side}", cube(f"Foot {side}", (x, -.068, .094), (.28, .39, .19), dark))
        part(f"foot.{side}", cube(f"Heel light {side}", (x, .126, .10), (.13, .011, .035), mint, .010))
        part(f"foot.{side}", cube(f"Boot cap {side}", (x, -.22, .111), (.22, .093, .106), copper, .026))
        part(f"shin.{side}", cube(f"Greave {side}", (x, -.016, .33), (.174, .21, .31), ivory))
        part(f"thigh.{side}", sphere(f"Knee bearing {side}", (x, -.035, .54), (.105, .105, .105), dark))
        part(f"thigh.{side}", cube(f"Thigh {side}", (x, -.01, .76), (.171, .185, .32), copper, .061))
        part(f"upper_arm.{side}", sphere(f"Shoulder {side}", (sign * .39, 0, 1.39), (.129, .133, .129), dark))
        arm = cube(f"Upper arm {side}", (sign * .50, 0, 1.26), (.18, .19, .31), ivory, .05)
        arm.rotation_euler.y = -sign * .64
        part(f"upper_arm.{side}", arm)
        part(f"forearm.{side}", sphere(f"Elbow {side}", (sign * .60, 0, 1.12), (.088, .09, .09), dark))
        forearm = cube(f"Forearm {side}", (sign * .66, -.005, 1.00), (.14, .15, .25), copper, .055)
        forearm.rotation_euler.y = -sign * .45
        part(f"forearm.{side}", forearm)
        part(f"hand.{side}", sphere(f"Gripper {side}", (sign * .746, -.022, .83), (.102, .092, .095), dark))
        part(f"hand.{side}", sphere(f"Sensor {side}", (sign * .755, -.095, .84), (.042, .025, .039), mint))

    part("spine", cube("Pelvic shell", (0, .02, .981), (.55, .35, .24), dark))
    part("spine", cube("Scout chest", (0, .007, 1.241), (.66, .47, .53), ivory, .135))
    part("spine", cube("Chest service plate", (0, -.237, 1.245), (.383, .045, .235), copper, .036))
    for i in range(3):
        part("spine", cube("Charge indicator", ((i - 1) * .085, -.263, 1.244), (.033, .019, .061), mint, .01))
    part("neck", sphere("Neck gimbal", (0, 0, 1.53), (.15, .14, .12), dark))
    part("head", cube("Scout helmet", (0, 0, 1.81), (.846, .65, .55), copper, .15))
    part("head", cube("Scout glass", (0, -.33, 1.80), (.71, .09, .386), glass, .09))
    for sign in (-1, 1):
        eye = part("head", sphere("Sight sensor", (.14 * sign, -.378, 1.854), (.053, .022, .064), mint))
        for frame, height in ((1, .064), (43, .064), (45, .008), (47, .064), (105, .064)):
            eye.scale.z = height
            eye.keyframe_insert("scale", index=2, frame=frame)
        part("head", sphere("Helmet pivot", (sign * .422, .018, 1.80), (.067, .13, .105), dark))
    part("head", cube("Antenna", (-.22, .025, 2.124), (.027, .027, .17), dark, .009))
    part("head", sphere("Antenna signal", (-.22, .025, 2.216), (.043, .043, .043), mint))
    mouth = part("head", cube("Dialogue display", (0, -.382, 1.724), (.147, .025, .037), mint, .008))
    face_keys(mouth)
    return mouth


def build(target, audio):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.name = "Signal Stage"
    scene.frame_end = 104
    scene.render.engine = "BLENDER_EEVEE"
    scene.eevee.taa_render_samples = 24
    scene.render.resolution_x, scene.render.resolution_y = 1280, 720
    scene.render.fps = 24
    scene.render.threads_mode = "FIXED"
    scene.render.threads = 6
    scene.view_settings.view_transform = "AgX"
    scene.world = bpy.data.worlds.new("Studio ambience")
    scene.world.use_nodes = True
    scene.world.node_tree.nodes["Background"].inputs[0].default_value = (.009, .014, .019, 1)

    dark = shader("Blue graphite", (.022, .050, .067), .26, .32)
    rubber = shader("Deck rubber", (.027, .060, .071), .16, .49)
    copper = shader("Satin amber", (.79, .277, .054), .46, .27)
    ivory = shader("Warm ceramic", (.76, .66, .48), .12, .33)
    glass = shader("Black enamel", (.006, .019, .027), .40, .16)
    mint = shader("Mint phosphor", (.026, .78, .53), .10, .26, 2.3)

    cube("Dark cyclorama", (0, 0, -.51), (180, 180, .18), dark)
    cylinder("Deck body", (.35, -.40, -.22), 2.0, .34, dark)
    cylinder("Deck surface", (.35, -.40, -.041), 1.94, .082, rubber)
    torus("Machined edge", (.35, -.40, -.025), 1.90, .012, copper)
    cube("Identifier plate", (.36, -1.91, .012), (1.08, .24, .026), dark, .04)
    label("S I G N A L   /   0 8", (.36, -1.96, .027), .092, ivory)
    for i in range(9):
        a = math.radians(-153 + 15 * i)
        x, y = .35 + 1.76 * math.cos(a), -.40 + 1.76 * math.sin(a)
        dash = cube(f"Deck filing {i}", (x, y, .004), (.074, .018, .008), copper, .002)
        dash.rotation_euler.z = a

    rig = skeleton(pose_guides(), "Scout")
    mouth = character(rig, ivory, copper, dark, glass, mint)
    library(rig, 24)
    edit_action = bpy.data.actions.new("Scout · Signal performance")
    rig.animation_data.action = edit_action
    bake(rig, "walk", 1, 30, 24, initial_y=.59)
    stop = .59 - .38 * rig["studio_height"] / .62 * (29 / 24)
    bake(rig, "wave", 31, 104, 24, initial_y=stop)

    x, y = 1.12, stop - .09
    cylinder("Beacon body", (x, y, .322), .249, .644, dark)
    cylinder("Beacon cap", (x, y, .652), .267, .076, copper)
    torus("Beacon light", (x, y, .696), .210, .011, mint)
    crystal = shader("Signal lattice", (.07, .53, .40), .53, .23, .36)
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=1, radius=.21, location=(x, y, .835))
    gem = bpy.context.object
    gem.name = "Signal crystal"
    gem.data.materials.append(crystal)
    gem.scale.z = 1.25
    for frame, z, angle in ((1, .883, 0), (33, .883, 0), (52, 1.48, 75), (70, 1.56, 160), (104, 1.49, 310)):
        gem.location.z = z
        gem.rotation_euler = (.14, .23, math.radians(angle))
        gem.keyframe_insert("location", frame=frame)
        gem.keyframe_insert("rotation_euler", frame=frame)
    for index, tilt in enumerate((.47, -.70)):
        ring = torus("Signal ring", (0, 0, 0), .30 + .04 * index, .008, mint)
        follow = ring.constraints.new("COPY_LOCATION")
        follow.target = gem
        for frame, radius in ((1, .001), (34, .001), (51, .90), (67, 1.04), (104, 1.0)):
            ring.scale = (radius,) * 3
            ring.rotation_euler = (tilt, tilt * .4, frame * (.036 if index else -.029))
            ring.keyframe_insert("scale", frame=frame)
            ring.keyframe_insert("rotation_euler", frame=frame)

    area("Soft amber key", (-3.3, -4.4, 5.4), (0, -.4, 1.1), 670, 3.5, (1, .79, .64))
    area("Steel fill", (4.5, -2.8, 3.2), (0, -.4, 1.2), 510, 3.6, (.45, .76, 1))
    area("Mint edge", (2, 2.6, 4.5), (.5, -.3, 1.3), 950, 2.5, (.39, .98, .79))
    area("Copper shoulder rim", (-2, 1.8, 3.3), (0, -.5, 1.3), 320, 2, (1, .57, .31))

    def camera(name, lens, moves):
        bpy.ops.object.camera_add()
        cam = bpy.context.object
        cam.name = name
        cam.data.lens = lens
        for frame, position, look in moves:
            cam.location = position
            aim(cam, look)
            cam.keyframe_insert("location", frame=frame)
            cam.keyframe_insert("rotation_euler", frame=frame)
        return cam

    wide = camera("01 · Arrival", 47, (
        (1, (2.05, -7.9, 3.42), (.35, -.33, .84)),
        (30, (1.48, -7.7, 3.18), (.40, -.45, .88)),
    ))
    tight = camera("02 · Signal", 46, (
        (31, (1.92, stop - 5.0, 2.84), (.44, stop, 1.37)),
        (104, (.54, stop - 5.05, 2.86), (.43, stop, 1.40)),
    ))
    scene.camera = wide
    cues = timeline(json.loads((audio / "dialogue.json").read_text())["mouthCues"])
    animate(mouth, {**{code: f"viseme_{code}" for code in "ABCDEFGH"}, "X": None}, cues, 55, 24)

    spec = {
        "name": "Signal / 08 · Edit",
        "cuts": [
            {"scene": scene.name, "camera": wide.name, "name": "01 · Arrival", "in": 1, "frames": 30},
            {"scene": scene.name, "camera": tight.name, "name": "02 · Signal acquired", "in": 31, "frames": 74},
        ],
        "audio": [
            {"file": "dialogue.wav", "at": 55, "channel": 3, "volume": .92, "name": "Scout dialogue"},
            {"file": "footstep.wav", "at": 4, "channel": 2, "volume": .54},
            {"file": "footstep.wav", "at": 15, "channel": 2, "volume": .49},
            {"file": "footstep.wav", "at": 27, "channel": 2, "volume": .57},
            {"file": "servo.wav", "at": 33, "channel": 2, "volume": .37},
            {"file": "activation.wav", "at": 45, "channel": 2, "volume": .40},
        ],
    }
    assemble(spec, audio)
    bpy.ops.wm.save_as_mainfile(filepath=str(target))


if __name__ == "__main__":
    path, audio_dir = sys.argv[sys.argv.index("--") + 1:]
    build(Path(path), Path(audio_dir))
