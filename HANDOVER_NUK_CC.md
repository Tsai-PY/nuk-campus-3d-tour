# 國立高雄大學（NUK）三維校園導覽系統 — 計算機與網路中心移交與部署手冊

本文件提供給 **國立高雄大學計算機與網路中心（計中）** 負責人員，說明本系統之架構特性、資安檢核重點、伺服器部署方式、交付檔案清單及後續維運方式。

---

## 1. 系統架構與資安檢核摘要

本系統為 **100% 純前端靜態網頁（Static Web Application）**，使用瀏覽器內建 WebGL 進行即時三維渲染：

| 檢核項目 | 本系統狀態 | 說明 |
| :--- | :--- | :--- |
| **後端程式（PHP / Node.js / Python / .NET）** | **無** | 伺服器僅需提供靜態檔案下載，不執行任何後端腳本 |
| **資料庫（SQL / NoSQL）** | **無** | 校園建築、地形 DEM、地標、AED、導航節點皆預先封裝為靜態 JS 檔 |
| **外部 CDN / 第三方 API 連線** | **無** | Three.js、OrbitControls、Tween.js 皆已內建於 `libs/`，零外部網路請求 |
| **使用者帳號／表單提交／檔案上傳** | **無** | 不蒐集、不儲存、不傳輸任何個人資料（無個資法與 SQL Injection / CSRF 風險） |
| **支援環境** | **全平台瀏覽器** | 支援桌面與行動裝置之現代瀏覽器（Chrome、Edge、Safari、Firefox，需啟用 WebGL） |
| **子目錄部署相容性** | **完整支援** | 所有資源皆採用相對路徑（Relative Paths），可掛載於根目錄或任意子路徑（例如 `/3dtour/`） |

---

## 2. 移交檔案清單

本次移交提供兩份壓縮包與一份雜湊校驗檔（位於 `release/` 目錄）：

### ① 上線佈署包：`nuk-campus-3d-tour-deploy.zip`（正式伺服器用）
僅包含網站實際運作所需之靜態檔案，不含開發腳本與版本控制紀錄，可直接解壓縮至正式主機目錄：
```text
nuk-campus-3d-tour-deploy/
├── index.html                      # 系統主入口頁
├── css/
│   └── style.css                   # 介面樣式表
├── js/
│   ├── scene_builder.js            # 3D 地形、建物、地標與圖層建構程式
│   └── app.js                      # 視角控制、漫步/單車模式、最短路徑導航控制
├── libs/
│   ├── three.min.js                # Three.js 核心函式庫（本機內建）
│   ├── OrbitControls.js            # 攝影機軌道控制
│   └── tween.umd.js                # 平滑飛行補間動畫函式庫
├── data/
│   └── nuk_campus_bundle.js        # 校園建築、DEM 高程、地標、AED 與導航路徑資料包
└── assets/
    └── maps/
        ├── nuk_satellite.jpg       # 校園衛星正射影像底圖
        ├── nuk_tour_map.jpg        # 高雄大學校園導覽圖（地理資訊篇）
        └── nuk_campus_map.jpg      # 高雄大學校園地圖（道路動線）
```

### ② 完整原始碼與維護包：`nuk-campus-3d-tour-source.zip`（承辦人留存／改版用）
包含上述所有前端檔案，並額外收錄資料產製管線與開發工具：
- `data/nuk_campus_bundle.json`、`data/nuk_gis_data.json`、`data/satellite_meta.json`（GIS 中介與原始資料）
- `gis_pipeline/fetch_nuk_gis.py`、`build_nuk_catalog.py`、`inspect_nuk.py`（GIS 資料抓取與目錄編譯腳本）
- `blender/build_nuk_campus_blender.py`（Blender 3D 場景建置腳本）
- `start_server.bat`（Windows 本機快速預覽腳本）
- `README.md`、`HANDOVER_NUK_CC.md`、`.gitignore`

### ③ 完整性校驗檔：`SHA256SUMS.txt`
收錄上述兩份 ZIP 檔的 SHA-256 雜湊值，方便計中於驗收與傳輸後驗證檔案未被竄改或損毀。

---

## 3. 伺服器部署指南（任選其一）

請直接將 **`nuk-campus-3d-tour-deploy.zip`** 解壓縮至網站目錄即可，無需額外編譯步驟。

### 方式 A：Microsoft IIS（Windows Server）
1. 將解壓縮後的檔案放至網站目錄（例如 `C:\inetpub\wwwroot\nuk-3d-tour\`）。
2. 於 IIS 管理員建立新站台，或在既有站台（如校首頁）下新增虛擬目錄／應用程式指向該資料夾。
3. 確認「預設文件（Default Document）」包含 `index.html`。
4. 確認 `.js`、`.css`、`.jpg` MIME 類型已啟用（IIS 預設皆已支援）。

### 方式 B：Nginx（Linux）
將檔案置於 `/var/www/nuk-3d-tour/`，於站台設定中加入：
```nginx
location /3dtour/ {
    alias /var/www/nuk-3d-tour/;
    index index.html;
    try_files $uri $uri/ =404;

    # 建議為靜態圖片與函式庫設定快取以提升載入速度
    location ~* \.(jpg|jpeg|png|js|css)$ {
        expires 7d;
        add_header Cache-Control "public, max-age=604800";
    }
}
```

### 方式 C：Apache HTTP Server
將檔案置於 `/var/www/html/3dtour/`，確認 `DirectoryIndex index.html` 已啟用即可直接透過 `https://<網域>/3dtour/` 瀏覽。

### 建議 HTTP 安全標頭（供計中資安設定參考）
若貴校主機有套用 Content-Security-Policy (CSP)，本系統僅需允許同源資源與 `data:` / `blob:`（供 Three.js 動態貼圖與 Canvas 渲染使用）：
```text
Content-Security-Policy: default-src 'self'; img-src 'self' data: blob:; style-src 'self' 'unsafe-inline'; script-src 'self';
```
> 註：目前 `index.html` 內有少量行內 `style="..."` 屬性，故 `style-src` 建議保留 `'unsafe-inline'`；`script-src` 則完全無需 `'unsafe-inline'` 或 `'unsafe-eval'`。

---

## 4. 後續維運與更新說明

1. **替換校園平面圖或衛星正射底圖**
   - 直接以同檔名覆蓋 `assets/maps/` 下的圖檔即可：
     - `nuk_satellite.jpg`：3D 地形與屋頂衛星底圖（若未來替換為校方自有無人機正射影像或國土測繪中心圖資，請維持相同涵蓋範圍 `1800 m × 1300 m`）。
     - `nuk_tour_map.jpg`、`nuk_campus_map.jpg`：官方平面圖彈窗顯示之圖檔。
2. **修改建物介紹、地標或導航路線**
   - 可於完整原始碼包中調整 `gis_pipeline/build_nuk_catalog.py` 後重新執行以產出新的 `data/nuk_campus_bundle.js`，或直接維護 `data/nuk_campus_bundle.js` 內的 JSON 物件。
3. **圖資來源標註提醒**
   - 本系統地形高程採用 Copernicus / SRTM DEM，建築輪廓採自 OpenStreetMap (OSM)，衛星底圖採自 Google Satellite，官方平面圖為國立高雄大學既有公開平面圖。掛載於正式對外網域時，建議維持頁面之資料來源標示，或視校方需求替換為校內授權空拍正射圖資。
