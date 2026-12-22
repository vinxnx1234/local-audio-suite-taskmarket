# Local Audio Suite

Taskmarket task TSK-B66APA6J. Offline-first audio pipeline: text-to-speech WAV, loopable background-music WAV, short SFX WAV from one CLI (`audio_suite.py`). Python 3.11+ stdlib only; no network, API keys, paid services, or model downloads.

## Models and licenses
- TTS: `mock-formant-tts`, the small/mock model path implemented here (MIT), so tests/CI run offline without large weights. Production: swap `synth_speech` for a locally installed commercially licensed model behind the same interface, e.g. Piper (MIT code; verify each voice license before commercial use). No non-commercial weights bundled/required.
- Music: `procedural-chords` (MIT). Seeded pads + arpeggio, crossfaded loop point.
- SFX: `procedural-sfx` (MIT). Keywords: whoosh/wind, click/pop, alarm/beep, rain.
- Voice cloning: NOT offered; never clone a third party without documented consent.

## Hardware / runtime / loudness
Ordinary CPU, no GPU. Per-job runtime recorded in manifest. Outputs normalized toward -14 LUFS (`--target-lufs`, RMS proxy, peak ceiling 0.98); before/after in `manifest.json`.

## Samples - exact commands
Create `batch.json`:

```json
[
 {"kind":"tts","text":"Welcome to the local audio suite.","seed":1,"output":"sample_tts.wav"},
 {"kind":"music","text":"calm background loop","seed":2,"duration":20,"output":"sample_music_loop.wav"},
 {"kind":"sfx","text":"whoosh","seed":3,"duration":1.5,"output":"sample_sfx_whoosh.wav"},
 {"kind":"sfx","text":"click pop","seed":4,"duration":0.5,"output":"sample_sfx_click.wav"}
]
```

```bash
python3 audio_suite.py batch.json -o out --target-lufs -14
```

Outputs: short TTS WAV, 20s loopable music WAV, two SFX WAVs, and `out/manifest.json` (input, model, seed, duration, license, loudness before/after, runtime). CSV batches accepted too.

Tests and full copy: https://gist.github.com/vinxnx1234/fdc84c9162aed09401f7955368d5b2a3
