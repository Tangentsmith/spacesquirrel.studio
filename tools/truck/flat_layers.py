"""The truck's shadow and light as pictures that lie on the page with ordinary transparency, no blend
mode (7 December 2026).

Why: a friend opened the site in Safari and the truck stood in a white box, the headline's last line
lost in it, with a black box to its left. The white box was shadow.webp, the black one beams.webp and
pools.webp, to the pixel: the page laid them on the stage with mix-blend-mode (the shadow multiplied,
the light added, plus-lighter), and Safari blended them with nothing behind them, so a multiply came
out as the shadow's own white and an add as the light's own black. Most likely because the stage
behind is a sticky layer of its own (index.html, .scene-bg), which Safari draws apart from what lies
over it; without a Mac to try it on, that is a reading of the screenshot, not a test. Chrome and
Firefox blend with the stage as written.

Ordinary transparency works everywhere, so each layer becomes a color and an alpha:

  - The shadow: multiplying by a gray s is exactly black laid on at 1 - s (the backdrop times s
    either way). The shadow is gray to under a level, so it is the same picture in every browser.
  - Light: adding L can't be done exactly with an alpha - laying a color on at alpha a always
    takes a from what is behind - but it can be exact over a known backdrop b: a = L / (1 - b),
    the least alpha that reaches it, and the color (L + a b) / a. The backdrop is the stage
    without its grid, where the light lands at the top of the page. So it is exact there, except on
    the grid's lines under the light, which come out dimmer by a (so up to 18 levels where the
    beams are brightest); scrolled, the stage holds still and the light moves on, and it is off by a
    times how much the backdrop changed under it.
    pools.webp, the light on the floor, is faint (6 levels at most, so a is under 0.03): flat, it is
    within 3 levels everywhere, so every browser gets it flat. beams.webp, the haze, reaches 0.75,
    so Chrome and Firefox keep adding it and only Safari gets beams_flat.webp (truck.js).

Plain numpy, no bpy: pack_site.py uses it inside Blender.
"""
import numpy as np


def shadow_rgba(shade):
    """shade: (h, w, 3), what the stage is multiplied by, 1 = none. Black, laid on at 1 - shade."""
    a = 1.0 - shade.mean(-1, keepdims=True)
    return np.concatenate([np.zeros_like(shade), a], -1)


def light_rgba(light, under):
    """light: (h, w, 3), display values added to the stage; under: the same size, the backdrop it
    lands on, without the grid's lines. A color and an alpha that give under + light over under.
    The alpha is rounded up to the 8 bits it is saved in before the color is worked out from it,
    so the color allows for the rounding (and never passes 1)."""
    room = np.maximum(1.0 - under, 1e-3)
    a = np.clip((light / room).max(-1, keepdims=True), 0.0, 1.0)
    a = np.ceil(a * 255.0 - 1e-4) / 255.0
    c = np.where(a > 0, (light + a * under) / np.maximum(a, 1e-6), 0.0)
    return np.concatenate([np.clip(c, 0.0, 1.0), a], -1)


def without_grid(stage, r=3, blur=6):
    """The stage with the grid's lines taken out, for when the grid-free backdrop pack_site.py
    draws them on isn't at hand: each pixel the darkest within r (the lines are brighter than the
    floor and a few pixels wide), then smoothed."""
    h, w = stage.shape[:2]
    p = np.pad(stage, ((r, r), (r, r), (0, 0)), mode='edge')
    low = stage.copy()
    for dy in range(2 * r + 1):
        for dx in range(2 * r + 1):
            np.minimum(low, p[dy:dy + h, dx:dx + w], out=low)
    for axis in (0, 1):
        n = low.shape[axis]
        pad = [(0, 0)] * 3
        pad[axis] = (blur + 1, blur)
        c = np.cumsum(np.pad(low, pad, mode='edge'), axis=axis, dtype=np.float64)
        low = ((np.take(c, np.arange(2 * blur + 1, 2 * blur + 1 + n), axis=axis)
                - np.take(c, np.arange(0, n), axis=axis)) / (2 * blur + 1)).astype(np.float32)
    return low
