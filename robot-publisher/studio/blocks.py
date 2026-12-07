"""Scene registry + reusable building blocks.

A scene renderer is fn(img, d, t, ctx) -> None, drawing one frame at local time t (seconds).
ctx keys:
  dur      scene duration (s)
  sent     [(start, end), ...] sentence times relative to the scene
  params   the scene's "params" dict from episode.json (may be empty)
  channel  the channel config dict from channels.json

Reusable blocks here are deliberately generic *ingredients* (counter, myth vs fact, comparison,
step list, outro). Every episode still needs its own hook and at least a few custom scenes in its
episodes/<channel>/<slug>/scenes.py: that is what keeps each video unique (YouTube's July 2026
policy demonetizes template-farm content).
"""
import math, random
from pixel import *

SCENES = {}


def scene(name):
    def deco(fn):
        SCENES[name] = fn
        return fn
    return deco


# ---------------------------------------------------------------- helpers

def sent_t(ctx, i):
    s = ctx["sent"]
    return s[min(i, len(s) - 1)][0]


def active_sentence(ctx, t):
    idx = 0
    for i, (a, _) in enumerate(ctx["sent"]):
        if t >= a:
            idx = i
    return idx


def label(d, s, y, color=YELLOW, t=None, appear=0.0, font=F8, x=None):
    if t is not None and t < appear:
        return
    bounce = 0
    if t is not None:
        k = (t - appear) / 0.25
        if k < 1:
            bounce = int(round((1 - back_out(k)) * -8))
    text(d, s, W // 2 if x is None else x, y + bounce, color, font=font)


def wrap(d, s, max_w=W - 16, font=F8):
    words, lines, cur = s.split(), [], ""
    for w in words:
        trial = (cur + " " + w).strip()
        if cur and text_width(d, trial, font) > max_w:
            lines.append(cur); cur = w
        else:
            cur = trial
    if cur:
        lines.append(cur)
    return lines


def para(d, s, y, color=WHITE, font=F8, line_h=11, t=None, appear=0.0, max_w=W - 16):
    for i, ln in enumerate(wrap(d, s, max_w, font)):
        label(d, ln, y + i * line_h, color, t=t, appear=appear + i * 0.08, font=font)


def steam(d, x, y, t, n=4, seed=0, color=(230, 230, 240)):
    rng = random.Random(seed)
    for i in range(n):
        ph = rng.random()
        k = (t * 0.8 + ph) % 1.0
        sx = x + rng.randint(-8, 8) + int(math.sin(t * 3 + i) * 2)
        sy = y - int(k * 22)
        if k < 0.9:
            c = mix(color, (120, 120, 140), k)
            d.rectangle([sx, sy, sx + 1, sy + 1], fill=c)


def confetti(d, t, seed=7, n=30):
    rng = random.Random(seed)
    for _ in range(n):
        x = rng.randint(0, W); sp = rng.uniform(20, 50); ph = rng.uniform(0, 400)
        y = int((ph + t * sp) % (H + 20)) - 10
        c = rng.choice([YELLOW, RED, CYAN, GREEN, ORANGE])
        d.rectangle([x, y, x + 2, y + 2], fill=c)


def bg(img, ctx, default=(40, 44, 70)):
    tile_bg(img, tuple(ctx.get("params", {}).get("bg", default)), tile=14)


def is_bio(ctx):
    return ctx.get("channel", {}).get("id") == "bip"


# ---------------------------------------------------------------- reusable blocks

@scene("big_number")
def big_number(img, d, t, ctx):
    """params: value (number), prefix, suffix, caption, sub, bg"""
    p = ctx.get("params", {})
    bg(img, ctx, (64, 120, 132))
    k = ease(clamp(t / 1.6))
    v = p.get("value", 100)
    shown = v * k
    s = f"{p.get('prefix', '')}{shown:,.0f}{p.get('suffix', '')}" if v >= 100 else f"{p.get('prefix', '')}{shown:.1f}{p.get('suffix', '')}"
    block(d, 10, 70, W - 20, 70, DARK, bevel=2)
    label(d, s, 92, YELLOW, font=F16)
    if p.get("caption"):
        para(d, p["caption"], 120, WHITE, t=t, appear=0.6)
    if p.get("sub"):
        para(d, p["sub"], 160, CYAN, t=t, appear=sent_t(ctx, 1))
    mascot(d, W // 2, 205, t, look=0, talk=True, coat=is_bio(ctx))


@scene("myth_fact")
def myth_fact(img, d, t, ctx):
    """params: myth, fact, bg. Sentence 0 = myth, sentence 1+ = fact."""
    p = ctx.get("params", {})
    bg(img, ctx, (60, 40, 70))
    tf = sent_t(ctx, 1)
    block(d, 10, 50, W - 20, 70, (80, 40, 50), bevel=2)
    label(d, "MYTH", 58, RED)
    para(d, p.get("myth", ""), 74, WHITE)
    if t > 0.5:
        k = clamp((t - 0.5) / 0.2)
        sz = int(lerp(30, 16, k))
        cx, cy = W - 30, 62
        d.line([cx - sz // 2, cy - sz // 2, cx + sz // 2, cy + sz // 2], fill=RED, width=3)
        d.line([cx - sz // 2, cy + sz // 2, cx + sz // 2, cy - sz // 2], fill=RED, width=3)
    if t >= tf:
        block(d, 10, 132, W - 20, 78, (40, 80, 56), bevel=2)
        label(d, "FACT", 140, GREEN, t=t, appear=tf)
        para(d, p.get("fact", ""), 156, WHITE, t=t, appear=tf + 0.15)


@scene("compare")
def compare(img, d, t, ctx):
    """params: a {label, value, color?}, b {label, value, color?}, unit, title, bg. Bars grow."""
    p = ctx.get("params", {})
    bg(img, ctx, (36, 52, 80))
    a, b = p.get("a", {"label": "A", "value": 1}), p.get("b", {"label": "B", "value": 2})
    mx = max(a["value"], b["value"]) or 1
    if p.get("title"):
        para(d, p["title"], 46, YELLOW)
    base = 196
    for i, (item, x, delay) in enumerate([(a, 40, 0.2), (b, 110, sent_t(ctx, 1) if len(ctx["sent"]) > 1 else 0.8)]):
        k = ease(clamp((t - delay) / 0.9))
        h = int(110 * item["value"] / mx * k)
        col = tuple(item.get("color", [CYAN, ORANGE][i]))
        if h > 0:
            block(d, x, base - h, 30, h, col, bevel=1)
        text(d, item["label"], x + 15, base + 6, WHITE)
        if k > 0.95:
            text(d, f"{item['value']:g}{p.get('unit', '')}", x + 15, base - h - 12, col)
    d.line([20, base, W - 20, base], fill=WHITE)


@scene("steps")
def steps(img, d, t, ctx):
    """params: title, items [str]. Item i appears with sentence i (or evenly if fewer sentences)."""
    p = ctx.get("params", {})
    bg(img, ctx, (44, 60, 52))
    items = p.get("items", [])
    if p.get("title"):
        label(d, p["title"], 46, YELLOW)
    n = max(1, len(items))
    for i, it in enumerate(items):
        at = sent_t(ctx, i) if len(ctx["sent"]) >= n else ctx["dur"] * i / n
        if t < at:
            continue
        y = 66 + i * 30
        block(d, 10, y, 20, 20, YELLOW, bevel=1)
        text(d, str(i + 1), 20, y + 6, INK, outline=None)
        lines = wrap(d, it, W - 50)
        for j, ln in enumerate(lines[:2]):
            text(d, ln, 36, y + 2 + j * 10, WHITE, center=False)


@scene("outro")
def outro(img, d, t, ctx):
    """Channel-aware outro. Loop-friendly: keep narration short."""
    ch = ctx.get("channel", {})
    bio = is_bio(ctx)
    tile_bg(img, (88, 60, 140) if bio else (64, 120, 132), tile=14)
    confetti(d, t, seed=17 if bio else 7)
    label(d, "FOLLOW", 70, YELLOW, t=t, appear=0.1, font=F16)
    label(d, "FOR MORE", 92, WHITE, t=t, appear=0.35, font=F16)
    label(d, ch.get("outro_tagline", "HOW STUFF WORKS"), 118, CYAN, t=t, appear=0.6)
    mascot(d, W // 2, 168, t, look=0, talk=t < ctx["sent"][0][1], coat=bio)
    if int(t * 3) % 2 == 0:
        text(d, "v", W // 2, 200, YELLOW)
