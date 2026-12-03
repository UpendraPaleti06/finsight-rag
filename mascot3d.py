# mascot3d.py - the 3D bull and bear, drawn with Three.js (a free 3D library that runs in the web browser).
# When a company opens, the screen dims, and a 3D animal runs along a glowing 3D "stock chart" tube:
#   price up over the month   -> a bronze bull charges from the bottom-left corner up to the top-right
#   price down over the month -> a brown bear tumbles from the top-left corner down to the bottom-right
# Then everything fades away and the page appears. A sound plays with it (if switched on).
# Screen readers announce the result in words. People who turn off motion in their device settings see only the words.
import json

from mascot import zigzag

THREE_URL = "https://cdn.jsdelivr.net/npm/three@0.160.0/build/three.module.js"

SCRIPT = r"""
<script>
/* __UID__ */
(async () => {
  const KIND = __KIND__, LABEL = __LABEL__, SOUND = __SOUND__, POINTS = __POINTS__;
  const BULL = KIND === "bull", COLOR = BULL ? 0x19d14a : 0xff3b3b, CSS = BULL ? "#19d14a" : "#ff3b3b";

  // ---------- The stage: a dark layer over the page, with the words for screen readers ----------
  document.getElementById("finsight-3d")?.remove();
  const stage = document.createElement("div");
  stage.id = "finsight-3d";
  stage.setAttribute("role", "status");
  stage.setAttribute("aria-live", "polite");
  stage.style.cssText = "position:fixed;inset:0;z-index:999999;pointer-events:none;transition:opacity .7s ease;" +
    "background:radial-gradient(circle at 50% 55%, " + (BULL ? "rgba(10,90,30,.55)" : "rgba(110,15,15,.55)") +
    ", rgba(0,0,0,.92) 75%)";
  const label = document.createElement("div");
  label.textContent = (BULL ? "🐂 " : "🐻 ") + LABEL;
  label.style.cssText = "position:absolute;left:50%;top:9%;transform:translateX(-50%);font:800 2.1rem system-ui;" +
    "color:#fff;background:rgba(0,0,0,.8);padding:.45rem 1.4rem;border-radius:999px;border:2px solid " + CSS +
    ";white-space:nowrap;box-shadow:0 0 30px " + CSS + "55";
  stage.appendChild(label);
  document.body.appendChild(stage);
  const finish = (ms) => setTimeout(() => { stage.style.opacity = 0; setTimeout(() => stage.remove(), 800); }, ms);

  // ---------- Sound: play now; if the browser blocks it, play on the next key press or click ----------
  if (SOUND) {
    const audio = new Audio(SOUND);
    audio.play().catch(() => {
      const once = () => { audio.play().catch(() => {}); removeEventListener("pointerdown", once, true);
                           removeEventListener("keydown", once, true); };
      addEventListener("pointerdown", once, true);
      addEventListener("keydown", once, true);
    });
  }

  if (matchMedia("(prefers-reduced-motion: reduce)").matches) { finish(2500); return; }
  let THREE;
  try { THREE = await import("__THREE_URL__"); } catch (e) { finish(2500); return; }

  // ---------- 3D scene: camera, lights, shadows ----------
  const W = innerWidth, H = innerHeight;
  const renderer = new THREE.WebGLRenderer({ antialias: true, alpha: true });
  renderer.setPixelRatio(Math.min(devicePixelRatio, 1.25));   // lighter work, smoother on older Macs
  renderer.setSize(W, H);
  renderer.shadowMap.enabled = true;
  renderer.domElement.style.cssText = "position:absolute;inset:0";
  stage.prepend(renderer.domElement);
  const scene = new THREE.Scene();
  const camera = new THREE.PerspectiveCamera(45, W / H, 0.1, 100);
  camera.position.set(0, 1.2, 12);
  scene.add(new THREE.HemisphereLight(0xffffff, 0x303030, 1.4));
  const sun = new THREE.DirectionalLight(0xffffff, 2.6);
  sun.position.set(4, 9, 7);
  sun.castShadow = true;
  sun.shadow.mapSize.set(1024, 1024);
  scene.add(sun);
  const glowLight = new THREE.PointLight(COLOR, 40, 40);
  glowLight.position.set(-3, 2, 5);
  scene.add(glowLight);

  // ---------- The glowing 3D chart tube, through the zigzag points ----------
  const viewH = 2 * Math.tan(THREE.MathUtils.degToRad(22.5)) * 12, viewW = viewH * W / H;
  const points = POINTS.map(([x, y], i) =>
    new THREE.Vector3((x / 100 - 0.5) * viewW * 0.86, (0.5 - y / 100) * viewH * 0.7 - 0.4, Math.sin(i * 0.8) * 1.3));
  const curve = new THREE.CatmullRomCurve3(points, false, "centripetal");   // smooth curves, no sharp corners
  const tube = new THREE.TubeGeometry(curve, 500, 0.045, 12, false);   // a thin line
  scene.add(new THREE.Mesh(tube, new THREE.MeshStandardMaterial({ color: COLOR, emissive: COLOR,
    emissiveIntensity: 0.9, roughness: 0.4, transparent: true, opacity: 0.9 })));
  const tubeTotal = tube.index.count;
  tube.setDrawRange(0, 0);
  const floor = new THREE.Mesh(new THREE.PlaneGeometry(80, 80), new THREE.ShadowMaterial({ opacity: 0.4 }));
  floor.rotation.x = -Math.PI / 2;
  floor.position.y = -viewH * 0.45;
  floor.receiveShadow = true;
  scene.add(floor);

  // ---------- The animals, built from 3D shapes (each faces +x) ----------
  const part = (geo, mat, x, y, z, sx = 1, sy = 1, sz = 1) => {
    const m = new THREE.Mesh(geo, mat);
    m.position.set(x, y, z); m.scale.set(sx, sy, sz); m.castShadow = true; return m;
  };
  const ball = new THREE.SphereGeometry(1, 32, 20);
  function legs(body, mat, radius, length, spots) {
    return spots.map(([x, z], k) => {
      const hip = new THREE.Group();
      hip.position.set(x, -0.35, z);
      hip.add(part(new THREE.CylinderGeometry(radius, radius * 0.8, length, 14), mat, 0, -length / 2, 0));
      body.add(hip);
      return { hip, phase: k % 3 === 0 ? 0 : Math.PI };
    });
  }
  function makeBull() {
    const g = new THREE.Group();
    const bronze = new THREE.MeshStandardMaterial({ color: 0x3b2618, metalness: 0.05, roughness: 0.88 });   // dark, rough hide
    const dark = new THREE.MeshStandardMaterial({ color: 0x140c07, roughness: 0.7 });
    const ivory = new THREE.MeshStandardMaterial({ color: 0xd9c9a3, roughness: 0.6 });
    g.add(part(ball, bronze, 0, 0, 0, 1.6, 0.85, 0.75));               // body
    g.add(part(ball, bronze, 0.75, 0.48, 0, 0.95, 0.72, 0.8));        // big shoulder hump
    g.add(part(ball, bronze, 1.15, 0.05, 0, 0.7, 0.65, 0.7));         // thick neck and chest
    g.add(part(ball, bronze, -1.0, 0.15, 0, 0.75, 0.7, 0.72));        // strong hindquarters
    g.add(part(ball, bronze, 1.6, -0.02, 0, 0.55, 0.48, 0.44));       // head, lowered to charge
    g.add(part(ball, dark, 2.0, -0.24, 0, 0.3, 0.26, 0.3));           // snout
    for (const s of [1, -1]) {
      const horn = part(new THREE.ConeGeometry(0.12, 1.25, 14), ivory, 1.72, 0.45, 0.45 * s);
      horn.rotation.set(0.8 * s, 0, -0.9); g.add(horn);                // big horns, pointing forward
      g.add(part(ball, dark, 1.95, 0.12, 0.22 * s, 0.07, 0.07, 0.07)); // eyes
    }
    const tail = part(new THREE.CylinderGeometry(0.04, 0.03, 0.9, 8), bronze, -1.65, 0.1, 0);
    tail.rotation.z = 0.9; g.add(tail);
    g.add(part(ball, dark, -1.95, -0.25, 0, 0.12, 0.16, 0.12));       // tail tuft
    const l = legs(g, bronze, 0.19, 1.0, [[1.0, 0.38], [1.0, -0.38], [-1.0, 0.38], [-1.0, -0.38]]);
    l.forEach(({ hip }) => hip.add(part(new THREE.CylinderGeometry(0.17, 0.2, 0.16, 12), dark, 0, -1.02, 0)));   // hooves
    return { group: g, lift: 1.25, speed: 90, swing: 0.5, legs: l };
  }
  function makeBear() {
    const g = new THREE.Group();
    const fur = new THREE.MeshStandardMaterial({ color: 0x2e1c0f, roughness: 0.97 });   // dark, rough grizzly fur
    const tan = new THREE.MeshStandardMaterial({ color: 0x8a6a4a, roughness: 0.9 });
    const black = new THREE.MeshStandardMaterial({ color: 0x111111, roughness: 0.3 });
    g.add(part(ball, fur, 0, 0.05, 0, 1.35, 1.0, 0.92));               // heavy body
    g.add(part(ball, fur, 0.55, 0.55, 0, 0.8, 0.6, 0.75));            // grizzly shoulder hump
    g.add(part(ball, fur, 1.3, 0.55, 0, 0.62, 0.6, 0.6));             // head
    g.add(part(ball, tan, 1.82, 0.42, 0, 0.32, 0.24, 0.3));           // snout
    g.add(part(ball, black, 2.1, 0.48, 0, 0.08, 0.07, 0.09));         // nose
    for (const s of [1, -1]) {
      g.add(part(ball, fur, 1.2, 1.08, 0.36 * s, 0.2, 0.2, 0.12));    // ears
      g.add(part(ball, black, 1.75, 0.72, 0.24 * s, 0.07, 0.07, 0.07)); // eyes
    }
    const l = legs(g, fur, 0.24, 0.85, [[0.8, 0.45], [0.8, -0.45], [-0.75, 0.45], [-0.75, -0.45]]);
    return { group: g, lift: 1.15, speed: 220, swing: 0.35, legs: l };
  }
  const animal = BULL ? makeBull() : makeBear();
  const holder = new THREE.Group(), tilt = new THREE.Group();
  tilt.add(animal.group);
  holder.add(tilt);
  holder.scale.setScalar(1.05);   // medium size
  holder.rotation.y = -0.3;       // turned a little towards us, so we see it in 3D but still side-on
  scene.add(holder);

  // ---------- Sparks left behind on the trail ----------
  const SPARKS = 220, sparkPos = new Float32Array(SPARKS * 3).fill(999);
  const sparkGeo = new THREE.BufferGeometry();
  sparkGeo.setAttribute("position", new THREE.BufferAttribute(sparkPos, 3));
  scene.add(new THREE.Points(sparkGeo, new THREE.PointsMaterial({ color: COLOR, size: 0.09, transparent: true, opacity: 0.9 })));
  let next = 0;

  // ---------- Animation: 7 seconds for the bull, 8 for the bear ----------
  const DURATION = BULL ? 7000 : 8000, start = performance.now();   // slow: 7 s bull, 8 s bear
  function frame(now) {
    const t = Math.min((now - start) / DURATION, 1);
    const e = Math.min(1, Math.max(0, 0.15 * (0.5 - 0.5 * Math.cos(Math.PI * t)) + 0.85 * t));   // gentle, steady pace
    tube.setDrawRange(0, Math.floor(tubeTotal * e / 6) * 6);
    const p = curve.getPointAt(e), ahead = curve.getPointAt(Math.min(e + 0.01, 1)), back = curve.getPointAt(Math.max(e - 0.01, 0));
    holder.position.copy(p).add(new THREE.Vector3(0, animal.lift * 1.05, 0));
    tilt.rotation.z = Math.atan2(ahead.y - back.y, ahead.x - back.x) * 0.3;   // lean a little into the slope
    animal.group.position.y = Math.abs(Math.sin(now / animal.speed)) * 0.18;  // bounce while running
    animal.legs.forEach(({ hip, phase }) => { hip.rotation.z = Math.sin(now / animal.speed + phase) * animal.swing; });
    for (let k = 0; k < 3; k++, next = (next + 1) % SPARKS) {
      sparkPos.set([p.x + (Math.random() - 0.5) * 0.4, p.y + (Math.random() - 0.5) * 0.4, p.z + (Math.random() - 0.5) * 0.4], next * 3);
    }
    sparkGeo.attributes.position.needsUpdate = true;
    camera.position.x = p.x * 0.12;
    camera.lookAt(p.x * 0.08, p.y * 0.08, 0);
    renderer.render(scene, camera);
    if (now - start < DURATION + 900) requestAnimationFrame(frame);
    else renderer.dispose();
  }
  requestAnimationFrame(frame);
  finish(DURATION + 300);
})();
</script>
"""


def animation_html(kind, company, month_change_pct, seed, sound_url, uid):
    """The 3D animation as a small web-page script. sound_url can be '' for silence."""
    words = (f"Bull: {company} is up {month_change_pct:.1f}% this month" if kind == "bull"
             else f"Bear: {company} is down {abs(month_change_pct):.1f}% this month")
    replacements = {
        "__UID__": uid, "__KIND__": json.dumps(kind), "__LABEL__": json.dumps(words),
        "__SOUND__": json.dumps(sound_url), "__POINTS__": json.dumps(zigzag(kind, seed)),
        "__THREE_URL__": THREE_URL,
    }
    page = SCRIPT
    for key, value in replacements.items():
        page = page.replace(key, value)
    return page
