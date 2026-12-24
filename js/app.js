/* National University of Kaohsiung (國立高雄大學) — Interactive 3D Tour Controller */
(function () {
  "use strict";

  const DATA = window.NUK_CAMPUS_DATA;
  const container = document.getElementById("canvas-container");

  const scene = new THREE.Scene();
  scene.background = new THREE.Color(0x87ceeb);
  scene.fog = new THREE.FogExp2(0x9ec5e6, 0.00042);

  const camera = new THREE.PerspectiveCamera(52, window.innerWidth / window.innerHeight, 0.5, 4500);
  camera.position.set(0, 420, 560);

  const renderer = new THREE.WebGLRenderer({ antialias: true, powerPreference: "high-performance" });
  renderer.setSize(window.innerWidth, window.innerHeight);
  renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
  renderer.shadowMap.enabled = true;
  renderer.shadowMap.type = THREE.PCFSoftShadowMap;
  renderer.toneMapping = THREE.ACESFilmicToneMapping;
  renderer.toneMappingExposure = 1.08;
  container.appendChild(renderer.domElement);

  const controls = new THREE.OrbitControls(camera, renderer.domElement);
  controls.enableDamping = true;
  controls.dampingFactor = 0.07;
  controls.maxPolarAngle = Math.PI / 2 - 0.03;
  controls.minDistance = 20;
  controls.maxDistance = 1450;
  controls.target.set(-40, 8, -50);

  const hemiLight = new THREE.HemisphereLight(0xdbeafe, 0x3f6212, 0.72);
  scene.add(hemiLight);

  const sunLight = new THREE.DirectionalLight(0xfffbeb, 1.25);
  sunLight.position.set(400, 520, 320);
  sunLight.castShadow = true;
  sunLight.shadow.mapSize.set(2048, 2048);
  const sc = 780;
  sunLight.shadow.camera.left = -sc;
  sunLight.shadow.camera.right = sc;
  sunLight.shadow.camera.top = sc;
  sunLight.shadow.camera.bottom = -sc;
  scene.add(sunLight);

  const builder = new window.NukSceneBuilder(scene);
  builder.buildAll();

  let currentMode = "orbit";
  let autoTourActive = false;
  let autoTourT = 0;
  let selectedItem = null;
  let activeRouteCurve = null;
  let routeBeacon = null;
  let routeBeaconT = 0;

  const fpState = { x: -4, z: 75, yaw: 0, pitch: -0.04, bob: 0, keys: {}, dragging: false, lastMouseX: 0, lastMouseY: 0 };

  const tourWaypoints = [
    [-4, 85],     // 校門口
    [-61, -100],  // 行政大樓
    [65, -103],   // 圖書資訊館
    [285, -132],  // 歐式廣場
    [273, -252],  // 東湖
    [127, -237],  // 理學院
    [-340, -237], // 人文社會科學院
    [-485, -235], // 田徑場
    [-330, 10],   // 生態湖濕地
    [-354, 117],  // 學生活動中心
    [237, 66],    // 法學院
    [370, 62],    // 管理學院
  ];

  function flyTo(tx, tz, dist = 165, elev = 120, duration = 950) {
    if (currentMode !== "orbit") setMode("orbit");
    stopAutoTour();
    const ty = builder.getTerrainY(tx, tz) + 8;
    new TWEEN.Tween(camera.position).to({ x: tx + dist * 0.45, y: ty + elev, z: tz + dist * 0.85 }, duration).easing(TWEEN.Easing.Cubic.InOut).start();
    new TWEEN.Tween(controls.target).to({ x: tx, y: ty, z: tz }, duration).easing(TWEEN.Easing.Cubic.InOut).start();
  }

  const QUICK_VIEWS = {
    overview: () => flyTo(-60, -40, 620, 440),
    central: () => flyTo(5, -90, 220, 150),
    east: () => flyTo(260, -180, 300, 210),
    west: () => flyTo(-560, -200, 300, 210),
    eng: () => flyTo(-780, 140, 260, 180),
  };

  function setMode(mode) {
    currentMode = mode;
    document.querySelectorAll(".mode-btn[data-mode]").forEach((b) => b.classList.toggle("active", b.dataset.mode === mode));
    const dpad = document.getElementById("dpad-overlay");
    const hint = document.getElementById("dpad-hint");
    if (mode === "orbit") {
      controls.enabled = true;
      dpad.classList.remove("visible");
      camera.position.set(fpState.x + 110, builder.getTerrainY(fpState.x, fpState.z) + 115, fpState.z + 130);
      controls.target.set(fpState.x, builder.getTerrainY(fpState.x, fpState.z) + 6, fpState.z);
    } else {
      stopAutoTour();
      controls.enabled = false;
      dpad.classList.add("visible");
      hint.textContent = mode === "bike" ? "🚲 校園單車騎行 (2.5x 速) — WASD 移動・拖曳環視" : "🚶 第一人稱漫步 (1.8m) — WASD 移動・Shift 跑步";
      fpState.x = Math.max(-860, Math.min(860, controls.target.x));
      fpState.z = Math.max(-600, Math.min(600, controls.target.z));
    }
  }

  function startAutoTour() {
    setMode("orbit");
    autoTourActive = true;
    autoTourT = 0;
    document.getElementById("btn-auto-tour").classList.add("active");
  }

  function stopAutoTour() {
    autoTourActive = false;
    document.getElementById("btn-auto-tour").classList.remove("active");
  }

  function setLighting(mode) {
    document.querySelectorAll(".lighting-btn").forEach((b) => b.classList.toggle("active", b.dataset.light === mode));
    if (mode === "day") {
      scene.background.setHex(0x87ceeb);
      scene.fog.color.setHex(0x9ec5e6);
      sunLight.color.setHex(0xfffbeb);
      sunLight.intensity = 1.25;
      sunLight.position.set(400, 520, 320);
      hemiLight.intensity = 0.72;
      builder.setNightTextures(false);
    } else if (mode === "sunset") {
      scene.background.setHex(0xf97316);
      scene.fog.color.setHex(0xfb923c);
      sunLight.color.setHex(0xfdba74);
      sunLight.intensity = 1.45;
      sunLight.position.set(-620, 140, 260);
      hemiLight.intensity = 0.56;
      builder.setNightTextures(false);
    } else {
      scene.background.setHex(0x020617);
      scene.fog.color.setHex(0x0f172a);
      sunLight.color.setHex(0x60a5fa);
      sunLight.intensity = 0.42;
      hemiLight.intensity = 0.34;
      builder.setNightTextures(true);
    }
  }

  // Dijkstra Campus Routing
  const graphAdj = {};
  Object.keys(DATA.routing.nodes).forEach((k) => (graphAdj[k] = []));
  DATA.routing.edges.forEach(([a, b]) => {
    const na = DATA.routing.nodes[a], nb = DATA.routing.nodes[b];
    if (!na || !nb) return;
    const w = Math.hypot(na.x - nb.x, na.z - nb.z);
    graphAdj[a].push({ to: b, w });
    graphAdj[b].push({ to: a, w });
  });

  function findShortestPath(startId, endId) {
    if (startId === endId) return { path: [startId], dist: 0 };
    const dist = {}, prev = {}, vis = new Set();
    Object.keys(graphAdj).forEach((k) => (dist[k] = Infinity));
    dist[startId] = 0;
    while (true) {
      let u = null, best = Infinity;
      for (const k of Object.keys(dist)) if (!vis.has(k) && dist[k] < best) { best = dist[k]; u = k; }
      if (!u || u === endId) break;
      vis.add(u);
      for (const e of graphAdj[u]) {
        const alt = dist[u] + e.w;
        if (alt < dist[e.to]) { dist[e.to] = alt; prev[e.to] = u; }
      }
    }
    if (dist[endId] === Infinity) return null;
    const path = [];
    for (let cur = endId; cur; cur = prev[cur]) path.unshift(cur);
    return { path, dist: dist[endId] };
  }

  function clearRouteVisual() {
    while (builder.groups.route.children.length) builder.groups.route.remove(builder.groups.route.children[0]);
    activeRouteCurve = null;
    routeBeacon = null;
    document.getElementById("route-summary").style.display = "none";
  }

  function renderRoute(startId, endId) {
    clearRouteVisual();
    const res = findShortestPath(startId, endId);
    if (!res || res.path.length < 2) return;
    const nodes = DATA.routing.nodes;
    const pts3 = res.path.map((id) => {
      const n = nodes[id];
      return new THREE.Vector3(n.x, builder.getTerrainY(n.x, n.z) + 2.4, n.z);
    });
    const curve = new THREE.CatmullRomCurve3(pts3);
    const tube = new THREE.Mesh(
      new THREE.TubeGeometry(curve, res.path.length * 14, 1.4, 8, false),
      new THREE.MeshStandardMaterial({ color: 0x2dd4bf, emissive: 0x0d9488, emissiveIntensity: 0.9 })
    );
    builder.groups.route.add(tube);

    routeBeacon = new THREE.Mesh(new THREE.SphereGeometry(2.4, 14, 14), new THREE.MeshBasicMaterial({ color: 0xfef08a }));
    builder.groups.route.add(routeBeacon);
    activeRouteCurve = curve;
    routeBeaconT = 0;

    const meters = Math.round(res.dist);
    const walkMin = Math.max(1, Math.ceil(meters / 75));
    const bikeMin = Math.max(1, Math.ceil(meters / 210));
    const sumEl = document.getElementById("route-summary");
    sumEl.style.display = "block";
    sumEl.innerHTML = `
      <div><strong>總距離：</strong>${meters} 公尺</div>
      <div><strong>🚶 步行時間：</strong>約 ${walkMin} 分鐘 &nbsp;|&nbsp; <strong>🚲 單車：</strong>約 ${bikeMin} 分鐘</div>
      <div style="margin-top:4px;color:#cbd5e1;font-size:11px;"><strong>途經：</strong>${res.path.map((id) => nodes[id].name.split("（")[0]).join(" → ")}</div>
    `;
    const mid = pts3[Math.floor(pts3.length / 2)];
    flyTo(mid.x, mid.z, Math.max(180, meters * 0.7), Math.max(130, meters * 0.45));
  }

  // Info Card & Raycasting
  const raycaster = new THREE.Raycaster();
  const mouse = new THREE.Vector2();

  function showInfoCard(kind, item) {
    selectedItem = { kind, item };
    const x = item.centroid ? item.centroid[0] : item.x;
    const z = item.centroid ? item.centroid[1] : item.z;
    const geo = builder.localToLatLon(x, z);
    const elev = builder.getRawElevation(x, z).toFixed(1);

    document.getElementById("info-title").textContent = kind === "building" ? (item.code ? `${item.code} ${item.name}` : item.name) : item.name;
    document.getElementById("info-subtitle").textContent = item.en || "";
    document.getElementById("info-desc").textContent = item.desc;
    const areaHtml = item.area_label ? `<div class="spec-box"><span class="k">DXF 基地面積</span><span class="v">${item.area_label}</span></div>` : "";
    document.getElementById("info-specs").innerHTML = `
      <div class="spec-box"><span class="k">所屬分區</span><span class="v">${item.zone_label || item.zone || "DXF 實測"}</span></div>
      <div class="spec-box"><span class="k">高程 / 高度</span><span class="v">${elev} m${item.height ? ` / ${item.height}m` : ""}</span></div>
      ${areaHtml}
      <div class="spec-box"><span class="k">WGS84 緯度</span><span class="v">${geo.lat.toFixed(5)}°N</span></div>
      <div class="spec-box"><span class="k">WGS84 經度</span><span class="v">${geo.lon.toFixed(5)}°E</span></div>
    `;
    document.getElementById("info-card").classList.add("visible");
  }

  function findNearestNode(x, z) {
    let bestId = "gate", bestD = Infinity;
    Object.entries(DATA.routing.nodes).forEach(([id, n]) => {
      const d = Math.hypot(n.x - x, n.z - z);
      if (d < bestD) { bestD = d; bestId = id; }
    });
    return bestId;
  }

  let pointerDownPos = { x: 0, y: 0 };
  renderer.domElement.addEventListener("pointerdown", (e) => {
    pointerDownPos = { x: e.clientX, y: e.clientY };
    if (currentMode !== "orbit") { fpState.dragging = true; fpState.lastMouseX = e.clientX; fpState.lastMouseY = e.clientY; }
  });
  window.addEventListener("pointermove", (e) => {
    if (currentMode !== "orbit" && fpState.dragging) {
      fpState.yaw -= (e.clientX - fpState.lastMouseX) * 0.0045;
      fpState.pitch = Math.max(-0.55, Math.min(0.65, fpState.pitch - (e.clientY - fpState.lastMouseY) * 0.0035));
      fpState.lastMouseX = e.clientX;
      fpState.lastMouseY = e.clientY;
    }
  });
  window.addEventListener("pointerup", (e) => {
    fpState.dragging = false;
    if (Math.hypot(e.clientX - pointerDownPos.x, e.clientY - pointerDownPos.y) > 5 || e.target !== renderer.domElement) return;
    mouse.x = (e.clientX / window.innerWidth) * 2 - 1;
    mouse.y = -(e.clientY / window.innerHeight) * 2 + 1;
    raycaster.setFromCamera(mouse, camera);
    const hits = raycaster.intersectObjects(builder.clickableMeshes, false);
    if (hits.length) showInfoCard(hits[0].object.userData.kind, hits[0].object.userData.data);
  });

  // Sidebar Lists
  function renderBuildingList(filter = "") {
    const q = filter.trim().toLowerCase();
    const listEl = document.getElementById("building-list");
    listEl.innerHTML = "";
    const seen = new Set();
    const groups = { central: [], east: [], west: [] };
    DATA.buildings.forEach((b) => {
      if (!b.is_campus || seen.has(b.name)) return;
      seen.add(b.name);
      if (q && !`${b.name} ${b.code} ${b.en} ${b.desc}`.toLowerCase().includes(q)) return;
      (groups[b.zone] || groups.central).push(b);
    });
    const labels = {
      central: "🏛️ 中央行政與核心區",
      east: "🌊 東側教學與歐式廣場區",
      west: "🏃 西側運動、工學與宿舍區",
    };
    Object.entries(labels).forEach(([k, title]) => {
      if (!groups[k].length) return;
      const h = document.createElement("div");
      h.className = "zone-heading";
      h.innerHTML = `<span>${title}</span><span>${groups[k].length}</span>`;
      listEl.appendChild(h);
      groups[k].forEach((b) => {
        const btn = document.createElement("button");
        btn.className = "list-item";
        btn.innerHTML = `<div class="item-dot" style="background:${b.color};">${b.code}</div><div class="item-meta"><div class="title">${b.name}</div><div class="sub">${b.floors}・${b.en}</div></div>`;
        btn.addEventListener("click", () => { flyTo(b.centroid[0], b.centroid[1], 145, 95); showInfoCard("building", b); });
        listEl.appendChild(btn);
      });
    });
  }

  function renderLandmarkList() {
    const el = document.getElementById("landmark-list");
    el.innerHTML = "";
    DATA.landmarks.forEach((lm) => {
      const btn = document.createElement("button");
      btn.className = "list-item";
      const bg = lm.type === "art" ? "#e11d48" : lm.type === "sports" ? "#0284c7" : "#059669";
      btn.innerHTML = `<div class="item-dot" style="background:${bg};">${lm.num}</div><div class="item-meta"><div class="title">${lm.name}</div><div class="sub">${lm.en}</div></div>`;
      btn.addEventListener("click", () => { flyTo(lm.x, lm.z, 125, 80); showInfoCard("landmark", lm); });
      el.appendChild(btn);
    });
  }

  function initRoutingUI() {
    const selFrom = document.getElementById("route-from");
    const selTo = document.getElementById("route-to");
    Object.entries(DATA.routing.nodes).forEach(([id, n]) => {
      selFrom.add(new Option(n.name, id));
      selTo.add(new Option(n.name, id));
    });
    selFrom.value = "gate";
    selTo.value = "library";
    document.getElementById("btn-calc-route").addEventListener("click", () => renderRoute(selFrom.value, selTo.value));
    document.getElementById("btn-clear-route").addEventListener("click", clearRouteVisual);

    const pEl = document.getElementById("route-presets");
    DATA.presets.forEach((pr) => {
      const btn = document.createElement("button");
      btn.className = "secondary-btn";
      btn.style.textAlign = "left";
      btn.textContent = pr.label;
      btn.addEventListener("click", () => { selFrom.value = pr.from; selTo.value = pr.to; renderRoute(pr.from, pr.to); });
      pEl.appendChild(btn);
    });
  }

  // Mini-Map with Google Satellite Background
  const mmCanvas = document.getElementById("minimap-canvas");
  const mmCtx = mmCanvas.getContext("2d");
  const mmSatImg = new Image();
  let mmSatLoaded = false;
  mmSatImg.onload = () => { mmSatLoaded = true; };
  mmSatImg.src = "assets/maps/nuk_satellite.jpg";

  function worldToMM(x, z) {
    return [((x + 900) / 1800) * mmCanvas.width, ((z + 650) / 1300) * mmCanvas.height];
  }

  function drawMiniMap() {
    mmCtx.fillStyle = "#0f172a";
    mmCtx.fillRect(0, 0, mmCanvas.width, mmCanvas.height);
    if (mmSatLoaded && builder.satelliteEnabled) {
      mmCtx.drawImage(mmSatImg, 0, 0, mmCanvas.width, mmCanvas.height);
    }
    DATA.buildings.forEach((b) => {
      if (!b.is_campus) return;
      const [bx, by] = worldToMM(b.centroid[0], b.centroid[1]);
      mmCtx.fillStyle = "#38bdf8";
      mmCtx.fillRect(bx - 2.5, by - 2.5, 5, 5);
    });
    const cx = currentMode === "orbit" ? controls.target.x : fpState.x;
    const cz = currentMode === "orbit" ? controls.target.z : fpState.z;
    const [mx, my] = worldToMM(cx, cz);
    mmCtx.fillStyle = "#fbbf24";
    mmCtx.beginPath();
    mmCtx.arc(mx, my, 4.5, 0, Math.PI * 2);
    mmCtx.fill();
    mmCtx.strokeStyle = "#fff";
    mmCtx.lineWidth = 1.5;
    mmCtx.stroke();
  }

  mmCanvas.addEventListener("click", (e) => {
    const r = mmCanvas.getBoundingClientRect();
    const wx = -900 + ((e.clientX - r.left) / r.width) * 1800;
    const wz = -650 + ((e.clientY - r.top) / r.height) * 1300;
    flyTo(wx, wz, 190, 130);
  });

  // UI Events
  document.querySelectorAll(".tab-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
      document.querySelectorAll(".tab-btn").forEach((b) => b.classList.remove("active"));
      document.querySelectorAll(".tab-panel").forEach((p) => p.classList.remove("active"));
      btn.classList.add("active");
      document.getElementById(`tab-${btn.dataset.tab}`).classList.add("active");
    });
  });
  document.getElementById("building-search").addEventListener("input", (e) => renderBuildingList(e.target.value));
  document.getElementById("btn-toggle-sidebar").addEventListener("click", () => document.getElementById("sidebar").classList.toggle("collapsed"));

  const mapDialog = document.getElementById("map-dialog");
  const refImg = document.getElementById("ref-map-img");
  document.getElementById("btn-open-map").addEventListener("click", () => mapDialog.showModal());
  document.getElementById("btn-close-map-dialog").addEventListener("click", () => mapDialog.close());
  document.getElementById("btn-map-tour").addEventListener("click", () => { refImg.src = "assets/maps/nuk_tour_map.jpg"; });
  document.getElementById("btn-map-road").addEventListener("click", () => { refImg.src = "assets/maps/nuk_campus_map.jpg"; });

  document.getElementById("btn-close-info").addEventListener("click", () => document.getElementById("info-card").classList.remove("visible"));
  document.getElementById("btn-info-fly").addEventListener("click", () => {
    if (!selectedItem) return;
    const it = selectedItem.item;
    flyTo(it.centroid ? it.centroid[0] : it.x, it.centroid ? it.centroid[1] : it.z, 115, 75);
  });
  document.getElementById("btn-info-route").addEventListener("click", () => {
    if (!selectedItem) return;
    const it = selectedItem.item;
    const destId = findNearestNode(it.centroid ? it.centroid[0] : it.x, it.centroid ? it.centroid[1] : it.z);
    document.getElementById("route-to").value = destId;
    document.querySelector('.tab-btn[data-tab="routing"]').click();
    renderRoute(document.getElementById("route-from").value, destId);
  });

  document.querySelectorAll(".mode-btn[data-mode]").forEach((b) => b.addEventListener("click", () => setMode(b.dataset.mode)));
  document.querySelectorAll(".mode-btn[data-view]").forEach((b) => b.addEventListener("click", () => QUICK_VIEWS[b.dataset.view]?.()));
  document.getElementById("btn-auto-tour").addEventListener("click", () => (autoTourActive ? stopAutoTour() : startAutoTour()));
  document.getElementById("btn-start-tour").addEventListener("click", startAutoTour);
  document.querySelectorAll(".lighting-btn").forEach((b) => b.addEventListener("click", () => setLighting(b.dataset.light)));

  document.getElementById("lyr-satellite").addEventListener("change", (e) => builder.setSatelliteOverlay(e.target.checked));
  document.getElementById("lyr-bld-sat").addEventListener("change", (e) => builder.setBuildingSatelliteTexture(e.target.checked));
  document.getElementById("dem-scale-slider").addEventListener("input", (e) => {
    const v = parseFloat(e.target.value);
    document.getElementById("dem-scale-val").textContent = `${v.toFixed(1)}x`;
    builder.updateDemScale(v);
  });

  const layerMap = {
    "lyr-campus": "campus",
    "lyr-context": "context",
    "lyr-labels": "labels",
    "lyr-art": "art",
    "lyr-aed": "aed",
    "lyr-poi": "poi",
    "lyr-dxf-trees": "dxfTrees",
    "lyr-dxf-roads": "dxfRoads",
    "lyr-dxf-greens": "dxfGreens",
    "lyr-dxf-waters": "dxfWaters",
    "lyr-dxf-contours": "dxfContours",
  };
  Object.entries(layerMap).forEach(([id, key]) => {
    const el = document.getElementById(id);
    if (el && builder.groups[key]) {
      el.addEventListener("change", (e) => { builder.groups[key].visible = e.target.checked; });
    }
  });

  const dxfBldToggle = document.getElementById("lyr-dxf-buildings");
  if (dxfBldToggle) {
    dxfBldToggle.addEventListener("change", (e) => builder.setDxfBuildingsVisible(e.target.checked));
  }

  const cadModeBtn = document.getElementById("btn-cad-mode");
  const syncCadCheckboxes = (on) => {
    ["lyr-dxf-roads", "lyr-dxf-greens", "lyr-dxf-contours"].forEach((id) => {
      const cb = document.getElementById(id);
      if (cb) cb.checked = on;
    });
  };
  if (cadModeBtn) {
    cadModeBtn.addEventListener("click", () => {
      const next = !builder.cadVectorMode;
      builder.setCadVectorMode(next);
      cadModeBtn.classList.toggle("active", next);
      syncCadCheckboxes(next);
    });
  }

  window.addEventListener("keydown", (e) => (fpState.keys[e.code] = true));
  window.addEventListener("keyup", (e) => (fpState.keys[e.code] = false));
  document.querySelectorAll(".dpad-btn").forEach((btn) => {
    const d = btn.dataset.dir;
    const setK = (on) => {
      if (d === "forward") fpState.keys.KeyW = on;
      if (d === "backward") fpState.keys.KeyS = on;
      if (d === "left") fpState.keys.ArrowLeft = on;
      if (d === "right") fpState.keys.ArrowRight = on;
    };
    btn.addEventListener("pointerdown", () => setK(true));
    btn.addEventListener("pointerup", () => setK(false));
    btn.addEventListener("pointerleave", () => setK(false));
  });

  window.addEventListener("resize", () => {
    camera.aspect = window.innerWidth / window.innerHeight;
    camera.updateProjectionMatrix();
    renderer.setSize(window.innerWidth, window.innerHeight);
  });

  renderBuildingList();
  renderLandmarkList();
  initRoutingUI();
  setTimeout(() => document.getElementById("loading-screen").classList.add("hidden"), 450);

  const clock = new THREE.Clock();
  const telCoord = document.getElementById("tel-coord");
  const telElev = document.getElementById("tel-elev");

  function animate() {
    requestAnimationFrame(animate);
    const dt = Math.min(0.05, clock.getDelta());
    const elapsed = clock.getElapsedTime();
    TWEEN.update();
    builder.updateAnimations(dt, elapsed);

    if (activeRouteCurve && routeBeacon) {
      routeBeaconT = (routeBeaconT + dt * 0.14) % 1;
      routeBeacon.position.copy(activeRouteCurve.getPointAt(routeBeaconT));
    }

    if (autoTourActive) {
      autoTourT = (autoTourT + dt * 0.022) % 1;
      const totalSeg = tourWaypoints.length - 1;
      const segF = autoTourT * totalSeg;
      const idx = Math.min(totalSeg - 1, Math.floor(segF));
      const frac = segF - idx;
      const [x0, z0] = tourWaypoints[idx];
      const [x1, z1] = tourWaypoints[idx + 1];
      const cx = x0 + (x1 - x0) * frac;
      const cz = z0 + (z1 - z0) * frac;
      const cy = builder.getTerrainY(cx, cz);
      camera.position.lerp(new THREE.Vector3(cx + 60, cy + 52, cz + 72), 0.05);
      controls.target.lerp(new THREE.Vector3(cx, cy + 4, cz), 0.08);
      controls.update();
    } else if (currentMode === "orbit") {
      controls.update();
    } else {
      const speed = (currentMode === "bike" ? 42 : 17) * (fpState.keys.ShiftLeft || fpState.keys.ShiftRight ? 1.8 : 1.0);
      if (fpState.keys.ArrowLeft || fpState.keys.KeyQ) fpState.yaw += 1.9 * dt;
      if (fpState.keys.ArrowRight || fpState.keys.KeyE) fpState.yaw -= 1.9 * dt;
      const fwdX = -Math.sin(fpState.yaw), fwdZ = -Math.cos(fpState.yaw);
      const rightX = Math.cos(fpState.yaw), rightZ = -Math.sin(fpState.yaw);
      let moving = false;
      if (fpState.keys.KeyW || fpState.keys.ArrowUp) { fpState.x += fwdX * speed * dt; fpState.z += fwdZ * speed * dt; moving = true; }
      if (fpState.keys.KeyS || fpState.keys.ArrowDown) { fpState.x -= fwdX * speed * dt; fpState.z -= fwdZ * speed * dt; moving = true; }
      if (fpState.keys.KeyA) { fpState.x -= rightX * speed * 0.7 * dt; fpState.z -= rightZ * speed * 0.7 * dt; moving = true; }
      if (fpState.keys.KeyD) { fpState.x += rightX * speed * 0.7 * dt; fpState.z += rightZ * speed * 0.7 * dt; moving = true; }
      fpState.x = Math.max(-860, Math.min(860, fpState.x));
      fpState.z = Math.max(-600, Math.min(600, fpState.z));
      if (moving) fpState.bob += dt * 10;
      const eyeH = (currentMode === "bike" ? 2.2 : 1.8) + (moving ? Math.sin(fpState.bob) * 0.12 : 0);
      const surfY = builder.getTerrainY(fpState.x, fpState.z);
      camera.position.set(fpState.x, surfY + eyeH, fpState.z);
      camera.lookAt(fpState.x + fwdX * 20, surfY + eyeH + Math.sin(fpState.pitch) * 20, fpState.z + fwdZ * 20);
    }

    const fx = currentMode === "orbit" ? controls.target.x : fpState.x;
    const fz = currentMode === "orbit" ? controls.target.z : fpState.z;
    const ll = builder.localToLatLon(fx, fz);
    telCoord.textContent = `${ll.lat.toFixed(4)}°N, ${ll.lon.toFixed(4)}°E`;
    telElev.textContent = `${builder.getRawElevation(fx, fz).toFixed(1)} m`;

    drawMiniMap();
    renderer.render(scene, camera);
  }

  animate();
})();
