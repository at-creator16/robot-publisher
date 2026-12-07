"""Voiceover: per-sentence Kokoro TTS -> one track + timing data for captions/scenes."""
import json, os, re
import numpy as np
import soundfile as sf

SR = 24000
GAP = 0.12        # pause between sentences in a scene
SCENE_GAP = 0.30  # pause between scenes
LEAD_IN = 0.15


def _trim(a, thr=0.004):
    idx = np.where(np.abs(a) > thr)[0]
    if len(idx) == 0:
        return a
    s = max(0, idx[0] - int(0.02 * SR)); e = min(len(a), idx[-1] + int(0.05 * SR))
    return a[s:e]


def synth(script, model_dir, out_dir):
    from kokoro_onnx import Kokoro
    k = Kokoro(os.path.join(model_dir, "kokoro-v1.0.onnx"), os.path.join(model_dir, "voices-v1.0.bin"))
    voice, speed = script.get("voice", "am_michael"), script.get("speed", 1.05)
    pieces = [np.zeros(int(LEAD_IN * SR), np.float32)]
    t = LEAD_IN
    timeline = []
    for si, sc in enumerate(script["scenes"]):
        scene = {"type": sc["type"], "start": t, "sentences": []}
        caps = sc.get("captions", sc["narration"])
        for j, (say, cap) in enumerate(zip(sc["narration"], caps)):
            a, sr = k.create(say, voice=voice, speed=speed, lang="en-us")
            assert sr == SR
            a = _trim(a.astype(np.float32))
            d = len(a) / SR
            scene["sentences"].append({"text": cap, "start": t, "end": t + d})
            pieces.append(a); t += d
            g = GAP if j < len(sc["narration"]) - 1 else SCENE_GAP
            pieces.append(np.zeros(int(g * SR), np.float32)); t += g
        scene["end"] = t
        timeline.append(scene)
    timeline[-1]["end"] += 1.2  # hold outro
    pieces.append(np.zeros(int(1.2 * SR), np.float32))
    audio = np.concatenate(pieces)
    audio = audio / (np.max(np.abs(audio)) + 1e-9) * 0.89
    os.makedirs(out_dir, exist_ok=True)
    sf.write(os.path.join(out_dir, "voice.wav"), audio, SR)
    with open(os.path.join(out_dir, "timeline.json"), "w") as f:
        json.dump(timeline, f, indent=1)
    return timeline


def caption_chunks(timeline, max_chars=10, max_words=2):
    """Split each sentence into short chunks, timed proportionally by characters."""
    out = []
    for sc in timeline:
        for s in sc["sentences"]:
            words = s["text"].split()
            chunks, cur = [], []
            for w in words:
                trial = " ".join(cur + [w])
                if cur and (len(trial) > max_chars or len(cur) >= max_words):
                    chunks.append(cur); cur = []
                cur.append(w)
                if re.search(r"[,.!?]$", w):
                    chunks.append(cur); cur = []
            if cur:
                chunks.append(cur)
            weights = [sum(len(w) + 1 for w in c) + (3 if re.search(r"[,.!?]$", c[-1]) else 0) for c in chunks]
            tot = sum(weights); t = s["start"]; dur = s["end"] - s["start"]
            for c, wgt in zip(chunks, weights):
                d = dur * wgt / tot
                out.append({"words": c, "start": t, "end": t + d})
                t += d
    return out
