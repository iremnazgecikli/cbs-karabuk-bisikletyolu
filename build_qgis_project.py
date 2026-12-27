import os
import sys

os.environ["QT_QPA_PLATFORM"] = "offscreen"
PROJ_DATA = "/Applications/QGIS-master-0241336.app/Contents/Resources/qgis/proj"
os.environ["PROJ_DATA"] = PROJ_DATA
os.environ["PROJ_LIB"] = PROJ_DATA
os.environ["QGIS_PREFIX_PATH"] = "/Applications/QGIS-master-0241336.app/Contents/Resources/qgis"
os.environ["MPLCONFIGDIR"] = "/tmp/mpl"

from qgis.core import (
    Qgis,
    QgsApplication,
    QgsCategorizedSymbolRenderer,
    QgsColorRampShader,
    QgsCoordinateReferenceSystem,
    QgsFillSymbol,
    QgsLayoutExporter,
    QgsLayoutItemLabel,
    QgsLayoutItemLegend,
    QgsLayoutItemMap,
    QgsLayoutItemPage,
    QgsLayoutItemScaleBar,
    QgsLayoutItemShape,
    QgsLayoutPoint,
    QgsLayoutSize,
    QgsLegendStyle,
    QgsLineSymbol,
    QgsMarkerSymbol,
    QgsPalLayerSettings,
    QgsPrintLayout,
    QgsProject,
    QgsRasterLayer,
    QgsRasterShader,
    QgsRectangle,
    QgsReferencedRectangle,
    QgsRendererCategory,
    QgsSingleBandGrayRenderer,
    QgsSingleBandPseudoColorRenderer,
    QgsSingleSymbolRenderer,
    QgsTextBufferSettings,
    QgsTextFormat,
    QgsUnitTypes,
    QgsVectorLayer,
    QgsVectorLayerSimpleLabeling,
)
from qgis.PyQt.QtCore import Qt
from qgis.PyQt.QtGui import QColor, QFont

# Initialize QGIS headless application
QgsApplication.setPrefixPath("/Applications/QGIS-master-0241336.app/Contents/Resources/qgis", True)
qgs = QgsApplication([], False)
qgs.initQgis()

BASE = "/Users/macbook/Desktop/Karabuk_CBS_Projesi"
PROC = os.path.join(BASE, "data", "processed")
MAPS_OUT = os.path.join(BASE, "outputs", "maps")
os.makedirs(MAPS_OUT, exist_ok=True)

GPKG = os.path.join(PROC, "karabuk_cbs_verileri.gpkg")
QGZ_PATH = os.path.join(BASE, "Karabuk_Mikromobilite_CBS.qgz")

project = QgsProject.instance()
project.clear()
crs = QgsCoordinateReferenceSystem("EPSG:32636")
project.setCrs(crs)
project.setTitle("Karabük İlinde Bisiklet ve Elektrikli Scooter Güzergâhlarının CBS Tabanlı Analizi")

root = project.layerTreeRoot()

# Helper to load vector layer from GeoPackage
def load_vec(table_name, display_name):
    uri = f"{GPKG}|layername={table_name}"
    lyr = QgsVectorLayer(uri, display_name, "ogr")
    if not lyr.isValid():
        raise RuntimeError(f"Failed to load vector layer: {table_name}")
    return lyr

def load_ras(path, display_name):
    lyr = QgsRasterLayer(path, display_name)
    if not lyr.isValid():
        raise RuntimeError(f"Failed to load raster layer: {path}")
    return lyr

def add_to_group(grp, lyr, visible=True):
    project.addMapLayer(lyr, False)
    node = grp.addLayer(lyr)
    node.setItemVisibilityChecked(visible)
    return node

def make_label_settings(field_name, size_pt=9, color="#1F2937", bold=True, buffer_mm=1.0, buffer_color="#FFFFFF", dist_mm=2.0):
    settings = QgsPalLayerSettings()
    settings.fieldName = field_name
    settings.dist = dist_mm
    tf = QgsTextFormat()
    font = QFont("Helvetica", int(round(size_pt)))
    font.setBold(bold)
    tf.setFont(font)
    tf.setSize(size_pt)
    tf.setColor(QColor(color))
    buf = QgsTextBufferSettings()
    buf.setEnabled(True)
    buf.setSize(buffer_mm)
    buf.setColor(QColor(buffer_color))
    tf.setBuffer(buf)
    settings.setFormat(tf)
    return settings

# Create layer groups
grp_pts = root.addGroup("1. Başlangıç ve Hedef Noktaları")
grp_routes = root.addGroup("2. Alternatif Güzergâhlar (Ağ Analizi)")
grp_roads = root.addGroup("3. Yol Ağı ve Uygunluk Analizi")
grp_rasters = root.addGroup("4. Arazi, Eğim ve Uygunluk (Raster)")
grp_context = root.addGroup("5. Çalışma Alanı ve Çevre Verileri")
grp_base = root.addGroup("6. Altlık Haritalar (İnternet Gerekli)")

# --- GROUP 1: Points ---
lyr_campus_pt = load_vec("universite_kampus_nokta", "KBÜ Merkez Kampüsü (Hedef)")
sym_campus = QgsMarkerSymbol.createSimple({
    "name": "star",
    "color": "#DC2626",
    "outline_color": "#FFFFFF",
    "outline_width": "0.6",
    "size": "7.5",
})
lyr_campus_pt.setRenderer(QgsSingleSymbolRenderer(sym_campus))
lbl_campus = make_label_settings("ad", size_pt=9, color="#991B1B", bold=True, buffer_mm=1.3, dist_mm=3.5)
lyr_campus_pt.setLabeling(QgsVectorLayerSimpleLabeling(lbl_campus))
lyr_campus_pt.setLabelsEnabled(True)
add_to_group(grp_pts, lyr_campus_pt, True)

lyr_dorms = load_vec("ogrenci_yurtlari", "KYK Öğrenci Yurtları (Başlangıç)")
dorm_cats = [
    ("KYK Kız", "#7C3AED", "circle", "4.6", "KYK Kız Öğrenci Yurdu"),
    ("KYK Erkek", "#0284C7", "square", "4.4", "KYK Erkek Öğrenci Yurdu"),
]
cats = []
for val, col, shape, sz, lbl in dorm_cats:
    sym = QgsMarkerSymbol.createSimple({
        "name": shape,
        "color": col,
        "outline_color": "#FFFFFF",
        "outline_width": "0.55",
        "size": sz,
    })
    cats.append(QgsRendererCategory(val, sym, lbl))
lyr_dorms.setRenderer(QgsCategorizedSymbolRenderer("tur", cats))
lbl_dorms = make_label_settings("kisa_ad", size_pt=7.5, color="#1E1B4B", bold=True, buffer_mm=1.1, dist_mm=2.4)
lyr_dorms.setLabeling(QgsVectorLayerSimpleLabeling(lbl_dorms))
lyr_dorms.setLabelsEnabled(True)
add_to_group(grp_pts, lyr_dorms, True)

lyr_campus_poly = load_vec("universite_kampus_sinir", "KBÜ Kampüs Sınırı")
sym_cpoly = QgsFillSymbol.createSimple({
    "color": "254,226,226,90",
    "outline_color": "#DC2626",
    "outline_width": "0.65",
    "outline_style": "dash",
})
lyr_campus_poly.setRenderer(QgsSingleSymbolRenderer(sym_cpoly))
add_to_group(grp_pts, lyr_campus_poly, True)

lyr_extra = load_vec("ek_noktalar_osm", "Ek Noktalar (Bisiklet Parkı / Özel Yurt)")
extra_cats = [
    ("Bisiklet Parkı", "#16A34A", "diamond", "3.6"),
    ("Diğer Yurt/Pansiyon", "#64748B", "circle", "3.0"),
    ("Otogar/Terminal", "#EA580C", "triangle", "3.6"),
    ("Üniversite Birimi", "#BE123C", "star", "4.0"),
]
ecats = [
    QgsRendererCategory(val, QgsMarkerSymbol.createSimple({
        "name": sh, "color": c, "outline_color": "#FFFFFF", "outline_width": "0.35", "size": sz
    }), val)
    for val, c, sh, sz in extra_cats
]
lyr_extra.setRenderer(QgsCategorizedSymbolRenderer("kategori", ecats))
add_to_group(grp_pts, lyr_extra, False)

# --- GROUP 2: Alternative Routes ---
lyr_alt3 = load_vec("alternatif_3_dengeli", "Alternatif 3: Ağırlıklı Uygun (Eğim+Güvenlik)")
sym_a3 = QgsLineSymbol.createSimple({
    "color": "#059669",
    "width": "1.6",
    "capstyle": "round",
    "joinstyle": "round",
})
lyr_alt3.setRenderer(QgsSingleSymbolRenderer(sym_a3))
add_to_group(grp_routes, lyr_alt3, True)

lyr_alt2 = load_vec("alternatif_2_guvenli", "Alternatif 2: En Güvenli / Düşük Trafik")
sym_a2 = QgsLineSymbol.createSimple({
    "color": "#2563EB",
    "width": "1.1",
    "line_style": "dash",
    "capstyle": "round",
    "joinstyle": "round",
})
lyr_alt2.setRenderer(QgsSingleSymbolRenderer(sym_a2))
add_to_group(grp_routes, lyr_alt2, True)

lyr_alt1 = load_vec("alternatif_1_kisa", "Alternatif 1: En Kısa Mesafe")
sym_a1 = QgsLineSymbol.createSimple({
    "color": "#DC2626",
    "width": "0.95",
    "line_style": "dot",
    "capstyle": "round",
    "joinstyle": "round",
})
lyr_alt1.setRenderer(QgsSingleSymbolRenderer(sym_a1))
add_to_group(grp_routes, lyr_alt1, True)

# --- GROUP 3: Road Network & Suitability ---
lyr_roads_suit = load_vec("yol_agi_analiz", "Yol Ağı - Güzergâh Uygunluk Sınıfı")
rcats = []
suit_style = [
    ("Çok Uygun", "#047857", "0.75"),
    ("Uygun", "#22C55E", "0.55"),
    ("Orta", "#F59E0B", "0.45"),
    ("Düşük", "#EA580C", "0.45"),
    ("Uygun Değil", "#B91C1C", "0.55"),
]
for val, col, w in suit_style:
    rcats.append(QgsRendererCategory(val, QgsLineSymbol.createSimple({"color": col, "width": w}), val))
lyr_roads_suit.setRenderer(QgsCategorizedSymbolRenderer("sinif", rcats))
add_to_group(grp_roads, lyr_roads_suit, True)

lyr_roads_plain = load_vec("yol_agi_analiz", "Yol Ağı - Hiyerarşi (Genel)")
h_cats = [
    ("trunk", "#B91C1C", "0.9", "Ana Devlet Yolu (D755 vb.)"),
    ("trunk_link", "#B91C1C", "0.65", "Ana Yol Bağlantısı"),
    ("primary", "#DC2626", "0.8", "Birincil Yol"),
    ("primary_link", "#DC2626", "0.55", "Birincil Bağlantı"),
    ("secondary", "#EA580C", "0.7", "İkincil Yol"),
    ("secondary_link", "#EA580C", "0.5", "İkincil Bağlantı"),
    ("tertiary", "#D97706", "0.55", "Üçüncül Cadde"),
    ("residential", "#64748B", "0.3", "Konut İçi Yol"),
    ("living_street", "#0284C7", "0.45", "Yaya Öncelikli Sokak"),
    ("service", "#94A3B8", "0.25", "Servis Yolu"),
    ("footway", "#16A34A", "0.35", "Yaya / Park Yolu"),
    ("pedestrian", "#15803D", "0.45", "Yaya Bölgesi"),
    ("unclassified", "#78716C", "0.3", "Diğer Yol"),
    ("track", "#A8A29E", "0.25", "Toprak / Arazi Yolu"),
]
hcats_obj = [
    QgsRendererCategory(val, QgsLineSymbol.createSimple({"color": c, "width": w}), lbl)
    for val, c, w, lbl in h_cats
]
lyr_roads_plain.setRenderer(QgsCategorizedSymbolRenderer("highway", hcats_obj))
add_to_group(grp_roads, lyr_roads_plain, False)

lyr_traf = load_vec("kavsak_isik_gecit", "Trafik Işığı ve Yaya Geçitleri (OSM)")
tcats = [
    QgsRendererCategory("traffic_signals", QgsMarkerSymbol.createSimple({
        "name": "circle", "color": "#DC2626", "outline_color": "#FFFFFF", "outline_width": "0.3", "size": "3.4"
    }), "Trafik Işığı"),
    QgsRendererCategory("crossing", QgsMarkerSymbol.createSimple({
        "name": "triangle", "color": "#F59E0B", "outline_color": "#1F2937", "outline_width": "0.25", "size": "3.0"
    }), "Yaya Geçidi"),
]
lyr_traf.setRenderer(QgsCategorizedSymbolRenderer("tip", tcats))
add_to_group(grp_roads, lyr_traf, False)

# --- GROUP 4: Rasters (Copernicus DEM, Slope, Hillshade, Suitability) ---
def apply_pseudocolor(ras_lyr, items, min_val, max_val, opacity=0.85):
    shader = QgsRasterShader()
    cr = QgsColorRampShader()
    cr.setColorRampType(Qgis.ShaderInterpolationMethod.Linear)
    cr.setColorRampItemList(items)
    shader.setRasterShaderFunction(cr)
    renderer = QgsSingleBandPseudoColorRenderer(ras_lyr.dataProvider(), 1, shader)
    renderer.setClassificationMin(min_val)
    renderer.setClassificationMax(max_val)
    ras_lyr.setRenderer(renderer)
    ras_lyr.setOpacity(opacity)

lyr_suit_ras = load_ras(os.path.join(PROC, "uygunluk_raster_utm36n.tif"), "Güzergâh Uygunluk Yüzeyi (1–5)")
apply_pseudocolor(lyr_suit_ras, [
    QgsColorRampShader.ColorRampItem(1.0, QColor("#B91C1C"), "1.0 - Uygun Değil"),
    QgsColorRampShader.ColorRampItem(2.0, QColor("#EA580C"), "2.0 - Düşük"),
    QgsColorRampShader.ColorRampItem(3.0, QColor("#FACC15"), "3.0 - Orta"),
    QgsColorRampShader.ColorRampItem(3.8, QColor("#4ADE80"), "3.8 - Uygun"),
    QgsColorRampShader.ColorRampItem(4.6, QColor("#047857"), "4.6+ - Çok Uygun"),
], 1.0, 4.6, opacity=0.82)
add_to_group(grp_rasters, lyr_suit_ras, False)

lyr_slope = load_ras(os.path.join(PROC, "egim_yuzde_utm36n.tif"), "Arazi Eğim Haritası (%) - Copernicus DEM")
apply_pseudocolor(lyr_slope, [
    QgsColorRampShader.ColorRampItem(0.0, QColor("#15803D"), "0–3% (Düz / Çok Uygun)"),
    QgsColorRampShader.ColorRampItem(5.0, QColor("#84CC16"), "3–6% (Hafif / Uygun)"),
    QgsColorRampShader.ColorRampItem(10.0, QColor("#FACC15"), "6–12% (Orta Eğim)"),
    QgsColorRampShader.ColorRampItem(20.0, QColor("#F97316"), "12–20% (Dik)"),
    QgsColorRampShader.ColorRampItem(35.0, QColor("#B91C1C"), ">35% (Çok Dik / Vadi Yamacı)"),
], 0.0, 35.0, opacity=0.85)
add_to_group(grp_rasters, lyr_slope, False)

lyr_dem = load_ras(os.path.join(PROC, "dem_karabuk_utm36n.tif"), "Yükseklik / Copernicus DEM GLO-30 (m)")
apply_pseudocolor(lyr_dem, [
    QgsColorRampShader.ColorRampItem(230.0, QColor("#1D4ED8"), "230 m (Vadi Tabanı)"),
    QgsColorRampShader.ColorRampItem(350.0, QColor("#10B981"), "350 m"),
    QgsColorRampShader.ColorRampItem(550.0, QColor("#FDE047"), "550 m"),
    QgsColorRampShader.ColorRampItem(850.0, QColor("#D97706"), "850 m"),
    QgsColorRampShader.ColorRampItem(1200.0, QColor("#7C2D12"), "1200+ m"),
], 230.0, 1200.0, opacity=0.80)
add_to_group(grp_rasters, lyr_dem, False)

lyr_hs = load_ras(os.path.join(PROC, "kabartma_hillshade_utm36n.tif"), "Kabartma (Hillshade)")
lyr_hs.setOpacity(0.45)
add_to_group(grp_rasters, lyr_hs, True)

# --- GROUP 5: Context Layers ---
lyr_bound = load_vec("calisma_alani_sinir", "Çalışma Alanı Sınırı")
sym_bound = QgsFillSymbol.createSimple({
    "color": "0,0,0,0",
    "outline_color": "#334155",
    "outline_width": "0.6",
    "outline_style": "dash",
})
lyr_bound.setRenderer(QgsSingleSymbolRenderer(sym_bound))
add_to_group(grp_context, lyr_bound, True)

lyr_rivers = load_vec("akarsu_hatlari", "Akarsu Hatları (OSM)")
lyr_rivers.setRenderer(QgsSingleSymbolRenderer(QgsLineSymbol.createSimple({"color": "#3B82F6", "width": "0.65"})))
add_to_group(grp_context, lyr_rivers, True)

lyr_water = load_vec("su_yuzeyleri", "Su Yüzeyleri")
lyr_water.setRenderer(QgsSingleSymbolRenderer(QgsFillSymbol.createSimple({"color": "#93C5FD", "outline_color": "#2563EB", "outline_width": "0.2"})))
add_to_group(grp_context, lyr_water, True)

lyr_lu = load_vec("arazi_kullanimi", "Arazi Kullanımı (OSM)")
lu_palette = [
    ("residential", "#FEF3C7", "Konut Alanı"),
    ("park", "#BBF7D0", "Park Alanı"),
    ("recreation_ground", "#A7F3D0", "Rekreasyon Alanı"),
    ("grass", "#DCFCE7", "Yeşil Alan"),
    ("forest", "#86EFAC", "Orman"),
    ("meadow", "#D9F99D", "Çayır"),
    ("farmland", "#ECFCCB", "Tarım Alanı"),
    ("industrial", "#CBD5E1", "Sanayi Alanı"),
    ("commercial", "#FECACA", "Ticaret Alanı"),
    ("retail", "#FED7AA", "Perakende / Çarşı"),
    ("military", "#E2E8F0", "Askeri Alan"),
    ("cemetery", "#D6D3D1", "Mezarlık"),
    ("sports_centre", "#6EE7B7", "Spor Tesisi"),
    ("stadium", "#34D399", "Stadyum"),
]
lu_cats = [
    QgsRendererCategory(val, QgsFillSymbol.createSimple({
        "color": col, "outline_color": "#94A3B8", "outline_width": "0.1"
    }), lbl)
    for val, col, lbl in lu_palette
]
lyr_lu.setRenderer(QgsCategorizedSymbolRenderer("kategori", lu_cats))
lyr_lu.setOpacity(0.55)
add_to_group(grp_context, lyr_lu, True)

# --- GROUP 6: Online Basemaps (Unchecked by default so offline rendering is instant) ---
osm_uri = "type=xyz&url=https://tile.openstreetmap.org/%7Bz%7D/%7Bx%7D/%7By%7D.png&zmax=19&zmin=0"
lyr_osm = QgsRasterLayer(osm_uri, "OpenStreetMap Standart (Çevrimiçi)", "wms")
if lyr_osm.isValid():
    add_to_group(grp_base, lyr_osm, False)

sat_uri = "type=xyz&url=https://mt1.google.com/vt/lyrs%3Ds%26x%3D%7Bx%7D%26y%3D%7By%7D%26z%3D%7Bz%7D&zmax=20&zmin=0"
lyr_sat = QgsRasterLayer(sat_uri, "Google Uydu Görüntüsü (Çevrimiçi)", "wms")
if lyr_sat.isValid():
    add_to_group(grp_base, lyr_sat, False)

# Also make raster bands show clean Turkish names in legend
lyr_slope.dataProvider().setObjectName("Eğim (%)")
lyr_suit_ras.dataProvider().setObjectName("Uygunluk Skoru")

# Update raster legend label via shader classification mode to Discrete labeled classes? Keep continuous + clean note!
leg_fix_note = ""
# Compute optimal map extent covering all KYK dorms + campus with nice padding
ext = lyr_dorms.extent()
ext.combineExtentWith(lyr_campus_pt.extent())
ext.scale(1.22)
project.viewSettings().setDefaultViewExtent(QgsReferencedRectangle(ext, crs))

# ---------------------------------------------------------------------------
# PRINT LAYOUTS (5 Thematic Maps - Landscape A4, exported at 200 DPI)
# ---------------------------------------------------------------------------
layout_mgr = project.layoutManager()

def build_layout(name, title, subtitle, visible_layers, map_extent, note_text, out_png, legend_layers=None):
    existing = layout_mgr.layoutByName(name)
    if existing:
        layout_mgr.removeLayout(existing)

    layout = QgsPrintLayout(project)
    layout.initializeDefaults()
    layout.setName(name)
    layout_mgr.addLayout(layout)

    # A4 Landscape: 297 x 210 mm
    page = layout.pageCollection().page(0)
    page.setPageSize("A4", QgsLayoutItemPage.Orientation.Landscape)

    # Header bar
    hdr = QgsLayoutItemShape(layout)
    hdr.setShapeType(QgsLayoutItemShape.Shape.Rectangle)
    hdr.attemptMove(QgsLayoutPoint(6, 5, QgsUnitTypes.LayoutUnit.LayoutMillimeters))
    hdr.attemptResize(QgsLayoutSize(285, 19, QgsUnitTypes.LayoutUnit.LayoutMillimeters))
    hdr.setSymbol(QgsFillSymbol.createSimple({"color": "#0F172A", "outline_color": "#0F172A", "outline_width": "0.2"}))
    layout.addLayoutItem(hdr)

    lbl_t = QgsLayoutItemLabel(layout)
    lbl_t.setText(title)
    ft = QFont("Helvetica", 14)
    ft.setBold(True)
    tf_t = QgsTextFormat()
    tf_t.setFont(ft)
    tf_t.setSize(14)
    tf_t.setColor(QColor("#FFFFFF"))
    lbl_t.setTextFormat(tf_t)
    lbl_t.attemptMove(QgsLayoutPoint(11, 7.5, QgsUnitTypes.LayoutUnit.LayoutMillimeters))
    lbl_t.attemptResize(QgsLayoutSize(275, 9, QgsUnitTypes.LayoutUnit.LayoutMillimeters))
    layout.addLayoutItem(lbl_t)

    lbl_s = QgsLayoutItemLabel(layout)
    lbl_s.setText(subtitle)
    fs = QFont("Helvetica", 9)
    tf_s = QgsTextFormat()
    tf_s.setFont(fs)
    tf_s.setSize(8.5)
    tf_s.setColor(QColor("#CBD5E1"))
    lbl_s.setTextFormat(tf_s)
    lbl_s.attemptMove(QgsLayoutPoint(11, 16, QgsUnitTypes.LayoutUnit.LayoutMillimeters))
    lbl_s.attemptResize(QgsLayoutSize(275, 6, QgsUnitTypes.LayoutUnit.LayoutMillimeters))
    layout.addLayoutItem(lbl_s)

    # Map frame
    lmap = QgsLayoutItemMap(layout)
    lmap.setRect(20, 20, 20, 20)
    lmap.attemptMove(QgsLayoutPoint(6, 26, QgsUnitTypes.LayoutUnit.LayoutMillimeters))
    lmap.attemptResize(QgsLayoutSize(218, 174, QgsUnitTypes.LayoutUnit.LayoutMillimeters))
    lmap.setFrameEnabled(True)
    lmap.setBackgroundColor(QColor("#F8FAFC"))
    lmap.setCrs(crs)
    lmap.setLayers(visible_layers)
    lmap.setKeepLayerSet(True)
    lmap.zoomToExtent(map_extent)
    layout.addLayoutItem(lmap)

    # Right sidebar background
    sb = QgsLayoutItemShape(layout)
    sb.setShapeType(QgsLayoutItemShape.Shape.Rectangle)
    sb.attemptMove(QgsLayoutPoint(227, 26, QgsUnitTypes.LayoutUnit.LayoutMillimeters))
    sb.attemptResize(QgsLayoutSize(64, 174, QgsUnitTypes.LayoutUnit.LayoutMillimeters))
    sb.setSymbol(QgsFillSymbol.createSimple({"color": "#F8FAFC", "outline_color": "#CBD5E1", "outline_width": "0.3"}))
    layout.addLayoutItem(sb)

    # Legend
    leg = QgsLayoutItemLegend(layout)
    leg.setTitle("GÖSTERİM")
    leg.setLinkedMap(lmap)
    leg.setAutoUpdateModel(False)
    leg.model().rootGroup().clear()
    for lyr in (legend_layers if legend_layers is not None else visible_layers):
        leg.model().rootGroup().addLayer(lyr)
    leg.setResizeToContents(False)
    leg.setFrameEnabled(False)
    leg.setBackgroundEnabled(False)
    leg.attemptMove(QgsLayoutPoint(229, 29, QgsUnitTypes.LayoutUnit.LayoutMillimeters))
    leg.attemptResize(QgsLayoutSize(60, 118, QgsUnitTypes.LayoutUnit.LayoutMillimeters))
    leg.setStyleFont(QgsLegendStyle.Style.Title, QFont("Helvetica", 9, QFont.Weight.Bold))
    leg.setStyleFont(QgsLegendStyle.Style.Subgroup, QFont("Helvetica", 8, QFont.Weight.Bold))
    leg.setStyleFont(QgsLegendStyle.Style.SymbolLabel, QFont("Helvetica", 7))
    layout.addLayoutItem(leg)

    # Scale bar
    sbar = QgsLayoutItemScaleBar(layout)
    sbar.setLinkedMap(lmap)
    sbar.setStyle("Single Box")
    sbar.setUnits(QgsUnitTypes.DistanceUnit.DistanceKilometers)
    sbar.setUnitLabel("km")
    sbar.setNumberOfSegments(2)
    sbar.setNumberOfSegmentsLeft(0)
    sbar.setUnitsPerSegment(1.0)
    sbar.setHeight(2.5)
    sbar.attemptMove(QgsLayoutPoint(230, 152, QgsUnitTypes.LayoutUnit.LayoutMillimeters))
    sbar.attemptResize(QgsLayoutSize(58, 12, QgsUnitTypes.LayoutUnit.LayoutMillimeters))
    layout.addLayoutItem(sbar)

    # North badge + Metadata note box
    lbl_n = QgsLayoutItemLabel(layout)
    lbl_n.setText("▲ K")
    lbl_n.setHAlign(Qt.AlignmentFlag.AlignHCenter)
    lbl_n.setVAlign(Qt.AlignmentFlag.AlignVCenter)
    tf_n = QgsTextFormat()
    tf_n.setFont(QFont("Helvetica", 9, QFont.Weight.Bold))
    tf_n.setSize(9)
    tf_n.setColor(QColor("#0F172A"))
    lbl_n.setTextFormat(tf_n)
    lbl_n.attemptMove(QgsLayoutPoint(10, 30, QgsUnitTypes.LayoutUnit.LayoutMillimeters))
    lbl_n.attemptResize(QgsLayoutSize(14, 7.5, QgsUnitTypes.LayoutUnit.LayoutMillimeters))
    lbl_n.setBackgroundEnabled(True)
    lbl_n.setBackgroundColor(QColor(255, 255, 255, 225))
    lbl_n.setFrameEnabled(True)
    layout.addLayoutItem(lbl_n)

    lbl_note = QgsLayoutItemLabel(layout)
    lbl_note.setText(note_text)
    tf_no = QgsTextFormat()
    tf_no.setFont(QFont("Helvetica", 7))
    tf_no.setSize(6.5)
    tf_no.setColor(QColor("#334155"))
    lbl_note.setTextFormat(tf_no)
    lbl_note.attemptMove(QgsLayoutPoint(230, 165, QgsUnitTypes.LayoutUnit.LayoutMillimeters))
    lbl_note.attemptResize(QgsLayoutSize(58, 32, QgsUnitTypes.LayoutUnit.LayoutMillimeters))
    layout.addLayoutItem(lbl_note)

    # Footer
    lbl_f = QgsLayoutItemLabel(layout)
    lbl_f.setText("Veri Kaynakları: OpenStreetMap (ODbL), Copernicus DEM GLO-30 (ESA), Resmi Yurt Adresleri  |  Projeksiyon: WGS 84 / UTM Zone 36N (EPSG:32636)  |  Yazılım: QGIS")
    tf_f = QgsTextFormat()
    tf_f.setFont(QFont("Helvetica", 7))
    tf_f.setSize(6.5)
    tf_f.setColor(QColor("#475569"))
    lbl_f.setTextFormat(tf_f)
    lbl_f.attemptMove(QgsLayoutPoint(6, 202, QgsUnitTypes.LayoutUnit.LayoutMillimeters))
    lbl_f.attemptResize(QgsLayoutSize(285, 5, QgsUnitTypes.LayoutUnit.LayoutMillimeters))
    layout.addLayoutItem(lbl_f)

    exporter = QgsLayoutExporter(layout)
    settings = QgsLayoutExporter.ImageExportSettings()
    settings.dpi = 200
    res = exporter.exportToImage(out_png, settings)
    print(f"    Exported layout '{name}' -> {out_png} (status={res})")

# Compute zoomed extent for core corridor (excluding far-north Aişe Ana where helpful, full extent for overview)
ext_full = lyr_dorms.extent()
ext_full.combineExtentWith(lyr_campus_pt.extent())
ext_full.scale(1.18)

ext_core = QgsRectangle(
    min(f.geometry().asPoint().x() for f in lyr_dorms.getFeatures() if f["kisa_ad"] != "Aişe Ana KYK") - 900,
    min(f.geometry().asPoint().y() for f in lyr_dorms.getFeatures() if f["kisa_ad"] != "Aişe Ana KYK") - 900,
    max(f.geometry().asPoint().x() for f in lyr_dorms.getFeatures() if f["kisa_ad"] != "Aişe Ana KYK") + 900,
    max(f.geometry().asPoint().y() for f in lyr_dorms.getFeatures() if f["kisa_ad"] != "Aişe Ana KYK") + 900,
)

# 1. Konum Haritası
build_layout(
    "1_Konum_Haritasi",
    "1. Çalışma Alanı ve Konum Haritası",
    "Karabük Merkez ve Safranbolu KYK Öğrenci Yurtları ile Karabük Üniversitesi Merkez Kampüsü",
    [lyr_campus_pt, lyr_dorms, lyr_campus_poly, lyr_roads_plain, lyr_rivers, lyr_water, lyr_lu, lyr_hs, lyr_bound],
    ext_full,
    "Özet Bilgi:\n• Hedef: KBÜ Merkez Kampüsü\n• Başlangıç: 9 KYK Öğrenci Yurdu\n• İlçe: Karabük Merkez (5),\n  Safranbolu/Bostanbükü (4)\n• Toplam Çalışma Alanı:\n  ~151 km² koridor",
    os.path.join(MAPS_OUT, "1_konum_haritasi.png"),
    legend_layers=[lyr_campus_pt, lyr_dorms, lyr_campus_poly, lyr_rivers, lyr_lu],
)

# 2. Yol Ağı Haritası
build_layout(
    "2_Yol_Agi_Haritasi",
    "2. Öğrenci Yurtları ve Mevcut Yol Ağı Haritası",
    "OpenStreetMap (OSM) Ulaşım Ağı, Trafik Işıkları, Yaya Geçitleri ve Yurt Bağlantıları",
    [lyr_campus_pt, lyr_dorms, lyr_traf, lyr_campus_poly, lyr_roads_plain, lyr_rivers, lyr_lu, lyr_hs],
    ext_full,
    "Yol Ağı İstatistikleri:\n• 6.963 yol segmenti\n• Toplam ağ: 815,4 km\n• 4 trafik ışığı, 15 yaya geçidi\n• Merdiven/otoyol segmentleri\n  mikromobilite için elenmiştir.",
    os.path.join(MAPS_OUT, "2_yol_agi_haritasi.png"),
    legend_layers=[lyr_campus_pt, lyr_dorms, lyr_traf, lyr_roads_plain],
)

# 3. Arazi Eğim Haritası
build_layout(
    "3_Egim_Haritasi",
    "3. Arazi Eğim Haritası (%) — Copernicus DEM GLO-30",
    "Bisiklet ve Elektrikli Scooter Ulaşımına Göre Arazi Eğim Sınıflandırması",
    [lyr_campus_pt, lyr_dorms, lyr_campus_poly, lyr_alt3, lyr_slope],
    ext_full,
    "Eğim Değerlendirmesi:\n• Yükseklik: 229 – 1.550 m\n• 0–3%: Çok Uygun (Düz)\n• 3–6%: Uygun (Hafif Eğim)\n• 6–12%: Orta / Yorucu\n• >12%: Dik / E-scooter zor\n• DEM: 30 m çözünürlük",
    os.path.join(MAPS_OUT, "3_egim_haritasi.png"),
    legend_layers=[lyr_campus_pt, lyr_dorms, lyr_alt3, lyr_slope],
)

# 4. Uygunluk Analizi Haritası (Weighted Overlay)
build_layout(
    "4_Uygunluk_Haritasi",
    "4. Bisiklet ve E-Scooter Güzergâh Uygunluk Haritası",
    "Ağırlıklı Çakıştırma: Eğim (%35) + Güvenlik (%30) + Yol Genişliği/Yüzey (%20) + Arazi (%15)",
    [lyr_campus_pt, lyr_dorms, lyr_campus_poly, lyr_roads_suit, lyr_suit_ras],
    ext_full,
    "Yol Ağı Uygunluk Dağılımı:\n• Çok Uygun: 36,9 km\n• Uygun: 369,8 km\n• Orta: 311,4 km\n• Düşük: 84,9 km\n• Uygun Değil: 12,4 km",
    os.path.join(MAPS_OUT, "4_uygunluk_haritasi.png"),
    legend_layers=[lyr_campus_pt, lyr_dorms, lyr_roads_suit, lyr_suit_ras],
)

    # 5. Alternatif Güzergâhlar Karşılaştırma Haritası (Alt-1 üstte noktalı, Alt-2 orta kesikli, Alt-3 altta kalın zümrüt)
build_layout(
    "5_Alternatif_Guzergahlar",
    "5. Alternatif Güzergâhlar Karşılaştırma Haritası",
    "Alt-1: En Kısa Mesafe  |  Alt-2: En Güvenli / Düşük Trafik  |  Alt-3: Ağırlıklı Uygun (Eğim+Güvenlik)",
    [lyr_campus_pt, lyr_dorms, lyr_campus_poly, lyr_alt1, lyr_alt2, lyr_alt3, lyr_roads_plain, lyr_rivers, lyr_lu, lyr_hs],
    ext_core,
    "Ortalama Değerler (9 KYK):\n• Alt-1 (Kısa): 4,39 km | %29,8\n  yüksek trafik | Eğim %5,85\n• Alt-2 (Güvenli): 5,05 km |\n  %4,5 trafik | Güvenlik 3,83\n• Alt-3 (Dengeli): 4,84 km |\n  Eğim %5,25 | Uygunluk 3,71",
    os.path.join(MAPS_OUT, "5_alternatif_guzergahlar.png"),
    legend_layers=[lyr_campus_pt, lyr_dorms, lyr_alt3, lyr_alt2, lyr_alt1, lyr_rivers],
)

# Also export a full-extent version showing Aişe Ana KYK clearly
build_layout(
    "6_Alternatif_Guzergahlar_Tum_Ilce",
    "5b. Alternatif Güzergâhlar (Tüm Çalışma Alanı / Aişe Ana Dahil)",
    "Karabük Merkez ve Safranbolu (Tokatlı / Aişe Ana KYK dahil) Güzergâh Karşılaştırması",
    [lyr_campus_pt, lyr_dorms, lyr_campus_poly, lyr_alt1, lyr_alt2, lyr_alt3, lyr_roads_plain, lyr_rivers, lyr_hs],
    ext_full,
    "Kuzey Bağlantısı:\n• Aişe Ana KYK (Tokatlı):\n  Alt-1: 9,14 km (%51 trafik)\n  Alt-2: 10,30 km (%2 trafik)\n  Alt-3: 11,34 km (Eğim daha\n  dengeli ve güvenli koridor)",
    os.path.join(MAPS_OUT, "5b_alternatif_guzergahlar_genel.png"),
    legend_layers=[lyr_campus_pt, lyr_dorms, lyr_alt3, lyr_alt2, lyr_alt1],
)

# Save QGIS project (.qgz)
ok = project.write(QGZ_PATH)
print(f"Saved QGIS project -> {QGZ_PATH} (ok={ok})")

qgs.exitQgis()
