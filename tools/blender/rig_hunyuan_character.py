"""Rig + animate an image-to-3D character (Hunyuan3D GLB) with the scene's skeleton and clips."""
import sys, math, bpy, bmesh
from mathutils import Vector
args = sys.argv[sys.argv.index('--') + 1:]
SRC, OUT, HEIGHT, MODE, NAME = args[0], args[1], float(args[2]), args[3], args[4]
import os
HERE = os.path.dirname(os.path.abspath(__file__))
sys.argv = ['x', '--', OUT, HERE]
sys.path.insert(0, HERE)
import build_assets as BA
from build_assets import P, V, seg_dist

bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=SRC)
meshes = [o for o in bpy.data.objects if o.type == 'MESH']
bpy.ops.object.select_all(action='DESELECT')
for o in meshes: o.select_set(True)
bpy.context.view_layer.objects.active = meshes[0]
if len(meshes) > 1: bpy.ops.object.join()
body = bpy.context.object
# unparent & apply transforms
bpy.ops.object.parent_clear(type='CLEAR_KEEP_TRANSFORM')
bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
for o in list(bpy.data.objects):
    if o is not body: bpy.data.objects.remove(o)
me = body.data
zs = [v.co.z for v in me.vertices]; zmin, zmax = min(zs), max(zs)
s = HEIGHT / (zmax - zmin)
feet = [v.co for v in me.vertices if v.co.z < zmin + 0.08 * (zmax - zmin)]
cx = sum(c.x for c in feet) / len(feet); cy = sum(c.y for c in feet) / len(feet)
for v in me.vertices:
    v.co = Vector(((v.co.x - cx) * s, (v.co.y - cy) * s, (v.co.z - zmin) * s))
me.update()
# downscale texture for mobile
for img in bpy.data.images:
    if img.size[0] > 1024: img.scale(1024, 1024)
H = HEIGHT
T3 = lambda co: Vector((co.x, co.z, -co.y))  # blender -> three
verts3 = [T3(v.co) for v in me.vertices]

if MODE == 'static':
    for m in me.materials:
        if m and m.use_nodes:
            b = m.node_tree.nodes.get('Principled BSDF')
            if b: b.inputs['Roughness'].default_value = 0.85
    BA.export(NAME)
    raise SystemExit

# ---- segment arms by the gap between arm and torso in each height band ----
band = 0.02
is_arm = [False] * len(verts3)
centroids = {1: [], -1: []}
armpit = {1: 0.0, -1: 0.0}
TIP = {}
for sg in (1, -1):
    _S0 = V(sg * 0.105 * H, 0.815 * H, 0)
    tip = max((p for p in verts3 if p.x * sg > 0.14 * H and p.y > 0.35 * H), key=lambda p: (p - _S0).length)
    TIP[sg] = tip
    y = tip.y - band / 2; prev = tip
    while y < 0.88 * H:
        idx = [i for i, p in enumerate(verts3) if y <= p.y < y + band and p.x * sg > 0]
        xs = sorted((abs(verts3[i].x), i) for i in idx)
        # cluster around the previous arm centre, bounded by gaps on the inner side
        near = [(a, i) for a, i in xs if abs(a - abs(prev.x)) < 0.09]
        if not near: break
        lo = min(a for a, _ in near)
        inner = [a for a, _ in xs if a < lo]
        gap = (lo - max(inner)) if inner else 1.0
        if gap < 0.006: break           # arm has merged with the torso (armpit / shoulder)
        arm_ids = [i for a, i in near]
        for i in arm_ids: is_arm[i] = True
        c = sum((verts3[i] for i in arm_ids), Vector()) / len(arm_ids)
        centroids[sg].append(c); armpit[sg] = y + band
        prev = c; y += band
for sg in (1, -1):
    if armpit[sg] == 0.0: armpit[sg] = TIP[sg].y + 0.25
print('armpit', armpit, 'bands', {k: len(v) for k, v in centroids.items()})
# arm axis: least squares line through band centroids (x and z as functions of y)
def fit(cs):
    n = len(cs); my = sum(c.y for c in cs) / n
    sy = sum((c.y - my) ** 2 for c in cs) or 1e-9
    mx = sum(c.x for c in cs) / n; mz = sum(c.z for c in cs) / n
    kx = sum((c.y - my) * (c.x - mx) for c in cs) / sy; kz = sum((c.y - my) * (c.z - mz) for c in cs) / sy
    return lambda yy: V(mx + kx * (yy - my), yy, mz + kz * (yy - mz * 0 - my) if False else mz + kz * (yy - my))
L = max(verts3, key=lambda p: p.x); R = min(verts3, key=lambda p: p.x)
T = {1: L, -1: R}
S = {}
for sg in (1, -1):
    sy_ = 0.815 * H
    S[sg] = V(sg * 0.105 * H, sy_, 0.0)
    T[sg] = TIP[sg].copy()
print('S', S, 'T', T)
bones = {
    'hips': ((0, 0.53 * H, 0), (0, 0.6 * H, 0), None),
    'spine': ((0, 0.6 * H, 0), (0, 0.72 * H, 0), 'hips'),
    'chest': ((0, 0.72 * H, 0), (0, 0.83 * H, 0), 'spine'),
    'neck': ((0, 0.83 * H, 0), (0, 0.87 * H, 0), 'chest'),
    'head': ((0, 0.87 * H, 0), (0, 1.0 * H, 0), 'neck'),
}
angles = []
for sgn, n in ((-1, 'R'), (1, 'L')):
    d = (T[sgn] - S[sgn]); ln = d.length; dn = d.normalized()
    Wr = S[sgn] + dn * (ln - 0.105 * H); E = S[sgn] + dn * ((ln - 0.105 * H) * 0.52)
    angles.append(math.acos(max(-1, min(1, dn.dot(V(0, -1, 0))))))
    bones[f'upper_arm.{n}'] = (tuple(S[sgn]), tuple(E), 'chest')
    bones[f'forearm.{n}'] = (tuple(E), tuple(Wr), f'upper_arm.{n}')
    bones[f'hand.{n}'] = (tuple(Wr), tuple(T[sgn]), f'forearm.{n}')
    x = sgn * 0.056 * H
    bones[f'thigh.{n}'] = ((x, 0.53 * H, 0), (x, 0.285 * H, 0.005), 'hips')
    bones[f'shin.{n}'] = ((x, 0.285 * H, 0.005), (x, 0.04 * H, -0.01), f'thigh.{n}')
    bones[f'foot.{n}'] = ((x, 0.04 * H, -0.01), (x, 0.01, 0.13), f'shin.{n}')
BA.BONES.clear(); BA.BONES.update(bones)
BA.ARM_OFFSET = -(sum(angles) / 2 - 0.16)
print('arm angle', sum(angles) / 2, 'offset', BA.ARM_OFFSET)
for n_ in ('L','R'):
    h_,t_,_=bones[f'upper_arm.{n_}']; e_=bones[f'forearm.{n_}'][1]
    print('ARM', n_, 'S', [round(c,3) for c in h_], 'upper', round((Vector(t_)-Vector(h_)).length,3), 'fore', round((Vector(e_)-Vector(t_)).length,3))

# ---- extend arm set to the fingers (they hang below the extreme-x vertex) ----
for sgn, n in ((-1, 'R'), (1, 'L')):
    h, t, _ = bones[f'hand.{n}']; h = Vector(h); t = Vector(t)
    t2 = t + (t - h).normalized() * 0.1
    for i, p in enumerate(verts3):
        if not is_arm[i] and p.x * sgn > 0.15 and p.y < armpit[sgn] and seg_dist(p, h, t2) < 0.08:
            is_arm[i] = True
# ---- weights ----
segs = {n: (P(*h), P(*t)) for n, (h, t, _) in bones.items()}
groups = {n: body.vertex_groups.new(name=n) for n in bones}
crotch = 0.47 * H
for i, v in enumerate(me.vertices):
    p3 = verts3[i]; pb = v.co
    side = 'L' if p3.x > 0 else 'R'; sg = 1 if p3.x > 0 else -1
    if is_arm[i]:
        cand = [f'upper_arm.{side}', f'forearm.{side}', f'hand.{side}']
    elif p3.y > armpit[sg] - 0.01 and abs(p3.x) > abs(S[sg].x) - 0.05 and p3.y < 0.88 * H:
        cand = ['chest', f'upper_arm.{side}']   # shoulder cap
    elif p3.y < crotch:
        cand = ['hips', f'thigh.{side}', f'shin.{side}', f'foot.{side}']
    else:
        cand = ['hips', 'spine', 'chest', 'neck', 'head']
    c = sorted((seg_dist(pb, *segs[n]), n) for n in cand)[:2]
    ws = [(1.0 / (d + 0.015) ** 4, n) for d, n in c]
    tot = sum(w for w, _ in ws)
    for w, n in ws: groups[n].add([i], w / tot, 'REPLACE')
for m in me.materials:
    if m and m.use_nodes:
        b = m.node_tree.nodes.get('Principled BSDF')
        if b: b.inputs['Roughness'].default_value = 0.85
import json as _json
_h, _e, _ = bones['upper_arm.L']; _w = bones['forearm.L'][1]
_S = Vector(_h); _ax = (Vector(_w) - _S)
_ds = []
for i, p in enumerate(verts3):
    if not is_arm[i] or p.x <= 0: continue
    t_ = (p - _S).dot(_ax) / _ax.length_squared
    if 0.55 < t_ < 0.85: _ds.append((p - (_S + _ax * t_)).length)
_rad = sorted(_ds)[len(_ds) // 2] if _ds else 0.045
print('ARMJSON', _json.dumps({'shoulder': [round(c, 3) for c in _h], 'upper': round((Vector(_e) - _S).length, 3),
      'fore': round((Vector(_w) - Vector(_e)).length, 3), 'radius': round(_rad, 3)}))
if MODE == 'pose':
    # bring both arms ~9 degrees toward the body so the hands rest inside the bed rails.
    # Soft deformation: arm vertices turn fully, nearby torso/sleeve vertices partly, so nothing tears.
    from mathutils import Matrix
    TURN = 0.16
    def smooth(a, b, x):
        t = max(0.0, min(1.0, (x - a) / (b - a))); return t * t * (3 - 2 * t)
    new_dir = {}
    for sgn, n_ in ((1, 'L'), (-1, 'R')):
        Sh = Vector(bones[f'upper_arm.{n_}'][0]); Tt = Vector(bones[f'hand.{n_}'][1])
        R3 = Matrix.Rotation(-sgn * TURN, 3, 'Z')  # three coords: about the front axis, toward the body
        for i, v in enumerate(me.vertices):
            p = verts3[i]
            if p.x * sgn <= 0.02: continue
            Wh = Vector(bones[f'hand.{n_}'][0]); Tx = Tt + (Tt - Wh).normalized() * 0.08
            if is_arm[i] or (p.x * sgn > 0.17 and seg_dist(p, Wh, Tx) < 0.1):
                w = 1.0
            else:
                d = seg_dist(p, Sh, Tt)
                w = (1.0 - smooth(0.05, 0.13, d)) * smooth(0.85 * H * 0.6, 0.62 * H, p.y)
                w *= smooth(0.04, 0.12, abs(p.x))
            if w <= 0: continue
            q = Sh + (Matrix.Rotation(-sgn * TURN * w, 3, 'Z') @ (p - Sh))
            v.co = Vector((q.x, -q.z, q.y))
        d3 = (Vector(bones[f'forearm.{n_}'][1]) - Sh).normalized()
        new_dir[n_] = R3 @ d3
    me.update()
    for g in list(body.vertex_groups): body.vertex_groups.remove(g)
    # measure the turned left arm: how far the hand reaches along the arm direction
    S_ = Vector(bones['upper_arm.L'][0]); dL = new_dir['L'].normalized()
    pts = [Vector((v.co.x, v.co.z, -v.co.y)) for v in me.vertices]
    reach = max(((p - S_).dot(dL)) for p in pts if p.x > 0.12 and (p - (S_ + dL * (p - S_).dot(dL))).length < 0.08)
    wrist_d = reach - 0.12
    _e = tuple(S_ + dL * wrist_d * 0.55); _w = tuple(S_ + dL * wrist_d)
    print('reach', round(reach, 3))
    print('ARMJSON3', _json.dumps({'shoulder': [round(c, 3) for c in _h], 'dir': [round(c, 4) for c in new_dir['L']],
          'upper': round((Vector(_e) - _S).length, 3), 'fore': round((Vector(_w) - Vector(_e)).length, 3), 'radius': round(_rad, 3)}))
    BA.export(NAME)
else:
    BA.rig_and_animate(body)
    BA.export(NAME, anim=True)
