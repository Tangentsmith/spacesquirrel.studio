// A tiny Kneady, on the demo truck. Hover the truck: it lights up and its button shows. Drag the
// truck or its button up and down to squash it, sideways to lean it. Click the button for its menu:
// Color, Lights, Door and Wheels.
//
// The truck stands on Greg's own stage, as his Blender viewport shows it (29 November 2026: "I want
// the viewport background in this scene to be part of the new graphic on the website including the
// grid on the ground"): stage.webp, rendered in the scene's view transform (AgX) with the truck
// unseen but casting its real shadow, Blender's floor grid drawn on. Over it:
//   - beams.webp, what the headlights add to the stage, added as light (mix-blend-mode: plus-lighter),
//     shown while the lights are on;
//   - the truck, composed here from its layers (truck/*.webp, made by tools/truck): white paint and
//     black paint, the door at more angles, the front wheels at many steering angles and the light
//     the lights add to it. They are linear light; this script composes them in linear light (a paint
//     color is black paint plus the color times the difference) and puts the result through
//     Blender's AgX (agx_lut.png, a table made by Blender itself), so any color, the lights, the
//     door and the wheels all come out as Blender renders them. The door and the wheels show the
//     frame nearest, never a blend.
// Squash and lean are a 2D squash and slant of the truck and its beams about where it meets the
// ground (CSS transforms); the stage, and the shadow in it, stay put.
//
// The buttons are drawn as Kneady draws its own (Kneady's draw.py, _draw_buttons): a dark circle
// edged in the region's color, its icon in a lighter shade of that color with a dark edge, filled
// with the lighter shade under the mouse, filled with the color while a toggle is on, a small
// badge on the rim of a button that opens a menu, a name in a dark box under the mouse, and a
// menu's buttons in a ring round its own: the first at the top, then clockwise. Greg, 22 November
// 2026: "The buttons on the website should look like the default kneady buttons."
(function () {
  const stage = document.querySelector('.truck-stage');
  if (!stage) return;
  const ROOT = stage.dataset.src || 'truck/';
  // the truck's files are fetched with this script's own ?v=, so a new version of the page loads
  // the new renders, not ones the browser kept from before (GitHub Pages lets it keep them 10 minutes)
  const VERSION = (document.currentScript && new URL(document.currentScript.src).search) || '';
  const canvas = stage.querySelector('.truck-canvas');
  const ctx = canvas.getContext('2d');
  const beamsEl = stage.querySelector('.beams');
  // Safari gets the beams as a picture with transparency, beams_flat.webp, laid on as it is: it drew
  // the light they add (mix-blend-mode: plus-lighter) as a black box (a friend's screenshot,
  // 7 December 2026; index.html, the truck's layers). The class goes on once the picture is in, or
  // Safari shows the old one as it is, black, until then. The same test as index.html's: a system
  // font only Safari's engine knows. ?flat-light in the page's address does it in any browser, to see
  // what Safari shows
  const FLAT = CSS.supports('font', '-apple-system-body') || /[?&]flat-light\b/.test(location.search);
  if (FLAT && beamsEl) {
    beamsEl.addEventListener('load', () => beamsEl.classList.add('is-flat'), { once: true });
    beamsEl.src = ROOT + 'beams_flat.webp' + VERSION;
  }
  const svg = stage.querySelector('svg');
  const hint = document.querySelector('.stage-hint');
  const still = matchMedia('(prefers-reduced-motion: reduce)').matches;
  const NS = 'http://www.w3.org/2000/svg';

  // ----- Kneady's look -----
  const REGION = [0.95, 0.55, 0.2];                 // the truck's Body region in Blender
  const bright = REGION.map(c => Math.min(c + 0.25, 1));
  const rgb = (c, a = 1) => `rgba(${c.map(v => Math.round(v * 255)).join(',')},${a})`;
  const COLOR = rgb(REGION, 0.95), BRIGHT = rgb(bright), FULL = rgb(REGION);
  const DARK = 'rgba(13,13,15,0.95)', IDLE = 'rgba(20,20,23,0.8)', LABEL_FILL = 'rgba(13,13,15,0.8)';
  // The hovered truck is outlined, Kneady's Highlight: Outline, not filled (its default, Fill):
  // a fill in the region's color would hide the paint the Color button has just changed
  const OUTLINE_PX = 3.5;                           // the band round the truck, outside its edge
  const RADIUS_PX = 17;                             // Kneady's Medium (14 px) at a 1.2 interface scale
  const SPACING = 34 / 14, BADGE = 0.22, GRAPHIC = 0.78;
  const SPAN = 0.86, SHAFT = 0.15, HEAD = 0.46, HEAD_LENGTH = 0.3, EDGE = 0.085;

  // ----- the truck's state -----
  const S = { hue: 0, sat: 1, val: 0.873, lights: true, door: 0, steer: 0, sy: 1, lean: 0 };
  const SY_MIN = 0.6, SY_MAX = 1.3, LEAN_MAX = 0.3;
  let M = null;                                     // truck.json
  let W = 1000, H = 800;                            // the stage's size; coordinates below are in it

  // ----- decoding the layers: their 8 bits back to linear light (tools/truck's encode) -----
  const DEC = new Float32Array(256);
  function decoder(e) {
    const lin = c => c <= 0.04045 ? c / 12.92 : Math.pow((c + 0.055) / 1.055, 2.4);
    const enc = l => l <= 0.0031308 ? l * 12.92 : 1.055 * Math.pow(l, 1 / 2.4) - 0.055;
    const y0 = enc(e.s0), logmax = Math.log2(1 + (e.max / e.scale - e.s0) / e.k);
    for (let i = 0; i < 256; i++) {
      const y = i / 255;
      DEC[i] = y <= y0 ? lin(y) * e.scale : (e.s0 + e.k * (Math.pow(2, (y - y0) / (1 - y0) * logmax) - 1)) * e.scale;
    }
  }

  // ----- Blender's AgX: a cube of its output, log-spaced; trilinear between its points -----
  let LUT = null, LN = 0, LLO = 0, LK = 0, LEPS = 0, LMAX = 0;
  function lutFrom(img, m) {
    const { d, w } = pixels(img), n = m.n;
    LUT = new Float32Array(n * n * n * 3);
    for (let g = 0; g < n; g++) for (let b = 0; b < n; b++) for (let r = 0; r < n; r++) {
      const s = 4 * (g * w + b * n + r), o = 3 * ((g * n + b) * n + r);
      LUT[o] = d[s]; LUT[o + 1] = d[s + 1]; LUT[o + 2] = d[s + 2];
    }
    LN = n; LLO = m.lo; LK = (n - 1) / (m.hi - m.lo); LEPS = Math.pow(2, m.lo); LMAX = n - 1 - 1e-4;
  }
  // linear light (straight, not premultiplied) to sRGB bytes through AgX, into out[o..o+2]
  function agx(out, o, r, g, b) {
    let tr = (Math.log2((r > 0 ? r : 0) + LEPS) - LLO) * LK, tg = (Math.log2((g > 0 ? g : 0) + LEPS) - LLO) * LK, tb = (Math.log2((b > 0 ? b : 0) + LEPS) - LLO) * LK;
    tr = tr < 0 ? 0 : tr > LMAX ? LMAX : tr; tg = tg < 0 ? 0 : tg > LMAX ? LMAX : tg; tb = tb < 0 ? 0 : tb > LMAX ? LMAX : tb;
    const ir = tr | 0, ig = tg | 0, ib = tb | 0, fr = tr - ir, fg = tg - ig, fb = tb - ib;
    const n = LN, dR = 3, dB = 3 * n, dG = 3 * n * n, p = 3 * ((ig * n + ib) * n + ir);
    for (let c = 0; c < 3; c++) {
      const q = p + c;
      const c00 = LUT[q] + (LUT[q + dR] - LUT[q]) * fr, c01 = LUT[q + dB] + (LUT[q + dB + dR] - LUT[q + dB]) * fr;
      const c10 = LUT[q + dG] + (LUT[q + dG + dR] - LUT[q + dG]) * fr, c11 = LUT[q + dG + dB] + (LUT[q + dG + dB + dR] - LUT[q + dG + dB]) * fr;
      const c0 = c00 + (c01 - c00) * fb, c1 = c10 + (c11 - c10) * fb;
      out[o + c] = c0 + (c1 - c0) * fg + 0.5;
    }
  }

  // an image, once loaded. Its load event, not decode(): decode() turned down good images when
  // several large ones were decoding at once ("The source image cannot be decoded")
  function image(name, ext = '.webp') {
    return new Promise((done, fail) => {
      const img = new Image();
      img.onload = () => done(img);
      img.onerror = () => fail(new Error('could not load ' + name));
      img.src = ROOT + name + ext + VERSION;
    });
  }
  // an image's straight bytes, 4 a pixel
  function pixels(img) {
    const c = document.createElement('canvas');
    c.width = img.naturalWidth; c.height = img.naturalHeight;
    const x = c.getContext('2d', { willReadFrequently: true });
    x.drawImage(img, 0, 0);
    return { d: x.getImageData(0, 0, c.width, c.height).data, w: c.width, h: c.height };
  }
  // premultiplied linear color (3 a pixel) and alpha: for the layers read at every pixel
  function decode(img, opaque) {
    const { d, w, h } = pixels(img), n = d.length / 4;
    const p = new Float32Array(n * 3), a = new Float32Array(n);
    for (let i = 0; i < n; i++) {
      const al = opaque ? 1 : d[4 * i + 3] / 255;
      a[i] = al;
      p[3 * i] = DEC[d[4 * i]] * al; p[3 * i + 1] = DEC[d[4 * i + 1]] * al; p[3 * i + 2] = DEC[d[4 * i + 2]] * al;
    }
    return { p, a, w, h };
  }
  // the truck and its lights decoded; the door's and the wheels' many frames kept as
  // bytes (a quarter of the memory), decoded at the pixels a frame covers
  const L = { doorA: [], doorB: [], wheels: [] };

  // ----- composing: the truck's area, every pixel the truck covers -----
  let work = null, composed = null, tint = null, cImg = null, tImg = null, mask = null;
  const MARGIN = 16;                                // the canvas reaches this far round the area, for the outline
  function rect(r) { return { x: r[0], y: r[1], w: r[2], h: r[3] }; }
  function hsv(h, s, v) {                           // Blender's HSV node: the values come out linear
    h = ((h % 1) + 1) % 1 * 6; const i = Math.floor(h), f = h - i;
    const p = v * (1 - s), q = v * (1 - s * f), t = v * (1 - s * (1 - f));
    return [[v, t, p], [q, v, p], [p, v, t], [p, q, v], [t, p, v], [v, p, q]][i % 6];
  }
  // The frame nearest a value 0..1 over n steps, or the nearest loaded one. Never a blend of two:
  // Greg, 22 November 2026: "as I use the controls there are these semi transparent in-between
  // frames that are very disorienting". `frame(k)` is undefined while frame k is loading.
  function nearest(v, n, frame) {
    const want = Math.round(Math.min(Math.max(v, 0), 1) * n);
    for (let off = 0; off <= n; off++) {
      if (want - off >= 0 && frame(want - off) !== undefined) return frame(want - off);
      if (want + off <= n && frame(want + off) !== undefined) return frame(want + off);
    }
  }
  // the door's frame k: 0 is the truck itself (null), 1.. its crops once loaded
  const doorFrame = k => k === 0 ? null : L.doorA[k] && L.doorB[k] ? [L.doorA[k], L.doorB[k]] : undefined;
  const wheelFrame = k => L.wheels[k];

  function compose() {
    if (!M || !L.A || !LUT) return;
    stage.classList.toggle('lights-off', !S.lights);   // the beams over the stage, and the page's headline
    const [cr, cg, cb] = hsv(S.hue, S.sat, S.val);
    const D = M.door, Wh = M.wheels;
    const df = nearest(S.door, D.frames, doorFrame);              // null: the door shut
    const wf = nearest((S.steer + 1) / 2, Wh.frames - 1, wheelFrame);
    const dA = df && df[0], dB = df && df[1];
    const out = cImg.data, tout = tImg.data, lp = L.lights.p, lit = S.lights;
    const ww = work.w, wh = work.h, X0 = work.x, Y0 = work.y;
    for (let y = 0; y < wh; y++) {
      const gy = y + Y0;
      for (let x = 0; x < ww; x++) {
        const gx = x + X0, i = y * ww + x, o = 4 * i;
        let al = L.A.a[i];
        let ar = L.A.p[3 * i], ag = L.A.p[3 * i + 1], ab = L.A.p[3 * i + 2];
        let br = L.B.p[3 * i], bg = L.B.p[3 * i + 1], bb = L.B.p[3 * i + 2];
        // the door at the frame nearest its opening
        if (dA && gx >= D.x && gx < D.x + D.w && gy >= D.y && gy < D.y + D.h) {
          const q = 4 * ((gy - D.y) * D.w + (gx - D.x)), da = dA.d, db = dB.d;
          al = da[q + 3] / 255;
          const bl = db[q + 3] / 255;
          ar = DEC[da[q]] * al; ag = DEC[da[q + 1]] * al; ab = DEC[da[q + 2]] * al;
          br = DEC[db[q]] * bl; bg = DEC[db[q + 1]] * bl; bb = DEC[db[q + 2]] * bl;
        }
        // the paint: black paint plus the color times what white paint adds
        let r = br + cr * (ar - br), g = bg + cg * (ag - bg), b = bb + cb * (ab - bb);
        // the front wheels, over the truck
        if (wf && gx >= Wh.x && gx < Wh.x + Wh.w && gy >= Wh.y && gy < Wh.y + Wh.h) {
          const q = 4 * ((gy - Wh.y) * Wh.w + (gx - Wh.x)), wd = wf.d, wa = wd[q + 3] / 255;
          if (wa > 0) {
            const k = 1 - wa;
            r = DEC[wd[q]] * wa + r * k; g = DEC[wd[q + 1]] * wa + g * k; b = DEC[wd[q + 2]] * wa + b * k;
            al = wa + al * k;
          }
        }
        mask[i] = al;
        tout[o + 3] = al * 255 + 0.5;
        if (al < 0.002) { out[o + 3] = 0; continue; }
        // the light the lights add, where the truck is: round it, beams.webp has it on the stage
        if (lit) { r += lp[3 * i] * al; g += lp[3 * i + 1] * al; b += lp[3 * i + 2] * al; }
        const inv = 1 / al;
        agx(out, o, r * inv, g * inv, b * inv);
        out[o + 3] = al * 255 + 0.5;
      }
    }
    composed.getContext('2d').putImageData(cImg, 0, 0);
    tint.getContext('2d').putImageData(tImg, 0, 0);
    outlineFor();
  }

  // the outline: the truck's shape grown by the band, less the shape itself
  let outline = null;
  function outlineFor() {
    if (!tint) return;
    if (!outline) { outline = document.createElement('canvas'); outline.width = work.w + 2 * MARGIN; outline.height = work.h + 2 * MARGIN; }
    const o = outline.getContext('2d'), w = Math.min(OUTLINE_PX * unit, MARGIN - 1);
    o.globalCompositeOperation = 'source-over';
    o.clearRect(0, 0, outline.width, outline.height);
    for (let i = 0; i < 24; i++) {
      const a = i * Math.PI / 12;
      o.drawImage(tint, MARGIN + Math.cos(a) * w, MARGIN + Math.sin(a) * w);
    }
    o.globalCompositeOperation = 'destination-out';
    o.drawImage(tint, MARGIN, MARGIN);
    o.globalCompositeOperation = 'source-over';
  }

  // ----- drawing: the truck squashed and leaned about where it meets the ground -----
  const ground = () => ({ x: M.truck.center[0], y: M.truck.ground });
  function squash() { const sy = S.sy; return [Math.pow(sy, -0.35), sy]; }   // squashed, it spreads a little
  function toScreen(p) {
    const G = ground(), [sx, sy] = squash();
    return { x: G.x + sx * (p.x - G.x) - S.lean * (p.y - G.y), y: G.y + sy * (p.y - G.y) };
  }
  function fromScreen(p) {
    const G = ground(), [sx, sy] = squash();
    const y = G.y + (p.y - G.y) / sy;
    return { x: G.x + (p.x - G.x + S.lean * (y - G.y)) / sx, y };
  }
  // an element over the stage at rect r (stage pixels), squashed and leaned with the truck
  function place(el, r) {
    el.style.left = (100 * r.x / W) + '%'; el.style.top = (100 * r.y / H) + '%';
    el.style.width = (100 * r.w / W) + '%'; el.style.height = (100 * r.h / H) + '%';
  }
  function follow(el, r) {
    const G = ground(), [sx, sy] = squash();
    el.style.transformOrigin = `${100 * (G.x - r.x) / r.w}% ${100 * (G.y - r.y) / r.h}%`;
    el.style.transform = sx === 1 && sy === 1 && S.lean === 0 ? '' : `matrix(${sx},0,${-S.lean},${sy},0,0)`;
  }
  let drawQueued = false, canvasRect = null;
  function draw() {
    drawQueued = false;
    if (!composed) return;
    ctx.clearRect(0, 0, canvas.width, canvas.height);
    ctx.drawImage(composed, MARGIN, MARGIN);
    if (active && !drag && outline) ctx.drawImage(outline, 0, 0);
    follow(canvas, canvasRect);
    if (beamsEl) follow(beamsEl, M.beams);
    drawButtons();
  }
  function redraw() { if (!drawQueued) { drawQueued = true; requestAnimationFrame(draw); } }
  let composeQueued = false;
  function recompose() {
    if (composeQueued) return;
    composeQueued = true;
    requestAnimationFrame(() => { composeQueued = false; compose(); draw(); });
  }

  // ----- the buttons, as Kneady draws them -----
  const BUTTONS = {
    main:   { name: 'Shape', across: true, up: true, menu: true },
    color:  { name: 'Color', across: true },
    lights: { name: 'Lights', toggle: true },
    door:   { name: 'Door', across: true, click: true },
    wheels: { name: 'Wheels', across: true },
  };
  const RING = ['color', 'lights', 'door', 'wheels'];  // the first at the top, then clockwise
  let unit = 1;                                         // stage pixels in a CSS pixel
  const radius = () => RADIUS_PX * unit;
  function centers() {
    const c = toScreen({ x: M.truck.center[0], y: M.truck.center[1] });
    const out = { main: c };
    if (menuOpen) {
      const ring = radius() * SPACING;
      RING.forEach((k, i) => {
        const a = -Math.PI / 2 + i * Math.PI * 2 / RING.length;
        out[k] = { x: c.x + Math.cos(a) * ring, y: c.y + Math.sin(a) * ring };
      });
    }
    return out;
  }
  function lit(k) { return k === 'lights' ? S.lights : k === 'door' ? S.door > 0.5 : false; }
  function el(tag, attrs, parent) {
    const e = document.createElementNS(NS, tag);
    for (const a in attrs) e.setAttribute(a, attrs[a]);
    if (parent) parent.appendChild(e);
    return e;
  }
  // an arrow along x from -SPAN to SPAN with a head at each end, in -1..1, turned for up
  function arrow(vertical) {
    const s = SHAFT / 2, h = HEAD / 2, b = SPAN - HEAD_LENGTH;
    const pts = [[-SPAN, 0], [-b, h], [-b, s], [b, s], [b, h], [SPAN, 0], [b, -h], [b, -s], [-b, -s], [-b, -h]];
    return pts.map(([x, y]) => vertical ? [y, x] : [x, y]);
  }
  function icon(g, def, on, filled, size) {
    const ink = filled ? DARK : BRIGHT;
    if (def.toggle) {
      // a ring, with a dot in it while on (Kneady's switch_glyph)
      if (!filled) el('circle', { r: 0.6 * size, fill: 'none', stroke: DARK, 'stroke-width': 0.36 * size }, g);
      el('circle', { r: 0.6 * size, fill: 'none', stroke: ink, 'stroke-width': 0.2 * size }, g);
      if (on) {
        if (!filled) el('circle', { r: 0.34 * size, fill: DARK }, g);
        el('circle', { r: 0.26 * size, fill: ink }, g);
      }
      return;
    }
    const shapes = [];
    if (def.up) shapes.push(arrow(true));
    if (def.across) shapes.push(arrow(false));
    const pts = sh => sh.map(([x, y]) => `${(x * size).toFixed(2)},${(y * size).toFixed(2)}`).join(' ');
    if (!filled) shapes.forEach(sh => el('polygon', { points: pts(sh), fill: DARK, stroke: DARK, 'stroke-width': 2 * EDGE * size, 'stroke-linejoin': 'round' }, g));
    shapes.forEach(sh => el('polygon', { points: pts(sh), fill: ink }, g));
  }
  function label(g, text, c, place, under) {
    const r = radius(), scale = r / 14, size = 11 * scale;
    const t = el('text', { 'font-size': size, 'font-weight': 600, fill: '#fff', 'text-anchor': 'middle', 'dominant-baseline': 'central' }, null);
    t.textContent = text;
    g.appendChild(t);
    const w = t.getComputedTextLength() + 10 * scale, h = size + 7 * scale, gap = 6 * scale;
    let x = c.x, y = c.y + r + gap + h / 2;
    if (place === 'above') y = c.y - r - gap - h / 2;
    if (place === 'right') { x = c.x + r + gap + w / 2; y = c.y; }
    if (place === 'left') { x = c.x - r - gap - w / 2; y = c.y; }
    const box = el('rect', { x: x - w / 2, y: y - h / 2, width: w, height: h, rx: 3 * scale, fill: LABEL_FILL,
                             stroke: under ? BRIGHT : COLOR, 'stroke-width': scale }, null);
    g.insertBefore(box, t);
    t.setAttribute('x', x); t.setAttribute('y', y);
  }
  function drawButtons() {
    svg.replaceChildren();
    if (!M || !active || drag || !shown) return;
    const root = el('g', {}, svg);
    const r = radius(), scale = r / 14, cs = centers();
    for (const k in cs) {
      const c = cs[k], def = BUTTONS[k], on = lit(k), under = hover === k;
      const filled = under || on;
      const g = el('g', { transform: `translate(${c.x.toFixed(1)},${c.y.toFixed(1)})` }, root);
      el('circle', { r, fill: under ? BRIGHT : on ? FULL : IDLE,
                     stroke: under && on ? 'rgba(255,255,255,0.9)' : filled ? BRIGHT : COLOR,
                     'stroke-width': (under && on ? 2.5 : 1.5) * scale }, g);
      icon(g, def, on, filled, r * GRAPHIC);
      if (def.menu) {
        const a = Math.SQRT1_2 * r;
        el('circle', { cx: a, cy: -a, r: Math.max(BADGE * r, 3 * scale), fill: BRIGHT, stroke: DARK, 'stroke-width': scale }, g);
      }
    }
    // the name of the one under the mouse; an open menu's own button has none (ringed all round)
    if (hover && cs[hover] && !(hover === 'main' && menuOpen)) {
      const place = { color: 'above', lights: 'right', door: 'below', wheels: 'left' }[hover] || 'below';
      label(el('g', {}, root), BUTTONS[hover].name, cs[hover], place, true);
    }
  }

  // ----- hover, as Kneady does it: the truck, its button, its menu -----
  let active = false, shown = true, hover = null, menuOpen = false, hideTimer = 0, drag = null;
  function toCanvas(e) {                            // a pointer, in the stage's coordinates
    const b = stage.getBoundingClientRect();
    return { x: (e.clientX - b.left) / b.width * W, y: (e.clientY - b.top) / b.height * H };
  }
  function onTruck(p) {
    const q = fromScreen(p);
    const x = Math.round(q.x) - work.x, y = Math.round(q.y) - work.y;
    return x >= 0 && y >= 0 && x < work.w && y < work.h && mask[y * work.w + x] > 0.5;
  }
  function hit(p) {
    const cs = centers(), r = radius();
    for (const k of [...(menuOpen ? RING : []), 'main']) {
      const c = cs[k];
      if (c && Math.hypot(p.x - c.x, p.y - c.y) <= r + 2 * unit) return k;
    }
    // an open menu holds the hover in the disc its ring fills
    if (menuOpen && Math.hypot(p.x - cs.main.x, p.y - cs.main.y) <= r * SPACING + r + 6 * unit) return 'truck';
    return onTruck(p) ? 'truck' : null;
  }
  function setHint(text) { if (hint && hint.textContent !== text) hint.textContent = text; }
  // a phone or tablet can't hover, so it is asked to tap (Greg, 3 December 2026, agreeing that "Hover
  // over the truck" was wrong there: a tap on the truck already wakes it, pointerdown below). A
  // screen whose main pointer can't hover is a touch screen; a laptop with a touch screen as well
  // as a trackpad hovers, and keeps the mouse's words
  const touchOnly = matchMedia('(hover: none)');
  const press = () => touchOnly.matches ? 'Tap' : 'Click';
  function hintFor() {
    if (!active) return touchOnly.matches ? 'Tap the truck' : 'Hover over the truck';
    if (menuOpen) return `Drag Color, Door or Wheels sideways. ${press()} Lights or Door.`;
    return `Drag up or down to squash, sideways to lean. ${press()} the button for more.`;
  }
  setHint(hintFor());                               // before the renders load: the page's own words are the mouse's
  touchOnly.addEventListener('change', () => setHint(hintFor()));
  function setActive(on) {
    clearTimeout(hideTimer);
    if (on === active) return;
    active = on;
    if (!on) { menuOpen = false; hover = null; }
    stage.classList.toggle('is-active', on);
    setHint(hintFor());
    redraw();
  }
  function setMenu(on) { menuOpen = on; setHint(hintFor()); redraw(); }

  // ----- dragging: one direction per drag, decided after 6 pixels, as Kneady does -----
  const clamp = (v, a, b) => Math.min(b, Math.max(a, v));
  stage.addEventListener('pointermove', e => {
    if (!M) return;
    const p = toCanvas(e);
    if (drag) {
      const dx = (p.x - drag.p.x) / unit, dy = (p.y - drag.p.y) / unit;  // CSS pixels
      if (!drag.axis && Math.hypot(dx, dy) > 6) {
        drag.axis = BUTTONS[drag.k] && !BUTTONS[drag.k].up ? 'x' : Math.abs(dx) > Math.abs(dy) ? 'x' : 'y';
        if (drag.k === 'lights') drag.axis = null;
        else redraw();                              // the buttons and the highlight hide while hauling
      }
      if (!drag.axis) return;
      const k = drag.k, s = drag.s;
      if (k === 'main' || k === 'truck') {
        if (drag.axis === 'y') S.sy = clamp(s.sy * Math.exp(-dy / 180), SY_MIN, SY_MAX);
        else S.lean = clamp(s.lean + dx / 420, -LEAN_MAX, LEAN_MAX);
        redraw();
      } else {
        if (k === 'color') S.hue = s.hue + dx / 400;
        if (k === 'door') S.door = clamp(s.door + dx / 220, 0, 1);
        if (k === 'wheels') S.steer = clamp(s.steer + dx / 160, -1, 1);
        recompose();
      }
      stage.dataset.axis = drag.axis;
      return;
    }
    if (e.pointerType === 'mouse') {
      const h = hit(p);
      setActive(h !== null);
      const b = h && h !== 'truck' ? h : null;
      if (b !== hover) { hover = b; redraw(); }
      stage.classList.toggle('on-button', !!b);
    }
  });
  stage.addEventListener('pointerleave', () => { if (!drag) hideTimer = setTimeout(() => setActive(false), 150); });
  stage.addEventListener('pointerdown', e => {
    if (!M) return;
    const p = toCanvas(e), h = hit(p);
    if (!h) { if (menuOpen) setMenu(false); if (e.pointerType !== 'mouse') setActive(false); return; }
    if (!active) setActive(true);
    hover = h === 'truck' ? null : h;
    drag = { k: h, p, axis: null, s: { ...S } };
    try { stage.setPointerCapture(e.pointerId); } catch (_) { /* a pointer the browser no longer has */ }
    stage.classList.add('is-dragging');
  });
  function endDrag(e) {
    if (!drag) return;
    const tap = !drag.axis && e && e.type === 'pointerup', k = drag.k;
    drag = null; stage.dataset.axis = '';
    stage.classList.remove('is-dragging');
    if (tap) {
      if (k === 'main') setMenu(!menuOpen);
      else if (k === 'lights') { S.lights = !S.lights; recompose(); }
      else if (k === 'door') animateDoor(S.door > 0.5 ? 0 : 1);
      else if (k === 'truck' && menuOpen) setMenu(false);
    }
    if (e && e.pointerType === 'mouse') {
      const h = hit(toCanvas(e));
      setActive(h !== null); hover = h && h !== 'truck' ? h : null;
    }
    redraw();
  }
  stage.addEventListener('pointerup', endDrag);
  stage.addEventListener('pointercancel', endDrag);

  // the door swings, clicked
  let doorAnim = 0;
  function animateDoor(to) {
    cancelAnimationFrame(doorAnim);
    if (still) { S.door = to; recompose(); return; }
    const from = S.door, t0 = performance.now(), dur = 520;
    const step = now => {
      const t = Math.min(1, (now - t0) / dur), k = t < 0.5 ? 2 * t * t : 1 - Math.pow(-2 * t + 2, 2) / 2;
      S.door = from + (to - from) * k;
      compose(); draw();
      if (t < 1) doorAnim = requestAnimationFrame(step);
    };
    doorAnim = requestAnimationFrame(step);
  }

  // ----- the keyboard: arrows squash and lean; Enter opens the menu; 1 to 4 work its buttons -----
  stage.addEventListener('focus', () => setActive(true));
  stage.addEventListener('blur', () => setActive(false));
  stage.addEventListener('keydown', e => {
    const k = e.key; let used = true, again = false;
    if (k === 'ArrowUp') S.sy = clamp(S.sy * 1.08, SY_MIN, SY_MAX);
    else if (k === 'ArrowDown') S.sy = clamp(S.sy / 1.08, SY_MIN, SY_MAX);
    else if (k === 'ArrowRight') S.lean = clamp(S.lean + 0.05, -LEAN_MAX, LEAN_MAX);
    else if (k === 'ArrowLeft') S.lean = clamp(S.lean - 0.05, -LEAN_MAX, LEAN_MAX);
    else if (k === 'Enter' || k === ' ') setMenu(!menuOpen);
    else if (k === 'Escape') setMenu(false);
    else if (k === '1') { S.hue += 1 / 8; again = true; }
    else if (k === '2') { S.lights = !S.lights; again = true; }
    else if (k === '3') animateDoor(S.door > 0.5 ? 0 : 1);
    else if (k === '4') { S.steer = S.steer > 0.5 ? -1 : S.steer < -0.5 ? 0 : 1; again = true; }
    else used = false;
    if (used) { e.preventDefault(); if (again) recompose(); else redraw(); }
  });

  // ----- sizes follow the stage: the buttons stay Kneady's size on screen -----
  function resize() {
    const b = stage.getBoundingClientRect();
    if (b.width) unit = W / b.width;
    outlineFor();
    redraw();
  }
  new ResizeObserver(resize).observe(stage);

  // ----- start: the truck as it first shows, then the door's and the wheels' other frames -----
  fetch(ROOT + 'truck.json' + VERSION).then(r => r.json()).then(async m => {
    M = m; [W, H] = m.size;
    decoder(m.encode);
    const doorFrames = m.door.frames, wheelFrames = m.wheels.frames;   // before M (which is m) swaps these for rects
    M.door = rect(m.door.rect); M.wheels = rect(m.wheels.rect); M.beams = rect(m.beams.rect);
    M.door.frames = doorFrames; M.wheels.frames = wheelFrames;
    S.hue = m.paint[0]; S.sat = m.paint[1]; S.val = m.paint[2];
    svg.setAttribute('viewBox', `0 0 ${W} ${H}`);
    // the area composed on every change: the truck, its door and wheels, as its layers cover it
    work = rect(m.area);
    canvasRect = { x: work.x - MARGIN, y: work.y - MARGIN, w: work.w + 2 * MARGIN, h: work.h + 2 * MARGIN };
    canvas.width = canvasRect.w; canvas.height = canvasRect.h;
    place(canvas, canvasRect);
    if (beamsEl) place(beamsEl, M.beams);
    composed = document.createElement('canvas'); composed.width = work.w; composed.height = work.h;
    tint = document.createElement('canvas'); tint.width = work.w; tint.height = work.h;
    cImg = new ImageData(work.w, work.h); tImg = new ImageData(work.w, work.h);
    for (let i = 0; i < work.w * work.h; i++) {
      tImg.data[4 * i] = REGION[0] * 255; tImg.data[4 * i + 1] = REGION[1] * 255; tImg.data[4 * i + 2] = REGION[2] * 255;
    }
    mask = new Float32Array(work.w * work.h);
    const mid = (M.wheels.frames - 1) / 2;
    const first = await Promise.all([image('base_A'), image('base_B'), image('wheels_' + mid), image('lights'), image('agx_lut', '.png')]);
    L.A = decode(first[0]); L.B = decode(first[1]); L.wheels[mid] = pixels(first[2]); L.lights = decode(first[3], true);
    lutFrom(first[4], m.lut);
    resize(); compose(); draw();
    stage.classList.add('is-ready');
    setHint(hintFor());
    // the rest, in the background
    for (let k = 1; k <= M.door.frames; k++) {
      Promise.all([image('door_A_' + k), image('door_B_' + k)]).then(([da, db]) => { L.doorA[k] = pixels(da); L.doorB[k] = pixels(db); });
    }
    for (let k = 0; k < M.wheels.frames; k++) if (k !== mid) image('wheels_' + k).then(img => { L.wheels[k] = pixels(img); });
  }).catch(e => { stage.dataset.error = String(e && e.message || e); /* the poster stays */ });

  // for tests: set the state, hover a button, open the menu
  window.SS_TRUCK = { S, set: o => { Object.assign(S, o); compose(); draw(); }, hover: k => { active = true; hover = k; draw(); },
                      menu: on => { active = true; setMenu(on); }, ready: () => !!(M && L.A && LUT),
                      state: () => ({ ...S, menuOpen, active, hover, unit, center: M && M.truck.center, ring: radius() * SPACING }),
                      time: () => { const t = performance.now(); compose(); return performance.now() - t; } };
})();
