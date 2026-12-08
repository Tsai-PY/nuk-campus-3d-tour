import json
from pathlib import Path

d = json.loads(Path(r"C:\download\nuk-campus-3d-tour\data\nuk_gis_data.json").read_text(encoding="utf-8"))
for b in d["buildings"]:
    cx, cz = b["centroid"]
    if -870 <= cx <= 560 and -420 <= cz <= 280:
        print(f"id={b['osm_id']} | name={b['name']!r} | c={b['centroid']} | h={b['height']} | pts={len(b['polygon'])}")
