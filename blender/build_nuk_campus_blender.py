"""
Blender / BlenderGIS 3D Scene Builder for National University of Kaohsiung (國立高雄大學)
Usage:
  blender --background --python blender/build_nuk_campus_blender.py
"""

import json
from pathlib import Path

try:
    import bpy
    import bmesh
except ImportError:
    raise SystemExit("Run inside Blender: blender --background --python blender/build_nuk_campus_blender.py")

ROOT = Path(__file__).resolve().parent.parent
BUNDLE_PATH = ROOT / "data" / "nuk_campus_bundle.json"
OUT_BLEND = Path(__file__).resolve().parent / "nuk_campus.blend"
OUT_GLB = Path(__file__).resolve().parent / "nuk_campus.glb"


def main():
    data = json.loads(BUNDLE_PATH.read_text(encoding="utf-8"))
    bpy.ops.wm.read_factory_settings(use_empty=True)

    col_terrain = bpy.data.collections.new("NUK_DEM_Terrain")
    col_bld = bpy.data.collections.new("NUK_Buildings")
    bpy.context.scene.collection.children.link(col_terrain)
    bpy.context.scene.collection.children.link(col_bld)

    # Google Satellite material
    sat_path = ROOT / "assets" / "maps" / "nuk_satellite.jpg"
    mat_sat = bpy.data.materials.new("NUK_Google_Satellite")
    mat_sat.use_nodes = True
    bsdf = mat_sat.node_tree.nodes.get("Principled BSDF")
    if sat_path.exists():
        tex = mat_sat.node_tree.nodes.new("ShaderNodeTexImage")
        tex.image = bpy.data.images.load(str(sat_path))
        mat_sat.node_tree.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])

    mat_wall = bpy.data.materials.new("NUK_Building_Wall")
    mat_wall.use_nodes = True
    mat_wall.node_tree.nodes.get("Principled BSDF").inputs["Base Color"].default_value = (0.83, 0.65, 0.52, 1.0)

    # Build DEM Terrain (1800m x 1300m)
    dem = data["dem"]
    cols, rows, elevs, min_el = dem["cols"], dem["rows"], dem["elevations"], dem["min_elevation"]
    mesh = bpy.data.meshes.new("NUK_Terrain")
    bm = bmesh.new()
    grid = []
    for r in range(rows):
        row_v = []
        z3 = -650.0 + 1300.0 * (r / (rows - 1))
        for c in range(cols):
            x3 = -900.0 + 1800.0 * (c / (cols - 1))
            h = (elevs[r * cols + c] - min_el) * 0.35
            row_v.append(bm.verts.new((x3, -z3, h)))
        grid.append(row_v)
    for r in range(rows - 1):
        for c in range(cols - 1):
            bm.faces.new((grid[r][c], grid[r][c + 1], grid[r + 1][c + 1], grid[r + 1][c]))
    uv_layer = bm.loops.layers.uv.new("UVMap")
    for f in bm.faces:
        for lp in f.loops:
            lp[uv_layer].uv = ((lp.vert.co.x + 900.0) / 1800.0, 1.0 - ((-lp.vert.co.y) + 650.0) / 1300.0)
    bm.to_mesh(mesh)
    bm.free()
    t_obj = bpy.data.objects.new("NUK_Terrain", mesh)
    t_obj.data.materials.append(mat_sat)
    col_terrain.objects.link(t_obj)

    # Extrude buildings with satellite roof UVs
    for idx, b in enumerate(data["buildings"]):
        pts = b["polygon"][:-1] if b["polygon"][0] == b["polygon"][-1] else b["polygon"]
        if len(pts) < 3:
            continue
        m = bpy.data.meshes.new(b["name"] or f"Bld_{idx}")
        bm = bmesh.new()
        try:
            f = bm.faces.new([bm.verts.new((p[0], -p[1], 0.0)) for p in pts])
            bmesh.ops.recalc_face_normals(bm, faces=[f])
            ext = bmesh.ops.extrude_face_region(bm, geom=[f])
            top_v = [g for g in ext["geom"] if isinstance(g, bmesh.types.BMVert)]
            bmesh.ops.translate(bm, verts=top_v, vec=(0.0, 0.0, b.get("height", 16.0)))
        except Exception:
            bm.free()
            continue
        uv = bm.loops.layers.uv.new("UVMap")
        for fc in bm.faces:
            if fc.normal.z > 0.5:
                fc.material_index = 1
            for lp in fc.loops:
                lp[uv].uv = ((lp.vert.co.x + 900.0) / 1800.0, 1.0 - ((-lp.vert.co.y) + 650.0) / 1300.0)
        bm.to_mesh(m)
        bm.free()
        obj = bpy.data.objects.new(b["name"] or f"Bld_{idx}", m)
        obj.data.materials.append(mat_wall)
        obj.data.materials.append(mat_sat)
        col_bld.objects.link(obj)

    bpy.ops.wm.save_as_mainfile(filepath=str(OUT_BLEND))
    bpy.ops.export_scene.gltf(filepath=str(OUT_GLB), export_format="GLB")
    print(f"[Done] Saved {OUT_BLEND} and {OUT_GLB}")


if __name__ == "__main__":
    main()
