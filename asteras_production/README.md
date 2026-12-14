# ASTERAS Cinematic Explainer — Production Package

## What this is
A working, data-driven cinematic video production pipeline built around the real `asteras.MP3` voiceover (fetched from the specified GitHub source). It renders a 1080x1920 (9:16) dark+yellow documentary-style explainer with the original audio preserved.

## Current deliverable (rendered)
- **Final render (draft, audio-synced):** `output/asteras_cinematic_explainer_final.mp4`
- Specs: 1080x1920, 9:16, 30fps, H.264 High, AAC 192kbps, 33.2s, original voiceover preserved.

## Why this is a draft (honest)
The narration could not be transcribed in this sandbox (network allowlist blocks HuggingFace model downloads and GitHub release-asset CDN redirects). Because the actual spoken words are unknown, the video cannot yet satisfy "every meaningful sentence visually explained by its meaning". The system is built and the real audio is synced; the missing input is the transcript.

## How to produce the final sentence-mapped version
1. Provide the transcript (verbatim or sentence-by-sentence). 
2. Fill `docs/transcript_timestamps.json` and `docs/sentence_to_visual_coverage.md`.
3. Update `src/scene_plan.json` with one scene per meaningful sentence/beat (type: `title|statement|image_focus|explainer|outro`), including `image`, `headline`, `body`, `label`, `steps` as needed.
4. Render:
   ```bash
   /tmp/venv/bin/python src/compose.py src/scene_plan.json output/asteras_cinematic_explainer_final.mp4
   ```

## Project structure
```
asteras_production/
  audio/          original + trimmed voiceover
  src/            render engine, composer, scene plans, SFX generator
  blender/        bpy script for cinematic 3D title scene
  sfx/            original synthesized SFX (wav)
  docs/           report, storyboard, coverage table, transcript, QC, credits
  output/         rendered MP4(s)
  assets/         (for real photos/logos/PNGs once transcript is mapped)
  research/       (for source notes once transcript is mapped)
```

## Visual identity
- Deep charcoal `#101113` / near-black `#080A0D`
- Primary yellow `#FFD329` (key accent), amber `#D99A16`
- Soft white `#F3F1E8` text, muted grey `#85878B`
- Cinematic grain + vignette (ffmpeg), dark grade, no permanent top header

## Source code
- `src/render_engine.py` — drawing/compositing primitives (palette, typography, Ken Burns, glow, particles, cinematic grade)
- `src/compose.py` — scene-based renderer + ffmpeg encode
- `src/generate_sfx.py` — original SFX synthesis
- `src/scene_plan_draft.json` — draft timing plan
- `blender/asteras_title_scene.py` — Blender bpy cinematic title scene
