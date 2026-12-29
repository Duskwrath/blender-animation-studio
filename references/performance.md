# Performance, physics and audio

- Use a stable armature with named deform joints, control conventions, joint limits and tested retarget mapping. Keep actions reusable and avoid modifying a source action shared by other shots. Favor FK for clean arcs and IK or explicit world-space anchoring for planted limbs. Check the solved pose with the evaluated rig at contact frames.
- Block extremes and contact poses on stepped keys and check silhouette and screen direction before polishing curves. For steps, runs and dance, align weight transfer and ground contact, then add rotation through the hips and secondary overlap. Review several frames on either side of a planted contact. Check pole flips, bone stretch, sliding, and prop penetration in evaluated poses and camera views.
- Record or synthesize the actual voice first when timing is important. Use time-coded phoneme/viseme data from the selected speech alignment tool when available, map it to shape keys or controls, and check closures and stressed syllables on the final waveform. Use an amplitude-driven jaw only for stylized indicator mouths or previs, and describe that approximation. Review with sound at normal speed. For narration use an available speech tool suited to the language or user-provided audio, and keep the final edited narration as a reusable source when permitted.
- Anchor foley to contact frames and normalize the final mix with dialogue intelligibility in mind. Preserve separate tracks as needed. Use the Sound plugin by default for original music if requested or added. Use authorized user-provided audio in accordance with the request.
- Keyframe action where timing and framing dominate. Simulate where collision, gravity, cloth, or particles drive the visible result. Set real scale, substeps, collision thickness, and warm-up, cache or bake once in the approved frame range, and reopen the file to check the cache. Check contacts, tunneling, exploding meshes, seams and dependencies. Test the difficult physical interaction in isolation before combining it with shot lighting and cameras.

## Apply time-coded visemes

Convert the final edited dialogue to Rhubarb JSON or the same `mouthCues` format with seconds in `start` and `end`, and a code in `value`. Use a clean set of relative mouth shape keys. The helper writes a separate .blend and does not add or replace the audio track. Line up dialogue on the same origin frame.

```sh
blender --background --disable-autoexec character.blend --python-exit-code 1 \
  --python /path/to/skill/scripts/cue_to_keys.py -- Face dialogue.json synced.blend --origin 48
```

The default shape keys are `viseme_A` to `viseme_H`, with resting mouth `X` leaving their weights at zero. Supply `--mapping visemes.json` for a rig's existing names. This JSON maps cue codes to shape-key names or null for the neutral pose. For faces whose shape keys already have lip animation, preserve the original animation separately before running the helper. Review the resulting curves and visual speech against the actual audio.
