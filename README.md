# Blender Animation Studio

A Codex skill for producing editable 3D films in Blender. It covers shot planning, humanoid rigging, animation, facial cues, voiceover, sound effects, sequencer edits, rendering and output verification.

## Setup

Install Blender 5, Python 3, and FFmpeg with libx264, AAC and ffprobe. Add the skill to Codex:

```sh
git clone https://github.com/Duskwrath/blender-animation-studio.git ~/.codex/skills/blender-animation-studio
```

Invoke `$blender-animation-studio` in Codex. Read the [skill instructions](SKILL.md) for the production workflow.

## Build and render the sample

Run these commands from the repository root. The sample uses the eSpeak NG shared library and its English voice for synthetic dialogue.

```sh
python3 scripts/production_demo.py /path/to/new/signal-08.blend
python3 scripts/studio.py proof /path/to/new/signal-08.blend /path/to/proofs --frames 15,31,57,68 --scale 40
python3 scripts/studio.py render /path/to/new/signal-08.blend /path/to/new/signal-08.mp4 --scene-audio
python3 scripts/studio.py verify /path/to/new/signal-08.mp4 --quality
```

Use [production automation](references/automation.md) for auto-rigging, the five bundled motion actions, timed facial cues, dialogue, foley and editable cut lists. Use [render and delivery](references/delivery.md) for format and quality checks. The auto-rigger targets upright humanoids. Synthesized voice languages depend on the installed eSpeak NG voices. Recording alignment uses PocketSphinx with an English transcript.
