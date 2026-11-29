"""Blender's 3D viewport floor grid, drawn the way its overlay draws it (overlay_grid frag shader),
for a camera's picture: numpy only, so pack_site.py and a check can both use it.

Greg, 29 November 2026: "I want the viewport background in this scene to be part of the new graphic
on the website including the grid on the ground", "It should look as close to the viewport I see as
possible." No render draws the overlay, so this does, per pixel:

  - where the pixel's ray meets the floor (z = 0) and how fast that point moves per screen pixel
    (the shader's dFdx / dFdy), so a line is about one screen pixel wide at any distance;
  - the grid's levels: in a camera or user view with metric units Blender skips the steps under the
    base unit (ED_view3d_grid_steps), so lines every 1 m, heavier ones every 10 m and 100 m; the
    finest level fades out as it crowds (grid resolution: 4 screen pixels of floor);
  - the faint grid color (theme Grid) and the heavier lines 20 shades lighter (the theme grid is
    light enough that Blender emphasizes lighter), the X and Y axis lines in the theme axis colors
    blended halfway with the grid's and 10 shades darker (DRW_globals_update);
  - the fade toward the horizon: 1 - (1 - |cos|)^4 of the angle between the view and the floor.

The result is a straight color and an alpha, in display space (the theme colors are display
colors), to lay over the render as Blender lays its overlays over the viewport.
"""
import numpy as np

STEPS = [1.0, 10.0, 100.0, 1000.0, 1e4, 1e5, 1e6, 1e7]
DISC_RADIUS = 1.05 / np.sqrt(np.pi)
SMOOTH_A, SMOOTH_B = 0.5 - DISC_RADIUS, 0.5 + DISC_RADIUS


def smoothstep(a, b, x):
    t = np.clip((x - a) / (b - a), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def line(dist):
    """A line's coverage at `dist` screen pixels from it."""
    return 1.0 - smoothstep(SMOOTH_A, SMOOTH_B, dist)


def shade(rgb, s):
    return np.clip(np.asarray(rgb[:3], float) + s / 255.0, 0.0, 1.0)


def theme_colors(grid=(0.3294, 0.3294, 0.3294, 0.502), axis_x=(1.0, 0.2, 0.3216), axis_y=(0.5451, 0.8627, 0.0)):
    """The colors as reasoned from Blender's code (DRW_globals_update). MEASURED below is what
    Greg's viewport actually shows, and what the site uses."""
    g = np.asarray(grid, float)
    emph = shade(g, 20 if g[:3].sum() >= 0.9 else -10)
    ax = shade(0.5 * g[:3] + 0.5 * np.asarray(axis_x), -10)
    ay = shade(0.5 * g[:3] + 0.5 * np.asarray(axis_y), -10)
    return {'grid': g[:3], 'grid_a': g[3], 'emph': emph, 'emph_a': g[3], 'axis_x': ax, 'axis_y': ay}


# Measured on Greg's own viewport (a screenshot of it through the camera, 29 November 2026, against a
# render of the same frame without the grid; calib_grid.py): the lines' color and strength. Blender's
# shader source isn't in the program to read, and the theme's numbers alone came out far too faint.
#   - a line is one screen pixel wide, the profile line() above (measured: full, 0.85, 0.54, 0.16, 0
#     at 0, 0.25, 0.5, 0.75 and 1 pixel from it);
#   - its color: 90 of 255, gray; the X axis (183, 79, 85), the Y axis (92, 145, 26);
#   - its strength by how steeply the view meets the floor there (|cos| of the angle to the floor's
#     normal, the shader's own measure): FADE_S -> FADE_G, from 0.95 near the truck down to nothing
#     by the horizon. The fitted strengths, divided by the shader's crowding blend.
MEASURED = {'grid': np.array([90.0, 90.0, 90.0]) / 255, 'grid_a': 1.0,
            'emph': np.array([104.0, 104.0, 104.0]) / 255, 'emph_a': 1.0,
            'axis_x': np.array([183.0, 79.0, 85.0]) / 255, 'axis_y': np.array([92.0, 145.0, 26.0]) / 255}
FADE_S = [0.0, 0.020, 0.030, 0.037, 0.053, 0.073, 0.098, 0.131, 0.177, 0.212, 1.0]
FADE_G = [0.0, 0.000, 0.050, 0.150, 0.330, 0.453, 0.593, 0.750, 0.946, 0.955, 0.960]


def _floor(u, v, R, C, k, fx, fy, fw, fh):
    """Floor points (x, y) for picture pixels (u, v), and whether the ray meets the floor ahead."""
    xc = (u - (fx + fw / 2.0)) * k
    yc = -(v - (fy + fh / 2.0)) * k
    d = R[:, 0, None, None] * xc + R[:, 1, None, None] * yc - R[:, 2, None, None]
    ahead = d[2] < -1e-9
    t = np.where(ahead, -C[2] / np.where(ahead, d[2], -1.0), 0.0)
    return C[0] + t * d[0], C[1] + t * d[1], ahead


def _draw(width, height, R, C, k, frame, px, c, clip_end):
    fx, fy, fw, fh = frame
    v, u = np.mgrid[0:height, 0:width].astype(np.float64)
    u += 0.5; v += 0.5
    X, Y, ahead = _floor(u, v, R, C, k, fx, fy, fw, fh)
    Xu, Yu, _ = _floor(u + px, v, R, C, k, fx, fy, fw, fh)      # one screen pixel right
    Xv, Yv, _ = _floor(u, v + px, R, C, k, fx, fy, fw, fh)      # one screen pixel down
    dxX, dxY, dyX, dyY = Xu - X, Yu - Y, Xv - X, Yv - Y
    fwx = np.abs(dxX) + np.abs(dyX)
    fwy = np.abs(dxY) + np.abs(dyY)
    fwx = np.maximum(fwx, 1e-9); fwy = np.maximum(fwy, 1e-9)
    # the grid's resolution: how much floor 4 screen pixels across cover, along the view's right
    right = R[:, 0]
    res = 4.0 * np.abs(dxX * right[0] + dxY * right[1])
    steps = np.asarray(STEPS)
    sid = np.searchsorted(steps, res, side='right')            # the first step larger than res
    sid = np.clip(sid, 0, len(steps) - 1)
    s0 = np.where(sid > 0, steps[np.maximum(sid - 1, 0)], 0.0)
    sA = steps[sid]; sB = steps[np.minimum(sid + 1, len(steps) - 1)]; sC = steps[np.minimum(sid + 2, len(steps) - 1)]
    blend = 1.0 - np.clip((res - s0) / np.maximum(sA - s0, 1e-12), 0.0, 1.0)
    blend = blend ** 3

    def grid(scale):
        hx = np.abs(np.mod(X + scale / 2.0, scale) - scale / 2.0) / fwx
        hy = np.abs(np.mod(Y + scale / 2.0, scale) - scale / 2.0) / fwy
        return line(np.minimum(hx, hy))
    gA, gB, gC = grid(sA), grid(sB), grid(sC)
    col = np.broadcast_to(c['grid'], X.shape + (3,)).copy()
    alpha = c['grid_a'] * gA * blend
    # out = mix(out, mix(grid, emphasis, blend), gridB); out = mix(out, emphasis, gridC)
    mid = c['grid'][None, None, :] * (1 - blend[..., None]) + c['emph'][None, None, :] * blend[..., None]
    mid_a = c['grid_a'] * (1 - blend) + c['emph_a'] * blend
    col = col * (1 - gB[..., None]) + mid * gB[..., None]
    alpha = alpha * (1 - gB) + mid_a * gB
    col = col * (1 - gC[..., None]) + c['emph'][None, None, :] * gC[..., None]
    alpha = alpha * (1 - gC) + c['emph_a'] * gC
    # the axes: X runs where y = 0, Y where x = 0, a tenth of a pixel wider than the grid's lines
    axx = line(np.abs(Y) / fwy - 0.1)
    axy = line(np.abs(X) / fwx - 0.1)
    alpha = np.maximum(alpha, axx)
    col = np.where((axx > 1e-8)[..., None], c['axis_x'][None, None, :], col)
    alpha = np.maximum(alpha, axy)
    col = np.where((axy > 1e-8)[..., None], c['axis_y'][None, None, :], col)
    # the fade toward the horizon: Blender's (1 - |cos|)^4 if reasoning from its code, the measured
    # curve for the site
    Vx, Vy, Vz = C[0] - X, C[1] - Y, C[2] - 0.0
    dist = np.sqrt(Vx * Vx + Vy * Vy + Vz * Vz)
    cos = np.abs(Vz / np.maximum(dist, 1e-9))
    if c is MEASURED:
        fade = np.interp(cos, FADE_S, FADE_G)
    else:
        ang = (1.0 - cos) ** 2
        fade = 1.0 - ang * ang
        half = clip_end / 2.0
        fade *= 1.0 - smoothstep(0.0, half, dist - half)
    alpha = np.where(ahead, alpha * fade, 0.0)
    return col, np.clip(alpha, 0.0, 1.0)


def draw_frame(width, height, cam_matrix, lens0, sensor, frame, px=1.0, colors=None, clip_end=1000.0):
    """Grid color (h, w, 3) and alpha (h, w) for a picture `width` x `height` in which the camera's
    own frame (lens `lens0` over `sensor` mm across, horizontal fit) sits at `frame` = (x, y, w, h)
    pixels, top left. `px`: picture pixels per screen pixel of the viewport being copied, so lines
    stay one screen pixel wide."""
    M = np.asarray(cam_matrix, float)
    fx, fy, fw, fh = frame
    k = sensor / lens0 / fw
    return _draw(width, height, M[:3, :3], M[:3, 3], k, frame, px, colors or MEASURED, clip_end)


def over(base, col, alpha, linear=False):
    """The grid over a display-space picture (h, w, 3 in 0..1), as the viewport lays overlays on."""
    a = alpha[..., None]
    if not linear:
        return base * (1 - a) + col * a
    lin = lambda e: np.where(e <= 0.04045, e / 12.92, ((e + 0.055) / 1.055) ** 2.4)
    enc = lambda l: np.where(l <= 0.0031308, l * 12.92, 1.055 * np.clip(l, 0, None) ** (1 / 2.4) - 0.055)
    return enc(lin(base) * (1 - a) + lin(col) * a)
