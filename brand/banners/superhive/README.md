# The Superhive banner

The banner for Tangentsmith's Superhive creator page: the truck from the
home page on Blender's floor grid, headlights on, with the Tangentsmith
wordmark to its left, lit by the beams. It is rendered from the truck scene
itself, not cut from the site's layers. That is why the grid can run edge to
edge and the haze can reach the wordmark.

| File | What it is |
|---|---|
| `tangentsmith_superhive_1200x330.png` | **The banner**, 1x |
| `tangentsmith_superhive_2400x660.png` | **The banner**, 2x |
| `preview_comp_on_dark.png` | The 2x banner over the page's near-black (7, 8, 10), to look at |
| `preview_comp_on_light.png` | The same over white, to see the transparent bottom |
| `layers/` | The 2x layers it is built from (below) |
| `layout.json` | Where the truck and the wordmark landed, from the last build |
| `banner_scene.py` | Lengthens the headlight beams before the render |
| `build_banner.py` | Builds the banner from the renders |

Both banners are RGBA PNGs with straight (not premultiplied) alpha. The
floor, the grid and the light fade to transparent from 78% of the height down
to the bottom. The truck, the wordmark and the glow stay solid.

## The layout

At 1200×330:

| | size | where |
|---|---|---|
| Truck | 343 × 264, 80% of the height | its top 9% down; 97 px in from the right |
| Wordmark | 570 × 78 | 97 px in from the left, centered on the headlights' height |
| Gap between them | 95 px | |

The truck and the wordmark are centered as a group: the margins either side
are equal.

The wordmark is lit by the haze in front of it. Each letter's brightness is
`0.5 + 0.5 × s^0.5`, where `s` is the haze's strength there over its
strongest anywhere on the wordmark. That makes it 1.0 nearest the truck and
0.73 at the "T". The color is off-white (230) times a warm tint
(1.0, 0.93, 0.82). The glow is two blurs of the lit letters added on top: 14
px at half strength and 40 px at 0.3 (at 1x). The letters themselves stay
flat, as in the brand files.

## Remaking it

In **PowerShell**, from the site folder (`cd $HOME\Projects\spacesquirrel.studio`):

1. **Render** the scene into a scratch folder. Blender opens the truck's
   `.blend` without a window and never saves it.

   `& "C:\Program Files\Blender Foundation\Blender 5.3\blender.exe" -b "$HOME\Downloads\KneadyAssets\SemitruckCarToon5.blend" --factory-startup -P brand/banners/superhive/banner_scene.py -P tools/truck/render_site.py -- "$env:TEMP\banner_renders" banner 2000 keep=Plane show=Plane.001 margins=0.85,0.30,0.30,0.25`

   - `banner_scene.py` runs first. It lengthens both headlight beams from the
     scene's 8 m to 14 m, so the haze carries on to the wordmark's first
     letter. The beams get longer, not wider.
   - `render_site.py`'s `banner` mode renders the stage the same way as for
     the home page. It also renders the truck once, as the page first shows
     it.
   - `margins=` widens the stage round the camera's frame: 0.85 of the
     frame's width to the left (where the wordmark is), 0.30 right and top,
     0.25 below. The home page uses 0.55, 0.55, 0.30, 0.60.

2. **Build** the banner from those renders. This takes about two minutes
   and writes everything into this folder.

   `& "C:\Program Files\Blender Foundation\Blender 5.3\blender.exe" -b --factory-startup -P brand/banners/superhive/build_banner.py -- "$env:TEMP\banner_renders"`

The renders are scratch: Windows may clear `TEMP`. To change only the build
options, step 2 is enough while the renders are still there. Otherwise run
step 1 again first.

### Build options

Add these after the renders folder, as `key=value`. Each defaults to the
banner as it is now:

| Option | Default | What it does |
|---|---|---|
| `size=` | `1200x330` | The banner at 1x; it is also written at 2x |
| `truck=` | `0.80` | The truck's height, as a fraction of the banner's |
| `top=` | `0.09` | How far down the truck's top sits, as a fraction of the banner's height |
| `wordmark=` | `2.16` | The wordmark's width, as a multiple of the truck's height |
| `gap=` | `0.36` | The space between the wordmark and the truck, as a fraction of the truck's height |
| `wordmark_y=` | `0.0` | Moves the wordmark down (+) or up (−), as a fraction of the banner's height |
| `fade=` | `0.78,1.0` | Where the bottom fade starts, and where it is fully transparent, as fractions of the height |
| `step=` | `comp` | `stage` or `beams` writes a preview of that step instead (`preview_stage.png`, `preview_beams.png`) |
| `out=` | this folder | Where to write |

For example, a 1500×400 banner with a slightly larger wordmark:

`... build_banner.py -- "$env:TEMP\banner_renders" size=1500x400 wordmark=2.4`

If a size or layout needs more stage than was rendered, the build stops. It
tells you which `margins=` to render step 1 with instead.

## The layers

These are in `layers/` at 2x. They are laid on in this order, the same way
the home page lays on its own:

| Layer | What it is |
|---|---|
| `stage.png` | The backdrop and the floor with no lights, and the grid drawn from the scene's camera (`tools/truck/grid.py`) |
| `shadow.png` | The truck's shadow: the stage is multiplied by it |
| `pools.png` | The headlights' light on the floor, added |
| `beams.png` | The headlights' haze in the air, added |
| `truck.png` | The truck, RGBA |
| `wordmark.png` | The lit wordmark, RGBA |
| `bloom.png` | The wordmark's glow, added |

Two things are painted out of the stage:
- The glowing panel the scene keeps for its light, as on the home page.
- A red streak where the glossy floor reflects something off to the side.
  It sat at the banner's left edge, where it read as a glitch (Greg: "paint
  it out"). It comes out of the beams and pools layers too, or the haze in
  front of it leaves a faint cyan line.
