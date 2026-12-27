import json
import os
import time
import urllib.request
import urllib.parse
import subprocess

RAW_DIR = "/Users/macbook/Desktop/Karabuk_CBS_Projesi/data/raw"
os.makedirs(RAW_DIR, exist_ok=True)

SOUTH, WEST, NORTH, EAST = 41.175, 32.585, 41.275, 32.735

OVERPASS_ENDPOINTS = [
    "https://overpass-api.de/api/interpreter",
    "https://overpass.kumi.systems/api/interpreter",
]

def fetch_overpass(query, out_path, label):
    if os.path.exists(out_path) and os.path.getsize(out_path) > 1000:
        print(f"[OSM] Already exists: {label} ({os.path.getsize(out_path)} bytes), skipping.")
        return True
    print(f"[OSM] Fetching {label} ...")
    data = urllib.parse.urlencode({"data": query}).encode("utf-8")
    headers = {"User-Agent": "KarabukCBSProject/1.0 (educational GIS project)"}
    last_err = None
    for attempt in range(3):
        for url in OVERPASS_ENDPOINTS:
            try:
                req = urllib.request.Request(url, data=data, headers=headers)
                with urllib.request.urlopen(req, timeout=120) as resp:
                    raw = resp.read()
                parsed = json.loads(raw.decode("utf-8"))
                with open(out_path, "w", encoding="utf-8") as f:
                    json.dump(parsed, f, ensure_ascii=False)
                print(f"[OSM] Saved {label}: {len(parsed.get('elements', []))} elements -> {out_path} (from {url})")
                return True
            except Exception as e:
                print(f"[OSM] Attempt {attempt+1} failed {url}: {e}")
                last_err = e
                time.sleep(5)
    raise RuntimeError(f"All Overpass endpoints failed for {label}: {last_err}")

# 1. Road network (already done)
roads_path = os.path.join(RAW_DIR, "osm_roads.json")
if not (os.path.exists(roads_path) and os.path.getsize(roads_path) > 1000):
    roads_query = f"""
[out:json][timeout:90];
(
  way["highway"]({SOUTH},{WEST},{NORTH},{EAST});
  node["highway"~"traffic_signals|crossing|stop|give_way"]({SOUTH},{WEST},{NORTH},{EAST});
);
out body;
>;
out skel qt;
"""
    fetch_overpass(roads_query, roads_path, "roads & junctions")
else:
    print(f"[OSM] Roads already downloaded: {os.path.getsize(roads_path)} bytes")

# 2. Student dormitories, university campus, POIs (lighter regex)
pois_query = f"""
[out:json][timeout:90];
(
  nwr["amenity"="university"]({SOUTH},{WEST},{NORTH},{EAST});
  nwr["building"="dormitory"]({SOUTH},{WEST},{NORTH},{EAST});
  nwr["amenity"="student_accommodation"]({SOUTH},{WEST},{NORTH},{EAST});
  nwr["name"~"Yurt|Yurdu|KYK|Dorm",i]({SOUTH},{WEST},{NORTH},{EAST});
  nwr["amenity"~"bicycle_parking|bus_station"]({SOUTH},{WEST},{NORTH},{EAST});
);
out center tags;
"""
fetch_overpass(pois_query, os.path.join(RAW_DIR, "osm_pois.json"), "dormitories & university POIs")

time.sleep(3)

# 3. Landuse & waterways & parks
landuse_query = f"""
[out:json][timeout:90];
(
  way["landuse"]({SOUTH},{WEST},{NORTH},{EAST});
  way["leisure"~"park|stadium|sports_centre"]({SOUTH},{WEST},{NORTH},{EAST});
  way["waterway"~"river|stream|canal"]({SOUTH},{WEST},{NORTH},{EAST});
  way["natural"="water"]({SOUTH},{WEST},{NORTH},{EAST});
);
out body;
>;
out skel qt;
"""
fetch_overpass(landuse_query, os.path.join(RAW_DIR, "osm_landuse.json"), "landuse & waterways")

# 4. Copernicus DEM GLO-30 (clipped directly via GDAL /vsicurl/ from AWS Open Data)
dem_url = "https://copernicus-dem-30m.s3.amazonaws.com/Copernicus_DSM_COG_10_N41_00_E032_00_DEM/Copernicus_DSM_COG_10_N41_00_E032_00_DEM.tif"
dem_out = os.path.join(RAW_DIR, "copernicus_dem_karabuk_wgs84.tif")
if os.path.exists(dem_out) and os.path.getsize(dem_out) > 10000:
    print(f"[DEM] Already exists: {dem_out} ({os.path.getsize(dem_out)} bytes)")
else:
    print("[DEM] Clipping Copernicus DEM GLO-30 via /vsicurl/ ...")
    env = os.environ.copy()
    env["PROJ_DATA"] = "/Applications/QGIS-master-0241336.app/Contents/Resources/qgis/proj"
    env["GDAL_DISABLE_READDIR_ON_OPEN"] = "EMPTY_DIR"
    env["CPL_VSIL_CURL_ALLOWED_EXTENSIONS"] = ".tif"
    cmd = [
        "/Applications/QGIS-master-0241336.app/Contents/MacOS/gdal_translate",
        "-projwin", str(WEST - 0.015), str(NORTH + 0.015), str(EAST + 0.015), str(SOUTH - 0.015),
        "-co", "COMPRESS=DEFLATE",
        f"/vsicurl/{dem_url}",
        dem_out,
    ]
    res = subprocess.run(cmd, env=env, capture_output=True, text=True)
    if res.returncode != 0:
        print("[DEM] gdal_translate failed:", res.stderr)
        print("[DEM] Trying full COG download fallback...")
        full_dem = os.path.join(RAW_DIR, "Copernicus_DSM_COG_10_N41_00_E032_00_DEM.tif")
        urllib.request.urlretrieve(dem_url, full_dem)
        cmd2 = [
            "/Applications/QGIS-master-0241336.app/Contents/MacOS/gdal_translate",
            "-projwin", str(WEST - 0.015), str(NORTH + 0.015), str(EAST + 0.015), str(SOUTH - 0.015),
            "-co", "COMPRESS=DEFLATE",
            full_dem,
            dem_out,
        ]
        res2 = subprocess.run(cmd2, env=env, capture_output=True, text=True)
        if res2.returncode != 0:
            raise RuntimeError(f"DEM clip failed: {res2.stderr}")
        os.remove(full_dem)
    print(f"[DEM] Saved clipped Copernicus DEM -> {dem_out} ({os.path.getsize(dem_out)} bytes)")

print("ALL DOWNLOADS COMPLETE")
