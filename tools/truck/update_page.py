"""Bring the home page's numbers from a render up to date with truck/truck.json (pack_site.py's):
the header's color (the backdrop's top), the gradient past the stage's sides, the stage's size,
and where the shadow, pools, beams and poster sit in it.

    python tools/truck/update_page.py [<page.html> <truck.json>]

With no arguments, the site's index.html and truck/truck.json.
"""
import json, os, re, sys

SITE = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
page = sys.argv[1] if len(sys.argv) > 1 else os.path.join(SITE, 'index.html')
manifest = sys.argv[2] if len(sys.argv) > 2 else os.path.join(SITE, 'truck', 'truck.json')
m = json.load(open(manifest))
W, H = m['size']
s = open(page, encoding='utf-8', newline='').read()
n0 = s


def sub(pattern, repl, count=1):
    global s
    s, n = re.subn(pattern, repl, s, count=count)
    if n != count:
        raise SystemExit('not found: %s' % pattern)


def hexc(rgb):
    return '#%02X%02X%02X' % tuple(rgb)


def pct(v, total):
    return ('%.5g' % (100.0 * v / total)) + '%'


top = m['top']
sub(r':root\{--head-top:#[0-9A-Fa-f]{6}\}', ':root{--head-top:%s}' % hexc(top))
sub(r'const TOP = \[\d+, \d+, \d+\]', 'const TOP = [%d, %d, %d]' % tuple(top))

# past the stage's sides: the mean of its two edges, a stop where the color changes
L, R = m['edges']['left'], m['edges']['right']
stops = [(l[0], [round((a + b) / 2) for a, b in zip(l[1:], r[1:])]) for l, r in zip(L, R)]
keep = []
for i, (p, c) in enumerate(stops):
    prev = stops[i - 1][1] if i else None
    nxt = stops[i + 1][1] if i + 1 < len(stops) else None
    if c != prev or c != nxt:
        keep.append('%s %s%%' % (hexc(c), ('%g' % p)))
sub(r'(\.scene-sides\{[^}]*?background:)linear-gradient\([^;]*\);',
    r'\1linear-gradient(' + ','.join(keep) + ');')

sub(r'aspect-ratio:\d+/\d+;touch-action:pan-y', 'aspect-ratio:%d/%d;touch-action:pan-y' % (W, H))
sub(r'(<img class="scene-plate" src="truck/stage\.webp[^"]*" alt="" )width="\d+" height="\d+"',
    r'\1width="%d" height="%d"' % (W, H))


def place(cls, rect):
    x, y, w, h = rect
    sub(r'(<img class="%s" [^>]*?style=")left:[^;]+;top:[^;]+;width:[^;]+;height:[^"]+"' % cls,
        r'\1left:%s;top:%s;width:%s;height:%s"' % (pct(x, W), pct(y, H), pct(w, W), pct(h, H)))


place('shadow', m['shadow']['rect'])
place('pools', m['pools']['rect'])
place('beams', m['beams']['rect'])
place('truck-poster', m['area'])
open(page, 'w', encoding='utf-8', newline='').write(s)
print('updated: top %s, %d side stops, shadow %s pools %s beams %s area %s' % (
    hexc(top), len(keep), m['shadow']['rect'], m['pools']['rect'], m['beams']['rect'], m['area']))

# The other pages have the same stage behind them (Greg, 29 November 2026: "I'd like this
# background to be present on all pages on the site"), drawn by style.css: the same top color, side
# colors and stage shape there. Only when the page is the site's own index.html.
if len(sys.argv) <= 1:
    css = os.path.join(SITE, 'style.css')
    s = open(css, encoding='utf-8', newline='').read()
    sub(r':root\{--head-top:#[0-9A-Fa-f]{6}\}', ':root{--head-top:%s}' % hexc(top))
    sub(r'(html::before\{[^}]*?background:)linear-gradient\([^;]*\);',
        r'\1linear-gradient(' + ','.join(keep) + ');')
    sub(r'aspect-ratio:\d+/\d+;(\s*)background:url\(truck/stage\.webp',
        r'aspect-ratio:%d/%d;\1background:url(truck/stage.webp' % (W, H))
    open(css, 'w', encoding='utf-8', newline='').write(s)
    print('updated style.css: top %s, %d side stops, stage %d x %d' % (hexc(top), len(keep), W, H))
