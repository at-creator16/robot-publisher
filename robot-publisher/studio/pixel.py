"""Low-res pixel/voxel drawing helpers. Canvas is 180x320, upscaled 6x (nearest) to 1080x1920."""
import math, os, random
from PIL import Image, ImageDraw, ImageFont

W, H = 180, 320
SCALE = 6
_FONT_PATH = os.path.join(os.path.dirname(__file__), "..", "assets", "fonts", "PressStart2P.woff")
F8 = ImageFont.truetype(_FONT_PATH, 8)
F16 = ImageFont.truetype(_FONT_PATH, 16)

# Palette (original, limited)
INK = (12, 12, 24)
WHITE = (240, 240, 232)
YELLOW = (255, 214, 64)
ORANGE = (255, 140, 40)
RED = (226, 62, 60)
BLUE = (64, 128, 236)
CYAN = (90, 210, 230)
GREEN = (96, 200, 90)
METAL = (150, 158, 170)
DARK = (34, 36, 54)
COPPER = (196, 112, 60)
WOOD = (150, 96, 56)


def clamp(x, a=0.0, b=1.0):
    return max(a, min(b, x))


def lerp(a, b, t):
    return a + (b - a) * t


def mix(c1, c2, t):
    t = clamp(t)
    return tuple(int(lerp(a, b, t)) for a, b in zip(c1, c2))


def shade(c, f):
    """f>1 lighter, f<1 darker."""
    if f >= 1:
        return mix(c, (255, 255, 255), f - 1)
    return tuple(int(v * f) for v in c)


def ease(t):
    t = clamp(t)
    return t * t * (3 - 2 * t)


def back_out(t):
    t = clamp(t); s = 1.7
    t -= 1
    return t * t * ((s + 1) * t + s) + 1


def heat_color(v):
    """0 cold blue -> 1 hot red."""
    stops = [(0, (60, 110, 220)), (0.35, (120, 200, 230)), (0.6, (255, 214, 64)), (0.8, (255, 140, 40)), (1.0, (226, 62, 60))]
    v = clamp(v)
    for (a, ca), (b, cb) in zip(stops, stops[1:]):
        if v <= b:
            return mix(ca, cb, (v - a) / (b - a))
    return stops[-1][1]


def new_canvas(color=INK):
    img = Image.new("RGB", (W, H), color)
    d = ImageDraw.Draw(img)
    d.fontmode = "1"
    return img, d


def block(d, x, y, w, h, c, bevel=1, outline=True):
    """A voxel-ish block: base fill, light top/left, dark bottom/right, ink outline."""
    x, y, w, h = int(x), int(y), int(w), int(h)
    if w <= 0 or h <= 0:
        return
    d.rectangle([x, y, x + w - 1, y + h - 1], fill=c)
    if bevel and w > 2 and h > 2:
        hi, lo = shade(c, 1.25), shade(c, 0.7)
        for b in range(bevel):
            d.line([x + b, y + b, x + w - 1 - b, y + b], fill=hi)
            d.line([x + b, y + b, x + b, y + h - 1 - b], fill=hi)
            d.line([x + b, y + h - 1 - b, x + w - 1 - b, y + h - 1 - b], fill=lo)
            d.line([x + w - 1 - b, y + b, x + w - 1 - b, y + h - 1 - b], fill=lo)
    if outline:
        d.rectangle([x - 1, y - 1, x + w, y + h], outline=INK)


def disc(d, cx, cy, r, c, outline=INK, highlight=True):
    cx, cy, r = int(round(cx)), int(round(cy)), max(1, int(round(r)))
    d.ellipse([cx - r - 1, cy - r - 1, cx + r + 1, cy + r + 1], fill=outline)
    d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=c)
    if highlight and r >= 3:
        hr = max(1, r // 3)
        hx, hy = cx - r // 2, cy - r // 2
        d.rectangle([hx - hr // 2, hy - hr // 2, hx + hr // 2, hy + hr // 2], fill=shade(c, 1.4))


def text(d, s, x, y, fill=WHITE, font=F8, outline=INK, center=True, ow=1):
    bb = d.textbbox((0, 0), s, font=font)
    tw = bb[2] - bb[0]
    if center:
        x = x - tw // 2
    x, y = int(x), int(y)
    if outline is not None:
        for dx in range(-ow, ow + 1):
            for dy in range(-ow, ow + 1):
                if dx or dy:
                    d.text((x + dx, y + dy), s, font=font, fill=outline)
        d.text((x + 1, y + ow + 1), s, font=font, fill=outline)  # drop shadow
    d.text((x, y), s, font=font, fill=fill)
    return tw


def text_width(d, s, font=F8):
    bb = d.textbbox((0, 0), s, font=font)
    return bb[2] - bb[0]


_bg_cache = {}


def tile_bg(img, base, tile=12, seed=3, jitter=0.08):
    key = (base, tile, seed)
    if key not in _bg_cache:
        bg, bd = new_canvas(base)
        rng = random.Random(seed)
        for ty in range(0, H, tile):
            for tx in range(0, W, tile):
                c = shade(base, 1 + rng.uniform(-jitter, jitter) if rng.random() < 0.5 else 1 - rng.uniform(0, jitter))
                bd.rectangle([tx, ty, tx + tile - 1, ty + tile - 1], fill=c)
                bd.line([tx, ty, tx + tile - 1, ty], fill=shade(c, 1.12))
                bd.line([tx, ty + tile - 1, tx + tile - 1, ty + tile - 1], fill=shade(c, 0.82))
        _bg_cache[key] = bg
    img.paste(_bg_cache[key])


def wave_line(d, x0, x1, ycenter, amp, wavelength, phase, color, thick=1, step=1):
    pts = []
    for x in range(int(x0), int(x1) + 1, step):
        y = ycenter + amp * math.sin(2 * math.pi * (x - x0) / wavelength - phase)
        pts.append((x, int(round(y))))
    for (ax, ay), (bx, by) in zip(pts, pts[1:]):
        d.line([ax, ay, bx, by], fill=color, width=thick)


def h2o(d, cx, cy, angle, s=1.0, signs=False, tint=None):
    """Water molecule: O (red, negative) + two H (white, positive). angle = direction the H side points."""
    ro, rh, dist = 6 * s, 3.5 * s, 7.5 * s
    hs = []
    for off in (-0.9, 0.9):
        a = angle + off
        hs.append((cx + math.cos(a) * dist, cy + math.sin(a) * dist))
    oc = tint or RED
    for hx, hy in hs:
        d.line([cx, cy, hx, hy], fill=INK, width=max(1, int(2 * s)))
    disc(d, cx, cy, ro, oc)
    for hx, hy in hs:
        disc(d, hx, hy, rh, WHITE if tint is None else shade(tint, 1.5))
    if signs:
        text(d, "-", cx + 1, cy - 3, WHITE, outline=None)
        for hx, hy in hs:
            text(d, "+", hx + 1, hy - 3, INK, outline=None)


def microwave(d, x, y, t, on=True, timer="0:30", plate_angle=0.0, w=150, h=84, door_open=False):
    """Front view of a blocky microwave. Returns window rect."""
    block(d, x, y, w, h, (210, 214, 222))
    block(d, x + 2, y + h, 10, 4, DARK)
    block(d, x + w - 12, y + h, 10, 4, DARK)
    wx0, wy0, wx1, wy1 = x + 8, y + 8, x + w - 48, y + h - 9
    glow = 0.65 + 0.35 * math.sin(t * 6) if on else 0
    win = mix((30, 30, 40), (255, 190, 80), glow * 0.75)
    block(d, wx0 - 2, wy0 - 2, wx1 - wx0 + 4, wy1 - wy0 + 4, (60, 62, 72))
    d.rectangle([wx0, wy0, wx1, wy1], fill=win)
    # plate + bowl (rotation = horizontal swing)
    pcx, pcy = (wx0 + wx1) // 2, wy1 - 8
    d.ellipse([pcx - 34, pcy - 4, pcx + 34, pcy + 4], fill=shade(win, 0.8), outline=shade(win, 1.2))
    bx = pcx + int(14 * math.sin(plate_angle))
    block(d, bx - 14, pcy - 16, 28, 12, (90, 150, 220))
    d.rectangle([bx - 12, pcy - 15, bx + 11, pcy - 13], fill=(240, 140, 60))
    # glass reflections
    d.line([wx0 + 4, wy0 + 3, wx0 + 14, wy0 + 3], fill=shade(win, 1.3))
    d.line([wx0 + 4, wy0 + 5, wx0 + 8, wy0 + 5], fill=shade(win, 1.3))
    # panel
    px = x + w - 40
    block(d, px, y + 8, 32, 12, (20, 30, 24))
    d.text((px + (32 - text_width(d, timer)) // 2 + 1, y + 10), timer, font=F8, fill=(110, 255, 140))
    for r in range(3):
        for c in range(3):
            block(d, px + 2 + c * 10, y + 26 + r * 9, 8, 6, (180, 184, 196), outline=False)
    block(d, px + 2, y + 56, 28, 10, GREEN if on else (120, 124, 136), outline=False)
    return (wx0, wy0, wx1, wy1), (bx, pcy - 16)


def mascot(d, cx, cy, t, look=1, talk=False, coat=False):
    """'Bit' - an original cube-robot guide. coat=True: lab-coat look (Biotech in Pixels)."""
    bob = int(round(math.sin(t * 5) * 1.5))
    cy += bob
    d.line([cx, cy - 16, cx, cy - 21], fill=INK, width=1)
    disc(d, cx, cy - 23, 2, RED if int(t * 3) % 2 else YELLOW, highlight=False)
    block(d, cx - 13, cy - 15, 26, 22, (70, 190, 170), bevel=2)
    block(d, cx - 9, cy - 11, 18, 12, INK, bevel=0, outline=False)
    blink = (t % 3.2) < 0.12
    ex = look
    if blink:
        d.line([cx - 6 + ex, cy - 6, cx - 3 + ex, cy - 6], fill=CYAN)
        d.line([cx + 3 + ex, cy - 6, cx + 6 + ex, cy - 6], fill=CYAN)
    else:
        d.rectangle([cx - 6 + ex, cy - 8, cx - 4 + ex, cy - 5], fill=CYAN)
        d.rectangle([cx + 4 + ex, cy - 8, cx + 6 + ex, cy - 5], fill=CYAN)
    mo = 1 if (talk and int(t * 10) % 2) else 0
    d.rectangle([cx - 2, cy - 3, cx + 2, cy - 3 + mo], fill=CYAN)
    if coat:
        block(d, cx - 10, cy + 8, 20, 10, WHITE)
        d.line([cx, cy + 8, cx, cy + 17], fill=shade(WHITE, 0.75))
        d.line([cx - 4, cy + 8, cx, cy + 12], fill=(50, 150, 140))
        d.line([cx + 4, cy + 8, cx, cy + 12], fill=(50, 150, 140))
        d.rectangle([cx + 4, cy + 13, cx + 6, cy + 14], fill=(90, 160, 240))
    else:
        block(d, cx - 9, cy + 8, 18, 10, (50, 150, 140))
    block(d, cx - 8, cy + 18, 6, 5, DARK, outline=False)
    block(d, cx + 2, cy + 18, 6, 5, DARK, outline=False)


def pixel_dissolve(img, amount, seed=11, cell=10, color=INK):
    """Cover a fraction of cells (transition)."""
    if amount <= 0:
        return
    d = ImageDraw.Draw(img)
    rng = random.Random(seed)
    cells = [(x, y) for y in range(0, H, cell) for x in range(0, W, cell)]
    rng.shuffle(cells)
    n = int(len(cells) * clamp(amount))
    for x, y in cells[:n]:
        d.rectangle([x, y, x + cell - 1, y + cell - 1], fill=color)
