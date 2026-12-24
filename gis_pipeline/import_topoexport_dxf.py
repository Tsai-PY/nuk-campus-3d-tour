#!/usr/bin/env python3
"""
TopoExport 2D/3D Binary DXF Importer for National University of Kaohsiung (NUK) 3D Campus Tour.

Reads:
  - assets/dxf/topoexport_2D_vectorial.dxf
  - assets/dxf/topoexport_3D_modeling.dxf
  - data/nuk_campus_bundle.json (for sub-meter georeference alignment to NUK local origin)

Outputs:
  - data/nuk_dxf_layers.js  (window.NUK_DXF_DATA — zero-backend static JS bundle)
"""

import json
import math
import statistics
import struct
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DXF_2D = ROOT / "assets" / "dxf" / "topoexport_2D_vectorial.dxf"
DXF_3D = ROOT / "assets" / "dxf" / "topoexport_3D_modeling.dxf"
NUK_JSON = ROOT / "data" / "nuk_campus_bundle.json"
OUT_JS = ROOT / "data" / "nuk_dxf_layers.js"


def read_binary_dxf_pairs(data: bytes):
    if not data.startswith(b"AutoCAD Binary DXF\r\n\x1a\x00"):
        raise ValueError("Expected AutoCAD Binary DXF file")
    pos = 22
    n = len(data)
    two_byte_code = (data[pos:pos + 2] == b"\x00\x00" and data[pos + 2:pos + 9] == b"SECTION")

    def read_cstr(p: int):
        end = data.index(b"\x00", p)
        return data[p:end].decode("utf-8", errors="replace"), end + 1

    while pos < n:
        if two_byte_code:
            code = struct.unpack_from("<h", data, pos)[0]
            pos += 2
        else:
            b0 = data[pos]
            pos += 1
            if b0 == 255:
                code = struct.unpack_from("<h", data, pos)[0]
                pos += 2
            else:
                code = b0

        if (
            (0 <= code <= 9)
            or (100 <= code <= 105)
            or (300 <= code <= 309)
            or (320 <= code <= 369)
            or (390 <= code <= 399)
            or (410 <= code <= 419)
            or (430 <= code <= 439)
            or (470 <= code <= 479)
            or (480 <= code <= 481)
            or code in (999, 1000, 1001, 1002, 1003, 1005)
        ):
            val, pos = read_cstr(pos)
        elif (
            (10 <= code <= 59)
            or (110 <= code <= 149)
            or (210 <= code <= 239)
            or (460 <= code <= 469)
            or (1010 <= code <= 1059)
        ):
            val = struct.unpack_from("<d", data, pos)[0]
            pos += 8
        elif (
            (60 <= code <= 79)
            or (170 <= code <= 179)
            or (270 <= code <= 289)
            or (370 <= code <= 389)
            or (400 <= code <= 409)
            or (1060 <= code <= 1070)
        ):
            val = struct.unpack_from("<h", data, pos)[0]
            pos += 2
        elif (90 <= code <= 99) or (420 <= code <= 429) or (440 <= code <= 459) or code == 1071:
            val = struct.unpack_from("<i", data, pos)[0]
            pos += 4
        elif 160 <= code <= 169:
            val = struct.unpack_from("<q", data, pos)[0]
            pos += 8
        elif 290 <= code <= 299:
            val = data[pos]
            pos += 1
        elif (310 <= code <= 319) or code == 1004:
            blen = data[pos]
            pos += 1
            val = data[pos:pos + blen]
            pos += blen
        else:
            val, pos = read_cstr(pos)

        yield code, val
        if code == 0 and val == "EOF":
            break


def parse_2d_dxf(path: Path):
    data = path.read_bytes()
    in_ent = False
    expect_sec = False
    cur = None

    buildings_2d = []
    texts_area = []
    texts_height = []
    roads_axes = []
    contours_5m = []

    def flush():
        nonlocal cur
        if not cur:
            return
        etype = cur["type"]
        layer = cur.get("layer", "")
        if etype == "LWPOLYLINE" and len(cur["xs"]) >= 2:
            pts = list(zip(cur["xs"], cur["ys"]))
            if layer == "TPX_BUILDINGS" and len(pts) >= 3:
                buildings_2d.append(pts)
            elif layer == "TPX_ROADS_AXES":
                roads_axes.append(pts)
            elif layer == "TPX_CONTOUR_LINES_5M":
                contours_5m.append(pts)
        elif etype == "TEXT" and "text" in cur:
            rec = {"x": cur.get("x", 0.0), "y": cur.get("y", 0.0), "text": cur["text"]}
            if layer == "TPX_BUILDING_AREAS_TEXT":
                texts_area.append(rec)
            elif layer == "TPX_BUILDING_HEIGHTS_TEXT":
                texts_height.append(rec)

    for code, val in read_binary_dxf_pairs(data):
        if code == 0 and val == "SECTION":
            expect_sec = True
            continue
        if expect_sec and code == 2:
            in_ent = (val == "ENTITIES")
            expect_sec = False
            continue
        if code == 0 and val == "ENDSEC":
            flush()
            cur = None
            in_ent = False
            continue
        if not in_ent:
            continue
        if code == 0:
            flush()
            cur = {"type": val, "xs": [], "ys": []}
        elif cur is not None:
            if code == 8:
                cur["layer"] = val
            elif code == 1:
                cur["text"] = val
            elif code == 10:
                if cur["type"] == "LWPOLYLINE":
                    cur["xs"].append(float(val))
                else:
                    cur["x"] = float(val)
            elif code == 20:
                if cur["type"] == "LWPOLYLINE":
                    cur["ys"].append(float(val))
                else:
                    cur["y"] = float(val)

    return {
        "buildings_2d": buildings_2d,
        "texts_area": texts_area,
        "texts_height": texts_height,
        "roads_axes": roads_axes,
        "contours_5m": contours_5m,
    }


def parse_3d_dxf(path: Path):
    data = path.read_bytes()
    in_ent = False
    expect_sec = False

    meshes_by_layer = {}
    trees = []
    contours_3d = []

    cur_type = None
    cur_layer = None
    verts = []
    faces_raw = []
    in_verts = False
    in_faces = False
    vx = vy = vz = None

    # For POLYLINE -> VERTEX -> SEQEND
    in_poly = False
    poly_layer = None
    poly_pts = []

    # For INSERT
    ins_x = ins_y = ins_z = 0.0
    ins_scale = 1.0

    def triangulate_faces(raw_list):
        tris = []
        idx = 0
        L = len(raw_list)
        while idx < L:
            k = raw_list[idx]
            idx += 1
            if k >= 3 and idx + k <= L:
                v0 = raw_list[idx]
                for j in range(1, k - 1):
                    tris.extend((v0, raw_list[idx + j], raw_list[idx + j + 1]))
            idx += k
        return tris

    def flush():
        nonlocal cur_type, cur_layer, verts, faces_raw, ins_x, ins_y, ins_z, ins_scale
        if cur_type == "MESH" and verts:
            tris = triangulate_faces(faces_raw)
            if tris:
                meshes_by_layer.setdefault(cur_layer or "(none)", []).append((verts, tris))
        elif cur_type == "INSERT" and cur_layer == "TPX_VEGETATION_TREES_INDIVIDUAL":
            trees.append((ins_x, ins_y, ins_z, ins_scale))

    for code, val in read_binary_dxf_pairs(data):
        if code == 0 and val == "SECTION":
            expect_sec = True
            continue
        if expect_sec and code == 2:
            in_ent = (val == "ENTITIES")
            expect_sec = False
            continue
        if code == 0 and val == "ENDSEC":
            flush()
            cur_type = None
            in_ent = False
            continue
        if not in_ent:
            continue

        if code == 0:
            if val == "VERTEX":
                if in_poly:
                    poly_pts.append([0.0, 0.0, 0.0])
                continue
            if val == "SEQEND":
                if in_poly and poly_layer == "TPX_TERRAIN_CONTOUR_LINES" and len(poly_pts) >= 2:
                    contours_3d.append(poly_pts)
                in_poly = False
                poly_layer = None
                poly_pts = []
                continue

            flush()
            cur_type = val
            cur_layer = None
            verts = []
            faces_raw = []
            in_verts = False
            in_faces = False
            vx = vy = vz = None
            ins_x = ins_y = ins_z = 0.0
            ins_scale = 1.0
            if val == "POLYLINE":
                in_poly = True
                poly_layer = None
                poly_pts = []
            continue

        if in_poly:
            if not poly_pts:
                if code == 8:
                    poly_layer = val
            else:
                if code == 10:
                    poly_pts[-1][0] = float(val)
                elif code == 20:
                    poly_pts[-1][1] = float(val)
                elif code == 30:
                    poly_pts[-1][2] = float(val)
            continue

        if cur_type == "MESH":
            if code == 8:
                cur_layer = val
            elif code == 92:
                in_verts = True
                in_faces = False
            elif code == 93:
                in_verts = False
                in_faces = True
            elif code in (94, 95, 96):
                in_verts = False
                in_faces = False
            elif in_verts:
                if code == 10:
                    vx = float(val)
                elif code == 20:
                    vy = float(val)
                elif code == 30:
                    vz = float(val)
                    verts.append((vx, vy, vz))
            elif in_faces and code == 90:
                faces_raw.append(int(val))
        elif cur_type == "INSERT":
            if code == 8:
                cur_layer = val
            elif code == 10:
                ins_x = float(val)
            elif code == 20:
                ins_y = float(val)
            elif code == 30:
                ins_z = float(val)
            elif code == 41:
                ins_scale = float(val)

    return {
        "meshes_by_layer": meshes_by_layer,
        "trees": trees,
        "contours_3d": contours_3d,
    }


def compute_alignment(dxf_2d_blds, nuk_data):
    """Compute robust median (ox, oz) aligning DXF (x, y) -> NUK (x = dxf_x + ox, z = -dxf_y + oz)."""
    dxf_centers = [
        (sum(p[0] for p in pts) / len(pts), sum(p[1] for p in pts) / len(pts))
        for pts in dxf_2d_blds
    ]
    nuk_blds = [b for b in nuk_data["buildings"] if b.get("polygon")]

    # Initial coarse alignment from exact anchor buildings (理學院, 行政大樓, 警衛室)
    anchor_names = {"理學院", "行政大樓", "國立高雄大學警衛室"}
    coarse_ox, coarse_oz = -133.96, 250.50

    # Refine with all OSM-real buildings within 6m of coarse alignment
    dxs = []
    dzs = []
    for nb in nuk_blds:
        if nb.get("osm_id", 0) <= 0:
            continue
        pts = nb["polygon"]
        ncx = sum(p[0] for p in pts) / len(pts)
        ncz = sum(p[1] for p in pts) / len(pts)
        best = None
        for dcx, dcy in dxf_centers:
            ex = (dcx + coarse_ox) - ncx
            ez = (-dcy + coarse_oz) - ncz
            dist = math.hypot(ex, ez)
            if dist < 5.0 and (best is None or dist < best[0]):
                best = (dist, ncx - dcx, ncz + dcy, nb.get("name"))
        if best is not None:
            dxs.append(best[1])
            dzs.append(best[2])
            weight = 3 if best[3] in anchor_names else 1
            for _ in range(weight - 1):
                dxs.append(best[1])
                dzs.append(best[2])

    ox = statistics.median(dxs) if dxs else coarse_ox
    oz = statistics.median(dzs) if dzs else coarse_oz
    print(f"[ALIGN] Refined using {len(dxs)} weighted control points -> ox={ox:.3f}, oz={oz:.3f}")
    return ox, oz


def merge_meshes(mesh_list, ox, oz, z_base):
    """Merge multiple (verts, tris) into one flat BufferGeometry-friendly dict: {v: [x,y,z,...], i: [i0,i1,i2,...]}."""
    flat_v = []
    flat_i = []
    offset = 0
    for verts, tris in mesh_list:
        for x, y, z in verts:
            nx = round(x + ox, 2)
            ny = round(z - z_base, 2)
            nz = round(-y + oz, 2)
            flat_v.extend((nx, ny, nz))
        for idx in tris:
            flat_i.append(idx + offset)
        offset += len(verts)
    return {"v": flat_v, "i": flat_i}


def main():
    print("[1/4] Parsing 2D & 3D TopoExport DXF...")
    d2 = parse_2d_dxf(DXF_2D)
    d3 = parse_3d_dxf(DXF_3D)
    nuk = json.loads(NUK_JSON.read_text(encoding="utf-8"))

    print("[2/4] Computing sub-meter georeference alignment to NUK...")
    ox, oz = compute_alignment(d2["buildings_2d"], nuk)

    # Determine DXF terrain baseline elevation (lowest terrain Z)
    terrain_meshes = d3["meshes_by_layer"].get("TPX_TERRAIN_TERRAIN_MESH", [])
    z_vals = [v[2] for verts, _ in terrain_meshes for v in verts]
    z_base = min(z_vals) if z_vals else 1.09
    z_max = max(z_vals) if z_vals else 9.33
    print(f"[TERRAIN] DXF terrain Z range: [{z_base:.2f}, {z_max:.2f}] m")

    # Build individual 3D DXF building entries (matching nearest height/area texts and NUK building metadata)
    print("[3/4] Assembling 36 DXF 3D buildings, roofs, roads, greens, waters, contours & 1,487 trees...")
    bld_meshes = d3["meshes_by_layer"].get("TPX_BUILDINGS", [])
    roof_meshes = d3["meshes_by_layer"].get("TPX_ROOFS", [])

    nuk_blds = nuk.get("buildings", [])
    dxf_buildings = []
    replaced_nuk_ids = []

    for idx, (b_verts, b_tris) in enumerate(bld_meshes):
        r_verts, r_tris = roof_meshes[idx] if idx < len(roof_meshes) else ([], [])
        xs = [v[0] for v in b_verts]
        ys = [v[1] for v in b_verts]
        zs = [v[2] for v in b_verts]
        cx_dxf = (min(xs) + max(xs)) / 2.0
        cy_dxf = (min(ys) + max(ys)) / 2.0
        cx_nuk = round(cx_dxf + ox, 2)
        cz_nuk = round(-cy_dxf + oz, 2)
        min_z = min(zs)
        max_z = max(zs)
        height_m = round(max_z - min_z, 1)

        # Nearest area & height text from 2D DXF
        area_txt = ""
        best_ad = 40.0
        for t in d2["texts_area"]:
            d = math.hypot(t["x"] - cx_dxf, t["y"] - cy_dxf)
            if d < best_ad:
                best_ad = d
                area_txt = t["text"]

        height_txt = ""
        best_hd = 40.0
        for t in d2["texts_height"]:
            d = math.hypot(t["x"] - cx_dxf, t["y"] - cy_dxf)
            if d < best_hd:
                best_hd = d
                height_txt = t["text"]

        # Match to NUK building for name/info card integration
        matched_nuk = None
        best_nd = 28.0
        for nb in nuk_blds:
            nc = nb.get("centroid")
            if not nc:
                continue
            d = math.hypot(nc[0] - cx_nuk, nc[1] - cz_nuk)
            if d < best_nd:
                best_nd = d
                matched_nuk = nb

        nuk_osm_id = None
        name = f"DXF 實測建物 #{idx + 1}"
        en = "TopoExport 3D CAD Building"
        desc = f"來自 TopoExport 2D/3D DXF 實測模型（高度 {height_txt or f'{height_m} m'}，面積 {area_txt or '—'}）。"
        is_campus = False
        code = ""
        zone = "dxf"

        if matched_nuk is not None:
            nuk_osm_id = matched_nuk.get("osm_id")
            if nuk_osm_id is not None and nuk_osm_id not in replaced_nuk_ids:
                replaced_nuk_ids.append(nuk_osm_id)
            name = matched_nuk.get("name", name)
            en = matched_nuk.get("en", en)
            desc = matched_nuk.get("desc", desc)
            is_campus = bool(matched_nuk.get("is_campus", False))
            code = matched_nuk.get("code", "")
            zone = matched_nuk.get("zone", "context")

        # Scale height if TopoExport defaulted a major NUK campus building to 6m
        y_scale = 1.0
        if matched_nuk is not None and is_campus and height_m <= 6.5 and (matched_nuk.get("height") or 0) > 10.0:
            target_h = float(matched_nuk["height"])
            y_scale = target_h / max(1.0, height_m)
            height_m = round(target_h, 1)
            height_txt = f"H {height_m} m"

        # Store local-relative Y (relative to building min_z so scene_builder can clamp to NUK DEM cleanly!)
        wall_v = []
        for x, y, z in b_verts:
            wall_v.extend((round(x + ox, 2), round((z - min_z) * y_scale, 2), round(-y + oz, 2)))
        roof_v = []
        for x, y, z in r_verts:
            roof_v.extend((round(x + ox, 2), round((z - min_z) * y_scale, 2), round(-y + oz, 2)))

        dxf_buildings.append({
            "id": idx + 1,
            "nuk_osm_id": nuk_osm_id,
            "name": name,
            "en": en,
            "code": code,
            "zone": zone,
            "is_campus": is_campus,
            "desc": desc,
            "centroid": [cx_nuk, cz_nuk],
            "height": height_m,
            "height_label": height_txt or f"H {height_m} m",
            "area_label": area_txt,
            "wall": {"v": wall_v, "i": b_tris},
            "roof": {"v": roof_v, "i": r_tris},
        })

    # Merged draped 3D layers
    roads_mesh = merge_meshes(d3["meshes_by_layer"].get("TPX_ROADS_HATCH", []), ox, oz, z_base)
    greens_mesh = merge_meshes(d3["meshes_by_layer"].get("TPX_VEGETATION_GREEN_SPACES_HATCH", []), ox, oz, z_base)
    waters_mesh = merge_meshes(d3["meshes_by_layer"].get("TPX_WATERWAYS_HATCH", []), ox, oz, z_base)
    terrain_mesh = merge_meshes(terrain_meshes, ox, oz, z_base)

    # 1,487 individual trees: flat [x, z, scale, ...]
    trees_flat = []
    for tx, ty, tz, tscale in d3["trees"]:
        trees_flat.extend((round(tx + ox, 2), round(-ty + oz, 2), round(max(0.6, min(1.8, tscale)), 2)))

    # 5m Contour lines (from 3D polylines)
    contours_out = []
    for pts in d3["contours_3d"]:
        flat = []
        for x, y, z in pts:
            flat.extend((round(x + ox, 2), round(-y + oz, 2)))
        if len(flat) >= 4:
            contours_out.append(flat)

    # 2D Road axes polylines for CAD Vector mode
    road_axes_out = []
    for pts in d2["roads_axes"]:
        flat = []
        for x, y in pts:
            flat.extend((round(x + ox, 2), round(-y + oz, 2)))
        if len(flat) >= 4:
            road_axes_out.append(flat)

    # DXF coverage frame in NUK local coordinates
    frame = {
        "min_x": round(0.0 + ox, 2),
        "max_x": round(792.14 + ox, 2),
        "min_z": round(-787.67 + oz, 2),
        "max_z": round(0.0 + oz, 2),
    }

    payload = {
        "meta": {
            "source": "TopoExport 2D Vectorial + 3D Modeling DXF (AC1024)",
            "alignment": {"ox": round(ox, 3), "oz": round(oz, 3), "z_base": round(z_base, 3)},
            "frame": frame,
            "stats": {
                "buildings": len(dxf_buildings),
                "trees": len(d3["trees"]),
                "road_tris": len(roads_mesh["i"]) // 3,
                "green_tris": len(greens_mesh["i"]) // 3,
                "water_tris": len(waters_mesh["i"]) // 3,
                "contours": len(contours_out),
            },
        },
        "replaced_nuk_osm_ids": replaced_nuk_ids,
        "buildings": dxf_buildings,
        "roads_mesh": roads_mesh,
        "greens_mesh": greens_mesh,
        "waters_mesh": waters_mesh,
        "terrain_mesh": terrain_mesh,
        "trees": trees_flat,
        "contours": contours_out,
        "road_axes": road_axes_out,
    }

    print(f"[4/4] Writing {OUT_JS}...")
    js_str = "window.NUK_DXF_DATA = " + json.dumps(payload, ensure_ascii=False, separators=(",", ":")) + ";\n"
    OUT_JS.write_text(js_str, encoding="utf-8")
    size_kb = OUT_JS.stat().st_size / 1024.0
    print(f"[DONE] Generated {OUT_JS.name}: {size_kb:.1f} KB")
    print(f"       Buildings: {len(dxf_buildings)} (matched {len(replaced_nuk_ids)} NUK buildings)")
    print(f"       Trees: {len(d3['trees'])} | Roads tris: {len(roads_mesh['i'])//3} | Greens tris: {len(greens_mesh['i'])//3} | Waters tris: {len(waters_mesh['i'])//3}")
    for b in dxf_buildings:
        if b["is_campus"]:
            print(f"       [CAMPUS MATCH] #{b['id']} {b['name']} ({b['code']}) @ {b['centroid']} {b['height_label']} {b['area_label']}")


if __name__ == "__main__":
    main()
