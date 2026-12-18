"""Tangentsmith's banner for its Superhive creator page: the home page's truck on its stage, the
headlights lighting the Tangentsmith wordmark (12 December 2026).

    blender -b --factory-startup -P brand/banners/superhive/build_banner.py -- <renders dir> [key=value ...]

<renders dir> is what tools/truck/render_site.py writes in its "banner" mode (README.md beside this
script has the whole procedure). This makes the banner at twice its size and halves that for the
1x one, so the grid's lines are one pixel wide at 1x and two at 2x, as Blender's viewport draws them.

Greg's brief: the reference he made from the site's own layers, done properly from the source scene.
  - the grid edge to edge: the stage rendered wider (render_site.py's margins), the grid drawn on it
    at the banner's own pixels (tools/truck/grid.py), so nothing fades at the left;
  - the headlights' haze rendered out to the wordmark's first letter, not stretched;
  - the truck about 80% of the banner's height, the wordmark scaled with it, the two centered as a
    group: as much room left of the wordmark as right of the truck;
  - the stage fading out toward the bottom: to the page's near-black from 60% at first, lowered the
    same day to clear the truck's wheels (Greg: "The fade does come up too high from the bottom"),
    then made an alpha, so the banner's bottom is transparent and meets whatever page it is on
    (Greg: "The fade at the bottom shouldn't be to black. It should be an alpha"). The truck and
    the wordmark stay solid over it;
  - the wordmark 25% larger than the reference's, against the truck (Greg, the same day);
  - the wordmark flat, lit by the beams: each pixel 0.5 + 0.5 * (the haze there over its brightest
    on the wordmark) ^ 0.5, a warm tint (1.0, 0.93, 0.82) on its off-white, and a bloom of two blurs
    of the lit letters (14 and 40 px at 1x, strengths 0.5 and 0.3) added on top.

The stage's layers are made as tools/truck/pack_site.py makes the site's (its numbers repeated
here, cited by name), then laid on as the page lays them on: the stage and its grid, times the
truck's shadow, plus the light on the floor (pools), plus the haze (beams), then the truck.

Options (key=value), all optional:
  size=1200x330     the banner at 1x; it is also written at 2x
  truck=0.80        the truck's height, of the banner's
  top=0.09          the truck's top, from the banner's top, of its height
  wordmark=2.16     the wordmark's width, of the truck's height: the reference's (862 / 425 px),
                    25% more, then 15% less (Greg, 12 December 2026)
  gap=0.36          from the wordmark's right to the truck's left, of the truck's height: the
                    reference's 0.48 (204 / 425), brought in a quarter ("a little closer")
  wordmark_y=0.0    moves the wordmark down (+) or up (-), of the banner's height; 0 centers it on
                    the headlamps' height, as in the reference
  fade=0.78,1.0     the bottom fade: starts, and is all transparent, there, of the banner's height;
                    fade=none leaves the banner solid to its bottom edge
  left=<fraction>   the wordmark's left, of the banner's width, in place of centering the wordmark and
                    truck as a group: LinkedIn's page logo covers a cover image's lower left
                    (brand/banners/linkedin, Greg, 18 December 2026: "I want the wordmark to fit
                    instead of falling behind the logo")
  name=<name>       the files' name before the size: tangentsmith_superhive by default
  jpg=<quality>     also written as a JPEG of that quality (95, say), for a site that asks for one;
                    a JPEG has no transparency, so only with fade=none
  step=comp         stage | beams | comp: what the preview shows (each writes its layers)
  out=<folder>      where to write: this script's folder by default
"""
import bpy, sys, os, json, re
import numpy as np

argv = sys.argv[sys.argv.index('--') + 1:]
SRC = argv[0]
OPT = dict(a.split('=', 1) for a in argv[1:] if '=' in a)
HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.normpath(os.path.join(HERE, '..', '..', '..'))
sys.path.insert(0, os.path.join(REPO, 'tools', 'truck'))
import grid as G

W1X, H1X = (int(v) for v in OPT.get('size', '1200x330').lower().split('x'))
W2, H2 = 2 * W1X, 2 * H1X                       # built at 2x, halved for 1x
TRUCK = float(OPT.get('truck', 0.80))
TOP = float(OPT.get('top', 0.09))
WM_W = float(OPT.get('wordmark', 2.03 * 1.25 * 0.85))
GAP = float(OPT.get('gap', 0.36))
WM_DY = float(OPT.get('wordmark_y', 0.0))
FADE = OPT.get('fade', '0.78,1.0')
FADE0, FADE1 = (2.0, 3.0) if FADE == 'none' else (float(v) for v in FADE.split(','))   # 2: below the banner
LEFT = float(OPT['left']) if 'left' in OPT else None
NAME = OPT.get('name', 'tangentsmith_superhive')
JPG = int(OPT.get('jpg', 0))
if JPG and FADE != 'none':
    raise SystemExit('build_banner: a JPEG has no transparency; use fade=none with jpg=')
STEP = OPT.get('step', 'comp')
OUT = OPT.get('out', HERE)
LAYERS = os.path.join(OUT, 'layers')
os.makedirs(LAYERS, exist_ok=True)
WORDMARK = os.path.join(REPO, 'brand', 'tangentsmith_wordmark_white.svg')
TINT = np.array([1.0, 0.93, 0.82])
BLOOM = ((14.0, 0.5), (40.0, 0.3))                       # (radius at 1x, strength)
rng = np.random.default_rng(7)

site = json.load(open(os.path.join(SRC, 'site.json')))
W, H = site['plate']
ML, MT, FW, FH = site['frame']
AX0, AY0, AX1, AY1 = site['area']
BX0, BY0, BX1, BY1 = site.get('box', site['area'])
CAM = site['camera']
LENS0 = CAM['lens'] * W / FW                              # his camera's own frame's lens (pack_site.py)


# --- reading and writing ----------------------------------------------------------------------
def load(name):
    """A render, top row first, its values as written (pack_site.py's load): an AgX .png as display
    values, a linear .exr premultiplied. One rendered over the render box comes back as that box."""
    path = os.path.join(SRC, name + '.exr')
    if not os.path.exists(path):
        path = os.path.join(SRC, name + '.png')
    img = bpy.data.images.load(path)
    img.colorspace_settings.name = 'Non-Color'
    w, h = img.size
    px = np.empty(w * h * 4, dtype=np.float32)
    img.pixels.foreach_get(px)
    bpy.data.images.remove(img)
    return np.flipud(px.reshape(h, w, 4)).copy()


def save(arr, path, dither=True):
    """arr: top-first (h, w, 3 or 4) in 0..1, written as an 8-bit PNG; half a level of triangular
    noise first, so the dark gradients don't band (pack_site.py's dither)."""
    h, w = arr.shape[:2]
    arr = arr.astype(np.float32)
    if dither:
        n = (rng.random(arr.shape[:2] + (3,), dtype=np.float32)
             - rng.random(arr.shape[:2] + (3,), dtype=np.float32)) / 255.0
        arr = arr.copy()
        arr[..., :3] += n
    if arr.shape[2] == 3:
        arr = np.concatenate([arr, np.ones((h, w, 1), np.float32)], -1)
    img = bpy.data.images.new(os.path.basename(path), w, h, alpha=True, float_buffer=False)
    img.colorspace_settings.name = 'Non-Color'
    img.pixels.foreach_set(np.flipud(np.clip(arr, 0, 1)).astype(np.float32).ravel())
    img.file_format = 'PNG'
    img.filepath_raw = path
    img.save(filepath=path)
    bpy.data.images.remove(img)
    print('wrote', os.path.relpath(path, REPO), flush=True)


# --- pack_site.py's helpers, as they are there --------------------------------------------------
def box_blur(a, r):
    out = a.astype(np.float32)
    for axis in (0, 1):
        n = out.shape[axis]
        pad = [(0, 0)] * out.ndim
        pad[axis] = (r + 1, r)
        c = np.cumsum(np.pad(out, pad, mode='edge'), axis=axis, dtype=np.float64)
        hi = np.take(c, np.arange(2 * r + 1, 2 * r + 1 + n), axis=axis)
        lo = np.take(c, np.arange(0, n), axis=axis)
        out = ((hi - lo) / (2 * r + 1)).astype(np.float32)
    return out


def run_max(a, r, axis):
    from numpy.lib.stride_tricks import sliding_window_view
    pad = [(0, 0), (0, 0)]
    pad[axis] = (r, r)
    b = np.pad(a, pad, mode='edge')
    out = np.empty_like(a)
    for i in range(0, a.shape[1 - axis], 64):
        sl = [slice(None), slice(None)]
        sl[1 - axis] = slice(i, i + 64)
        out[tuple(sl)] = sliding_window_view(b[tuple(sl)], 2 * r + 1, axis=axis).max(-1)
    return out


def fill_closed(c, rx=40, ry=14):
    d = run_max(run_max(c, rx, 1), ry, 0)
    return -run_max(run_max(-d, rx, 1), ry, 0)


def polygon_cover(poly, ss=4):
    xs = [p[0] for p in poly]; ys = [p[1] for p in poly]
    x0, x1 = max(0, int(min(xs)) - 1), min(W, int(max(xs)) + 2)
    y0, y1 = max(0, int(min(ys)) - 1), min(H, int(max(ys)) + 2)
    cover = np.zeros((H, W), np.float32)
    if x1 <= x0 or y1 <= y0:
        return cover
    yy, xx = np.mgrid[y0:y1, x0:x1].astype(np.float32)
    acc = np.zeros_like(xx)
    for oy in (np.arange(ss) + 0.5) / ss:
        for ox in (np.arange(ss) + 0.5) / ss:
            px, py = xx + ox, yy + oy
            side = np.stack([(bx - ax) * (py - ay) - (by - ay) * (px - ax)
                             for (ax, ay), (bx, by) in zip(poly, poly[1:] + poly[:1])])
            acc += (side >= 0).all(0) | (side <= 0).all(0)
    cover[y0:y1, x0:x1] = acc / (ss * ss)
    return cover


def smoothstep(a, b, x):
    t = np.clip((x - a) / (b - a), 0.0, 1.0)
    return t * t * (3 - 2 * t)


# --- resampling the plate into the banner -------------------------------------------------------
def lanczos(n_out, start, scale, n_in, a=3):
    """Weights taking n_in plate pixels to n_out banner pixels: banner pixel i's middle lies at plate
    coordinate start + (i + 0.5) / scale. Lanczos-3, widened when shrinking so nothing aliases."""
    f = min(scale, 1.0)
    centers = start + (np.arange(n_out) + 0.5) / scale - 0.5
    reach = a / f
    lo = max(int(np.floor(centers.min() - reach)), 0)
    hi = min(int(np.ceil(centers.max() + reach)) + 1, n_in)
    x = (np.arange(lo, hi)[None, :] - centers[:, None]) * f
    w = np.sinc(x) * np.sinc(x / a) * (np.abs(x) < a)
    return w / w.sum(1, keepdims=True), lo, hi


def resample(img, x0, y0, x1=None, y1=None):
    """A plate-sized picture (or the part of it from x0, y0), the banner's window of it at 2x."""
    wy, ly, hy = RY
    wx, lx, hx = RX
    sub = img[ly - y0:hy - y0, lx - x0:hx - x0]
    if sub.shape[:2] != (hy - ly, hx - lx):
        raise SystemExit('build_banner: a layer does not cover the banner window')
    flat = sub.reshape(sub.shape[0], sub.shape[1], -1).astype(np.float64)
    out = np.stack([wy @ flat[..., c] @ wx.T for c in range(flat.shape[2])], -1)
    return out.reshape((H2, W2) + img.shape[2:]).astype(np.float32)


# --- the wordmark, from its SVG -----------------------------------------------------------------
def wordmark_contours(path):
    """The wordmark's outlines in its own units: each a closed polygon (n, 2), quadratic curves
    flattened. The brand file's paths use M, L, H, V, Q and Z, absolute, each moved by a
    translate(x, 0)."""
    svg = open(path, encoding='utf-8').read()
    contours = []
    paths = re.findall(r'<path[^>]*?transform="translate\(([-\d.]+),\s*([-\d.]+)\)"[^>]*?d="([^"]+)"', svg)
    for sx, sy, d in paths:
        tx, ty = float(sx), float(sy)
        tok = re.findall(r'[MLHVQZ]|-?\d*\.?\d+(?:e-?\d+)?', d)
        i, cmd, cur, pts = 0, None, (0.0, 0.0), []
        def num():
            nonlocal i
            v = float(tok[i]); i += 1
            return v
        while i < len(tok):
            t = tok[i]
            if t in 'MLHVQZ':
                cmd = t; i += 1
                if cmd == 'Z':
                    if len(pts) > 2:
                        contours.append(np.array(pts) + (tx, ty))
                    pts = []
                    continue
            if cmd == 'M':
                if len(pts) > 2:
                    contours.append(np.array(pts) + (tx, ty))
                cur = (num(), num()); pts = [cur]; cmd = 'L'
            elif cmd == 'L':
                cur = (num(), num()); pts.append(cur)
            elif cmd == 'H':
                cur = (num(), cur[1]); pts.append(cur)
            elif cmd == 'V':
                cur = (cur[0], num()); pts.append(cur)
            elif cmd == 'Q':
                c = (num(), num()); e = (num(), num())
                for t_ in np.linspace(0, 1, 13)[1:]:
                    u = 1 - t_
                    pts.append((u * u * cur[0] + 2 * u * t_ * c[0] + t_ * t_ * e[0],
                                u * u * cur[1] + 2 * u * t_ * c[1] + t_ * t_ * e[1]))
                cur = e
            else:
                raise SystemExit('build_banner: the wordmark uses an SVG command this does not read: %r' % t)
        if len(pts) > 2:
            contours.append(np.array(pts) + (tx, ty))
    if not contours:
        raise SystemExit('build_banner: no outlines found in ' + path)
    return contours


def rasterize(contours, w, h, ss=16):
    """Coverage (h, w) of polygons in pixel coordinates, filled by the nonzero rule as SVG fills them:
    ss lines through each pixel row, each span's coverage across the row worked out exactly."""
    segs = np.concatenate([np.concatenate([c, np.roll(c, -1, 0)], 1) for c in contours])
    segs = segs[segs[:, 1] != segs[:, 3]]
    x0, y0, x1, y1 = segs.T
    up = np.where(y1 > y0, 1, -1)
    ylo, yhi = np.minimum(y0, y1), np.maximum(y0, y1)
    cov = np.zeros((h, w), np.float64)
    for row in range(max(0, int(ylo.min())), min(h, int(np.ceil(yhi.max())) + 1)):
        diff = np.zeros(w + 2); part = np.zeros(w + 2)
        for k in range(ss):
            y = row + (k + 0.5) / ss
            m = (ylo <= y) & (y < yhi)
            if not m.any():
                continue
            xs = x0[m] + (y - y0[m]) * (x1[m] - x0[m]) / (y1[m] - y0[m])
            o = np.argsort(xs)
            xs, wind = xs[o], np.cumsum(up[m][o])
            ins = wind[:-1] != 0
            a = np.clip(xs[:-1][ins], 0, w); b = np.clip(xs[1:][ins], 0, w)
            fa, fb = np.floor(a).astype(int), np.floor(b).astype(int)
            same = fa == fb
            np.add.at(part, fa[same], (b - a)[same])
            a, b, fa, fb = a[~same], b[~same], fa[~same], fb[~same]
            np.add.at(part, fa, fa + 1 - a)
            np.add.at(part, fb, b - fb)
            np.add.at(diff, fa + 1, 1.0)
            np.add.at(diff, fb, -1.0)
        cov[row] = (np.cumsum(diff) + part)[:w] / ss
    return np.clip(cov, 0.0, 1.0).astype(np.float32)


def gaussian(img, sigma):
    """A Gaussian blur of sigma pixels (h, w, c), edges padded with the nearest pixels: by FFT, as
    the bloom's blurs are wide."""
    p = int(3 * sigma) + 2
    a = np.pad(img, ((p, p), (p, p), (0, 0)), mode='edge')
    fy = np.fft.fftfreq(a.shape[0])[:, None]
    fx = np.fft.rfftfreq(a.shape[1])[None, :]
    t = np.exp(-2.0 * np.pi ** 2 * sigma ** 2 * (fx ** 2 + fy ** 2))
    out = np.stack([np.fft.irfft2(np.fft.rfft2(a[..., c]) * t, s=a.shape[:2]) for c in range(a.shape[2])], -1)
    return out[p:-p, p:-p].astype(np.float32)


# --- the layout ---------------------------------------------------------------------------------
# The truck's shape, front wheels and all (render_site.py, banner mode): its box in the plate
shape = load('shape')
if shape.shape[:2] == (BY1 - BY0, BX1 - BX0):
    shape = shape[AY0 - BY0:AY1 - BY0, AX0 - BX0:AX1 - BX0]
t_alpha = shape[..., 3]
ys, xs = np.nonzero(t_alpha > 0.5)
tx0, tx1, ty0, ty1 = AX0 + xs.min(), AX0 + xs.max() + 1, AY0 + ys.min(), AY0 + ys.max() + 1
th_plate = ty1 - ty0

S = TRUCK * H2 / th_plate                         # banner pixels (2x) per plate pixel
truck_h = th_plate * S
truck_w = (tx1 - tx0) * S
contours = wordmark_contours(WORDMARK)
allp = np.concatenate(contours)
gx0, gy0 = allp.min(0); gx1, gy1 = allp.max(0)
wm_w = WM_W * truck_h
K = wm_w / (gx1 - gx0)                            # banner pixels per wordmark unit
wm_h = (gy1 - gy0) * K
gap = GAP * truck_h
margin = (W2 - (wm_w + gap + truck_w)) / 2.0
if margin < 0:
    raise SystemExit('build_banner: the wordmark and truck are wider than the banner; make truck= or wordmark= smaller')
wm_x = margin if LEFT is None else LEFT * W2
truck_x = wm_x + wm_w + gap                       # the truck's left in the banner
if truck_x + truck_w > W2:
    raise SystemExit('build_banner: the truck runs off the right; make left=, truck= or wordmark= smaller')
truck_y = TOP * H2
CX0 = tx0 - truck_x / S                           # the banner's top left, in the plate
CY0 = ty0 - truck_y / S
cx1, cy1 = CX0 + W2 / S, CY0 + H2 / S
lamps = list(site.get('lamps', {}).values())
lamp_y = (np.mean([p[1] for p in lamps]) - CY0) * S if lamps else H2 * 0.5
wm_y = lamp_y - wm_h / 2.0 + WM_DY * H2
print('layout (2x): truck %.0f x %.0f at %.0f, %.0f; wordmark %.0f x %.0f at %.0f, %.0f; margins %.0f; '
      'plate %.3f px per banner px' % (truck_w, truck_h, truck_x, truck_y, wm_w, wm_h, wm_x, wm_y, margin, 1 / S),
      flush=True)
need = []
if CX0 < 3 * 3 / S: need.append('left %.2f' % ((ML - CX0 + 10 / S) / FW))
if cx1 > W - 3 * 3 / S: need.append('right %.2f' % ((cx1 - (ML + FW) + 10 / S) / FW))
if CY0 < 3 * 3 / S: need.append('top %.2f' % ((MT - CY0 + 10 / S) / FW))
if cy1 > H - 3 * 3 / S: need.append('bottom %.2f' % ((cy1 - (MT + FH) + 10 / S) / FW))
if need:
    raise SystemExit('build_banner: the banner reaches past the rendered stage; render it again with '
                     'margins of at least ' + ', '.join(need) + ' (render_site.py margins=L,R,T,B)')
RY = lanczos(H2, CY0, S, H)
RX = lanczos(W2, CX0, S, W)

# --- the stage and its grid -------------------------------------------------------------------------
# A glowing panel left in sight for its light (Plane.001) painted out of the stage (pack_site.py)
backdrop = load('plate_bare')[..., :3]
if site.get('panels'):
    nop = load('plate_bare_nopanel')[..., :3]
    face = np.zeros((H, W), np.float32)
    for poly in site['panels'].values():
        face = np.maximum(face, polygon_cover([tuple(p) for p in poly]))
    face = np.clip(box_blur((box_blur(face, 3) > 0).astype(np.float32), 1), 0.0, 1.0)[..., None]
    backdrop = backdrop * (1.0 - face) + nop * face
    del nop, face
# A red streak, painted out. Far left of anything the site shows, the glossy floor reflects something
# red off to the side of the scene - no lamp or object there, so most likely the sky's picture - as a
# stripe from the horizon down, 10 px wide. It is the only thing in the stage that red (red over green
# and blue by more than 5 levels; nothing else in the 2000 px render does), and in the banner it sat
# right on the left edge, where it read as a glitch. Greg, 12 December 2026: "paint it out". Each of
# its rows is filled from the floor on either side.
def fill_rows(img, mask):
    """Each row's masked pixels filled from the unmasked ones on either side of them."""
    for y in np.unique(np.nonzero(mask)[0]):
        good = np.nonzero(~mask[y])[0]
        bad = np.nonzero(mask[y])[0]
        for c in range(img.shape[-1]):
            img[y, bad, c] = np.interp(bad, good, img[y, good, c])
    return img


red = (backdrop[..., 0] - np.maximum(backdrop[..., 1], backdrop[..., 2])) > 5.0 / 255.0
if red.any():
    red = box_blur(red.astype(np.float32), 6) > 0             # its soft edges too
    ys, xs = np.nonzero(red)
    print('painted out: a red streak, x %d..%d, y %d..%d of the stage, %d pixels'
          % (xs.min(), xs.max(), ys.min(), ys.max(), red.sum()), flush=True)
    fill_rows(backdrop, red)
back = np.clip(resample(backdrop, 0, 0), 0.0, 1.0)
# the grid, drawn at the banner's own pixels: his frame where it lands in the banner, lines one 1x
# pixel wide (two at 2x)
frame = ((ML - CX0) * S, (MT - CY0) * S, FW * S, FH * S)
gcol, galpha = G.draw_frame(W2, H2, CAM['matrix'], LENS0, CAM['sensor'], frame, px=2.0)
stage = G.over(back, gcol, galpha).astype(np.float32)
save(stage, os.path.join(LAYERS, 'stage.png'))

# --- the truck's shadow (pack_site.py: SHADOW_MAX, SHADOW_FLOOR, CONTACT_MAX, CONTACT_FLOOR) ------
SHADOW_MAX, SHADOW_FLOOR, CONTACT_MAX, CONTACT_FLOOR = 0.5, 0.06, 0.85, 0.01
sx0, sy0, sx1, sy1 = site['shadow_box']
occ = box_blur(load('shadow_catch')[..., 3], 2)
peak = float(np.percentile(occ[occ > 0.02], 99.9)) if (occ > 0.02).any() else 1.0
occ = np.clip((occ - SHADOW_FLOOR) / max(peak - SHADOW_FLOOR, 1e-4), 0.0, 1.0) * SHADOW_MAX
ct = 1.0 - np.clip(load('shadow_contact')[..., 0], 0.0, 1.0)
ct = box_blur(fill_closed(ct), 1)
ct_peak = float(np.percentile(ct[ct > 0.05], 99.9)) if (ct > 0.05).any() else 1.0
ct = np.clip((ct - CONTACT_FLOOR) / max(ct_peak - CONTACT_FLOOR, 1e-4), 0.0, 1.0) * CONTACT_MAX
dark = 1.0 - (1.0 - occ) * (1.0 - ct)
dark_plate = np.zeros((H, W), np.float32)
dark_plate[sy0:sy1, sx0:sx1] = dark
edge = np.zeros((H, W), np.float32)                      # the box rendered: soft at its edges
edge[sy0:sy1, sx0:sx1] = 1.0
dark_plate *= box_blur(np.pad(edge[8:-8, 8:-8], 8), 8)
dark_plate[dark_plate < 1.5 / 255.0] = 0.0               # less than a level and a half: none
shade = 1.0 - np.clip(resample(dark_plate, 0, 0), 0.0, 1.0)
del occ, ct, dark, dark_plate, edge
save(np.repeat(shade[..., None], 3, -1), os.path.join(LAYERS, 'shadow.png'))

# --- the headlights' light: on the floor (pools) and in the air (beams), as pack_site.py ----------
# The streak is painted out of both too: the haze in front of it dims it, so the beams (lights on,
# less lights on without haze) held a dark copy of it, a faint cyan line down from the "T".
off = load('plate_off')[..., :3]
on_nohaze = load('plate_on_nohaze')[..., :3]
pools = on_nohaze - off
del off
if red.any():
    fill_rows(pools, red)
pools = np.clip(resample(pools, 0, 0), 0.0, None)
on = load('plate_on')
beams = on[..., :3] - on_nohaze
del on_nohaze
if red.any():
    fill_rows(beams, red)
beams = np.clip(resample(beams, 0, 0), 0.0, None)
save(np.clip(pools, 0, 1), os.path.join(LAYERS, 'pools.png'))
save(np.clip(beams, 0, 1), os.path.join(LAYERS, 'beams.png'))

# --- the truck, as it first shows, over its stage (render_site.py's poster and shape) ------------
# The poster is the truck on its stage, lights on, in AgX; where the shape's alpha is partial, the
# stage behind it (plate_on) is taken back out, so what is left is the truck's own color times its
# alpha, laid on our stage as the page lays its truck on
poster = load('poster')[..., :3]
if poster.shape[:2] == (BY1 - BY0, BX1 - BX0):
    poster = poster[AY0 - BY0:AY1 - BY0, AX0 - BX0:AX1 - BX0]
behind = on[AY0:AY1, AX0:AX1, :3]
a = t_alpha[..., None]
t_pre = np.clip(poster - (1.0 - a) * behind, 0.0, None)
t_pre = np.minimum(t_pre, a)
del on, behind, poster
truck_pre = np.zeros((H, W, 4), np.float32)
truck_pre[AY0:AY1, AX0:AX1, :3] = t_pre
truck_pre[AY0:AY1, AX0:AX1, 3] = t_alpha
truck = np.clip(resample(truck_pre, 0, 0), 0.0, 1.0)
del truck_pre
truck[..., :3] = np.minimum(truck[..., :3], truck[..., 3:])
save(np.concatenate([np.where(truck[..., 3:] > 1e-4, truck[..., :3] / np.maximum(truck[..., 3:], 1e-4), 0), truck[..., 3:]], -1),
     os.path.join(LAYERS, 'truck.png'), dither=False)

# --- the wordmark, lit by the beams ----------------------------------------------------------------
pts = [(c - (gx0, gy0)) * K + (wm_x, wm_y) for c in contours]
w_alpha = rasterize(pts, W2, H2)
# the haze's strength: its brightness, a little smoothed so the render's grain doesn't speckle the
# letters
haze = gaussian(beams.mean(-1, keepdims=True), 4.0)[..., 0]
on_wm = w_alpha > 0.5
strength = np.clip(haze / max(float(haze[on_wm].max()), 1e-6), 0.0, 1.0)
lit = 0.5 + 0.5 * strength ** 0.5
off_white = np.array([230.0, 230.0, 230.0]) / 255.0       # the brand file's fill, #E6E6E6
letters = off_white * TINT * lit[..., None]               # straight color
letters_pre = letters * w_alpha[..., None]
print('wordmark: haze at its first letter %.0f%% of its brightest; lit %.2f there, 1.0 at the brightest'
      % (100 * float(strength[on_wm & (np.arange(W2)[None, :] < wm_x + 0.05 * wm_w)].mean()),
         float(lit[on_wm & (np.arange(W2)[None, :] < wm_x + 0.05 * wm_w)].mean())), flush=True)
save(np.concatenate([letters, w_alpha[..., None]], -1), os.path.join(LAYERS, 'wordmark.png'), dither=False)
bloom = sum(s * gaussian(letters_pre, 2.0 * r) for r, s in BLOOM)
save(np.clip(bloom, 0, 1), os.path.join(LAYERS, 'bloom.png'))


# --- putting it together, as the page would ---------------------------------------------------------
# In premultiplied color (each color times its alpha) and an alpha: the stage, its shadow and its
# light fade out toward the bottom; the truck, the wordmark and its bloom go on over that, whole.
def compose(step):
    fade = 1.0 - smoothstep(FADE0, FADE1, (np.arange(H2, dtype=np.float32)[:, None] + 0.5) / H2)
    if step == 'stage':
        img = stage
    else:
        img = np.minimum(stage * shade[..., None] + pools, 1.0)
        img = np.minimum(img + beams, 1.0)
    alpha = np.repeat(fade, W2, axis=1)
    img = img * alpha[..., None]
    if step != 'stage':
        img = truck[..., :3] + img * (1.0 - truck[..., 3:])
        alpha = truck[..., 3] + alpha * (1.0 - truck[..., 3])
    if step == 'comp':
        img = letters_pre + img * (1.0 - w_alpha[..., None])
        alpha = w_alpha + alpha * (1.0 - w_alpha)
        img = img + bloom                                   # light, added: it takes as much alpha as it needs
        alpha = np.maximum(alpha, np.minimum(img.max(-1), 1.0))
    return np.clip(img, 0.0, 1.0), np.clip(alpha, 0.0, 1.0)


def straight(img, alpha):
    """Premultiplied to straight color and alpha, as a PNG holds them."""
    a = alpha[..., None]
    return np.concatenate([np.where(a > 1e-4, np.minimum(img / np.maximum(a, 1e-4), 1.0), 0.0), a], -1)


def over(img, alpha, color):
    """Laid on a page of one color: to look at."""
    return img + np.asarray(color, np.float32) * (1.0 - alpha[..., None])


def outline(img, x, y, w, h, color=(1.0, 0.55, 0.2), t=2):
    img = img.copy()
    x, y, w, h = int(round(x)), int(round(y)), int(round(w)), int(round(h))
    for (a, b, c, d) in ((y, y + t, x, x + w), (y + h - t, y + h, x, x + w),
                         (y, y + h, x, x + t), (y, y + h, x + w - t, x + w)):
        img[max(a, 0):max(b, 0), max(c, 0):max(d, 0)] = color
    return img


# pages to look at it on: the site's near-black, and white
PAGES = {'dark': np.array([7.0, 8.0, 10.0]) / 255.0, 'light': np.array([1.0, 1.0, 1.0])}
def save_jpg(arr, path, quality):
    """arr: top-first (h, w, 3) in 0..1, as a JPEG, dithered as save() does."""
    h, w = arr.shape[:2]
    n = (rng.random((h, w, 3), dtype=np.float32) - rng.random((h, w, 3), dtype=np.float32)) / 255.0
    px = np.concatenate([np.clip(arr + n, 0, 1), np.ones((h, w, 1), np.float32)], -1)
    img = bpy.data.images.new(os.path.basename(path), w, h, alpha=False, float_buffer=False)
    img.colorspace_settings.name = 'Non-Color'
    img.pixels.foreach_set(np.flipud(px).astype(np.float32).ravel())
    img.file_format = 'JPEG'
    img.filepath_raw = path
    img.save(filepath=path, quality=quality)
    bpy.data.images.remove(img)
    print('wrote', os.path.basename(path), flush=True)


img2, alpha2 = compose(STEP)
if STEP == 'comp':
    save(straight(img2, alpha2), os.path.join(OUT, '%s_%dx%d.png' % (NAME, W2, H2)))
    img1 = img2.reshape(H1X, 2, W1X, 2, 3).mean((1, 3))          # premultiplied, so averaging is right
    alpha1 = alpha2.reshape(H1X, 2, W1X, 2).mean((1, 3))
    save(straight(img1, alpha1), os.path.join(OUT, '%s_%dx%d.png' % (NAME, W1X, H1X)))
    if JPG:
        save_jpg(img2, os.path.join(OUT, '%s_%dx%d.jpg' % (NAME, W2, H2)), JPG)
        save_jpg(img1, os.path.join(OUT, '%s_%dx%d.jpg' % (NAME, W1X, H1X)), JPG)
    for name, page in PAGES.items() if FADE != 'none' else ():    # a solid banner looks the same on any page
        save(over(img2, alpha2, page), os.path.join(OUT, 'preview_comp_on_%s.png' % name))
else:
    # where the truck and the wordmark will go, outlined
    pre = outline(over(img2, alpha2, PAGES['dark']), truck_x, truck_y, truck_w, truck_h)
    pre = outline(pre, wm_x, wm_y, wm_w, wm_h)
    save(pre, os.path.join(OUT, 'preview_%s.png' % STEP))
json.dump({'size_1x': [W1X, H1X], 'truck': [round(truck_x / 2, 1), round(truck_y / 2, 1), round(truck_w / 2, 1), round(truck_h / 2, 1)],
           'wordmark': [round(wm_x / 2, 1), round(wm_y / 2, 1), round(wm_w / 2, 1), round(wm_h / 2, 1)],
           'margin_1x': round(wm_x / 2, 1), 'options': OPT},
          open(os.path.join(OUT, 'layout.json'), 'w'), indent=1)
