# Rebuilding the Kneady docs

The pages under `docs/` (the docs front page, the guide, Writing a tutorial,
and the clips in `docs/media/`) are made by `build_docs.py` from the Kneady
repository. **Don't edit them by hand:** the next build replaces them. Change
`docs/GUIDE.md`, `docs/TUTORIALS.md` or a `tutorial.json` in Kneady, then build
again. Edit `docs/docs.js` (the clip player) by hand; the build leaves it alone.

| File | What it is |
|---|---|
| `build_docs.py` | Makes every docs page from Kneady's `docs/` and `tutorials/` |
| `docs_config.json` | Which tutorial clips go in which part of the guide, and what is Pro-only |
| `bump_version.py` | Bumps the `?v=` number on every page after a CSS or JS change |
| `truck/render_site.py` | Renders the home page's truck and its stage from the truck's `.blend` |
| `truck/pack_site.py` | Packs those renders into `truck/`, drawing Blender's floor grid on the stage (`truck/grid.py`) |
| `truck/flat_layers.py` | Turns the truck's shadow and light into pictures that need no blend mode (for Safari), for `pack_site.py` |
| `truck/update_page.py` | Writes the numbers a render changes into `index.html` |

## Remaking the truck on the home page

The home page's truck stands on its own stage: Greg's truck scene as his
Blender viewport shows it, from the scene's camera, with the Dark Stage
backdrop, the floor and Blender's floor grid (`truck/stage.webp`). The stage
stays put. Over it, `truck.js` puts together the truck you can hover and drag
from a set of renders in `truck/`:
- the truck's drop shadow (`shadow.webp`), from the scene's own light: a
  Cycles render with the floor as a Shadow Catcher, the truck unseen but still
  blocking light. It is laid on at 50% at its darkest, so the grid shows
  through (`SHADOW_MAX` in `pack_site.py`). Under it is a contact shadow,
  the floor's own ambient occlusion out to 90 cm (`CONTACT_DISTANCE` in
  `render_site.py`): darker where the tires and the truck meet the floor,
  85% at the darkest (`CONTACT_MAX`), and fading to nothing 90 cm out, so
  the grid's lines dim as they run in under the truck;
- the truck with white and with black paint, so the page can recolor it;
- the door at 16 more angles;
- the front wheels at 17 steering angles. The page shows the nearest, never a
  blend of two;
- the light the headlights add to the truck, and what they throw on the stage
  (`beams.webp`, `pools.webp`).

The shadow and the light on the floor are pictures with transparency, laid
on as they are; the light in the air (`beams.webp`) is added with a blend
mode, except in Safari, which gets `beams_flat.webp` instead. Safari blended
the shadow and the light with nothing behind them, so the truck stood in a
white box beside a black one (7 December 2026). `flat_layers.py` explains it
and makes those pictures; `pack_site.py` uses it. To see what Safari shows,
in any browser, add `?flat-light` to the page's address
(http://localhost:8000/?flat-light).

It tones them with Blender's own AgX (`agx_lut.png`). Remake them after
changing the truck scene in Blender. The page reads the frame counts and
sizes from `truck/truck.json`. `update_page.py` writes in the few numbers
`index.html` keeps itself: the header's color, the colors past the stage's
sides, and where each layer sits. Every other page has the same stage behind
it, without the truck, drawn by `style.css`; `update_page.py` writes the
header's color and the side colors there too, and `bump_version.py` the
stage picture's `?v=` number.

**What the render shows** is the scene as saved, with what its viewport
shows: an object hidden in the viewport stays out of the render, whatever its
camera icon says. Two settings at the end of step 2 change that:
- **`keep=`** names objects to render even though the viewport hides them.
  `Plane` is the floor, left out of the viewport: in `SemitruckCarToon5.blend`
  its collection, Trailer, is excluded from the view layer, so the render
  links it into the scene for the renders (the file is never saved).
- **`show=`** names glowing panels to keep in the camera's sight. EEVEE only
  takes light from a glowing surface that's inside the render, so the render
  takes in `Plane.001`, the panel above the truck. `pack_site.py` then paints
  the panel out of the stage, keeping its light.

The color the truck starts in is the scene's own paint. The grid's origin is
the scene's origin, as in Blender's viewport: under the truck's front tires
since 29 November 2026 (and again in the rebuilt truck of 3 December 2026,
whose scene was moved 4.194 m to put them there). The floor's light is the
scene's too. In `SemitruckCarToon3.blend` `Stage Rim L` lit the truck but not
the floor (light linking: the floor excluded in its Light Linking collection);
`SemitruckCarToon5.blend` has no light linking, so the rim lights the floor a
little as well.

The truck's parts are found by what they are, not by name: every mesh the
render shows is the truck, the front wheels are whatever the `Steer` property
on `Carpaint` turns (and what rides on it), the door is `DL`'s `Open`, and
the paint and lights are `Carpaint`'s properties.

In **PowerShell** (Start menu, type `PowerShell`, open it), with the truck's
`.blend` saved:

1. Go to the site folder: `cd $HOME\Projects\spacesquirrel.studio`
2. Render into a scratch folder (about nine minutes; Blender opens the file
   without a window and never saves it):
   `& "C:\Program Files\Blender Foundation\Blender 5.3\blender.exe" -b "$HOME\Downloads\KneadyAssets\SemitruckCarToon5.blend" --factory-startup -P tools/truck/render_site.py -- "$env:TEMP\truck_layers" all keep=Plane show=Plane.001`
3. Pack them into `truck/`:
   `& "C:\Program Files\Blender Foundation\Blender 5.3\blender.exe" -b --factory-startup -P tools/truck/pack_site.py -- "$env:TEMP\truck_layers" truck`
4. Write the new numbers into the page:
   `& "C:\Program Files\Blender Foundation\Blender 5.3\5.3\python\bin\python.exe" tools/truck/update_page.py`
5. Bump the version number, so browsers fetch the new renders instead of ones
   they kept (the page asks for the truck's files with it):
   `& "C:\Program Files\Blender Foundation\Blender 5.3\5.3\python\bin\python.exe" tools/bump_version.py`
6. Look at it in a browser. The page can't read its files straight from disk,
   so serve the folder with the Python that comes with Blender:
   `& "C:\Program Files\Blender Foundation\Blender 5.3\5.3\python\bin\python.exe" -m http.server 8000`
   then open http://localhost:8000 and press **Ctrl+C** in PowerShell when
   done. Publish as usual.

`render_site.py`'s other modes, in place of `all` in step 2, are quicker
checks: `probe` renders the stage and the truck without its layers, and
`ref` renders the camera's frame as the scene looks. `banner` renders the
stage and the truck once, for a still picture; with `margins=L,R,T,B` it
widens the stage to one side (the Superhive banner,
`brand/banners/superhive/README.md`).

The home page's styles are its own, inside `index.html`. Every other page
uses `style.css`.

## Each release

### The easy way: ask Claude

In a Claude chat linked to this computer, with `C:\Users\Greg\Projects\Kneady`
added as a folder, say:

> Rebuild the Kneady docs on spacesquirrel.studio from my Kneady folder,
> following tools/README.md, check the pages, and push.

### Doing it yourself

**Once, to set up** (in **PowerShell**: Start menu, type `PowerShell`, open
it):

1. Install Python from python.org. In the installer, tick **Add python.exe to
   PATH**.
2. Install ffmpeg: `winget install Gyan.FFmpeg`
3. Install the two Python packages: `python -m pip install markdown-it-py beautifulsoup4`
4. Get the site: `cd $HOME\Projects` then
   `git clone https://github.com/Tangentsmith/spacesquirrel.studio.git`
5. Close PowerShell and open it again, so it finds ffmpeg.

**Every release** (in **PowerShell**):

1. Go to the site folder and get the latest:
   `cd $HOME\Projects\spacesquirrel.studio` then `git pull`
2. Build: `python tools/build_docs.py --source $HOME\Projects\Kneady`
   It only reads your Kneady folder. New or changed clips are encoded; the
   rest are skipped. At the end it lists warnings, such as a tutorial with no
   summary. A message starting `build_docs:` means it stopped: usually a guide
   heading or clip was renamed. Fix the name in `tools/docs_config.json` and
   run it again.
3. Look at it: `python -m http.server 8000`, then open
   http://localhost:8000/docs/ in your browser. Press **Ctrl+C** in PowerShell
   to stop it.
4. Publish:
   `git add -A` then
   `git commit -m "Docs for Kneady 1.0.1"` (your version) then
   `git push`
   GitHub Pages updates the site a minute or two later.

If you changed `style.css`, `truck.js` or `docs/docs.js`, run
`python tools/bump_version.py` and then the build (step 2) again before you
publish, so browsers load the new files.

## What the build does

- **Guide** and **Writing a tutorial** come from `GUIDE.md` and `TUTORIALS.md`,
  read as GitHub reads Markdown, so links like `#toggles` keep working.
- **Clips** listed in `docs_config.json` are put into the guide as examples.
  Each `section` is a heading's id: the heading in lower case, spaces as `-`,
  punctuation dropped. `after` is how the paragraph or list item the clips
  follow starts. Leave `after` out to put the clips at the end of the section.
- **Web copies** of the clips: H.264, yuv420p, no sound, with the index at the
  front so they start playing at once (plays in Chrome, Safari and Firefox),
  plus a still of each clip's last frame. Clips the guide no longer uses are
  deleted. `docs/media/sources.json` remembers what was encoded.
- **Tutorials list** on the docs front page comes from each `tutorial.json`'s
  title, summary and order, numbered as Kneady's menu numbers them.
- **Pro-only:** a paragraph starting with a phrase in `pro_only` gets a
  **Pro** badge. Add phrases there when the guide describes Pro features.
- **Header and footer** are copied from `support.html`, so the docs follow the
  rest of the site when those change.
