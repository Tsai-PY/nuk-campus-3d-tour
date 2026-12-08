/* National University of Kaohsiung (國立高雄大學) — 3D GIS Scene Builder
 * Google Satellite Orthophoto DEM Terrain + Roof-Projected OSM 3D Buildings + AED & Public Art Layers
 */
(function () {
  "use strict";

  const DATA = window.NUK_CAMPUS_DATA;
  const TERRAIN_W = 1800;
  const TERRAIN_D = 1300;
  const MIN_X = -TERRAIN_W / 2;
  const MIN_Z = -TERRAIN_D / 2;

  class NukSceneBuilder {
    constructor(scene) {
      this.scene = scene;
      this.demScale = 1.0;
      this.bounds = DATA.meta.local_bounds;
      this.dem = DATA.dem;

      this.groups = {
        terrain: new THREE.Group(),
        campus: new THREE.Group(),
        context: new THREE.Group(),
        roads: new THREE.Group(),
        art: new THREE.Group(),
        aed: new THREE.Group(),
        poi: new THREE.Group(),
        labels: new THREE.Group(),
        route: new THREE.Group(),
      };
      Object.values(this.groups).forEach((g) => this.scene.add(g));

      this.clickableMeshes = [];
      this.windowMaterials = [];
      this.buildingMeshEntries = [];
      this.demAnchoredObjects = [];
      this.aedMarkers = [];
      this.terrainMesh = null;
      this.terrainMatSat = null;
      this.terrainMatGreen = null;
      this.satTexture = null;
      this.satRoofMat = null;
      this.satelliteEnabled = true;
      this.buildingSatEnabled = true;
      this.isNightMode = false;
    }

    getRawElevation(x, z) {
      const { cols, rows, elevations } = this.dem;
      const b = this.bounds;
      const u = Math.max(0, Math.min(1, (x - b.min_x) / Math.max(1, b.max_x - b.min_x)));
      const v = Math.max(0, Math.min(1, (z - b.min_z) / Math.max(1, b.max_z - b.min_z)));
      const fc = u * (cols - 1);
      const fr = v * (rows - 1);
      const c0 = Math.min(cols - 2, Math.floor(fc));
      const r0 = Math.min(rows - 2, Math.floor(fr));
      const dc = fc - c0;
      const dr = fr - r0;
      const e00 = elevations[r0 * cols + c0];
      const e10 = elevations[r0 * cols + c0 + 1];
      const e01 = elevations[(r0 + 1) * cols + c0];
      const e11 = elevations[(r0 + 1) * cols + c0 + 1];
      return (e00 * (1 - dc) + e10 * dc) * (1 - dr) + (e01 * (1 - dc) + e11 * dc) * dr;
    }

    getTerrainY(x, z) {
      return (this.getRawElevation(x, z) - this.dem.min_elevation) * 0.35 * this.demScale;
    }

    localToLatLon(x, z) {
      const o = DATA.meta.origin;
      const lat = o.lat + (-z) / 110742.0;
      const lon = o.lon + x / (111320.0 * Math.cos((o.lat * Math.PI) / 180));
      return { lat, lon };
    }

    buildAll() {
      this.buildTerrain();
      this.buildBuildings();
      this.buildLandmarksAndArt();
      this.buildAedStations();
      this.buildPoisAndGate();
    }

    buildTerrain() {
      const geo = new THREE.PlaneGeometry(TERRAIN_W, TERRAIN_D, 96, 64);
      geo.rotateX(-Math.PI / 2);

      const pos = geo.attributes.position;
      const colors = new Float32Array(pos.count * 3);
      const cLow = new THREE.Color("#4a7c4e");
      const cHigh = new THREE.Color("#6b9456");
      const tmp = new THREE.Color();

      for (let i = 0; i < pos.count; i++) {
        const x = pos.getX(i);
        const z = pos.getZ(i);
        pos.setY(i, this.getTerrainY(x, z));
        const hNorm = Math.max(0, Math.min(1, this.getRawElevation(x, z) / 21));
        tmp.copy(cLow).lerp(cHigh, hNorm);
        colors[i * 3] = tmp.r;
        colors[i * 3 + 1] = tmp.g;
        colors[i * 3 + 2] = tmp.b;
      }
      geo.setAttribute("color", new THREE.BufferAttribute(colors, 3));
      geo.computeVertexNormals();

      this.terrainMatGreen = new THREE.MeshStandardMaterial({
        vertexColors: true,
        roughness: 0.92,
        metalness: 0.02,
      });

      const satTex = new THREE.TextureLoader().load("assets/maps/nuk_satellite.jpg", (tex) => {
        this.applySatelliteWallTones(tex.image);
      });
      satTex.anisotropy = 16;
      satTex.minFilter = THREE.LinearMipmapLinearFilter;
      satTex.magFilter = THREE.LinearFilter;
      this.satTexture = satTex;

      this.satRoofMat = new THREE.MeshStandardMaterial({
        map: satTex,
        color: 0xffffff,
        roughness: 0.72,
        metalness: 0.05,
      });

      this.terrainMatSat = new THREE.MeshStandardMaterial({
        map: satTex,
        color: 0xffffff,
        roughness: 0.9,
        metalness: 0.02,
      });

      this.terrainMesh = new THREE.Mesh(geo, this.terrainMatSat);
      this.terrainMesh.receiveShadow = true;
      this.groups.terrain.add(this.terrainMesh);
    }

    updateDemScale(scale) {
      this.demScale = scale;
      if (this.terrainMesh) {
        const pos = this.terrainMesh.geometry.attributes.position;
        for (let i = 0; i < pos.count; i++) {
          pos.setY(i, this.getTerrainY(pos.getX(i), pos.getZ(i)));
        }
        pos.needsUpdate = true;
        this.terrainMesh.geometry.computeVertexNormals();
      }
      this.demAnchoredObjects.forEach((it) => {
        it.obj.position.y = this.getTerrainY(it.x, it.z) + it.yOffset;
      });
    }

    setSatelliteOverlay(enabled) {
      this.satelliteEnabled = enabled;
      if (this.terrainMesh) {
        this.terrainMesh.material = enabled ? this.terrainMatSat : this.terrainMatGreen;
        this.terrainMesh.material.needsUpdate = true;
      }
    }

    applySatelliteWallTones(img) {
      if (!img || !img.width || !img.height) return;
      const canvas = document.createElement("canvas");
      canvas.width = img.width;
      canvas.height = img.height;
      const ctx = canvas.getContext("2d");
      ctx.drawImage(img, 0, 0);

      this.buildingMeshEntries.forEach((entry) => {
        const cx = entry.data.centroid[0];
        const cz = entry.data.centroid[1];
        const u = Math.max(0.01, Math.min(0.99, (cx - MIN_X) / TERRAIN_W));
        const v = Math.max(0.01, Math.min(0.99, (cz - MIN_Z) / TERRAIN_D));
        const px = Math.floor(u * img.width);
        const py = Math.floor(v * img.height);
        let r = 204, g = 186, b = 166;
        try {
          const patch = ctx.getImageData(Math.max(0, px - 4), Math.max(0, py - 4), 9, 9).data;
          let sr = 0, sg = 0, sb = 0, cnt = 0;
          for (let i = 0; i < patch.length; i += 4) {
            sr += patch[i];
            sg += patch[i + 1];
            sb += patch[i + 2];
            cnt++;
          }
          if (cnt > 0) {
            r = Math.min(240, Math.round((sr / cnt) * 0.62 + 216 * 0.38));
            g = Math.min(238, Math.round((sg / cnt) * 0.62 + 206 * 0.38));
            b = Math.min(234, Math.round((sb / cnt) * 0.62 + 194 * 0.38));
          }
        } catch (e) {}
        const hex = `#${((1 << 24) + (r << 16) + (g << 8) + b).toString(16).slice(1)}`;
        entry.satWallTexDay = this.createWindowTexture(hex, false);
        entry.satWallTexNight = this.createWindowTexture(hex, true);
        if (this.buildingSatEnabled) {
          entry.wallMat.userData.dayTex = entry.satWallTexDay;
          entry.wallMat.userData.nightTex = entry.satWallTexNight;
          entry.wallMat.map = this.isNightMode ? entry.satWallTexNight : entry.satWallTexDay;
          entry.wallMat.needsUpdate = true;
        }
      });
    }

    setBuildingSatelliteTexture(enabled) {
      this.buildingSatEnabled = enabled;
      this.buildingMeshEntries.forEach((entry) => {
        entry.mesh.material = [enabled ? this.satRoofMat : entry.colorRoofMat, entry.wallMat];
        const dayT = enabled && entry.satWallTexDay ? entry.satWallTexDay : entry.colorWallTexDay;
        const nightT = enabled && entry.satWallTexNight ? entry.satWallTexNight : entry.colorWallTexNight;
        entry.wallMat.userData.dayTex = dayT;
        entry.wallMat.userData.nightTex = nightT;
        entry.wallMat.map = this.isNightMode ? nightT : dayT;
        entry.wallMat.needsUpdate = true;
      });
    }

    createWindowTexture(baseHex, isNight = false) {
      const canvas = document.createElement("canvas");
      canvas.width = 128;
      canvas.height = 128;
      const ctx = canvas.getContext("2d");
      ctx.fillStyle = baseHex;
      ctx.fillRect(0, 0, 128, 128);

      ctx.fillStyle = "rgba(255,255,255,0.16)";
      for (let y = 0; y < 128; y += 24) ctx.fillRect(0, y, 128, 4);

      for (let y = 7; y < 124; y += 24) {
        for (let x = 8; x < 122; x += 20) {
          if (isNight) {
            const lit = (x * 7 + y * 13) % 5 !== 0;
            ctx.fillStyle = lit ? "#fef08a" : "#1e293b";
          } else {
            ctx.fillStyle = "rgba(30, 58, 95, 0.74)";
          }
          ctx.fillRect(x, y, 12, 13);
          ctx.fillStyle = "rgba(255,255,255,0.22)";
          ctx.fillRect(x, y, 12, 3);
        }
      }
      const tex = new THREE.CanvasTexture(canvas);
      tex.wrapS = THREE.RepeatWrapping;
      tex.wrapT = THREE.RepeatWrapping;
      tex.repeat.set(0.08, 0.08);
      return tex;
    }

    createLabelSprite(text, bgColor = "rgba(15,23,42,0.88)", borderColor = "#38bdf8", scale = 1.0) {
      const canvas = document.createElement("canvas");
      const ctx = canvas.getContext("2d");
      ctx.font = "bold 26px 'Noto Sans TC', 'Microsoft JhengHei', sans-serif";
      const metrics = ctx.measureText(text);
      canvas.width = Math.min(512, Math.max(128, Math.ceil(metrics.width + 40)));
      canvas.height = 54;

      ctx.fillStyle = bgColor;
      ctx.strokeStyle = borderColor;
      ctx.lineWidth = 3;
      const r = 12, w = canvas.width - 4, h = canvas.height - 4;
      ctx.beginPath();
      ctx.moveTo(2 + r, 2);
      ctx.lineTo(2 + w - r, 2);
      ctx.quadraticCurveTo(2 + w, 2, 2 + w, 2 + r);
      ctx.lineTo(2 + w, 2 + h - r);
      ctx.quadraticCurveTo(2 + w, 2 + h, 2 + w - r, 2 + h);
      ctx.lineTo(2 + r, 2 + h);
      ctx.quadraticCurveTo(2, 2 + h, 2, 2 + h - r);
      ctx.lineTo(2, 2 + r);
      ctx.quadraticCurveTo(2, 2, 2 + r, 2);
      ctx.closePath();
      ctx.fill();
      ctx.stroke();

      ctx.font = "bold 24px 'Noto Sans TC', 'Microsoft JhengHei', sans-serif";
      ctx.fillStyle = "#f8fafc";
      ctx.textAlign = "center";
      ctx.textBaseline = "middle";
      ctx.fillText(text, canvas.width / 2, canvas.height / 2 + 1);

      const tex = new THREE.CanvasTexture(canvas);
      const sprite = new THREE.Sprite(new THREE.SpriteMaterial({ map: tex, transparent: true, depthTest: false }));
      sprite.scale.set((canvas.width / 11.5) * scale, (canvas.height / 11.5) * scale, 1);
      sprite.renderOrder = 20;
      return sprite;
    }

    buildBuildings() {
      const labeled = new Set();
      DATA.buildings.forEach((b) => {
        const pts = b.polygon;
        if (!pts || pts.length < 3) return;
        const shape = new THREE.Shape();
        shape.moveTo(pts[0][0], -pts[0][1]);
        for (let i = 1; i < pts.length; i++) shape.lineTo(pts[i][0], -pts[i][1]);
        shape.closePath();

        const height = b.height || 16;
        const extrudeGeo = new THREE.ExtrudeGeometry(shape, {
          depth: height,
          bevelEnabled: b.is_campus,
          bevelThickness: 0.3,
          bevelSize: 0.2,
          bevelSegments: 1,
        });
        extrudeGeo.rotateX(-Math.PI / 2);

        // Exact world-space Google Satellite UV projection onto roof caps
        const posAttr = extrudeGeo.attributes.position;
        const uvAttr = extrudeGeo.attributes.uv;
        if (extrudeGeo.groups && uvAttr) {
          extrudeGeo.groups.forEach((grp) => {
            if (grp.materialIndex === 0) {
              for (let i = grp.start; i < grp.start + grp.count; i++) {
                const u = (posAttr.getX(i) - MIN_X) / TERRAIN_W;
                const v = 1.0 - (posAttr.getZ(i) - MIN_Z) / TERRAIN_D;
                uvAttr.setXY(i, u, v);
              }
            }
          });
          uvAttr.needsUpdate = true;
        }

        const wallTexDay = this.createWindowTexture(b.color || "#cbd5e1", false);
        const wallTexNight = this.createWindowTexture(b.color || "#cbd5e1", true);
        const wallMat = new THREE.MeshStandardMaterial({ map: wallTexDay, roughness: 0.65, metalness: 0.08 });
        wallMat.userData = { dayTex: wallTexDay, nightTex: wallTexNight };
        this.windowMaterials.push(wallMat);

        const roofMat = new THREE.MeshStandardMaterial({ color: b.roof_color || "#475569", roughness: 0.8 });
        const mesh = new THREE.Mesh(extrudeGeo, [this.buildingSatEnabled ? this.satRoofMat : roofMat, wallMat]);
        const cx = b.centroid[0];
        const cz = b.centroid[1];
        const baseY = this.getTerrainY(cx, cz) - 0.6;
        mesh.position.y = baseY;
        mesh.castShadow = true;
        mesh.receiveShadow = true;
        mesh.userData = { kind: "building", data: b };

        const grp = b.is_campus ? this.groups.campus : this.groups.context;
        grp.add(mesh);
        this.clickableMeshes.push(mesh);
        this.demAnchoredObjects.push({ obj: mesh, x: cx, z: cz, yOffset: -0.6 });
        this.buildingMeshEntries.push({
          mesh,
          data: b,
          wallMat,
          colorRoofMat: roofMat,
          colorWallTexDay: wallTexDay,
          colorWallTexNight: wallTexNight,
          satWallTexDay: null,
          satWallTexNight: null,
        });

        if (b.is_campus && !labeled.has(b.name)) {
          labeled.add(b.name);
          const border = b.zone === "central" ? "#38bdf8" : b.zone === "east" ? "#34d399" : "#fbbf24";
          const sp = this.createLabelSprite(`${b.code} ${b.name}`, "rgba(15,23,42,0.88)", border, 0.92);
          sp.position.set(cx, baseY + height + 10, cz);
          this.groups.labels.add(sp);
          this.demAnchoredObjects.push({ obj: sp, x: cx, z: cz, yOffset: height + 9.4 });
        }
      });
    }

    buildLandmarksAndArt() {
      DATA.landmarks.forEach((lm) => {
        const y = this.getTerrainY(lm.x, lm.z) + 0.5;
        const g = new THREE.Group();
        g.position.set(lm.x, y, lm.z);

        const col = lm.type === "art" ? 0xf43f5e : lm.type === "sports" ? 0x38bdf8 : 0x10b981;
        const beacon = new THREE.Mesh(
          new THREE.OctahedronGeometry(lm.type === "art" ? 3.2 : 2.5, 0),
          new THREE.MeshStandardMaterial({ color: col, emissive: col, emissiveIntensity: 0.35, roughness: 0.3 })
        );
        beacon.position.y = 5.0;
        g.add(beacon);

        const hit = new THREE.Mesh(new THREE.SphereGeometry(7, 8, 8), new THREE.MeshBasicMaterial({ visible: false }));
        hit.position.y = 5;
        hit.userData = { kind: "landmark", data: lm };
        g.add(hit);
        this.clickableMeshes.push(hit);

        this.groups.art.add(g);
        this.demAnchoredObjects.push({ obj: g, x: lm.x, z: lm.z, yOffset: 0.5 });

        const sp = this.createLabelSprite(lm.name, "rgba(15,23,42,0.84)", lm.type === "art" ? "#fb7185" : "#34d399", 0.75);
        sp.position.set(lm.x, y + 12, lm.z);
        this.groups.labels.add(sp);
        this.demAnchoredObjects.push({ obj: sp, x: lm.x, z: lm.z, yOffset: 12.5 });
      });
    }

    buildAedStations() {
      DATA.aeds.forEach((a) => {
        const y = this.getTerrainY(a.x, a.z) + 0.4;
        const sp = this.createLabelSprite("♥ AED", "rgba(190,18,60,0.94)", "#fecdd3", 0.58);
        sp.position.set(a.x, y + 14, a.z);
        this.groups.aed.add(sp);
        this.aedMarkers.push(sp);
        this.demAnchoredObjects.push({ obj: sp, x: a.x, z: a.z, yOffset: 14.4 });
      });
    }

    buildPoisAndGate() {
      // Main Gate Arch at 高雄大學路 700 號
      const gx = -4, gz = 85;
      const gy = this.getTerrainY(gx, gz) + 0.4;
      const gate = new THREE.Group();
      gate.position.set(gx, gy, gz);
      const pMat = new THREE.MeshStandardMaterial({ color: 0xe2e8f0, roughness: 0.5 });
      const topMat = new THREE.MeshStandardMaterial({ color: 0x0284c7, roughness: 0.4 });
      const lp = new THREE.Mesh(new THREE.BoxGeometry(2.2, 7.5, 2.2), pMat);
      lp.position.set(-10, 3.75, 0);
      const rp = new THREE.Mesh(new THREE.BoxGeometry(2.2, 7.5, 2.2), pMat);
      rp.position.set(10, 3.75, 0);
      const beam = new THREE.Mesh(new THREE.BoxGeometry(23, 1.8, 2.4), topMat);
      beam.position.set(0, 7.6, 0);
      gate.add(lp, rp, beam);
      this.groups.poi.add(gate);
      this.demAnchoredObjects.push({ obj: gate, x: gx, z: gz, yOffset: 0.4 });

      // Parking markers from OSM
      DATA.parkings.forEach((pk) => {
        const y = this.getTerrainY(pk.centroid[0], pk.centroid[1]) + 0.5;
        const sp = this.createLabelSprite("🅿️ 停車場", "rgba(30,58,138,0.85)", "#60a5fa", 0.55);
        sp.position.set(pk.centroid[0], y + 8, pk.centroid[1]);
        this.groups.poi.add(sp);
      });
    }

    updateAnimations(dt, elapsed) {
      this.aedMarkers.forEach((sp, i) => {
        sp.position.y += Math.sin(elapsed * 2.6 + i) * 0.015;
      });
    }

    setNightTextures(isNight) {
      this.isNightMode = isNight;
      this.windowMaterials.forEach((m) => {
        m.map = isNight ? m.userData.nightTex : m.userData.dayTex;
        m.emissive = new THREE.Color(isNight ? 0x332211 : 0x000000);
        m.needsUpdate = true;
      });
    }
  }

  window.NukSceneBuilder = NukSceneBuilder;
})();
