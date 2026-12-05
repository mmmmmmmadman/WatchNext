"""App icon in the HONKI / MADZINE AU Bundle design (white bg, 11px ring, Barlow Condensed Light).

Geometry measured from HONKI: ring box 35..990, ring width 11 px, tracking solved so that
"HONKI" spans x 110..912 at size 379. Ring colour and text colour are per app (see CONFIG).
Light / dark / tinted appearances all use the same image, so the white background is kept.

Usage:  python3 design/gen_app_icon.py [preview_dir]
Needs:  Pillow, numpy, scipy.  Font: design/fonts/BarlowCondensed-Light.ttf (SIL OFL).
"""
import json, math, os, sys
import numpy as np
from scipy import ndimage
from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
FONT = os.path.join(HERE, "fonts", "BarlowCondensed-Light.ttf")

# ---- CONFIG (per app) ------------------------------------------------------
CONFIG = {'lines': ['WATCH', 'NEXT'], 'mode': 'equal', 'text': (255, 107, 107), 'ring': {'kind': 'grad', 'from': (255, 181, 181), 'to': (255, 107, 107)}, 'iconset': 'WatchNext/Assets.xcassets/AppIcon.appiconset', 'ios_file': 'icon_1024.png', 'files': {'icon_16x16.png': 16, 'icon_16x16@2x.png': 32, 'icon_32x32.png': 32, 'icon_32x32@2x.png': 64, 'icon_128x128.png': 128, 'icon_128x128@2x.png': 256, 'icon_256x256.png': 256, 'icon_256x256@2x.png': 512, 'icon_512x512.png': 512, 'icon_512x512@2x.png': 1024, 'icon_1024.png': 1024}, 'copies': [{'path': 'docs/icon.png', 'px': 1024}], 'icns_copies': ['WatchNext/AppIcon.icns']}
# ----------------------------------------------------------------------------

S, SS = 1024, 4
RING_BOX, RING_W = (35, 35, 990, 990), 11   # RING_W: HONKI reference ring, only used for layout
STROKE_W = CONFIG.get('stroke_w', 12)    # drawn ring width AND every glyph stem, px at 1x
C = S / 2
R_IN = (990 - 35) / 2 - RING_W
SIDE, GAP, MARGIN, HONKI_SIZE = 60, 0.32, 44, 379
LINES = CONFIG["lines"]


def font(sz): return ImageFont.truetype(FONT, sz * SS)

_ic = {}
def ink(f, ch):
    k = (f.size, ch)
    if k not in _ic:
        p = f.size; im = Image.new("L", (f.size * 3, f.size * 3), 0)
        ImageDraw.Draw(im).text((p, p), ch, font=f, fill=255); b = im.getbbox()
        _ic[k] = (b[0] - p, b[1] - p, b[2] - p, b[3] - p)
    return _ic[k]

def metrics(t, f, track):
    items, x, l, r = [], 0, None, 0
    for ch in t:
        if ch != " ":
            b = ink(f, ch); l = x + b[0] if l is None else min(l, x + b[0]); r = max(r, x + b[2])
        items.append((ch, x)); x += f.getlength(ch) + track
    return items, l, r

def honki_track():
    f = font(HONKI_SIZE); tgt = (912 - 110 + 1) * SS; lo, hi = -200., 400.
    for _ in range(60):
        m = (lo + hi) / 2; _, l, r = metrics("HONKI", f, m)
        lo, hi = (m, hi) if r - l < tgt else (lo, m)
    return lo / (HONKI_SIZE * SS)
TRACK = honki_track()

def layout(sizes):
    fonts = [font(s) for s in sizes]; caps = []
    for f in fonts:
        b = ink(f, "H"); caps.append((b[1], b[3] - b[1]))
    gap = GAP * min(c for _, c in caps); total = sum(c for _, c in caps) + gap * (len(LINES) - 1)
    y = C * SS - total / 2 + CONFIG.get('dy', 0) * SS; out = []
    for t, f, s, (ct, cap) in zip(LINES, fonts, sizes, caps):
        it, l, r = metrics(t, f, TRACK * s * SS); w = r - l
        out.append((f, it, C * SS - w / 2 - l, y - ct, y, y + cap, C * SS - w / 2)); y += cap + gap
    return out

def side_gaps(sizes):
    res = []
    for f, it, x0, ty, top, bot, l in layout(sizes):
        dy = max(abs(top / SS - C), abs(bot / SS - C))
        res.append(l / SS - (C - math.sqrt(max(R_IN ** 2 - dy ** 2, 0))))
    return res

def corners_fit(sizes):
    lim = (R_IN - MARGIN) * SS
    return all(math.hypot(x - C * SS, y - C * SS) <= lim
               for f, it, x0, ty, top, bot, l in layout(sizes)
               for x in (l, 2 * C * SS - l) for y in (top, bot))

def solve():
    if 'sizes' in CONFIG: return list(CONFIG['sizes'])
    if CONFIG["mode"] == "equal":          # same size on every line, largest that fits the ring
        s = 60
        while corners_fit([s + 1] * len(LINES)) and s < 600: s += 1
        return [s] * len(LINES)
    # "joint": each line fills on its own (HONKI EXPERIMENT style), side gap >= SIDE on both
    for s2 in range(400, 60, -1):
        s1 = 60
        while side_gaps([s1 + 1, s2])[0] >= SIDE and s1 < 700: s1 += 1
        g = side_gaps([s1, s2])
        if min(g) >= SIDE: return [s1, s2]

def normalize_stroke(mask, stem_ss):
    """Thin / thicken glyphs so the vertical stem is exactly STROKE_W (distance transform,
    corners stay round). stem_ss = font's native stem at this size, measured on the letter I."""
    m = np.asarray(mask) > 127
    delta = (STROKE_W * SS - stem_ss) / 2.0
    if abs(delta) < 0.5: return mask
    out = ndimage.distance_transform_edt(~m) <= delta if delta > 0 else ndimage.distance_transform_edt(m) > -delta
    return Image.fromarray((out * 255).astype("uint8"), "L")

def ring_colour():
    r = CONFIG["ring"]
    if r["kind"] == "flat": return np.full((S, S, 3), r["rgb"], float)
    ys, xs = np.mgrid[0:S, 0:S]   # 45 deg gradient, top-left -> bottom-right
    t = np.clip((((xs - 512) + (ys - 512)) / math.sqrt(2) + 724) / 1448, 0, 1)[..., None]
    a, b = np.array(r["from"], float), np.array(r["to"], float)
    return a + (b - a) * t

def render(sizes):
    m = Image.new("L", (S * SS, S * SS), 0)
    ImageDraw.Draw(m).ellipse([v * SS for v in RING_BOX], outline=255, width=STROKE_W * SS)
    ring = np.array(m.resize((S, S), Image.LANCZOS), float)[..., None] / 255
    txt = np.zeros((S, S, 1))
    for (f, it, x0, ty, *_), sz in zip(layout(sizes), sizes):
        tm = Image.new("L", (S * SS, S * SS), 0); d = ImageDraw.Draw(tm)
        for ch, x in it:
            if ch != " ": d.text((x0 + x, ty), ch, font=f, fill=255)
        b = ink(f, "I"); tm = normalize_stroke(tm, b[2] - b[0])
        txt = np.maximum(txt, np.array(tm.resize((S, S), Image.LANCZOS), float)[..., None] / 255)
    img = 255. * (1 - ring) + ring_colour() * ring
    img = img * (1 - txt) + np.array(CONFIG["text"], float) * txt
    return Image.fromarray(np.clip(img + .5, 0, 255).astype("uint8"), "RGB")

def main():
    sizes = solve(); print("sizes", dict(zip(LINES, sizes)), "side gaps", [round(g, 1) for g in side_gaps(sizes)])
    icon = render(sizes)
    out = os.path.join(ROOT, CONFIG["iconset"]); os.makedirs(out, exist_ok=True)
    for name, px in CONFIG["files"].items():
        (icon if px == 1024 else icon.resize((px, px), Image.LANCZOS)).save(os.path.join(out, name))
    for extra in CONFIG.get("copies", []):
        px = extra["px"]; (icon if px == 1024 else icon.resize((px, px), Image.LANCZOS)).save(os.path.join(ROOT, extra["path"]))
    if CONFIG.get("icns", True):
        icon.save(os.path.join(out, "AppIcon.icns"), sizes=[(p, p) for p in (16, 32, 64, 128, 256, 512, 1024)])
    for extra in CONFIG.get("icns_copies", []): icon.save(os.path.join(ROOT, extra), sizes=[(p, p) for p in (16, 32, 64, 128, 256, 512, 1024)])
    cj = os.path.join(out, "Contents.json"); data = json.load(open(cj))
    ios = CONFIG["ios_file"]; dark, tint = ios.replace(".png", "_dark.png"), ios.replace(".png", "_tinted.png")
    icon.save(os.path.join(out, dark)); icon.save(os.path.join(out, tint))
    imgs = [i for i in data["images"] if "appearances" not in i]
    pos = next(k for k, i in enumerate(imgs) if i.get("platform") == "ios") + 1
    for fn, v in ((dark, "dark"), (tint, "tinted")):
        imgs.insert(pos, {"appearances": [{"appearance": "luminosity", "value": v}], "filename": fn,
                          "idiom": "universal", "platform": "ios", "size": "1024x1024"}); pos += 1
    data["images"] = imgs
    with open(cj, "w") as fp: json.dump(data, fp, indent=2); fp.write("\n")
    if len(sys.argv) > 1: icon.save(os.path.join(sys.argv[1], "preview.png"))

if __name__ == "__main__": main()
