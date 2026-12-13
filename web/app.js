import * as THREE from "/vendor/three.module.js";
import { OrbitControls } from "/vendor/OrbitControls.js";

const JOB_STATES = ["IDLE", "ACK", "BUSY", "COMPLETE", "FAULT"];
const LED_ACTIVE_COLORS = {
  LED1: "#22c55e",
  LED2: "#3b82f6",
  LED3: "#06b6d4",
  LED4: "#f59e0b",
  LED5: "#ef4444",
};

let design = null;
let scene, camera, renderer, controls;
const raycaster = new THREE.Raycaster();
const pointer = new THREE.Vector2();

const selectable = [];       // Array of root Object3D (Mesh or Group)
const refToObj = {};         // ref -> root Object3D
const ledMeshes = {};        // LED1..LED5 -> Sphere Mesh
const wireGroups = { enip: [], mb_tcp: [], mb_rtu: [], fault: [], power: [] };
const explodeTargets = [];   // { obj, baseY, offsetY }
const labelSprites = [];     // Text label sprites

let lidGroup = null;
let lidVisible = true;
let labelsVisible = true;
let explodeFactor = 0;
let selectedObj = null;
let selectionOutline = null;
let savedEmissives = [];
let ws = null;
let prevRegs = new Array(16).fill(0);

async function init() {
  const resp = await fetch("/design.json");
  design = await resp.json();
  document.getElementById("project-code").textContent =
    `${design.project.code} — ${design.project.target_hardware}`;

  buildRegTable(design.data_mapping.registers);
  initThree();
  buildGatewayModel(design);
  buildItemChips();
  bindUI();
  connectWebSocket();
  animate();
}

function initThree() {
  const container = document.getElementById("canvas-container");
  scene = new THREE.Scene();
  scene.background = new THREE.Color(0x070b14);

  camera = new THREE.PerspectiveCamera(44, container.clientWidth / container.clientHeight, 0.1, 1000);
  camera.position.set(108, 92, 118);

  renderer = new THREE.WebGLRenderer({ antialias: true });
  renderer.setSize(container.clientWidth, container.clientHeight);
  renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
  container.appendChild(renderer.domElement);

  controls = new OrbitControls(camera, renderer.domElement);
  controls.enableDamping = true;
  controls.target.set(0, 14, 0);

  scene.add(new THREE.AmbientLight(0xffffff, 0.85));
  const dir1 = new THREE.DirectionalLight(0xffffff, 1.15);
  dir1.position.set(85, 145, 95);
  scene.add(dir1);
  const dir2 = new THREE.DirectionalLight(0x93c5fd, 0.5);
  dir2.position.set(-90, 55, -80);
  scene.add(dir2);

  scene.add(new THREE.GridHelper(220, 22, 0x1e293b, 0x0f172a));

  window.addEventListener("resize", () => {
    camera.aspect = container.clientWidth / container.clientHeight;
    camera.updateProjectionMatrix();
    renderer.setSize(container.clientWidth, container.clientHeight);
  });

  renderer.domElement.addEventListener("click", onCanvasClick);
  renderer.domElement.addEventListener("mousemove", onCanvasHover);
}

function makeBox(w, h, d, color, opts = {}) {
  const geo = new THREE.BoxGeometry(w, h, d);
  const mat = new THREE.MeshStandardMaterial({
    color,
    roughness: opts.roughness ?? 0.45,
    metalness: opts.metalness ?? 0.2,
    transparent: Boolean(opts.transparent),
    opacity: opts.opacity ?? 1.0,
    depthWrite: opts.depthWrite ?? true,
  });
  return new THREE.Mesh(geo, mat);
}

function registerSelectable(obj, meta, explodeOffsetY = 0) {
  obj.userData.meta = meta;
  obj.traverse((child) => {
    if (child.isMesh) {
      child.userData.rootSelectable = obj;
    }
  });
  selectable.push(obj);
  refToObj[meta.ref] = obj;
  explodeTargets.push({ obj, baseY: obj.position.y, offsetY: explodeOffsetY });
}

function addLabel(text, x, y, z, explodeOffsetY = 0, bg = "rgba(15,23,42,0.88)") {
  const canvas = document.createElement("canvas");
  canvas.width = 256;
  canvas.height = 64;
  const ctx = canvas.getContext("2d");
  ctx.fillStyle = bg;
  ctx.strokeStyle = "#38bdf8";
  ctx.lineWidth = 4;
  ctx.beginPath();
  ctx.roundRect(4, 8, 248, 48, 12);
  ctx.fill();
  ctx.stroke();

  ctx.fillStyle = "#f8fafc";
  ctx.font = "bold 24px Segoe UI, sans-serif";
  ctx.textAlign = "center";
  ctx.textBaseline = "middle";
  ctx.fillText(text, 128, 33);

  const tex = new THREE.CanvasTexture(canvas);
  const mat = new THREE.SpriteMaterial({ map: tex, transparent: true, depthTest: false });
  const sprite = new THREE.Sprite(mat);
  sprite.position.set(x, y, z);
  sprite.scale.set(16, 4, 1);
  sprite.renderOrder = 10;
  sprite.raycast = () => {}; // Labels never block 3D clicks
  scene.add(sprite);
  labelSprites.push(sprite);
  explodeTargets.push({ obj: sprite, baseY: y, offsetY: explodeOffsetY });
}

function buildEnclosure(enc) {
  const dim = enc.dimensions_mm; // 115 x 90 x 48
  const wallT = 2.5;
  const baseGroup = new THREE.Group();

  // DIN Rail Mounting Clip (bottom)
  const dinClip = makeBox(38, 6, 48, 0x475569, { metalness: 0.65 });
  dinClip.position.set(0, -3, 0);
  baseGroup.add(dinClip);

  // Bottom floor
  const floor = makeBox(dim.length, 3, dim.width, 0x1e293b, { roughness: 0.7 });
  floor.position.set(0, 1.5, 0);
  baseGroup.add(floor);

  // Side walls with REAL connector cutouts:
  // Back wall (-Z, z = -43.75): solid industrial wall with vent slots
  const backWall = makeBox(dim.length, 24, wallT, 0x334155, { roughness: 0.65 });
  backWall.position.set(0, 14, -dim.width / 2 + wallT / 2);
  baseGroup.add(backWall);

  // Front wall (+Z, z = +43.75): cutout for J6 USB-C / HDMI / AV (x = -40..-10)
  const frontLeft = makeBox(18, 24, wallT, 0x334155);
  frontLeft.position.set(-48.5, 14, dim.width / 2 - wallT / 2);
  baseGroup.add(frontLeft);
  const frontRight = makeBox(66, 24, wallT, 0x334155);
  frontRight.position.set(24.5, 14, dim.width / 2 - wallT / 2);
  baseGroup.add(frontRight);
  const frontTopBridge = makeBox(31, 9, wallT, 0x334155);
  frontTopBridge.position.set(-24, 21.5, dim.width / 2 - wallT / 2);
  baseGroup.add(frontTopBridge);

  // Left wall (-X, x = -56.25): cutout for J5 24V power terminal (z = -8..+8)
  const leftBack = makeBox(wallT, 24, 37, 0x334155);
  leftBack.position.set(-dim.length / 2 + wallT / 2, 14, -26.5);
  baseGroup.add(leftBack);
  const leftFront = makeBox(wallT, 24, 37, 0x334155);
  leftFront.position.set(-dim.length / 2 + wallT / 2, 14, 26.5);
  baseGroup.add(leftFront);

  // Right wall (+X, x = +56.25): openings for J2 RJ45 + USBs and J3/J4 screw terminals
  const rightMid = makeBox(wallT, 24, 14, 0x334155);
  rightMid.position.set(dim.length / 2 - wallT / 2, 14, -2);
  baseGroup.add(rightMid);
  const rightTopBar = makeBox(wallT, 4, dim.width, 0x334155);
  rightTopBar.position.set(dim.length / 2 - wallT / 2, 26, 0);
  baseGroup.add(rightTopBar);

  scene.add(baseGroup);
  registerSelectable(baseGroup, enc, -10);
  addLabel("ENC1 DIN Base", 0, 2.5, 48, -10, "rgba(30,41,59,0.9)");

  // Translucent Top Lid — NEVER blocks raycaster clicks to parts inside!
  lidGroup = new THREE.Group();
  const lid = makeBox(dim.length, 20, dim.width, 0x38bdf8, {
    transparent: true,
    opacity: 0.11,
    roughness: 0.15,
    depthWrite: false,
  });
  lid.position.set(0, 38, 0);
  const lidEdges = new THREE.LineSegments(
    new THREE.EdgesGeometry(lid.geometry),
    new THREE.LineBasicMaterial({ color: 0x38bdf8, transparent: true, opacity: 0.45 })
  );
  lid.add(lidEdges);
  lidGroup.add(lid);
  lidGroup.traverse((c) => { c.raycast = () => {}; });
  scene.add(lidGroup);
  explodeTargets.push({ obj: lidGroup, baseY: 0, offsetY: 32 });
}

function buildPi4Board(boardMeta) {
  const grp = new THREE.Group();
  grp.position.set(boardMeta.position_mm.x, boardMeta.position_mm.y, boardMeta.position_mm.z);

  // Main Pi 4 Green PCB (85 x 1.6 x 56 mm)
  const pcb = makeBox(85, 1.6, 56, 0x15803d, { roughness: 0.55 });
  grp.add(pcb);

  // Silver Wi-Fi/BT RF Shield Can
  const wifiCan = makeBox(11, 2.2, 13, 0xcbd5e1, { metalness: 0.8, roughness: 0.25 });
  wifiCan.position.set(-28, 1.9, -12);
  grp.add(wifiCan);

  // LPDDR4 SDRAM black IC next to SoC
  const ram = makeBox(10, 1.4, 14, 0x0f172a, { roughness: 0.4 });
  ram.position.set(-14, 1.5, 14);
  grp.add(ram);

  // Dual USB 3.0 (blue) & Dual USB 2.0 (black) stacks on +X edge
  const usb3 = makeBox(17, 15.5, 14, 0xd1d5db, { metalness: 0.85, roughness: 0.25 });
  usb3.position.set(34, 8.5, -1);
  const usb3Core = makeBox(1.5, 12, 11, 0x2563eb);
  usb3Core.position.set(42.2, 8.5, -1);
  grp.add(usb3, usb3Core);

  const usb2 = makeBox(17, 15.5, 14, 0xd1d5db, { metalness: 0.85, roughness: 0.25 });
  usb2.position.set(34, 8.5, -18);
  const usb2Core = makeBox(1.5, 12, 11, 0x111827);
  usb2Core.position.set(42.2, 8.5, -18);
  grp.add(usb2, usb2Core);

  // Dual micro-HDMI + 3.5mm Audio Jack on +Z edge
  for (const hx of [-21, -10]) {
    const hdmi = makeBox(6.5, 3.0, 7.5, 0x94a3b8, { metalness: 0.8 });
    hdmi.position.set(hx, 2.3, 24.5);
    grp.add(hdmi);
  }
  const avJack = makeBox(7.0, 5.5, 12.0, 0x1e293b);
  avJack.position.set(2, 3.5, 22.5);
  grp.add(avJack);

  scene.add(grp);
  registerSelectable(grp, boardMeta, 0);
  addLabel("BRD1: Pi 4B", -34, 8, 34, 0, "rgba(21,128,61,0.9)");
}

function buildHatBoard(boardMeta) {
  const grp = new THREE.Group();
  grp.position.set(boardMeta.position_mm.x, boardMeta.position_mm.y, boardMeta.position_mm.z);

  // Waveshare Blue PCB (65 x 1.6 x 56.5 mm)
  const pcb = makeBox(65, 1.6, 56.5, 0x1d4ed8, { roughness: 0.5 });
  grp.add(pcb);

  // White Isolation Barrier Silkscreen Line + Buck Inductor/Cap visual cues
  const isoLine = makeBox(1.0, 0.2, 52, 0xf8fafc);
  isoLine.position.set(5, 0.9, 0);
  grp.add(isoLine);

  const inductor = makeBox(7.0, 4.2, 7.0, 0x334155, { roughness: 0.6 });
  inductor.position.set(-18, 2.8, 12);
  grp.add(inductor);

  const cap = new THREE.Mesh(
    new THREE.CylinderGeometry(3.2, 3.2, 6.0, 16),
    new THREE.MeshStandardMaterial({ color: 0x94a3b8, metalness: 0.7, roughness: 0.3 })
  );
  cap.position.set(-25, 3.8, 16);
  grp.add(cap);

  scene.add(grp);
  registerSelectable(grp, boardMeta, 18);
  addLabel("BRD2: RS485/CAN HAT", -28, 30, 28, 18, "rgba(29,78,216,0.92)");
}

function buildConnector(c) {
  const grp = new THREE.Group();
  grp.position.set(c.position_mm.x, c.position_mm.y, c.position_mm.z);
  const exp = c.board === "BRD1" ? 0 : c.board === "BRD1/BRD2" ? 9 : 18;

  if (c.ref === "J1") {
    // 40-Pin 2x20 GPIO Header with gold pins
    const shroud = makeBox(c.size_mm.x, c.size_mm.y - 2, c.size_mm.z, 0x111827);
    grp.add(shroud);
    for (let col = 0; col < 20; col++) {
      for (let row = 0; row < 2; row++) {
        const pin = makeBox(0.65, c.size_mm.y + 2.5, 0.65, 0xfbbf24, { metalness: 0.9, roughness: 0.2 });
        pin.position.set(-24.13 + col * 2.54, 0.5, -1.27 + row * 2.54);
        grp.add(pin);
      }
    }
  } else if (c.ref === "J2") {
    // RJ45 Metal Shielded Jack + Cavity + Link LEDs
    const shell = makeBox(c.size_mm.x, c.size_mm.y, c.size_mm.z, 0xcbd5e1, { metalness: 0.85, roughness: 0.25 });
    const cavity = makeBox(1.5, 9.5, 11.5, 0x0f172a);
    cavity.position.set(c.size_mm.x / 2 - 0.5, 0, 0);
    const ledG = makeBox(1.2, 2.0, 2.0, 0x22c55e);
    ledG.position.set(c.size_mm.x / 2 - 0.3, 4.5, -5.2);
    const ledA = makeBox(1.2, 2.0, 2.0, 0xf59e0b);
    ledA.position.set(c.size_mm.x / 2 - 0.3, 4.5, 5.2);
    grp.add(shell, cavity, ledG, ledA);
  } else if (c.ref === "J3" || c.ref === "J4" || c.ref === "J5") {
    // Green Phoenix-style Screw Terminal Block with silver screws & wire openings
    const numPins = c.ref === "J3" ? 3 : 2;
    const body = makeBox(c.size_mm.x, c.size_mm.y, c.size_mm.z, 0x16a34a, { roughness: 0.4 });
    grp.add(body);
    const step = c.size_mm.z / numPins;
    for (let i = 0; i < numPins; i++) {
      const zOff = -c.size_mm.z / 2 + step * (i + 0.5);
      const screw = new THREE.Mesh(
        new THREE.CylinderGeometry(1.3, 1.3, 1.2, 12),
        new THREE.MeshStandardMaterial({ color: 0xe2e8f0, metalness: 0.85, roughness: 0.2 })
      );
      screw.position.set(0, c.size_mm.y / 2 + 0.3, zOff);
      const port = makeBox(1.5, 3.4, 2.4, 0x0f172a);
      port.position.set(c.ref === "J5" ? -c.size_mm.x / 2 : c.size_mm.x / 2, -1.0, zOff);
      grp.add(screw, port);
    }
  } else {
    // J6 USB-C Service Port
    const shell = makeBox(c.size_mm.x, c.size_mm.y, c.size_mm.z, 0x94a3b8, { metalness: 0.85 });
    const inner = makeBox(6.8, 1.6, 1.2, 0x0f172a);
    inner.position.set(0, 0, c.size_mm.z / 2 - 0.3);
    grp.add(shell, inner);
  }

  scene.add(grp);
  registerSelectable(grp, c, exp);
  addLabel(`${c.ref}`, c.position_mm.x + (c.ref === "J3" ? 12 : 0), c.position_mm.y + c.size_mm.y / 2 + (c.ref === "J1" ? 9 : 6), c.position_mm.z + (c.ref === "J1" ? -10 : 0), exp);
}

function buildGatewayModel(d) {
  buildEnclosure(d.enclosure);

  // Brass M2.5 Standoffs between Pi 4 and HAT
  for (const [sx, sz] of [[-37, -23], [21, -23], [-37, 23], [21, 23]]) {
    const post = new THREE.Mesh(
      new THREE.CylinderGeometry(1.4, 1.4, 13, 12),
      new THREE.MeshStandardMaterial({ color: 0xfbbf24, metalness: 0.7, roughness: 0.3 })
    );
    post.position.set(sx, 13.5, sz);
    scene.add(post);
    explodeTargets.push({ obj: post, baseY: post.position.y, offsetY: 9 });
  }

  for (const b of d.boards) {
    if (b.ref === "BRD1") buildPi4Board(b);
    else buildHatBoard(b);
  }

  // ICs & protection parts
  const colMap = {
    "MCU/MPU": 0xcbd5e1,
    "Ethernet PHY": 0x1e293b,
    "UART Bridge": 0x0f172a,
    "RS-485 Transceiver": 0x334155,
    "CAN Controller": 0x0f172a,
    "CAN Transceiver": 0x334155,
    "Power Supply": 0x475569,
    "Galvanic Isolation": 0x0284c7,
    "Protection": 0x9a3412,
  };
  for (const p of d.parts) {
    const mesh = makeBox(
      p.size_mm.x, p.size_mm.y, p.size_mm.z,
      colMap[p.category] ?? 0x334155,
      { metalness: p.category === "MCU/MPU" ? 0.75 : 0.25 }
    );
    mesh.position.set(p.position_mm.x, p.position_mm.y, p.position_mm.z);
    scene.add(mesh);
    const exp = p.board === "BRD1" ? 0 : 18;
    registerSelectable(mesh, p, exp);
    const labelOffsets = {
      U1: [-20, 14, -8],
      U3: [-24, 30, -16],
      U4: [6, 31, -24],
      U5: [-24, 30, 14],
      U7: [-38, 31, 4],
      U8: [-4, 34, -4],
      U9: [-4, 32, 7],
      U10: [-4, 30, -14],
    };
    if (labelOffsets[p.ref]) {
      const [lx, ly, lz] = labelOffsets[p.ref];
      addLabel(`${p.ref} ${p.mpn.split("-")[0]}`, lx, ly, lz, exp);
    }
  }

  // Connectors J1..J6
  for (const c of d.connectors) {
    buildConnector(c);
  }

  // Status LEDs (driven strictly by WebSocket events!)
  for (const l of d.leds) {
    const mat = new THREE.MeshStandardMaterial({
      color: 0x1e293b,
      emissive: 0x000000,
      emissiveIntensity: 0.0,
      roughness: 0.2,
    });
    const led = new THREE.Mesh(new THREE.SphereGeometry(1.6, 16, 16), mat);
    led.position.set(l.position_mm.x, l.position_mm.y, l.position_mm.z);
    scene.add(led);
    ledMeshes[l.ref] = led;
    registerSelectable(led, l, 18);
  }

  // Wiring paths W1..W11
  const partPos = {};
  for (const item of [...d.parts, ...d.connectors]) {
    partPos[item.ref] = new THREE.Vector3(item.position_mm.x, item.position_mm.y + 1, item.position_mm.z);
  }
  const wireDefs = [
    { net: d.wiring[0], pts: [partPos.J5, partPos.D2, partPos.U7], group: "power", color: 0x22c55e, exp: 18 },
    { net: d.wiring[1], pts: [partPos.U7, new THREE.Vector3(-22, 20, -14), partPos.J1], group: "power", color: 0x22c55e, exp: 11 },
    { net: d.wiring[2], pts: [partPos.J1, new THREE.Vector3(-18, 19, -18), partPos.U3], group: "mb_rtu", color: 0xf59e0b, exp: 14 },
    { net: d.wiring[3], pts: [new THREE.Vector3(partPos.J1.x + 8, 17, partPos.J1.z), new THREE.Vector3(-8, 21, -18), partPos.U3], group: "mb_rtu", color: 0xfbbf24, exp: 14 },
    { net: d.wiring[4], pts: [new THREE.Vector3(partPos.J1.x - 4, 17, partPos.J1.z), new THREE.Vector3(-15, 22, -16), partPos.U3], group: "mb_rtu", color: 0xd97706, exp: 14 },
    { net: d.wiring[5], pts: [partPos.U3, partPos.U8, partPos.U10, partPos.U4], group: "mb_rtu", color: 0xf59e0b, exp: 18 },
    { net: d.wiring[6], pts: [partPos.U4, partPos.D1, partPos.J3], group: "mb_rtu", color: 0xf59e0b, exp: 18 },
    { net: d.wiring[7], pts: [partPos.J1, new THREE.Vector3(-14, 19, 4), partPos.U5], group: "fault", color: 0x64748b, exp: 14 },
    { net: d.wiring[8], pts: [partPos.U5, partPos.U9, partPos.U6, partPos.J4], group: "fault", color: 0x64748b, exp: 18 },
    { net: d.wiring[9], pts: [partPos.U1, partPos.U2, partPos.J2], group: "enip", color: 0x3b82f6, exp: 0 },
    { net: d.wiring[10], pts: [partPos.J1, new THREE.Vector3(-25, 11, 10), partPos.J6], group: "mb_tcp", color: 0x06b6d4, exp: 0 },
  ];

  for (const wd of wireDefs) {
    const curve = new THREE.CatmullRomCurve3(wd.pts);
    const geo = new THREE.TubeGeometry(curve, 24, 0.55, 8, false);
    const mat = new THREE.MeshStandardMaterial({
      color: wd.color,
      emissive: 0x000000,
      emissiveIntensity: 0.0,
    });
    const mesh = new THREE.Mesh(geo, mat);
    scene.add(mesh);
    wireGroups[wd.group].push(mesh);
    registerSelectable(mesh, {
      ref: wd.net.id,
      name: `${wd.net.net} (${wd.net.id})`,
      mpn: "PCB Trace / Wire Harness",
      category: "Wiring Net",
      verified_against_vendor: true,
      purpose: `${wd.net.signal}: connects ${wd.net.from} to ${wd.net.to}.`,
      pinout: { From: wd.net.from, To: wd.net.to, Net: wd.net.net },
    }, wd.exp);
  }
}

function buildItemChips() {
  const wrap = document.getElementById("parts-chips");
  wrap.innerHTML = "";
  for (const obj of selectable) {
    const m = obj.userData.meta;
    const btn = document.createElement("button");
    btn.className = "part-chip";
    btn.dataset.ref = m.ref;
    btn.textContent = m.ref;
    btn.title = `${m.ref}: ${m.name}`;
    btn.addEventListener("click", () => selectObject(obj));
    wrap.appendChild(btn);
  }
}

function setExplode(factor) {
  explodeFactor = factor;
  for (const item of explodeTargets) {
    item.obj.position.y = item.baseY + item.offsetY * factor;
  }
  if (selectionOutline) selectionOutline.update();
}

function bindUI() {
  const slider = document.getElementById("explode-slider");
  const btnExplode = document.getElementById("btn-explode");
  slider.addEventListener("input", () => {
    const val = Number(slider.value) / 100;
    setExplode(val);
    btnExplode.textContent = `Exploded View: ${val > 0 ? "ON" : "OFF"}`;
  });

  btnExplode.addEventListener("click", () => {
    const next = explodeFactor > 0.1 ? 0 : 1;
    slider.value = String(next * 100);
    setExplode(next);
    btnExplode.textContent = `Exploded View: ${next > 0 ? "ON" : "OFF"}`;
  });

  const btnLid = document.getElementById("btn-lid");
  btnLid.addEventListener("click", () => {
    lidVisible = !lidVisible;
    if (lidGroup) lidGroup.visible = lidVisible;
    btnLid.textContent = lidVisible ? "Hide Lid" : "Show Lid";
  });

  const btnLabels = document.getElementById("btn-labels");
  btnLabels.addEventListener("click", () => {
    labelsVisible = !labelsVisible;
    for (const s of labelSprites) s.visible = labelsVisible;
    btnLabels.textContent = `Labels: ${labelsVisible ? "ON" : "OFF"}`;
  });

  document.getElementById("btn-reset-cam").addEventListener("click", () => {
    camera.position.set(108, 92, 118);
    controls.target.set(0, 14, 0);
  });

  document.getElementById("setup-select").addEventListener("change", (e) => {
    sendAction({ action: "switch_setup", mode: e.target.value });
  });
  document.getElementById("btn-send-job").addEventListener("click", () => {
    sendAction({
      action: "send_job",
      job_id: Number(document.getElementById("in-job-id").value),
      job_op: Number(document.getElementById("in-job-op").value),
      speed: Number(document.getElementById("in-speed").value),
      x: Number(document.getElementById("in-x").value),
    });
  });
  document.getElementById("btn-drop-link").addEventListener("click", () => sendAction({ action: "drop_link" }));
  document.getElementById("btn-recover-link").addEventListener("click", () => sendAction({ action: "recover_link" }));
  document.getElementById("btn-restart-gw").addEventListener("click", () => sendAction({ action: "restart_gateway" }));
}

function sendAction(payload) {
  if (ws && ws.readyState === WebSocket.OPEN) {
    ws.send(JSON.stringify(payload));
  }
}

function connectWebSocket() {
  const wsPort = design.config.simulation.websocket_port;
  ws = new WebSocket(`ws://127.0.0.1:${wsPort}`);
  const dot = document.getElementById("ws-dot");
  const txt = document.getElementById("ws-text");

  ws.onopen = () => {
    dot.className = "dot online";
    txt.textContent = `WS Connected (:${wsPort})`;
  };
  ws.onclose = () => {
    dot.className = "dot offline";
    txt.textContent = "WS Disconnected";
    clearLiveIndicators();
    setTimeout(connectWebSocket, 1500);
  };
  ws.onmessage = (ev) => {
    const msg = JSON.parse(ev.data);
    if (msg.type === "snapshot") applySnapshot(msg);
    else if (msg.type === "gateway_event") appendEvent(msg.event);
  };
}

function clearLiveIndicators() {
  for (const [ref, mesh] of Object.entries(ledMeshes)) {
    mesh.material.color.set(0x1e293b);
    mesh.material.emissive.set(0x000000);
    mesh.material.emissiveIntensity = 0;
    const uiLed = document.getElementById(`ui-${ref}`);
    if (uiLed) uiLed.style.background = "#334155";
  }
}

function applySnapshot(snap) {
  const setupSel = document.getElementById("setup-select");
  if (setupSel.value !== snap.mode) setupSel.value = snap.mode;

  for (const [ref, on] of Object.entries(snap.leds)) {
    const colorHex = LED_ACTIVE_COLORS[ref] || "#ffffff";
    const mesh = ledMeshes[ref];
    if (mesh) {
      mesh.material.color.set(on ? colorHex : "#1e293b");
      mesh.material.emissive.set(on ? colorHex : "#000000");
      mesh.material.emissiveIntensity = on ? 1.5 : 0.0;
    }
    const uiLed = document.getElementById(`ui-${ref}`);
    if (uiLed) {
      uiLed.style.background = on ? colorHex : "#334155";
      uiLed.style.boxShadow = on ? `0 0 8px ${colorHex}` : "none";
    }
  }

  const faultOn = Boolean(snap.leds.LED5);
  for (const m of wireGroups.enip) {
    m.material.emissive.set(faultOn ? 0xef4444 : snap.pulse.enip ? 0x3b82f6 : 0x000000);
    m.material.emissiveIntensity = faultOn || snap.pulse.enip ? 1.1 : 0.0;
  }
  for (const m of wireGroups.mb_tcp) {
    m.material.emissive.set(faultOn ? 0xef4444 : snap.pulse.mb_tcp ? 0x06b6d4 : 0x000000);
    m.material.emissiveIntensity = faultOn || snap.pulse.mb_tcp ? 1.1 : 0.0;
  }
  for (const m of wireGroups.mb_rtu) {
    m.material.emissive.set(faultOn ? 0xef4444 : snap.pulse.mb_rtu ? 0xf59e0b : 0x000000);
    m.material.emissiveIntensity = faultOn || snap.pulse.mb_rtu ? 1.1 : 0.0;
  }

  const tbody = document.querySelector("#reg-table tbody");
  snap.registers.forEach((val, idx) => {
    const cell = tbody.rows[idx]?.cells[2];
    if (!cell) return;
    let display = String(val);
    if (idx === 10) display = `${val} (${JOB_STATES[val] ?? "?"})`;
    cell.textContent = display;
    cell.className = val !== prevRegs[idx] ? "val-changed" : "";
  });
  prevRegs = [...snap.registers];

  const lat = snap.latency;
  document.getElementById("latency-box").textContent =
    `Jobs: ${lat.count} | min ${lat.min_ms} ms | avg ${lat.avg_ms} ms | max ${lat.max_ms} ms`;
}

function appendEvent(ev) {
  const box = document.getElementById("event-log");
  const line = document.createElement("div");
  const isErr = ["link_loss", "stale_state_changed", "user_dropped_link", "modbus_io_error"].includes(ev.event);
  line.className = `event-line ${isErr ? "err" : "ok"}`;
  const summary = Object.entries(ev)
    .filter(([k]) => !["ts", "mono", "event"].includes(k))
    .map(([k, v]) => `${k}=${v}`)
    .join(" ");
  line.textContent = `[${ev.event}] ${summary}`;
  box.prepend(line);
  while (box.children.length > 60) box.removeChild(box.lastChild);
}

function buildRegTable(regs) {
  const tbody = document.querySelector("#reg-table tbody");
  tbody.innerHTML = "";
  for (const r of regs) {
    const tr = document.createElement("tr");
    tr.innerHTML = `<td>${r.hr_addr}</td><td>${r.name}</td><td>0</td><td>${r.direction === "CMD_TO_DEVICE" ? "CMD" : "STS"}</td>`;
    tbody.appendChild(tr);
  }
}

function pickAt(clientX, clientY) {
  const rect = renderer.domElement.getBoundingClientRect();
  pointer.x = ((clientX - rect.left) / rect.width) * 2 - 1;
  pointer.y = -((clientY - rect.top) / rect.height) * 2 + 1;
  raycaster.setFromCamera(pointer, camera);
  const hits = raycaster.intersectObjects(selectable, true);
  if (hits.length === 0) return null;
  const hitMesh = hits[0].object;
  return hitMesh.userData.rootSelectable || hitMesh;
}

function onCanvasHover(e) {
  const hit = pickAt(e.clientX, e.clientY);
  const tip = document.getElementById("hover-tip");
  if (!hit) {
    tip.classList.add("hidden");
    return;
  }
  const m = hit.userData.meta;
  tip.textContent = `${m.ref}: ${m.name}`;
  tip.style.left = `${e.offsetX + 14}px`;
  tip.style.top = `${e.offsetY + 14}px`;
  tip.classList.remove("hidden");
}

function onCanvasClick(e) {
  const hit = pickAt(e.clientX, e.clientY);
  if (hit) selectObject(hit);
}

function clearSelectionHighlight() {
  for (const entry of savedEmissives) {
    entry.mat.emissive.copy(entry.emissive);
    entry.mat.emissiveIntensity = entry.intensity;
  }
  savedEmissives = [];
  if (selectionOutline) {
    scene.remove(selectionOutline);
    selectionOutline = null;
  }
}

function selectObject(obj) {
  clearSelectionHighlight();
  selectedObj = obj;

  obj.traverse((child) => {
    if (child.isMesh && child.material && child.material.emissive) {
      savedEmissives.push({
        mat: child.material,
        emissive: child.material.emissive.clone(),
        intensity: child.material.emissiveIntensity ?? 0,
      });
      child.material.emissive.set(0x38bdf8);
      child.material.emissiveIntensity = 0.85;
    }
  });

  selectionOutline = new THREE.BoxHelper(obj, 0xfacc15);
  selectionOutline.raycast = () => {};
  scene.add(selectionOutline);

  const m = obj.userData.meta;
  document.querySelectorAll(".part-chip").forEach((el) => {
    el.classList.toggle("active", el.dataset.ref === m.ref);
  });

  const verifiedBadge =
    m.hardware_mounted === false
      ? `<span class="tag unverified">VIRTUAL INDICATOR (NOT ON HAT)</span>`
      : m.verified_against_vendor === true
        ? `<span class="tag verified">VERIFIED DOCS</span>`
        : m.verified_against_vendor === false
          ? `<span class="tag unverified">REFERENCE / UNVERIFIED</span>`
          : "";

  const netsHtml = m.nets?.length
    ? `<p><b>Connected Nets:</b> ${m.nets.join(", ")}</p>`
    : "";

  let fwHtml = "";
  if (m.firmware_config) {
    fwHtml = `<table class="pin-table"><tr><th>Firmware / OS Config</th><th>Value</th></tr>`;
    for (const [k, v] of Object.entries(m.firmware_config)) {
      fwHtml += `<tr><td>${k}</td><td><code>${v}</code></td></tr>`;
    }
    fwHtml += `</table>`;
  }

  let pinRows = "";
  if (m.pinout) {
    pinRows = `<table class="pin-table"><tr><th>Pin / Signal</th><th>Mapping</th></tr>`;
    for (const [k, v] of Object.entries(m.pinout)) {
      pinRows += `<tr><td>${k}</td><td>${v}</td></tr>`;
    }
    pinRows += `</table>`;
  }

  document.getElementById("inspector-body").innerHTML = `
    <div><strong>${m.ref} — ${m.name}</strong>${verifiedBadge}</div>
    <p><b>Part Number (MPN):</b> <code>${m.mpn || "N/A"}</code>${m.alt_mpn ? `<br/><b>Alt MPN:</b> <code>${m.alt_mpn}</code>` : ""}<br/>
    <b>Category:</b> ${m.category || "Component"}${m.bom_line ? `<br/><b>BOM Line:</b> <code>${m.bom_line}</code>` : ""}</p>
    <p><b>Purpose:</b> ${m.purpose || "Missing purpose"}</p>
    ${m.verification_note ? `<p class="hint"><i>Note: ${m.verification_note}</i></p>` : ""}
    ${netsHtml}
    ${fwHtml}
    ${pinRows}
  `;
}

function animate() {
  requestAnimationFrame(animate);
  controls.update();
  if (selectionOutline) selectionOutline.update();
  renderer.render(scene, camera);
}

init();
