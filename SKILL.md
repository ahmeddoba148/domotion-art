---
name: domotion-art
description: Create reference-style 9:16 Egyptian Arabic illustrated motion explainers from a short topic or source, with original flat artwork, layered motion, Arabic captions, local sound effects, and a finished MP4. Use again to synchronize a supplied narration recording.
---

# DOMOTION ART

Turn the user's topic into a rendered vertical episode. Read [visual direction](references/visual-direction.md), then [storyboard format](references/storyboard.md). Use [the example](references/example.json) to see the complete executable format. Give the user Arabic output by default. Egyptian speech is supplied as an optional audio file. Start with an unbranded video and add only the visual identity the user provides.

## Produce an episode

1. Work in a new output directory. Resolve the skill directory for the commands below. Check Python 3.10+, Pillow with libraqm, FFmpeg and ffprobe. Install the listed Python dependency if needed. Use a local Python environment when available.
2. Work from the idea or supplied source. Translate source material into natural spoken Egyptian Arabic. Preserve names, figures and meaning. Verify specialized factual claims before committing them to the script. Make fiction legible as fiction.
3. Draft the narration and picture together. Start with a recognizable situation and a visible change that makes the question meaningful. Build a cause-and-effect chain, show a familiar analogy when it clarifies a mechanism, and close with a numbered visual recap. Aim for 75–110 seconds by default, following the user's requested duration when given. For a brief demo without a specified duration, use 20–35 seconds.
4. Author a complete `storyboard.json`. Draw subject-specific elements with editable primitive layers and use the built-in characters and props where useful. Reuse the same object geometry and colors across views. Give each beat its own action inside the artwork. Choose accents and motion cues based on the words the user will actually hear.
5. Run the renderer. It writes the MP4, a separate Arabic SRT and the timed Egyptian script. Keep the storyboard beside them for later editing or voice import.

```sh
python "<skill>/scripts/domotion.py" validate storyboard.json
python "<skill>/scripts/domotion.py" render storyboard.json --out domotion-art.mp4
python "<skill>/scripts/domotion.py" verify domotion-art.mp4 --storyboard storyboard.json
```

Use `--resolution preview` for fast drafting and the default full resolution for delivery. Inspect the first frame, the first visible change, midpoint diagrams, any overlap during changes and the final recap. Correct clipped art, unreadable lettering, idle passages, accidental blank frames, broken continuity and effects without an on-screen cause. Render the corrected file and link the actual outputs.

## Apply the user's brand

Use the user's own name, logo, color values and preferred corner. Put those choices in a reusable `brand.json` and pass `--brand brand.json` at render time, including on a later render with narration. An empty or omitted brand leaves the video unbranded by default. Keep the reference source's channel marks, signature title cards and watermarks out of the artwork. See [brand options](references/storyboard.md#branding).

## Add supplied narration

Use exact per-word timestamps when the recording supplier provides them. Otherwise use a local faster-whisper model and check imperfect matches. The original written captions remain authoritative. Word-linked animation keys and scene boundaries follow the aligned output. Reject a materially different recording rather than presenting guessed timing as exact.

```sh
python "<skill>/scripts/domotion.py" align storyboard.json --voice narration.wav --timestamps words.json --out aligned.json
python "<skill>/scripts/domotion.py" render aligned.json --voice narration.wav --out domotion-art-final.mp4
```

For local recognition replace `--timestamps words.json` with `--model /path/to/local/faster-whisper-model` and install `faster-whisper` in the same Python environment. Use a separately supplied instrumental bed with `--music` when requested. See [timing and examples](references/storyboard.md).
