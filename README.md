# DOMOTION ART

DOMOTION ART turns a topic into a 9:16, illustrated Egyptian Arabic explainer. It uses original editable art, layered motion, progressive Arabic captions, and locally synthesized sound effects. The agent writes the script and storyboard from the idea, and the bundled renderer exports the video.

## Use with an agent

Give a tool-enabled agent this repository link. Ask it to clone the repository, load [SKILL.md](SKILL.md) as the `domotion-art` skill, and follow it through rendering. Keep the full contents of the cloned directory together. An agent with native skill support can load the cloned directory through its usual skill installation workflow. An agent with shell and file tools can read the same instructions and run the renderer directly.

Example request:

> استخدم DOMOTION ART واعمل لي فيديو عن ليه القلم القريب من العين بيبان أكبر. عاوز الفيديو والكابشن العربي والسكريبت المصري الجاهز للتسجيل.

The standard output is a 1080×1920 MP4 at 30 fps, with burned-in Arabic captions, a separate SRT, and a timed Egyptian Arabic script. For an independent render, obtain Pillow with libraqm, FFmpeg with libx264 and AAC, and Python 3.10 or later. Ensure FFmpeg and ffprobe are on PATH.

## Render the included example

```sh
python -m pip install -r scripts/requirements.txt
python scripts/domotion.py validate references/example.json
python scripts/domotion.py render references/example.json --out output/domotion-art.mp4
python scripts/domotion.py verify output/domotion-art.mp4 --storyboard references/example.json
```

Add `--resolution preview` for a 540×960 draft at 30 fps.

## Production examples

The [episode library](references/production.md) includes near/far perspective, a hinged clothespin, and condensation on a glass. These use animated traces attached to moving artwork, hinge pivots, exterior-to-interior reveals, and a numbered recap. Inspect a draft by running:

```sh
python scripts/domotion.py render references/episodes/perspective.json --resolution preview --out output/perspective-preview.mp4
python scripts/review.py references/episodes/perspective.json output/perspective-preview.mp4 --out output/perspective-review
```

## Set your visual identity

Videos are unbranded by default. To apply your identity, save a `brand.json` with your name, logo path, placement, and palette, then pass `--brand brand.json` on each render. Keep the logo file next to the configuration or reference its local path. See the [branding fields and example](references/storyboard.md#branding).

## Add an Egyptian Arabic recording

The rendering pipeline runs locally. Supply a finished WAV, M4A or MP3 and timestamped words from the recording provider, or use a locally installed faster-whisper model to estimate the timings:

```sh
python scripts/domotion.py align storyboard.json --voice voice.wav --timestamps words.json --out aligned.json
python scripts/domotion.py render aligned.json --voice voice.wav --out output/domotion-art-final.mp4
```

See [storyboard.json format](references/storyboard.md) and [visual direction](references/visual-direction.md). Assets and fonts remain beside the skill so layout and shaping are consistent across installations.
