"""Pack render_site.py's renders into the website's truck files (29 November 2026):

    blender -b --factory-startup -P pack_site.py -- <renders dir> <truck dir>

  stage.webp        the stage the truck stands on, as Greg's viewport shows it: the Dark Stage
                    backdrop, the floor, the truck's own shadow, and Blender's floor grid with its
                    red and green axes (grid.py, measured on his viewport) - his camera's frame
                    widened to run the page's width. Opaque, in the scene's view transform (AgX).
  shadow.webp       the truck's shadow: black with an alpha, laid on the stage with plain transparency
                    (flat_layers.py - a multiply until 7 December 2026, which Safari got wrong)
  pools.webp        the light the headlights throw on the floor, as a color with an alpha that adds
                    it to the stage without a blend mode (flat_layers.py)
  beams.webp        what the headlights add to the air, as display-space light (black is none) for
                    the page to add over stage.webp (mix-blend-mode: plus-lighter) and to move with
                    the truck when it squashes or leans. The haze fades out past his frame's left
                    edge: there the cones run on toward and past his camera, big and hard edged,
                    which his viewport never showed
  beams_flat.webp   the same light as a color with an alpha, for Safari (flat_layers.py, truck.js)
  base_A, base_B, door_A_k, door_B_k, wheels_k, lights
                    the truck's layers over its area, linear light SCALE times down
  agx_lut.png       Blender's AgX as a table (render_site.py); truck.js tones the truck with it
  poster.webp       the truck's area as it first shows, lights on: before truck.js, or without it
  truck.json        where everything sits in the stage, and the colors the page continues it with
"""
import bpy, sys, os, json, glob
import numpy as np

argv = sys.argv[sys.argv.index('--') + 1:]
SRC, DST = argv[0], argv[1]
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import grid as G
import flat_layers as F
os.makedirs(DST, exist_ok=True)
site = json.load(open(os.path.join(SRC, 'site.json')))
W, H = site['plate']
ML, MT, FW, FH = site['frame']
AX0, AY0, AX1, AY1 = site['area']
AW, AH = AX1 - AX0, AY1 - AY0
BX0, BY0, BX1, BY1 = site.get('box', site['area'])
BW, BH = BX1 - BX0, BY1 - BY0
SCALE = site['scale']
CAM = site['camera']
LENS0 = CAM['lens'] * W / FW                  # the lens of his camera's own frame
FRAME_CSS = 1077.0                            # the frame's width on the page, at its widest (index.html)
GRID_PX = FW / FRAME_CSS                      # stage pixels per screen pixel there: lines one pixel wide
THRESH = 1.5 / 255.0
QUALITY = 90
rng = np.random.default_rng(7)

def load(name):
    """A render, top row first: an AgX .png as its display values; a linear .exr as Blender holds a
    float picture, premultiplied linear light."""
    path = os.path.join(SRC, name + '.exr')
    if not os.path.exists(path):
        path = os.path.join(SRC, name + '.png')
    img = bpy.data.images.load(path)
    img.colorspace_settings.name = 'Non-Color'             # the values as written, no conversion
    w, h = img.size
    px = np.empty(w * h * 4, dtype=np.float32); img.pixels.foreach_get(px)
    bpy.data.images.remove(img)
    a = np.flipud(px.reshape(h, w, 4))
    if (w, h) == (BW, BH) and (BW, BH) != (AW, AH):
        # rendered over BOX so a glowing panel in it lit the truck (render_site.py): the truck's area
        a = a[AY0 - BY0:AY1 - BY0, AX0 - BX0:AX1 - BX0]
    return a.copy()

def to_lin(enc):
    return np.where(enc <= 0.04045, enc / 12.92, ((enc + 0.055) / 1.055) ** 2.4)

def to_enc(lin):
    lin = np.clip(lin, 0.0, 1.0)
    return np.where(lin <= 0.0031308, lin * 12.92, 1.055 * lin ** (1 / 2.4) - 0.055)

def premul(img):
    return img[..., :3]                                     # the .exr layers are premultiplied already

# How the page gets linear light in 8 bits: sRGB's curve over a third of the light up to 0.8 of it
# (2.4), the precision the layers always had in the dark, then the rest up to 256 - the bulbs, the
# glints - squeezed into the top 24 levels by a log curve. truck.js builds the inverse (DEC).
ENC = {'scale': SCALE, 's0': 0.8, 'k': 0.2, 'max': 256.0}
_Y0 = float(to_enc(np.array(ENC['s0'])))
_LOGMAX = np.log2(1 + (ENC['max'] / SCALE - ENC['s0']) / ENC['k'])
def encode(v):
    s = np.clip(v, 0.0, ENC['max']) / SCALE
    hi = _Y0 + (1 - _Y0) * np.log2(1 + np.maximum(s - ENC['s0'], 0) / ENC['k']) / _LOGMAX
    return np.where(s <= ENC['s0'], to_enc(s), hi)
def decode(y):
    lo = to_lin(y) * SCALE
    hi = (ENC['s0'] + ENC['k'] * (2 ** ((y - _Y0) / (1 - _Y0) * _LOGMAX) - 1)) * SCALE
    return np.where(y <= _Y0, lo, hi)

def dither(rgb):
    """Half a level of triangular noise: a smooth dark gradient in 8 bits without bands."""
    n = (rng.random(rgb.shape, dtype=np.float32) - rng.random(rgb.shape, dtype=np.float32)) / 255.0
    return rgb + n

def save(arr, name, quality=QUALITY, fmt='WEBP'):
    """arr: top-first (h, w, 3 or 4) in 0..1."""
    h, w = arr.shape[:2]
    if arr.shape[2] == 3:
        arr = np.concatenate([arr, np.ones((h, w, 1), np.float32)], -1)
    img = bpy.data.images.new(name, w, h, alpha=True, float_buffer=False)
    img.colorspace_settings.name = 'Non-Color'
    img.pixels.foreach_set(np.flipud(np.clip(arr, 0, 1)).astype(np.float32).ravel())
    img.file_format = fmt
    path = os.path.join(DST, name + ('.webp' if fmt == 'WEBP' else '.png'))
    img.filepath_raw = path
    img.save(filepath=path, quality=quality)
    bpy.data.images.remove(img)
    return os.path.getsize(path)

def opaque(rgb):
    out = np.ones(rgb.shape[:2] + (4,), dtype=np.float32); out[..., :3] = rgb
    return out

def bbox(mask, pad=3):
    ys, xs = np.nonzero(mask)
    h, w = mask.shape
    x0, y0 = max(int(xs.min()) - pad, 0), max(int(ys.min()) - pad, 0)
    x1, y1 = min(int(xs.max()) + pad + 1, w), min(int(ys.max()) + pad + 1, h)
    return [x0, y0, x1 - x0, y1 - y0]

def crop(arr, r):
    x, y, w, h = r
    return arr[y:y + h, x:x + w]

def box_blur(a, r):
    """A (2r+1)-square box average over the first two axes, edges clamped."""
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

def real_change(signed, thresh, r=5, grow=6):
    """Where a difference is real, not render noise. Noise is a different speckle in every render:
    averaged over a few pixels, signed, it cancels; a real change - an edge, a shadow, light moved -
    keeps its sign and stays. Grown a little so a change's own soft edge is kept. Since the HDR world
    lit the scene (28 November 2026) the noise alone passed the old per-pixel test across the whole
    floor and grille, which made the shadow and door layers twice the size and let the grille
    shimmer as the door swung."""
    m = np.abs(box_blur(signed, r))
    if m.ndim == 3:
        m = m.max(-1)
    return box_blur((m > thresh).astype(np.float32), grow) > 0

def run_max(a, r, axis):
    """The largest value within r of each pixel along one axis, edges clamped; in bands, to keep
    memory down."""
    from numpy.lib.stride_tricks import sliding_window_view
    pad = [(0, 0), (0, 0)]
    pad[axis] = (r, r)
    b = np.pad(a, pad, mode='edge')
    out = np.empty_like(a)
    step = 64
    for i in range(0, a.shape[1 - axis], step):
        sl = [slice(None), slice(None)]
        sl[1 - axis] = slice(i, i + step)
        out[tuple(sl)] = sliding_window_view(b[tuple(sl)], 2 * r + 1, axis=axis).max(-1)
    return out

def fill_closed(c, rx=40, ry=14):
    """A grayscale closing (the largest value near, then the smallest of those): fills a light spot
    narrower than the window that dark lies on both sides of. The tires sink 1.8 cm into the floor,
    and the floor inside each comes out of the contact pass unoccluded - a light core inside each
    tire's dark ring. The tire hides it, but not every pixel of its edge."""
    d = run_max(run_max(c, rx, 1), ry, 0)
    return -run_max(run_max(-d, rx, 1), ry, 0)

def smoothstep(a, b, x):
    t = np.clip((x - a) / (b - a), 0.0, 1.0)
    return t * t * (3 - 2 * t)

def grid_over(base, y0, truck_alpha=None):
    """The grid over rows y0.. of the stage (display space), drawn in bands to keep memory down;
    and the grid's alpha."""
    h, w = base.shape[:2]
    out = base.copy()
    alpha = np.zeros((h, w), np.float32)
    for b0 in range(0, h, 256):
        b1 = min(h, b0 + 256)
        col, a = G.draw_frame(w, b1 - b0, CAM['matrix'], LENS0, CAM['sensor'],
                              (ML - X_OFF, MT - (y0 + b0), FW, FH), px=GRID_PX)
        if truck_alpha is not None:
            a = a * (1.0 - truck_alpha[b0:b1])
        out[b0:b1] = G.over(base[b0:b1], col, a)
        alpha[b0:b1] = a
    return out, alpha
X_OFF = 0
sizes = {}

# --- the stage ------------------------------------------------------------------------------
# Greg, 29 November 2026: the grid background follows the page down, "Truck and shadow and lights
# are left behind". So the stage is the scene with no truck at all, not even its shadow; the shadow,
# the light the lights throw and the haze are layers that scroll away with the truck.
off, empty = load('plate_off')[..., :3], load('plate_bare')[..., :3]

def polygon_cover(poly, ss=4):
    """How much of each stage pixel a convex polygon (stage pixels, x right, y down) covers."""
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

# A glowing panel left in sight to light the truck (Plane.001) is painted out of the stage picture:
# its own face replaced by the stage without it, a few pixels past its edge for its soft rim. Only
# here - the shadow, pools and beams are differences between plates that all have it, so it cancels.
backdrop = empty
if site.get('panels'):
    nop = load('plate_bare_nopanel')[..., :3]
    face = np.zeros((H, W), np.float32)
    for name, poly in site['panels'].items():
        face = np.maximum(face, polygon_cover([tuple(p) for p in poly]))
    face = np.clip(box_blur((box_blur(face, 3) > 0).astype(np.float32), 1), 0.0, 1.0)[..., None]
    backdrop = empty * (1.0 - face) + nop * face
    print('panels painted out:', list(site['panels']), 'pixels %d' % int((face > 0).sum()), flush=True)
stage, grid_a = grid_over(backdrop, 0)
sizes['stage'] = save(dither(stage), 'stage')
print('stage', W, H, sizes['stage'], flush=True)
# The page fades the stage into itself at the page's first line, and at its sides and its own bottom
# edge (index.html, the same numbers); the layers that scroll away carry the edges' fade, worked in
# here (they end well above the line)
yy_, xx_ = np.mgrid[0:H, 0:W].astype(np.float32)
FADE = (np.clip((1.0 - yy_ / H) / 0.08, 0, 1) * np.clip(xx_ / (0.05 * W), 0, 1)
        * np.clip((W - 1 - xx_) / (0.05 * W), 0, 1))[..., None]
del yy_, xx_
# the truck's shadow: what the stage is multiplied by, saved as black with the alpha that does the
# same (flat_layers.py; Safari got the page's multiply wrong). Greg, 29 November 2026: "I want to have a drop shadow
# under the truck, on top of the grid background ... It shouldn't completely occlude the grid, max
# 50% but try and get the drop shadow from scene lighting if possible". Cycles' Shadow Catcher
# (render_site.py, shadow_catch) gives what of the scene's light the truck keeps from the floor, as
# its alpha: its shape is kept, its darkest point made SHADOW_MAX, so the stage and its grid show
# through at half at least. A render without it (older) falls back to the stage with the truck
# casting against the stage without it, which since the even floor is next to nothing.
SHADOW_MAX = 0.5
# Under the even sky (render_site.py, SHADOW_SKY) the truck takes a little of the sky from the floor
# a long way off: a faint haze, 5% at the edges of the box rendered, which would end there in a
# straight line. What it takes below SHADOW_FLOOR is left off, so the shadow fades to nothing well
# inside the box, compact, a drop shadow
SHADOW_FLOOR = 0.06
# The contact shadow (render_site.py, shadow_contact; 3 December 2026, Greg: "a nice contact shadow
# under the truck and wheels, on top of the wireframe Grid ground"): the floor's own ambient
# occlusion out to 0.9 m, laid on with the sky's shadow at CONTACT_MAX where a tire meets the floor -
# darker than the sky's 50%, but only there, fading to nothing 0.9 m out, so the grid's lines dim as
# they come in under the truck and stop short of black only at the tires themselves. Below
# CONTACT_FLOOR is the occlusion pass's own noise, left off as SHADOW_FLOOR is.
CONTACT_MAX = 0.85
CONTACT_FLOOR = 0.01
catch = os.path.join(SRC, 'shadow_catch.png')
if os.path.exists(catch) and 'shadow_box' in site:
    sx0, sy0, sx1, sy1 = site['shadow_box']
    occ = np.zeros((H, W), np.float32)
    occ[sy0:sy1, sx0:sx1] = load('shadow_catch')[..., 3]
    occ = box_blur(occ, 2)                                   # what the denoiser leaves of the noise
    peak = float(np.percentile(occ[occ > 0.02], 99.9)) if (occ > 0.02).any() else 1.0
    print('shadow: the truck keeps %.0f%% of the floor\'s light at most (Shadow Catcher); laid on at %.0f%%'
          % (100 * peak, 100 * SHADOW_MAX), flush=True)
    occ = np.clip((occ - SHADOW_FLOOR) / max(peak - SHADOW_FLOOR, 1e-4), 0.0, 1.0) * SHADOW_MAX
    dark = occ
    if os.path.exists(os.path.join(SRC, 'shadow_contact.exr')):
        ct = np.zeros((H, W), np.float32)
        ct[sy0:sy1, sx0:sx1] = 1.0 - np.clip(load('shadow_contact')[..., 0], 0.0, 1.0)
        ct = box_blur(fill_closed(ct), 1)
        ct_peak = float(np.percentile(ct[ct > 0.05], 99.9)) if (ct > 0.05).any() else 1.0
        print('contact: the floor loses %.0f%% of its ambient light at most (occlusion); laid on at %.0f%%'
              % (100 * ct_peak, 100 * CONTACT_MAX), flush=True)
        ct = np.clip((ct - CONTACT_FLOOR) / max(ct_peak - CONTACT_FLOOR, 1e-4), 0.0, 1.0) * CONTACT_MAX
        dark = 1.0 - (1.0 - occ) * (1.0 - ct)                # each takes its share of what is left
    # the edge of the box rendered: the shadow is gone well before it, but not to the last bit
    edge = np.zeros((H, W), np.float32)
    edge[sy0:sy1, sx0:sx1] = 1.0
    edge = box_blur(np.pad(edge[8:-8, 8:-8], 8), 8)
    shade = 1.0 - (dark * edge)[..., None] * FADE
    shade = np.repeat(shade, 3, axis=-1) if shade.shape[-1] == 1 else shade
    # kept where it darkens by more than a level and a half: far back, where the floor fades out,
    # the catcher leaves a faint line (1-2% before the scaling, nothing to see), which would
    # otherwise stretch the shadow's picture across the whole box
    cast = shade.min(-1) < 1.0 - 1.5 / 255.0
    shade = np.where(cast[..., None], shade, 1.0)
else:
    ratio = off / np.maximum(empty, 1e-4)
    print('shadow: brighter than the empty stage at most %.1f%% (kept at none)' % (100 * (ratio.max() - 1)), flush=True)
    shade = 1.0 - (1.0 - np.clip(ratio, 0.0, 1.0)) * FADE
    # only where the truck really darkens the floor; elsewhere the two plates differ by noise alone
    cast = real_change(empty - off, 0.75 / 255.0, r=8) & (shade.min(-1) < 1.0 - 0.25 / 255.0)
    shade = np.where(cast[..., None], shade, 1.0)
shadow_rect = bbox(cast, pad=4)
sizes['shadow'] = save(F.shadow_rgba(crop(shade, shadow_rect)), 'shadow')
print('shadow rect', shadow_rect, flush=True)
# the color for the page's header bar: the stage's just under it. The stage runs on up behind the
# header (the page's frame sits 3rem under it, with 0.3 of a frame width of stage above the frame,
# its widest 1067 px), so its own top row never shows - and since the overhead light (28 November
# 2026) that row is an arch, 117 in the middle against the 86 that meets the header.
TOP_ROW = int(round(MT - 48.0 * FW / 1067.0))
top = backdrop[TOP_ROW - 4:TOP_ROW + 4, int(0.2 * W):int(0.8 * W)].reshape(-1, 3).mean(0)
# and down its edges, for the page past them
def column(x0, x1):
    c = backdrop[:, x0:x1].mean(1)                             # (H, 3)
    n = 28
    ys = np.linspace(0, H - 1, n).astype(int)
    return [[round(100.0 * y / (H - 1), 2)] + [int(round(255 * v)) for v in c[y]] for y in ys]
edges = {'left': column(0, 6), 'right': column(W - 6, W)}

# --- the light the headlights add, in display space -----------------------------------------
# Two layers: the pools the lights throw on the floor, which scroll away with the truck and stay put
# when it squashes or leans; the haze in the air, which also moves with the truck when it squashes or
# leans (a lamp's glow left behind looked wrong). Both scroll over the grid, which stays, so neither
# can leave holes for its lines: over a line they add, a touch more than Blender's overlay would.
on, on_nohaze = load('plate_on')[..., :3], load('plate_on_nohaze')[..., :3]
pools, haze = on_nohaze - off, on - on_nohaze
xx = np.arange(W, dtype=np.float32)[None, :]
haze_fade = smoothstep(ML - 0.30 * FW, ML + 0.02 * FW, xx)[..., None]
# What each lands on at the top of the page, without the grid's lines: the stage under the shadow,
# then the pools too, under the beams. The pools, and Safari's beams, are saved as a color and an
# alpha that add their light to that with no blend mode (flat_layers.py, 7 December 2026)
under = backdrop * shade
for name, D in (('pools', pools * FADE), ('beams', haze * haze_fade * FADE)):
    print('%s: below zero at most %.1f levels, %.2f%% of pixels'
          % (name, -255 * D.min(), 100 * (D.min(-1) < -1.0 / 255).mean()), flush=True)
    D = np.clip(D, 0.0, None)
    r = bbox(D.max(-1) > 0.75 / 255.0, pad=4)
    light = dither(crop(D, r))
    if name == 'pools':
        sizes['pools'] = save(F.light_rgba(light, crop(under, r)), 'pools')
        pools_rect = r
    else:
        sizes['beams'] = save(light, 'beams')
        sizes['beams_flat'] = save(F.light_rgba(light, crop(under, r)), 'beams_flat')
        beams_rect = r
    under = np.minimum(under + D, 1.0)
    print(name, 'rect', r, flush=True)

# --- Blender's AgX as a table, checked against Blender ----------------------------------------
lut_meta = json.load(open(os.path.join(SRC, 'agx_lut.json')))
lut = load('agx_lut')[..., :3]                                 # top-first: green N-1 at the top
N, LO, HI = lut_meta['n'], lut_meta['lo'], lut_meta['hi']
cube = np.flipud(lut).reshape(N, N, N, 3)                      # [g][b][r]
# for the page: green 0 in the top row, blue blocks across, red across each block
sizes['agx_lut'] = save(cube.reshape(N, N * N, 3), 'agx_lut', fmt='PNG')
cube = np.round(cube * 255) / 255                              # as the page reads it: 8 bits
def agx(lin):
    """The table applied as truck.js applies it: log-spaced, trilinear."""
    t = (np.log2(np.clip(lin, 0, None) + 2.0 ** LO) - LO) / (HI - LO) * (N - 1)
    t = np.clip(t, 0, N - 1 - 1e-6)
    i = np.floor(t).astype(int); f = t - i
    r, g, b = i[..., 0], i[..., 1], i[..., 2]; fr, fg, fb = f[..., 0:1], f[..., 1:2], f[..., 2:3]
    def at(gg, bb, rr): return cube[gg, bb, rr]
    c00 = at(g, b, r) * (1 - fr) + at(g, b, r + 1) * fr
    c01 = at(g, b + 1, r) * (1 - fr) + at(g, b + 1, r + 1) * fr
    c10 = at(g + 1, b, r) * (1 - fr) + at(g + 1, b, r + 1) * fr
    c11 = at(g + 1, b + 1, r) * (1 - fr) + at(g + 1, b + 1, r + 1) * fr
    return (c00 * (1 - fb) + c01 * fb) * (1 - fg) + (c10 * (1 - fb) + c11 * fb) * fg
cl, ca = load('check_lin'), load('check_agx')[..., :3]
solid = cl[..., 3] > 0.999
# through the page's 8 bits too, as the page will see it
err = 255 * np.abs(agx(decode(np.round(encode(cl[..., :3]) * 255) / 255)) - ca).max(-1)[solid]
print('AgX table against Blender, through 8 bits: mean %.2f levels, 99th percentile %.2f, 99.9th %.2f' %
      (err.mean(), np.percentile(err, 99), np.percentile(err, 99.9)), flush=True)

# --- the truck's layers, over its area ----------------------------------------------------------
def truck_only(on_ground, shape, ground_only):
    a = shape[..., 3:4]
    p = np.clip(premul(on_ground) - (1.0 - a) * premul(ground_only), 0.0, None)
    out = np.empty_like(on_ground)
    out[..., :3] = encode(np.where(a > 1e-4, p / np.maximum(a, 1e-4), 0.0)); out[..., 3:] = a
    return out

def frames(prefix):
    """How many renders a sequence has, .exr or .png. Counting .png alone found none in a fresh
    folder, since the layers became .exr: it only worked where an older render had left .pngs."""
    return len({os.path.splitext(os.path.basename(p))[0]
                for ext in ('exr', 'png') for p in glob.glob(os.path.join(SRC, prefix + '*.' + ext))})
frames_door = frames('door_A_') - 1
frames_wheels = frames('wheels_')
GA, GB, T0 = load('door_A_0'), load('door_B_0'), load('door_T_0')
A, B = truck_only(GA, T0, load('door_GA_0')), truck_only(GB, T0, load('door_GB_0'))
sizes['base_A'] = save(A, 'base_A'); sizes['base_B'] = save(B, 'base_B')
doors = {}
for k in range(1, frames_door + 1):
    t = load('door_T_%d' % k)
    doors[k] = (truck_only(load('door_A_%d' % k), t, load('door_GA_%d' % k)),
                truck_only(load('door_B_%d' % k), t, load('door_GB_%d' % k)))
changed = np.zeros((AH, AW), dtype=bool)
for a, b in doors.values():                       # these are encoded already: compare the codes
    changed |= real_change(a[..., :3] * a[..., 3:] - A[..., :3] * A[..., 3:], THRESH) \
               | real_change(b[..., :3] * b[..., 3:] - B[..., :3] * B[..., 3:], THRESH) \
               | real_change(a[..., 3] - A[..., 3], THRESH)
door_rect = bbox(changed)
# outside the real change every frame is the closed door's picture, so nothing else flickers
keep_c = crop(changed, door_rect)[..., None]
for k, (a, b) in doors.items():
    sizes['door_A_%d' % k] = save(np.where(keep_c, crop(a, door_rect), crop(A, door_rect)), 'door_A_%d' % k)
    sizes['door_B_%d' % k] = save(np.where(keep_c, crop(b, door_rect), crop(B, door_rect)), 'door_B_%d' % k)
wheels = {k: truck_only(load('wheels_%d' % k), load('wheels_%d' % k), GB) for k in range(frames_wheels)}
seen = np.zeros((AH, AW), dtype=bool)
for wl in wheels.values():
    seen |= wl[..., 3] > THRESH
wheel_rect = bbox(seen)
for k, wl in wheels.items():
    sizes['wheels_%d' % k] = save(crop(wl, wheel_rect), 'wheels_%d' % k)
mid = frames_wheels // 2
a_truck = np.maximum(T0[..., 3], wheels[mid][..., 3])
solid_t = a_truck > 0.5
ys, xs = np.nonzero(solid_t)
truck_rect = bbox(solid_t, pad=0)
cx, cy = float(xs.mean()), float(ys.mean())
ground_y = int(ys.max())
# the light the lights add on the truck itself and right round it, linear: truck.js adds it to the
# truck where the truck is (its alpha); round it, beams.webp has the same light on the stage
L = np.clip(premul(load('lights_on')) - premul(GB), 0.0, None)
sizes['lights'] = save(opaque(encode(L)), 'lights')

# --- the poster: the truck's area as it first shows, the grid behind the truck ------------------
poster = load('poster')[..., :3]
X_OFF = AX0
poster, _ = grid_over(poster, AY0, truck_alpha=a_truck)
X_OFF = 0
# its floor fades with the stage's (its alpha the page's fade there)
poster = np.concatenate([dither(poster), crop(FADE, [AX0, AY0, AW, AH])], -1)
sizes['poster'] = save(poster, 'poster')

def plate(r):
    """A rect in the truck's area, in the stage."""
    return [r[0] + AX0, r[1] + AY0, r[2], r[3]]
manifest = {
    'size': [W, H], 'scale': SCALE, 'frame': [ML, MT, FW, FH], 'area': [AX0, AY0, AW, AH],
    'paint': [round(v, 4) for v in site.get('paint', [0.0, 1.0, 0.873])],
    'door': {'rect': plate(door_rect), 'frames': frames_door},
    'wheels': {'rect': plate(wheel_rect), 'frames': frames_wheels},
    'lights': {'rect': [AX0, AY0, AW, AH]},
    'beams': {'rect': beams_rect}, 'pools': {'rect': pools_rect}, 'shadow': {'rect': shadow_rect},
    'truck': {'rect': plate(truck_rect), 'center': [round(cx + AX0, 1), round(cy + AY0, 1)], 'ground': ground_y + AY0},
    'lut': {'n': N, 'lo': LO, 'hi': HI}, 'encode': ENC,
    'top': [int(round(255 * v)) for v in top],
    'edges': edges,
}
with open(os.path.join(DST, 'truck.json'), 'w') as f:
    json.dump(manifest, f, indent=1)
print('manifest', json.dumps({k: v for k, v in manifest.items() if k != 'edges'}))
print('bytes', sum(sizes.values()), 'files', len(sizes), 'stage', sizes['stage'], 'beams', sizes['beams'], 'poster', sizes['poster'])
