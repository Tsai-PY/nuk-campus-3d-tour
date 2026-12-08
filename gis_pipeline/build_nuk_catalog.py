"""
National University of Kaohsiung (國立高雄大學) — GIS Data Fusion & Catalog Builder
Fuses OpenStreetMap + Copernicus/SRTM DEM + Google Satellite Orthophoto + Both Official NUK Campus Maps.

Outputs:
  - data/nuk_campus_bundle.json
  - data/nuk_campus_bundle.js  (window.NUK_CAMPUS_DATA)
"""

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "data"
GIS_PATH = DATA_DIR / "nuk_gis_data.json"

BUILDING_META = {
    "行政大樓": {
        "code": "行政",
        "en": "Administration Building",
        "zone": "central",
        "zone_label": "中央行政與核心區",
        "floors": "地上 6 層",
        "height": 22.8,
        "color": "#d6a47c",
        "roof_color": "#7c5a3e",
        "desc": "國立高雄大學校級行政中樞，面向中央迎賓草坪與高雄大學路正門，周邊設有提款機($)、公共自行車(U)、停車場(P)與公共藝術。",
    },
    "理學院": {
        "code": "理院",
        "en": "College of Science",
        "zone": "east",
        "zone_label": "東側教學與景觀區",
        "floors": "地上 6 層",
        "height": 22.8,
        "color": "#d9a07b",
        "roof_color": "#7a5138",
        "desc": "高雄大學最具代表性的歐式雙塔中庭建築，涵蓋應用數學、應用化學、應用物理與生命科學等系所，東側緊鄰東湖與歐式廣場，設有 AED 設置點。",
    },
    "工學院": {
        "code": "工院",
        "en": "College of Engineering & IAIC",
        "zone": "west",
        "zone_label": "西側工學與綜合教學區",
        "floors": "地上 6 層",
        "height": 22.8,
        "color": "#d69b7a",
        "roof_color": "#7a4d36",
        "desc": "位於大學西路側之工學院與產學育成中心(IAIC)，涵蓋電機、資訊、土木、化學與材料等工程系所，設有 AED、提款機($)與公共自行車(U)。",
    },
    "綜合大樓": {
        "code": "綜一",
        "en": "General Teaching Building I (綜合第一教學大樓)",
        "zone": "west",
        "zone_label": "西側工學與綜合教學區",
        "floors": "地上 4 層",
        "height": 16.5,
        "color": "#d2a679",
        "roof_color": "#755739",
        "desc": "綜合第一教學大樓，提供全校共同課程大型教室、演講廳與餐廳商店，東鄰網球場與籃球場。",
    },
    "運動健康休閒大樓": {
        "code": "體健",
        "en": "Sports, Health & Leisure Building (Swimming Pool)",
        "zone": "west",
        "zone_label": "西側運動與宿舍生活區",
        "floors": "地上 3 層",
        "height": 13.5,
        "color": "#5ba4cf",
        "roof_color": "#2b5f82",
        "desc": "體育健康休閒多功能教學大樓，設有標準室內溫水游泳池(S)、健身房、羽球館與 AED 設置點。",
    },
    "學生活動中心": {
        "code": "學活",
        "en": "Student Activity Center",
        "zone": "central",
        "zone_label": "中央行政與核心區",
        "floors": "地上 3 層",
        "height": 14.0,
        "color": "#e08e6d",
        "roof_color": "#824932",
        "desc": "學生社團、展演與校園美食中心，北鄰高雄大學濕地與生態湖，設有餐廳商店、AED 與公共自行車(U)。",
    },
    "高大風雨球場": {
        "code": "洪川",
        "en": "Hung Szu-Chuan Sports Plaza (洪四川運動廣場)",
        "zone": "west",
        "zone_label": "西側運動與宿舍生活區",
        "floors": "挑高風雨球場",
        "height": 12.0,
        "color": "#38bdf8",
        "roof_color": "#0369a1",
        "desc": "洪四川運動廣場（高大風雨球場），位於大學南路與群賢路旁，提供全天候球類運動場地並設有 AED 與公共自行車(U)。",
    },
    "學生宿舍1(男宿)": {
        "code": "學一",
        "en": "Student Dormitory I (Male)",
        "zone": "west",
        "zone_label": "西側運動與宿舍生活區",
        "floors": "地上 6 層",
        "height": 22.0,
        "color": "#c99b72",
        "roof_color": "#755336",
        "desc": "學生第一宿舍，鄰近勤樸路、田徑場、排球場與宿舍餐廳。",
    },
    "學生宿舍1(女宿)": {
        "code": "學一",
        "en": "Student Dormitory I (Female)",
        "zone": "west",
        "zone_label": "西側運動與宿舍生活區",
        "floors": "地上 6 層",
        "height": 22.0,
        "color": "#c99b72",
        "roof_color": "#755336",
        "desc": "學生第一宿舍，鄰近勤樸路、田徑場與公共自行車(U)站。",
    },
    "學生第二宿舍": {
        "code": "學二",
        "en": "Student Dormitory II",
        "zone": "west",
        "zone_label": "西側運動與宿舍生活區",
        "floors": "地上 6 層",
        "height": 22.0,
        "color": "#c59066",
        "roof_color": "#734c2e",
        "desc": "學生第二宿舍，位於西北側勤樸路與露營烤肉區旁，設有 AED 設置點。",
    },
    "職務宿舍": {
        "code": "職宿",
        "en": "Faculty & Staff Dormitory",
        "zone": "west",
        "zone_label": "西側運動與宿舍生活區",
        "floors": "地上 5 層",
        "height": 18.0,
        "color": "#b89b78",
        "roof_color": "#6b563e",
        "desc": "教職員職務宿舍，位於學生宿舍與運動健康休閒大樓之間。",
    },
    "國立高雄大學警衛室": {
        "code": "校門",
        "en": "Main Gate & Security Office (校門口)",
        "zone": "central",
        "zone_label": "中央行政與核心區",
        "floors": "地上 1 層",
        "height": 5.5,
        "color": "#94a3b8",
        "roof_color": "#475569",
        "desc": "高雄大學路700號正門入口警衛室，設有 AED 設置點與公共自行車(U)站，正對中央迎賓林蔭大道。",
    },
}

# 4 Major NUK buildings aligned precisely to Google Satellite orthophoto
EXTRA_NUK_BUILDINGS = [
    {
        "osm_id": -201,
        "name": "圖書資訊館",
        "code": "圖資",
        "en": "Library & Information Building (圖書資訊大樓)",
        "zone": "central",
        "zone_label": "中央行政與核心區",
        "floors": "地上 5 層 / 地下 1 層",
        "height": 23.0,
        "color": "#64748b",
        "roof_color": "#334155",
        "centroid": [65.0, -103.0],
        "lat": 22.73433,
        "lon": 120.28523,
        "polygon": [[38, -144], [92, -144], [92, -62], [38, -62], [38, -144]],
        "desc": "國立高雄大學核心知識地標！整合圖書館、資訊中心、演講廳與書局文具店(B)，設有 AED 設置點，東側直接銜接歐式廣場。",
    },
    {
        "osm_id": -202,
        "name": "人文社會科學院",
        "code": "人社",
        "en": "College of Humanities & Social Sciences",
        "zone": "central",
        "zone_label": "北側人社與景觀湖區",
        "floors": "地上 5 層",
        "height": 20.5,
        "color": "#d49b7a",
        "roof_color": "#7a513b",
        "centroid": [-340.0, -237.0],
        "lat": 22.73554,
        "lon": 120.28129,
        "polygon": [[-380, -276], [-302, -276], [-302, -198], [-380, -198], [-380, -276]],
        "desc": "人文社會科學院大樓，涵蓋西洋語文、東亞語文、運動健康、工藝與創意設計、建築學系等，緊鄰景觀湖（荷花池）與康莊路，設有 AED 與公共藝術。",
    },
    {
        "osm_id": -203,
        "name": "法學院",
        "code": "法院",
        "en": "College of Law",
        "zone": "east",
        "zone_label": "東側教學與景觀區",
        "floors": "地上 5 層",
        "height": 20.5,
        "color": "#d89c78",
        "roof_color": "#7c5138",
        "centroid": [237.0, 66.0],
        "lat": 22.73280,
        "lon": 120.28691,
        "polygon": [[188, 44], [286, 44], [286, 88], [188, 88], [188, 44]],
        "desc": "法學院大樓，包含法律、政治法律、財經法律等系所與實習法庭，緊鄰大學南路與敬業路，設有 AED 與餐廳商店。",
    },
    {
        "osm_id": -204,
        "name": "管理學院",
        "code": "管院",
        "en": "College of Management",
        "zone": "east",
        "zone_label": "東側教學與景觀區",
        "floors": "地上 5 層",
        "height": 20.5,
        "color": "#d9a27c",
        "roof_color": "#7c563c",
        "centroid": [370.0, 62.0],
        "lat": 22.73284,
        "lon": 120.28820,
        "polygon": [[312, 38], [428, 38], [428, 86], [312, 86], [312, 38]],
        "desc": "管理學院大樓，包含亞太工商管理、金融管理、資訊管理、應用經濟等系所，鄰近大學南路公車站、大型停車場與公共藝術。",
    },
]

# Campus Landmarks, Lakes, Plazas, Public Arts & Sports (from Official NUK Maps)
NUK_LANDMARKS = [
    {"id": "lm_east_lake", "num": 1, "name": "🌊 東湖", "en": "East Lake", "zone": "east", "type": "scenic", "x": 273.0, "z": -252.0, "desc": "位於理學院東側之大型生態景觀湖泊，湖畔綠意盎然、水鳥棲息，與歐式廣場及足球場相連。"},
    {"id": "lm_euro_plaza", "num": 2, "name": "🌳 歐式廣場", "en": "European Plaza", "zone": "east", "type": "scenic", "x": 285.0, "z": -132.0, "desc": "由圖書資訊館向東筆直延伸至足球場的壯麗雙排林蔭大道與草坪廣場，東西兩端各設有公共藝術。"},
    {"id": "lm_lotus_lake", "num": 3, "name": "🪷 景觀湖（荷花池）", "en": "Scenic Lotus Pond", "zone": "central", "type": "scenic", "x": -273.0, "z": -210.0, "desc": "位於人文社會科學院東南側的生態景觀湖與荷花池，環境幽靜。"},
    {"id": "lm_wetland", "num": 4, "name": "🌿 高雄大學濕地・生態湖", "en": "NUK Wetland & Ecological Lake", "zone": "central", "type": "scenic", "x": -330.0, "z": 10.0, "desc": "位於學生活動中心北側的自然生態濕地與滯洪生態湖，展現無圍牆生態校園特色。"},
    {"id": "lm_track", "num": 5, "name": "🏃 田徑場", "en": "400m Athletic Track", "zone": "west", "type": "sports", "x": -485.0, "z": -235.0, "desc": "標準 400 公尺藍紅配色 PU 田徑運動場，鄰近學生宿舍與人文社會科學院。"},
    {"id": "lm_soccer", "num": 6, "name": "⚽ 足球場", "en": "Soccer Field", "zone": "east", "type": "sports", "x": 438.0, "z": -235.0, "desc": "位於校區最東側（大學東路旁）之標準大型草地足球場。"},
    {"id": "lm_softball", "num": 7, "name": "⚾ 壘球場", "en": "Softball Field", "zone": "west", "type": "sports", "x": -598.0, "z": 101.0, "desc": "位於西南側、洪四川運動廣場西北方之標準紅土壘球場。"},
    {"id": "lm_camp", "num": 8, "name": "⛺ 露營烤肉區", "en": "Camping & BBQ Area", "zone": "west", "type": "scenic", "x": -485.0, "z": -345.0, "desc": "位於西北側康莊路與學生第二宿舍旁之戶外露營烤肉休憩區。"},
    {"id": "lm_art_book", "num": 9, "name": "🎨 公共藝術－書香", "en": "Public Art: Fragrance of Books", "zone": "east", "type": "art", "x": 471.0, "z": -142.0, "desc": "矗立於歐式廣場東端之校園公共藝術作品。"},
    {"id": "lm_art_dialog", "num": 10, "name": "🎨 公共藝術－對話", "en": "Public Art: Dialogue", "zone": "west", "type": "art", "x": -501.0, "z": -88.0, "desc": "位於體育健康休閒大樓南側草坪之公共藝術雕塑。"},
    {"id": "lm_art_admin", "num": 11, "name": "🎨 公共藝術－行政中軸", "en": "Public Art: Central Axis", "zone": "central", "type": "art", "x": -95.0, "z": -85.0, "desc": "行政大樓西側廣場之公共藝術作品。"},
    {"id": "lm_art_law", "num": 12, "name": "🎨 公共藝術－法管廣場", "en": "Public Art: Law & Mgmt Plaza", "zone": "east", "type": "art", "x": 302.0, "z": 78.0, "desc": "位於法學院與管理學院之間的公共藝術地標。"},
]

# Official AED Locations (from Map 1)
AED_POINTS = [
    {"name": "校門口警衛室 AED", "x": -4.0, "z": 81.0},
    {"name": "圖書資訊館 AED", "x": 92.0, "z": -68.0},
    {"name": "法學院 AED", "x": 235.0, "z": 86.0},
    {"name": "理學院 AED", "x": 152.0, "z": -220.0},
    {"name": "人文社會科學院 AED", "x": -310.0, "z": -215.0},
    {"name": "學生活動中心 AED", "x": -340.0, "z": 115.0},
    {"name": "洪四川運動廣場 AED", "x": -505.0, "z": 225.0},
    {"name": "工學院 AED", "x": -835.0, "z": 50.0},
    {"name": "運動健康休閒大樓 AED", "x": -675.0, "z": -105.0},
    {"name": "學生第二宿舍 AED", "x": -615.0, "z": -300.0},
]

# Dijkstra Campus Routing Graph (all internal NUK roads)
ROUTING_NODES = {
    "gate": {"name": "校門口（高雄大學路700號）", "x": -4, "z": 85},
    "admin": {"name": "行政大樓（向陽路）", "x": -61, "z": -100},
    "library": {"name": "圖書資訊館（書香路）", "x": 65, "z": -103},
    "euro_w": {"name": "歐式廣場西端", "x": 155, "z": -132},
    "euro_e": {"name": "歐式廣場東端（書香藝術）", "x": 455, "z": -135},
    "science": {"name": "理學院（創新路）", "x": 127, "z": -237},
    "east_lake": {"name": "東湖湖畔", "x": 273, "z": -252},
    "soccer": {"name": "足球場（榮光路）", "x": 438, "z": -235},
    "law": {"name": "法學院（敬業路）", "x": 237, "z": 66},
    "mgmt": {"name": "管理學院（大學南路）", "x": 370, "z": 62},
    "humanities": {"name": "人文社會科學院（康莊路）", "x": -340, "z": -237},
    "lotus": {"name": "景觀湖（荷花池）", "x": -273, "z": -210},
    "wetland": {"name": "高雄大學濕地・生態湖", "x": -330, "z": 10},
    "activity": {"name": "學生活動中心（群賢路）", "x": -354, "z": 117},
    "plaza_hung": {"name": "洪四川運動廣場", "x": -509, "z": 220},
    "softball": {"name": "壘球場", "x": -598, "z": 101},
    "general1": {"name": "綜合第一教學大樓", "x": -742, "z": 251},
    "eng": {"name": "工學院・產學育成中心(IAIC)", "x": -850, "z": 36},
    "sports_bldg": {"name": "體育健康休閒大樓（游泳池）", "x": -668, "z": -111},
    "dorm_staff": {"name": "職務宿舍（勤樸路）", "x": -653, "z": -188},
    "dorm1": {"name": "學生第一宿舍", "x": -635, "z": -248},
    "dorm2": {"name": "學生第二宿舍", "x": -608, "z": -303},
    "camp": {"name": "露營烤肉區", "x": -485, "z": -345},
    "track": {"name": "田徑場", "x": -485, "z": -235},
}

ROUTING_EDGES = [
    ("gate", "admin"), ("gate", "library"), ("gate", "law"), ("gate", "activity"),
    ("admin", "library"), ("admin", "lotus"), ("admin", "science"),
    ("library", "euro_w"), ("library", "science"), ("library", "law"),
    ("euro_w", "euro_e"), ("euro_w", "science"), ("euro_w", "east_lake"),
    ("euro_e", "soccer"), ("euro_e", "mgmt"), ("east_lake", "science"), ("east_lake", "soccer"),
    ("law", "mgmt"),
    ("lotus", "humanities"), ("lotus", "wetland"), ("humanities", "track"), ("humanities", "camp"),
    ("wetland", "activity"), ("activity", "plaza_hung"), ("activity", "softball"),
    ("plaza_hung", "general1"), ("plaza_hung", "softball"),
    ("general1", "eng"), ("eng", "softball"), ("eng", "sports_bldg"),
    ("softball", "sports_bldg"), ("sports_bldg", "dorm_staff"), ("sports_bldg", "track"),
    ("dorm_staff", "dorm1"), ("dorm1", "dorm2"), ("dorm1", "track"),
    ("dorm2", "camp"), ("camp", "track"),
]


def main():
    gis = json.loads(GIS_PATH.read_text(encoding="utf-8"))
    buildings = []

    for b in gis["buildings"]:
        name = b.get("name", "").strip()
        meta = BUILDING_META.get(name)
        if meta:
            buildings.append({
                **b,
                "code": meta["code"],
                "en": meta["en"],
                "zone": meta["zone"],
                "zone_label": meta["zone_label"],
                "floors": meta["floors"],
                "height": meta["height"],
                "color": meta["color"],
                "roof_color": meta["roof_color"],
                "desc": meta["desc"],
                "is_campus": True,
            })
        else:
            cx, cz = b["centroid"]
            buildings.append({
                **b,
                "name": name or f"周邊建物 ({b['osm_id']})",
                "code": "周邊",
                "en": "Surrounding Building",
                "zone": "context",
                "zone_label": "高雄大學周邊生活圈（OSM）",
                "floors": f"{b['levels']} 層" if b.get("levels") else "約 3~14 層",
                "height": min(48.0, b.get("height", 14.0)),
                "color": "#94a3b8",
                "roof_color": "#475569",
                "desc": "透過 OpenStreetMap 開放資料匯入之周邊社區與商區建築量體。",
                "is_campus": False,
            })

    for eb in EXTRA_NUK_BUILDINGS:
        buildings.append({**eb, "is_campus": True})

    bundle = {
        "meta": gis["meta"],
        "dem": gis["dem"],
        "buildings": buildings,
        "waters": gis["waters"],
        "leisures": gis["leisures"],
        "parkings": gis["parkings"],
        "roads": gis["roads"],
        "pois": gis["pois"],
        "landmarks": NUK_LANDMARKS,
        "aeds": AED_POINTS,
        "routing": {"nodes": ROUTING_NODES, "edges": ROUTING_EDGES},
        "presets": [
            {"label": "🏛️ 校門口 → 圖書資訊館 → 歐式廣場 → 東湖", "from": "gate", "to": "east_lake"},
            {"label": "🚲 學生第一宿舍 → 田徑場 → 行政大樓", "from": "dorm1", "to": "admin"},
            {"label": "⚖️ 校門口 → 法學院 → 管理學院", "from": "gate", "to": "mgmt"},
            {"label": "⚙️ 校門口 → 學生活動中心 → 工學院(IAIC)", "from": "gate", "to": "eng"},
        ],
    }

    json_str = json.dumps(bundle, ensure_ascii=False)
    (DATA_DIR / "nuk_campus_bundle.json").write_text(json_str, encoding="utf-8")
    (DATA_DIR / "nuk_campus_bundle.js").write_text(f"window.NUK_CAMPUS_DATA = {json_str};\n", encoding="utf-8")
    campus_cnt = sum(1 for b in buildings if b["is_campus"])
    print(f"[Bundle] Built nuk_campus_bundle.js ({len(json_str) / 1024:.1f} KB) | Campus Buildings: {campus_cnt} (+ {len(buildings) - campus_cnt} context)")


if __name__ == "__main__":
    main()
