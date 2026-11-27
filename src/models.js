// Swaps the code-built placeholder models for real GLB files listed in models/manifest.json.
// Each enabled entry is loaded, scaled to a real-world size, centred on the placeholder and
// parented to it, so the teaching flow, hit areas and camera shots keep working unchanged.
import * as THREE from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { DRACOLoader } from 'three/addons/loaders/DRACOLoader.js';
import { KTX2Loader } from 'three/addons/loaders/KTX2Loader.js';
import { MeshoptDecoder } from 'three/addons/libs/meshopt_decoder.module.js';
import { clone as cloneSkinned } from 'three/addons/utils/SkeletonUtils.js';

const CDN = 'https://cdn.jsdelivr.net/npm/three@0.170.0/examples/jsm/libs/';
const DEG = Math.PI / 180;

function inside(obj, keep) {
  for (let o = obj; o; o = o.parent) if (keep.includes(o)) return true;
  return false;
}
function hasKeptChild(obj, keep) {
  let found = false;
  obj.traverse((c) => { if (c !== obj && keep.includes(c)) found = true; });
  return found;
}
// Hide the placeholder's own meshes but keep them raycastable (they stay as click areas).
function hidePlaceholder(group, keep = []) {
  group.traverse((m) => {
    if (!m.isMesh || inside(m, keep) || hasKeptChild(m, keep)) return;
    m.visible = false;
  });
}

// Rotate, scale to `size` metres along `axis`, then put the bottom at y=0 and centre x/z on the origin.
// With fit:false the model is used at its own scale and origin (for models authored in scene units).
function fit(obj, e) {
  const r = e.rotation || [0, 0, 0];
  obj.rotation.set(r[0] * DEG, r[1] * DEG, r[2] * DEG);
  if (e.fit === false) { // authored in scene units with the placeholder's origin: place as-is
    const o = e.offset || [0, 0, 0];
    obj.position.set(o[0], o[1], o[2]);
    obj.traverse((m) => { if (m.isMesh) { m.castShadow = m.receiveShadow = true; } });
    return;
  }
  obj.updateMatrixWorld(true);
  let box = new THREE.Box3().setFromObject(obj);
  const size = box.getSize(new THREE.Vector3());
  const axis = e.axis || 'y';
  const current = axis === 'max' ? Math.max(size.x, size.z) : size[axis];
  if (current > 0 && e.size) obj.scale.multiplyScalar(e.size / current);
  obj.updateMatrixWorld(true);
  box = new THREE.Box3().setFromObject(obj);
  const c = box.getCenter(new THREE.Vector3());
  const o = e.offset || [0, 0, 0];
  obj.position.set(-c.x + o[0], -box.min.y + o[1], -c.z + o[2]);
  obj.traverse((m) => { if (m.isMesh) { m.castShadow = m.receiveShadow = true; } });
}

function setupRig(target, root, clips) {
  const rig = target.rig;
  if (!rig || !clips.length) return;
  const mixer = new THREE.AnimationMixer(root);
  const find = (name) => clips.find((c) => c.name.toLowerCase().includes(name));
  const actions = {};
  for (const name of ['idle', 'walk', 'work', 'wash', 'reach']) {
    const clip = find(name) || (name !== 'idle' && name !== 'walk' ? find('work') || find('idle') : null) || clips[0];
    actions[name] = mixer.clipAction(clip);
  }
  let current = actions.idle; current.play();
  rig.mixer = mixer;
  rig.play = (name) => {
    const next = actions[name] || actions.idle;
    if (next === current) return;
    next.reset().fadeIn(0.25).play(); current.fadeOut(0.25); current = next;
  };
  target.group.userData.useRig = true;
}

export async function loadModels({ renderer, slots, onDone }) {
  let manifest;
  try {
    const res = await fetch('models/manifest.json', { cache: 'no-cache' });
    if (!res.ok) return onDone && onDone(0);
    manifest = await res.json();
  } catch { return onDone && onDone(0); }

  const loader = new GLTFLoader();
  loader.setDRACOLoader(new DRACOLoader().setDecoderPath(CDN + 'draco/gltf/'));
  loader.setKTX2Loader(new KTX2Loader().setTranscoderPath(CDN + 'basis/').detectSupport(renderer));
  loader.setMeshoptDecoder(MeshoptDecoder);

  let loaded = 0;
  for (const e of manifest.models || []) {
    if (!e.enabled || !e.file) continue;
    const targets = slots[e.slot];
    if (!targets) { console.warn('[models] unknown slot', e.slot); continue; }
    try {
      const gltf = await loader.loadAsync('models/' + e.file);
      targets.forEach((t, i) => {
        if (e.only != null && e.only !== i) return;
        const root = i === 0 ? gltf.scene : cloneSkinned(gltf.scene);
        fit(root, e);
        hidePlaceholder(t.group, t.keep);
        t.group.add(root);
        setupRig(t, root, gltf.animations);
        if (t.onLoad) t.onLoad(e, root);
      });
      loaded++;
    } catch (err) {
      console.warn('[models] could not load', e.file, err);
    }
  }
  onDone && onDone(loaded);
}
