import * as THREE from 'three';
import { OrbitControls } from 'three/addons/controls/OrbitControls.js';
import { RoundedBoxGeometry } from 'three/addons/geometries/RoundedBoxGeometry.js';
import { RoomEnvironment } from 'three/addons/environments/RoomEnvironment.js';
import { loadModels } from './models.js';

const isMobile = matchMedia('(pointer:coarse)').matches || Math.min(innerWidth, innerHeight) < 600;
const canvas = document.getElementById('c');
const renderer = new THREE.WebGLRenderer({ canvas, antialias: true, powerPreference: 'high-performance' });
renderer.setPixelRatio(Math.min(devicePixelRatio, isMobile ? 1.5 : 2));
renderer.toneMapping = THREE.ACESFilmicToneMapping;
renderer.toneMappingExposure = 0.82;
renderer.outputColorSpace = THREE.SRGBColorSpace;
renderer.shadowMap.enabled = !isMobile;
renderer.shadowMap.type = THREE.PCFSoftShadowMap;

const scene = new THREE.Scene();
scene.background = new THREE.Color('#e9eef0');
const pmrem = new THREE.PMREMGenerator(renderer);
scene.environment = pmrem.fromScene(new RoomEnvironment(), 0.04).texture;
scene.environmentIntensity = 0.4;

const camera = new THREE.PerspectiveCamera(55, 1, 0.05, 60);
camera.position.set(0.6, 1.75, 4.6);
const controls = new OrbitControls(camera, canvas);
controls.target.set(0.6, 0.9, -0.6);
controls.enableDamping = true;
controls.minDistance = 0.6; controls.maxDistance = 6.5;
controls.maxPolarAngle = Math.PI * 0.49;
controls.screenSpacePanning = true;

/* ---------- textures & materials ---------- */
const loader = new THREE.TextureLoader();
function tex(key, rx, ry) {
  const t = loader.load(`assets/textures/${key}.jpg`);
  t.colorSpace = THREE.SRGBColorSpace; t.wrapS = t.wrapT = THREE.RepeatWrapping;
  t.repeat.set(rx, ry); t.anisotropy = 4; return t;
}
const std = (o) => new THREE.MeshStandardMaterial(o);
const M = {
  floor: std({ map: tex('floor', 4, 3.4), roughness: 0.55 }),
  wall: std({ map: tex('wall', 3, 1.6), roughness: 0.9, color: '#e4f2e6' }),
  ceiling: std({ map: tex('ceiling', 4, 3), roughness: 1 }),
  curtain: std({ map: tex('curtain', 2, 2), roughness: 0.95, side: THREE.DoubleSide }),
  white: std({ color: '#f4f5f5', roughness: 0.45 }),
  offwhite: std({ color: '#e6e9ea', roughness: 0.5 }),
  gray: std({ color: '#a9b1b6', roughness: 0.45 }),
  dark: std({ color: '#3a4248', roughness: 0.5 }),
  steel: std({ color: '#c9ced2', metalness: 0.9, roughness: 0.28 }),
  sheet: std({ color: '#fbfbfa', roughness: 0.85 }),
  mattress: std({ color: '#9cc7ea', roughness: 0.7 }),
  blueDrawer: std({ color: '#3d7fd0', roughness: 0.5 }),
  wood: std({ color: '#d8b98a', roughness: 0.6 }),
  yellow: std({ color: '#f3c613', roughness: 0.45 }),
  glass: std({ color: '#dff3ff', roughness: 0.05, metalness: 0, transparent: true, opacity: 0.35 }),
  fluid: std({ color: '#eaf7ff', roughness: 0.1, transparent: true, opacity: 0.55 }),
  green: std({ color: '#2bb673', roughness: 0.4 }),
  red: std({ color: '#e23b3b', roughness: 0.4 }),
  base: std({ color: '#9aa3a8', roughness: 0.6 }),
};

/* ---------- helpers ---------- */
function rb(w, h, d, mat, r = 0.02) {
  const m = new THREE.Mesh(new RoundedBoxGeometry(w, h, d, 2, Math.min(r, w / 2, h / 2, d / 2)), mat);
  m.castShadow = m.receiveShadow = true; return m;
}
function box(w, h, d, mat) { const m = new THREE.Mesh(new THREE.BoxGeometry(w, h, d), mat); m.castShadow = m.receiveShadow = true; return m; }
function cyl(rt, rb_, h, mat, seg = 16) { const m = new THREE.Mesh(new THREE.CylinderGeometry(rt, rb_, h, seg), mat); m.castShadow = true; return m; }
function sph(r, mat, seg = 20) { const m = new THREE.Mesh(new THREE.SphereGeometry(r, seg, seg * 0.75), mat); m.castShadow = true; return m; }
function cap(r, len, mat) { const m = new THREE.Mesh(new THREE.CapsuleGeometry(r, len, 6, 14), mat); m.castShadow = true; return m; }
function at(o, x, y, z) { o.position.set(x, y, z); return o; }
function add(p, ...c) { c.forEach((x) => p.add(x)); return p; }
const blobTex = (() => { const c = document.createElement('canvas'); c.width = c.height = 128; const g = c.getContext('2d');
  const gr = g.createRadialGradient(64, 64, 4, 64, 64, 64); gr.addColorStop(0, 'rgba(0,0,0,.42)'); gr.addColorStop(1, 'rgba(0,0,0,0)');
  g.fillStyle = gr; g.fillRect(0, 0, 128, 128); return new THREE.CanvasTexture(c); })();
function blob(w, d, x, z, o = 1) {
  const m = new THREE.Mesh(new THREE.PlaneGeometry(w, d), new THREE.MeshBasicMaterial({ map: blobTex, transparent: true, depthWrite: false, opacity: o }));
  m.rotation.x = -Math.PI / 2; m.position.set(x, 0.004, z); scene.add(m); return m;
}

/* ---------- room (6m x 5m x 2.8m) ---------- */
const RW = 6, RD = 5, RH = 2.8;
const floor = new THREE.Mesh(new THREE.PlaneGeometry(RW, RD), M.floor); floor.rotation.x = -Math.PI / 2; floor.receiveShadow = true; scene.add(floor);
const ceil = new THREE.Mesh(new THREE.PlaneGeometry(RW, RD), M.ceiling); ceil.rotation.x = Math.PI / 2; ceil.position.y = RH; scene.add(ceil);
function wall(w, x, z, ry) { const m = new THREE.Mesh(new THREE.PlaneGeometry(w, RH), M.wall); m.position.set(x, RH / 2, z); m.rotation.y = ry; m.receiveShadow = true; scene.add(m);
  const sk = box(w, 0.1, 0.015, M.gray); sk.position.set(x, 0.05, z); sk.rotation.y = ry; sk.translateZ(0.008); scene.add(sk); return m; }
wall(RW, 0, -RD / 2, 0);
wall(RD, RW / 2, 0, -Math.PI / 2);
// left wall with window opening (built from pieces)
{ const x = -RW / 2, wz0 = -1.9, wz1 = 0.3, y0 = 0.9, y1 = 2.3;
  const parts = [[-RD / 2, wz0, 0, RH], [wz1, RD / 2, 0, RH], [wz0, wz1, 0, y0], [wz0, wz1, y1, RH]];
  for (const [z0, z1, ya, yb] of parts) { const m = new THREE.Mesh(new THREE.PlaneGeometry(z1 - z0, yb - ya), M.wall);
    m.position.set(x, (ya + yb) / 2, (z0 + z1) / 2); m.rotation.y = Math.PI / 2; m.receiveShadow = true; scene.add(m); }
  const sk = box(0.015, 0.1, RD, M.gray); sk.position.set(x + 0.008, 0.05, 0); scene.add(sk);
  // outside view
  const oc = document.createElement('canvas'); oc.width = 512; oc.height = 320; const g = oc.getContext('2d');
  let gr = g.createLinearGradient(0, 0, 0, 320); gr.addColorStop(0, '#bfe0f5'); gr.addColorStop(0.65, '#eaf6fb'); gr.addColorStop(1, '#cfe7c4'); g.fillStyle = gr; g.fillRect(0, 0, 512, 320);
  g.fillStyle = '#c9d6df'; g.fillRect(300, 120, 160, 110); g.fillStyle = '#b4c4cf'; for (let i = 0; i < 6; i++) g.fillRect(310 + i * 25, 130, 14, 90);
  for (let i = 0; i < 9; i++) { const cx = 20 + i * 58, cy = 210 + (i % 3) * 12; g.fillStyle = ['#7fb36b', '#8dc178', '#6aa45b'][i % 3]; g.beginPath(); g.arc(cx, cy, 44, 0, 7); g.fill(); }
  g.fillStyle = '#9fcf86'; g.fillRect(0, 262, 512, 58);
  const ot = new THREE.CanvasTexture(oc); ot.colorSpace = THREE.SRGBColorSpace;
  const out = new THREE.Mesh(new THREE.PlaneGeometry(wz1 - wz0 + 1.6, y1 - y0 + 1.0), new THREE.MeshBasicMaterial({ map: ot }));
  out.position.set(x - 0.8, (y0 + y1) / 2, (wz0 + wz1) / 2); out.rotation.y = Math.PI / 2; scene.add(out);
  const fr = M.white; const fw = 0.05;
  scene.add(at(box(0.12, fw, wz1 - wz0, fr), x, y0, (wz0 + wz1) / 2), at(box(0.12, fw, wz1 - wz0, fr), x, y1, (wz0 + wz1) / 2));
  scene.add(at(box(0.12, y1 - y0, fw, fr), x, (y0 + y1) / 2, wz0), at(box(0.12, y1 - y0, fw, fr), x, (y0 + y1) / 2, wz1), at(box(0.08, y1 - y0, 0.04, fr), x, (y0 + y1) / 2, (wz0 + wz1) / 2));
  scene.add(at(box(0.22, 0.03, wz1 - wz0 + 0.1, M.offwhite), x + 0.08, y0 - 0.02, (wz0 + wz1) / 2));
  const blind = box(0.02, 0.5, wz1 - wz0, std({ color: '#f2f2ee', roughness: 1, transparent: true, opacity: 0.92 })); blind.position.set(x + 0.09, y1 - 0.25, (wz0 + wz1) / 2); scene.add(blind);
  scene.add(at(cyl(0.035, 0.035, wz1 - wz0 + 0.1, M.white), x + 0.1, y1 + 0.03, (wz0 + wz1) / 2)).children; scene.children.at(-1).rotation.x = Math.PI / 2;
}
// ceiling light panels
for (const x of [-1.3, 1.3]) { const p = box(1.2, 0.02, 0.6, new THREE.MeshBasicMaterial({ color: '#ffffff' })); p.castShadow = false; p.position.set(x, RH - 0.01, 0.2); scene.add(p); }

/* ---------- lights ---------- */
scene.add(new THREE.HemisphereLight('#ffffff', '#b9c0bb', 0.55));
const sun = new THREE.DirectionalLight('#fff3e0', 1.5); sun.position.set(-6, 4.2, -0.6); sun.target.position.set(0.5, 0, -0.4); scene.add(sun, sun.target);
sun.castShadow = true; sun.shadow.mapSize.set(1024, 1024); Object.assign(sun.shadow.camera, { left: -4, right: 4, top: 3, bottom: -3, near: 1, far: 14 }); sun.shadow.bias = -0.0008; sun.shadow.radius = 4;
for (const x of [-1.3, 1.3]) { const pl = new THREE.PointLight('#fffdf8', 3.2, 6, 1.6); pl.position.set(x, RH - 0.25, 0.2); scene.add(pl); }

/* ---------- furniture ---------- */
const MT = 0.62; // mattress top
function bed(x) {
  const g = new THREE.Group(); g.position.set(x, 0, -1.32);
  add(g, at(box(0.82, 0.08, 1.85, M.gray), 0, 0.3, 0), at(box(0.12, 0.18, 1.3, M.dark), 0, 0.17, 0));
  for (const [cx, cz] of [[-0.36, -0.82], [0.36, -0.82], [-0.36, 0.82], [0.36, 0.82]]) {
    const w = cyl(0.055, 0.055, 0.04, M.dark); w.rotation.z = Math.PI / 2; add(g, at(w, cx, 0.06, cz), at(cyl(0.015, 0.015, 0.1, M.steel), cx, 0.14, cz)); }
  add(g, at(rb(0.92, 0.12, 2.0, M.white, 0.04), 0, 0.4, 0));
  add(g, at(rb(0.88, 0.12, 1.98, M.mattress, 0.05), 0, 0.52, 0), at(rb(0.9, 0.04, 1.6, M.sheet, 0.02), 0, MT - 0.01, 0.17));
  add(g, at(rb(0.6, 0.12, 0.36, M.sheet, 0.06), 0, MT + 0.07, -0.78));
  add(g, at(rb(0.98, 0.62, 0.06, M.white, 0.03), 0, 0.68, -1.02), at(rb(0.6, 0.05, 0.07, M.offwhite, 0.02), 0, 0.88, -1.02));
  add(g, at(rb(0.98, 0.5, 0.06, M.white, 0.03), 0, 0.62, 1.02), at(rb(0.7, 0.18, 0.07, M.gray, 0.02), 0, 0.55, 1.02));
  for (const s of [-1, 1]) add(g, at(rb(0.04, 0.2, 0.8, M.white, 0.015), s * 0.47, 0.72, -0.5));
  add(g, at(rb(0.11, 0.15, 0.03, M.offwhite, 0.01), 0.22, 0.75, 1.07));
  scene.add(g); blob(1.3, 2.4, x, -1.32, 0.8); return g;
}
const bedL = bed(-1.2), bedR = bed(1.2);
// bed L sleeping sheet bump
const bedLSheet = rb(0.86, 0.12, 1.2, M.sheet, 0.05); bedLSheet.position.set(0, MT + 0.05, 0.25);
bedL.add(bedLSheet);

function cabinet(x) {
  const g = new THREE.Group(); g.position.set(x, 0, -2.17);
  add(g, at(rb(0.48, 0.78, 0.44, M.white, 0.02), 0, 0.45, 0), at(rb(0.42, 0.12, 0.02, M.gray, 0.01), 0, 0.72, 0.22), at(rb(0.42, 0.36, 0.02, M.offwhite, 0.01), 0, 0.34, 0.22));
  add(g, at(box(0.14, 0.015, 0.02, M.steel), 0, 0.72, 0.24), at(box(0.015, 0.1, 0.02, M.steel), 0.15, 0.36, 0.24));
  for (const cx of [-0.18, 0.18]) for (const cz of [-0.16, 0.16]) add(g, at(sph(0.03, M.dark), cx, 0.03, cz));
  scene.add(g); blob(0.8, 0.7, x, -2.17); return g;
}
const cabL = cabinet(-2.45), cabR = cabinet(2.45);

function ivPole(x, z) {
  const g = new THREE.Group(); g.position.set(x, 0, z);
  add(g, at(cyl(0.012, 0.012, 1.95, M.steel), 0, 1.02, 0), at(cyl(0.02, 0.02, 0.06, M.blueDrawer), 0, 1.6, 0));
  for (let i = 0; i < 5; i++) { const a = (i / 5) * Math.PI * 2; const leg = cyl(0.01, 0.01, 0.3, M.steel); leg.rotation.z = Math.PI / 2; leg.rotation.y = a;
    leg.position.set(Math.cos(a) * 0.15, 0.07, -Math.sin(a) * 0.15); g.add(leg, at(sph(0.022, M.dark), Math.cos(a) * 0.29, 0.025, -Math.sin(a) * 0.29)); }
  for (const s of [-1, 1]) { const h = new THREE.Mesh(new THREE.TorusGeometry(0.06, 0.006, 6, 16, Math.PI), M.steel); h.position.set(s * 0.06, 1.98, 0); g.add(h); }
  scene.add(g); blob(0.7, 0.7, x, z, 0.6); return g;
}
const ivL = ivPole(-1.85, -1.9);
const iv = ivPole(1.84, -1.88);
// IV bag (hidden until step)
const bag = new THREE.Group(); bag.position.set(0.11, 1.78, 0);
add(bag, at(rb(0.13, 0.22, 0.04, M.glass, 0.02), 0, 0, 0), at(rb(0.11, 0.15, 0.03, M.fluid, 0.015), 0, -0.03, 0), at(box(0.07, 0.04, 0.042, M.white), 0, 0.03, 0));
const chamber = at(cyl(0.012, 0.012, 0.07, M.glass), 0, -0.19, 0); bag.add(chamber, at(cyl(0.004, 0.004, 0.06, M.glass), 0, -0.14, 0));
const drop = at(sph(0.0045, M.fluid, 8), 0, -0.17, 0); bag.add(drop); bag.visible = false; iv.add(bag);

// headwall panels
function headwall(x) {
  const g = new THREE.Group(); g.position.set(x, 1.45, -RD / 2 + 0.05);
  add(g, at(rb(1.3, 0.2, 0.08, M.white, 0.02), 0, 0, 0), at(box(1.1, 0.025, 0.02, new THREE.MeshBasicMaterial({ color: '#fffbe9' })), 0, -0.09, 0.04));
  for (const [i, m] of [[0.12, M.green], [0.32, M.yellow], [0.5, M.green]]) add(g, at(cyl(0.025, 0.025, 0.05, m), i, 0.01, 0.07)).children.at(-1).rotation.x = Math.PI / 2;
  add(g, at(cyl(0.04, 0.035, 0.14, M.glass), 0.12, -0.17, 0.08), at(cyl(0.045, 0.04, 0.16, M.glass), 0.32, -0.18, 0.08), at(cyl(0.05, 0.05, 0.03, M.yellow), 0.32, -0.08, 0.08));
  for (const s of [-0.45, -0.3]) add(g, at(box(0.1, 0.1, 0.01, M.offwhite), s, 0.01, 0.045));
  scene.add(g);
}
headwall(-1.2); headwall(1.2);

// curtain + track
{ const track = new THREE.Group();
  const bar = (w, x, z, ry) => { const b = cyl(0.015, 0.015, w, M.steel); b.rotation.z = Math.PI / 2; b.rotation.y = ry; b.position.set(x, 2.45, z); track.add(b); };
  bar(4.6, 0, -0.35, 0); bar(2.1, 0, -1.4, Math.PI / 2); track.add(at(cyl(0.012, 0.012, 0.35, M.steel), 0, 2.63, -0.35));
  scene.add(track);
  const geo = new THREE.PlaneGeometry(0.5, 2.25, 40, 1); const p = geo.attributes.position;
  for (let i = 0; i < p.count; i++) { const u = p.getX(i); p.setZ(i, Math.sin(u * 60) * 0.035); } geo.computeVertexNormals();
  const cur = new THREE.Mesh(geo, M.curtain); cur.rotation.y = Math.PI / 2; cur.position.set(0, 1.32, -2.0); cur.castShadow = true; scene.add(cur);
  const net = new THREE.Mesh(new THREE.PlaneGeometry(0.5, 0.25), std({ color: '#ffffff', transparent: true, opacity: 0.5, side: THREE.DoubleSide })); net.rotation.y = Math.PI / 2; net.position.set(0, 2.32, -2.0); scene.add(net);
}

// sink on right wall
const sink = new THREE.Group(); sink.position.set(RW / 2 - 0.02, 0, -0.05); sink.rotation.y = -Math.PI / 2;
{ const basin = new THREE.Mesh(new THREE.SphereGeometry(0.26, 24, 12, 0, Math.PI * 2, Math.PI / 2, Math.PI / 2), M.white); basin.scale.set(1, 0.55, 0.8); basin.position.set(0, 0.86, 0.2); basin.castShadow = true;
  const rim = rb(0.54, 0.05, 0.42, M.white, 0.02); rim.position.set(0, 0.86, 0.2);
  const inner = new THREE.Mesh(new THREE.CircleGeometry(0.2, 24), std({ color: '#e8ecee', roughness: 0.3 })); inner.rotation.x = -Math.PI / 2; inner.scale.set(1, 0.8, 1); inner.position.set(0, 0.889, 0.21);
  add(sink, basin, rim, inner, at(rb(0.24, 0.42, 0.14, M.white, 0.04), 0, 0.55, 0.07));
  add(sink, at(cyl(0.012, 0.012, 0.16, M.steel), 0, 0.97, 0.05), at(box(0.025, 0.025, 0.14, M.steel), 0, 1.05, 0.11), at(box(0.12, 0.01, 0.02, M.steel), 0.07, 1.06, 0.04));
  add(sink, at(rb(0.12, 0.2, 0.08, M.white, 0.02), -0.25, 1.25, 0.04), at(rb(0.08, 0.09, 0.05, std({ color: '#6bb7e8', transparent: true, opacity: 0.7 }), 0.01), -0.25, 1.2, 0.08));
  add(sink, at(rb(0.3, 0.34, 0.12, M.white, 0.03), 0.06, 1.4, 0.06), at(box(0.5, 0.6, 0.01, std({ color: '#dfe7ea', metalness: 0.9, roughness: 0.08 })), 0.0, 1.85, 0.01));
  scene.add(sink); }

// treatment cart
const cart = new THREE.Group(); cart.position.set(2.48, 0, 0.95); cart.rotation.y = -Math.PI / 2;
{ for (const cx of [-0.3, 0.3]) for (const cz of [-0.2, 0.2]) add(cart, at(cyl(0.012, 0.012, 0.85, M.steel), cx, 0.5, cz), at(sph(0.035, M.dark), cx, 0.04, cz));
  for (const y of [0.3, 0.88]) add(cart, at(rb(0.66, 0.025, 0.46, M.steel, 0.01), 0, y, 0));
  for (const y of [0.2, 0.75]) for (const cx of [-0.15, 0.15]) add(cart, at(rb(0.28, 0.1, 0.04, M.blueDrawer, 0.01), cx, y, 0.22));
  add(cart, at(rb(0.4, 0.03, 0.28, M.steel, 0.01), 0, 0.91, 0), at(cyl(0.03, 0.03, 0.14, std({ color: '#c9915a', transparent: true, opacity: 0.85 })), -0.13, 0.99, -0.05), at(cyl(0.012, 0.012, 0.04, M.white), -0.13, 1.08, -0.05));
  const kd = new THREE.Mesh(new THREE.TorusGeometry(0.07, 0.025, 8, 20, Math.PI * 1.3), M.steel); kd.rotation.x = -Math.PI / 2; kd.position.set(0.1, 0.94, 0.02); cart.add(kd);
  add(cart, at(rb(0.16, 0.07, 0.09, M.offwhite, 0.01), 0.1, 0.95, -0.08));
  scene.add(cart); blob(0.8, 1.0, 2.48, 0.95, 0.7); }

// waste bin + sharps
const waste = new THREE.Group(); waste.position.set(2.62, 0, 1.95);
{ add(waste, at(rb(0.38, 0.55, 0.36, M.yellow, 0.04), 0, 0.3, 0), at(rb(0.4, 0.05, 0.38, M.yellow, 0.02), 0, 0.6, 0), at(box(0.14, 0.03, 0.06, M.dark), 0, 0.04, 0.2));
  const bio = document.createElement('canvas'); bio.width = bio.height = 128; const g = bio.getContext('2d'); g.strokeStyle = '#111'; g.lineWidth = 9;
  for (let i = 0; i < 3; i++) { const a = i * 2.094 - 1.57; g.beginPath(); g.arc(64 + Math.cos(a) * 22, 64 + Math.sin(a) * 22, 22, 0, 7); g.stroke(); } g.beginPath(); g.arc(64, 64, 12, 0, 7); g.stroke();
  const bt = new THREE.CanvasTexture(bio); const bm = new THREE.Mesh(new THREE.PlaneGeometry(0.17, 0.17), new THREE.MeshBasicMaterial({ map: bt, transparent: true }));
  bm.rotation.y = -Math.PI / 2; bm.position.set(-0.191, 0.33, 0); waste.add(bm);
  add(waste, at(rb(0.2, 0.22, 0.16, M.yellow, 0.02), 0.03, 0.11, -0.36), at(box(0.12, 0.03, 0.08, M.red), 0.03, 0.235, -0.36));
  scene.add(waste); blob(0.7, 0.9, 2.62, 1.85, 0.6); }

// monitor on wall arm (above right cabinet)
const ecg = document.createElement('canvas'); ecg.width = 256; ecg.height = 160; const eg = ecg.getContext('2d');
const ecgTex = new THREE.CanvasTexture(ecg); ecgTex.colorSpace = THREE.SRGBColorSpace;
{ const g = new THREE.Group(); g.position.set(2.45, 1.75, -RD / 2 + 0.05);
  add(g, at(box(0.12, 0.18, 0.04, M.gray), 0, 0, 0), at(box(0.05, 0.05, 0.3, M.gray), 0, -0.02, 0.16));
  add(g, at(rb(0.42, 0.32, 0.1, M.offwhite, 0.03), 0, 0.02, 0.36));
  const scr = new THREE.Mesh(new THREE.PlaneGeometry(0.34, 0.22), new THREE.MeshBasicMaterial({ map: ecgTex })); scr.position.set(-0.02, 0.03, 0.412); g.add(scr);
  g.rotation.y = -0.35; scene.add(g); }
let ecgX = 0, ecgT = 0;
function drawEcg(dt) {
  ecgT += dt; if (ecgT < 0.04) return; ecgT = 0;
  if (ecgX === 0) { eg.fillStyle = '#0b1418'; eg.fillRect(0, 0, 256, 160); }
  eg.fillStyle = '#0b1418'; eg.fillRect(ecgX, 0, 14, 160);
  const f = (x) => { const p = (x % 64) / 64; if (p > 0.42 && p < 0.46) return -32; if (p > 0.46 && p < 0.5) return 18; if (p > 0.6 && p < 0.72) return -6 * Math.sin((p - 0.6) / 0.12 * Math.PI); return 0; };
  eg.strokeStyle = '#3cf07a'; eg.lineWidth = 2; eg.beginPath(); eg.moveTo(ecgX, 60 + f(ecgX)); for (let i = 1; i <= 4; i++) eg.lineTo(ecgX + i, 60 + f(ecgX + i)); eg.stroke();
  eg.strokeStyle = '#4fc3f7'; eg.beginPath(); eg.moveTo(ecgX, 110 + Math.sin(ecgX / 9) * 8); eg.lineTo(ecgX + 4, 110 + Math.sin((ecgX + 4) / 9) * 8); eg.stroke();
  eg.fillStyle = '#0b1418'; eg.fillRect(196, 0, 60, 160); eg.fillStyle = '#3cf07a'; eg.font = 'bold 30px sans-serif'; eg.fillText('78', 204, 66);
  eg.fillStyle = '#4fc3f7'; eg.font = 'bold 22px sans-serif'; eg.fillText('98', 208, 118); eg.fillStyle = '#ddd'; eg.font = '12px sans-serif'; eg.fillText('HR', 204, 30); eg.fillText('SpO2', 204, 90);
  ecgX = (ecgX + 4) % 192; ecgTex.needsUpdate = true;
}

/* ---------- people ---------- */
function human(o) {
  const g = new THREE.Group();
  const skin = std({ color: o.skin, roughness: 0.6 }), top = o.top, pants = o.pants;
  const hips = at(new THREE.Group(), 0, 0.92, 0); g.add(hips);
  const torso = at(cap(0.15, 0.32, top), 0, 0.27, 0); torso.scale.set(1.05, 1, 0.72); hips.add(torso);
  hips.add(at(cap(0.14, 0.06, pants), 0, 0.03, 0)).children.at(-1).scale.set(1.08, 1, 0.75);
  const neck = at(cyl(0.045, 0.05, 0.1, skin), 0, 0.53, 0); hips.add(neck);
  const head = at(new THREE.Group(), 0, 0.68, 0); hips.add(head);
  const skull = sph(0.105, skin, 24); skull.scale.set(0.92, 1.08, 1); head.add(skull);
  const hairM = std({ color: o.hair, roughness: 0.75 });
  const hair = new THREE.Mesh(new THREE.SphereGeometry(0.112, 24, 16, 0, Math.PI * 2, 0, Math.PI * 0.56), hairM); hair.scale.set(0.95, 1.08, 1.04); hair.rotation.x = -0.35; hair.position.set(0, 0.01, -0.01); head.add(hair);
  if (o.bun) head.add(at(sph(0.05, hairM), 0, -0.02, -0.11));
  const eyeM = std({ color: '#1d1d1d', roughness: 0.3 }); for (const s of [-1, 1]) head.add(at(sph(0.011, eyeM, 8), s * 0.035, 0.01, 0.095));
  head.add(at(sph(0.014, skin, 8), 0, -0.02, 0.105));
  if (o.glasses) for (const s of [-1, 1]) { const r = new THREE.Mesh(new THREE.TorusGeometry(0.022, 0.003, 6, 16), M.dark); r.position.set(s * 0.035, 0.01, 0.103); head.add(r); }
  const arms = [];
  for (const s of [-1, 1]) {
    const sh = at(new THREE.Group(), s * 0.2, 0.45, 0); hips.add(sh);
    sh.add(at(cap(0.044, 0.16, top), 0, -0.12, 0));
    const el = at(new THREE.Group(), 0, -0.27, 0); sh.add(el);
    el.add(at(cap(0.035, 0.17, o.sleeveLong ? top : skin), 0, -0.12, 0), at(sph(0.04, skin, 12), 0, -0.27, 0));
    sh.userData.el = el; arms.push(sh);
  }
  const legs = [];
  for (const s of [-1, 1]) {
    const hp = at(new THREE.Group(), s * 0.085, 0, 0); hips.add(hp);
    hp.add(at(cap(0.065, 0.32, pants), 0, -0.22, 0));
    const kn = at(new THREE.Group(), 0, -0.44, 0); hp.add(kn);
    kn.add(at(cap(0.055, 0.32, pants), 0, -0.2, 0), at(rb(0.1, 0.07, 0.22, o.shoe, 0.03), 0, -0.43, 0.04));
    hp.userData.kn = kn; legs.push(hp);
  }
  if (o.badge) hips.add(at(box(0.05, 0.035, 0.01, M.white), 0.08, 0.36, 0.112));
  if (o.coat) { const c = cap(0.18, 0.55, o.coat); c.scale.set(1.05, 1, 0.75); hips.add(at(c, 0, 0.05, 0)); }
  g.userData = { hips, head, arms, legs, torso };
  return g;
}
const nurse = human({ skin: '#f1c9a8', hair: '#1c1612', bun: true, top: std({ color: '#86b4dd', roughness: 0.8 }), pants: std({ color: '#7eabd6', roughness: 0.8 }), shoe: M.white, badge: true });
nurse.position.set(0.15, 0, 0.9); nurse.rotation.y = Math.PI * 0.85; scene.add(nurse);
const nurseBlob = blob(0.55, 0.55, 0.15, 0.9, 0.8);

const gownMat = std({ map: tex('stripe', 2, 2), roughness: 0.85 });
const patient = human({ skin: '#e7b996', hair: '#b9b9b6', top: gownMat, pants: gownMat, shoe: std({ color: '#888' }), sleeveLong: true });
patient.rotation.x = -Math.PI / 2; patient.position.set(1.2, MT + 0.1, -0.42); scene.add(patient);
patient.userData.head.rotation.x = 0.25;
patient.userData.legs.forEach((l) => (l.userData.kn.children[1].visible = false));
const pArm = patient.userData.arms[1]; pArm.rotation.set(0.14, 0, 0.4); // left arm toward nurse
patient.userData.arms[0].rotation.z = -0.12;
const forearm = pArm.userData.el;
const wrist = new THREE.Mesh(new THREE.TorusGeometry(0.046, 0.009, 8, 20), M.white); wrist.rotation.x = Math.PI / 2; wrist.position.y = -0.22; forearm.add(wrist);
// blanket over legs
const blanket = [at(rb(0.8, 0.16, 0.76, M.sheet, 0.06), -0.04, MT + 0.13, 0.59), at(rb(0.82, 0.17, 0.12, std({ color: '#dfe9f3', roughness: 0.85 }), 0.06), -0.04, MT + 0.135, 0.22)];
bedR.add(...blanket);
// nurse-side rail lowered for the procedure
bedR.children.filter((c) => Math.abs(c.position.x - 0.47) < 0.001 && Math.abs(c.position.y - 0.72) < 0.001).forEach((c) => (c.position.y = 0.48));

// procedure props on patient arm
const tourniquet = new THREE.Mesh(new THREE.TorusGeometry(0.05, 0.011, 8, 22), std({ color: '#4ea3e6', roughness: 0.6 })); tourniquet.rotation.x = Math.PI / 2; tourniquet.position.y = -0.2; tourniquet.visible = false; pArm.add(tourniquet);
const iodine = new THREE.Mesh(new THREE.CylinderGeometry(0.047, 0.047, 0.09, 20, 1, true), std({ color: '#b5651d', transparent: true, opacity: 0.45, depthWrite: false })); iodine.position.y = -0.06; iodine.visible = false; forearm.add(iodine);
const cannula = new THREE.Group(); cannula.position.set(0, -0.08, 0.04); cannula.visible = false; forearm.add(cannula);
add(cannula, at(box(0.035, 0.002, 0.05, std({ color: '#ffffff', transparent: true, opacity: 0.6 })), 0, 0, 0.004), at(rb(0.03, 0.014, 0.012, std({ color: '#f39ac0' }), 0.004), 0, 0, 0.012), at(cyl(0.006, 0.006, 0.05, M.glass), 0, 0.03, 0.012));
const tubeAnchor = at(new THREE.Object3D(), 0, -0.05, 0.02); forearm.add(tubeAnchor);
let ivTube = null;
function makeTube() {
  scene.updateMatrixWorld(true);
  const a = new THREE.Vector3(); chamber.getWorldPosition(a); a.y -= 0.05;
  const b = new THREE.Vector3(); tubeAnchor.getWorldPosition(b);
  const mid = a.clone().lerp(b, 0.5); mid.y = Math.max(b.y, 0.55); mid.x += 0.25;
  const curve = new THREE.CatmullRomCurve3([a, new THREE.Vector3(a.x + 0.05, a.y - 0.4, a.z + 0.1), mid, b]);
  ivTube = new THREE.Mesh(new THREE.TubeGeometry(curve, 48, 0.004, 6), std({ color: '#ffffff', transparent: true, opacity: 0.7 })); scene.add(ivTube);
}

// running tap water, shown while the nurse washes
const water = new THREE.Mesh(new THREE.CylinderGeometry(0.007, 0.012, 0.17, 10, 1, true), new THREE.MeshStandardMaterial({ color: '#d8efff', transparent: true, opacity: 0.55, roughness: 0.05 }));
water.position.set(2.79, 0.94, -0.05); water.visible = false; scene.add(water);

/* ---------- interactables & hotspots ---------- */
const hitTargets = { sink, wristband: wrist, cart, bag: iv, arm: pArm, waste };
for (const [k, o] of Object.entries(hitTargets)) o.traverse((n) => { if (!n.userData.hit) n.userData.hit = k; });
const pickables = Object.values(hitTargets);
// enlarge arm & wristband hit areas with invisible proxies
const proxyM = new THREE.MeshBasicMaterial({ visible: false });
const armProxy = at(new THREE.Mesh(new THREE.CylinderGeometry(0.09, 0.09, 0.42, 8), proxyM), 0, -0.2, 0); armProxy.userData.hit = 'arm'; pArm.add(armProxy);
const wristProxy = at(new THREE.Mesh(new THREE.SphereGeometry(0.09, 8, 8), proxyM), 0, -0.22, 0); wristProxy.userData.hit = 'wristband'; forearm.add(wristProxy);
const bagProxy = at(new THREE.Mesh(new THREE.BoxGeometry(0.3, 0.5, 0.3), proxyM), 0.11, 1.75, 0); bagProxy.userData.hit = 'bag'; iv.add(bagProxy);
pickables.push(armProxy, wristProxy, bagProxy);

const ringTex = (() => { const c = document.createElement('canvas'); c.width = c.height = 128; const g = c.getContext('2d');
  g.strokeStyle = '#ffffff'; g.lineWidth = 10; g.beginPath(); g.arc(64, 64, 48, 0, 7); g.stroke(); g.fillStyle = '#1f7ae0'; g.beginPath(); g.arc(64, 64, 22, 0, 7); g.fill();
  g.strokeStyle = '#1f7ae0'; g.lineWidth = 5; g.beginPath(); g.arc(64, 64, 58, 0, 7); g.stroke(); return new THREE.CanvasTexture(c); })();
const hotspot = new THREE.Sprite(new THREE.SpriteMaterial({ map: ringTex, depthTest: false, transparent: true })); hotspot.renderOrder = 10; scene.add(hotspot);
function worldOf(o, dy = 0) { scene.updateMatrixWorld(true); const v = new THREE.Vector3(); o.getWorldPosition(v); v.y += dy; return v; }

/* ---------- procedure (示例流程) ---------- */
const BED_SIDE = { p: [1.98, -1.05], face: -Math.PI / 2 };
const STEPS = [
  { id: 'sink', title: '手卫生', ask: '点击洗手池，执行七步洗手法', tip: '揉搓双手不少于 15 秒，覆盖手心、手背、指缝、指背、拇指、指尖和手腕。', stand: { p: [2.47, -0.05], face: Math.PI / 2 }, anim: 'wash', dur: 2.6, hs: () => worldOf(sink).add(new THREE.Vector3(-0.2, 1.0, 0)), cam: [[1.2, 1.7, 1.2], [2.6, 1.0, -0.05]] },
  { id: 'wristband', title: '核对患者身份', ask: '点击患者手腕上的腕带进行核对', tip: '至少使用两种身份识别方式（如姓名 + 住院号），并与医嘱、输液卡逐项核对。', stand: BED_SIDE, anim: 'work', dur: 1.6, hs: () => worldOf(wrist, 0.08), cam: [[1.45, 1.6, 0.2], [1.58, 0.7, -1.3]] },
  { id: 'cart', title: '准备用物', ask: '点击治疗车，检查药液与用物', tip: '检查药液名称、浓度、剂量和有效期，对光检查有无浑浊、沉淀或絮状物；检查输液器和留置针包装是否完好。', stand: { p: [1.9, 0.95], face: Math.PI / 2 }, anim: 'work', dur: 1.8, hs: () => worldOf(cart, 1.15), cam: [[1.0, 1.7, 2.3], [2.4, 0.9, 0.9]] },
  { id: 'bag', title: '挂瓶排气', ask: '点击输液架，挂上输液袋并排气', tip: '将输液袋挂于输液架上，倒置茂菲氏滴管，使液面达到滴管的 1/2～2/3，再排尽输液管内空气。', stand: { p: [2.0, -1.62], face: -Math.PI * 0.8 }, anim: 'reach', dur: 1.6, hs: () => worldOf(iv).add(new THREE.Vector3(0.1, 1.8, 0)), cam: [[1.1, 1.55, -0.1], [1.8, 1.4, -1.8]], after: () => { bag.visible = true; } },
  { id: 'arm', title: '扎止血带', ask: '点击患者手臂，在穿刺点上方扎止血带', tip: '止血带扎在穿刺点上方 6～8 cm 处，嘱患者握拳，使静脉充盈。', stand: BED_SIDE, anim: 'work', dur: 1.6, hs: () => worldOf(pArm).add(new THREE.Vector3(0.08, 0.12, 0.25)), cam: [[1.5, 1.45, -0.15], [1.6, 0.7, -1.45]], after: () => { tourniquet.visible = true; } },
  { id: 'arm', title: '皮肤消毒', ask: '再次点击手臂，消毒穿刺部位', tip: '以穿刺点为中心由内向外螺旋式消毒，直径不小于 8 cm，消毒两遍，待自然干燥。', stand: BED_SIDE, anim: 'work', dur: 1.8, hs: () => worldOf(forearm).add(new THREE.Vector3(0.05, 0.12, 0.1)), cam: [[1.5, 1.35, -0.3], [1.62, 0.7, -1.3]], after: () => { iodine.visible = true; } },
  { id: 'arm', title: '静脉穿刺与固定', ask: '点击手臂，进行穿刺并固定留置针', tip: '进针角度 15°～30°，见回血后降低角度再进少许；松止血带、嘱患者松拳、打开调节器，用透明敷贴固定。', stand: BED_SIDE, anim: 'work', dur: 2.0, hs: () => worldOf(forearm).add(new THREE.Vector3(0.05, 0.12, 0.1)), cam: [[1.5, 1.35, -0.3], [1.62, 0.7, -1.3]], after: () => { tourniquet.visible = false; cannula.visible = true; iodine.material.opacity = 0.25; makeTube(); } },
  { id: 'bag', title: '调节滴速', ask: '点击输液架，调节输液滴速', tip: '根据医嘱、年龄、病情和药物性质调节，成人一般 40～60 滴/分；调节后观察 10～15 分钟。', stand: { p: [2.0, -1.62], face: -Math.PI * 0.8 }, anim: 'reach', dur: 1.6, hs: () => worldOf(chamber, 0.05), cam: [[1.15, 1.5, -0.3], [1.8, 1.4, -1.8]], after: () => { dripping = true; } },
  { id: 'waste', title: '用物处理', ask: '点击医疗废物桶，分类处理用物', tip: '针头等锐器放入锐器盒，沾染血液的棉签放入黄色医疗废物桶；处理后再次洗手并记录。', stand: { p: [2.08, 1.9], face: Math.PI / 2 }, anim: 'work', dur: 1.6, hs: () => worldOf(waste, 0.8), cam: [[0.4, 1.75, 2.2], [2.4, 0.6, 1.6]] },
];

/* ---------- state & UI ---------- */
const $ = (id) => document.getElementById(id);
let step = 0, busy = false, errors = 0, guided = true, dripping = false, t0 = performance.now(), done = false;
function renderSteps() {
  $('steps').innerHTML = STEPS.map((s, i) => `<li class="${i < step ? 'ok' : i === step ? 'now' : ''}"><span>${i + 1}</span>${s.title}</li>`).join('');
  const s = STEPS[step];
  if (done) return;
  $('stepNo').textContent = `第 ${step + 1} / ${STEPS.length} 步`;
  $('stepTitle').textContent = s.title;
  $('stepAsk').textContent = guided ? s.ask : '请判断下一步该做什么，并点击对应的物品或部位。';
  $('stepTip').textContent = guided ? s.tip : '';
  $('stepTip').hidden = !guided;
  $('score').textContent = `错误 ${errors} 次`;
}
function toast(msg, kind) { const t = $('toast'); t.textContent = msg; t.className = 'show ' + (kind || ''); clearTimeout(toast.h); toast.h = setTimeout(() => (t.className = ''), 1800); }

let camTween = null;
function flyTo(pos, tgt, d = 1.1) { camTween = { p0: camera.position.clone(), t0: controls.target.clone(), p1: new THREE.Vector3(...pos), t1: new THREE.Vector3(...tgt), k: 0, d }; }
const ease = (x) => (x < 0.5 ? 4 * x * x * x : 1 - (-2 * x + 2) ** 3 / 2);

let walk = null, action = null, nurseAnim = 'idle';
const rig = { mixer: null, play: () => {} }; // filled by models.js when a rigged nurse GLB is present
function moveNurse(stand, cb) {
  const to = new THREE.Vector3(stand.p[0], 0, stand.p[1]);
  const dist = to.distanceTo(nurse.position);
  if (dist < 0.05) { walk = { done: true }; turnTo(stand.face, cb); return; }
  walk = { from: nurse.position.clone(), to, k: 0, d: dist / 1.1, face: stand.face, cb }; rig.play('walk');
  nurse.rotation.y = Math.atan2(to.x - nurse.position.x, to.z - nurse.position.z);
}
function turnTo(face, cb) { action = { type: 'turn', from: nurse.rotation.y, to: face, k: 0, d: 0.3, cb }; }

function onPick(id) {
  if (busy || done) return;
  const s = STEPS[step];
  if (id !== s.id) {
    errors++; renderSteps();
    const right = guided ? `，提示：${s.ask}` : '';
    toast(`顺序不对${right}`, 'bad'); return;
  }
  busy = true; hotspot.visible = false;
  flyTo(...s.cam);
  moveNurse(s.stand, () => {
    nurseAnim = s.anim; rig.play(s.anim === 'wash' || s.anim === 'reach' ? s.anim : 'work');
    action = { type: 'wait', k: 0, d: s.dur, cb: () => {
      nurseAnim = 'idle'; rig.play('idle'); s.after && s.after();
      toast(`✓ ${s.title}完成`, 'good');
      step++; busy = false;
      if (step >= STEPS.length) finish(); else { renderSteps(); placeHotspot(); if (guided) flyTo(...STEPS[step].cam, 1.4); }
    } };
  });
}
function placeHotspot() { const s = STEPS[step]; hotspot.position.copy(s.hs()); hotspot.visible = guided; }
function finish() {
  done = true; renderSteps();
  const sec = Math.round((performance.now() - t0) / 1000);
  const score = Math.max(0, 100 - errors * 5);
  $('result').innerHTML = `<h2>静脉输液练习完成</h2><div class="big">${score}<small> 分</small></div><p>用时 ${Math.floor(sec / 60)} 分 ${sec % 60} 秒 · 错误 ${errors} 次（每次扣 5 分）</p><button id="again">再练一次</button>`;
  $('result').hidden = false; $('panel').hidden = true; resize();
  $('again').onclick = reset;
}
function reset() {
  step = 0; errors = 0; done = false; busy = false; dripping = false; t0 = performance.now();
  bag.visible = tourniquet.visible = iodine.visible = cannula.visible = false; iodine.material.opacity = 0.45;
  if (ivTube) { scene.remove(ivTube); ivTube.geometry.dispose(); ivTube = null; }
  nurse.position.set(0.15, 0, 0.9); nurse.rotation.y = Math.PI * 0.85; walk = action = null; nurseAnim = 'idle';
  $('result').hidden = true; $('panel').hidden = false; resize();
  flyTo([0.6, 1.75, 4.6], [0.6, 0.9, -0.6]); renderSteps(); placeHotspot();
}
$('mode').onclick = () => { guided = !guided; $('mode').textContent = guided ? '引导模式' : '考核模式'; $('mode').setAttribute('aria-pressed', String(!guided)); renderSteps(); placeHotspot(); };
$('view').onclick = () => flyTo([0.6, 1.75, 4.6], [0.6, 0.9, -0.6]);
$('restart').onclick = reset;
$('collapse').onclick = () => document.body.classList.toggle('mini');

/* ---------- picking ---------- */
const ray = new THREE.Raycaster(), ndc = new THREE.Vector2(); let down = null;
canvas.addEventListener('pointerdown', (e) => { down = [e.clientX, e.clientY]; });
canvas.addEventListener('pointerup', (e) => {
  if (!down || Math.hypot(e.clientX - down[0], e.clientY - down[1]) > 8) return;
  const r = canvas.getBoundingClientRect(); ndc.set(((e.clientX - r.left) / r.width) * 2 - 1, -((e.clientY - r.top) / r.height) * 2 + 1);
  ray.setFromCamera(ndc, camera);
  const ids = ray.intersectObjects(pickables, true).map((h) => h.object.userData.hit).filter(Boolean);
  if (!ids.length) return;
  const want = !done && STEPS[step] && STEPS[step].id;
  onPick(ids.includes(want) ? want : ids[0]);
});
canvas.addEventListener('pointermove', (e) => {
  if (isMobile) return; const r = canvas.getBoundingClientRect(); ndc.set(((e.clientX - r.left) / r.width) * 2 - 1, -((e.clientY - r.top) / r.height) * 2 + 1);
  ray.setFromCamera(ndc, camera); canvas.style.cursor = ray.intersectObjects(pickables, true).some((h) => h.object.userData.hit) ? 'pointer' : 'grab';
});

/* ---------- loop ---------- */
function resize() { const w = canvas.clientWidth, h = canvas.clientHeight; renderer.setSize(w, h, false); camera.aspect = w / h; camera.fov = w < h ? 68 : 55;
  const panel = document.getElementById('panel'); const side = w > 760 && h > 520 ? 352 : (h <= 520 && w > h ? 310 : 0);
  if (side && !panel.hidden) camera.setViewOffset(w + side, h, 0, 0, w, h); else camera.clearViewOffset();
  camera.aspect = side && !panel.hidden ? (w + side) / h : w / h; camera.updateProjectionMatrix(); }
new ResizeObserver(resize).observe(canvas); resize();
const clock = new THREE.Clock(); let time = 0;
function animateHuman(h, mode, t, moving) {
  const { arms, legs, hips, torso } = h.userData;
  const sw = moving ? Math.sin(t * 8) * 0.5 : 0;
  legs[0].rotation.x = sw; legs[1].rotation.x = -sw; legs[0].userData.kn.rotation.x = Math.max(0, -sw) * 0.8; legs[1].userData.kn.rotation.x = Math.max(0, sw) * 0.8;
  hips.position.y = 0.92 + (moving ? Math.abs(Math.cos(t * 8)) * 0.02 : Math.sin(t * 2) * 0.004);
  let a0 = -sw * 0.6, a1 = sw * 0.6, e0 = -0.15, e1 = -0.15, z0 = 0, z1 = 0;
  if (mode === 'wash') { a0 = a1 = -0.75; e0 = e1 = -0.9; z0 = 0.35 + Math.sin(t * 14) * 0.12; z1 = -0.35 - Math.sin(t * 14) * 0.12; }
  if (mode === 'work') { a0 = -0.9 + Math.sin(t * 3) * 0.08; a1 = -0.7; e0 = -0.6; e1 = -0.8; z0 = 0.15; z1 = -0.15; }
  if (mode === 'reach') { a0 = -2.4 + Math.sin(t * 3) * 0.06; e0 = -0.3; a1 = -0.4; e1 = -0.6; }
  torso.rotation.x = mode === 'work' ? 0.12 : 0;
  arms[0].rotation.x += (a0 - arms[0].rotation.x) * 0.2; arms[1].rotation.x += (a1 - arms[1].rotation.x) * 0.2;
  arms[0].rotation.z += (z0 - 0.06 - arms[0].rotation.z) * 0.2; arms[1].rotation.z += (z1 + 0.06 - arms[1].rotation.z) * 0.2;
  arms[0].userData.el.rotation.x += (e0 - arms[0].userData.el.rotation.x) * 0.2; arms[1].userData.el.rotation.x += (e1 - arms[1].userData.el.rotation.x) * 0.2;
}
function loop() {
  const dt = Math.min(clock.getDelta(), 0.05); time += dt;
  if (camTween) { camTween.k = Math.min(1, camTween.k + dt / camTween.d); const e = ease(camTween.k);
    camera.position.lerpVectors(camTween.p0, camTween.p1, e); controls.target.lerpVectors(camTween.t0, camTween.t1, e); if (camTween.k >= 1) camTween = null; }
  let moving = false;
  if (walk && !walk.done) { walk.k = Math.min(1, walk.k + dt / walk.d); nurse.position.lerpVectors(walk.from, walk.to, walk.k); moving = true;
    if (walk.k >= 1) { const w = walk; walk.done = true; turnTo(w.face, w.cb); } }
  if (action) { action.k = Math.min(1, action.k + dt / action.d);
    if (action.type === 'turn') { let d = action.to - action.from; d = Math.atan2(Math.sin(d), Math.cos(d)); nurse.rotation.y = action.from + d * ease(action.k); }
    if (action.k >= 1) { const cb = action.cb; action = null; cb && cb(); } }
  nurseBlob.position.set(nurse.position.x, 0.005, nurse.position.z);
  water.visible = nurseAnim === 'wash'; if (water.visible) water.scale.x = water.scale.z = 1 + Math.sin(time * 40) * 0.08;
  animateHuman(nurse, nurseAnim, time, moving); if (rig.mixer) rig.mixer.update(dt);
  patient.userData.torso.scale.z = 0.72 + Math.sin(time * 1.6) * 0.012;
  if (hotspot.visible) { const s = 0.16 + Math.sin(time * 4) * 0.025; hotspot.scale.set(s, s, s); }
  if (dripping) { const p = (time * 0.9) % 1; drop.position.y = -0.165 - p * 0.04; drop.visible = true; } else drop.visible = false;
  drawEcg(dt);
  controls.update();
  controls.target.x = THREE.MathUtils.clamp(controls.target.x, -2.8, 2.8); controls.target.z = THREE.MathUtils.clamp(controls.target.z, -2.4, 2.4); controls.target.y = THREE.MathUtils.clamp(controls.target.y, 0.2, 2.2);
  renderer.render(scene, camera);
  requestAnimationFrame(loop);
}
// Re-seat the IV props on a loaded patient model's left arm (values come from models/manifest.json).
function fitPatientArm(a) {
  const hipsY = patient.userData.hips.position.y;
  pArm.position.set(a.shoulder[0], a.shoulder[1] - hipsY, a.shoulder[2]);
  if (a.dir) { pArm.rotation.set(0, 0, 0); pArm.quaternion.setFromUnitVectors(new THREE.Vector3(0, -1, 0), new THREE.Vector3(...a.dir).normalize()); }
  const reach = a.upper + a.fore + 0.17; // shoulder to fingertips: make the whole arm clickable
  armProxy.scale.set(1.15, reach / 0.42, 1.15); armProxy.position.y = -reach / 2;
  wristProxy.position.y = -a.fore * 0.9;
  forearm.position.y = -a.upper;
  tourniquet.position.y = -a.upper * 0.72;
  wrist.position.y = -a.fore * 0.9;
  iodine.position.y = -a.fore * 0.3; cannula.position.y = -a.fore * 0.35; tubeAnchor.position.y = -a.fore * 0.3;
  const r = a.radius || 0.045;
  tourniquet.scale.setScalar(r / 0.05); wrist.scale.setScalar(r / 0.046);
  iodine.scale.set(r / 0.047, 1, r / 0.047); cannula.position.z = r * 0.9;
}
const slots = {
  bed: [{ group: bedL }, { group: bedR, keep: blanket }],
  cabinet: [{ group: cabL }, { group: cabR }],
  ivPole: [{ group: ivL }, { group: iv, keep: [bag, bagProxy] }],
  cart: [{ group: cart }], sink: [{ group: sink }], waste: [{ group: waste }],
  nurse: [{ group: nurse, rig }],
  patient: [{ group: patient, keep: [tourniquet, iodine, cannula, wrist], onLoad: (e) => e.arm && fitPatientArm(e.arm) }],
};
loadModels({ renderer, slots, onDone: (n) => { if (n) toast(`已载入 ${n} 个 GLB 模型`, 'good'); } });
renderSteps(); placeHotspot(); loop();
if (isMobile) document.body.classList.add('mini');
// test hook used by automated screenshots
window.__ward = { nurse, screenOf: (name) => { const o = { wrist: wristProxy, arm: armProxy }[name]; const v = o.getWorldPosition(new THREE.Vector3()).project(camera); const r = canvas.getBoundingClientRect(); return [(v.x + 1) / 2 * r.width + r.left, (1 - v.y) / 2 * r.height + r.top]; }, show: () => { bag.visible = tourniquet.visible = iodine.visible = cannula.visible = true; makeTube(); }, pick: (id) => onPick(id), fly: flyTo, get step() { return step; }, get busy() { return busy; } };
$('loading').remove();
