"""Render one episode: episode.json (+ optional scenes.py) -> voice -> music/sfx -> frames -> MP4.

Usage:
  python studio/render.py episodes/tre/microwave [--models models] [--out out] [--reuse-voice] [--previews]

Outputs in out/<channel>-<slug>/: <slug>.mp4 (1080x1920, 30 fps), cover.png, timeline.json, voice.wav, mix.wav
"""
import argparse, importlib.util, json, os, subprocess, sys, zlib
import numpy as np
import soundfile as sf

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
from pixel import *  # noqa
import tts, music
from blocks import SCENES

FPS = 30


def load_channel(cid):
    return json.load(open(os.path.join(ROOT, "channels.json")))[cid]


def load_episode(ep_dir):
    ep = json.load(open(os.path.join(ep_dir, "episode.json")))
    custom = os.path.join(ep_dir, "scenes.py")
    if os.path.exists(custom):
        spec = importlib.util.spec_from_file_location(f"ep_{ep['channel']}_{ep['slug']}", custom)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)  # registers its @scene functions into SCENES
    missing = [s["type"] for s in ep["scenes"] if s["type"] not in SCENES]
    if missing:
        raise SystemExit(f"unknown scene types in {ep_dir}: {missing}")
    return ep


def draw_title(d, title):
    tw = text_width(d, title)
    block(d, (W - tw) // 2 - 5, 20, tw + 10, 13, (24, 24, 40), outline=True)
    text(d, title, W // 2, 23, WHITE, outline=None)


def draw_caption(d, chunk, t):
    words = chunk["words"]
    dur = chunk["end"] - chunk["start"]
    weights = np.cumsum([len(w) + 1 for w in words]); weights = weights / weights[-1]
    prog = (t - chunk["start"]) / dur
    active = int(np.searchsorted(weights, prog))
    line = " ".join(words)
    pop = -2 if t - chunk["start"] < 0.07 else 0
    x = W // 2 - text_width(d, line.upper(), F16) // 2
    y = 228 + pop
    for i, w in enumerate(words):
        col = YELLOW if i == active else WHITE
        ww = text_width(d, w.upper(), F16)
        text(d, w.upper(), x, y, col, font=F16, center=False, ow=2)
        x += ww + text_width(d, " ", F16)


def build_audio(ep, timeline, voice_path, out_dir):
    total = timeline[-1]["end"]
    m = ep.get("music", {})
    bed = music.chiptune(total, bpm=m.get("bpm", 112), seed=m.get("seed", zlib.crc32(ep["slug"].encode()) % 1000))
    sf.write(os.path.join(out_dir, "music.wav"), bed, music.SR)
    sfx = np.zeros(int(total * music.SR) + music.SR, np.float32)

    def put(sig, at):
        i = max(0, int(at * music.SR)); j = min(len(sfx), i + len(sig)); sfx[i:j] += sig[: j - i]
    put(music.sfx_ding() * 0.6, 0.0)
    for sc in timeline[1:]:
        put(music.sfx_whoosh() * 0.5, sc["start"] - 0.12)
        put(music.sfx_blip() * 0.25, sc["start"])
    put(music.sfx_ding() * 0.6, timeline[-1]["start"] + 0.2)
    sf.write(os.path.join(out_dir, "sfx.wav"), sfx[: int(total * music.SR)], music.SR)
    mix = os.path.join(out_dir, "mix.wav")
    subprocess.run([
        "ffmpeg", "-y", "-loglevel", "error", "-i", voice_path, "-i", os.path.join(out_dir, "music.wav"),
        "-i", os.path.join(out_dir, "sfx.wav"), "-filter_complex",
        "[0:a]aresample=44100,asplit=2[v][vk];"
        f"[1:a]volume={m.get('volume', 0.22)}[m];[m][vk]sidechaincompress=threshold=0.03:ratio=5:attack=15:release=350[md];"
        "[2:a]volume=0.8[s];[v][md][s]amix=inputs=3:normalize=0:duration=longest,"
        "loudnorm=I=-14:TP=-1.5:LRA=11[out]",
        "-map", "[out]", "-ar", "44100", mix], check=True)
    return mix


def frame_at(ep, channel, timeline, chunks, t, ci=0):
    si = next((i for i, s in enumerate(timeline) if s["start"] <= t < s["end"]), len(timeline) - 1)
    if t < timeline[0]["start"]:
        si = 0
    sc = timeline[si]
    lt = t - sc["start"]
    ctx = {"dur": sc["end"] - sc["start"],
           "sent": [(s["start"] - sc["start"], s["end"] - sc["start"]) for s in sc["sentences"]],
           "params": ep["scenes"][si].get("params", {}), "channel": channel}
    img, d = new_canvas()
    SCENES[sc["type"]](img, d, max(0.0, lt), ctx)
    d = ImageDraw.Draw(img); d.fontmode = "1"
    if sc["type"] != "outro":
        draw_title(d, ep["title"])
    while ci < len(chunks) - 1 and t >= chunks[ci]["end"]:
        ci += 1
    ch = chunks[ci]
    if ch["start"] <= t < ch["end"] + 0.15 and sc["type"] != "outro":
        draw_caption(d, ch, t)
    if si > 0 and lt < 0.2:
        pixel_dissolve(img, 1 - lt / 0.2, seed=si)
    return img, ci


def render(ep, channel, timeline, chunks, audio, out_mp4, preview_dir=None):
    total = timeline[-1]["end"]
    cmd = ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
           "-r", str(FPS), "-i", "-", "-i", audio,
           "-vf", f"scale={W*SCALE}:{H*SCALE}:flags=neighbor", "-c:v", "libx264", "-preset", "medium",
           "-crf", "16", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k", "-shortest",
           "-movflags", "+faststart", out_mp4]
    p = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    ci = 0
    for f in range(int(total * FPS)):
        img, ci = frame_at(ep, channel, timeline, chunks, f / FPS, ci)
        if preview_dir and f % (FPS * 2) == 0:
            img.resize((W * 3, H * 3), Image.NEAREST).save(os.path.join(preview_dir, f"f{f:05d}.png"))
        p.stdin.write(img.tobytes())
    p.stdin.close(); p.wait()
    assert p.returncode == 0, "ffmpeg failed"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("episode")
    ap.add_argument("--models", default=os.path.join(ROOT, "models"))
    ap.add_argument("--out", default=os.path.join(ROOT, "out"))
    ap.add_argument("--reuse-voice", action="store_true")
    ap.add_argument("--previews", action="store_true")
    a = ap.parse_args()
    ep = load_episode(a.episode)
    channel = dict(load_channel(ep["channel"]), id=ep["channel"])
    ep.setdefault("voice", channel["voice"]); ep.setdefault("speed", channel.get("speed", 1.08))
    out = os.path.join(a.out, f"{ep['channel']}-{ep['slug']}"); os.makedirs(out, exist_ok=True)
    prev = None
    if a.previews:
        prev = os.path.join(out, "preview"); os.makedirs(prev, exist_ok=True)
    tl_path = os.path.join(out, "timeline.json")
    if a.reuse_voice and os.path.exists(tl_path):
        timeline = json.load(open(tl_path))
    else:
        timeline = tts.synth(ep, a.models, out)
    chunks = tts.caption_chunks(timeline)
    audio = build_audio(ep, timeline, os.path.join(out, "voice.wav"), out)
    mp4 = os.path.join(out, f"{ep['slug']}.mp4")
    render(ep, channel, timeline, chunks, audio, mp4, prev)
    cover_t = ep.get("cover_time", 1.5)
    img, _ = frame_at(ep, channel, timeline, chunks, cover_t)
    img.resize((W * SCALE, H * SCALE), Image.NEAREST).save(os.path.join(out, "cover.png"))
    dur = timeline[-1]["end"]
    json.dump({"mp4": mp4, "duration": round(dur, 2), "cover_time": cover_t}, open(os.path.join(out, "render.json"), "w"))
    print(f"done {mp4} {dur:.1f}s")
    if not 20 <= dur <= 60:
        print(f"WARNING: duration {dur:.1f}s is outside the 35-50s target", file=sys.stderr)


if __name__ == "__main__":
    main()
