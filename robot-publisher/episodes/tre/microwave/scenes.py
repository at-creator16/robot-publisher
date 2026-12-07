"""Custom scenes for "How Microwaves Work" (Tiny Robot Explains)."""
import math, random
from pixel import *
from blocks import scene, sent_t, label, steam

@scene("hook")
def hook(img, d, t, ctx):
    tile_bg(img, (64, 120, 132), tile=14)
    block(d, -2, 176, W + 4, 40, WOOD)          # counter
    for x in range(0, W, 16):
        d.line([x, 177, x, 214], fill=shade(WOOD, 0.85))
    secs = max(0, 30 - int(t * 4))
    _, (bx, by) = microwave(d, 15, 88, t, on=True, timer=f"0:{secs:02d}", plate_angle=t * 2.2)
    steam(d, bx, by, t, n=6, seed=2)
    # counter ticking up to 2.4 billion
    k = ease(clamp(t / 2.2))
    val = int(2_400_000_000 * k)
    s = f"{val:,}"
    label(d, s, 48, YELLOW)
    label(d, "FLIPS PER SECOND!", 62, WHITE, t=t, appear=0.8)
    # spinning molecule badge
    ang = t * (4 + 30 * k)
    h2o(d, 157, 40, ang, 0.9)
    h2o(d, 23, 40, -ang + 1.0, 0.9)


# ---------------------------------------------------------------- magnetron
@scene("magnetron")
def magnetron(img, d, t, ctx):
    tile_bg(img, (40, 44, 70), tile=14)
    x0, y0, x1, y1 = 12, 74, 168, 186
    block(d, x0, y0, x1 - x0, y1 - y0, METAL, bevel=2)
    cav = (x0 + 5, y0 + 18, 118, y1 - 5)
    d.rectangle(cav, fill=(26, 26, 36))
    comp = (124, y0 + 5, x1 - 5, y1 - 5)
    d.rectangle(comp, fill=(48, 50, 62))
    # waveguide along the top
    d.rectangle([x0 + 5, y0 + 5, 150, y0 + 14], fill=(70, 72, 84))
    # magnetron: copper core with fins
    mx, my = 146, 110
    for i in range(6):
        block(d, mx - 14, my - 14 + i * 5, 28, 3, (190, 196, 206), bevel=0)
    block(d, mx - 8, my - 18, 16, 34, COPPER)
    disc(d, mx, my - 1, 4, (255, 170, 90) if int(t * 8) % 2 else (230, 120, 60), highlight=False)
    d.rectangle([mx - 3, y0 + 14, mx + 3, my - 18], fill=COPPER)
    # power cord with moving electricity
    cord = [(x1 + 6, 210), (150, 210), (150, my + 16)]
    d.line(cord[0] + cord[1], fill=INK, width=3)
    d.line(cord[1] + cord[2], fill=INK, width=3)
    for i in range(5):
        k = (t * 1.5 + i / 5) % 1
        if k < 0.6:
            px = int(lerp(x1 + 6, 150, k / 0.6)); py = 210
        else:
            px = 150; py = int(lerp(210, my + 16, (k - 0.6) / 0.4))
        d.rectangle([px - 1, py - 1, px + 1, py + 1], fill=YELLOW)
    # waves: travel left in waveguide, then rain down into the cavity
    on = clamp((t - 0.8) / 0.4)
    if on > 0:
        wave_line(d, x0 + 7, 148, y0 + 9, 3, 12, t * 14, YELLOW)
        for i in range(4):
            k = (t * 0.7 + i / 4) % 1
            r = int(k * 70)
            cx, cy = 62, y0 + 18
            col = mix(YELLOW, (26, 26, 36), k)
            d.arc([cx - r, cy - r, cx + r, cy + r], 10, 170, fill=col, width=1)
        d.rectangle([x0 + 5, y0 + 15, 118, y0 + 17], fill=METAL)
        d.rectangle([40, y0 + 15, 84, y0 + 17], fill=(26, 26, 36))  # opening
    # labels
    label(d, "MAGNETRON", 46, YELLOW, t=t, appear=0.3)
    d.line([146, 57, 146, y0 - 2], fill=YELLOW)
    d.line([118, 57, 146, 57], fill=YELLOW)
    if t > sent_t(ctx, 0) + 2.2:
        text(d, "2.45 GHz", 66, 160, CYAN)


# ---------------------------------------------------------------- bounce
def _reflect(v, lo, hi):
    span = hi - lo
    v = (v - lo) % (2 * span)
    return lo + (v if v < span else 2 * span - v)


@scene("bounce")
def bounce(img, d, t, ctx):
    tile_bg(img, (40, 44, 70), tile=14)
    x0, y0, x1, y1 = 16, 70, 164, 196
    block(d, x0 - 6, y0 - 6, x1 - x0 + 12, y1 - y0 + 12, METAL, bevel=2)
    d.rectangle([x0, y0, x1, y1], fill=(26, 26, 36))
    # food
    block(d, 70, 168, 40, 18, (90, 150, 220))
    d.rectangle([72, 169, 107, 172], fill=(240, 140, 60))
    d.ellipse([56, 186, 124, 194], fill=(60, 60, 80))
    hot = clamp(t / ctx["dur"])
    steam(d, 90, 166, t, n=int(2 + 6 * hot), seed=5)
    rng = random.Random(4)
    particles = [(rng.uniform(x0, x1), rng.uniform(y0, y1), rng.choice([-1, 1]) * rng.uniform(55, 80),
                  rng.choice([-1, 1]) * rng.uniform(45, 70)) for _ in range(5)]
    for px, py, vx, vy in particles:
        trail = []
        for k in range(14):
            tt = t - k * 0.025
            trail.append((_reflect(px + vx * tt, x0 + 2, x1 - 2), _reflect(py + vy * tt, y0 + 2, y1 - 2)))
        for k, (a, b) in enumerate(zip(trail, trail[1:])):
            col = mix(YELLOW, (26, 26, 36), k / 14)
            d.line([int(a[0]), int(a[1]), int(b[0]), int(b[1])], fill=col, width=2 if k < 3 else 1)
        hx, hy = trail[0]
        if hx < x0 + 5 or hx > x1 - 5 or hy < y0 + 5 or hy > y1 - 5:
            d.rectangle([int(hx) - 2, int(hy) - 2, int(hx) + 2, int(hy) + 2], fill=WHITE)
    label(d, "METAL = MIRROR", 44, YELLOW, t=t, appear=0.2)


# ---------------------------------------------------------------- water
@scene("water")
def water(img, d, t, ctx):
    tile_bg(img, (30, 50, 90), tile=14)
    f0, k = 0.7, 0.45
    phase = f0 / k * (math.exp(k * t) - 1)
    n = int(phase)
    pol = n % 2
    top_c, bot_c = (RED, BLUE) if pol == 0 else (BLUE, RED)
    block(d, 20, 64, 140, 10, top_c)
    block(d, 20, 186, 140, 10, bot_c)
    text(d, "+" if pol == 0 else "-", 90, 65, WHITE, outline=None)
    text(d, "-" if pol == 0 else "+", 90, 187, WHITE, outline=None)
    # field arrows
    for ax in (34, 146):
        for i in range(3):
            yy = 92 + i * 30
            if pol == 0:
                d.polygon([(ax - 3, yy), (ax + 3, yy), (ax, yy + 4)], fill=shade(YELLOW, 0.8))
            else:
                d.polygon([(ax - 3, yy + 4), (ax + 3, yy + 4), (ax, yy)], fill=shade(YELLOW, 0.8))
    frac = phase - n
    # H (positive) side points toward the negative plate
    base = math.pi / 2 if pol == 0 else -math.pi / 2
    prev = -base
    a = prev + (base - prev) * ease(min(1, frac / 0.3)) if n > 0 else base
    # spin direction always the same
    a = (-math.pi / 2 + math.pi * (n + ease(min(1, frac / 0.3)))) + math.pi
    cx, cy = 90, 130
    if phase > 8:  # speed ring at high flip rates
        for i in range(24):
            aa = i / 24 * 2 * math.pi + t * 9
            d.rectangle([int(cx + math.cos(aa) * 32), int(cy + math.sin(aa) * 32)] * 2, fill=WHITE)
    h2o(d, cx, cy, a, 3.0, signs=True)
    if t < sent_t(ctx, 1):
        label(d, "TINY MAGNET", 44, YELLOW, t=t, appear=0.2)
    elif t < sent_t(ctx, 2):
        label(d, "WAVE FLIPS > SPIN", 44, YELLOW, t=t, appear=sent_t(ctx, 1))
    else:
        label(d, "BILLIONS / SEC!", 44, ORANGE, t=t, appear=sent_t(ctx, 2))


# ---------------------------------------------------------------- heat
@scene("heat")
def heat(img, d, t, ctx):
    k = clamp(t / ctx["dur"])
    base = mix((30, 50, 90), (110, 34, 30), k)
    tile_bg(img, (30, 50, 90), tile=14)
    over = new_canvas(base)[0]
    img.paste(Image.blend(img, over, 0.0 + 0.85 * k) if k > 0 else img)
    d = ImageDraw.Draw(img); d.fontmode = "1"
    rng = random.Random(9)
    jig = 0.5 + 3.5 * k
    for gy in range(5):
        for gx in range(4):
            cx = 26 + gx * 34 + (gy % 2) * 10
            cy = 80 + gy * 24
            sp = rng.uniform(6, 14) * (0.5 + k)
            ph = rng.uniform(0, 6)
            jx = math.sin(t * 23 + ph * 3) * jig
            jy = math.cos(t * 19 + ph * 5) * jig
            h2o(d, cx + jx, cy + jy, t * sp + ph, 1.0)
            if k > 0.3 and math.sin(t * 9 + ph * 7) > 0.92:
                text(d, "*", cx + 8, cy - 10, YELLOW, outline=None)
    # thermometer
    tx = 166
    block(d, tx - 3, 70, 7, 110, WHITE)
    lvl = int(100 * (0.15 + 0.85 * k))
    d.rectangle([tx - 1, 178 - lvl, tx + 1, 177], fill=heat_color(k))
    disc(d, tx, 184, 6, heat_color(k))
    label(d, "MOTION = HEAT", 44, YELLOW, t=t, appear=0.2)


# ---------------------------------------------------------------- outside_in
@scene("outside_in")
def outside_in(img, d, t, ctx):
    tile_bg(img, (44, 40, 64), tile=14)
    s1, s2 = sent_t(ctx, 1), sent_t(ctx, 2)
    cols, rows, sz = 13, 11, 9
    ox, oy = (W - cols * sz) // 2, 78
    for r in range(rows):
        for c in range(cols):
            depth = min(r, c, rows - 1 - r, cols - 1 - c)
            T = 0.0
            if t >= s1:
                T = max(T, clamp((t - s1 - depth * 0.35) / 0.8) * (1.0 if depth < 2 else 0.0))
            if t >= s2:
                T = max(T, clamp((t - s2 - (depth - 1) * 0.45) / 0.9) * 0.85)
            block(d, ox + c * sz, oy + r * sz, sz - 1, sz - 1, heat_color(T * 0.95), outline=False)
    d.rectangle([ox - 2, oy - 2, ox + cols * sz, oy + rows * sz], outline=INK)
    if t >= s1:
        # incoming waves from both sides
        for side in (-1, 1):
            for i in range(3):
                k = (t * 1.6 + i / 3) % 1
                xx = (ox - 22 + k * 18) if side < 0 else (ox + cols * sz + 20 - k * 18)
                wy = oy + 20 + i * 30
                d.line([int(xx), wy, int(xx) + 6 * (1 if side < 0 else -1), wy], fill=YELLOW, width=2)
        # 1 inch bracket
        bx = ox + cols * sz + 4
        if t > s1 + 0.8:
            d.line([ox, oy - 6, ox + 2 * sz, oy - 6], fill=WHITE)
            d.line([ox, oy - 8, ox, oy - 4], fill=WHITE)
            d.line([ox + 2 * sz, oy - 8, ox + 2 * sz, oy - 4], fill=WHITE)
            text(d, "~1 INCH", ox + 2 * sz + 4, oy - 10, WHITE, center=False)
    if t >= s2 + 1.5:
        steam(d, W // 2, oy - 2, t, n=8, seed=3)
    if t < s1:
        label(d, "INSIDE OUT?", 44, WHITE, t=t, appear=0.1)
        if t > 0.9:
            k = back_out((t - 0.9) / 0.25)
            r = int(22 * k)
            cx, cy = W // 2, oy + rows * sz // 2
            d.line([cx - r, cy - r, cx + r, cy + r], fill=RED, width=5)
            d.line([cx - r, cy + r, cx + r, cy - r], fill=RED, width=5)
            label(d, "MYTH!", 182, RED, t=t, appear=0.9)
    else:
        label(d, "OUTSIDE > IN", 44, GREEN, t=t, appear=s1)


# ---------------------------------------------------------------- turntable
@scene("turntable")
def turntable(img, d, t, ctx):
    tile_bg(img, (40, 44, 70), tile=14)
    x0, y0, x1, y1 = 14, 62, 166, 202
    block(d, x0 - 4, y0 - 4, x1 - x0 + 8, y1 - y0 + 8, METAL, bevel=2)
    lam = 38.0
    cell = 4
    for yy in range(y0, y1, cell):
        for xx in range(x0, x1, cell):
            v = (math.cos(2 * math.pi * (xx - x0) / lam) * math.cos(2 * math.pi * (yy - y0) / lam)) ** 2
            flick = 0.9 + 0.1 * math.sin(t * 8 + xx * 0.3 + yy * 0.2)
            d.rectangle([xx, yy, xx + cell - 1, yy + cell - 1], fill=mix((24, 30, 70), (150, 40, 34), v * flick))
    cx, cy, R = (x0 + x1) // 2, (y0 + y1) // 2, 56
    d.ellipse([cx - R, cy - R, cx + R, cy + R], outline=(200, 220, 240), width=2)
    d.ellipse([cx - R + 4, cy - R + 4, cx + R - 4, cy + R - 4], outline=(120, 140, 170))
    spin_start = ctx["dur"] * 0.45
    ang = 0.0 if t < spin_start else 1.6 * (t - spin_start) ** 1.2
    even = clamp((t - spin_start) / (ctx["dur"] - spin_start))
    for i in range(4):
        a = ang + i * math.pi / 2
        fx, fy = cx + math.cos(a) * 30, cy + math.sin(a) * 30
        uneven = 1.0 if i % 2 == 0 else 0.1
        T = lerp(uneven, 0.6, even)
        block(d, fx - 7, fy - 7, 14, 14, heat_color(T))
    disc(d, cx, cy, 3, (200, 220, 240), highlight=False)
    if t < spin_start:
        label(d, "HOT + COLD SPOTS", 40, YELLOW, t=t, appear=0.2)
    else:
        label(d, "SPIN = EVEN HEAT", 40, GREEN, t=t, appear=spin_start)


# ---------------------------------------------------------------- door
@scene("door")
def door(img, d, t, ctx):
    tile_bg(img, (36, 36, 56), tile=14)
    mx = 104
    d.rectangle([0, 70, mx - 1, 190], fill=(26, 26, 36))
    # mesh column
    d.rectangle([mx, 66, mx + 7, 194], fill=METAL)
    for yy in range(68, 192, 3):
        for xx in range(mx + 1, mx + 7, 3):
            d.point((xx, yy), fill=INK)
    d.rectangle([mx - 1, 66, mx - 1, 194], fill=INK)
    d.rectangle([mx + 8, 66, mx + 8, 194], fill=INK)
    # big microwave: travels right, reflects at the mesh
    L = 56.0
    period = 2.4
    k = (t % period) / period
    head = 4 + k * 2 * (mx - 8)
    if head <= mx - 4:
        wave_line(d, max(4, head - 70), head, 130, 18, L, t * 6, YELLOW, thick=2)
    else:
        back = (mx - 4) - (head - (mx - 4))
        wave_line(d, max(4, back), min(mx - 4, back + 70), 130, 18, L, -t * 6, ORANGE, thick=2)
        if head - (mx - 4) < 10:
            d.rectangle([mx - 4, 110, mx - 1, 150], fill=WHITE)
    # light gets through
    rng = random.Random(1)
    for i in range(10):
        ph = rng.random(); yy = rng.randint(80, 180)
        kk = (t * 0.9 + ph) % 1
        xx = int(lerp(20, 168, kk))
        if abs(xx - mx - 4) > 5 or True:
            d.rectangle([xx, yy, xx + 1, yy], fill=(255, 250, 200))
    # eye
    disc(d, 158, 132, 10, WHITE, highlight=False)
    disc(d, 154, 132, 4, (60, 120, 200), highlight=False)
    d.rectangle([152, 130, 153, 131], fill=WHITE)
    # size comparison
    d.line([8, 102, 8 + int(L), 102], fill=WHITE)
    d.line([8, 99, 8, 105], fill=WHITE); d.line([8 + int(L), 99, 8 + int(L), 105], fill=WHITE)
    text(d, "12cm", 8 + int(L) // 2, 90, WHITE)
    label(d, "HOLES << WAVES", 44, YELLOW, t=t, appear=0.2)
    if t > ctx["dur"] * 0.5:
        text(d, "LIGHT", 156, 150, (255, 250, 200))
        text(d, "OK", 156, 160, GREEN)

