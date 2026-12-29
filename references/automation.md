# Production automation

Run the Blender scripts with Blender 5.0 or newer. Run studio.py, production_demo.py and studio_audio.py with system Python 3. Work on named copies and use a production asset whenever the brief needs a body, material or rig the sample does not cover.

## Auto-rig and original motion library

Prepare a neutral upright humanoid with ground along XY, up +Z and forward −Y. Parts should be bound in the neutral pose. Specify the character meshes by Blender object name. Null binds each vertex to up to four nearby deform bones with normalized weights. A bone name binds a hard-surface part rigidly. The default landmarks come from the character bounds. Use explicit world-space landmarks when the character has atypical proportions or accessories that skew its bounds. Inspect deformation from front, side and camera before using soft weights in production, particularly at the shoulders, fingers and clothing.

```json
{
  "meshes": {"BodyMesh": null, "Helmet": "head", "LeftBoot": "foot.L"},
  "landmarks": {"knee.L": [0.18, -0.04, 0.54]},
  "preview": "walk"
}
```

```sh
blender --background --disable-autoexec character.blend --python-exit-code 1 \
  --python /path/to/skill/scripts/studio_rig.py -- rig.json rigged.blend
```

The resulting armature exposes root, spine, neck, head, and arms and legs with .L/.R names. Use the reusable Idle, Walk, Run, Dance and Wave actions in the Action Editor or NLA. The walk and run carry forward translation along −Y. The dance and wave are single original stylized motions. Blend cut boundaries and review foot contact or hand contact on the actual model. Reuse an artist's existing rig and retarget actions when a production character already has one. The generator is for upright humanoids, with no inferred fingers or quadruped topology.

## Dialogue and effects

```sh
python3 /path/to/skill/scripts/studio_audio.py voice dialogue.txt dialogue.wav dialogue.json --voice my
python3 /path/to/skill/scripts/studio_audio.py effect servo servo.wav
```

The local eSpeak NG engine accepts installed language voices such as `en-us` and `my`. It generates PCM dialogue and matching timestamped visemes from the same synthesis call. Map these cues using [performance and audio](performance.md). Inspect pronunciation and timing before approving natural character dialogue. For natural voiceover, use an appropriate speech tool or user-provided recording, then align the final takes before applying facial keys. The recording aligner uses PocketSphinx 5 and FFmpeg and needs a matching English transcript. Break long recordings into utterances, spell out numbers, and compare alignment with the waveform. Use language-matched external cues for recordings in other languages.

```sh
python3 /path/to/skill/scripts/align_recording.py recorded.wav transcript.txt cues.json
```

Use a Python environment with PocketSphinx 5. This setup uses the Python and PocketSphinx versions tested for the recording aligner.

```sh
python3.12 -m venv .alignment
.alignment/bin/python -m pip install pocketsphinx==5.0.4
.alignment/bin/python /path/to/skill/scripts/align_recording.py recorded.wav transcript.txt cues.json
```

The procedural effect library offers footstep, servo, activation, impact and whoosh. Position sound at visible contacts, keep dialogue and effects on separate tracks, and use user-provided or generated effects when a shot needs more specific acoustics.

## Editable cuts and mixes

Build cameras or shot scenes in the source .blend. Let the brief, hard motion beats and dialogue determine cuts. The cut list trims source ranges and concatenates them automatically. An audio clip's position is in edit frames and its level stays editable. The edit scene keeps the referenced cameras, characters, and packed audio in the same .blend.

```json
{
  "name": "Final Edit",
  "cuts": [
    {"scene": "Stage", "camera": "Wide", "in": 1, "frames": 24},
    {"scene": "Stage", "camera": "Close", "in": 35, "frames": 48}
  ],
  "audio": [
    {"file": "dialogue.wav", "at": 29, "channel": 3, "volume": 0.9},
    {"file": "servo.wav", "at": 25, "channel": 2, "volume": 0.4}
  ]
}
```

```sh
blender --background --disable-autoexec stage.blend --python-exit-code 1 \
  --python /path/to/skill/scripts/studio_edit.py -- cuts.json edited.blend
python3 /path/to/skill/scripts/studio.py render edited.blend final.mp4 --scene-audio
```

Source in-points use actual Blender scene frames. The `frames` field is a duration. Audio paths are relative to the cut list. Sound placed on the same channel must fit between neighboring sound strips. Use the Video Sequencer for creative transitions, titles and further mix revisions.

## Integrated sample

```sh
python3 /path/to/skill/scripts/production_demo.py signal-08.blend
python3 /path/to/skill/scripts/studio.py proof signal-08.blend proofs --frames 15,31,57,68 --scale 40
python3 /path/to/skill/scripts/studio.py render signal-08.blend signal-08.mp4 --scene-audio
```

Signal / 08 is a reusable source for a compact stylized scout performance. Use the smaller Signal / 07 demo in [delivery](delivery.md) when testing the render runner without a visual edit.

Run `studio.py verify final.mp4 --quality` to inspect decoded frame count, cadence, resolution, black intervals, freeze candidates and audio peak or long silences. Compare the reported intervals with intentional holds and sound breaks. Review visual and performance criteria on the actual cut before claiming a quality improvement.
