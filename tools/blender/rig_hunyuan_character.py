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
    # bake the lying-patient arm pose: left arm out toward the nurse, right arm by the side
    from mathutils import Matrix
    arm_data = bpy.data.armatures.new('rig'); rig = bpy.data.objects.new('rig', arm_data)
    bpy.context.collection.objects.link(rig); bpy.context.view_layer.objects.active = rig
    bpy.ops.object.mode_set(mode='EDIT'); eb = {}
    for n_, (h_, t_, par) in bones.items():
        e = arm_data.edit_bones.new(n_); e.head = P(*h_); e.tail = P(*t_)
        if par: e.parent = eb[par]
        eb[n_] = e
    bpy.ops.object.mode_set(mode='OBJECT')
    mod = body.modifiers.new('arm', 'ARMATURE'); mod.object = rig
    targets = {'L': Matrix.Rotation(0.14, 3, 'X') @ Matrix.Rotation(0.4, 3, 'Z') @ V(0, -1, 0),
               'R': Matrix.Rotation(-0.12, 3, 'Z') @ V(0, -1, 0)}
    for n_, tgt in targets.items():
        pb = rig.pose.bones[f'upper_arm.{n_}']
        h_, t_, _ = bones[f'upper_arm.{n_}']
        cur = (P(*bones[f'hand.{n_}'][1]) - P(*h_)).normalized()
        want = P(*tgt).normalized()
        q = cur.rotation_difference(want)
        head = P(*h_)
        M = Matrix.Translation(head) @ q.to_matrix().to_4x4() @ Matrix.Translation(-head)
        pb.matrix = M @ pb.bone.matrix_local
        bpy.context.view_layer.update()
    bpy.context.view_layer.objects.active = body
    bpy.ops.object.modifier_apply(modifier='arm')
    bpy.data.objects.remove(rig)
    for g in list(body.vertex_groups): body.vertex_groups.remove(g)
    S_ = Vector(bones['upper_arm.L'][0]); dir_ = Vector(targets['L']).normalized()
    proj = [((T3(v.co) - S_).dot(dir_), T3(v.co)) for v in body.data.vertices if T3(v.co).x > 0.12]
    proj = [(d_, p_) for d_, p_ in proj if (p_ - (S_ + dir_ * d_)).length < 0.08]
    L_end = max(d_ for d_, _ in proj)
    wrist_d = L_end - 0.17
    print('ARMJSON2', _json.dumps({'shoulder': [round(c, 3) for c in S_], 'upper': round(wrist_d * 0.52, 3), 'fore': round(wrist_d * 0.48, 3), 'radius': _rad, 'L_end': round(L_end, 3)}))
    BA.export(NAME)
else:
    BA.rig_and_animate(body)
    BA.export(NAME, anim=True)
