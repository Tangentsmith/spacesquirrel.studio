# The LinkedIn cover

The cover image for Tangentsmith's LinkedIn page: the Superhive banner's scene,
rendered wider and laid out again so the page's logo doesn't cover the
wordmark.

![The cover on a mock LinkedIn page](preview_on_page.png)

**Upload:** `tangentsmith_linkedin_3024x512.jpg`

| File | What it is |
|---|---|
| `tangentsmith_linkedin_3024x512.jpg` | **The cover to upload**, 2x |
| `tangentsmith_linkedin_1512x256.jpg` | The same at LinkedIn's own size |
| `tangentsmith_linkedin_*.png` | Both without JPEG compression |
| `preview_on_page.png` | The cover on a mock page, with the logo over it |
| `layout.json` | Where the truck and the wordmark landed |

## The layout

LinkedIn asks for 1512 × 256, PNG or JPEG, under 3 MB, and recommends JPEG
([its page image sizes](https://www.linkedin.com/help/linkedin/answer/a563309),
read 18 December 2026). In those pixels:

| | x | y |
|---|---|---|
| LinkedIn's logo covers | 45 to 286 | 134 to the bottom |
| Clear on every screen | 340 to 1362 | 28 to 200 |
| Wordmark | 416 to 948 | 102 to 175 |
| Truck | 1022 to 1288 | 23 to 228 |

LinkedIn doesn't publish the first two rows. They are ManyPixels' measurements
of live desktop pages
([their guide](https://www.manypixels.co/blog/social-media-design/linkedin-banner-size),
October 2026). The phone app's logo was not measured.

Next to the Superhive banner, the wordmark is larger against the truck (2.6
times its height, not 2.16), so it reads on a phone. The bottom is solid: a
JPEG has no transparency.

## Remaking it

In **PowerShell**, from the site folder (`cd $HOME\Projects\spacesquirrel.studio`).
The scripts are the Superhive banner's; its README explains them.

1. **Render**, about a minute:

   `& "C:\Program Files\Blender Foundation\Blender 5.3\blender.exe" -b "$HOME\Downloads\KneadyAssets\SemitruckCarToon5.blend" --factory-startup -P brand/banners/superhive/banner_scene.py -P tools/truck/render_site.py -- "$env:TEMP\linkedin_renders" banner 1400 keep=Plane show=Plane.001 margins=2.10,0.60,0.30,0.25 beam_length=18`

2. **Build** into a scratch folder, then copy the four images here:

   `& "C:\Program Files\Blender Foundation\Blender 5.3\blender.exe" -b --factory-startup -P brand/banners/superhive/build_banner.py -- "$env:TEMP\linkedin_renders" size=1512x256 left=0.275 wordmark=2.6 fade=none name=tangentsmith_linkedin jpg=95 out="$env:TEMP\linkedin_banner"`

`left=` is where the wordmark starts, as a fraction of the width. Raise it to
move the wordmark and truck further from the logo.
