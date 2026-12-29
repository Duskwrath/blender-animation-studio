---
name: blender-animation-studio
description: Direct and deliver editable 3D films in Blender with humanoid auto-rigging, motion clips, phoneme lip sync, voiceover, foley, sequencer edits, rendering and quality checks. Use for 3D character shots, product CGI, documentary visualizations and cinematic animation.
---

# Blender Animation Studio

Use Blender and the requested assets to produce the shot. Match the reference standard at the final shot scale. Evaluate camera, lighting, material, silhouette, timing, and physical contact separately so a weak shot has a specific next revision.

## Direct the shot

- Translate the brief into visible actions, cut points and a focal subject. For multiple shots, write a frame-indexed shot list and share persistent assets, scale, and continuity anchors. For a documentary reconstruction carry evidence and uncertainty into the shot design. When illustrating a real process, separate exaggeration for legibility from established observations.
- Build the hardest action and most important shot first. Use simple proxy geometry for timing, then review two distinct framings or lighting treatments where the brief leaves them open. Protect the same character design through outfits, angles and lighting changes. Work in the final aspect ratio from the first camera preview.
- Use [scene craft](references/scene-craft.md) for environments, product CGI, lighting, and final image review. Use [performance and audio](references/performance.md) for rigs, walking, running, dancing, lip sync, physics and sound.

## Automate repeated production work

Use [production automation](references/automation.md) for auto-rigging, original motion actions, timestamped voice and facial keys, procedural effects, or editable cuts and mixes. Use the production example to check the full pipeline on the installed Blender. Match the methods to the subject. For example use rigid weights on mechanical body parts, inspect blended weights on a deforming character, and choose a natural voice source when a synthetic demo voice would hurt the performance.

## Build and check

1. Check the installed Blender and FFmpeg versions and available render devices. Use the documented Blender API for that version when uncertain. Select EEVEE for fast proofs or shots it handles well. Choose Cycles when the shot benefits from its light transport. Profile a representative frame on the actual device before spending on a sequence.
2. Preserve the source on revision, keep materials, cameras, rigs, and actions editable, and save a named .blend in the project. Collect or pack permitted dependencies, verify them from the delivery location, and include external simulation or footage dependencies when essential.
3. Render the widest, defining close-up and highest-risk motion frames, then play a low-resolution preview at intended speed. Watch for clipping, focus jumps, light or simulation flicker, poses that flatten in camera, slips at planted feet or hands, and mouth timing against the actual audio. Correct the visible issue and check the revised section before full render.
4. Match resolutions, frame ranges, and audio with the final scene. Use [render and delivery](references/delivery.md) for the local helpers, file verification, and an executable sample. Deliver a playable video, editable .blend, essential sources, and the checks you performed. When asked to exceed a previous workflow's quality, use an equivalent cut, reference, or agreed criteria and report observed differences. If no equivalent cut exists, validate the candidate on its own and state the extent of the comparison.
