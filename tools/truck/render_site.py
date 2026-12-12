"""Render the website's truck graphic from Greg's saved truck scene, as his viewport shows it, from
his own camera (29 November 2026). Opened in a background Blender and never saved:

    blender -b SemitruckCarToon.blend --factory-startup -P render_site.py -- <out dir> <mode> [frame width] [keep=A,B] [show=A,B] [margins=L,R,T,B]

(tools/README.md, "Remaking the truck on the home page", has the whole procedure.)

Greg: "I want the viewport background in this scene to be part of the new graphic on the website
including the grid on the ground. This scene has a nice ground shadow so we don't have to fake it
anymore." So the page is now a picture of the scene's own stage with the truck drawn over it:

  plate_off, plate_on   the stage without the truck - the Dark Stage backdrop, the floor and the
                        truck's real shadow on it - lights off and on, in the scene's own view
                        transform (AgX), opaque, his camera's frame widened by margins on every side
                        so it can run the page's whole width. The truck is unseen by the camera but
                        still there for its shadow; the headlight beams are in plate_on. The grid is
                        Blender's viewport overlay, which no render draws: pack_site.py draws it.
  seen_A, seen_B        the truck on its floor, white and black paint, lights off, in AgX, over the
                        truck's area only: against plate_off they give the truck's reflection in the
                        floor, which pack_site.py keeps for any paint color
  door_A_k, door_B_k, door_T_k, door_GA_k, door_GB_k, lights_on, wheels_k
                        the truck's layers: linear light SCALE times down
                        (Standard view), transparent, over the truck's area only (a render border, so
                        the projection is the plate's): truck.js composes them in linear light and
                        puts them through AgX itself (agx_lut)
  shadow_catch          the truck's drop shadow, in Cycles: the floor a Shadow Catcher, the truck
                        unseen but blocking the scene's light, the film transparent, so the alpha is
                        how much of the floor's light the truck takes (shadow_catch, below)
  agx_lut               Blender's AgX as a table: a cube of linear colors, log-spaced, through the
                        scene's view transform. truck.js reads it to tone the truck as Blender would
  site.json             where the frame and the truck's area sit in the plate, and the camera, for
                        pack_site.py's grid

modes: "all" renders everything the page needs. "probe" (plate_off, plate_on, seen_A, seen_B and
agx_lut only), "plates", "bare", "ref", "box" and "paneltest" are checks along the way (each below).
"banner" renders the stage's plates and the truck once, as it first shows, for a still picture made
from them (brand/banners/superhive/build_banner.py, 12 December 2026).
"""
import bpy, sys, os, json, math
from mathutils import Vector

argv = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
OUT = argv[0]
MODE = argv[1] if len(argv) > 1 else 'probe'
FW = int(argv[2]) if len(argv) > 2 and argv[2].isdigit() else 1500   # his camera frame's width, pixels
# keep=A,B: objects to render though his viewport hides them (a choice Greg makes for the site)
KEEP = set(next((a[5:] for a in argv if a.startswith('keep=')), '').split(',')) - {''}
# show=A,B: glowing panels to leave in the camera's sight, so EEVEE takes their light
SHOW = set(next((a[5:] for a in argv if a.startswith('show=')), '').split(',')) - {''}
# margins=L,R,T,B: room round his frame, as fractions of its width (below). A banner wider than the
# page's stage asks for more to one side (brand/banners/superhive, 12 December 2026); the page's own
# when left out
MARGINS = next((a[8:] for a in argv if a.startswith('margins=')), '')
os.makedirs(OUT, exist_ok=True)
SCALE = 3.0            # the truck's layers are linear light this many times down: values to 3.0, past
                       # which AgX shows white anyway, fit in the 8 bits the page gets
DOOR_FRAMES = 16
STEER_FRAMES = 17

scene = bpy.context.scene
O = bpy.data.objects
body, door, ground = O['Carpaint'], O['DL'], O['Plane']
r = scene.render
cam = scene.camera                                   # Greg's: "I've set a camera for the angle I want"
cd = cam.data
VIEW = (scene.view_settings.view_transform, scene.view_settings.look, scene.view_settings.exposure,
        scene.view_settings.gamma)
print('camera', cam.name, 'lens', round(cd.lens, 3), 'view', VIEW, flush=True)

# --- the frame: his camera's (1920 x 1080), FW wide, widened by margins at the same pixels per meter
cd.sensor_fit = 'HORIZONTAL'
FH = round(FW * scene.render.resolution_y / scene.render.resolution_x)
# below: floor down past the copy and buttons, to the page's first line (Greg: "the grid needs to
# extend all the way to the bottom of the opening section. Fades off to the first horizontal line").
# More room below moves nothing above: his frame stays MT from the top.
FL, FR, FT, FB = [float(v) for v in MARGINS.split(',')] if MARGINS else (0.55, 0.55, 0.30, 0.60)
ML, MR = round(FL * FW), round(FR * FW)
MT, MB = round(FT * FW), round(FB * FW)
W1, H1 = FW + ML + MR, FH + MT + MB
sx, sy = cd.shift_x, cd.shift_y
cd.lens *= FW / W1
r.resolution_x, r.resolution_y, r.resolution_percentage = W1, H1, 100
r.pixel_aspect_x = r.pixel_aspect_y = 1.0
# a shift is in frame widths: the frame's middle moves (MR - ML) / 2 right and (MB - MT) / 2 down
cd.shift_x = (sx * FW + (MR - ML) / 2.0) / W1
cd.shift_y = (sy * FW - (MB - MT) / 2.0) / W1
print('plate %d x %d, his frame at %d, %d, %d x %d' % (W1, H1, ML, MT, FW, FH), flush=True)

def project(p):
    from bpy_extras.object_utils import world_to_camera_view
    q = world_to_camera_view(scene, cam, p)
    return q.x * W1, (1.0 - q.y) * H1, q.z

def setp(obj, key, value):
    obj[key] = value
    obj.update_tag()

# --- what Greg's viewport shows, not what a render would. He lit the truck in the viewport with
# some lights and panels hidden there (the eye) but still on for rendering: Stage Key, Fill and the
# two Rims, two of the panels. A render would bring them all back, so anything hidden in his view
# layer stays out of these renders too.
vl = bpy.context.view_layer
# keep= names an object his viewport leaves out. Since the rebuilt truck (SemitruckCarToon5, 3
# December 2026) the floor is left out by its collection, Trailer, being excluded from the view layer
# rather than by its eye: an excluded collection renders nothing, whatever its objects say, so a kept
# object outside the view layer is linked into the scene's own collection for these renders (the
# file is never saved)
for name in KEEP:
    o = O.get(name)
    if o is not None and o.name not in vl.objects:
        scene.collection.objects.link(o)
        print('kept, from an excluded collection:', name, flush=True)
vl.update()
hidden = []
RENDERS = {'MESH', 'CURVE', 'SURFACE', 'META', 'FONT', 'VOLUME', 'LIGHT', 'POINTCLOUD', 'CURVES'}
for o in scene.objects:
    if o.type in RENDERS and (o.hide_get(view_layer=vl) or o.hide_viewport) and not o.hide_render \
            and o.name not in KEEP:
        o.hide_render = True
        hidden.append(o.name)
print('hidden in his viewport, so out of the renders:', hidden, flush=True)
# Glowing panels (Plane.*). EEVEE takes light from a glowing surface only while it is in the render.
# One above his viewport only casts its shadow there, so it is kept out of the camera's sight, its
# shadow kept. One meant to light the truck is named with show= (Plane.001, 28 November 2026): it
# stays in sight, and every render takes it in (BOX, below).
panels = [o for o in scene.objects if o.type == 'MESH' and o.name.startswith('Plane.')]
for o in panels:
    if o.visible_camera and not o.hide_render and o.name not in SHOW:
        o.visible_camera = False
        print('unseen by the camera, its shadow kept:', o.name, flush=True)
# His floor fades out from half to 1.25 of its size, but the plane ends at 1: a line along the
# horizon, past where his frame looks. The plane twice the size, in its own coordinates, ends after
# its fade has.
for v in ground.data.vertices:
    v.co.x *= 2.0; v.co.y *= 2.0
# EEVEE's shadows need more room at this size than the 512 MB they have ("Shadow buffer full")
scene.eevee.shadow_pool_size = '2048'

# the truck: what the camera sees of it, the ground and the beams' haze not counted. Every mesh the
# render shows, not a collection's: the rebuilt truck's parts sit in a collection of their own
# ("Collection 3"), the first truck's in Truck, and either way nothing else in the scene is a mesh
# the camera sees
truck = [o for o in vl.objects if o.type in {'MESH', 'CURVE'}
         and o is not ground and o not in panels and not o.hide_render and o.visible_camera]
beams = [o for o in vl.objects if o.type == 'VOLUME' and not o.hide_render]
print('truck objects', len(truck), 'beam volumes', [o.name for o in beams], flush=True)

# the front wheels: whatever the Steer property turns, and what rides on it. Named once (the first
# truck's RimF / TireF on their Steer Pivots); the rebuilt truck's Wheel (4) and Wheel (2) carry their
# tires, turned by drivers of their own, so they are found by what drives them
def _descendants(o):
    out = []
    for c in o.children:
        out += [c] + _descendants(c)
    return out
steered = set()
for o in scene.objects:
    ad = o.animation_data
    if ad and any(t.id is body and 'Steer' in (t.data_path or '')
                  for fc in ad.drivers for v in fc.driver.variables for t in v.targets):
        steered |= {o, *_descendants(o)}
FRONT = sorted(o.name for o in steered if o in truck)
print('front wheels', FRONT, flush=True)

# --- the truck's area in the plate: round the truck with its door open and its wheels steered,
# every state a layer shows, and room for its edges
def truck_box():
    bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get()
    xs, ys = [], []
    for o in truck:
        e = o.evaluated_get(dg)
        try:
            m = e.to_mesh()
        except RuntimeError:
            continue
        mw = e.matrix_world
        ox, oy = [], []
        for i in range(0, len(m.vertices), 2):
            x, y, z = project(mw @ m.vertices[i].co)
            if z > 0:
                ox.append(x); oy.append(y)
        e.to_mesh_clear()
        if ox and DEBUG_BOX:
            print('  box %-22s x %6.0f..%6.0f y %6.0f..%6.0f' % (o.name, min(ox), max(ox), min(oy), max(oy)), flush=True)
        xs += ox; ys += oy
    return min(xs), min(ys), max(xs), max(ys)
DEBUG_BOX = MODE == 'box'
boxes = []
for opened, steer in ((0.0, 0.0), (1.0, 0.0), (0.0, -1.0), (0.0, 1.0)):
    setp(door, 'Open', opened); setp(body, 'Steer', steer)
    boxes.append(truck_box())
setp(door, 'Open', 0.0); setp(body, 'Steer', 0.0)
x0 = min(b[0] for b in boxes); y0 = min(b[1] for b in boxes)
x1 = max(b[2] for b in boxes); y1 = max(b[3] for b in boxes)
pad = 0.06 * (x1 - x0)
# below the truck: room for its reflection in the floor
AREA = [max(0, int(x0 - pad)), max(0, int(y0 - pad)), min(W1, int(x1 + pad) + 1), min(H1, int(y1 + 2.5 * pad) + 1)]
print('truck area', AREA, flush=True)

# Glowing panels left in the camera's sight (show=). Greg, 28 November 2026: "The plane.001 light
# was supposed to be on and it is missing from the render." EEVEE takes a glowing surface's light
# only from what is in the render itself. His viewport's camera view draws past the frame, and the
# panel with it; a render of his frame alone, or of the truck's area alone, has none of it
# (measured: the truck 0.1105 either way, 0.1433 rendered with the whole stage). So every render of
# the truck's area takes in the panel too - BOX, cut back to AREA when packed - and pack_site
# paints the panel itself out of the stage picture, keeping its light.
def panel_quad(o):
    dg = bpy.context.evaluated_depsgraph_get()
    e = o.evaluated_get(dg)
    m = e.to_mesh()
    order = list(m.polygons[0].vertices) if len(m.polygons) else range(len(m.vertices))
    pts = [project(e.matrix_world @ m.vertices[i].co) for i in order]
    e.to_mesh_clear()
    return pts
QUADS = {o.name: panel_quad(o) for o in panels if o.name in SHOW}
BOX = list(AREA)
for name, q in QUADS.items():
    print('shown panel', name, 'corners in the plate', [(round(x), round(y), round(z, 2)) for x, y, z in q], flush=True)
    xs = [p[0] for p in q]; ys = [p[1] for p in q]
    BOX = [max(0, min(BOX[0], int(min(xs)) - 8)), max(0, min(BOX[1], int(min(ys)) - 8)),
           min(W1, max(BOX[2], int(max(xs)) + 9)), min(H1, max(BOX[3], int(max(ys)) + 9))]
print('render box', BOX, flush=True)
if MODE == 'box':
    sys.exit(0)
if MODE == 'paneltest':                  # where EEVEE takes a glowing panel's light from
    setp(body, 'Lights', 0.0)
    r.image_settings.file_format = 'OPEN_EXR'; r.image_settings.color_depth = '32'
    for name, box in (('frame', (ML, MT, ML + FW, MT + FH)), ('area', tuple(AREA)), ('box', tuple(BOX)),
                      ('full', None)):
        r.use_border = r.use_crop_to_border = box is not None
        if box:
            bx0, by0, bx1, by1 = box
            r.border_min_x, r.border_max_x = bx0 / W1, bx1 / W1
            r.border_min_y, r.border_max_y = 1.0 - by1 / H1, 1.0 - by0 / H1
        r.filepath = os.path.join(OUT, 'panel_%s_%s.exr' % (name, 'shown' if SHOW else 'hidden'))
        bpy.ops.render.render(write_still=True)
    sys.exit(0)
if MODE == 'ref':                        # his frame alone, lights on: to compare choices
    setp(body, 'Lights', 1.0)
    r.use_border = r.use_crop_to_border = True
    r.border_min_x, r.border_max_x = ML / W1, (ML + FW) / W1
    r.border_min_y, r.border_max_y = 1.0 - (MT + FH) / H1, 1.0 - MT / H1
    r.image_settings.file_format = 'PNG'
    r.filepath = os.path.join(OUT, 'reference_' + ('_'.join(sorted(KEEP)) or 'asis') + '.png')
    bpy.ops.render.render(write_still=True)
    sys.exit(0)

# the headlamps, where they sit in the plate: the lamps Carpaint's Lights switches (a driver on the
# light's energy). A still picture lines things up with the beams by them (build_banner.py)
def _switched(o):
    ad = o.data.animation_data if o.type == 'LIGHT' else None
    return bool(ad) and any(t.id is body and 'Lights' in (t.data_path or '')
                            for fc in ad.drivers for v in fc.driver.variables for t in v.targets)
LAMPS = {o.name: [round(v, 1) for v in project(o.matrix_world.translation)[:2]]
         for o in scene.objects if _switched(o) and o.data.type == 'SPOT'}
print('headlamps', LAMPS, flush=True)

with open(os.path.join(OUT, 'site.json'), 'w') as f:
    json.dump({'plate': [W1, H1], 'frame': [ML, MT, FW, FH], 'area': AREA, 'box': BOX, 'lamps': LAMPS,
               'panels': {n: [[x, y] for x, y, z in q] for n, q in QUADS.items()}, 'scale': SCALE,
               'camera': {'matrix': [list(row) for row in cam.matrix_world], 'lens': cd.lens,
                          'sensor': cd.sensor_width, 'shift': [cd.shift_x, cd.shift_y]},
               'view': list(VIEW), 'squash': body.get('Squash'),
               # the page's first paint color: the scene's own, not a number written into pack_site
               'paint': [body['Paint Hue'], body['Paint Saturation'], body['Paint Brightness']]},
              f, indent=1)

r.image_settings.file_format = 'PNG'
r.image_settings.color_depth = '16'

def look_as_saved():
    """The scene's own view transform (AgX), opaque: what Greg's viewport shows."""
    vs = scene.view_settings
    vs.view_transform, vs.look, vs.exposure, vs.gamma = VIEW
    r.film_transparent = False
    r.image_settings.file_format = 'PNG'
    r.image_settings.color_depth = '16'
    r.image_settings.color_mode = 'RGB'

def look_linear():
    """Linear light, transparent, in floating point (OpenEXR): for truck.js to compose. Floats, not
    8 bits a third of the light down as before, because the headlights' bulbs and the chrome's glints
    run far past 3, where AgX still brightens them to white; clipped, they came out light gray."""
    vs = scene.view_settings
    vs.view_transform, vs.look, vs.exposure, vs.gamma = 'Standard', 'None', 0.0, 1.0
    r.film_transparent = True
    r.image_settings.file_format = 'OPEN_EXR'
    r.image_settings.color_depth = '32'
    r.image_settings.exr_codec = 'ZIP'
    r.image_settings.color_mode = 'RGBA'

def border(on):
    r.use_border = on
    r.use_crop_to_border = on
    if on:
        ax0, ay0, ax1, ay1 = BOX                       # the truck's area, and any panel shown
        r.border_min_x, r.border_max_x = ax0 / W1, ax1 / W1
        r.border_min_y, r.border_max_y = 1.0 - ay1 / H1, 1.0 - ay0 / H1

def render(name):
    bpy.context.view_layer.update()
    r.use_file_extension = True                      # .png or .exr, as the format is
    r.filepath = os.path.join(OUT, name)
    bpy.ops.render.render(write_still=True)
    print('rendered', name, flush=True)

def paint(white):
    setp(body, 'Paint Saturation', 0.0)
    setp(body, 'Paint Brightness', 1.0 if white else 0.0)

def lights(on):
    setp(body, 'Lights', 1.0 if on else 0.0)

def seen(on):
    for o in truck:
        o.visible_camera = on

PAINT = (body['Paint Hue'], body['Paint Saturation'], body['Paint Brightness'])

# --- the truck's drop shadow, from the scene's own light, in Cycles ---------------------------
# Greg, 29 November 2026: "I want to have a drop shadow under the truck, on top of the grid
# background ... try and get the drop shadow from scene lighting if possible". The floor is lit
# evenly now (Stage Rim L kept off it), by many broad sources - the HDRI world, the panel above, the
# blue rims - so in EEVEE the truck took 9% of its light at most: plate_off against plate_bare
# showed no shadow to speak of. Cycles' Shadow Catcher measures what of all that light the truck
# keeps from each point of the floor, the world's included, which is what gives a real contact
# shadow under it. The floor catches; the truck is unseen by the camera and in reflections but
# still blocks light; the panels shown leave the camera's sight (Cycles takes their light either
# way) and the beams' haze is off. With a transparent film the shadow is the picture's alpha:
# shadow_catch.png, over the floor around the truck (SHADOW_BOX). pack_site.py lays it on.
# Then (the same day): "That shadow should be denser and more consistent. It's very splotchy." Under
# the scene's own lights it was: they come from every side - the HDRI world, the panel above, the
# three blue rims - and each laid its own partial shadow, so it was dark at the tires, light between
# them, banded under the body. So the catcher is lit by an even sky alone (SHADOW_SKY): a uniform
# dome, every lamp and panel off. What the truck takes of it is how much sky each point of the floor
# loses to it - its real shape, dense right under it and fading out evenly - the studio's ambient
# shadow rather than the stage's lamps'.
SHADOW_SAMPLES = 512
SHADOW_SKY = True
# And the contact shadow (3 December 2026). Greg, rendering the rebuilt truck: "Remember we want a
# nice contact shadow under the truck and wheels, on top of the wireframe Grid ground." The sky's
# shadow is the truck's whole footprint, dense under the cab where the truck itself hides it, and
# light round the edges where it shows; on a floor this dark, laid on at 50%, the grid ran at full
# strength right up to the tires and the truck looked to float. So a second pass, shadow_contact:
# the floor shows its own ambient occlusion, out to CONTACT_DISTANCE - white where nothing is near,
# darkening where a tire or the bumper comes close, black where they meet it - with the truck unseen
# by the camera as above. pack_site.py lays it on with the sky's shadow, darker, but only near the
# contact. The camera looks across the floor, so the shadow shows mostly on the grid's lines, a
# meter apart: 0.35 m reached so few of them that it hardly showed; 0.9 m dims them as they come in
# under the truck and up to each tire.
CONTACT_DISTANCE = 0.9                           # meters: a tire is 1.75 across
def shadow_box():
    """The floor around the truck: past its area to each side, from its middle down below it."""
    ax0, ay0, ax1, ay1 = AREA
    w, h = ax1 - ax0, ay1 - ay0
    return [max(0, int(ax0 - 0.5 * w)), max(0, int(ay0 + 0.25 * h)), min(W1, int(ax1 + 0.5 * w)),
            min(H1, int(ay1 + 0.35 * h))]

def shadow_catch():
    engine = scene.render.engine
    scene.render.engine = 'CYCLES'
    cy = scene.cycles
    try:                                             # a GPU if there is one; the CPU otherwise
        prefs = bpy.context.preferences.addons['cycles'].preferences
        for kind in ('OPTIX', 'CUDA', 'HIP', 'ONEAPI', 'METAL'):
            try:
                prefs.compute_device_type = kind
            except TypeError:
                continue
            prefs.get_devices()
            gpus = [d for d in prefs.devices if d.type == kind]
            if gpus:
                for d in prefs.devices:
                    d.use = d.type == kind
                cy.device = 'GPU'
                print('shadow: Cycles on', kind, [d.name for d in gpus], flush=True)
                break
        else:
            cy.device = 'CPU'
            print('shadow: Cycles on the CPU', flush=True)
    except Exception as e:                           # no Cycles preferences: the CPU
        cy.device = 'CPU'
        print('shadow: Cycles on the CPU (%s)' % e, flush=True)
    cy.samples = SHADOW_SAMPLES
    cy.use_adaptive_sampling = True
    cy.use_denoising = True
    look_as_saved()
    r.film_transparent = True
    r.image_settings.color_mode = 'RGBA'
    ground.is_shadow_catcher = True
    keep = [(o, o.visible_camera, o.visible_glossy, o.visible_transmission) for o in truck]
    for o in truck:                                  # it blocks light, and is seen nowhere else
        o.visible_camera = o.visible_glossy = o.visible_transmission = False
    shown = [O[n] for n in QUADS]
    for o in shown:
        o.visible_camera = False
    haze = [o for o in beams if not o.hide_render]
    for o in haze:
        o.hide_render = True
    world = scene.world
    dark = []
    if SHADOW_SKY:                                   # an even dome, nothing else
        sky = bpy.data.worlds.new('shadow sky')
        sky.use_nodes = True
        bg = next(n for n in sky.node_tree.nodes if n.type == 'BACKGROUND')
        bg.inputs[0].default_value = (1.0, 1.0, 1.0, 1.0)
        bg.inputs[1].default_value = 1.0
        scene.world = sky
        dark = [o for o in scene.objects if (o.type == 'LIGHT' or o in panels) and not o.hide_render]
        for o in dark:
            o.hide_render = True
    lights(False)
    bx0, by0, bx1, by1 = SB = shadow_box()
    r.use_border = r.use_crop_to_border = True
    r.border_min_x, r.border_max_x = bx0 / W1, bx1 / W1
    r.border_min_y, r.border_max_y = 1.0 - by1 / H1, 1.0 - by0 / H1
    render('shadow_catch')
    print('shadow box', SB, flush=True)
    # the contact shadow: the floor's own ambient occlusion, as plain light (Standard view, linear)
    ground.is_shadow_catcher = False
    ao_mat = bpy.data.materials.new('contact ao')
    ao_mat.use_nodes = True
    nt = ao_mat.node_tree
    nt.nodes.clear()
    ao = nt.nodes.new('ShaderNodeAmbientOcclusion')
    ao.samples = 32
    ao.only_local = False
    ao.inside = False
    ao.inputs['Color'].default_value = (1.0, 1.0, 1.0, 1.0)
    ao.inputs['Distance'].default_value = CONTACT_DISTANCE
    em = nt.nodes.new('ShaderNodeEmission')
    em.inputs['Strength'].default_value = 1.0
    out = nt.nodes.new('ShaderNodeOutputMaterial')
    nt.links.new(ao.outputs['Color'], em.inputs['Color'])
    nt.links.new(em.outputs['Emission'], out.inputs['Surface'])
    slots = [(s, s.material) for s in ground.material_slots]
    for s, _ in slots:
        s.material = ao_mat
    look_linear()
    r.film_transparent = False
    render('shadow_contact')
    for s, m in slots:
        s.material = m
    bpy.data.materials.remove(ao_mat)
    # put everything back
    for o, c, g, t in keep:
        o.visible_camera, o.visible_glossy, o.visible_transmission = c, g, t
    for o in shown:
        o.visible_camera = True
    for o in haze:
        o.hide_render = False
    for o in dark:
        o.hide_render = False
    if scene.world is not world:
        sky = scene.world
        scene.world = world
        bpy.data.worlds.remove(sky)
    ground.is_shadow_catcher = False
    r.use_border = r.use_crop_to_border = False
    scene.render.engine = engine
    look_as_saved()
    with open(os.path.join(OUT, 'site.json')) as f:
        s = json.load(f)
    s['shadow_box'] = SB
    with open(os.path.join(OUT, 'site.json'), 'w') as f:
        json.dump(s, f, indent=1)

if MODE == 'shadow':                     # the drop shadow alone
    shadow_catch()
    sys.exit(0)

# --- Blender's AgX as a table -----------------------------------------------------------------
LUT_N, LUT_LO, LUT_HI = 48, -12.0, 8.0
def agx_lut():
    """A cube of LUT_N^3 linear colors, each channel 2^(LO..HI) - 2^LO, laid out LUT_N*LUT_N wide
    (blue blocks, red across each) by LUT_N high (green), put through the scene's view transform as
    a render is saved."""
    import numpy as np
    n = LUT_N
    t = np.linspace(0.0, 1.0, n)
    lin = 2.0 ** (LUT_LO + (LUT_HI - LUT_LO) * t) - 2.0 ** LUT_LO
    g, b, rr = np.meshgrid(lin, lin, lin, indexing='ij')      # [g][b][r]
    px = np.ones((n, n * n, 4), dtype=np.float32)
    px[..., 0] = rr.reshape(n, n * n); px[..., 1] = g.reshape(n, n * n); px[..., 2] = b.reshape(n, n * n)
    img = bpy.data.images.new('agx_lut', n * n, n, alpha=False, float_buffer=True)
    for name in ('Linear Rec.709', 'Linear', 'scene_linear'):
        try:
            img.colorspace_settings.name = name
            break
        except TypeError:
            pass
    print('lut colorspace', img.colorspace_settings.name, flush=True)
    img.pixels.foreach_set(px.ravel())                         # bottom row first: green 0 at the bottom
    look_as_saved()
    img.save_render(os.path.join(OUT, 'agx_lut.png'), scene=scene)
    bpy.data.images.remove(img)
    with open(os.path.join(OUT, 'agx_lut.json'), 'w') as f:
        json.dump({'n': n, 'lo': LUT_LO, 'hi': LUT_HI}, f)
    print('agx lut', n, flush=True)
agx_lut()

lights(False); paint(False)

# --- the stage: the truck unseen, its shadow and the beams still there -----------------------
look_as_saved(); border(False)
setp(body, 'Paint Hue', PAINT[0]); setp(body, 'Paint Saturation', PAINT[1]); setp(body, 'Paint Brightness', PAINT[2])
seen(False)
render('plate_off')
# the stage with no truck at all, not even its shadow. Greg, 29 November 2026: "it would be
# interesting for the grid background to follow the site when the user scrolls downward. Truck and
# shadow and lights are left behind": this is the background that stays; the shadow (plate_off
# against it) goes with the truck
for o in truck:
    o.hide_render = True
render('plate_bare')
if QUADS:                                # the same without the panels in sight: to paint them out with
    for n in QUADS:
        O[n].visible_camera = False
    render('plate_bare_nopanel')
    for n in QUADS:
        O[n].visible_camera = True
for o in truck:
    o.hide_render = False
if MODE == 'bare':
    sys.exit(0)
lights(True)
render('plate_on')
# the same without the beams' haze: what the lights throw on the floor, apart from the haze
# itself, which pack_site.py fades out past his frame (the cones run on toward and past his camera)
for o in beams:
    o.hide_render = True
render('plate_on_nohaze')
for o in beams:
    o.hide_render = False
lights(False)
shadow_catch()                           # the truck's drop shadow, in Cycles (above)
if MODE == 'plates':                     # the stage alone: the truck's layers sit where they did
    sys.exit(0)
if MODE == 'banner':
    # The truck once, as it first shows - its paint, lights on, door shut, wheels straight - in AgX
    # over its area (the poster, as below), and its shape: a still picture lays it on the stage
    # without truck.js (brand/banners/superhive/build_banner.py, 12 December 2026)
    border(True); seen(True)
    setp(body, 'Paint Hue', PAINT[0]); setp(body, 'Paint Saturation', PAINT[1]); setp(body, 'Paint Brightness', PAINT[2])
    lights(True)
    render('poster')
    lights(False)
    # its shape, front wheels and all: the floor gone, and the panel out of sight as for door_T
    look_linear()
    ground.hide_render = True
    for n in QUADS:
        O[n].visible_camera = False
    render('shape')
    sys.exit(0)

# --- the truck on its floor, in AgX, over the truck's area: its reflection in the floor --------
border(True)
seen(True)
for white in (True, False):
    paint(white)
    render('seen_%s' % ('A' if white else 'B'))
seen(False)
render('plate_off_area')                 # the same area of the stage, rendered as the border renders it
seen(True)
# the whole scene as Greg's viewport shows it, his frame only: what the page is checked against
setp(body, 'Paint Hue', PAINT[0]); setp(body, 'Paint Saturation', PAINT[1]); setp(body, 'Paint Brightness', PAINT[2])
lights(True)
r.use_border = r.use_crop_to_border = True
r.border_min_x, r.border_max_x = ML / W1, (ML + FW) / W1
r.border_min_y, r.border_max_y = 1.0 - (MT + FH) / H1, 1.0 - MT / H1
render('reference')
# the truck's area as it first shows (lights on, its paint): the page's poster, before truck.js
border(True)
render('poster')
lights(False)
# the same state as door_B_0 but in AgX and linear both, front wheels and all: to check the page's
# AgX table against Blender's own
paint(False)
render('check_agx')
look_linear()
render('check_lin')
look_as_saved()
if MODE == 'probe':
    sys.exit(0)

# --- the truck's layers, linear, over its area ----------------------------------------------------
look_linear(); border(True)
setp(body, 'Steer', 0.0); setp(door, 'Open', 0.0)
for n in FRONT:
    O[n].visible_camera = False
lights(False)
truck_body = [o for o in truck if o.name not in FRONT]
for k in range(DOOR_FRAMES + 1):
    setp(door, 'Open', k / DOOR_FRAMES)
    ground.hide_render = False
    for white in (True, False):
        paint(white)
        render('door_%s_%d' % ('A' if white else 'B', k))
    for o in truck_body:
        o.visible_camera = False
    for white in (True, False):
        paint(white)
        render('door_G%s_%d' % ('A' if white else 'B', k))
    for o in truck_body:
        o.visible_camera = True
    ground.hide_render = True
    # door_T is the truck's shape alone, its alpha what pack_site counts as truck. A panel shown for
    # its light (show=) is in sight here too, and since the rebuilt scene's move (3 December 2026)
    # Plane.001's near corner reaches into the truck's area: counted as truck, it showed on the page
    # as a bright speck above the cab. Its light doesn't matter to a shape, so it leaves the
    # camera's sight for this one
    for n in QUADS:
        O[n].visible_camera = False
    render('door_T_%d' % k)
    for n in QUADS:
        O[n].visible_camera = True
ground.hide_render = False
setp(door, 'Open', 0.0)
paint(False); lights(True)
render('lights_on')
lights(False)
for n in FRONT:
    O[n].visible_camera = True
held = []
for o in scene.objects:
    if o.type in {'MESH', 'CURVE', 'VOLUME'} and o.name not in FRONT and not o.hide_render:
        o.is_holdout = True
        held.append(o.name)
for k in range(STEER_FRAMES):
    setp(body, 'Steer', -1.0 + 2.0 * k / (STEER_FRAMES - 1))
    render('wheels_%d' % k)
print('held out', len(held), flush=True)
