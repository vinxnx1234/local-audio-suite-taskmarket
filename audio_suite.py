#!/usr/bin/env python3
"""Local Audio Suite - offline, stdlib-only (Python 3.11+). Taskmarket TSK-B66APA6J.
Pipelines: text->speech-placeholder WAV, prompt->loopable music WAV, prompt->SFX WAV.
Batch JSON/CSV in, WAVs + manifest.json out. No network/API keys/model weights.
TTS is the small/mock path for offline CI; swap synth_speech for a locally installed,
commercially licensed model (e.g. Piper, MIT) behind the same interface. No voice cloning.
Full README, samples and tests: https://gist.github.com/vinxnx1234/fdc84c9162aed09401f7955368d5b2a3
"""
import argparse, csv, hashlib, json, math, random, struct, sys, time, wave
from pathlib import Path
SR = 44100
LICENSE = "MIT (this code); no model weights bundled"
def clamp(x): return max(-1.0, min(1.0, x))
def write_wav(path, samples):
    path.parent.mkdir(parents=True, exist_ok=True)
    frames = b"".join(struct.pack("<h", int(clamp(s) * 32767)) for s in samples)
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR); w.writeframes(frames)
def loudness_dbfs(samples):
    if not samples: return -120.0
    rms = math.sqrt(sum(s * s for s in samples) / len(samples))
    return 20 * math.log10(rms) if rms > 0 else -120.0
def normalize(samples, target_lufs=-14.0):
    before = loudness_dbfs(samples); gain = 10 ** ((target_lufs - before) / 20)
    peak = max((abs(s) for s in samples), default=0) * gain
    if peak > 0.98: gain *= 0.98 / peak
    out = [clamp(s * gain) for s in samples]
    return out, round(before, 2), round(loudness_dbfs(out), 2)
def tone(freq, dur, vol=0.5, kind="sine", seed=0):
    n = int(SR * dur); rnd = random.Random(seed); out = []
    for i in range(n):
        t = i / SR; env = min(1.0, i / (SR * 0.01)) * min(1.0, (n - i) / (SR * 0.05))
        if kind == "noise": v = rnd.uniform(-1, 1)
        elif kind == "saw": v = 2 * ((freq * t) % 1) - 1
        else: v = math.sin(2 * math.pi * freq * t) + 0.3 * math.sin(4 * math.pi * freq * t)
        out.append(vol * env * v / 1.3)
    return out
def synth_speech(text, seed=0):
    rnd = random.Random(seed); out = []
    for ch in text:
        if ch == " ": out += [0.0] * int(SR * 0.09); continue
        f0 = 95 + (ord(ch.lower()) % 12) * 7 + rnd.uniform(-4, 4)
        dur = 0.16 if ch in "aeiouAEIOU" else 0.09
        seg = tone(f0, dur, 0.55, seed=seed + ord(ch))
        formant = tone(f0 * 3.1, dur, 0.18, seed=seed)
        out += [a + b for a, b in zip(seg, formant)]
    return out or tone(120, 0.3)
SCALES = {"calm": [261.63, 329.63, 392.0, 493.88], "bright": [293.66, 369.99, 440.0, 554.37], "dark": [220.0, 261.63, 311.13, 392.0], "default": [261.63, 311.13, 392.0, 466.16]}
def synth_music(prompt, seed=0, duration=20.0):
    key = next((k for k in SCALES if k in prompt.lower()), "default")
    notes = SCALES[key]; rnd = random.Random(seed)
    bar = 2.0; bars = max(1, round(duration / bar)); out = [0.0] * int(SR * bar * bars)
    for b in range(bars):
        for f in [notes[(b + i) % len(notes)] for i in (0, 2)]:
            seg = tone(f, bar, 0.22, seed=seed + b)
            for i, v in enumerate(seg): out[b * int(SR * bar) + i] += v
        for step in range(4):
            seg = tone(notes[rnd.randrange(len(notes))] * 2, 0.45, 0.16, seed=seed + step)
            start = b * int(SR * bar) + step * int(SR * 0.5)
            for i, v in enumerate(seg):
                if start + i < len(out): out[start + i] += v
    fade = int(SR * 0.25)
    for i in range(fade):
        w = i / fade; out[i] = out[i] * w + out[-fade + i] * (1 - w)
    return out[:-fade]
def synth_sfx(prompt, seed=0, duration=1.5):
    p = prompt.lower()
    if "whoosh" in p or "wind" in p: return tone(0, duration, 0.5, "noise", seed)
    if "click" in p or "pop" in p: return tone(880, 0.12, 0.6, seed=seed)
    if "alarm" in p or "beep" in p: return tone(1046, duration, 0.4, "saw", seed)
    if "rain" in p: return tone(0, duration, 0.3, "noise", seed + 7)
    return tone(440 + seed % 220, duration, 0.45, seed=seed)
def run_job(job, outdir, target_lufs):
    kind = job.get("kind", "tts"); text = job.get("text") or job.get("prompt", "")
    seed = int(job.get("seed", 0)); dur = float(job.get("duration", 20 if kind == "music" else 1.5))
    t0 = time.time()
    if kind == "tts": raw, model = synth_speech(text, seed), "mock-formant-tts (stdlib, MIT)"
    elif kind == "music": raw, model = synth_music(text, seed, dur), "procedural-chords (stdlib, MIT)"
    elif kind == "sfx": raw, model = synth_sfx(text, seed, dur), "procedural-sfx (stdlib, MIT)"
    else: raise ValueError(f"unknown kind: {kind}")
    samples, before, after = normalize(raw, target_lufs)
    name = job.get("output") or f"{kind}_{hashlib.sha1(text.encode()).hexdigest()[:8]}.wav"
    write_wav(outdir / name, samples)
    return {"input": text, "kind": kind, "model": model, "seed": seed, "duration_s": round(len(samples) / SR, 3), "license": LICENSE, "loudness_before_dbfs": before, "loudness_after_dbfs": after, "target_lufs": target_lufs, "output": name, "runtime_s": round(time.time() - t0, 3)}
def load_batch(path):
    p = Path(path)
    if p.suffix == ".csv":
        with p.open(newline="") as f: return list(csv.DictReader(f))
    data = json.loads(p.read_text()); return data if isinstance(data, list) else data["jobs"]
def main(argv=None):
    ap = argparse.ArgumentParser(description="Local Audio Suite")
    ap.add_argument("batch"); ap.add_argument("-o", "--outdir", default="out")
    ap.add_argument("--target-lufs", type=float, default=-14.0)
    a = ap.parse_args(argv); outdir = Path(a.outdir); outdir.mkdir(parents=True, exist_ok=True)
    manifest = [run_job(j, outdir, a.target_lufs) for j in load_batch(a.batch)]
    (outdir / "manifest.json").write_text(json.dumps(manifest, indent=2))
    print(json.dumps(manifest, indent=2)); return 0
if __name__ == "__main__": sys.exit(main())
