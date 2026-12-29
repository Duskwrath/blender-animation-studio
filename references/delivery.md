# Render and delivery

The local runner needs Python 3, Blender, FFmpeg with libx264 and AAC, and ffprobe on PATH. It loads Blender without auto-running .blend scripts. Prepare or bake any required procedural effects from trusted source during the build.

Run from any directory, replacing paths, frame numbers, and scale as needed.

```sh
python3 /path/to/skill/scripts/studio.py proof shot.blend proof-frames --frames 1,24,72 --scale 50
python3 /path/to/skill/scripts/studio.py render shot.blend final.mp4 --scene-audio
python3 /path/to/skill/scripts/studio.py verify final.mp4
```

`proof` writes individually numbered PNGs to a new directory. `render` uses the saved scene's frame range by default, or accepts `--start` and `--end`. `--scale` replaces the saved resolution percentage. Use `--scene-audio` for a Blender timeline with audio or `--audio mixed.wav` to supply a mix aligned to the first output frame. Neither option is needed for silent delivery. Final H.264 dimensions must be even. The MP4 is published after decode and frame-count verification. Each run uses separate temporary image frames, so render expensive multi-shot work in separate shots or sections to limit rework. For effects driven by a cache, prepare and inspect the cache before using the delivery runner.

Play the output with audio and compare start, middle, and end against intent. The runner verifies decodability, frame count, frame rate, audio presence when requested, and dimensions. It cannot judge acting, camera, accurate lip sync, materials, or story clarity.

The included original 4-second sample builds a rigidly skinned robot, animated camera and emissive object in Blender. Its local demo voice needs eSpeak NG with English support. Run `python3 /path/to/skill/scripts/demo.py /path/to/new-output-directory` to build its editable source. The speech is a synthetic preview with an amplitude-driven LED mouth. Use the render command above on the generated `signal.blend` and listen to its packed timeline audio.
