import json
import math
import os
import subprocess
import numpy as np
import pandas as pd
import networkx as nx
from osgeo import gdal, ogr, osr
from shapely.geometry import Point, LineString, Polygon, MultiPolygon, mapping
from shapely.ops import unary_union

gdal.UseExceptions()
ogr.UseExceptions()

PROJ_DATA = "/Applications/QGIS-master-0241336.app/Contents/Resources/qgis/proj"
os.environ["PROJ_DATA"] = PROJ_DATA
os.environ["PROJ_LIB"] = PROJ_DATA
osr.SetPROJSearchPaths([PROJ_DATA])

BASE = "/Users/macbook/Desktop/Karabuk_CBS_Projesi"
RAW = os.path.join(BASE, "data", "raw")
PROC = os.path.join(BASE, "data", "processed")
REPORTS = os.path.join(BASE, "outputs", "reports")
os.makedirs(PROC, exist_ok=True)
os.makedirs(REPORTS, exist_ok=True)

GPKG_PATH = os.path.join(PROC, "karabuk_cbs_verileri.gpkg")
if os.path.exists(GPKG_PATH):
    os.remove(GPKG_PATH)

# Coordinate reference systems
crs_wgs84 = osr.SpatialReference()
crs_wgs84.ImportFromEPSG(4326)
crs_wgs84.SetAxisMappingStrategy(osr.OAMS_TRADITIONAL_GIS_ORDER)

crs_utm = osr.SpatialReference()
crs_utm.ImportFromEPSG(32636)  # WGS 84 / UTM Zone 36N (Karabük)
crs_utm.SetAxisMappingStrategy(osr.OAMS_TRADITIONAL_GIS_ORDER)

to_utm = osr.CoordinateTransformation(crs_wgs84, crs_utm)
to_wgs = osr.CoordinateTransformation(crs_utm, crs_wgs84)

def pt_to_utm(lon, lat):
    x, y, _ = to_utm.TransformPoint(float(lon), float(lat))
    return (x, y)

# ---------------------------------------------------------------------------
# 1. REPROJECT COPERNICUS DEM & COMPUTE SLOPE / HILLSHADE (GDAL)
# ---------------------------------------------------------------------------
print("[1/7] Processing Copernicus DEM GLO-30 -> UTM 36N, Slope (%), Slope (deg), Hillshade ...")
dem_wgs = os.path.join(RAW, "copernicus_dem_karabuk_wgs84.tif")
dem_utm = os.path.join(PROC, "dem_karabuk_utm36n.tif")
slope_pct_tif = os.path.join(PROC, "egim_yuzde_utm36n.tif")
slope_deg_tif = os.path.join(PROC, "egim_derece_utm36n.tif")
hillshade_tif = os.path.join(PROC, "kabartma_hillshade_utm36n.tif")

gdal.Warp(
    dem_utm, dem_wgs,
    dstSRS="EPSG:32636",
    resampleAlg="bilinear",
    xRes=25.0, yRes=25.0,
    creationOptions=["COMPRESS=DEFLATE"],
    dstNodata=-9999.0,
)
gdal.DEMProcessing(
    slope_pct_tif, dem_utm, "slope",
    slopeFormat="percent",
    creationOptions=["COMPRESS=DEFLATE"],
)
gdal.DEMProcessing(
    slope_deg_tif, dem_utm, "slope",
    slopeFormat="degree",
    creationOptions=["COMPRESS=DEFLATE"],
)
gdal.DEMProcessing(
    hillshade_tif, dem_utm, "hillshade",
    azimuth=315.0, altitude=45.0, zFactor=1.5,
    creationOptions=["COMPRESS=DEFLATE"],
)

# Load DEM and Slope arrays into memory for fast edge sampling
dem_ds = gdal.Open(dem_utm)
dem_gt = dem_ds.GetGeoTransform()
dem_arr = dem_ds.GetRasterBand(1).ReadAsArray().astype(np.float32)
dem_nodata = dem_ds.GetRasterBand(1).GetNoDataValue()
rows, cols = dem_arr.shape

slope_ds = gdal.Open(slope_pct_tif)
slope_arr = slope_ds.GetRasterBand(1).ReadAsArray().astype(np.float32)
slope_nodata = slope_ds.GetRasterBand(1).GetNoDataValue()

def sample_raster(arr, gt, x, y, nodata=-9999.0):
    c = int((x - gt[0]) / gt[1])
    r = int((y - gt[3]) / gt[5])
    if 0 <= r < arr.shape[0] and 0 <= c < arr.shape[1]:
        v = float(arr[r, c])
        if np.isfinite(v) and v != nodata and v > -1000:
            return v
    return None

def sample_raster_bilinear(arr, gt, x, y, nodata=-9999.0):
    fc = (x - gt[0]) / gt[1] - 0.5
    fr = (y - gt[3]) / gt[5] - 0.5
    c0, r0 = int(math.floor(fc)), int(math.floor(fr))
    if not (0 <= r0 < arr.shape[0] - 1 and 0 <= c0 < arr.shape[1] - 1):
        return sample_raster(arr, gt, x, y, nodata)
    dc, dr = fc - c0, fr - r0
    v00, v10 = float(arr[r0, c0]), float(arr[r0, c0 + 1])
    v01, v11 = float(arr[r0 + 1, c0]), float(arr[r0 + 1, c0 + 1])
    if min(v00, v10, v01, v11) <= -1000:
        return sample_raster(arr, gt, x, y, nodata)
    top = v00 * (1 - dc) + v10 * dc
    bot = v01 * (1 - dc) + v11 * dc
    return top * (1 - dr) + bot * dr

def sample_line_stats(coords, arr, gt, step_m=25.0, nodata=-9999.0):
    line = LineString(coords)
    L = line.length
    n = max(2, int(math.ceil(L / step_m)) + 1)
    vals = []
    for i in range(n):
        p = line.interpolate(i / (n - 1), normalized=True)
        v = sample_raster_bilinear(arr, gt, p.x, p.y, nodata)
        if v is not None:
            vals.append(v)
    return vals

print(f"    DEM grid: {cols}x{rows}, elev range: {np.nanmin(dem_arr[dem_arr>-1000]):.1f}–{np.nanmax(dem_arr):.1f} m")
print(f"    Slope % range: {np.nanmin(slope_arr[slope_arr>=0]):.1f}–{np.nanmax(slope_arr):.1f} %")

# ---------------------------------------------------------------------------
# 2. PARSE OSM ROADS, SIGNALS, LANDUSE, WATERWAYS, CAMPUS
# ---------------------------------------------------------------------------
print("[2/7] Parsing OpenStreetMap JSON files ...")

def load_osm_json(fname):
    with open(os.path.join(RAW, fname), "r", encoding="utf-8") as f:
        return json.load(f)

roads_raw = load_osm_json("osm_roads.json")
roads_north_raw = load_osm_json("osm_roads_north.json")
landuse_raw = load_osm_json("osm_landuse.json")
campus_raw = load_osm_json("osm_campus_polys.json")
pois_raw = load_osm_json("osm_pois.json")

# Merge nodes & ways (deduplicate by id, NEVER overwrite tags with skeleton nodes)
nodes = {}
ways = {}
for src in (roads_raw, roads_north_raw):
    for el in src["elements"]:
        if el["type"] == "node":
            nid = el["id"]
            if nid not in nodes:
                nodes[nid] = el
            else:
                if "tags" in el and "tags" not in nodes[nid]:
                    nodes[nid]["tags"] = el["tags"]
        elif el["type"] == "way":
            wid = el["id"]
            if wid not in ways or ("tags" in el and "tags" not in ways[wid]):
                ways[wid] = el

# Extract traffic signals & crossings
signal_pts = []
crossing_pts = []
traffic_features = []
for nid, el in nodes.items():
    tags = el.get("tags", {})
    hw = tags.get("highway", "")
    if hw in ("traffic_signals", "crossing", "stop", "give_way"):
        x, y = pt_to_utm(el["lon"], el["lat"])
        if hw == "traffic_signals":
            signal_pts.append((x, y))
        elif hw == "crossing":
            crossing_pts.append((x, y))
        traffic_features.append({
            "osm_id": int(nid),
            "tip": hw,
            "tip_tr": {
                "traffic_signals": "Trafik Işığı",
                "crossing": "Yaya Geçidi",
                "stop": "Dur İşareti",
                "give_way": "Yol Ver",
            }.get(hw, hw),
            "geom": Point(x, y),
        })

signal_arr = np.array(signal_pts) if signal_pts else np.zeros((0, 2))
crossing_arr = np.array(crossing_pts) if crossing_pts else np.zeros((0, 2))
print(f"    Ways: {len(ways)}, Nodes: {len(nodes)}, Signals: {len(signal_pts)}, Crossings: {len(crossing_pts)}")

# Parse landuse / parks / waterways
lu_nodes = {el["id"]: el for el in landuse_raw["elements"] if el["type"] == "node"}
landuse_polys = []
water_lines = []
water_polys = []

for el in landuse_raw["elements"]:
    if el["type"] != "way":
        continue
    tags = el.get("tags", {})
    nds = el.get("nodes", [])
    coords = []
    for nid in nds:
        if nid in lu_nodes:
            coords.append(pt_to_utm(lu_nodes[nid]["lon"], lu_nodes[nid]["lat"]))
    if len(coords) < 2:
        continue
    is_closed = len(coords) >= 4 and nds[0] == nds[-1]
    if "waterway" in tags and not is_closed:
        water_lines.append({
            "osm_id": int(el["id"]),
            "ad": tags.get("name", "Akarsu/Dere"),
            "tur": tags["waterway"],
            "geom": LineString(coords),
        })
    elif tags.get("natural") == "water" and is_closed:
        poly = Polygon(coords)
        if poly.is_valid and poly.area > 50:
            water_polys.append({
                "osm_id": int(el["id"]),
                "ad": tags.get("name", "Su Yüzeyi"),
                "tur": "water",
                "geom": poly,
            })
    elif ("landuse" in tags or "leisure" in tags) and is_closed:
        poly = Polygon(coords)
        if not poly.is_valid:
            poly = poly.buffer(0)
        if poly.is_empty or poly.area < 100:
            continue
        if isinstance(poly, MultiPolygon):
            poly = max(poly.geoms, key=lambda g: g.area)
        lu_cat = tags.get("landuse") or tags.get("leisure")
        landuse_polys.append({
            "osm_id": int(el["id"]),
            "ad": tags.get("name", ""),
            "kategori": lu_cat,
            "geom": poly,
        })

# Parse campus polygon
c_nodes = {el["id"]: el for el in campus_raw["elements"] if el["type"] == "node"}
campus_poly = None
for el in campus_raw["elements"]:
    if el["type"] == "way" and el["id"] == 555820187:
        coords = [pt_to_utm(c_nodes[nid]["lon"], c_nodes[nid]["lat"]) for nid in el["nodes"] if nid in c_nodes]
        if len(coords) >= 4:
            campus_poly = Polygon(coords)
            if not campus_poly.is_valid:
                campus_poly = campus_poly.buffer(0)
print(f"    Landuse polys: {len(landuse_polys)}, Waterways: {len(water_lines)}, Campus poly: {campus_poly is not None}")

# ---------------------------------------------------------------------------
# 3. DORMITORIES & CAMPUS POINTS (Verified OSM + Official/Yandex coords)
# ---------------------------------------------------------------------------
print("[3/7] Building dormitory & campus layers ...")

# 9 KYK Dormitories (Karabük Merkez + Safranbolu/Bostanbükü/Karıt/Tokatlı)
dorms_data = [
    {"id": 1, "ad": "Soğuksu KYK Kız Öğrenci Yurdu", "kisa_ad": "Soğuksu KYK", "ilce": "Merkez", "mahalle": "Soğuksu", "tur": "KYK Kız", "lat": 41.186580, "lon": 32.600455, "kaynak": "Resmi Adres / Yandex Maps"},
    {"id": 2, "ad": "Taşkent KYK Kız Öğrenci Yurdu", "kisa_ad": "Taşkent KYK", "ilce": "Merkez", "mahalle": "Yeşil Mah.", "tur": "KYK Kız", "lat": 41.203000, "lon": 32.625500, "kaynak": "Resmi Adres / Yandex Maps"},
    {"id": 3, "ad": "Hubbi Hatun KYK Kız Öğrenci Yurdu", "kisa_ad": "Hubbi Hatun KYK", "ilce": "Merkez", "mahalle": "Üniversite Mah.", "tur": "KYK Kız", "lat": 41.221777, "lon": 32.645793, "kaynak": "Resmi Adres / Yandex Maps"},
    {"id": 4, "ad": "Karabük KYK Kız Öğrenci Yurdu (Kılavuzlar)", "kisa_ad": "Karabük (Kılavuzlar) KYK", "ilce": "Merkez", "mahalle": "Kılavuzlar", "tur": "KYK Kız", "lat": 41.213129, "lon": 32.656644, "kaynak": "Resmi Adres / Yandex Maps"},
    {"id": 5, "ad": "Asiye Hatun KYK Kız Öğrenci Yurdu", "kisa_ad": "Asiye Hatun KYK", "ilce": "Merkez", "mahalle": "Kılavuzlar", "tur": "KYK Kız", "lat": 41.204294, "lon": 32.660660, "kaynak": "OpenStreetMap (way 1389195763)"},
    {"id": 6, "ad": "Bahaddin Gazi KYK Erkek Öğrenci Yurdu", "kisa_ad": "Bahaddin Gazi KYK", "ilce": "Safranbolu", "mahalle": "Bostanbükü", "tur": "KYK Erkek", "lat": 41.211894, "lon": 32.672320, "kaynak": "Resmi Adres / Yandex Maps"},
    {"id": 7, "ad": "Katip Çelebi KYK Kız Öğrenci Yurdu", "kisa_ad": "Katip Çelebi KYK", "ilce": "Safranbolu", "mahalle": "Bostanbükü", "tur": "KYK Kız", "lat": 41.215198, "lon": 32.681923, "kaynak": "Resmi Adres / Yandex Maps"},
    {"id": 8, "ad": "İsmail Necati Efendi KYK Erkek Öğrenci Yurdu", "kisa_ad": "İsmail Necati KYK", "ilce": "Safranbolu", "mahalle": "Karıt", "tur": "KYK Erkek", "lat": 41.225063, "lon": 32.715660, "kaynak": "OpenStreetMap (way 499569502)"},
    {"id": 9, "ad": "Aişe Ana KYK Kız Öğrenci Yurdu", "kisa_ad": "Aişe Ana KYK", "ilce": "Safranbolu", "mahalle": "Tokatlı", "tur": "KYK Kız", "lat": 41.275344, "lon": 32.678904, "kaynak": "Resmi Adres / Yandex Maps"},
]

# Also record OSM private dorms for context
extra_pois = []
for el in pois_raw["elements"]:
    tags = el.get("tags", {})
    name = tags.get("name", "")
    if el.get("id") in (555820187, 1389195763, 499569502):
        continue
    lat = el.get("lat") or (el.get("center", {}) or {}).get("lat")
    lon = el.get("lon") or (el.get("center", {}) or {}).get("lon")
    if lat and lon:
        x, y = pt_to_utm(lon, lat)
        cat = "Bisiklet Parkı" if tags.get("amenity") == "bicycle_parking" else (
            "Otogar/Terminal" if tags.get("amenity") == "bus_station" else (
                "Üniversite Birimi" if tags.get("amenity") == "university" else "Diğer Yurt/Pansiyon"
            )
        )
        if name or cat == "Bisiklet Parkı":
            extra_pois.append({
                "osm_id": int(el["id"]),
                "ad": name or "Bisiklet Park Alanı",
                "kategori": cat,
                "geom": Point(x, y),
            })

# Campus destination (KBÜ Merkez / Demir Çelik Kampüsü)
campus_lat, campus_lon = 41.2074047, 32.6564233
cx, cy = pt_to_utm(campus_lon, campus_lat)
campus_pt = Point(cx, cy)

for d in dorms_data:
    x, y = pt_to_utm(d["lon"], d["lat"])
    d["x"], d["y"] = x, y
    elev = sample_raster(dem_arr, dem_gt, x, y)
    d["rakim_m"] = round(elev, 1) if elev is not None else None
    d["kus_ucusu_km"] = round(Point(x, y).distance(campus_pt) / 1000.0, 2)
    d["geom"] = Point(x, y)

# ---------------------------------------------------------------------------
# 4. BUILD RASTERIZED SUITABILITY SURFACE (WEIGHTED OVERLAY)
# ---------------------------------------------------------------------------
print("[4/7] Building Weighted Overlay Suitability Raster (EPSG:32636, 25m) ...")

# Slope suitability score (1-5)
slope_score = np.zeros_like(slope_arr, dtype=np.float32)
valid_slope = (slope_arr >= 0) & (slope_arr < 500)
slope_score[valid_slope & (slope_arr <= 3.0)] = 5.0
slope_score[valid_slope & (slope_arr > 3.0) & (slope_arr <= 6.0)] = 4.0
slope_score[valid_slope & (slope_arr > 6.0) & (slope_arr <= 9.0)] = 3.0
slope_score[valid_slope & (slope_arr > 9.0) & (slope_arr <= 12.0)] = 2.0
slope_score[valid_slope & (slope_arr > 12.0)] = 1.0

# Landuse suitability raster (default neutral = 3.0)
def rasterize_layer(geoms_and_vals, default_val=3.0):
    mem_drv = ogr.GetDriverByName("MEM")
    vds = mem_drv.CreateDataSource("mem")
    lyr = vds.CreateLayer("l", srs=crs_utm, geom_type=ogr.wkbPolygon)
    lyr.CreateField(ogr.FieldDefn("val", ogr.OFTReal))
    for geom, val in geoms_and_vals:
        feat = ogr.Feature(lyr.GetLayerDefn())
        feat.SetField("val", float(val))
        feat.SetGeometry(ogr.CreateGeometryFromWkb(geom.wkb))
        lyr.CreateFeature(feat)
    r_drv = gdal.GetDriverByName("MEM")
    rds = r_drv.Create("", cols, rows, 1, gdal.GDT_Float32)
    rds.SetGeoTransform(dem_gt)
    rds.SetProjection(crs_utm.ExportToWkt())
    band = rds.GetRasterBand(1)
    band.Fill(default_val)
    gdal.RasterizeLayer(rds, [1], lyr, options=["ATTRIBUTE=val"])
    return band.ReadAsArray().astype(np.float32)

lu_score_map = {
    "park": 5.0, "recreation_ground": 5.0, "grass": 4.5, "sports_centre": 4.5, "stadium": 4.0,
    "residential": 4.0, "meadow": 3.5, "orchard": 3.5, "allotments": 3.5,
    "commercial": 3.5, "retail": 3.5, "education": 5.0,
    "forest": 2.5, "farmland": 2.5, "cemetery": 2.5,
    "industrial": 1.5, "construction": 1.5, "quarry": 1.0, "railway": 1.5, "military": 1.0,
}
lu_tuples = []
for p in landuse_polys:
    lu_tuples.append((p["geom"], lu_score_map.get(p["kategori"], 3.0)))
if campus_poly is not None:
    lu_tuples.append((campus_poly, 5.0))
lu_raster = rasterize_layer(lu_tuples, default_val=3.0)

# Road safety/accessibility proximity raster (distance to bike-friendly vs busy roads)
def rasterize_lines(geoms_and_vals, default_val=0.0):
    mem_drv = ogr.GetDriverByName("MEM")
    vds = mem_drv.CreateDataSource("mem")
    lyr = vds.CreateLayer("l", srs=crs_utm, geom_type=ogr.wkbLineString)
    lyr.CreateField(ogr.FieldDefn("val", ogr.OFTReal))
    for geom, val in geoms_and_vals:
        feat = ogr.Feature(lyr.GetLayerDefn())
        feat.SetField("val", float(val))
        feat.SetGeometry(ogr.CreateGeometryFromWkb(geom.wkb))
        lyr.CreateFeature(feat)
    r_drv = gdal.GetDriverByName("MEM")
    rds = r_drv.Create("", cols, rows, 1, gdal.GDT_Float32)
    rds.SetGeoTransform(dem_gt)
    rds.SetProjection(crs_utm.ExportToWkt())
    band = rds.GetRasterBand(1)
    band.Fill(default_val)
    gdal.RasterizeLayer(rds, [1], lyr, options=["ATTRIBUTE=val", "ALL_TOUCHED=TRUE"])
    return band.ReadAsArray().astype(np.float32)

# Classify road attributes & build routing graph
EXCLUDED_HW = {"motorway", "motorway_link", "steps", "construction", "proposed", "abandoned", "raceway", "bridleway", "elevator", "corridor"}
HIGH_TRAFFIC_HW = {"trunk", "trunk_link", "primary", "primary_link", "secondary", "secondary_link"}

def est_width(tags, hw):
    w = tags.get("width")
    if w:
        try:
            clean = str(w).lower().replace("m", "").replace(",", ".").strip().split()[0]
            val = float(clean)
            if 0.5 <= val <= 40.0:
                return val, "OSM"
        except Exception:
            pass
    lanes = tags.get("lanes")
    if lanes:
        try:
            ln = int(str(lanes).split(";")[0])
            if 1 <= ln <= 8:
                return ln * 3.25, "OSM Şerit Tahmini"
        except Exception:
            pass
    defaults = {
        "trunk": 14.0, "trunk_link": 7.0,
        "primary": 12.0, "primary_link": 6.5,
        "secondary": 10.0, "secondary_link": 6.0,
        "tertiary": 8.0, "tertiary_link": 5.5,
        "unclassified": 6.5, "residential": 6.0,
        "living_street": 5.0, "service": 4.5,
        "pedestrian": 4.5, "cycleway": 2.5,
        "footway": 2.0, "path": 1.8, "track": 3.0,
    }
    return defaults.get(hw, 5.0), "Yol Sınıfı Tahmini"

def safety_score(tags, hw, width_m, n_sig, n_cross):
    base_map = {
        "cycleway": 5.0, "living_street": 4.7, "pedestrian": 4.5,
        "residential": 4.1, "unclassified": 3.7, "service": 3.6,
        "footway": 4.0, "path": 3.3, "track": 2.8,
        "tertiary": 3.2, "tertiary_link": 3.0,
        "secondary": 2.3, "secondary_link": 2.2,
        "primary": 1.7, "primary_link": 1.6,
        "trunk": 1.2, "trunk_link": 1.2,
    }
    s = base_map.get(hw, 3.0)
    if tags.get("cycleway") in ("lane", "track", "shared_lane", "opposite_lane"):
        s += 0.7
    if tags.get("sidewalk") in ("both", "left", "right", "separate"):
        s += 0.25
    if tags.get("lit") == "yes":
        s += 0.2
    ms = tags.get("maxspeed")
    if ms:
        try:
            sp = float(str(ms).split()[0])
            if sp <= 30:
                s += 0.3
            elif sp >= 70:
                s -= 0.6
            elif sp >= 50:
                s -= 0.2
        except Exception:
            pass
    if n_cross > 0:
        s += min(0.25, n_cross * 0.1)
    if n_sig > 0 and hw in HIGH_TRAFFIC_HW:
        s += 0.15  # signalized crossing helps safety on busy roads
    return max(1.0, min(5.0, s))

def width_surface_score(tags, hw, width_m):
    if width_m >= 8.0:
        s = 4.5
    elif width_m >= 6.0:
        s = 4.0
    elif width_m >= 4.0:
        s = 3.5
    elif width_m >= 2.2:
        s = 3.0
    else:
        s = 2.2
    if hw == "cycleway":
        s = 5.0
    surf = (tags.get("surface") or "").lower()
    if surf in ("asphalt", "concrete", "paved"):
        s += 0.4
    elif surf in ("paving_stones", "sett"):
        s += 0.0
    elif surf in ("gravel", "compacted", "fine_gravel"):
        s -= 0.7
    elif surf in ("dirt", "unpaved", "ground", "mud", "sand", "grass"):
        s -= 1.3
    return max(1.0, min(5.0, s))

def slope_suit_score(spct):
    if spct <= 3.0:
        return 5.0
    elif spct <= 6.0:
        return 4.0
    elif spct <= 9.0:
        return 3.0
    elif spct <= 12.0:
        return 2.0
    else:
        return 1.0

def suit_class(val):
    if val >= 4.2:
        return "Çok Uygun"
    elif val >= 3.5:
        return "Uygun"
    elif val >= 2.8:
        return "Orta"
    elif val >= 2.0:
        return "Düşük"
    else:
        return "Uygun Değil"

# Count how many ways reference each node so we split only at true intersections
node_deg = {}
valid_ways = []
for wid, el in ways.items():
    tags = el.get("tags", {})
    hw = tags.get("highway", "")
    if not hw or hw in EXCLUDED_HW:
        continue
    if tags.get("access") == "private" and hw not in ("service", "residential"):
        continue
    nds = [nid for nid in el.get("nodes", []) if nid in nodes]
    if len(nds) < 2:
        continue
    valid_ways.append((wid, el, tags, hw, nds))
    for i, nid in enumerate(nds):
        if i == 0 or i == len(nds) - 1:
            node_deg[nid] = node_deg.get(nid, 0) + 2  # endpoints always split
        else:
            node_deg[nid] = node_deg.get(nid, 0) + 1

print(f"    Building segmented road graph from {len(valid_ways)} bike/e-scooter accessible OSM ways ...")

# Build undirected graph for network analysis (segments between intersections)
G = nx.Graph()
road_edges = []
node_xy = {}

def get_node_xy(nid):
    if nid not in node_xy:
        el = nodes[nid]
        node_xy[nid] = pt_to_utm(el["lon"], el["lat"])
    return node_xy[nid]

seg_id = 0
road_lines_for_raster = []

for wid, el, tags, hw, nds in valid_ways:
    cur_nds = [nds[0]]
    for i in range(1, len(nds)):
        cur_nds.append(nds[i])
        is_split = (i == len(nds) - 1) or (node_deg.get(nds[i], 0) > 1)
        if is_split:
            if cur_nds[0] == cur_nds[-1] and len(cur_nds) < 3:
                cur_nds = [nds[i]]
                continue
            coords = [get_node_xy(n) for n in cur_nds]
            line = LineString(coords)
            length_m = line.length
            if length_m < 0.5:
                cur_nds = [nds[i]]
                continue

            # Sample longitudinal road grade % directly from DEM (bilinear, more realistic than cliff cross-slope)
            elev_vals = sample_line_stats(coords, dem_arr, dem_gt, step_m=25.0)
            sl_vals = sample_line_stats(coords, slope_arr, dem_gt, step_m=25.0)
            terrain_slope = float(np.mean(sl_vals)) if sl_vals else 3.0

            elev_u = sample_raster_bilinear(dem_arr, dem_gt, coords[0][0], coords[0][1])
            elev_v = sample_raster_bilinear(dem_arr, dem_gt, coords[-1][0], coords[-1][1])
            if elev_u is not None and elev_v is not None and length_m > 0:
                if len(elev_vals) >= 3:
                    step_len = length_m / (len(elev_vals) - 1)
                    step_grades = [abs(elev_vals[k+1] - elev_vals[k]) / max(step_len, 1.0) * 100.0 for k in range(len(elev_vals) - 1)]
                    long_grade = float(np.mean(step_grades))
                    max_slope = float(np.max(step_grades))
                else:
                    long_grade = abs(elev_v - elev_u) / length_m * 100.0
                    max_slope = long_grade
                long_grade = min(long_grade, 28.0)
                max_slope = min(max_slope, 35.0)
                avg_slope_eff = 0.85 * long_grade + 0.15 * min(terrain_slope, 25.0)
            else:
                elev_u = elev_v = 0.0
                avg_slope_eff = min(terrain_slope, 25.0)
                max_slope = avg_slope_eff

            # Nearby signals & crossings (fast bbox distance)
            mid_x, mid_y = line.interpolate(0.5, normalized=True).coords[0]
            minx, miny, maxx, maxy = line.bounds
            buf = 25.0
            n_sig = 0
            if len(signal_arr) > 0:
                m = (signal_arr[:,0] >= minx - buf) & (signal_arr[:,0] <= maxx + buf) & \
                    (signal_arr[:,1] >= miny - buf) & (signal_arr[:,1] <= maxy + buf)
                n_sig = int(np.sum(m))
            n_cross = 0
            if len(crossing_arr) > 0:
                m = (crossing_arr[:,0] >= minx - buf) & (crossing_arr[:,0] <= maxx + buf) & \
                    (crossing_arr[:,1] >= miny - buf) & (crossing_arr[:,1] <= maxy + buf)
                n_cross = int(np.sum(m))

            # Sample landuse suitability at midpoint
            lu_val = sample_raster(lu_raster, dem_gt, mid_x, mid_y, nodata=-9999.0)
            p_arazi = float(lu_val) if lu_val is not None else 3.0

            width_m, width_src = est_width(tags, hw)
            p_egim = slope_suit_score(avg_slope_eff)
            p_guvenlik = safety_score(tags, hw, width_m, n_sig, n_cross)
            p_genislik = width_surface_score(tags, hw, width_m)

            # Weighted Overlay Suitability Score (1.0 - 5.0)
            # Weights: Slope 35%, Safety 30%, Width/Surface 20%, Landuse 15%
            uygunluk = round(0.35 * p_egim + 0.30 * p_guvenlik + 0.20 * p_genislik + 0.15 * p_arazi, 2)
            u_sinif = suit_class(uygunluk)

            # Cost functions for 3 routing alternatives:
            # Alt 1: Shortest distance (pure meters)
            cost_short = length_m
            # Alt 2: Safest / Low-traffic (penalize high-speed / primary / trunk heavily)
            sec_mult = {
                "cycleway": 0.70, "living_street": 0.75, "pedestrian": 0.85,
                "residential": 0.90, "footway": 0.95, "unclassified": 1.00,
                "service": 1.00, "tertiary": 1.25, "tertiary_link": 1.30,
                "path": 1.15, "track": 1.40,
                "secondary": 2.40, "secondary_link": 2.50,
                "primary": 4.20, "primary_link": 4.40,
                "trunk": 7.50, "trunk_link": 7.50,
            }.get(hw, 1.5)
            safety_factor = sec_mult * (1.25 - 0.10 * p_guvenlik)
            cost_safe = length_m * max(0.55, safety_factor)

            # Alt 3: Optimal Weighted (Slope + Safety + Width + Landuse)
            # Penalize steep segments (>4%) & poor suitability disproportionately for cycling/e-scooter comfort
            slope_penalty = 1.0 + max(0.0, avg_slope_eff - 3.5) * 0.16 + max(0.0, max_slope - 8.0) * 0.08
            suit_factor = (5.4 - uygunluk) / 2.0
            traf_soft = 1.35 if hw in ("trunk", "trunk_link") else (1.15 if hw in ("primary", "primary_link") else 1.0)
            cost_opt = length_m * slope_penalty * suit_factor * traf_soft

            seg_id += 1
            rec = {
                "seg_id": seg_id,
                "osm_id": int(wid),
                "ad": tags.get("name", ""),
                "highway": hw,
                "yuzey": tags.get("surface", "belirtilmemiş"),
                "genislik_m": round(width_m, 1),
                "genislik_kyn": width_src,
                "maxspeed": str(tags.get("maxspeed", "")),
                "uzunluk_m": round(length_m, 2),
                "egim_ort_pct": round(avg_slope_eff, 2),
                "egim_maks_pct": round(max_slope, 2),
                "sinyal_say": n_sig,
                "gecit_say": n_cross,
                "yuksek_trafik": 1 if hw in HIGH_TRAFFIC_HW else 0,
                "puan_egim": round(p_egim, 2),
                "puan_guvenlik": round(p_guvenlik, 2),
                "puan_genislik": round(p_genislik, 2),
                "puan_arazi": round(p_arazi, 2),
                "uygunluk": uygunluk,
                "sinif": u_sinif,
                "geom": line,
            }
            road_edges.append(rec)
            road_lines_for_raster.append((line, uygunluk))

            u, v = cur_nds[0], cur_nds[-1]
            if u != v:
                # If parallel edge exists, keep the one with better cost_opt
                add_it = True
                if G.has_edge(u, v):
                    if cost_opt >= G[u][v]["cost_opt"]:
                        add_it = False
                if add_it:
                    G.add_edge(
                        u, v,
                        seg_id=seg_id,
                        osm_id=int(wid),
                        highway=hw,
                        uzunluk_m=length_m,
                        cost_short=cost_short,
                        cost_safe=cost_safe,
                        cost_opt=cost_opt,
                        egim_ort=avg_slope_eff,
                        egim_maks=max_slope,
                        elev_u=elev_u,
                        elev_v=elev_v,
                        u_node=u,
                        v_node=v,
                        puan_guvenlik=p_guvenlik,
                        uygunluk=uygunluk,
                        yuksek_trafik=1 if hw in HIGH_TRAFFIC_HW else 0,
                        coords=coords,
                    )
            cur_nds = [nds[i]]

# Keep largest connected component for routing
comps = sorted(nx.connected_components(G), key=len, reverse=True)
G_main = G.subgraph(comps[0]).copy()
print(f"    Road segments: {len(road_edges)}, Graph nodes (main component): {G_main.number_of_nodes()} / {G.number_of_nodes()} (total comps: {len(comps)})")

# Compute rasterized Weighted Overlay Suitability Surface (1–5)
# Combines Copernicus DEM slope score (35%) + Road proximity suitability (45% -> represents safety & width & network access) + Landuse score (20%)
# Note: for visual continuous surface across the study area!
from scipy.ndimage import distance_transform_edt, maximum_filter
road_suit_raw = rasterize_lines(road_lines_for_raster, default_val=0.0)
has_road = road_suit_raw > 0
dist_px, idx = distance_transform_edt(~has_road, return_indices=True)
dist_m = dist_px * 25.0
nearest_road_suit = road_suit_raw[idx[0], idx[1]]
# Decay access slightly beyond 200 m from a road
access_penalty = np.clip((dist_m - 150.0) / 500.0, 0.0, 1.5)
road_surface = np.clip(nearest_road_suit - access_penalty, 1.0, 5.0)

suit_raster = np.where(
    valid_slope,
    0.35 * slope_score + 0.45 * road_surface + 0.20 * lu_raster,
    -9999.0,
).astype(np.float32)

suit_tif = os.path.join(PROC, "uygunluk_raster_utm36n.tif")
r_drv = gdal.GetDriverByName("GTiff")
sds = r_drv.Create(suit_tif, cols, rows, 1, gdal.GDT_Float32, options=["COMPRESS=DEFLATE"])
sds.SetGeoTransform(dem_gt)
sds.SetProjection(crs_utm.ExportToWkt())
sband = sds.GetRasterBand(1)
sband.SetNoDataValue(-9999.0)
sband.WriteArray(suit_raster)
sds.FlushCache()
sds = None
print(f"    Saved suitability raster -> {suit_tif}")

# ---------------------------------------------------------------------------
# 5. NETWORK ANALYSIS: 3 ALTERNATIVE ROUTES FOR EVERY KYK DORMITORY
# ---------------------------------------------------------------------------
print("[5/7] Computing 3 route alternatives per KYK dormitory ...")

# Snap nodes lookup
g_nodes = list(G_main.nodes())
g_xy = np.array([node_xy[n] for n in g_nodes])

def snap_to_graph(x, y):
    dists = np.hypot(g_xy[:, 0] - x, g_xy[:, 1] - y)
    idx_min = int(np.argmin(dists))
    return g_nodes[idx_min], float(dists[idx_min])

dest_node, dest_snap = snap_to_graph(cx, cy)
print(f"    Campus snapped to node {dest_node} (snap dist: {dest_snap:.1f} m)")

def extract_route_metrics(path_nodes, d_info, alt_code, alt_name):
    full_coords = []
    tot_len = 0.0
    slope_weighted = 0.0
    max_sl = 0.0
    safety_weighted = 0.0
    suit_weighted = 0.0
    high_traf_len = 0.0
    elev_gain = 0.0
    elev_loss = 0.0

    for i in range(len(path_nodes) - 1):
        u, v = path_nodes[i], path_nodes[i + 1]
        ed = G_main[u][v]
        L = ed["uzunluk_m"]
        tot_len += L
        slope_weighted += ed["egim_ort"] * L
        if ed["egim_maks"] > max_sl:
            max_sl = ed["egim_maks"]
        safety_weighted += ed["puan_guvenlik"] * L
        suit_weighted += ed["uygunluk"] * L
        if ed["yuksek_trafik"]:
            high_traf_len += L

        # Directional coordinates & elevation gain
        if ed["u_node"] == u:
            seg_coords = ed["coords"]
            de = ed["elev_v"] - ed["elev_u"]
        else:
            seg_coords = list(reversed(ed["coords"]))
            de = ed["elev_u"] - ed["elev_v"]

        if de > 0:
            elev_gain += de
        else:
            elev_loss += abs(de)

        if not full_coords:
            full_coords.extend(seg_coords)
        else:
            full_coords.extend(seg_coords[1:])

    len_km = tot_len / 1000.0
    avg_sl = slope_weighted / tot_len if tot_len > 0 else 0.0
    avg_saf = safety_weighted / tot_len if tot_len > 0 else 0.0
    avg_suit = suit_weighted / tot_len if tot_len > 0 else 0.0
    ht_pct = (high_traf_len / tot_len * 100.0) if tot_len > 0 else 0.0

    # Estimated travel time (minutes):
    # Base speed: E-scooter 15 km/h, Bike 12 km/h, adjusted for uphill climb & safety slowing
    scooter_min = (len_km / 15.0) * 60.0 + (elev_gain / 25.0) * 0.6
    bike_min = (len_km / 12.0) * 60.0 + (elev_gain / 25.0) * 1.1

    # Also compute exact elevation profile gain directly from DEM every 25m
    line = LineString(full_coords) if len(full_coords) >= 2 else LineString([(d_info["x"], d_info["y"]), (cx, cy)])
    elev_prof = sample_line_stats(list(line.coords), dem_arr, dem_gt, step_m=25.0)
    if len(elev_prof) >= 2:
        diffs = np.diff(elev_prof)
        elev_gain = float(np.sum(diffs[diffs > 0.5]))
        elev_loss = float(np.sum(np.abs(diffs[diffs < -0.5])))
        scooter_min = (len_km / 15.0) * 60.0 + (elev_gain / 25.0) * 0.6
        bike_min = (len_km / 12.0) * 60.0 + (elev_gain / 25.0) * 1.1

    return {
        "yurt_id": d_info["id"],
        "yurt_adi": d_info["kisa_ad"],
        "ilce": d_info["ilce"],
        "alt_kod": alt_code,
        "alt_adi": alt_name,
        "uzunluk_km": round(len_km, 2),
        "uzunluk_m": round(tot_len, 1),
        "scooter_dk": round(scooter_min, 1),
        "bisiklet_dk": round(bike_min, 1),
        "egim_ort_pct": round(avg_sl, 2),
        "egim_maks_pct": round(max_sl, 2),
        "cikis_m": round(elev_gain, 1),
        "inis_m": round(elev_loss, 1),
        "yuksek_trafik_pct": round(ht_pct, 1),
        "guvenlik_skoru": round(avg_saf, 2),
        "uygunluk_skoru": round(avg_suit, 2),
        "uygunluk_sinifi": suit_class(avg_suit),
        "geom": line,
    }

alt_routes = {"alt1": [], "alt2": [], "alt3": []}
comparison_rows = []

for d in dorms_data:
    orig_node, orig_snap = snap_to_graph(d["x"], d["y"])
    d["snap_m"] = round(orig_snap, 1)
    if orig_node == dest_node:
        continue

    p1 = nx.shortest_path(G_main, orig_node, dest_node, weight="cost_short")
    p2 = nx.shortest_path(G_main, orig_node, dest_node, weight="cost_safe")
    p3 = nx.shortest_path(G_main, orig_node, dest_node, weight="cost_opt")

    r1 = extract_route_metrics(p1, d, "Alt-1", "En Kısa Mesafe")
    r2 = extract_route_metrics(p2, d, "Alt-2", "En Güvenli / Düşük Trafik")
    r3 = extract_route_metrics(p3, d, "Alt-3", "Ağırlıklı Uygun (Eğim+Güvenlik)")

    # Determine recommended alternative per dorm (balanced utility metric)
    # Higher suitability, lower high traffic, lower climb, reasonable length
    min_len = min(r1["uzunluk_km"], r2["uzunluk_km"], r3["uzunluk_km"])
    for r in (r1, r2, r3):
        len_ratio = r["uzunluk_km"] / max(min_len, 0.05)
        r["karar_puani"] = round(
            0.40 * r["uygunluk_skoru"]
            + 0.25 * r["guvenlik_skoru"]
            + 0.20 * (5.0 / max(len_ratio, 1.0))
            - 0.15 * (r["egim_ort_pct"] / 3.0),
            2,
        )
    best = max((r1, r2, r3), key=lambda r: r["karar_puani"])
    for r in (r1, r2, r3):
        r["onerilen"] = "Evet" if r is best else "Hayır"

    alt_routes["alt1"].append(r1)
    alt_routes["alt2"].append(r2)
    alt_routes["alt3"].append(r3)
    comparison_rows.extend([
        {k: v for k, v in r.items() if k != "geom"}
        for r in (r1, r2, r3)
    ])
    print(f"    {d['kisa_ad']:26s} | A1: {r1['uzunluk_km']:.2f}km (eg {r1['egim_ort_pct']:.1f}%, ht {r1['yuksek_trafik_pct']:.0f}%) | A2: {r2['uzunluk_km']:.2f}km (ht {r2['yuksek_trafik_pct']:.0f}%) | A3: {r3['uzunluk_km']:.2f}km (uyg {r3['uygunluk_skoru']:.2f}) -> Önerilen: {best['alt_kod']}")

# Save comparison CSV & Excel-friendly UTF-8-SIG
comp_df = pd.DataFrame(comparison_rows)
csv_path = os.path.join(REPORTS, "guzergah_karsilastirma.csv")
comp_df.to_csv(csv_path, index=False, encoding="utf-8-sig")

# Summary per alternative
sum_df = comp_df.groupby(["alt_kod", "alt_adi"], as_index=False).agg(
    ort_uzunluk_km=("uzunluk_km", "mean"),
    ort_scooter_dk=("scooter_dk", "mean"),
    ort_bisiklet_dk=("bisiklet_dk", "mean"),
    ort_egim_pct=("egim_ort_pct", "mean"),
    ort_cikis_m=("cikis_m", "mean"),
    ort_yuksek_trafik_pct=("yuksek_trafik_pct", "mean"),
    ort_guvenlik=("guvenlik_skoru", "mean"),
    ort_uygunluk=("uygunluk_skoru", "mean"),
    onerilen_sayisi=("onerilen", lambda s: (s == "Evet").sum()),
).round(2)
sum_df.to_csv(os.path.join(REPORTS, "alternatif_ozet.csv"), index=False, encoding="utf-8-sig")

# ---------------------------------------------------------------------------
# 6. WRITE ALL LAYERS TO GEOPACKAGE (EPSG:32636)
# ---------------------------------------------------------------------------
print("[6/7] Writing all layers to GeoPackage:", GPKG_PATH)
drv = ogr.GetDriverByName("GPKG")
ds = drv.CreateDataSource(GPKG_PATH)

def add_layer(name, geom_type, fields, rows_data):
    lyr = ds.CreateLayer(name, srs=crs_utm, geom_type=geom_type, options=["SPATIAL_INDEX=YES"])
    for fname, ftype in fields:
        fd = ogr.FieldDefn(fname, ftype)
        lyr.CreateField(fd)
    defn = lyr.GetLayerDefn()
    for row in rows_data:
        feat = ogr.Feature(defn)
        for fname, _ in fields:
            val = row.get(fname)
            if val is not None:
                if isinstance(val, (np.integer,)):
                    val = int(val)
                elif isinstance(val, (np.floating,)):
                    val = float(val)
                feat.SetField(fname, val)
        feat.SetGeometry(ogr.CreateGeometryFromWkb(row["geom"].wkb))
        lyr.CreateFeature(feat)
    print(f"    Layer '{name}': {len(rows_data)} features")

# Study area boundary polygon (from bbox)
b_sw = pt_to_utm(32.585, 41.175)
b_se = pt_to_utm(32.735, 41.175)
b_ne = pt_to_utm(32.735, 41.283)
b_nw = pt_to_utm(32.585, 41.283)
study_poly = Polygon([b_sw, b_se, b_ne, b_nw, b_sw])

add_layer(
    "calisma_alani_sinir", ogr.wkbPolygon,
    [("ad", ogr.OFTString), ("alan_km2", ogr.OFTReal), ("aciklama", ogr.OFTString)],
    [{"ad": "Karabük Merkez - Safranbolu Çalışma Alanı", "alan_km2": round(study_poly.area / 1e6, 2), "aciklama": "Öğrenci yurtları ile KBÜ Merkez Kampüsü ulaşım koridoru", "geom": study_poly}],
)

add_layer(
    "ogrenci_yurtlari", ogr.wkbPoint,
    [
        ("id", ogr.OFTInteger), ("ad", ogr.OFTString), ("kisa_ad", ogr.OFTString),
        ("ilce", ogr.OFTString), ("mahalle", ogr.OFTString), ("tur", ogr.OFTString),
        ("lat", ogr.OFTReal), ("lon", ogr.OFTReal), ("rakim_m", ogr.OFTReal),
        ("kus_ucusu_km", ogr.OFTReal), ("snap_m", ogr.OFTReal), ("kaynak", ogr.OFTString),
    ],
    dorms_data,
)

add_layer(
    "universite_kampus_nokta", ogr.wkbPoint,
    [("ad", ogr.OFTString), ("lat", ogr.OFTReal), ("lon", ogr.OFTReal), ("rakim_m", ogr.OFTReal), ("kaynak", ogr.OFTString)],
    [{
        "ad": "Karabük Üniversitesi Merkez Kampüsü",
        "lat": campus_lat, "lon": campus_lon,
        "rakim_m": round(sample_raster(dem_arr, dem_gt, cx, cy) or 0.0, 1),
        "kaynak": "OpenStreetMap (way 555820187)",
        "geom": campus_pt,
    }],
)

if campus_poly is not None:
    add_layer(
        "universite_kampus_sinir", ogr.wkbPolygon,
        [("ad", ogr.OFTString), ("alan_ha", ogr.OFTReal)],
        [{"ad": "KBÜ Demir Çelik (Merkez) Kampüsü", "alan_ha": round(campus_poly.area / 1e4, 1), "geom": campus_poly}],
    )

add_layer(
    "ek_noktalar_osm", ogr.wkbPoint,
    [("osm_id", ogr.OFTInteger64), ("ad", ogr.OFTString), ("kategori", ogr.OFTString)],
    extra_pois,
)

add_layer(
    "kavsak_isik_gecit", ogr.wkbPoint,
    [("osm_id", ogr.OFTInteger64), ("tip", ogr.OFTString), ("tip_tr", ogr.OFTString)],
    traffic_features,
)

add_layer(
    "yol_agi_analiz", ogr.wkbLineString,
    [
        ("seg_id", ogr.OFTInteger), ("osm_id", ogr.OFTInteger64), ("ad", ogr.OFTString),
        ("highway", ogr.OFTString), ("yuzey", ogr.OFTString), ("genislik_m", ogr.OFTReal),
        ("genislik_kyn", ogr.OFTString), ("maxspeed", ogr.OFTString), ("uzunluk_m", ogr.OFTReal),
        ("egim_ort_pct", ogr.OFTReal), ("egim_maks_pct", ogr.OFTReal),
        ("sinyal_say", ogr.OFTInteger), ("gecit_say", ogr.OFTInteger),
        ("yuksek_trafik", ogr.OFTInteger), ("puan_egim", ogr.OFTReal),
        ("puan_guvenlik", ogr.OFTReal), ("puan_genislik", ogr.OFTReal),
        ("puan_arazi", ogr.OFTReal), ("uygunluk", ogr.OFTReal), ("sinif", ogr.OFTString),
    ],
    road_edges,
)

route_fields = [
    ("yurt_id", ogr.OFTInteger), ("yurt_adi", ogr.OFTString), ("ilce", ogr.OFTString),
    ("alt_kod", ogr.OFTString), ("alt_adi", ogr.OFTString),
    ("uzunluk_km", ogr.OFTReal), ("uzunluk_m", ogr.OFTReal),
    ("scooter_dk", ogr.OFTReal), ("bisiklet_dk", ogr.OFTReal),
    ("egim_ort_pct", ogr.OFTReal), ("egim_maks_pct", ogr.OFTReal),
    ("cikis_m", ogr.OFTReal), ("inis_m", ogr.OFTReal),
    ("yuksek_trafik_pct", ogr.OFTReal), ("guvenlik_skoru", ogr.OFTReal),
    ("uygunluk_skoru", ogr.OFTReal), ("uygunluk_sinifi", ogr.OFTString),
    ("karar_puani", ogr.OFTReal), ("onerilen", ogr.OFTString),
]
add_layer("alternatif_1_kisa", ogr.wkbLineString, route_fields, alt_routes["alt1"])
add_layer("alternatif_2_guvenli", ogr.wkbLineString, route_fields, alt_routes["alt2"])
add_layer("alternatif_3_dengeli", ogr.wkbLineString, route_fields, alt_routes["alt3"])

add_layer(
    "arazi_kullanimi", ogr.wkbPolygon,
    [("osm_id", ogr.OFTInteger64), ("ad", ogr.OFTString), ("kategori", ogr.OFTString)],
    landuse_polys,
)
add_layer(
    "akarsu_hatlari", ogr.wkbLineString,
    [("osm_id", ogr.OFTInteger64), ("ad", ogr.OFTString), ("tur", ogr.OFTString)],
    water_lines,
)
if water_polys:
    add_layer(
        "su_yuzeyleri", ogr.wkbPolygon,
        [("osm_id", ogr.OFTInteger64), ("ad", ogr.OFTString), ("tur", ogr.OFTString)],
        water_polys,
    )

ds = None

# Save summary JSON for report/project builder
stats = {
    "road_segment_count": len(road_edges),
    "total_road_km": round(sum(r["uzunluk_m"] for r in road_edges) / 1000.0, 1),
    "dem_min_m": round(float(np.nanmin(dem_arr[dem_arr > -1000])), 1),
    "dem_max_m": round(float(np.nanmax(dem_arr)), 1),
    "slope_mean_pct": round(float(np.nanmean(slope_arr[valid_slope])), 1),
    "slope_max_pct": round(float(np.nanmax(slope_arr[valid_slope])), 1),
    "dorms_count": len(dorms_data),
    "signals_count": len(signal_pts),
    "crossings_count": len(crossing_pts),
    "landuse_count": len(landuse_polys),
    "suit_mean": round(float(np.nanmean(suit_raster[suit_raster > 0])), 2),
    "alt_summary": sum_df.to_dict(orient="records"),
    "best_counts": comp_df[comp_df["onerilen"] == "Evet"]["alt_kod"].value_counts().to_dict(),
    "suit_class_km": {
        cls: round(sum(r["uzunluk_m"] for r in road_edges if r["sinif"] == cls) / 1000.0, 1)
        for cls in ["Çok Uygun", "Uygun", "Orta", "Düşük", "Uygun Değil"]
    },
}
with open(os.path.join(REPORTS, "analiz_ozet.json"), "w", encoding="utf-8") as f:
    json.dump(stats, f, ensure_ascii=False, indent=2)

print("[7/7] DONE! Summary:")
print(json.dumps(stats, ensure_ascii=False, indent=2))
