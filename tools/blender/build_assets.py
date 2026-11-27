"""Builds the ward's GLB assets with Blender (bpy), headless.

All geometry is authored in the web scene's local coordinates (three.js: Y up, +Z = front),
converted to Blender (Z up) with P(). Each asset's origin matches the placeholder group it
replaces, so models.js can drop it in with fit:false and nothing has to be re-aligned.
"""
import bpy, bmesh, math, sys, os
from mathutils import Vector, Euler, Matrix

OUT = sys.argv[sys.argv.index('--') + 1]
TEX = sys.argv[sys.argv.index('--') + 2]
TAU = math.tau


def P(x, y, z):  # three.js -> Blender
    return Vector((x, -z, y))


def V(x, y, z):
    return Vector((x, y, z))


def srgb(h):
    h = h.lstrip('#'); c = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    return tuple(((x + 0.055) / 1.055) ** 2.4 if x > 0.04045 else x / 12.92 for x in c)


_mats = {}


def mat(name, hexcol, metal=0.0, rough=0.5, alpha=1.0, image=None, emit=None):
    key = (name, hexcol, metal, rough, alpha, image)
    if key in _mats: return _mats[key]
    m = bpy.data.materials.new(name); m.use_nodes = True
    nt = m.node_tree; b = nt.nodes['Principled BSDF']
    b.inputs['Base Color'].default_value = (*srgb(hexcol), 1)
    b.inputs['Metallic'].default_value = metal; b.inputs['Roughness'].default_value = rough
    if alpha < 1:
        b.inputs['Alpha'].default_value = alpha
        try: m.surface_render_method = 'BLENDED'
        except Exception: pass
    if image:
        img = bpy.data.images.load(image)
        t = nt.nodes.new('ShaderNodeTexImage'); t.image = img
        nt.links.new(t.outputs['Color'], b.inputs['Base Color'])
    if emit:
        b.inputs['Emission Color'].default_value = (*srgb(emit), 1); b.inputs['Emission Strength'].default_value = 1.0
    _mats[key] = m
    return m


def reset():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    _mats.clear()


def finish(o, m, smooth=True, sub=0, bevel=0.0, seg=2):
    if m is not None: o.data.materials.append(m)
    if smooth:
        for p in o.data.polygons: p.use_smooth = True
    if bevel:
        b = o.modifiers.new('bev', 'BEVEL'); b.width = bevel; b.segments = seg; b.limit_method = 'ANGLE'; b.harden_normals = False
    if sub:
        s = o.modifiers.new('sub', 'SUBSURF'); s.levels = sub; s.render_levels = sub
    return o


def obj_from(name, verts, faces, uvs=None):
    me = bpy.data.meshes.new(name); me.from_pydata([tuple(v) for v in verts], [], faces); me.update()
    if uvs:
        uvl = me.uv_layers.new(name='UVMap')
        for poly in me.polygons:
            for li in poly.loop_indices:
                uvl.data[li].uv = uvs[poly.index][li - poly.loop_start]
    o = bpy.data.objects.new(name, me); bpy.context.collection.objects.link(o)
    return o


def box(name, size, center, m, bevel=0.01, seg=3, rot=None):
    """size/center in three coords."""
    bpy.ops.mesh.primitive_cube_add(size=1)
    o = bpy.context.object; o.name = name
    sx, sy, sz = size
    o.scale = (sx, sz, sy); bpy.ops.object.transform_apply(scale=True)
    if rot: o.rotation_euler = Euler((rot[0], -rot[2], rot[1]))
    o.location = P(*center)
    return finish(o, m, smooth=bevel > 0, bevel=bevel, seg=seg)


def cyl(name, r, h, center, m, axis='y', v=24, r2=None, bevel=0.003, rot=None):
    if r2 is None:
        bpy.ops.mesh.primitive_cylinder_add(radius=r, depth=h, vertices=v)
    else:
        bpy.ops.mesh.primitive_cone_add(radius1=r, radius2=r2, depth=h, vertices=v)
    o = bpy.context.object; o.name = name
    # default cylinder axis = Blender Z = three Y
    if axis == 'x': o.rotation_euler = Euler((0, math.pi / 2, 0))
    if axis == 'z': o.rotation_euler = Euler((math.pi / 2, 0, 0))
    if rot: o.rotation_euler = Euler(rot)
    o.location = P(*center)
    return finish(o, m, bevel=bevel, seg=2)


def ball(name, radii, center, m, seg=24, rings=14):
    bpy.ops.mesh.primitive_uv_sphere_add(radius=1, segments=seg, ring_count=rings)
    o = bpy.context.object; o.name = name
    rx, ry, rz = radii; o.scale = (rx, rz, ry); bpy.ops.object.transform_apply(scale=True)
    o.location = P(*center)
    return finish(o, m)


def torus(name, R, r, center, m, rot=(0, 0, 0)):
    bpy.ops.mesh.primitive_torus_add(major_radius=R, minor_radius=r, major_segments=32, minor_segments=10)
    o = bpy.context.object; o.name = name; o.rotation_euler = Euler(rot); o.location = P(*center)
    return finish(o, m)


def tube(name, pts, radii, m, n=20, cap=(True, True), sub=1, stripes=0, front=V(0, 0, 1)):
    """Loft rings along a path given in three coords. radii: (ru, rw) per point.
    ru lies across the body (left-right), rw front-back."""
    verts, faces, uvs = [], [], []
    pts = [Vector(p) for p in pts]
    L = [0.0]
    for i in range(1, len(pts)): L.append(L[-1] + (pts[i] - pts[i - 1]).length)
    for i, p in enumerate(pts):
        t = (pts[min(i + 1, len(pts) - 1)] - pts[max(i - 1, 0)]).normalized()
        u = t.cross(front)
        if u.length < 1e-4: u = t.cross(V(1, 0, 0))
        u.normalize(); w = u.cross(t).normalized()
        ru, rw = radii[i]
        for j in range(n):
            a = j / n * TAU
            q = p + u * (math.cos(a) * ru) + w * (math.sin(a) * rw)
            verts.append(P(*q))
    rings = len(pts)
    vuv = lambda i, j, wrap=False: ((n if wrap else j) / n * max(stripes, 1), L[i] / max(L[-1], 1e-6))
    for i in range(rings - 1):
        for j in range(n):
            j2 = (j + 1) % n
            a, b, c, d = i * n + j, i * n + j2, (i + 1) * n + j2, (i + 1) * n + j
            faces.append((a, b, c, d))
            wrap = j2 == 0
            uvs.append([vuv(i, j), vuv(i, j2, wrap), vuv(i + 1, j2, wrap), vuv(i + 1, j)])
    if cap[0]:
        verts.append(P(*pts[0])); ci = len(verts) - 1
        for j in range(n):
            faces.append((ci, (j + 1) % n, j)); uvs.append([(0, 0)] * 3)
    if cap[1]:
        verts.append(P(*pts[-1])); ci = len(verts) - 1
        base = (rings - 1) * n
        for j in range(n):
            faces.append((ci, base + j, base + (j + 1) % n)); uvs.append([(0, 1)] * 3)
    o = obj_from(name, verts, faces, uvs)
    return finish(o, m, sub=sub)


def shell_cap(name, radii, center, m, keep, thick=0.012, sub=1):
    """Ellipsoid shell keeping only vertices where keep(three_point_relative) is True (hair)."""
    o = ball(name, radii, center, m, seg=32, rings=20)
    me = o.data; bm = bmesh.new(); bm.from_mesh(me)
    c = P(*center)
    dead = [v for v in bm.verts if not keep(Vector((v.co.x, v.co.z, -v.co.y)))]
    bmesh.ops.delete(bm, geom=dead, context='VERTS'); bm.to_mesh(me); bm.free()
    o.location = c
    s = o.modifiers.new('sol', 'SOLIDIFY'); s.thickness = thick; s.offset = 1
    if sub: o.modifiers.new('sub', 'SUBSURF').levels = sub
    return o


def apply_all():
    for o in list(bpy.data.objects):
        if o.type != 'MESH': continue
        bpy.context.view_layer.objects.active = o
        for mod in list(o.modifiers):
            if mod.type == 'ARMATURE': continue
            try: bpy.ops.object.modifier_apply(modifier=mod.name)
            except Exception as e: print('apply fail', o.name, mod.name, e)


def join_all(name):
    meshes = [o for o in bpy.data.objects if o.type == 'MESH']
    bpy.ops.object.select_all(action='DESELECT')
    for o in meshes: o.select_set(True)
    bpy.context.view_layer.objects.active = meshes[0]
    bpy.ops.object.join(); o = bpy.context.object; o.name = name
    return o


def export(fname, anim=False):
    bpy.ops.object.select_all(action='SELECT')
    kw = dict(filepath=os.path.join(OUT, fname), export_format='GLB', export_apply=True, export_yup=True,
              export_image_format='JPEG', export_jpeg_quality=85)
    if anim:
        kw.update(export_animations=True, export_animation_mode='ACTIONS', export_force_sampling=True)
    else:
        kw.update(export_animations=False)
    bpy.ops.export_scene.gltf(**kw)
    print('exported', fname, os.path.getsize(os.path.join(OUT, fname)))


# ======================================================================
# Hospital bed — origin at floor centre, head end at -Z (three coords)
# ======================================================================
def build_bed():
    reset()
    white = mat('bed_white', '#f2f3f3', 0, 0.38); grey = mat('bed_grey', '#aeb6bb', 0, 0.45)
    dark = mat('bed_dark', '#3b4247', 0, 0.55); steel = mat('steel', '#cfd4d8', 0.9, 0.25)
    mattress = mat('mattress', '#9cc7ea', 0, 0.65); sheet = mat('sheet', '#fbfbfa', 0, 0.9)
    # chassis
    box('base', (0.78, 0.07, 1.8), (0, 0.27, 0), grey, 0.02)
    box('lift', (0.14, 0.18, 1.2), (0, 0.15, 0), dark, 0.02)
    box('cover', (0.5, 0.06, 1.5), (0, 0.2, 0), grey, 0.02)
    for sx in (-1, 1):
        for sz in (-1, 1):
            x, z = sx * 0.35, sz * 0.82
            cyl(f'stem{sx}{sz}', 0.014, 0.12, (x, 0.17, z), steel)
            box(f'fork{sx}{sz}', (0.05, 0.06, 0.07), (x, 0.1, z), grey, 0.01)
            cyl(f'wheel{sx}{sz}', 0.052, 0.035, (x, 0.055, z + 0.015), dark, axis='x', v=24)
            cyl(f'hubcap{sx}{sz}', 0.022, 0.038, (x, 0.055, z + 0.015), grey, axis='x', v=16)
    # deck + mattress
    box('deck', (0.92, 0.1, 1.98), (0, 0.4, 0), white, 0.03)
    box('deck_trim', (0.94, 0.025, 2.0), (0, 0.35, 0), grey, 0.01)
    box('mattress', (0.88, 0.14, 1.96), (0, 0.525, 0), mattress, 0.045, seg=4)
    box('sheet', (0.9, 0.04, 1.52), (0, 0.6, 0.2), sheet, 0.02, seg=3)
    box('sheet_fold', (0.92, 0.05, 0.14), (0, 0.615, -0.5), sheet, 0.025, seg=3)
    p = box('pillow', (0.56, 0.12, 0.34), (0, 0.67, -0.76), sheet, 0.0)
    p.modifiers.new('sub', 'SUBSURF').levels = 2
    for poly in p.data.polygons: poly.use_smooth = True
    # head / foot boards with handle cut-outs
    def board(name, z, h, top):
        b = box(name, (0.98, h, 0.06), (0, top - h / 2, z), white, 0.025, seg=4)
        for sx in (-1, 1):
            cut = box(name + f'_cut{sx}', (0.2, 0.06, 0.2), (sx * 0.3, top - 0.08, z), None, 0)
            mod = b.modifiers.new('cut', 'BOOLEAN'); mod.object = cut; mod.operation = 'DIFFERENCE'
            cut.hide_render = True; cut.display_type = 'WIRE'
        return b
    board('headboard', -1.02, 0.62, 1.0)
    board('footboard', 1.02, 0.5, 0.88)
    box('head_panel', (0.6, 0.22, 0.015), (0, 0.7, -0.985), grey, 0.008)
    box('foot_panel', (0.7, 0.18, 0.015), (0, 0.55, 1.057), grey, 0.008)
    # side rails (head half, both sides)
    for sx in (-1, 1):
        r = box(f'rail{sx}', (0.035, 0.22, 0.82), (sx * 0.475, 0.73, -0.5), white, 0.014, seg=3)
        for k in (-1, 0, 1):
            cut = box(f'rail_cut{sx}{k}', (0.08, 0.07, 0.2), (sx * 0.475, 0.74, -0.5 + k * 0.25), None, 0)
            mod = r.modifiers.new('cut', 'BOOLEAN'); mod.object = cut; mod.operation = 'DIFFERENCE'
            cut.display_type = 'WIRE'
    # handset on footboard
    box('handset', (0.11, 0.16, 0.03), (0.22, 0.74, 1.075), white, 0.01)
    for i in range(3):
        for j in range(2):
            cyl(f'btn{i}{j}', 0.009, 0.006, (0.2 + j * 0.04, 0.78 - i * 0.04, 1.092), grey, axis='z', v=12)
    # bake booleans, drop cutters
    apply_all()
    for o in list(bpy.data.objects):
        if 'cut' in o.name and o.name != 'headboard' and o.name != 'footboard' and o.display_type == 'WIRE':
            bpy.data.objects.remove(o)
    export('hospital-bed.glb')


# ======================================================================
# Bedside cabinet — origin floor centre, front +Z
# ======================================================================
def build_cabinet():
    reset()
    white = mat('cab_white', '#f3f4f3', 0, 0.4); wood = mat('wood', '#d6b483', 0, 0.55)
    steel = mat('steel', '#cfd4d8', 0.9, 0.25); dark = mat('dark', '#3b4247', 0, 0.55)
    inner = mat('inner', '#e3e6e6', 0, 0.6)
    body = box('body', (0.48, 0.76, 0.44), (0, 0.46, 0), white, 0.02, seg=3)
    cut = box('niche', (0.42, 0.15, 0.4), (0, 0.575, 0.06), None, 0)
    mod = body.modifiers.new('cut', 'BOOLEAN'); mod.object = cut; mod.operation = 'DIFFERENCE'; cut.display_type = 'WIRE'
    box('niche_back', (0.41, 0.14, 0.01), (0, 0.575, -0.14), inner, 0)
    box('top', (0.5, 0.025, 0.46), (0, 0.85, 0), white, 0.01)
    box('drawer', (0.42, 0.13, 0.02), (0, 0.735, 0.225), wood, 0.008)
    box('door', (0.42, 0.34, 0.02), (0, 0.3, 0.225), wood, 0.008)
    box('drawer_handle', (0.14, 0.014, 0.025), (0, 0.735, 0.245), steel, 0.005)
    box('door_handle', (0.014, 0.12, 0.025), (0.16, 0.32, 0.245), steel, 0.005)
    box('plinth', (0.44, 0.06, 0.4), (0, 0.06, 0), dark, 0.01)
    for sx in (-1, 1):
        for sz in (-1, 1):
            cyl(f'castor{sx}{sz}', 0.028, 0.025, (sx * 0.18, 0.028, sz * 0.16), dark, axis='x')
    apply_all()
    for o in list(bpy.data.objects):
        if o.display_type == 'WIRE': bpy.data.objects.remove(o)
    export('bedside-cabinet.glb')


# ======================================================================
# Treatment cart — origin floor centre, length along X, drawers face +Z
# ======================================================================
def build_cart():
    reset()
    steel = mat('steel', '#d3d8dc', 0.9, 0.22); blue = mat('drawer_blue', '#3d7fd0', 0, 0.45)
    dark = mat('dark', '#30363b', 0, 0.55); white = mat('white', '#f4f5f5', 0, 0.4)
    amber = mat('iodine', '#a8642a', 0, 0.15, alpha=0.85); glass = mat('glass', '#e6f4fb', 0, 0.05, alpha=0.4)
    cotton = mat('cotton', '#fafafa', 0, 0.95)
    for sx in (-1, 1):
        for sz in (-1, 1):
            cyl(f'post{sx}{sz}', 0.013, 0.86, (sx * 0.31, 0.5, sz * 0.2), steel)
            cyl(f'fork{sx}{sz}', 0.01, 0.05, (sx * 0.31, 0.085, sz * 0.2), steel)
            cyl(f'wheel{sx}{sz}', 0.036, 0.028, (sx * 0.31, 0.04, sz * 0.2 + 0.01), dark, axis='x')
    box('shelf_top', (0.66, 0.02, 0.46), (0, 0.88, 0), steel, 0.006)
    box('shelf_low', (0.66, 0.02, 0.46), (0, 0.3, 0), steel, 0.006)
    for y in (0.895, 0.315):
        for sz in (-1, 1): box(f'lip{y}{sz}', (0.66, 0.03, 0.012), (0, y + 0.012, sz * 0.225), steel, 0.004)
        for sx in (-1, 1): box(f'lipx{y}{sx}', (0.012, 0.03, 0.46), (sx * 0.325, y + 0.012, 0), steel, 0.004)
    for y in (0.77, 0.19):
        box(f'drawer_box{y}', (0.6, 0.1, 0.4), (0, y, 0), steel, 0.005)
        for sx in (-1, 1):
            box(f'drawer{y}{sx}', (0.28, 0.095, 0.02), (sx * 0.15, y, 0.21), blue, 0.008)
            box(f'pull{y}{sx}', (0.1, 0.014, 0.02), (sx * 0.15, y + 0.02, 0.225), dark, 0.004)
    cyl('handle_bar', 0.012, 0.46, (-0.36, 0.9, 0), steel, axis='z')
    box('tray', (0.42, 0.025, 0.28), (0.05, 0.905, -0.02), steel, 0.008)
    cyl('iodine_bottle', 0.032, 0.13, (-0.12, 0.985, -0.06), amber, v=20)
    cyl('bottle_cap', 0.016, 0.03, (-0.12, 1.065, -0.06), white, v=16)
    cyl('jar', 0.04, 0.09, (-0.02, 0.965, 0.06), glass, v=20)
    ball('cotton', (0.033, 0.03, 0.033), (-0.02, 0.97, 0.06), cotton, seg=12, rings=8)
    kd = torus('kidney_dish', 0.075, 0.022, (0.14, 0.93, -0.02), steel, rot=(0, 0, 0))
    kd.scale = (1.3, 0.75, 0.6)
    box('gauze_box', (0.12, 0.05, 0.08), (0.17, 0.94, 0.09), white, 0.008)
    apply_all()
    export('treatment-cart.glb')


# ======================================================================
# IV pole — origin floor centre (bag is shown by the web scene)
# ======================================================================
def build_ivpole():
    reset()
    steel = mat('steel', '#cfd4d8', 0.95, 0.22); dark = mat('rubber', '#33393e', 0, 0.6); blue = mat('blue', '#2f6fc8', 0, 0.4)
    cyl('pole', 0.013, 1.9, (0, 1.0, 0), steel)
    cyl('collar', 0.022, 0.06, (0, 1.55, 0), blue)
    cyl('hub', 0.035, 0.06, (0, 0.1, 0), steel)
    for i in range(5):
        a = i / 5 * TAU; dx, dz = math.cos(a), math.sin(a)
        leg = tube(f'leg{i}', [(dx * 0.02, 0.1, dz * 0.02), (dx * 0.29, 0.07, dz * 0.29)], [(0.011, 0.011)] * 2, steel, n=12, sub=0)
        cyl(f'castor{i}', 0.026, 0.024, (dx * 0.29, 0.028, dz * 0.29), dark, axis='x')
    for s in (-1, 1):
        torus(f'hook{s}', 0.05, 0.006, (s * 0.05, 1.97, 0), steel, rot=(math.pi / 2, 0, 0))
    cyl('top', 0.016, 0.03, (0, 1.96, 0), blue)
    apply_all()
    export('iv-pole.glb')


# ======================================================================
# Hand-wash sink — origin on the floor at the wall, basin sticks out to +Z
# ======================================================================
def build_sink():
    reset()
    white = mat('ceramic', '#f4f5f5', 0, 0.15); chrome = mat('chrome', '#e2e6e9', 1.0, 0.1)
    plastic = mat('plastic', '#eceff0', 0, 0.35); soap = mat('soap', '#6bb7e8', 0, 0.2)
    mirror = mat('mirror', '#dfe8ec', 0.35, 0.12); bowl = mat('bowl', '#e4e9eb', 0, 0.1); plate = mat('plate', '#e8ebeb', 0, 0.5)
    # basin bowl: half ellipsoid, open top
    o = ball('basin', (0.26, 0.15, 0.21), (0, 0.86, 0.22), white, seg=40, rings=20)
    bm = bmesh.new(); bm.from_mesh(o.data)
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if v.co.z > 0.001], context='VERTS'); bm.to_mesh(o.data); bm.free()
    s = o.modifiers.new('sol', 'SOLIDIFY'); s.thickness = 0.025
    box('rim', (0.56, 0.04, 0.44), (0, 0.86, 0.22), white, 0.015, seg=3)
    rim_cut = box('rim_cut', (0.48, 0.1, 0.36), (0, 0.86, 0.23), None, 0)
    m_ = bpy.data.objects['rim'].modifiers.new('cut', 'BOOLEAN'); m_.object = rim_cut; m_.operation = 'DIFFERENCE'; rim_cut.display_type = 'WIRE'
    cyl('drain', 0.022, 0.004, (0, 0.715, 0.23), chrome, v=20)
    box('pedestal', (0.2, 0.42, 0.13), (0, 0.55, 0.08), white, 0.04, seg=4)
    box('backplate', (0.62, 1.3, 0.02), (0, 1.1, 0.01), plate, 0.008)
    cyl('tap_base', 0.022, 0.04, (0, 0.9, 0.06), chrome)
    tube('tap', [(0, 0.9, 0.06), (0, 1.04, 0.06), (0, 1.06, 0.1), (0, 1.03, 0.17)], [(0.012, 0.012)] * 4, chrome, n=14, sub=1)
    box('lever', (0.15, 0.016, 0.016), (0.07, 1.04, 0.06), chrome, 0.005)
    box('soap_body', (0.11, 0.2, 0.08), (-0.23, 1.28, 0.05), plastic, 0.015)
    box('soap_window', (0.07, 0.08, 0.01), (-0.23, 1.25, 0.092), soap, 0.004)
    box('soap_nozzle', (0.03, 0.03, 0.03), (-0.23, 1.17, 0.07), plastic, 0.005)
    box('towel', (0.3, 0.34, 0.12), (0.08, 1.42, 0.07), plastic, 0.025, seg=3)
    box('towel_slot', (0.18, 0.02, 0.01), (0.08, 1.26, 0.13), mat('slot', '#9aa3a8', 0, 0.5))
    box('mirror', (0.5, 0.42, 0.012), (0, 1.86, 0.025), mirror, 0.004)
    tube('trap', [(0, 0.71, 0.22), (0, 0.6, 0.2), (0, 0.55, 0.12), (0, 0.52, 0.02)], [(0.018, 0.018)] * 4, chrome, n=12, sub=1)
    apply_all()
    for o in list(bpy.data.objects):
        if o.display_type == 'WIRE': bpy.data.objects.remove(o)
    export('hand-wash-sink.glb')


# ======================================================================
# Medical waste bin + sharps box — origin floor centre, pedal at +Z
# ======================================================================
def build_waste():
    reset()
    yel = mat('yellow', '#f3c613', 0, 0.42); dark = mat('pedal', '#2f3337', 0, 0.6); red = mat('red', '#d93a3a', 0, 0.4)
    black = mat('ink', '#151515', 0, 0.5)
    b = box('bin', (0.36, 0.54, 0.33), (0, 0.29, 0), yel, 0.035, seg=4)
    tp = b.modifiers.new('taper', 'SIMPLE_DEFORM'); tp.deform_method = 'TAPER'; tp.factor = -0.12; tp.deform_axis = 'Z'
    box('lid', (0.4, 0.05, 0.37), (0, 0.585, 0), yel, 0.02, seg=3)
    box('lid_handle', (0.16, 0.03, 0.04), (0, 0.6, -0.18), yel, 0.01)
    box('pedal', (0.15, 0.03, 0.08), (0, 0.04, 0.2), dark, 0.008)
    for s in (-1, 1): cyl(f'wheel{s}', 0.035, 0.03, (s * 0.15, 0.035, -0.15), dark, axis='x')
    # biohazard mark: three rings + centre ring, flattened onto the front
    for i in range(3):
        a = i * TAU / 3 - math.pi / 2
        torus(f'bio{i}', 0.032, 0.006, (math.cos(a) * 0.03, 0.33 - math.sin(a) * 0.03, 0.176), black, rot=(math.pi / 2, 0, 0))
    torus('bio_c', 0.018, 0.006, (0, 0.33, 0.176), black, rot=(math.pi / 2, 0, 0))
    box('sharps', (0.2, 0.22, 0.15), (0, 0.11, -0.36), yel, 0.015)
    box('sharps_lid', (0.21, 0.035, 0.16), (0, 0.235, -0.36), red, 0.01)
    apply_all()
    export('medical-waste-bin.glb')


# ======================================================================
# People
# ======================================================================
def head_and_face(skin, hair_m, cy, female, older):
    eye = mat('eye', '#1b1714', 0, 0.2); sclera = mat('sclera', '#f6f2ee', 0, 0.3)
    brow = mat('brow', '#8d8d8a' if older else '#1c1612', 0, 0.8); lip = mat('lip', '#c9877c', 0, 0.5)
    ball('skull', (0.082, 0.108, 0.098), (0, cy, 0), skin, seg=32, rings=20)
    ball('jaw', (0.06, 0.045, 0.062), (0, cy - 0.05, 0.012), skin)
    for s in (-1, 1):
        ball(f'sclera{s}', (0.016, 0.01, 0.006), (s * 0.031, cy + 0.006, 0.086), sclera, seg=16, rings=8)
        ball(f'iris{s}', (0.008, 0.008, 0.004), (s * 0.031, cy + 0.006, 0.091), eye, seg=12, rings=8)
        box(f'brow{s}', (0.03, 0.006, 0.006), (s * 0.032, cy + 0.03, 0.09), brow, 0.002, rot=(0, 0, -s * 0.12))
        ball(f'ear{s}', (0.012, 0.026, 0.018), (s * 0.083, cy - 0.002, -0.004), skin, seg=12, rings=8)
    ball('nose', (0.013, 0.022, 0.016), (0, cy - 0.018, 0.095), skin, seg=12, rings=8)
    ball('lips', (0.022, 0.006, 0.008), (0, cy - 0.052, 0.086), lip, seg=16, rings=8)
    if older:
        for s in (-1, 1):
            box(f'wrinkle{s}', (0.022, 0.003, 0.004), (s * 0.03, cy - 0.034, 0.088), mat('crease', '#c99a7e', 0, 0.8), 0.001, rot=(0, 0, s * 0.5))
    if female:
        shell_cap('hair', (0.09, 0.118, 0.106), (0, cy + 0.006, -0.006), hair_m,
                  keep=lambda q: not (q.y < -0.095 or (q.z > 0.02 and q.y < 0.045) or (abs(q.x) > 0.07 and q.y < -0.01 and q.z > -0.02)),
                  thick=0.01)
        ball('bun', (0.045, 0.042, 0.04), (0, cy - 0.035, -0.115), hair_m)
    else:
        shell_cap('hair', (0.087, 0.112, 0.103), (0, cy + 0.008, -0.004), hair_m,
                  keep=lambda q: not (q.y < -0.06 or (q.z > 0.03 and q.y < 0.06) or (abs(q.x) > 0.07 and q.y < 0.0 and q.z > -0.03)),
                  thick=0.008)


def build_person(kind):
    """kind: 'nurse' (rigged + animated) or 'patient' (static, posed for lying)."""
    reset()
    nurse = kind == 'nurse'
    skin = mat('skin', '#f1c9a8' if nurse else '#e2b28f', 0, 0.55)
    if nurse:
        top = mat('scrub_top', '#8db6df', 0, 0.75); pants = mat('scrub_pants', '#86afd9', 0, 0.75)
        hair_m = mat('hair', '#1a1411', 0, 0.55); shoe = mat('shoe', '#f5f6f6', 0, 0.4)
        sh_w, hip_w, height = 0.175, 0.165, 1.0
    else:
        stripe_img = os.path.join(TEX, 'stripe_small.jpg')
        top = mat('gown', '#ffffff', 0, 0.85, image=stripe_img); pants = top
        hair_m = mat('hair', '#b8b8b4', 0, 0.7); shoe = mat('slipper', '#8a8f93', 0, 0.8)
        sh_w, hip_w, height = 0.2, 0.17, 1.0
    cy = 1.585  # head centre
    # ---- torso (top garment) ----
    if nurse:
        prof = [(0.86, 0.185, 0.125), (0.94, 0.17, 0.115), (1.05, 0.15, 0.1), (1.14, 0.152, 0.105), (1.24, 0.17, 0.125),
                (1.32, 0.178, 0.115), (1.38, 0.18, 0.1), (1.42, 0.14, 0.08), (1.45, 0.06, 0.05)]
    else:
        prof = [(0.84, 0.19, 0.13), (0.95, 0.18, 0.125), (1.06, 0.175, 0.12), (1.16, 0.18, 0.12), (1.26, 0.19, 0.12),
                (1.34, 0.2, 0.115), (1.4, 0.2, 0.1), (1.44, 0.15, 0.08), (1.465, 0.06, 0.05)]
    tube('torso', [(0, y, 0) for y, _, _ in prof], [(a, b) for _, a, b in prof], top, n=28, stripes=10)
    # pelvis + legs
    tube('pelvis', [(0, 0.8, 0), (0, 0.9, 0), (0, 0.97, 0)], [(0.165, 0.115), (0.17, 0.12), (0.16, 0.11)], pants, n=24, stripes=10)
    legs = []
    for s in (-1, 1):
        x = s * 0.085
        pts = [(x, 0.9, 0), (x, 0.72, 0.005), (x, 0.5, 0.01), (x, 0.28, 0), (x, 0.09, -0.01)]
        rad = [(0.092, 0.095), (0.082, 0.085), (0.064, 0.068), (0.058, 0.062), (0.052, 0.055)]
        tube(f'leg{s}', pts, rad, pants, n=20, stripes=6)
        # ankle + shoe
        tube(f'ankle{s}', [(x, 0.1, -0.01), (x, 0.055, -0.005)], [(0.034, 0.036)] * 2, skin, n=14)
        if nurse:
            box(f'shoe{s}', (0.095, 0.07, 0.25), (x, 0.035, 0.035), shoe, 0.03, seg=4)
        else:  # bare feet under the blanket
            ball(f'foot{s}', (0.04, 0.035, 0.07), (x, 0.04, 0.015), skin, seg=16, rings=10)
        legs.append(x)
    # neck
    tube('neck', [(0, 1.42, -0.005), (0, 1.5, 0.0), (0, 1.53, 0.01)], [(0.045, 0.043), (0.042, 0.04), (0.042, 0.04)], skin, n=16)
    head_and_face(skin, hair_m, cy, female=nurse, older=not nurse)
    # ---- arms ----
    def arm(s, pose=None):
        S = V(s * sh_w, 1.37, 0.0)
        local = [V(0, 0, 0), V(0, -0.135, 0.0), V(0, -0.27, 0.0), V(0, -0.4, 0.01), V(0, -0.52, 0.015)]
        if pose is None:
            # relaxed A-pose for the rigged nurse: ~9 degrees out
            R = Matrix.Rotation(s * 0.16, 3, 'Z')
        else:
            rx, rz = pose  # three.js Euler XYZ, applied as Rx * Rz to a hanging arm
            R = Matrix.Rotation(rx, 3, 'X') @ Matrix.Rotation(rz, 3, 'Z')
        pts = [S + R @ q for q in local]
        if nurse:
            top_pt = S + R @ V(0, 0.02, 0)
            tube(f'sleeve{s}', [top_pt] + pts[1:2] + [pts[1] + (pts[2] - pts[1]) * 0.25], [(0.06, 0.058), (0.056, 0.053), (0.053, 0.05)], top, n=18)
            tube(f'arm{s}', [S + R @ V(0, -0.06, 0)] + pts[1:], [(0.044, 0.042), (0.044, 0.042), (0.038, 0.036), (0.034, 0.03), (0.028, 0.024)], skin, n=16)
        else:
            tube(f'sleeve{s}', [S + R @ V(0, 0.02, 0)] + pts[1:4] + [pts[3] + (pts[4] - pts[3]) * 0.5], [(0.06, 0.058), (0.057, 0.054), (0.05, 0.048), (0.046, 0.044), (0.044, 0.042)], top, n=18, stripes=4)
            tube(f'wrist{s}', [pts[3], pts[4]], [(0.034, 0.03), (0.03, 0.026)], skin, n=14)
        hand_c = pts[4] + R @ V(0, -0.07, 0.008)
        h = ball(f'hand{s}', (0.03, 0.068, 0.045), (hand_c.x, hand_c.y, hand_c.z), skin, seg=16, rings=10)
        h.rotation_euler = (R.to_euler().x, -R.to_euler().z, R.to_euler().y)
        th = pts[4] + R @ V(0, -0.04, 0.04)
        ball(f'thumb{s}', (0.014, 0.03, 0.014), (th.x, th.y, th.z), skin, seg=10, rings=8)
        return pts
    if nurse:
        arm(-1); arm(1)
    else:
        arm(-1, pose=(0.0, -0.12)); arm(1, pose=(0.14, 0.4))
    # ---- garment details ----
    if nurse:
        trim = mat('trim', '#7aa6d3', 0, 0.75); white = mat('badge', '#ffffff', 0, 0.4); steel = mat('steel', '#cdd2d6', 0.9, 0.25)
        pen = mat('pen', '#2449a6', 0, 0.4)
        for s in (-1, 1):
            tube(f'collar{s}', [(s * 0.05, 1.445, -0.02), (s * 0.06, 1.43, 0.06), (s * 0.012, 1.36, 0.118)],
                 [(0.012, 0.004), (0.014, 0.005), (0.01, 0.004)], trim, n=10, sub=1)
        tube('v_neck', [(0, 1.36, 0.1), (0, 1.42, 0.075)], [(0.006, 0.004), (0.035, 0.012)], skin, n=12, sub=0)
        for s in (-1, 1):
            box(f'pocket{s}', (0.11, 0.1, 0.01), (s * 0.09, 0.96, 0.123), trim, 0.004)
        box('chest_pocket', (0.08, 0.075, 0.008), (-0.075, 1.24, 0.131), trim, 0.003)
        cyl('pen', 0.005, 0.07, (-0.06, 1.28, 0.136), pen, v=8)
        box('badge', (0.065, 0.04, 0.006), (0.08, 1.27, 0.133), white, 0.003)
        cyl('fob', 0.017, 0.006, (0.075, 1.2, 0.136), steel, axis='z', v=16)
        for i in range(4):
            ball(f'button{i}', (0.007, 0.007, 0.004), (0, 1.3 - i * 0.1, 0.12 if i else 0.124), white, seg=10, rings=6)
    else:
        white = mat('collar', '#eef2f6', 0, 0.8)
        for s in (-1, 1):
            box(f'gown_lapel{s}', (0.07, 0.1, 0.012), (s * 0.045, 1.36, 0.105), top, 0.004, rot=(0.05, 0, s * 0.4))
        for i in range(4):
            ball(f'button{i}', (0.008, 0.008, 0.004), (0, 1.28 - i * 0.11, 0.124), white, seg=10, rings=6)
        box('chest_pocket', (0.08, 0.08, 0.008), (-0.085, 1.22, 0.128), top, 0.003)
    apply_all()
    if nurse:
        weight_parts()
    body = join_all(kind)
    if nurse:
        rig_and_animate(body)
        export('nurse-female.glb', anim=True)
    else:
        export('patient-elderly-male.glb')


# ---------------- rig + animation for the nurse ----------------
BONES = {  # three coords: head, tail, parent
    'hips': ((0, 0.92, 0), (0, 1.05, 0), None),
    'spine': ((0, 1.05, 0), (0, 1.25, 0), 'hips'),
    'chest': ((0, 1.25, 0), (0, 1.42, 0), 'spine'),
    'neck': ((0, 1.42, 0), (0, 1.5, 0), 'chest'),
    'head': ((0, 1.5, 0), (0, 1.72, 0), 'neck'),
}
for s, n in ((-1, 'R'), (1, 'L')):
    R = Matrix.Rotation(s * 0.16, 3, 'Z')
    S = V(s * 0.175, 1.37, 0)
    E = S + R @ V(0, -0.27, 0); W = S + R @ V(0, -0.52, 0.015); Hh = S + R @ V(0, -0.64, 0.02)
    BONES[f'upper_arm.{n}'] = (tuple(S), tuple(E), 'chest')
    BONES[f'forearm.{n}'] = (tuple(E), tuple(W), f'upper_arm.{n}')
    BONES[f'hand.{n}'] = (tuple(W), tuple(Hh), f'forearm.{n}')
    x = s * 0.085
    BONES[f'thigh.{n}'] = ((x, 0.92, 0), (x, 0.5, 0.01), 'hips')
    BONES[f'shin.{n}'] = ((x, 0.5, 0.01), (x, 0.08, -0.005), f'thigh.{n}')
    BONES[f'foot.{n}'] = ((x, 0.08, -0.005), (x, 0.02, 0.15), f'shin.{n}')


def allowed_bones(name):
    side = 'R' if name.endswith('-1') else ('L' if name.endswith('1') else None)
    base = name.rstrip('-1').rstrip('1') if side else name
    if base in ('sleeve', 'arm', 'hand', 'thumb'):
        return ['chest', f'upper_arm.{side}', f'forearm.{side}', f'hand.{side}']
    if base in ('leg', 'ankle', 'shoe', 'foot'):
        return ['hips', f'thigh.{side}', f'shin.{side}', f'foot.{side}']
    if base == 'pelvis':
        return ['hips', 'thigh.L', 'thigh.R']
    if base == 'neck':
        return ['chest', 'neck', 'head']
    if name in ('skull', 'jaw', 'nose', 'lips', 'hair', 'bun') or base in ('sclera', 'iris', 'brow', 'ear', 'wrinkle'):
        return ['head']
    return ['hips', 'spine', 'chest']


def weight_parts():
    segs = {n: (P(*h), P(*t)) for n, (h, t, _) in BONES.items()}
    for o in [o for o in bpy.data.objects if o.type == 'MESH']:
        bones = allowed_bones(o.name)
        groups = {n: o.vertex_groups.new(name=n) for n in bones}
        mw = o.matrix_world
        for v in o.data.vertices:
            p = mw @ v.co
            c = sorted((seg_dist(p, *segs[n]), n) for n in bones)[:2]
            ws = [(1.0 / (d + 0.012) ** 4, n) for d, n in c]
            tot = sum(w for w, _ in ws)
            for w, n in ws: groups[n].add([v.index], w / tot, 'REPLACE')


ARM_OFFSET = 0.0  # extra adduction for imported A-pose characters


def seg_dist(p, a, b):
    ab = b - a; t = max(0.0, min(1.0, (p - a).dot(ab) / max(ab.length_squared, 1e-9)))
    return (p - (a + ab * t)).length


def rig_and_animate(body):
    arm_data = bpy.data.armatures.new('rig'); rig = bpy.data.objects.new('rig', arm_data)
    bpy.context.collection.objects.link(rig)
    bpy.context.view_layer.objects.active = rig; bpy.ops.object.mode_set(mode='EDIT')
    eb = {}
    for name, (h, t, par) in BONES.items():
        b = arm_data.edit_bones.new(name); b.head = P(*h); b.tail = P(*t); b.roll = 0
        if par: b.parent = eb[par]; b.use_connect = False
        eb[name] = b
    bpy.ops.object.mode_set(mode='OBJECT')
    # weights: inverse-distance to bone segments, limited to the 2 nearest, with side gating
    segs = {n: (P(*h), P(*t)) for n, (h, t, _) in BONES.items()}
    groups = {}
    for v in ([] if body.vertex_groups else body.data.vertices):
        p = v.co; x3 = p.x  # three x == blender x
        cands = []
        for n, (a, b) in segs.items():
            if n.endswith('.L') and x3 < -0.02: continue
            if n.endswith('.R') and x3 > 0.02: continue
            cands.append((seg_dist(p, a, b), n))
        cands.sort(); top2 = cands[:2]
        ws = [(1.0 / (d + 0.01) ** 4, n) for d, n in top2]
        tot = sum(w for w, _ in ws)
        for w, n in ws:
            groups[n].add([v.index], w / tot, 'REPLACE')
    mod = body.modifiers.new('armature', 'ARMATURE'); mod.object = rig; body.parent = rig
    # find which local-X rotation sign swings each limb forward (towards three +Z = blender -Y)
    pb = rig.pose.bones
    bpy.context.view_layer.update()

    def forward_sign(name):
        bone = pb[name]; bone.rotation_mode = 'XYZ'
        bone.rotation_euler = (0.3, 0, 0); bpy.context.view_layer.update()
        tail = (rig.matrix_world @ bone.tail).copy()
        bone.rotation_euler = (0, 0, 0); bpy.context.view_layer.update()
        rest = (rig.matrix_world @ bone.tail).copy()
        return 1 if (tail.y - rest.y) < 0 else -1  # blender -Y is forward
    F = {n: forward_sign(n) for n in ('thigh.L', 'thigh.R', 'shin.L', 'shin.R', 'upper_arm.L', 'upper_arm.R',
                                      'forearm.L', 'forearm.R', 'spine', 'chest', 'head', 'hips')}

    def side_sign(name):  # rotation about local Z that moves the arm outward (away from body)
        bone = pb[name]; bone.rotation_euler = (0, 0, 0.3); bpy.context.view_layer.update()
        t = (rig.matrix_world @ bone.tail).copy(); bone.rotation_euler = (0, 0, 0); bpy.context.view_layer.update()
        r = (rig.matrix_world @ bone.tail).copy()
        out = 1 if name.endswith('.L') else -1
        return 1 if (t.x - r.x) * out > 0 else -1
    Sd = {n: side_sign(n) for n in ('upper_arm.L', 'upper_arm.R', 'forearm.L', 'forearm.R')}
    for b in pb: b.rotation_mode = 'XYZ'

    def action(name, frames, keys, loop=True):
        """keys: {bone: [(frame, (fwd, side, twist)), ...]}  fwd>0 swings forward."""
        act = bpy.data.actions.new(name)
        rig.animation_data_create(); rig.animation_data.action = act
        for b in pb:
            b.rotation_euler = (0, 0, 0); b.location = (0, 0, 0)
        for bone, ks in keys.items():
            if bone == 'hips_loc':
                continue
            b = pb[bone]
            for f, val in ks:
                fwd, side, twist = val
                if bone.startswith('upper_arm'): side += ARM_OFFSET
                b.rotation_euler = (fwd * F.get(bone, 1), twist, side * Sd.get(bone, 1))
                b.keyframe_insert('rotation_euler', frame=f)
        for f, dy in keys.get('hips_loc', []):
            pb['hips'].location = (0, dy, 0); pb['hips'].keyframe_insert('location', frame=f)
        act.use_fake_user = True
        # push to NLA so the exporter keeps every clip
        tr = rig.animation_data.nla_tracks.new(); tr.name = name
        tr.strips.new(name, 1, act)
        rig.animation_data.action = None
        return act

    fps = 24; bpy.context.scene.render.fps = fps
    L, Rr = '.L', '.R'
    # walk (1 s loop)
    W = 0.42
    action('walk', fps, {
        'thigh.L': [(1, (W, 0, 0)), (13, (-W, 0, 0)), (25, (W, 0, 0))],
        'thigh.R': [(1, (-W, 0, 0)), (13, (W, 0, 0)), (25, (-W, 0, 0))],
        'shin.L': [(1, (0, 0, 0)), (7, (-0.6, 0, 0)), (13, (-0.1, 0, 0)), (19, (0, 0, 0)), (25, (0, 0, 0))],
        'shin.R': [(1, (-0.1, 0, 0)), (7, (0, 0, 0)), (13, (0, 0, 0)), (19, (-0.6, 0, 0)), (25, (-0.1, 0, 0))],
        'upper_arm.L': [(1, (-0.35, 0.05, 0)), (13, (0.35, 0.05, 0)), (25, (-0.35, 0.05, 0))],
        'upper_arm.R': [(1, (0.35, 0.05, 0)), (13, (-0.35, 0.05, 0)), (25, (0.35, 0.05, 0))],
        'forearm.L': [(1, (0.2, 0, 0)), (13, (0.45, 0, 0)), (25, (0.2, 0, 0))],
        'forearm.R': [(1, (0.45, 0, 0)), (13, (0.2, 0, 0)), (25, (0.45, 0, 0))],
        'spine': [(1, (0.04, 0, 0.05)), (13, (0.04, 0, -0.05)), (25, (0.04, 0, 0.05))],
        'hips_loc': [(1, 0), (7, 0.02), (13, 0), (19, 0.02), (25, 0)],
    })
    # idle (2 s breathing loop)
    action('idle', fps * 2, {
        'spine': [(1, (0, 0, 0)), (25, (0.03, 0, 0)), (49, (0, 0, 0))],
        'head': [(1, (0, 0, 0)), (25, (-0.03, 0, 0.04)), (49, (0, 0, 0))],
        'upper_arm.L': [(1, (0, 0.02, 0)), (25, (0.03, 0.03, 0)), (49, (0, 0.02, 0))],
        'upper_arm.R': [(1, (0, 0.02, 0)), (25, (0.03, 0.03, 0)), (49, (0, 0.02, 0))],
        'forearm.L': [(1, (0.12, 0, 0)), (49, (0.12, 0, 0))],
        'forearm.R': [(1, (0.12, 0, 0)), (49, (0.12, 0, 0))],
    })
    # work: hands forward at waist height, small motions
    action('work', fps * 2, {
        'spine': [(1, (0.16, 0, 0)), (49, (0.16, 0, 0))],
        'head': [(1, (0.25, 0, 0)), (25, (0.3, 0, 0.05)), (49, (0.25, 0, 0))],
        'upper_arm.L': [(1, (0.7, -0.15, 0)), (25, (0.85, -0.12, 0)), (49, (0.7, -0.15, 0))],
        'upper_arm.R': [(1, (0.8, -0.1, 0)), (25, (0.7, -0.15, 0)), (49, (0.8, -0.1, 0))],
        'forearm.L': [(1, (0.9, 0, 0)), (25, (0.7, 0, 0)), (49, (0.9, 0, 0))],
        'forearm.R': [(1, (0.8, 0, 0)), (25, (1.0, 0, 0)), (49, (0.8, 0, 0))],
    })
    # wash: lean over the basin, hands together under the tap, rubbing
    action('wash', fps, {
        'spine': [(1, (0.24, 0, 0)), (25, (0.24, 0, 0))],
        'chest': [(1, (0.08, 0, 0)), (25, (0.08, 0, 0))],
        'head': [(1, (0.3, 0, 0)), (25, (0.3, 0, 0))],
        'upper_arm.L': [(1, (0.42, -0.1, 0)), (7, (0.48, -0.16, 0)), (13, (0.42, -0.1, 0)), (19, (0.48, -0.16, 0)), (25, (0.42, -0.1, 0))],
        'upper_arm.R': [(1, (0.48, -0.16, 0)), (7, (0.42, -0.1, 0)), (13, (0.48, -0.16, 0)), (19, (0.42, -0.1, 0)), (25, (0.48, -0.16, 0))],
        'forearm.L': [(1, (1.0, -0.25, 0)), (7, (0.95, -0.35, 0)), (13, (1.0, -0.25, 0)), (19, (0.95, -0.35, 0)), (25, (1.0, -0.25, 0))],
        'forearm.R': [(1, (0.95, -0.35, 0)), (7, (1.0, -0.25, 0)), (13, (0.95, -0.35, 0)), (19, (1.0, -0.25, 0)), (25, (0.95, -0.35, 0))],
    })
    # reach: right... (the pole is to her right when she faces it) — raise both, mostly R
    action('reach', fps * 2, {
        'spine': [(1, (-0.05, 0, 0)), (49, (-0.05, 0, 0))],
        'head': [(1, (-0.35, 0, 0)), (49, (-0.35, 0, 0))],
        'upper_arm.R': [(1, (2.3, 0.05, 0)), (25, (2.4, 0.05, 0)), (49, (2.3, 0.05, 0))],
        'forearm.R': [(1, (0.3, 0, 0)), (25, (0.5, 0, 0)), (49, (0.3, 0, 0))],
        'upper_arm.L': [(1, (0.5, -0.1, 0)), (49, (0.5, -0.1, 0))],
        'forearm.L': [(1, (0.8, 0, 0)), (49, (0.8, 0, 0))],
    })
    print('forward signs', F, 'side signs', Sd)


if __name__ == '__main__':
    which = sys.argv[sys.argv.index('--') + 3:] or ['all']
    jobs = {'bed': build_bed, 'cabinet': build_cabinet, 'cart': build_cart, 'ivpole': build_ivpole,
            'sink': build_sink, 'waste': build_waste, 'nurse': lambda: build_person('nurse'),
            'patient': lambda: build_person('patient')}
    for k, fn in jobs.items():
        if 'all' in which or k in which:
            fn()
