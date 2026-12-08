"""
National University of Kaohsiung (國立高雄大學) — GIS & Google Satellite Pipeline
Fetches:
  1. Real OpenStreetMap Open Data (buildings, roads, lakes/wetlands, sports courts, parking, POIs)
  2. Real Copernicus/SRTM DEM elevation grid (Open-Meteo Elevation API)
  3. High-resolution Google Satellite Orthophoto via BlenderGIS TMS (pixel-aligned to 3D terrain)

Outputs:
  - data/nuk_gis_data.json
  - data/satellite_meta.json
  - assets/maps/nuk_satellite.jpg
"""

import io
import json
import math
import sys
import time
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np

BASE_DIR = Path(__file__).resolve().parent.parent
BGIS_DIR = Path(r"C:\download\nkust-first-campus-3d-tour\gis_pipeline\BlenderGIS-master")
DATA_DIR = BASE_DIR / "data"
MAPS_DIR = BASE_DIR / "assets" / "maps"
DATA_DIR.mkdir(parents=True, exist_ok=True)
MAPS_DIR.mkdir(parents=True, exist_ok=True)

sys.path.insert(0, str(BGIS_DIR))
from core.basemaps.servicesDefs import SOURCES
from core.lib import imageio

# National University of Kaohsiung (國立高雄大學) center
ORIGIN_LAT = 22.7334
ORIGIN_LON = 120.2846
M_PER_DEG_LAT = 110742.0
M_PER_DEG_LON = 111320.0 * math.cos(math.radians(ORIGIN_LAT))

# Terrain plane in Three.js: 1800m (E-W) x 1300m (N-S) centered at (0, 0)
TERRAIN_W = 1800.0
TERRAIN_D = 1300.0
TERRAIN_MIN_X = -TERRAIN_W / 2.0  # -900 m
TERRAIN_MAX_X = TERRAIN_W / 2.0   # +900 m
TERRAIN_MIN_Z = -TERRAIN_D / 2.0  # -650 m (North)
TERRAIN_MAX_Z = TERRAIN_D / 2.0   # +650 m (South)

ZOOM = 17  # ~1.1 m/pixel


def lonlat_to_local(lon: float, lat: float):
    x = (lon - ORIGIN_LON) * M_PER_DEG_LON
    z = -(lat - ORIGIN_LAT) * M_PER_DEG_LAT
    return round(x, 2), round(z, 2)


def local_to_lonlat(x: float, z: float):
    lon = ORIGIN_LON + x / M_PER_DEG_LON
    lat = ORIGIN_LAT + (-z) / M_PER_DEG_LAT
    return lon, lat


def lonlat_to_tile_float(lon: float, lat: float, z: int):
    n = 2.0 ** z
    fx = (lon + 180.0) / 360.0 * n
    lat_rad = math.radians(lat)
    fy = (1.0 - math.asinh(math.tan(lat_rad)) / math.pi) / 2.0 * n
    return fx, fy


def fetch_json_url(url: str, data: bytes = None, timeout: int = 45):
    req = urllib.request.Request(
        url,
        data=data,
        headers={"User-Agent": "NUK-3D-Campus-Tour-BlenderGIS/1.0"},
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


def fetch_osm(bbox: dict):
    s, w, n, e = bbox["south"], bbox["west"], bbox["north"], bbox["east"]
    osm_url = f"https://api.openstreetmap.org/api/0.6/map.json?bbox={w},{s},{e},{n}"
    print(f"[OSM] Querying Official OSM API: {osm_url}")
    data = fetch_json_url(osm_url, timeout=45)
    print(f"[OSM] Returned {len(data.get('elements', []))} elements!")
    return data


def fetch_dem(bbox: dict, cols: int = 24, rows: int = 16):
    s, w, n, e = bbox["south"], bbox["west"], bbox["north"], bbox["east"]
    lats, lons = [], []
    for r in range(rows):
        lat = n - (n - s) * (r / (rows - 1))
        for c in range(cols):
            lon = w + (e - w) * (c / (cols - 1))
            lats.append(round(lat, 6))
            lons.append(round(lon, 6))
    elevations = []
    for i in range(0, len(lats), 90):
        lat_s = ",".join(str(v) for v in lats[i : i + 90])
        lon_s = ",".join(str(v) for v in lons[i : i + 90])
        url = f"https://api.open-meteo.com/v1/elevation?latitude={lat_s}&longitude={lon_s}"
        try:
            res = fetch_json_url(url, timeout=25)
            elevations.extend(res.get("elevation", []))
        except Exception as exc:
            print(f"[DEM] Batch {i} fallback: {exc}")
            elevations.extend([8.0] * len(lats[i : i + 90]))
        time.sleep(0.15)
    if len(elevations) != rows * cols:
        elevations = [8.0] * (rows * cols)
    min_el, max_el = min(elevations), max(elevations)
    print(f"[DEM] Fetched {cols}x{rows} grid: min={min_el:.1f}m, max={max_el:.1f}m")
    return {
        "cols": cols,
        "rows": rows,
        "bbox": bbox,
        "min_elevation": round(min_el, 2),
        "max_elevation": round(max_el, 2),
        "elevations": [round(float(v), 2) for v in elevations],
    }


def fetch_tile(args):
    tx, ty, z = args
    google_tpl = SOURCES["GOOGLE"]["urlTemplate"].replace("http://", "https://")
    url = google_tpl.format(LAY="s", X=tx, Y=ty, Z=z)
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
        "Referer": SOURCES["GOOGLE"]["referer"],
    }
    try:
        req = urllib.request.Request(url, headers=headers)
        with urllib.request.urlopen(req, timeout=20) as resp:
            raw = resp.read()
        return tx, ty, imageio.imread(io.BytesIO(raw))[:, :, :3]
    except Exception:
        esri_tpl = SOURCES["ESRI"]["urlTemplate"]
        url2 = esri_tpl.format(LAY="World_Imagery", X=tx, Y=ty, Z=z)
        req2 = urllib.request.Request(url2, headers={"User-Agent": headers["User-Agent"]})
        with urllib.request.urlopen(req2, timeout=20) as resp:
            raw = resp.read()
        return tx, ty, imageio.imread(io.BytesIO(raw))[:, :, :3]


def fetch_satellite(bbox: dict):
    fx0, fy0 = lonlat_to_tile_float(bbox["west"], bbox["north"], ZOOM)
    fx1, fy1 = lonlat_to_tile_float(bbox["east"], bbox["south"], ZOOM)
    tx_min, tx_max = int(math.floor(fx0)), int(math.floor(fx1))
    ty_min, ty_max = int(math.floor(fy0)), int(math.floor(fy1))
    cols, rows = tx_max - tx_min + 1, ty_max - ty_min + 1
    print(f"[Satellite] Downloading {cols}x{rows} = {cols * rows} Google Satellite tiles at Z={ZOOM}...")

    jobs = [(tx, ty, ZOOM) for ty in range(ty_min, ty_max + 1) for tx in range(tx_min, tx_max + 1)]
    mosaic = np.zeros((rows * 256, cols * 256, 3), dtype=np.uint8)
    with ThreadPoolExecutor(max_workers=8) as pool:
        for tx, ty, img in pool.map(fetch_tile, jobs):
            r, c = ty - ty_min, tx - tx_min
            mosaic[r * 256 : (r + 1) * 256, c * 256 : (c + 1) * 256, :] = img

    px_l = int(round((fx0 - tx_min) * 256))
    px_r = int(round((fx1 - tx_min) * 256))
    px_t = int(round((fy0 - ty_min) * 256))
    px_b = int(round((fy1 - ty_min) * 256))
    cropped = mosaic[px_t:px_b, px_l:px_r, :]

    out_img = MAPS_DIR / "nuk_satellite.jpg"
    imageio.imwrite(str(out_img), cropped, quality=88)
    print(f"[Satellite] Saved {out_img} ({cropped.shape[1]}x{cropped.shape[0]} px, {out_img.stat().st_size / 1024:.1f} KB)")
    return {
        "source": "Google Satellite (BlenderGIS TMS)",
        "zoom": ZOOM,
        "width_px": int(cropped.shape[1]),
        "height_px": int(cropped.shape[0]),
        "terrain_bounds_m": {
            "min_x": TERRAIN_MIN_X,
            "max_x": TERRAIN_MAX_X,
            "min_z": TERRAIN_MIN_Z,
            "max_z": TERRAIN_MAX_Z,
        },
        "wgs84_bounds": bbox,
    }


def parse_height(tags: dict) -> float:
    if "height" in tags:
        try:
            return max(3.5, float(str(tags["height"]).lower().replace("m", "").strip()))
        except ValueError:
            pass
    if "building:levels" in tags:
        try:
            return max(4.0, float(tags["building:levels"]) * 3.8)
        except ValueError:
            pass
    btype = tags.get("building", "yes")
    if btype in ("university", "college", "school", "public"):
        return 19.0
    if btype in ("dormitory", "apartments"):
        return 21.0
    return 14.0


def process_osm(osm_raw: dict):
    nodes = {}
    for el in osm_raw.get("elements", []):
        if el.get("type") == "node":
            nodes[el["id"]] = (el["lon"], el["lat"], el.get("tags", {}))

    buildings, roads, waters, leisures, parkings, pois = [], [], [], [], [], []
    for el in osm_raw.get("elements", []):
        etype = el.get("type")
        tags = el.get("tags", {})
        if etype == "node" and tags:
            name = tags.get("name") or tags.get("name:zh") or tags.get("name:en")
            if name or tags.get("amenity") or tags.get("tourism"):
                x, z = lonlat_to_local(el["lon"], el["lat"])
                if TERRAIN_MIN_X <= x <= TERRAIN_MAX_X and TERRAIN_MIN_Z <= z <= TERRAIN_MAX_Z:
                    pois.append({"id": el["id"], "name": name or tags.get("amenity") or tags.get("tourism"), "x": x, "z": z, "lat": el["lat"], "lon": el["lon"], "tags": tags})
            continue
        if etype != "way":
            continue
        coords, latlons = [], []
        for nid in el.get("nodes", []):
            if nid in nodes:
                lon, lat, _ = nodes[nid]
                x, z = lonlat_to_local(lon, lat)
                coords.append([x, z])
                latlons.append([round(lat, 6), round(lon, 6)])
        if len(coords) < 2:
            continue
        cx = round(sum(p[0] for p in coords) / len(coords), 2)
        cz = round(sum(p[1] for p in coords) / len(coords), 2)
        clat = round(sum(p[0] for p in latlons) / len(latlons), 6)
        clon = round(sum(p[1] for p in latlons) / len(latlons), 6)

        if "building" in tags and len(coords) >= 3:
            if TERRAIN_MIN_X <= cx <= TERRAIN_MAX_X and TERRAIN_MIN_Z <= cz <= TERRAIN_MAX_Z:
                buildings.append({
                    "osm_id": el["id"],
                    "name": tags.get("name") or tags.get("name:zh") or tags.get("name:en") or "",
                    "building_type": tags.get("building", "yes"),
                    "levels": tags.get("building:levels", ""),
                    "height": round(parse_height(tags), 2),
                    "centroid": [cx, cz],
                    "lat": clat,
                    "lon": clon,
                    "polygon": coords,
                    "tags": tags,
                })
        elif "highway" in tags:
            pts = [p for p in coords if TERRAIN_MIN_X <= p[0] <= TERRAIN_MAX_X and TERRAIN_MIN_Z <= p[1] <= TERRAIN_MAX_Z]
            if len(pts) >= 2:
                roads.append({"osm_id": el["id"], "name": tags.get("name", ""), "highway": tags.get("highway"), "points": pts})
        elif (tags.get("natural") == "water" or "water" in tags) and len(coords) >= 3:
            if TERRAIN_MIN_X <= cx <= TERRAIN_MAX_X and TERRAIN_MIN_Z <= cz <= TERRAIN_MAX_Z:
                waters.append({"osm_id": el["id"], "name": tags.get("name", "校園湖泊"), "centroid": [cx, cz], "polygon": coords})
        elif "leisure" in tags and len(coords) >= 3:
            if TERRAIN_MIN_X <= cx <= TERRAIN_MAX_X and TERRAIN_MIN_Z <= cz <= TERRAIN_MAX_Z:
                leisures.append({"osm_id": el["id"], "name": tags.get("name", ""), "leisure": tags.get("leisure"), "sport": tags.get("sport", ""), "centroid": [cx, cz], "polygon": coords})
        elif tags.get("amenity") == "parking" and len(coords) >= 3:
            if TERRAIN_MIN_X <= cx <= TERRAIN_MAX_X and TERRAIN_MIN_Z <= cz <= TERRAIN_MAX_Z:
                parkings.append({"osm_id": el["id"], "name": tags.get("name", ""), "centroid": [cx, cz], "polygon": coords})

    return {"buildings": buildings, "roads": roads, "waters": waters, "leisures": leisures, "parkings": parkings, "pois": pois}


def main():
    west_lon, north_lat = local_to_lonlat(TERRAIN_MIN_X, TERRAIN_MIN_Z)
    east_lon, south_lat = local_to_lonlat(TERRAIN_MAX_X, TERRAIN_MAX_Z)
    bbox = {
        "north": round(north_lat, 6),
        "south": round(south_lat, 6),
        "west": round(west_lon, 6),
        "east": round(east_lon, 6),
    }
    print(f"[NUK] Exact terrain WGS84 bbox: {bbox}")

    osm_raw = fetch_osm(bbox)
    dem = fetch_dem(bbox)
    sat_meta = fetch_satellite(bbox)
    (DATA_DIR / "satellite_meta.json").write_text(json.dumps(sat_meta, ensure_ascii=False, indent=2), encoding="utf-8")

    parsed = process_osm(osm_raw)
    out = {
        "meta": {
            "campus": "國立高雄大學",
            "campus_en": "National University of Kaohsiung (NUK)",
            "origin": {"lat": ORIGIN_LAT, "lon": ORIGIN_LON},
            "bbox": bbox,
            "local_bounds": {
                "min_x": TERRAIN_MIN_X,
                "max_x": TERRAIN_MAX_X,
                "min_z": TERRAIN_MIN_Z,
                "max_z": TERRAIN_MAX_Z,
            },
        },
        "dem": dem,
        **parsed,
    }
    (DATA_DIR / "nuk_gis_data.json").write_text(json.dumps(out, ensure_ascii=False), encoding="utf-8")
    print(
        f"[Done] Saved nuk_gis_data.json\n"
        f"  Buildings : {len(parsed['buildings'])}\n"
        f"  Roads     : {len(parsed['roads'])}\n"
        f"  Waters    : {len(parsed['waters'])}\n"
        f"  Leisures  : {len(parsed['leisures'])}\n"
        f"  Parkings  : {len(parsed['parkings'])}\n"
        f"  POIs      : {len(parsed['pois'])}"
    )


if __name__ == "__main__":
    main()
