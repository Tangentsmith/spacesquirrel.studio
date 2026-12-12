"""The truck scene as the banner renders it: run before tools/truck/render_site.py, in the same
background Blender, which never saves the file (12 December 2026):

    blender -b SemitruckCarToon5.blend --factory-startup -P brand/banners/superhive/banner_scene.py
            -P tools/truck/render_site.py -- <out dir> banner 2000 keep=Plane show=Plane.001
            margins=0.85,0.30,0.30,0.25 [beam_length=14]

Greg: "the beams/haze must be rendered (not stretched) so the light visibly reaches all the way to
the first letter of the wordmark". The haze is a volume shaped by a Geometry Nodes group (Headlight
Beam Shape) on each Headlight Beam Volume: a cone Length meters long, at full density to a quarter of
its length, then thinning to nothing at its end. The banner's wordmark sits where the left beam is
some 6 m out, where the scene's 8 m beam is down to 30% of its density; at 14 m it is at about 75%,
so the light carries on to the wordmark's first letter. The beam is no wider for it - its spread is
the Angle - only longer.
"""
import bpy, sys

argv = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
LENGTH = float(next((a[12:] for a in argv if a.startswith('beam_length=')), 14.0))


def set_input(md, name, value):
    """A Geometry Nodes modifier's input, by its name (identifiers shift when an interface changes)."""
    item = md.node_group.interface.items_tree.get(name)
    if item is None:
        raise SystemExit('banner_scene: %s has no input named %r' % (md.node_group.name, name))
    if hasattr(md, 'properties'):                       # Blender 5.2 and later
        getattr(md.properties.inputs, item.identifier).value = value
    else:
        md[item.identifier] = value
    md.id_data.update_tag()


changed = []
for o in bpy.data.objects:
    for md in o.modifiers:
        if md.type == 'NODES' and md.node_group and md.node_group.interface.items_tree.get('Length') \
                and o.type == 'VOLUME':
            set_input(md, 'Length', LENGTH)
            changed.append(o.name)
if not changed:
    raise SystemExit('banner_scene: found no beam volume with a Length input')
print('banner_scene: beam length %.1f m on' % LENGTH, changed, flush=True)
