#!/usr/bin/env python3
"""Generátor interaktivních mapových HTML přehledů pro Letní dovolenou 2027 (4 EU varianty).

Vytváří 5 propojených HTML souborů v house stylu html-prehled + Leaflet 1.9.4 + reálné silniční
trasy autem z OSRM (cachované v routes_cache.json, za běhu stránky se žádný routing nevolá).

Použití:
    python3 build_maps.py
"""
from __future__ import annotations

import html as _html
import json
import math
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

OUT_DIR = Path(__file__).resolve().parent
CACHE_FILE = OUT_DIR / "routes_cache.json"

PRAGUE = (50.0755, 14.4378)

PAGES_NAV = [
    ("index.html", "Přehled 8 variant"),
    ("ubytovani-slovinsko-hory.html", "🇸🇮 Hory SI · 34 ubytování"),
    ("varianta-a-grado-julske-alpy.html", "A · Grado → Julské Alpy"),
    ("varianta-b-duino-bohinj-rupnik.html", "B · Duino → Bohinj & Rupnik. l. ⭐"),
    ("varianta-c-caorle-osttirol-dolomity.html", "C · Caorle → Osttirol & Dolomity"),
    ("varianta-d-delta-po-trentino.html", "D · Delta del Po → Trentino"),
    ("varianta-1-furlansko.html", "1 · Furlansko"),
    ("varianta-2-gorski-kotar-pivka.html", "2 · Gorski Kotar + Pivka ⭐"),
    ("varianta-3-lika-gacka-paklenica.html", "3 · Lika / Gacka + Paklenica"),
    ("varianta-4-istrie-kamenjak.html", "4 · Vnitrozemí Istrie"),
]

CAT_META = {
    "z1": ("🏠", "#0b6e4f", "Ubytování Z1 (6 nocí)"),
    "z2": ("☕", "#7c3aed", "Ubytování Z2 (3 noci, snídaně)"),
    "adrenalin": ("🌊", "#2563eb", "Canyoning / Kajaky / Zipline"),
    "hrad": ("🏰", "#d97706", "Hrady & pevnosti"),
    "ww2": ("🪖", "#a12622", "2. světová válka"),
    "priroda": ("⛰️", "#15803d", "Hory, soutěsky & jezera"),
    "more": ("🏖️", "#0891b2", "Moře & zátoky"),
    "praha": ("🇨🇿", "#1f2933", "Praha (start / cíl)"),
}

DAY_COLORS = [
    "#1f2933",  # D1 transfer from Prague
    "#0b6e4f",  # D2
    "#2563eb",  # D3
    "#d97706",  # D4
    "#0891b2",  # D5
    "#15803d",  # D6
    "#7c3aed",  # D7 transfer Z1 -> Z2
    "#a12622",  # D8
    "#db2777",  # D9
    "#475569",  # D10 return to Prague
]


def esc(s: str) -> str:
    return _html.escape(str(s), quote=True)


def booking_url(
    query: str,
    zone: str,
    z1_dates: tuple[str, str] = ("2027-07-18", "2027-07-24"),
    z2_dates: tuple[str, str] = ("2027-07-24", "2027-07-27"),
    no_rooms: int = 2,
    direct_url: str | None = None,
) -> str:
    checkin, checkout = z1_dates if zone == "z1" else z2_dates
    common = [
        ("checkin", checkin),
        ("checkout", checkout),
        ("group_adults", "4"),
        ("group_children", "4"),
        ("age", "13"),
        ("age", "13"),
        ("age", "14"),
        ("age", "14"),
        ("no_rooms", str(no_rooms)),
        ("selected_currency", "EUR"),
    ]
    if direct_url:
        sep = "&" if "?" in direct_url else "?"
        return direct_url + sep + urllib.parse.urlencode(common)
    params = [("ss", query)] + common
    return "https://www.booking.com/searchresults.html?" + urllib.parse.urlencode(params)


def booking_region_url(region_query: str, checkin: str, checkout: str, no_rooms: int = 1) -> str:
    params = [
        ("ss", region_query),
        ("checkin", checkin),
        ("checkout", checkout),
        ("group_adults", "4"),
        ("group_children", "4"),
        ("age", "13"),
        ("age", "13"),
        ("age", "14"),
        ("age", "14"),
        ("no_rooms", str(no_rooms)),
        ("selected_currency", "EUR"),
    ]
    return "https://www.booking.com/searchresults.html?" + urllib.parse.urlencode(params)


def airbnb_region_url(region_slug: str, checkin: str, checkout: str) -> str:
    params = [
        ("checkin", checkin),
        ("checkout", checkout),
        ("adults", "4"),
        ("children", "4"),
    ]
    return f"https://www.airbnb.cz/s/{urllib.parse.quote(region_slug)}/homes?" + urllib.parse.urlencode(params)


def holidu_region_url(region_slug: str, checkin: str, checkout: str) -> str:
    params = [
        ("checkin", checkin),
        ("checkout", checkout),
        ("adults", "4"),
        ("children", "4"),
        ("childrenAges", "13,13,14,14"),
    ]
    return f"https://www.holidu.com/s/{urllib.parse.quote(region_slug)}?" + urllib.parse.urlencode(params)


def booking_url_7(
    query: str,
    checkin: str = "2027-07-18",
    checkout: str = "2027-07-23",
    no_rooms: int = 1,
    direct_url: str | None = None,
) -> str:
    common = [
        ("checkin", checkin),
        ("checkout", checkout),
        ("group_adults", "5"),
        ("group_children", "2"),
        ("age", "13"),
        ("age", "15"),
        ("no_rooms", str(no_rooms)),
        ("selected_currency", "EUR"),
    ]
    if direct_url:
        base_url = direct_url.split("?", 1)[0]
        return base_url + "?" + urllib.parse.urlencode(common)
    params = [("ss", query)] + common
    return "https://www.booking.com/searchresults.html?" + urllib.parse.urlencode(params)


def booking_region_url_7(
    region_query: str,
    checkin: str = "2027-07-18",
    checkout: str = "2027-07-23",
    no_rooms: int = 1,
) -> str:
    params = [
        ("ss", region_query),
        ("checkin", checkin),
        ("checkout", checkout),
        ("group_adults", "5"),
        ("group_children", "2"),
        ("age", "13"),
        ("age", "15"),
        ("no_rooms", str(no_rooms)),
        ("selected_currency", "EUR"),
    ]
    return "https://www.booking.com/searchresults.html?" + urllib.parse.urlencode(params)


def airbnb_region_url_7(
    region_slug: str,
    checkin: str = "2027-07-18",
    checkout: str = "2027-07-23",
) -> str:
    params = [
        ("checkin", checkin),
        ("checkout", checkout),
        ("adults", "5"),
        ("children", "2"),
    ]
    return f"https://www.airbnb.cz/s/{urllib.parse.quote(region_slug)}/homes?" + urllib.parse.urlencode(params)


def airbnb_listing_url_7(
    direct_url: str,
    checkin: str = "2027-07-18",
    checkout: str = "2027-07-23",
) -> str:
    base_url = direct_url.split("?", 1)[0]
    params = [
        ("check_in", checkin),
        ("check_out", checkout),
        ("adults", "5"),
        ("children", "2"),
    ]
    return base_url + "?" + urllib.parse.urlencode(params)


def holidu_region_url_7(
    region_slug: str,
    checkin: str = "2027-07-18",
    checkout: str = "2027-07-23",
) -> str:
    params = [
        ("checkin", checkin),
        ("checkout", checkout),
        ("adults", "5"),
        ("children", "2"),
        ("childrenAges", "13,15"),
    ]
    return f"https://www.holidu.com/s/{urllib.parse.quote(region_slug)}?" + urllib.parse.urlencode(params)


def gmaps_search_url(query: str) -> str:
    return "https://www.google.com/maps/search/?api=1&query=" + urllib.parse.quote(query)


def default_zone_rooms(v: dict, zone: str) -> int:
    # Self-catering 6-night mountain zones default to 1 whole house/chalet;
    # breakfast 3-night zones default to 2 rooms/units.
    is_rev = v.get("group") == "reversed"
    if is_rev:
        return 2 if zone == "z1" else 1
    return 1 if zone == "z1" else 2


def gmaps_url(lat: float, lon: float) -> str:
    return f"https://www.google.com/maps/search/?api=1&query={lat:.5f},{lon:.5f}"


def mapycz_url(lat: float, lon: float) -> str:
    return f"https://mapy.cz/zakladni?x={lon:.5f}&y={lat:.5f}&z=14&source=coor&id={lon:.5f},{lat:.5f}"


def gmaps_dir_url(route_pts: list[tuple[float, float]]) -> str:
    if len(route_pts) < 2:
        return gmaps_url(*route_pts[0])
    parts = [f"{lat:.5f},{lon:.5f}" for lat, lon in route_pts]
    return "https://www.google.com/maps/dir/" + "/".join(parts)


IMG_DIR = OUT_DIR / "img"

# Mapování klíče -> (tuple kandidátů: str pro EN Wikipedia nebo (lang, title)) pro stažení náhledů z Wikimedia Commons
THUMB_SOURCES: dict[str, tuple[str | tuple[str, str], ...]] = {
    "praha": (("en", "Prague"),),
    # Varianta 1
    "v1-p-timau": (("it", "Pal_Piccolo"), ("it", "Timau"), ("de", "Kleiner_Pal")),
    "v1-p-opera4": (("it", "Vallo_Alpino"), ("it", "Ugovizza"), ("it", "Malborghetto-Valbruna")),
    "v1-p-sauris": ("Sauris",),
    "v1-p-riocosa": (("it", "Val_d'Arzino"), ("it", "Torrente_Arzino"), ("it", "Vito_d'Asio")),
    "v1-p-cavazzo": (("it", "Lago_di_Cavazzo"), ("en", "Lake_Cavazzo")),
    "v1-p-valalba": (("it", "Riserva_naturale_della_Val_Alba"), ("it", "Moggio_Udinese"), ("en", "Carnic_Alps")),
    "v1-p-gemona": (("it", "Castello_di_Gemona"), ("it", "Gemona_del_Friuli"), ("en", "Gemona_del_Friuli")),
    "v1-p-carnia44": (("en", "Ampezzo"), ("en", "Carnia")),
    "v1-p-cividale": ("Cividale_del_Friuli",),
    "v1-p-skocjan": ("Škocjan_Caves",),
    "v1-p-predjama": ("Predjama_Castle",),
    "v1-p-duino": ("Castello_di_Duino", "Duino"),
    "v1-p-sistiana": ("Miramare_Castle",),
    # Varianta 2
    "v2-p-bajer": (("en", "Gorski_Kotar"), ("hr", "Lokvarsko_jezero")),
    "v2-p-vrazji": (("hr", "Zeleni_vir"), ("hr", "Skrad")),
    "v2-p-brod": (("hr", "Brod_na_Kupi"), ("en", "Brod_na_Kupi")),
    "v2-p-brsec": (("en", "Brseč"), ("hr", "Brseč")),
    "v2-p-trsat": ("Trsat_Castle",),
    "v2-p-risnjak": ("Risnjak_National_Park",),
    "v2-p-kamacnik": (("en", "Vrbovsko"), ("en", "Gorski_Kotar")),
    "v2-p-krk": ("Vrbnik", "Krk"),
    "v2-p-gacka": (("en", "Gacka"), ("hr", "Gacka")),
    "v2-p-snez": ("Snežnik_Castle",),
    "v2-p-rakov": (("sl", "Rakov_Škocjan"), ("en", "Rakov_Škocjan")),
    "v2-p-pivka": ("Park_of_Military_History_Pivka", "Pivka"),
    "v2-p-prem": (("sl", "Grad_Prem"), ("en", "Prem,_Ilirska_Bistrica")),
    "v2-p-grmecica": (("en", "Bohinj"), ("en", "Lake_Bohinj")),
    "v2-p-bohinj": ("Lake_Bohinj",),
    # Varianta 3
    "v3-p-vecka": (("en", "Starigrad,_Zadar_County"), ("hr", "Starigrad_(Zadarska_županija)")),
    "v3-p-paklenica": ("Paklenica",),
    "v3-p-zrmanja": ("Zrmanja",),
    "v3-p-novigrad": (("en", "Novigrad,_Zadar_County"), ("hr", "Novigrad_(Zadarska_županija)")),
    "v3-p-pag": ("Pag_(island)", "Pag"),
    "v3-p-nin": ("Nin,_Croatia", "Nin"),
    "v3-p-tulove": (("hr", "Tulove_grede"), ("en", "Velebit")),
    "v3-p-tesla": (("en", "Nikola_Tesla_Memorial_Center"), ("en", "Smiljan")),
    "v3-p-sinac": (("hr", "Gacka"), ("en", "Otočac")),
    "v3-p-zavratnica": (("hr", "Zavratnica"), ("en", "Zavratnica")),
    "v3-p-nehaj": ("Nehaj_Fortress",),
    "v3-p-velebit": ("Northern_Velebit_National_Park", "Velebit"),
    "v3-p-sokolac": (("en", "Brinje"), ("hr", "Sokolac_(Brinje)")),
    # Varianta 4
    "v4-p-motovun": ("Motovun",),
    "v4-p-ucka": ("Učka",),
    "v4-p-kozljak": (("en", "Učka"), ("hr", "Kožljak")),
    "v4-p-buzet7": (("en", "Buzet"), ("hr", "Buzet")),
    "v4-p-hum": (("en", "Hum,_Croatia"), ("hr", "Hum_(Buzet)")),
    "v4-p-kamenjak": (("hr", "Rt_Kamenjak"), ("en", "Premantura")),
    "v4-p-pazin": ("Pazin_Castle", "Pazin"),
    "v4-p-dvigrad": ("Dvigrad",),
    "v4-p-rabac": (("en", "Rabac"), ("hr", "Rabac")),
    "v4-p-grimani": (("en", "Svetvinčenat"),),
    "v4-p-pula": ("Pula_Arena",),
    "v4-p-puntachristo": (("en", "Pula"), ("hr", "Pula")),
    "v4-p-brijuni": ("Brijuni",),
    # Varianta A (Grado -> Julské Alpy)
    "va-p-aquileia": ("Aquileia",),
    "va-p-grado": ("Grado,_Friuli-Venezia_Giulia", "Barbana_(island)"),
    "va-p-marano": (("it", "Marano_Lagunare"), ("en", "Marano_Lagunare")),
    "va-p-duino": ("Castello_di_Duino", "Duino"),
    "va-p-sistiana": (("it", "Sistiana"), ("en", "Miramare_Castle")),
    "va-p-forthensel": (("it", "Malborghetto-Valbruna"), ("it", "Forte_Hensel")),
    "va-p-fusine": ("Laghi_di_Fusine", "Tarvisio"),
    "va-p-predil": (("it", "Lago_del_Predil"), ("en", "Lake_Predil")),
    "va-p-pericnik": ("Peričnik_Falls", "Vrata_Valley", "Triglav_National_Park"),
    "va-p-kamen": (("sl", "Grad_Kamen"), ("en", "Begunje_na_Gorenjskem")),
    "va-p-bled": ("Bled_Castle", "Lake_Bled"),
    "va-p-zelenci": (("en", "Zelenci"), ("sl", "Zelenci")),
    # Varianta B (Duino -> Bohinj & Rupnikova linie)
    "vb-p-duino": ("Castello_di_Duino", "Duino"),
    "vb-p-sistiana": (("it", "Sistiana"), ("en", "Duino")),
    "vb-p-miramare": ("Miramare_Castle",),
    "vb-p-kleine": (("it", "Kleine_Berlin"), ("en", "Trieste")),
    "vb-p-golivrh": (("sl", "Rupnikova_linija"), ("en", "Rupnik_Line")),
    "vb-p-skofja": ("Škofja_Loka_Castle", "Škofja_Loka"),
    "vb-p-franja": ("Franja_Partisan_Hospital",),
    "vb-p-vogel": (("en", "Vogel_(mountain)"), ("sl", "Vogel")),
    "vb-p-predjama": ("Predjama_Castle",),
    "vb-p-bohinj": ("Lake_Bohinj",),
    # Varianta C (Caorle -> Osttirol & Dolomity)
    "vc-p-vallevecchia": (("it", "Caorle"), ("en", "Caorle")),
    "vc-p-caorle": ("Caorle",),
    "vc-p-concordia": (("it", "Concordia_Sagittaria"), ("en", "Portogruaro")),
    "vc-p-portobuffole": (("it", "Portobuffolé"), ("en", "Portobuffolé")),
    "vc-p-heinfels": ("Heinfels_Castle", "Heinfels", "Sillian"),
    "vc-p-vallo": (("it", "Passo_di_Monte_Croce_di_Comelico"), ("it", "Vallo_Alpino")),
    "vc-p-dobbiaco": (("it", "Dobbiaco"), ("en", "Toblach")),
    "vc-p-braies": ("Lago_di_Braies",),
    "vc-p-galitzen": (("de", "Galitzenklamm"), ("en", "Lienz")),
    "vc-p-bruck": ("Schloss_Bruck_(Lienz)", "Lienz"),
    "vc-p-trecime": ("Tre_Cime_di_Lavaredo",),
    "vc-p-umbal": (("de", "Umbalfälle"), ("en", "Virgen")),
    "vc-p-sappada": ("Sappada",),
    # Varianta D (Delta del Po -> Trentino)
    "vd-p-rosolina": (("it", "Rosolina"), ("en", "Po_Delta")),
    "vd-p-boat": (("it", "Delta_del_Po"), ("en", "Po_Delta")),
    "vd-p-mesola": ("Mesola", "Po_Delta"),
    "vd-p-chioggia": ("Chioggia",),
    "vd-p-beseno": (("it", "Castel_Beseno"), ("en", "Castel_Beseno")),
    "vd-p-buonconsiglio": ("Buonconsiglio_Castle", "Trento"),
    "vd-p-novella": (("it", "Lago_di_Santa_Giustina"), ("it", "Val_di_Non")),
    "vd-p-riosass": (("it", "Fondo_(Borgo_d'Anaunia)"), ("it", "Val_di_Non")),
    "vd-p-ledro": ("Lago_di_Ledro", "Ledro"),
    "vd-p-fortegarda": (("it", "Forte_Garda"), ("en", "Riva_del_Garda")),
    "vd-p-thun": ("Thun_Castle", "Ton,_Trentino", "Val_di_Non"),
    "vd-p-romedio": ("San_Romedio", "Val_di_Non"),
    "vd-p-tovel": (("en", "Lake_Tovel"), ("it", "Lago_di_Tovel")),
    "vd-p-molveno": (("en", "Lake_Molveno"), ("it", "Lago_di_Molveno")),
    # Lokality pro ubytování (fallback náhledy okolí z Wikimedia Commons)
    "loc-sutrio": (("en", "Sutrio"), ("it", "Sutrio")),
    "loc-comeglians": (("en", "Comeglians"), ("it", "Comeglians")),
    "loc-natisone": (("it", "Valli_del_Natisone"), ("en", "Cividale_del_Friuli")),
    "loc-mrkopalj": (("en", "Mrkopalj"), ("en", "Delnice"), ("en", "Gorski_Kotar")),
    "loc-ilirska": (("en", "Ilirska_Bistrica"), ("sl", "Ilirska_Bistrica")),
    "loc-obrovac": (("en", "Obrovac,_Croatia"), ("hr", "Obrovac")),
    "loc-otocac": (("en", "Otočac"), ("hr", "Otočac")),
    "loc-istria": (("en", "Gračišće"), ("en", "Pazin")),
    "loc-gozd": (("en", "Gozd_Martuljek"), ("sl", "Gozd_Martuljek")),
    "loc-sgonico": (("en", "Sgonico"), ("it", "Sgonico")),
    "loc-gorenjavas": (("en", "Gorenja_Vas,_Gorenja_Vas–Poljane"), ("sl", "Sorica")),
    "loc-kartitsch": (("en", "Kartitsch"), ("de", "Kartitsch")),
    "loc-sillian": (("en", "Sillian"), ("de", "Sillian")),
    "loc-cles": (("en", "Cles"), ("it", "Cles")),
    # Slovinské horské lokality pro samostatnou mapu ubytování (ubytovani-slovinsko-hory.html)
    "loc-kranjska-gora": (("en", "Kranjska_Gora"), ("sl", "Kranjska_Gora")),
    "loc-podkoren": (("en", "Podkoren"), ("sl", "Podkoren")),
    "loc-dovje": (("en", "Dovje"), ("sl", "Dovje")),
    "loc-mojstrana": (("en", "Mojstrana"), ("sl", "Mojstrana")),
    "loc-jesenice": (("en", "Jesenice,_Slovenia"), ("sl", "Jesenice")),
    "loc-bohinjska-bistrica": (("en", "Bohinjska_Bistrica"), ("sl", "Bohinjska_Bistrica")),
    "loc-stara-fuzina": (("en", "Stara_Fužina"), ("sl", "Stara_Fužina")),
    "loc-srednja-vas": (("en", "Srednja_Vas_v_Bohinju"), ("en", "Studor_v_Bohinju")),
    "loc-ribcev-laz": (("en", "Ribčev_Laz"), ("en", "Lake_Bohinj")),
    "loc-gorje": (("en", "Pokljuka"), ("en", "Zgornje_Gorje")),
    "loc-tolmin": (("en", "Tolmin"), ("sl", "Tolmin")),
    "loc-kobarid": (("en", "Kobarid"), ("sl", "Kobarid")),
    "loc-bovec": (("en", "Bovec"), ("sl", "Bovec")),
    "loc-most-na-soci": (("en", "Most_na_Soči"), ("sl", "Most_na_Soči")),
    "loc-podbrdo": (("en", "Podbrdo"), ("sl", "Podbrdo")),
    "loc-dreznica": (("en", "Drežnica,_Kobarid"), ("en", "Kobarid")),
}

# Aliasy sdílených míst (reuse už stažených souborů v img/ bez duplicit)
THUMB_ALIAS: dict[str, str] = {
    "v2-p-predjama2": "v1-p-predjama",
    "va-p-opera4": "v1-p-opera4",
    "va-p-grmecica": "v2-p-grmecica",
    "va-p-bohinj": "v2-p-bohinj",
    "vb-p-skocjan": "v1-p-skocjan",
    "vb-p-grmecica": "v2-p-grmecica",
    "vb-p-kamen": "va-p-kamen",
}

# Mapování accommodation_id -> lokální Wikimedia fallback klíč (všechna 48 ubytování mají náhled i offline)
ACCOM_LOCALITY_THUMBS: dict[str, str] = {
    "v1-z1-1": "loc-sutrio",
    "v1-z1-2": "loc-comeglians",
    "v1-z1-3": "v1-p-sauris",
    "v1-z2-1": "loc-natisone",
    "v1-z2-2": "loc-natisone",
    "v1-z2-3": "v1-p-cividale",
    "v2-z1-1": "loc-mrkopalj",
    "v2-z1-2": "loc-mrkopalj",
    "v2-z1-3": "v2-p-bajer",
    "v2-z1-4": "loc-mrkopalj",
    "v2-z2-1": "loc-ilirska",
    "v2-z2-2": "loc-ilirska",
    "v2-z2-3": "v1-p-predjama",
    "v3-z1-1": "loc-obrovac",
    "v3-z1-2": "loc-obrovac",
    "v3-z1-3": "v3-p-paklenica",
    "v3-z2-1": "loc-otocac",
    "v3-z2-2": "loc-otocac",
    "v3-z2-3": "loc-otocac",
    "v4-z1-1": "v4-p-buzet7",
    "v4-z1-2": "loc-istria",
    "v4-z1-3": "loc-istria",
    "v4-z2-1": "loc-istria",
    "v4-z2-2": "loc-istria",
    "v4-z2-3": "loc-istria",
    "va-z1-1": "va-p-aquileia",
    "va-z1-2": "va-p-aquileia",
    "va-z1-3": "va-p-aquileia",
    "va-z1-4": "va-p-aquileia",
    "va-z2-1": "loc-gozd",
    "va-z2-2": "loc-gozd",
    "va-z2-3": "loc-gozd",
    "va-z2-4": "loc-gozd",
    "va-z2-5": "loc-gozd",
    "vb-z1-1": "vb-p-sistiana",
    "vb-z1-2": "loc-sgonico",
    "vb-z1-3": "vb-p-sistiana",
    "vb-z2-1": "loc-gorenjavas",
    "vb-z2-2": "loc-gorenjavas",
    "vb-z2-3": "loc-gorenjavas",
    "vc-z1-1": "vc-p-caorle",
    "vc-z1-2": "vc-p-caorle",
    "vc-z1-3": "vc-p-caorle",
    "vc-z2-1": "loc-kartitsch",
    "vc-z2-2": "loc-kartitsch",
    "vc-z2-3": "loc-sillian",
    "vd-z1-1": "vd-p-boat",
    "vd-z1-2": "vd-p-boat",
    "vd-z1-3": "vd-p-boat",
    "vd-z2-1": "loc-cles",
    "vd-z2-2": "vd-p-ledro",
    "vd-z2-3": "loc-cles",
    # Samostatná mapa ubytování Slovinsko (34 objektů)
    "si-sava-01": "loc-jesenice",
    "si-sava-02": "loc-dovje",
    "si-sava-03": "loc-kranjska-gora",
    "si-sava-04": "loc-jesenice",
    "si-sava-05": "loc-kranjska-gora",
    "si-sava-06": "loc-podkoren",
    "si-sava-07": "loc-gozd",
    "si-sava-08": "loc-kranjska-gora",
    "si-sava-09": "loc-podkoren",
    "si-sava-10": "loc-podkoren",
    "si-sava-11": "loc-dovje",
    "si-sava-12": "loc-gozd",
    "si-bohinj-01": "loc-bohinjska-bistrica",
    "si-bohinj-02": "loc-bohinjska-bistrica",
    "si-bohinj-03": "loc-ribcev-laz",
    "si-bohinj-04": "loc-stara-fuzina",
    "si-bohinj-05": "loc-srednja-vas",
    "si-bohinj-06": "loc-gorje",
    "si-bohinj-07": "loc-gorje",
    "si-bohinj-08": "loc-bohinjska-bistrica",
    "si-bohinj-09": "loc-bohinjska-bistrica",
    "si-bohinj-10": "loc-stara-fuzina",
    "si-soca-01": "loc-most-na-soci",
    "si-soca-02": "loc-kobarid",
    "si-soca-03": "loc-tolmin",
    "si-soca-04": "loc-podbrdo",
    "si-soca-05": "loc-bovec",
    "si-soca-06": "loc-dreznica",
    "si-soca-07": "loc-kobarid",
    "si-soca-08": "loc-podbrdo",
    "si-soca-09": "loc-kobarid",
    "si-soca-10": "loc-tolmin",
    "si-soca-11": "loc-tolmin",
    "si-soca-12": "loc-most-na-soci",
}


def ensure_thumbnails() -> dict[str, str]:
    """Stáhne náhledy z multi-jazyčného Wikipedia REST API do img/<key>.jpg (funguje i offline)."""
    IMG_DIR.mkdir(parents=True, exist_ok=True)
    ua = "Dovolena2027Planner/1.0 (https://github.com/zdenekzed; personal trip planner)"
    result: dict[str, str] = {}
    for key, entries in THUMB_SOURCES.items():
        dst = IMG_DIR / f"{key}.jpg"
        if dst.exists() and dst.stat().st_size > 2000:
            result[key] = f"img/{key}.jpg"
            continue
        for entry in entries:
            lang, title = entry if isinstance(entry, tuple) else ("en", entry)
            api = f"https://{lang}.wikipedia.org/api/rest_v1/page/summary/{urllib.parse.quote(title)}"
            req = urllib.request.Request(api, headers={"User-Agent": ua})
            for attempt in range(2):
                try:
                    time.sleep(0.25)
                    with urllib.request.urlopen(req, timeout=10) as r:
                        data = json.loads(r.read().decode("utf-8"))
                    thumb_url = data.get("thumbnail", {}).get("source")
                    if not thumb_url:
                        break
                    img_req = urllib.request.Request(thumb_url, headers={"User-Agent": ua})
                    with urllib.request.urlopen(img_req, timeout=14) as ir:
                        raw = ir.read()
                    if len(raw) > 2000:
                        dst.write_bytes(raw)
                        result[key] = f"img/{key}.jpg"
                        print(f"  [IMG] {key}.jpg ({len(raw)//1024} KB) <- {lang}:{title}")
                        break
                except Exception as exc:
                    if "429" in str(exc) and attempt == 0:
                        time.sleep(2.0)
                        continue
                    print(f"  [IMG WARN] {key} ({lang}:{title}): {exc}")
                    break
            if key in result:
                break
    for alias_id, target_id in THUMB_ALIAS.items():
        if target_id in result:
            result[alias_id] = result[target_id]
    return result


def haversine_km(p1: tuple[float, float], p2: tuple[float, float]) -> float:
    r = 6371.0
    lat1, lon1 = math.radians(p1[0]), math.radians(p1[1])
    lat2, lon2 = math.radians(p2[0]), math.radians(p2[1])
    dlat, dlon = lat2 - lat1, lon2 - lon1
    a = math.sin(dlat / 2) ** 2 + math.cos(lat1) * math.cos(lat2) * math.sin(dlon / 2) ** 2
    return 2 * r * math.asin(math.sqrt(a))


def load_cache() -> dict:
    if CACHE_FILE.exists():
        try:
            return json.loads(CACHE_FILE.read_text(encoding="utf-8"))
        except Exception:
            return {}
    return {}


def save_cache(cache: dict) -> None:
    CACHE_FILE.write_text(json.dumps(cache, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")


def fetch_route(waypoints: list[tuple[float, float]], cache: dict) -> dict:
    """Vrátí {'coords': [[lat, lon], ...], 'km': float, 'min': int, 'fallback': bool}."""
    if len(waypoints) < 2:
        return {"coords": [[p[0], p[1]] for p in waypoints], "km": 0.0, "min": 0, "fallback": False}

    key = ";".join(f"{lat:.4f},{lon:.4f}" for lat, lon in waypoints)
    if key in cache and not cache[key].get("fallback"):
        return cache[key]

    coord_str = ";".join(f"{lon:.5f},{lat:.5f}" for lat, lon in waypoints)
    url = f"https://router.project-osrm.org/route/v1/driving/{coord_str}?overview=simplified&geometries=geojson"
    req = urllib.request.Request(url, headers={"User-Agent": "dovolena-2027-map-builder/1.0"})
    try:
        time.sleep(0.28)
        with urllib.request.urlopen(req, timeout=12) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        if data.get("code") == "Ok" and data.get("routes"):
            r = data["routes"][0]
            coords = [[round(pt[1], 5), round(pt[0], 5)] for pt in r["geometry"]["coordinates"]]
            # Downsample very long geometries slightly to keep HTML crisp & fast
            if len(coords) > 220:
                step = max(1, len(coords) // 180)
                coords = coords[::step] + ([coords[-1]] if coords[-1] != coords[::step][-1] else [])
            out = {
                "coords": coords,
                "km": round(r["distance"] / 1000.0, 1),
                "min": int(round(r["duration"] / 60.0)),
                "fallback": False,
            }
            cache[key] = out
            return out
    except (urllib.error.URLError, TimeoutError, ValueError, KeyError) as exc:
        print(f"  [WARN] OSRM fallback pro {key[:40]}...: {exc}")

    dist = sum(haversine_km(waypoints[i], waypoints[i + 1]) for i in range(len(waypoints) - 1)) * 1.25
    out = {
        "coords": [[round(lat, 5), round(lon, 5)] for lat, lon in waypoints],
        "km": round(dist, 1),
        "min": int(round(dist / 75.0 * 60)),
        "fallback": True,
    }
    cache[key] = out
    return out


# ---------------------------------------------------------------------------
# DATA: single source of truth mirrored from dovolena-leto-2027-4-varianty.md
# ---------------------------------------------------------------------------

VARIANTS = [
    {
        "id": "v1",
        "file": "varianta-1-furlansko.html",
        "color": "#0b6e4f",
        "short_title": "1 · Furlansko: Carnia + Val Natisone",
        "title": "Varianta 1: Furlansko — Carnia + Val Natisone (IT + přesah SI)",
        "subtitle": "Ne 18. 7. – Út 27. 7. 2027 · 10 dní / 9 nocí · 8 osob · nejkratší cesta, vysoké Alpy, canyoning Rio Cosa i bunkr Kriegsmarine pod hradem Duino.",
        "badge": "Nejkratší cesta",
        "country": "IT + SI (100 % EU / Schengen)",
        "drive_summary": "~650 km / 6,5–7,5 h",
        "drive_route_note": "České Budějovice → Linz → Tauern → Villach → Tolmezzo / Sutrio",
        "lead_summary": "Rio Pielungo / Cosa (od 12 let)",
        "castles_summary": "Duino, Predjama, Miramare, Gemona / Gorizia",
        "ww2_summary": "Bunkr Kriegsmarine (1943) pod Duinem, Opera 4 Ugovizza, Cavazzo, Kleine Berlin, Carnia 1944 (+ 1. sv. v. Pal Piccolo)",
        "budget_stay_total": "37–48 tis. Kč",
        "budget_stay_fam": "18,5–24 tis. Kč",
        "budget_act_fam": "14–17,5 tis. Kč",
        "budget_total_fam": "55,5–70,5 tis. Kč",
        "z1_label": "Carnia (6 nocí: Ne 18. 7. – So 24. 7., vlastní vaření)",
        "z1_target": "21 000 – 27 000 Kč celkem za 8 os. (cca 140–180 €/noc)",
        "z2_label": "Val Natisone / Cividale del Friuli (3 noci: So 24. 7. – Út 27. 7., se snídaní)",
        "z2_target": "16 000 – 21 000 Kč celkem za 8 os. (cca 210–275 €/noc)",
        "z1_region": {"q": "Carnia, Sutrio, Italy", "slug": "Carnia--Italy"},
        "z2_region": {"q": "Cividale del Friuli, Italy", "slug": "Cividale-del-Friuli--Italy"},
        "z1_rep": (46.5122, 13.1333),
        "z2_rep": (46.0933, 13.4317),
        "accommodations": [
            {
                "id": "v1-z1-1", "zone": "z1", "name": "Albergo Diffuso Borgo Soandri", "place": "Sutrio",
                "lat": 46.5122, "lon": 13.1333, "price": "~120–170 €/noc celkem",
                "desc": "Tradiční kamenné domy a rozlehlé apartmány roztroušené po klidné alpské vesnici (žádný hotel). Jednotky pro 6–8 osob nebo 2 sousední apartmány s kuchyní. Bonus: volitelná Colazione Diffusa (košík s místními sýry, mlékem a pečivem ke dveřím).",
                "tip": "Poptat napřímo přes recepci — na portálech se zobrazuje jen zlomek velkých jednotek.",
                "url": "https://www.albergodiffuso.org/", "url_label": "albergodiffuso.org",
                "booking_q": "Albergo Diffuso Borgo Soandri Sutrio",
            },
            {
                "id": "v1-z1-2", "zone": "z1", "name": "Albergo Diffuso Comeglians", "place": "Povolaro / Maranzanis / Tualis",
                "lat": 46.5133, "lon": 12.8936, "price": "~130–185 €/noc celkem",
                "desc": "Zrekonstruované kamenné a dřevěné domy v tichých osadách pod Monte Zoncolan. Vlastní kuchyně, naprostý klid, výborné zázemí pro túry v Karnských Alpách i rychlý výjezd do Tolmezza.",
                "tip": "V přímé poptávce uvést 8 osob, 6 nocí Ne–So a preferenci 2 koupelen.",
                "url": "https://www.albergodiffuso.it/", "url_label": "albergodiffuso.it",
                "photo_url": "https://wi-stretch.s3.eu-west-1.amazonaws.com/stretch-s3-albergodiffuso/images/original/45da0ca9-166e-4884-811e-a64eb93e9c85/acae0019b4af8b20189289903a6eebabc5291aaf.jpg",
                "booking_q": "Albergo Diffuso Comeglians",
            },
            {
                "id": "v1-z1-3", "zone": "z1", "name": "Albergo Diffuso Sauris", "place": "Sauris di Sopra / di Sotto",
                "lat": 46.4658, "lon": 12.7072, "price": "~150–200 €/noc celkem",
                "desc": "Alpské dřevěné chalety a tradiční domy s kuchyní přímo u tyrkysového Lago di Sauris a Zipline Sauris — nejvýše položená a nejchladnější základna. (Bonus na samotě: Chalet Navauce Raveo nebo Agriturismo Bosco di Museis Cercivento.)",
                "tip": "Poptat větší chalet nebo 2 propojené jednotky napřímo na webu.",
                "url": "https://www.albergodiffusosauris.com/", "url_label": "albergodiffusosauris.com",
                "photo_url": "https://www.albergodiffusosauris.com/wp-content/uploads/2024/04/BorgoSanLorenzo_estate_EmmaBarreca-scaled.jpg",
                "booking_q": "Albergo Diffuso Sauris",
            },
            {
                "id": "v1-z2-1", "zone": "z2", "name": "Agriturismo Monte Del Re", "place": "San Pietro al Natisone",
                "lat": 46.1292, "lon": 13.4872, "price": "~210–260 €/noc celkem (2 jedn.)",
                "desc": "Přímo v zeleném údolí Natisone, velká zahrada, terasa a výhled na hory. Hodnocení kolem 9/10; část jednotek má i vlastní kuchyňku a zahrádku. K moři a jeskyním ~45–55 min.",
                "tip": "Rezervovat 2 rodinné jednotky pro 4 + 4 a potvrdit snídani.",
                "url": "https://agriturismomontedelre.it/2024/index.html", "url_label": "agriturismomontedelre.it",
                "booking_q": "Agriturismo Monte Del Re San Pietro al Natisone",
            },
            {
                "id": "v1-z2-2", "zone": "z2", "name": "Agriturismo Scribano", "place": "Prepotto (u Cividale)",
                "lat": 46.0461, "lon": 13.4792, "price": "~220–275 €/noc celkem (2 pokoje)",
                "desc": "Tichá vinařská oblast hned u slovinských hranic se zahradou a hodnocením nad 9,5/10. Vyhlášená bohatá domácí snídaně z místních surovin a velmi vstřícní majitelé.",
                "tip": "Včas poptat dostupnost 2 rodinných apartmánů pro 8 osob.",
                "url": "https://www.scribanovini.it/", "url_label": "scribanovini.it",
                "booking_q": "Agriturismo Scribano Prepotto",
            },
            {
                "id": "v1-z2-3", "zone": "z2", "name": "Agriturismo La di Buiat", "place": "Cividale del Friuli",
                "lat": 46.0933, "lon": 13.4317, "price": "~215–270 €/noc celkem (2 pokoje)",
                "desc": "Uprostřed vinic a naprostého klidu kousek od historického Cividale. Prostorné moderní pokoje (některé s balkony), bohatá sladká i slaná snídaně. (Alternativa s vyhřívaným bazénem: Agriturismo Ai Casali.)",
                "tip": "Poptat přes Booking nebo napřímo.",
                "url": None, "url_label": None,
                "booking_q": "Agriturismo La di Buiat Cividale del Friuli",
            },
        ],
        "pois": [
            {"id": "v1-p-timau", "cat": "ww2", "name": "Pal Piccolo / Freikofel (Timau) — zákopy 1. sv. v.", "lat": 46.5844, "lon": 12.9992, "days": [2], "price": "Zdarma (horská túra)", "age": "Bez omezení", "desc": "Otevřené muzeum horských zákopů 1. světové války v Karnských Alpách. Chladný horský den s výhledy na Rakousko i Itálii.", "url": None},
            {"id": "v1-p-opera4", "cat": "ww2", "name": "Forte Beisner – Opera 4 (Ugovizza, Vallo Alpino)", "lat": 46.5142, "lon": 13.4728, "days": [2], "price": "Dle vypsaného termínu", "age": "Bez omezení", "desc": "Velitelský podzemní bunkr italského Alpského valu ze 30. let, později využívaný NATO do r. 1992. Přístupný pouze s průvodcem na předchozí rezervaci (LandScapes / Frontiera Est).", "url": "https://www.landscapesvalcanale.eu/"},
            {"id": "v1-p-sauris", "cat": "adrenalin", "name": "Lago di Sauris & Zipline Sauris", "lat": 46.4533, "lon": 12.7253, "days": [3], "price": "~35–39 €/os. (zipline)", "age": "Od 10 let, 35–120 kg", "desc": "Tyrkysové alpské jezero obklopené dřevěnou vesnicí Sauris di Sopra a parádní přelet na zipline nad jezerem a údolím.", "url": "https://www.ziplinesauris.com/"},
            {"id": "v1-p-riocosa", "cat": "adrenalin", "name": "Canyoning Rio Pielungo / Rio Cosa (Val d'Arzino)", "lat": 46.2789, "lon": 12.9317, "days": [4], "price": "~70 €/os. (vč. výbavy)", "age": "OK od 12 let (plavec)", "desc": "Hravý krasový kaňon s přírodními skluzavkami, skoky do tůní, jeskyněmi a slaňováním. Záložní volba za hranicí: slovinský Sušec (10–12+). POZOR: ban pod 14–15 let na Rio Simon a Val Raccolana!", "url": None},
            {"id": "v1-p-cavazzo", "cat": "priroda", "name": "Lago di Cavazzo & bunkry Vallo Alpino", "lat": 46.3319, "lon": 13.0631, "days": [4], "price": "Zdarma", "age": "Bez omezení", "desc": "Největší přírodní jezero Furlanska na odpolední koupání + v okolních svazích betonové objekty a ústí chodeb Vallo Alpino (exteriéry volně, dovnitř jen s opatrností a čelovkou).", "url": None},
            {"id": "v1-p-valalba", "cat": "priroda", "name": "Soutěska a horská túra Val Alba", "lat": 46.4258, "lon": 13.2189, "days": [5], "price": "Zdarma", "age": "Bez omezení", "desc": "Divoká, málo navštěvovaná přírodní rezervace a horská túra s vodopády a zbytky starých vojenských cest (alternativa: Monte Zoncolan / Lago di Barcis).", "url": None},
            {"id": "v1-p-gemona", "cat": "hrad", "name": "Castello di Gemona", "lat": 46.2756, "lon": 13.1403, "days": [5], "price": "Zdarma (zahrady/vyhlídka)", "age": "Bez omezení", "desc": "Hradní vyhlídka nad historickým městem Gemona del Friuli při odpolední cestě z Val Alba.", "url": None},
            {"id": "v1-p-carnia44", "cat": "ww2", "name": "Muzeum partyzánské republiky Carnia 1944 (Ampezzo)", "lat": 46.4167, "lon": 12.7908, "days": [6], "price": "Nízké vstupné", "age": "Bez omezení", "desc": "Expozice svobodné partyzánské republiky Carnia z roku 1944 — silný příběh 2. světové války v Alpách. Doplněno horským dnem v oblasti Forni di Sopra / Val Resia / Lago di Fusine.", "url": None},
            {"id": "v1-p-cividale", "cat": "hrad", "name": "Cividale del Friuli (UNESCO) & řeka Natisone", "lat": 46.0931, "lon": 13.4317, "days": [7], "price": "Zdarma (most/město)", "age": "Bez omezení", "desc": "Ikonický Ďáblův most, longobardská historie UNESCO a koupání v průzračných tůních řeky Natisone při přesunu do druhé základny.", "url": None},
            {"id": "v1-p-skocjan", "cat": "priroda", "name": "Škocjanské jeskyně (UNESCO, SI)", "lat": 45.6639, "lon": 13.9894, "days": [8], "price": "16 € dosp. / 7,50 € (6–17 let)", "age": "Bez omezení", "desc": "Obří podzemní kaňon se stálou teplotou 12 °C — perfektní únik před letním vedrem. V létě rezervovat časový slot předem.", "url": None},
            {"id": "v1-p-predjama", "cat": "hrad", "name": "Predjamský hrad (SI)", "lat": 45.8156, "lon": 14.1267, "days": [8], "price": "Standardní vstupné", "age": "Bez omezení", "desc": "Největší skalní hrad světa vytesaný do ústí obří jeskyně (~25 min od Škocjanských jeskyní).", "url": None},
            {"id": "v1-p-duino", "cat": "ww2", "name": "Castello di Duino + německý bunkr Kriegsmarine (1943)", "lat": 45.7722, "lon": 13.6039, "days": [9], "price": "Bunkr v ceně vstupenky na hrad", "age": "Bez omezení", "desc": "Hrad přímo na vápencovém útesu nad mořem a pod ním 400 m² německého bunkru vytesaného 18 m ve skále r. 1943 (otevřeno denně v letní sezóně). Navazuje útesová Rilke stezka.", "url": "https://www.castellodiduino.it/"},
            {"id": "v1-p-sistiana", "cat": "more", "name": "Sistiana, Miramare & Terst (Kleine Berlin)", "lat": 45.7025, "lon": 13.7125, "days": [9], "price": "Pláže volné / Miramare dle webu", "age": "Bez omezení", "desc": "Odpolední koupání a kajaky pod útesy u Sistiany a bílého zámku Miramare. Alternativně římská Aquileia nebo podzemní protiletecké kryty Kleine Berlin v Terstu.", "url": None},
        ],
        "days": [
            {"day": 1, "date": "Ne 18. 7.", "title": "Příjezd z Prahy do Carnie", "plan": "Příjezd do Sutria / Carnie, ubytování, nákup, podvečerní procházka Sutrio / Tolmezzo.", "route": [PRAGUE, (46.5122, 13.1333)], "poi_ids": []},
            {"day": 2, "date": "Po 19. 7.", "title": "Hory & válečná historie", "plan": "Otevřené muzeum zákopů Pal Piccolo / Freikofel (Timau) nebo podle vypsaného termínu komentovaná prohlídka bunkru Vallo Alpino Opera 4 (Ugovizza).", "route": [(46.5122, 13.1333), (46.5844, 12.9992), (46.5142, 13.4728), (46.5122, 13.1333)], "poi_ids": ["v1-p-timau", "v1-p-opera4"]},
            {"day": 3, "date": "Út 20. 7.", "title": "Lago di Sauris & Zipline", "plan": "Túra kolem tyrkysového Lago di Sauris + Zipline Sauris (od 10 let, ~35–39 €/os.) + dřevěná vesnice Sauris di Sopra.", "route": [(46.5122, 13.1333), (46.4533, 12.7253), (46.5122, 13.1333)], "poi_ids": ["v1-p-sauris"]},
            {"day": 4, "date": "St 21. 7.", "title": "Canyoning Rio Cosa + jezero & bunkry", "plan": "Canyoning Rio Pielungo / Rio Cosa (Val d'Arzino, ~70 €/os., od 12 let) + odpolední koupání v Lago di Cavazzo a exteriéry bunkrů Vallo Alpino.", "route": [(46.5122, 13.1333), (46.2789, 12.9317), (46.3319, 13.0631), (46.5122, 13.1333)], "poi_ids": ["v1-p-riocosa", "v1-p-cavazzo"]},
            {"day": 5, "date": "Čt 22. 7.", "title": "Soutěska Val Alba & hrad Gemona", "plan": "Divoká soutěska a horská túra Val Alba + odpolední zastávka na hradě Castello di Gemona (alternativa: Lago di Barcis).", "route": [(46.5122, 13.1333), (46.4258, 13.2189), (46.2756, 13.1403), (46.5122, 13.1333)], "poi_ids": ["v1-p-valalba", "v1-p-gemona"]},
            {"day": 6, "date": "Pá 23. 7.", "title": "Volnější horský den & Carnia 1944", "plan": "Karnské / Julské Alpy (Forni di Sopra / Val Resia / Lago di Fusine) + expozice partyzánské republiky Carnia 1944 v Ampezzu.", "route": [(46.5122, 13.1333), (46.4167, 12.7908), (46.5122, 13.1333)], "poi_ids": ["v1-p-carnia44"]},
            {"day": 7, "date": "So 24. 7.", "title": "Přesun do Val Natisone + Cividale", "plan": "Přesun ~1 h do druhé základny, cestou Cividale del Friuli (UNESCO, Ďáblův most) a koupání v tůních řeky Natisone. Check-in se snídaní.", "route": [(46.5122, 13.1333), (46.0931, 13.4317)], "poi_ids": ["v1-p-cividale"]},
            {"day": 8, "date": "Ne 25. 7.", "title": "Škocjanské jeskyně & Predjamský hrad", "plan": "Škocjanské jeskyně (UNESCO, 12 °C!) + skalní Predjamský hrad (~25 min dál) → navečer koupání u Sistiany.", "route": [(46.0933, 13.4317), (45.6639, 13.9894), (45.8156, 14.1267), (45.7025, 13.7125), (46.0933, 13.4317)], "poi_ids": ["v1-p-skocjan", "v1-p-predjama"]},
            {"day": 9, "date": "Po 26. 7.", "title": "Hrad Duino, bunkr 1943 & moře", "plan": "Castello di Duino vč. německého bunkru Kriegsmarine (1943) + útesová Rilke stezka + koupání / kajaky u Sistiany a Miramare (příp. Aquileia nebo Kleine Berlin).", "route": [(46.0933, 13.4317), (45.7722, 13.6039), (45.7025, 13.7125), (46.0933, 13.4317)], "poi_ids": ["v1-p-duino", "v1-p-sistiana"]},
            {"day": 10, "date": "Út 27. 7.", "title": "Odjezd domů do Prahy", "plan": "Po domácí snídani odjezd do Prahy mimo víkendové dopravní kolony.", "route": [(46.0933, 13.4317), PRAGUE], "poi_ids": []},
        ],
        "budget": [
            ("Ubytování (9 nocí)", "37 000 – 48 000 Kč", "18 500 – 24 000 Kč", "6 nocí Carnia (21–27 tis.) + 3 noci Val Natisone se snídaní (16–21 tis.)"),
            ("Aktivity & vstupy", "—", "14 000 – 17 500 Kč", "Rio Cosa (~7 tis.) + Zipline Sauris (~3,5–3,9 tis.) + Škocjanské jeskyně (~1,2 tis.) + Duino/bunkr, Predjama, Opera 4 / Miramare"),
            ("Doprava (1 auto)", "—", "9 000 – 11 000 Kč", "Palivo (~1 600 km vč. výletů), AT + SI známka, tauernské mýto, IT dálnice"),
            ("Jídlo & pití", "—", "14 000 – 18 000 Kč", "6 dní vlastní vaření + 3× snídaně v ceně + pár restaurací"),
            ("Celkem orientačně", "—", "55 500 – 70 500 Kč", "Nejlepší poměr zážitků, vzdálenosti a chladného horského klimatu"),
        ],
        "checklist": [
            "Leden–únor 2027: poslat přímý e-mail na Borgo Soandri / Comeglians / Sauris (Ne 18. 7. – So 24. 7.) a na agriturisma ve Val Natisone (So 24. 7. – Út 27. 7.) — ušetří 10–15 % provize.",
            "Písemně ověřit celkovou cenu vč. úklidu a pobytové taxy, počet koupelen pro 8 osob a u 2. základny podobu snídaně.",
            "Březen–květen 2027: rezervovat canyoning Rio Pielungo / Cosa a písemně potvrdit věkový limit 12+ pro 13leté dítě (vyhnout se Rio Simon a Val Raccolana!).",
            "Ověřit letní termíny komentovaných prohlídek bunkru Opera 4 (Ugovizza) na landscapesvalcanale.eu a případně včas zamluvit slot na Škocjanské jeskyně.",
            "Červen 2027: dálniční známky AT + SI a offline mapy. Stačí občanské průkazy, platí běžný EU roaming.",
        ],
    },
    {
        "id": "v2",
        "file": "varianta-2-gorski-kotar-pivka.html",
        "color": "#7c3aed",
        "short_title": "2 · Gorski Kotar + Pivka ⭐",
        "title": "Varianta 2: Gorski Kotar & Kvarner + Slovinská Notranjska / Pivka (HR + SI)",
        "subtitle": "Ne 18. 7. – Út 27. 7. 2027 · 10 dní / 9 nocí · 8 osob · Váš favorit: chladné lesy, moře, canyoning Grmečica, kajaky Gacka, 5 hradů i ponorka P-913 Zeta uvnitř.",
        "badge": "⭐ Váš favorit",
        "country": "HR + SI (100 % EU / Schengen)",
        "drive_summary": "~700–760 km / 7–7,5 h (zpět ~6,5 h)",
        "drive_route_note": "Tam: Vídeň → Maribor → Záhřeb → Delnice / Fužine · Zpět: Pivka → Lublaň → Maribor → Graz / Linz",
        "lead_summary": "Canyoning Grmečica (8–10+) + kajaky Gacka",
        "castles_summary": "5 hradů: Snežnik, Predjama, Prem, Trsat, Brod na Kupi / Drivenik / Krk",
        "ww2_summary": "Park vojenske zgodovine Pivka (tanky + ponorka P-913 Zeta uvnitř), pevnost Primož, bunkry Katarina",
        "budget_stay_total": "38–49 tis. Kč",
        "budget_stay_fam": "19–24,5 tis. Kč",
        "budget_act_fam": "12,5–16,5 tis. Kč",
        "budget_total_fam": "55–71 tis. Kč",
        "z1_label": "Gorski Kotar (6 nocí: Ne 18. 7. – So 24. 7., vlastní vaření)",
        "z1_target": "23 000 – 30 000 Kč celkem za 8 os. (cca 155–205 €/noc — standardní chalupy s vířivkou/zahradou)",
        "z2_label": "Slovinská Notranjska / Brkini / Pivka (3 noci: So 24. 7. – Út 27. 7., se snídaní)",
        "z2_target": "15 000 – 19 000 Kč celkem za 8 os. (cca 200–255 €/noc za 2 rodinné pokoje/apartmány)",
        "z1_region": {"q": "Gorski Kotar, Croatia", "slug": "Gorski-Kotar--Croatia"},
        "z2_region": {"q": "Pivka, Slovenia", "slug": "Pivka--Slovenia"},
        "z1_note": "Ověřeno živě 30. 12. 2026: první 3 ubytování jsou volná jako 1 celý dům/chalupa (no_rooms=1). Chalet Alpin Mrkopalj je ponechán jako 4. možnost — zatím jen nemá otevřený letní kalendář 2027 (otevřeno do února 2027).",
        "z2_note": "Ověřeno živě 30. 12. 2026: všechna 3 vypsaná ubytování jsou volná se snídaní. Původní tipy: Pri Andrejevih je pro 8 osob z větší části vyprodané (zbývá 1 pokoj), Pri Požarju je pouze pro dospělé a nemá otevřený letní kalendář 2027. Další volná alternativa se snídaní: Farm Stay Ivankotovi (Prem, 1 393 €, 9,8/10).",
        "z1_rep": (45.3156, 14.8556),
        "z2_rep": (45.6542, 14.1847),
        "accommodations": [
            {
                "id": "v2-z1-1", "zone": "z1", "name": "Chalet Calla", "place": "Sunger / Mrkopalj",
                "lat": 45.3236, "lon": 14.8225, "price": "2 805 € celkem / 6 nocí (125 m², vířivka + sauna)",
                "desc": "Horská chalupa až pro 8 osob v tichém borovém lese na samotě — soukromí, plná kuchyň, venkovní vyhřívaná vířivka, finská sudová sauna, krb a společenská konoba pro dvě rodiny.",
                "tip": "Dražší, ale špičkově hodnocená (10/10) — na Bookingu hledat jako 1 celý dům (no_rooms=1).",
                "url": None, "url_label": None,
                "booking_q": "Chalet Calla Sunger Mrkopalj",
                "booking_direct": "https://www.booking.com/hotel/hr/chalet-calla.cs.html",
                "avail_badge": "✅ Volné 18.–24. 7. · 2 805 € · 10/10",
                "rooms": 1,
            },
            {
                "id": "v2-z1-2", "zone": "z1", "name": "Kuća za odmor Curl", "place": "Delnice",
                "lat": 45.3981, "lon": 14.8009, "price": "1 004 € celkem / 6 nocí (celý dům pro 8 os.)",
                "desc": "Výborně hodnocený celý prázdninový dům (10/10) v zeleném centru Gorského Kotaru — skvělá cena výrazně pod rozpočtem a perfektní poloha na NP Risnjak, Kvarner i soutěsky.",
                "tip": "Skvělý poměr cena/hodnocení pro 2 rodiny na 6 nocí (rezervovat jako 1 celý dům).",
                "url": None, "url_label": None,
                "booking_q": "Kuca za odmor Curl Delnice",
                "booking_direct": "https://www.booking.com/hotel/hr/apartman-curl.cs.html",
                "avail_badge": "✅ Volné 18.–24. 7. · 1 004 € · 10/10",
                "rooms": 1,
            },
            {
                "id": "v2-z1-3", "zone": "z1", "name": "Pine & Oak Holiday Home", "place": "Fužine",
                "lat": 45.3050, "lon": 14.7144, "price": "1 033–1 087 € celkem / 6 nocí (bezplatné storno, vířivka)",
                "desc": "Útulná dřevěná chalupa se zahradou, grilem a soukromou venkovní vířivkou u horského jezera Bajer — jen ~30 min dolů k moři na Kvarneru. (Pozor: na Bookingu zadávat jako 1 celý dům!)",
                "tip": "Ověřená volná chalupa s bezplatným stornem; velmi dobrá cena pod 200 €/noc.",
                "url": None, "url_label": None,
                "booking_q": "Pine & Oak Holiday Home Fuzine",
                "booking_direct": "https://www.booking.com/hotel/hr/casa-arriba-fuzine1.cs.html",
                "avail_badge": "✅ Volné 18.–24. 7. · 1 033 € · 9,3/10",
                "rooms": 1,
            },
            {
                "id": "v2-z1-4", "zone": "z1", "name": "Chalet Alpin Mrkopalj", "place": "Mrkopalj",
                "lat": 45.3156, "lon": 14.8556, "price": "~165–215 €/noc celkem (orientačně — kalendář 07/2027 zatím neotevřen)",
                "desc": "Prostorný horský dům se 4 ložnicemi a 3 koupelnami, plně vybavenou kuchyní, venkovním krbem, terasou a vířivkou (hodnocení 9,8/10). Na Bookingu má zatím otevřené jen zimní termíny do února 2027.",
                "tip": "Kalendář na léto 2027 ještě není otevřený — zkontrolovat později na Bookingu jako 1 celý dům (no_rooms=1).",
                "url": None, "url_label": None,
                "booking_q": "Chalet Alpin Mrkopalj",
                "booking_direct": "https://www.booking.com/hotel/hr/chalet-alpin-mrkopalj.cs.html",
                "avail_badge": "⏳ Kalendář 07/2027 zatím neotevřen (jen do 02/2027) · 9,8/10",
                "rooms": 1,
            },
            {
                "id": "v2-z2-1", "zone": "z2", "name": "Domačija Bubec", "place": "Ilirska Bistrica",
                "lat": 45.5667, "lon": 14.2450, "price": "765 € celkem / 3 noci (bezplatné storno, snídaně)",
                "desc": "Výborně hodnocená venkovská usedlost s domácí snídaní (vlastní pršut, farmářská vejce) a pstruhovou farmou na místě. Klid v přírodě, ~35 min k moři i ~20 min k Vojenskému muzeu Pivka.",
                "tip": "Top poměr cena/kvalita se snídaní a bezplatným stornem — ověřeno volné pro 8 os.",
                "url": "https://domacija-bubec.si/", "url_label": "domacija-bubec.si",
                "photo_url": "https://domacija-bubec.si/wp-content/uploads/2023/06/Slide1_new.jpg",
                "booking_q": "Domacija Bubec Ilirska Bistrica",
                "booking_direct": "https://www.booking.com/hotel/si/domacija-bubec.cs.html",
                "avail_badge": "✅ Volné 24.–27. 7. · 765 € · 9,5/10",
            },
            {
                "id": "v2-z2-2", "zone": "z2", "name": "Pension Patrik", "place": "Hrušica (10 km od Ilirské Bistrice)",
                "lat": 45.5403, "lon": 14.1211, "price": "900 € celkem / 3 noci (se snídaní)",
                "desc": "Rodinný penzion v klidné krajině Brkini s vlastní kuchyní, snídaní v ceně a pohodlným dojezdem do Pivky, Ilirské Bistrice i k moři.",
                "tip": "Spolehlivá alternativa, pokud by Domačija Bubec mezitím obsadila.",
                "url": "https://www.pensionpatrik.com/", "url_label": "pensionpatrik.com",
                "booking_q": "Pension Patrik Hrusica",
                "booking_direct": "https://www.booking.com/hotel/si/pension-patrik.cs.html",
                "avail_badge": "✅ Volné 24.–27. 7. · 900 € · 9,1/10",
            },
            {
                "id": "v2-z2-3", "zone": "z2", "name": "Bed & Breakfast Adelsberg Inn", "place": "Postojna (u Predjamy a Pivky)",
                "lat": 45.7873, "lon": 14.1593, "price": "1 239 € celkem / 3 noci (se snídaní; 1 166 € bez)",
                "desc": "Skvěle položený B&B penzion mezi Predjamským hradem a Vojenským muzeem Pivka, blízko dálničního nájezdu na úterní rychlý návrat domů.",
                "tip": "Dobrá záloha blíže k Postojně a Predjamě (možno se snídaní i bez ní).",
                "url": None, "url_label": None,
                "booking_q": "Bed and Breakfast Adelsberg Inn Postojna",
                "booking_direct": "https://www.booking.com/hotel/si/apartmaji-kraa-na.cs.html",
                "avail_badge": "✅ Volné 24.–27. 7. · 1 239 € · 9,2/10",
            },
        ],
        "pois": [
            {"id": "v2-p-bajer", "cat": "priroda", "name": "Jezero Bajer & Lokvarsko jezero", "lat": 45.3592, "lon": 14.7494, "days": [1, 4], "price": "Zdarma", "age": "Bez omezení", "desc": "Chladná horská jezera Gorského Kotaru — podvečerní procházka po příjezdu i koupání po túře v NP Risnjak.", "url": None},
            {"id": "v2-p-vrazji", "cat": "priroda", "name": "Soutěsky Vražji prolaz & Zeleni vir", "lat": 45.4267, "lon": 14.8925, "days": [2], "price": "Nízké vstupné", "age": "Bez omezení", "desc": "Dramatická úzká soutěska nad potokem, můstky a vodopád v chladném stínu lesa.", "url": None},
            {"id": "v2-p-brod", "cat": "hrad", "name": "Frankopanský hrad Brod na Kupi", "lat": 45.4658, "lon": 14.8539, "days": [2], "price": "Malé vstupné", "age": "Bez omezení", "desc": "Středověké sídlo rodu Frankopanů přímo v údolí řeky Kupy na chorvatsko-slovinském pomezí.", "url": None},
            {"id": "v2-p-brsec", "cat": "more", "name": "Pláž Klančac (Brseč) / Mošćenička Draga", "lat": 45.1778, "lon": 14.2361, "days": [3], "price": "Zdarma", "age": "Bez omezení", "desc": "Jedna z nejhezčích skalnatých zátok na Kvarneru pod útesy — sjezd z Gorského Kotaru ~35–45 min.", "url": None},
            {"id": "v2-p-trsat", "cat": "ww2", "name": "Hrad Trsat & bunkry Alpského valu Katarina (Rijeka)", "lat": 45.3328, "lon": 14.4556, "days": [3], "price": "Zdarma / muzeum dle ceníku", "age": "Bez omezení", "desc": "Strategická pevnost nad Kvarnerským zálivem a nad ní pozůstatky italských podzemních bunkrů a opevnění Katarina z 2. sv. války (vycházkový okruh).", "url": None},
            {"id": "v2-p-risnjak", "cat": "priroda", "name": "NP Risnjak (Veliki Risnjak 1 528 m)", "lat": 45.4197, "lon": 14.6967, "days": [4], "price": "Vstupné do NP", "age": "Bez omezení", "desc": "Krásná chladná hřebenovka nad lesy s výhledem na Alpy i moře (snadnější alternativa: soutěska Kamačnik).", "url": None},
            {"id": "v2-p-kamacnik", "cat": "priroda", "name": "Soutěska Kamačnik (Vrbovsko)", "lat": 45.3675, "lon": 15.0592, "days": [4], "price": "Nízké vstupné", "age": "Bez omezení", "desc": "Alternativní klidná soutěska po dřevěných lávkách kolem průzračného potoka.", "url": None},
            {"id": "v2-p-krk", "cat": "more", "name": "Ostrov Krk — Vrbnik / Stara Baška (bezplatný most)", "lat": 45.0758, "lon": 14.6750, "days": [5], "price": "Most zdarma", "age": "Bez omezení", "desc": "Skalnaté zátoky, kajaky a šnorchlování mimo hlavní hotelová letoviska + cestou hrad Drivenik / Krk.", "url": None},
            {"id": "v2-p-gacka", "cat": "adrenalin", "name": "Průhledné kajaky na řece Gacka", "lat": 44.8417, "lon": 15.3208, "days": [6], "price": "Dle půjčovny", "age": "Bez omezení", "desc": "Volitelný páteční sjezd ~50 min z Gorského Kotaru na pádlování v křišťálové řece Gacka (alternativa: výstup na Snežnik 1 796 m nebo gril u chalupy).", "url": None},
            {"id": "v2-p-snez", "cat": "hrad", "name": "Vodní hrad Snežnik (SI)", "lat": 45.6808, "lon": 14.4694, "days": [7], "price": "Nízké vstupné", "age": "Bez omezení", "desc": "Pohádkový renesanční hrad obklopený vodním příkopem v chladných lesích Notranjské skoro bez davů.", "url": None},
            {"id": "v2-p-rakov", "cat": "priroda", "name": "Rakov Škocjan (krasové přírodní mosty)", "lat": 45.7889, "lon": 14.2975, "days": [7], "price": "Zdarma", "age": "Bez omezení", "desc": "Tiché krasové údolí s dvěma obřími přírodními mosty a jeskyní cestou do druhé základny u Pivky.", "url": None},
            {"id": "v2-p-pivka", "cat": "ww2", "name": "Park vojenske zgodovine Pivka + ponorka P-913 Zeta + pevnost Primož", "lat": 45.6769, "lon": 14.1917, "days": [8], "price": "12 € / 6–7 €; s ponorkou ~14 € / 8,50 €; Primož 7 € / 5 €", "age": "Bez omezení (rezervovat!)", "desc": "Největší vojenské muzeum regionu: tanky 2. sv. války (Sherman, T-34, Stuart…), letadla, prohlídka vnitřku skutečné ponorky P-913 Zeta a podzemní pevnosti Alpského valu Primož (nutná rezervace min. 5 dní předem!).", "url": "https://www.parkvojaskezgodovine.si/"},
            {"id": "v2-p-prem", "cat": "hrad", "name": "Hrad Prem (nad řekou Rekou)", "lat": 45.6042, "lon": 14.1828, "days": [8], "price": "Malé vstupné", "age": "Bez omezení", "desc": "Středověký hrad nad klidným údolím kousek od Pivky a Ilirské Bistrice.", "url": None},
            {"id": "v2-p-predjama2", "cat": "hrad", "name": "Predjamský hrad (SI)", "lat": 45.8156, "lon": 14.1267, "days": [8], "price": "Standardní vstupné", "age": "Bez omezení", "desc": "Největší skalní hrad světa zasazený v ústí jeskyně (~20 min od Pivky).", "url": None},
            {"id": "v2-p-grmecica", "cat": "adrenalin", "name": "Canyoning Grmečica (u Bohinje, SI)", "lat": 46.2781, "lon": 13.9492, "days": [9], "price": "~75–105 €/os. (vč. výbavy)", "age": "OK od 8–10 let (min. 135 cm)", "desc": "Dobrodružnější krasová soutěska se skoky, skluzavkami a slaňováním vodopádů (~1 h 15 min po dálnici z Pivky; lehčí alternativa: Jerečica od 8 let).", "url": None},
            {"id": "v2-p-bohinj", "cat": "priroda", "name": "Bohinjské jezero (SI)", "lat": 46.2789, "lon": 13.8617, "days": [9], "price": "Zdarma (parkování placené)", "age": "Bez omezení", "desc": "Ledovcové alpské jezero na odpolední koupání a relax hned po canyoningu Grmečica.", "url": None},
        ],
        "days": [
            {"day": 1, "date": "Ne 18. 7.", "title": "Příjezd z Prahy do Gorského Kotaru", "plan": "Příjezd (~7–7,5 h po dálnici v EU), ubytování, nákup, podvečerní procházka u jezera Bajer / Lokve.", "route": [PRAGUE, (45.3156, 14.8556)], "poi_ids": ["v2-p-bajer"]},
            {"day": 2, "date": "Po 19. 7.", "title": "Soutěsky & frankopanský hrad", "plan": "Chladný zelený den — soutěsky Vražji prolaz & Zeleni vir + frankopanský hrad Brod na Kupi.", "route": [(45.3156, 14.8556), (45.4267, 14.8925), (45.4658, 14.8539), (45.3156, 14.8556)], "poi_ids": ["v2-p-vrazji", "v2-p-brod"]},
            {"day": 3, "date": "Út 20. 7.", "title": "Moře Brseč + hrad Trsat & bunkry Katarina", "plan": "Sjezd na skalnatou zátoku Brseč (pláž Klančac) → podvečerní hrad Trsat (Rijeka) a zastávka u bunkrů Alpského valu Katarina.", "route": [(45.3156, 14.8556), (45.1778, 14.2361), (45.3328, 14.4556), (45.3156, 14.8556)], "poi_ids": ["v2-p-brsec", "v2-p-trsat"]},
            {"day": 4, "date": "St 21. 7.", "title": "NP Risnjak & horská jezera", "plan": "Túra v NP Risnjak (Veliki Risnjak 1 528 m) nebo soutěska Kamačnik + koupání v jezeře Lokvarsko / Bajer.", "route": [(45.3156, 14.8556), (45.4197, 14.6967), (45.3592, 14.7494), (45.3156, 14.8556)], "poi_ids": ["v2-p-risnjak", "v2-p-kamacnik", "v2-p-bajer"]},
            {"day": 5, "date": "Čt 22. 7.", "title": "Ostrov Krk (most zdarma) & hrad", "plan": "Přes bezplatný most na ostrov Krk (skalnaté zátoky Vrbnik / Stara Baška, kajaky a šnorchlování) + hrad Drivenik / Krk.", "route": [(45.3156, 14.8556), (45.0758, 14.6750), (45.3156, 14.8556)], "poi_ids": ["v2-p-krk"]},
            {"day": 6, "date": "Pá 23. 7.", "title": "Kajaky na Gacce / Snežnik / relax", "plan": "Volitelně ~50 min na průhledné kajaky na křišťálové řece Gacka, nebo výšlap na Snežnik (1 796 m), příp. gril u chalupy.", "route": [(45.3156, 14.8556), (44.8417, 15.3208), (45.3156, 14.8556)], "poi_ids": ["v2-p-gacka"]},
            {"day": 7, "date": "So 24. 7.", "title": "Přesun do Slovinska: hrad Snežnik & Rakov Škocjan", "plan": "Krátký přesun bez hraničních kontrol (~1 h), cestou vodní hrad Snežnik a krasové mosty Rakov Škocjan. Check-in na farmě se snídaní.", "route": [(45.3156, 14.8556), (45.6808, 14.4694), (45.7889, 14.2975), (45.6542, 14.1847)], "poi_ids": ["v2-p-snez", "v2-p-rakov"]},
            {"day": 8, "date": "Ne 25. 7.", "title": "Pivka: tanky, ponorka Zeta, pevnost Primož & hrady", "plan": "Park vojenske zgodovine Pivka (tanky 2. sv. války, ponorka P-913 Zeta uvnitř, pevnost Primož) + odpoledne hrad Prem nebo Predjamský hrad.", "route": [(45.6542, 14.1847), (45.6769, 14.1917), (45.8156, 14.1267), (45.6042, 14.1828), (45.6542, 14.1847)], "poi_ids": ["v2-p-pivka", "v2-p-prem", "v2-p-predjama2"]},
            {"day": 9, "date": "Po 26. 7.", "title": "Canyoning Grmečica & Bohinjské jezero", "plan": "Canyoning Grmečica (~75–105 €/os., od 8–10 let, ~1 h 15 min po dálnici) + odpolední koupání v ledovcovém Bohinjském jezeře.", "route": [(45.6542, 14.1847), (46.2781, 13.9492), (46.2789, 13.8617), (45.6542, 14.1847)], "poi_ids": ["v2-p-grmecica", "v2-p-bohinj"]},
            {"day": 10, "date": "Út 27. 7.", "title": "Návrat z Pivky do Prahy (~6,5 h)", "plan": "Po domácí farmářské snídani krátký návrat po dálnici přes Lublaň–Maribor–Graz/Linz mimo víkendové kolony.", "route": [(45.6542, 14.1847), PRAGUE], "poi_ids": []},
        ],
        "budget": [
            ("Ubytování (9 nocí)", "38 000 – 49 000 Kč", "19 000 – 24 500 Kč", "6 nocí Gorski Kotar (23–30 tis.) + 3 noci Notranjska/Pivka se snídaní (15–19 tis.)"),
            ("Aktivity & vstupy", "—", "12 500 – 16 500 Kč", "Grmečica (~7,5–10,5 tis.) + Pivka muzeum/ponorka/Primož (~1,75 tis.) + hrady Snežnik/Predjama, NP Risnjak, kajaky"),
            ("Doprava (1 auto)", "—", "9 500 – 12 000 Kč", "Cca 1 800 km vč. výletů, AT + SI známky, krátké HR mýto; most na Krk zdarma"),
            ("Jídlo & pití", "—", "14 000 – 18 000 Kč", "6 dní vlastní vaření + 3× farmářská snídaně v ceně + pár restaurací"),
            ("Celkem orientačně", "—", "55 000 – 71 000 Kč", "Skvělý poměr vzdálenosti v EU, chladných hor, ponorky, kajaků i 5 hradů"),
        ],
        "checklist": [
            "Leden–únor 2027: poptat napřímo Chalet Calla / Chalet Alpin Mrkopalj / Pine & Oak Fužine (Ne 18. 7. – So 24. 7.) a farmy u Pivky (So 24. 7. – Út 27. 7.).",
            "Hlídat cenu chalup v Gorském Kotaru do ~205 €/noc — luxusní wellness vily s krytým bazénem lezou přes 300 €/noc.",
            "Březen–květen 2027: rezervovat canyoning Grmečica (u Bohinje, limit 8–10 let, min. 135 cm).",
            "Na parkvojaskezgodovine.si včas zamluvit prohlídku ponorky P-913 Zeta uvnitř a podzemní pevnost Primož (povinná rezervace min. 5 dní předem, v létě raději dříve!).",
            "Červen 2027: dálniční známky AT + SI a offline mapy. Stačí občanské průkazy, platí běžný EU roaming.",
        ],
    },
    {
        "id": "v3",
        "file": "varianta-3-lika-gacka-paklenica.html",
        "color": "#0891b2",
        "short_title": "3 · Lika / Gacka + Paklenica",
        "title": "Varianta 3: Lika / řeka Gacka + Severní Velebit & Paklenica / Zrmanja (HR)",
        "subtitle": "Ne 18. 7. – Út 27. 7. 2027 · 10 dní / 9 nocí · 8 osob · nejlevnější ubytování, kajak safari Zrmanja, vrak z r. 1944 v zátoce Zavratnica a bunkr v Paklenici.",
        "badge": "Nejlevnější",
        "country": "HR (100 % EU / Schengen)",
        "drive_summary": "~780–850 km / 8–8,5 h (zpět ~7,5 h)",
        "drive_route_note": "Vídeň → Maribor → Záhřeb → A1 na sjezd Maslenica / Obrovac · most na Pag zdarma",
        "lead_summary": "Kajak safari Zrmanja (od 6 let) + Gacka",
        "castles_summary": "4 hrady: Nehaj (Senj), Novigrad, Sokolac, Večka kula",
        "ww2_summary": "Šnorchlování nad vrakem z r. 1944 v zátoce Zavratnica + podzemní bunkr Paklenica (50. léta)",
        "budget_stay_total": "34–45 tis. Kč",
        "budget_stay_fam": "17–22,5 tis. Kč",
        "budget_act_fam": "8,5–13 tis. Kč",
        "budget_total_fam": "50,5–67 tis. Kč",
        "z1_label": "Zázemí Paklenice / kaňon Zrmanja (6 nocí: Ne 18. 7. – So 24. 7., vlastní vaření)",
        "z1_target": "21 000 – 28 000 Kč celkem za 8 os. (cca 140–190 €/noc — vyhnout se drahým vilám u pláže)",
        "z2_label": "Údolí řeky Gacka / Otočac (3 noci: So 24. 7. – Út 27. 7., se snídaní)",
        "z2_target": "13 000 – 17 000 Kč celkem za 8 os. (cca 175–225 €/noc — nejlevnější snídaně)",
        "z1_region": {"q": "Starigrad Paklenica, Croatia", "slug": "Starigrad-Paklenica--Croatia"},
        "z2_region": {"q": "Otocac, Gacka, Croatia", "slug": "Otocac--Croatia"},
        "z1_rep": (44.1986, 15.6819),
        "z2_rep": (44.8692, 15.2375),
        "accommodations": [
            {
                "id": "v3-z1-1", "zone": "z1", "name": "Holiday house Tunjarice", "place": "Obrovac (u kaňonu Zrmanja)",
                "lat": 44.1986, "lon": 15.6819, "price": "~140–190 €/noc celkem",
                "desc": "Klidný samostatný dům ve vnitrozemí pár minut od kaňonu řeky Zrmanja a ~20 min od moře i vstupu do NP Paklenica.",
                "tip": "Přímý dotaz na check-in v neděli a konfiguraci postelí pro 8 osob.",
                "url": None, "url_label": None,
                "booking_q": "Holiday house Tunjarice Obrovac",
            },
            {
                "id": "v3-z1-2", "zone": "z1", "name": "Cozy Home In Obrovac With A Panoramic View", "place": "Obrovac",
                "lat": 44.2019, "lon": 15.6844, "price": "~145–195 €/noc celkem",
                "desc": "Soukromý prázdninový dům s panoramatickým výhledem na hory a kaňon, kuchyní a terasou úplně mimo pobřežní davy.",
                "tip": "Ověřit konečnou cenu za 6 nocí vč. závěrečného úklidu.",
                "url": None, "url_label": None,
                "booking_q": "Cozy Home In Obrovac With A Panoramic View",
            },
            {
                "id": "v3-z1-3", "zone": "z1", "name": "Villa Bonaluz", "place": "Starigrad-Paklenica",
                "lat": 44.2972, "lon": 15.4383, "price": "~160–205 €/noc celkem",
                "desc": "Moderní 3ložnicový dům se sezónním bazénem, vířivkou a venkovním krbem blízko NP Paklenica. (Pro víc prostoru a ještě nižší cenu lze 6 nocí přehodit do údolí Gacka: Villa Nikšić, Holiday House Marija či Kuća za odmor Klasan za ~130–190 €/noc.)",
                "tip": "Vyhnout se drahým beachfront vilám u pláže (350+ €/noc); ověřit kapacitu 8 os.",
                "url": None, "url_label": None,
                "booking_q": "Villa Bonaluz Starigrad Paklenica",
            },
            {
                "id": "v3-z2-1", "zone": "z2", "name": "Guest House Gacka Rogić", "place": "Otočac / Gacka",
                "lat": 44.8692, "lon": 15.2375, "price": "~175–220 €/noc celkem",
                "desc": "Klidný rodinný penzion u křišťálové řeky Gacka s možností domácí snídaně a rychlým výjezdem k zátoce Zavratnica (~45 min) i na Severní Velebit.",
                "tip": "Rezervovat 2 rodinné pokoje / apartmány.",
                "url": None, "url_label": None,
                "booking_q": "Guest House Gacka Rogic Otocac",
            },
            {
                "id": "v3-z2-2", "zone": "z2", "name": "Guest House Domig", "place": "Otočac / Gacka",
                "lat": 44.8669, "lon": 15.2417, "price": "~175–225 €/noc celkem",
                "desc": "Rodinné ubytování v zeleném údolí Liky se snídaní a klidným okolím (2 rodinné pokoje vedle sebe).",
                "tip": "Výborný výchozí bod na úterní krátký návrat do Prahy (~7,5 h).",
                "url": None, "url_label": None,
                "booking_q": "Guest House Domig Otocac",
            },
            {
                "id": "v3-z2-3", "zone": "z2", "name": "Gacka idila / Gacka idila 2", "place": "Otočac / Gacka",
                "lat": 44.8556, "lon": 15.2764, "price": "~165–210 €/noc celkem",
                "desc": "Tiché venkovské ubytování přímo u řeky a zeleně (žádný hotel). Snídani ověřit / domluvit předem s majitelem. (Alternativa: Gacka-Beautiful Place in Nature.)",
                "tip": "Předem písemně potvrdit zajištění snídaně pro 8 osob.",
                "url": None, "url_label": None,
                "booking_q": "Gacka idila Otocac",
            },
        ],
        "pois": [
            {"id": "v3-p-vecka", "cat": "hrad", "name": "Zřícenina Večka kula", "lat": 44.2869, "lon": 15.4519, "days": [1], "price": "Zdarma", "age": "Bez omezení", "desc": "Středověká obranná věž přímo u moře u Starigradu — pěkná podvečerní zastávka po příjezdu.", "url": None},
            {"id": "v3-p-paklenica", "cat": "ww2", "name": "NP Paklenica & podzemní bunkr („Underground Secrets“)", "lat": 44.3164, "lon": 15.4631, "days": [2, 6], "price": "NP 5–10 € + bunkr 5 € / 2,50 €", "age": "Bez omezení", "desc": "Dramatický kaňon Velika Paklenica (túry, lezení s instruktorem) a tajný podzemní komplex tunelů vyražený v 50. letech přímo ve skále (příjemný chládek ~15 °C).", "url": "https://www.np-paklenica.hr/"},
            {"id": "v3-p-zrmanja", "cat": "adrenalin", "name": "Kajak / kanoe safari v kaňonu řeky Zrmanja", "lat": 44.1583, "lon": 15.8506, "days": [3], "price": "~35–55 €/os.", "age": "OK od 6 let", "desc": "Travertinové vodopády, peřeje a průzračná voda v hlubokém kaňonu (operátoři např. Raftrek / Split Adventure). Není klasický alpský canyoning se slaňováním.", "url": None},
            {"id": "v3-p-novigrad", "cat": "hrad", "name": "Hrad Novigrad (u Zadaru)", "lat": 44.1819, "lon": 15.5489, "days": [3], "price": "Zdarma / nízké vstupné", "age": "Bez omezení", "desc": "Malebný hrad tyčící se nad zátokou Novigradského moře hned po návratu z kajaků na Zrmanji.", "url": None},
            {"id": "v3-p-pag", "cat": "more", "name": "Ostrov Pag (most zdarma) & solivary", "lat": 44.3264, "lon": 15.2581, "days": [4], "price": "Most zdarma", "age": "Bez omezení", "desc": "Skalnaté zátoky, měsíční krajina a tradiční výroba soli.", "url": None},
            {"id": "v3-p-nin", "cat": "more", "name": "Historický Nin (večerní prohlídka)", "lat": 44.2414, "lon": 15.1783, "days": [4], "price": "Zdarma", "age": "Bez omezení", "desc": "Nejstarší chorvatské královské město na ostrůvku s lagunou.", "url": None},
            {"id": "v3-p-tulove", "cat": "priroda", "name": "Tulove Grede / Majstorska cesta", "lat": 44.2608, "lon": 15.6503, "days": [5], "price": "Zdarma", "age": "Bez omezení", "desc": "Ikonický vyhlídkový horský průsmyk s panoramatickými pohledy na moře a vnitrozemí.", "url": None},
            {"id": "v3-p-tesla", "cat": "priroda", "name": "Muzeum Nikoly Tesly (Smiljan)", "lat": 44.5608, "lon": 15.3125, "days": [7], "price": "Nízké vstupné", "age": "Bez omezení", "desc": "Rodný dům a interaktivní technická expozice vynálezce Nikoly Tesly cestou do údolí Gacka.", "url": None},
            {"id": "v3-p-sinac", "cat": "adrenalin", "name": "Prameny řeky Gacka (Sinac) & průhledné kajaky", "lat": 44.8194, "lon": 15.3536, "days": [7, 9], "price": "Dle půjčovny", "age": "Bez omezení", "desc": "Staré vodní mlýny na krasových pramenech a pádlování na průhledných kajacích v průzračné řece.", "url": None},
            {"id": "v3-p-zavratnica", "cat": "ww2", "name": "Zátoka Zavratnica — vrak z r. 1944 (šnorchlování)", "lat": 44.7003, "lon": 14.8992, "days": [8], "price": "5 €/os. (děti <7 zdarma)", "age": "Bez omezení", "desc": "Křišťálový fjord pod PP Velebit s potopeným německým výsadkovým člunem z 2. sv. války v malé hloubce — dá se nad ním přímo šnorchlovat!", "url": "https://pp-velebit.hr/"},
            {"id": "v3-p-nehaj", "cat": "hrad", "name": "Pevnost Nehaj (Senj)", "lat": 44.9875, "lon": 14.9044, "days": [8], "price": "Nízké vstupné", "age": "Bez omezení", "desc": "Legendární uskocká pevnost z r. 1558 na kopci nad mořem a ostrovy.", "url": None},
            {"id": "v3-p-velebit", "cat": "priroda", "name": "NP Severní Velebit — Premužićeva staza", "lat": 44.8147, "lon": 14.9742, "days": [9], "price": "Vstupné do NP", "age": "Bez omezení", "desc": "Legendární vysokohorská hřebenovka v ~1 500 m s chladným vzduchem a výhledy na moře a ostrovy.", "url": None},
            {"id": "v3-p-sokolac", "cat": "hrad", "name": "Hrad Sokolac (Brinje)", "lat": 45.0028, "lon": 15.1306, "days": [10], "price": "Zdarma / nízké vstupné", "age": "Bez omezení", "desc": "Gotická zřícenina přímo u dálnice — ideální krátká zastávka na cestě domů do Prahy.", "url": None},
        ],
        "days": [
            {"day": 1, "date": "Ne 18. 7.", "title": "Příjezd do Obrovace / Starigradu", "plan": "Příjezd po dálnici (~8–8,5 h), ubytování, podvečerní moře a zřícenina Večka kula.", "route": [PRAGUE, (44.1986, 15.6819)], "poi_ids": ["v3-p-vecka"]},
            {"day": 2, "date": "Po 19. 7.", "title": "NP Paklenica & podzemní bunkr", "plan": "Túra v kaňonu Velika Paklenica + prohlídka podzemního bunkru „Underground Secrets of Paklenica“ (5 € / 2,50 €).", "route": [(44.1986, 15.6819), (44.3164, 15.4631), (44.1986, 15.6819)], "poi_ids": ["v3-p-paklenica"]},
            {"day": 3, "date": "Út 20. 7.", "title": "Kajak safari Zrmanja & hrad Novigrad", "plan": "Kajak / kanoe safari v kaňonu řeky Zrmanja (35–55 €/os., od 6 let) + odpolední koupání a hrad Novigrad.", "route": [(44.1986, 15.6819), (44.1583, 15.8506), (44.1819, 15.5489), (44.1986, 15.6819)], "poi_ids": ["v3-p-zrmanja", "v3-p-novigrad"]},
            {"day": 4, "date": "St 21. 7.", "title": "Ostrov Pag & večerní Nin", "plan": "Přes bezplatný most na ostrov Pag (skalnaté zátoky, solivary) + večerní historický Nin.", "route": [(44.1986, 15.6819), (44.3264, 15.2581), (44.2414, 15.1783), (44.1986, 15.6819)], "poi_ids": ["v3-p-pag", "v3-p-nin"]},
            {"day": 5, "date": "Čt 22. 7.", "title": "Tulove Grede / Majstorska cesta", "plan": "Vyhlídková horská cesta přes Tulove Grede s výhledy na moře + odpolední koupání.", "route": [(44.1986, 15.6819), (44.2608, 15.6503), (44.1986, 15.6819)], "poi_ids": ["v3-p-tulove"]},
            {"day": 6, "date": "Pá 23. 7.", "title": "Volnější den / lezení v Paklenici", "plan": "Skalní lezení s instruktorem v NP Paklenica nebo odpočinek u bazénu a večerní gril.", "route": [(44.1986, 15.6819), (44.3164, 15.4631), (44.1986, 15.6819)], "poi_ids": ["v3-p-paklenica"]},
            {"day": 7, "date": "So 24. 7.", "title": "Přesun do údolí Gacka + Tesla", "plan": "Přesun ~1,5 h na sever do Otočace, cestou Muzeum Nikoly Tesly (Smiljan) a prameny Gacky (Sinac, vodní mlýny). Check-in se snídaní.", "route": [(44.1986, 15.6819), (44.5608, 15.3125), (44.8194, 15.3536), (44.8692, 15.2375)], "poi_ids": ["v3-p-tesla", "v3-p-sinac"]},
            {"day": 8, "date": "Ne 25. 7.", "title": "Zavratnica (vrak 1944) & pevnost Nehaj", "plan": "Šnorchlování nad potopeným vrakem z r. 1944 v zátoce Zavratnica (5 €/os.) + odpoledne uskocká pevnost Nehaj v Senji.", "route": [(44.8692, 15.2375), (44.7003, 14.8992), (44.9875, 14.9044), (44.8692, 15.2375)], "poi_ids": ["v3-p-zavratnica", "v3-p-nehaj"]},
            {"day": 9, "date": "Po 26. 7.", "title": "NP Severní Velebit & kajaky Gacka", "plan": "Hřebenovka Premužićeva staza (~1 500 m, výhledy na ostrovy) + odpolední průhledné kajaky na řece Gacka.", "route": [(44.8692, 15.2375), (44.8147, 14.9742), (44.8194, 15.3536), (44.8692, 15.2375)], "poi_ids": ["v3-p-velebit", "v3-p-sinac"]},
            {"day": 10, "date": "Út 27. 7.", "title": "Hrad Sokolac & návrat do Prahy (~7,5 h)", "plan": "Po snídani krátká zastávka u hradu Sokolac (Brinje) u dálnice a návrat do Prahy mimo víkendové kolony.", "route": [(44.8692, 15.2375), (45.0028, 15.1306), PRAGUE], "poi_ids": ["v3-p-sokolac"]},
        ],
        "budget": [
            ("Ubytování (9 nocí)", "34 000 – 45 000 Kč", "17 000 – 22 500 Kč", "6 nocí Obrovac/Starigrad (21–28 tis.) + 3 noci Gacka se snídaní (13–17 tis.)"),
            ("Aktivity & vstupy", "—", "8 500 – 13 000 Kč", "Zrmanja kajak (~3,5–5,5 tis.) + Paklenica & bunkr (~1,2 tis.) + Zavratnica (~0,5 tis.) + Nehaj, Velebit, Gacka kajaky, Tesla"),
            ("Doprava (1 auto)", "—", "11 000 – 13 500 Kč", "Cca 2 000 km vč. výletů, AT + SI známky, HR dálnice A1; most na Pag zdarma"),
            ("Jídlo & pití", "—", "14 000 – 18 000 Kč", "6 dní vlastní vaření + 3× snídaně v ceně + pár konob"),
            ("Celkem orientačně", "—", "50 500 – 67 000 Kč", "Nejlevnější varianta celkově, se šnorchlováním nad vrakem z r. 1944"),
        ],
        "checklist": [
            "Leden–únor 2027: poptat napřímo domy u Obrovace / Starigradu (Ne 18. 7. – So 24. 7.) a penziony v Otočaci / Gacce (So 24. 7. – Út 27. 7.).",
            "Březen–květen 2027: zamluvit kajak safari na Zrmanji (od 6 let) a případné lezení s instruktorem v Paklenici.",
            "Ověřit letní otevírací dny podzemního bunkru Paklenica na np-paklenica.hr.",
            "Přibalit šnorchlovací masky a boty do vody na vrak v zátoce Zavratnica (vstup 5 €/os.).",
            "Červen 2027: dálniční známky AT + SI a offline mapy. Stačí občanské průkazy, platí běžný EU roaming.",
        ],
    },
    {
        "id": "v4",
        "file": "varianta-4-istrie-kamenjak.html",
        "color": "#d97706",
        "short_title": "4 · Vnitrozemí Istrie",
        "title": "Varianta 4: Zelené vnitrozemí Istrie (Pazin / Buzet / Učka) + Kamenjak & Pula (HR)",
        "subtitle": "Ne 18. 7. – Út 27. 7. 2027 · 10 dní / 9 nocí · 8 osob · rekordních 6 hradů, mořské kajaky do jeskyní, Zipline Pazin a kryty Zerostrasse.",
        "badge": "6 hradů + jeskyně",
        "country": "HR (100 % EU / Schengen)",
        "drive_summary": "~760–840 km / 7,5–8,5 h",
        "drive_route_note": "Vídeň → Maribor → Lublaň → Koper / Učka (komplet po dálnici v EU)",
        "lead_summary": "Mořské kajaky do jeskyní + Zipline Pazin",
        "castles_summary": "6 hradů: Pazin, Dvigrad, Motovun, Morosini-Grimani, Kaštel Pula, Kožljak",
        "ww2_summary": "Podzemní kryty Zerostrasse pod Pulou (8 € / 3 €) + Fort Punta Christo & bunkry Kamenjak",
        "budget_stay_total": "38–49 tis. Kč",
        "budget_stay_fam": "19–24,5 tis. Kč",
        "budget_act_fam": "10,5–15 tis. Kč",
        "budget_total_fam": "54–70,5 tis. Kč",
        "z1_label": "Vnitrozemí Istrie: Buzet / Gračišće / Pazin (6 nocí: Ne 18. 7. – So 24. 7., vlastní vaření)",
        "z1_target": "23 000 – 30 000 Kč celkem za 8 os. (cca 155–205 €/noc — mimo drahé západní pobřeží)",
        "z2_label": "Střední Istrie: Cerovlje / Pazin / Sv. Petar u Šumi (3 noci: So 24. 7. – Út 27. 7., agroturizam se snídaní)",
        "z2_target": "15 000 – 19 000 Kč celkem za 8 os. (cca 200–255 €/noc)",
        "z1_region": {"q": "Pazin, Istria, Croatia", "slug": "Pazin--Croatia"},
        "z2_region": {"q": "Cerovlje, Pazin, Croatia", "slug": "Central-Istria--Croatia"},
        "z1_rep": (45.2439, 13.9142),
        "z2_rep": (45.2914, 14.0511),
        "accommodations": [
            {
                "id": "v4-z1-1", "zone": "z1", "name": "Holiday house with a swimming pool Buzet (ID 22842)", "place": "Buzet",
                "lat": 45.4086, "lon": 13.9661, "price": "~160–210 €/noc celkem",
                "desc": "4 ložnice a 3 koupelny pohodlně pro 8 osob, soukromý bazén, terasa a plná kuchyň. Blízko Stezky 7 vodopádů i pohoří Učka.",
                "tip": "Hledat na Booking.com podle názvu / Property ID 22842.",
                "url": None, "url_label": None,
                "booking_q": "Holiday house with a swimming pool Buzet 22842",
            },
            {
                "id": "v4-z1-2", "zone": "z1", "name": "Vila Mira", "place": "Gračišće",
                "lat": 45.2208, "lon": 14.0067, "price": "~165–215 €/noc celkem",
                "desc": "Prostorný dům v tichých kopcích střední Istrie s bazénem, výhledem do údolí, saunou a sluneční terasou.",
                "tip": "Ověřit přesnou kapacitu pro 8 osob na Booking.com.",
                "url": None, "url_label": None,
                "booking_q": "Vila Mira Gracisce",
            },
            {
                "id": "v4-z1-3", "zone": "z1", "name": "Kamenné venkovské vily u Pazinu / Žminje", "place": "Frankovići / okolí Pazinu",
                "lat": 45.2439, "lon": 13.9142, "price": "~160–210 €/noc celkem",
                "desc": "Soukromé kamenné domy pro 8 osob se zahradou, bazénem a grilem uprostřed Istrie (~30–40 min jak na mys Kamenjak, tak pod Učku). Vyhnout se drahému pobřeží Rovinj / Poreč.",
                "tip": "Vždy zkontrolovat konečnou cenu vč. závěrečného úklidu.",
                "url": None, "url_label": None,
                "booking_q": "Villa Frankovici Pazin swimming pool",
            },
            {
                "id": "v4-z2-1", "zone": "z2", "name": "Agroturism Stara Štala", "place": "Borut (u Pazinu / Cerovlje)",
                "lat": 45.2914, "lon": 14.0511, "price": "~195–245 €/noc celkem",
                "desc": "Tradiční kamenný statek v přírodě, bohatá domácí snídaně v kamenné konobě z bio surovin, malá farma a turistické trasy hned od domu.",
                "tip": "Rezervovat 2 rodinné pokoje se snídaní.",
                "url": "https://www.stara-stala.com/", "url_label": "stara-stala.com",
                "photo_url": "https://www.stara-stala.com/images/2021/12/08/dscf0024.jpg",
                "booking_q": "Agroturism Stara Stala Borut",
            },
            {
                "id": "v4-z2-2", "zone": "z2", "name": "Apartments / B&B Pruga", "place": "Lovrinići (u Pazinu)",
                "lat": 45.2094, "lon": 13.9022, "price": "~200–255 €/noc celkem",
                "desc": "Zrekonstruovaný kamenný dům v tiché přírodě s infinity bazénem nad lesy a vyhlášenou bufetovou snídaní pod pergolou (domácí koláče, džemy, ovčí sýry, med).",
                "tip": "Včas poptat dostupnost pro 2 rodiny na So–Út.",
                "url": None, "url_label": None,
                "booking_q": "B&B Pruga Lovrinici Pazin",
            },
            {
                "id": "v4-z2-3", "zone": "z2", "name": "Agroturizam Pod čeripnjon", "place": "Sveti Petar u Šumi / Cerovlje",
                "lat": 45.1828, "lon": 13.8647, "price": "~195–245 €/noc celkem",
                "desc": "Autentické venkovské hospodářství s domácí snídaní a tradiční istrijskou kuchyní pod pekou (čeripnja).",
                "tip": "Možno ověřit i přes oficiální portál střední Istrie.",
                "url": "https://www.central-istria.com/", "url_label": "central-istria.com",
                "booking_q": "Agroturizam Pod ceripnjon",
            },
        ],
        "pois": [
            {"id": "v4-p-motovun", "cat": "hrad", "name": "Opevněný Motovun & cyklostezka Parenzana", "lat": 45.3367, "lon": 13.8286, "days": [1, 6], "price": "Zdarma / kola dle půjčovny", "age": "Bez omezení", "desc": "Ikonické kopcové opevněné město + bývalá úzkokolejka Parenzana přes staré tunely a viadukty směrem ke Grožnjanu.", "url": None},
            {"id": "v4-p-ucka", "cat": "priroda", "name": "PP Učka (Vojak 1 401 m) & soutěska Vela Draga", "lat": 45.2842, "lon": 14.2028, "days": [2], "price": "Zdarma", "age": "Bez omezení", "desc": "Nejvyšší vrchol Istrie s 360° výhledem na Alpy i ostrovy + dramatické skalní věže soutěsky Vela Draga.", "url": None},
            {"id": "v4-p-kozljak", "cat": "hrad", "name": "Zřícenina hradu Kožljak", "lat": 45.1744, "lon": 14.1706, "days": [2], "price": "Zdarma", "age": "Bez omezení", "desc": "Kamenný hrad na strmé skále přímo pod masivem Učky.", "url": None},
            {"id": "v4-p-buzet7", "cat": "priroda", "name": "Stezka 7 vodopádů u Buzetu", "lat": 45.4119, "lon": 13.9722, "days": [3], "price": "Zdarma", "age": "Bez omezení", "desc": "Chladná zalesněná soutěska s tůněmi a sedmi vodopády — ideální letní túra.", "url": None},
            {"id": "v4-p-hum", "cat": "hrad", "name": "Hum & Roč (nejmenší město světa)", "lat": 45.3494, "lon": 14.0497, "days": [3], "price": "Zdarma", "age": "Bez omezení", "desc": "Opevněné středověké městečko v kopcích nad údolím řeky Mirny.", "url": None},
            {"id": "v4-p-kamenjak", "cat": "adrenalin", "name": "Mořské kajaky do jeskyní (mys Kamenjak) & bunkry", "lat": 44.7731, "lon": 13.9125, "days": [4], "price": "~60–72 €/os.", "age": "OK od 4–7 let", "desc": "Pádlování pod útesy, vplutí do mořských jeskyní, skoky ze skal a šnorchlování (např. Feelfree Adventure / Jistra) + bunkry 2. sv. války na mysu Kamenjak.", "url": None},
            {"id": "v4-p-pazin", "cat": "adrenalin", "name": "Hrad Pazin & Zipline Pazinska jama", "lat": 45.2403, "lon": 13.9308, "days": [5], "price": "24 €/os. (zipline)", "age": "Do 16 let se souhlasem rodičů", "desc": "Dramatický hrad přímo na hraně propasti a přelet na zipline nad ~130 m hlubokou Pazinskou jámou.", "url": "https://www.central-istria.com/"},
            {"id": "v4-p-dvigrad", "cat": "hrad", "name": "Opuštěné středověké město Dvigrad", "lat": 45.1256, "lon": 13.8125, "days": [5], "price": "Zdarma", "age": "Bez omezení", "desc": "Rozsáhlé tajemné ruiny opuštěného opevněného města s hradbami a věžemi.", "url": None},
            {"id": "v4-p-rabac", "cat": "more", "name": "Východní pobřeží: Rabac / Brseč", "lat": 45.0789, "lon": 14.1558, "days": [5], "price": "Zdarma", "age": "Bez omezení", "desc": "Klidnější oblázkové zátoky na východní straně Istrie s čistou vodou.", "url": None},
            {"id": "v4-p-grimani", "cat": "hrad", "name": "Hrad Morosini-Grimani (Svetvinčenat)", "lat": 45.0886, "lon": 13.8825, "days": [7], "price": "Standardní vstupné", "age": "Bez omezení", "desc": "Skvěle zachovalý renesanční hrad s věží a interaktivním centrem uprostřed Istrie.", "url": None},
            {"id": "v4-p-pula", "cat": "ww2", "name": "Pula: podzemní kryty Zerostrasse + Kaštel + Amfiteátr", "lat": 44.8703, "lon": 13.8453, "days": [8], "price": "8 € dosp. / 3 € (5–16 let)", "age": "Bez omezení", "desc": "Rozsáhlé podzemní tunely využívané jako protiletecké kryty za 2. sv. války (stálých 14–18 °C), výtahem přímo nahoru na pevnost Kaštel + nedaleký římský amfiteátr.", "url": None},
            {"id": "v4-p-puntachristo", "cat": "ww2", "name": "Fort Punta Christo (pobřežní pevnost)", "lat": 44.8928, "lon": 13.7975, "days": [8], "price": "Zdarma / akce dle webu", "age": "Bez omezení", "desc": "Mohutná pobřežní pevnost u Puly využívaná v obou světových válkách a koupání mimo hlavní městské pláže.", "url": None},
            {"id": "v4-p-brijuni", "cat": "more", "name": "NP Brijuni (výlet lodí & kola)", "lat": 44.9167, "lon": 13.7667, "days": [9], "price": "Dle sezónního ceníku", "age": "Bez omezení", "desc": "Souostroví bez aut — projížďka na kolech mezi římskými vilami, zátokami a dinosauřími stopami.", "url": None},
        ],
        "days": [
            {"day": 1, "date": "Ne 18. 7.", "title": "Příjezd do střední Istrie", "plan": "Příjezd z Prahy (~7,5–8,5 h po dálnici v EU), ubytování v kopcích, podvečerní Motovun nebo Gračišće.", "route": [PRAGUE, (45.2439, 13.9142)], "poi_ids": ["v4-p-motovun"]},
            {"day": 2, "date": "Po 19. 7.", "title": "PP Učka, Vela Draga & hrad Kožljak", "plan": "Výstup na Vojak (1 401 m, 360° výhled) + skalní soutěska Vela Draga + zřícenina Kožljak.", "route": [(45.2439, 13.9142), (45.2842, 14.2028), (45.1744, 14.1706), (45.2439, 13.9142)], "poi_ids": ["v4-p-ucka", "v4-p-kozljak"]},
            {"day": 3, "date": "Út 20. 7.", "title": "Stezka 7 vodopádů & Hum", "plan": "Chladná soutěska 7 vodopádů u Buzetu (tůně, stín lesa) + nejmenší město světa Hum / Roč.", "route": [(45.2439, 13.9142), (45.4119, 13.9722), (45.3494, 14.0497), (45.2439, 13.9142)], "poi_ids": ["v4-p-buzet7", "v4-p-hum"]},
            {"day": 4, "date": "St 21. 7.", "title": "Mořské kajaky do jeskyní & bunkry Kamenjak", "plan": "Pádlování do mořských jeskyní na mysu Kamenjak / Galebove stijene (60–72 €/os., od 4–7 let) + bunkry a útesy.", "route": [(45.2439, 13.9142), (44.7731, 13.9125), (45.2439, 13.9142)], "poi_ids": ["v4-p-kamenjak"]},
            {"day": 5, "date": "Čt 22. 7.", "title": "Hrad Pazin, Zipline, Dvigrad & Rabac", "plan": "Hrad Pazin + Zipline Pazinska jama (24 €/os.) + opuštěné město Dvigrad + koupání u Rabacu / Brseče.", "route": [(45.2439, 13.9142), (45.2403, 13.9308), (45.1256, 13.8125), (45.0789, 14.1558), (45.2439, 13.9142)], "poi_ids": ["v4-p-pazin", "v4-p-dvigrad", "v4-p-rabac"]},
            {"day": 6, "date": "Pá 23. 7.", "title": "Cyklostezka Parenzana / relax u bazénu", "plan": "Tunely a viadukty bývalé úzkokolejky Parenzana kolem Grožnjanu a Motovunu nebo volnější den u bazénu.", "route": [(45.2439, 13.9142), (45.3367, 13.8286), (45.2439, 13.9142)], "poi_ids": ["v4-p-motovun"]},
            {"day": 7, "date": "So 24. 7.", "title": "Přesun do agroturismu + Morosini-Grimani", "plan": "Krátký přesun (~20–30 min) do usedlosti se snídaní, odpoledne hrad Morosini-Grimani (Svetvinčenat).", "route": [(45.2439, 13.9142), (45.0886, 13.8825), (45.2914, 14.0511)], "poi_ids": ["v4-p-grimani"]},
            {"day": 8, "date": "Ne 25. 7.", "title": "Pula: Zerostrasse, Kaštel & Punta Christo", "plan": "Ráno podzemní kryty Zerostrasse (8 € / 3 €) + pevnost Kaštel + římský amfiteátr → odpoledne Fort Punta Christo a moře.", "route": [(45.2914, 14.0511), (44.8703, 13.8453), (44.8928, 13.7975), (45.2914, 14.0511)], "poi_ids": ["v4-p-pula", "v4-p-puntachristo"]},
            {"day": 9, "date": "Po 26. 7.", "title": "NP Brijuni (lodí & na kolech)", "plan": "Výlet lodí na souostroví Brijuni mezi římské vily a dinosauří stopy, nebo druhý den v divokých zátokách východní Istrie.", "route": [(45.2914, 14.0511), (44.9167, 13.7667), (45.2914, 14.0511)], "poi_ids": ["v4-p-brijuni"]},
            {"day": 10, "date": "Út 27. 7.", "title": "Návrat do Prahy (~7,5–8 h)", "plan": "Po bohaté domácí snídani odjezd po dálnici do Prahy mimo víkendové kolony.", "route": [(45.2914, 14.0511), PRAGUE], "poi_ids": []},
        ],
        "budget": [
            ("Ubytování (9 nocí)", "38 000 – 49 000 Kč", "19 000 – 24 500 Kč", "6 nocí Buzet/Pazin (23–30 tis.) + 3 noci agroturizam se snídaní (15–19 tis.)"),
            ("Aktivity & vstupy", "—", "10 500 – 15 000 Kč", "Mořské kajaky (~6–7,2 tis.) + Zipline Pazin (~2,4 tis.) + Zerostrasse (~0,55 tis.) + hrady/Brijuni"),
            ("Doprava (1 auto)", "—", "10 500 – 13 000 Kč", "Cca 1 900–2 000 km vč. výletů, AT + SI známky, HR dálnice / tunel Učka"),
            ("Jídlo & pití", "—", "14 000 – 18 000 Kč", "6 dní vlastní vaření + 3× domácí snídaně v ceně + pár konob"),
            ("Celkem orientačně", "—", "54 000 – 70 500 Kč", "6 hradů + mořské kajaky do jeskyní + Zipline + kryty Zerostrasse"),
        ],
        "checklist": [
            "Leden–únor 2027: poptat napřímo vily v Buzetu / Gračišće / Pazinu (Ne 18. 7. – So 24. 7.) a agroturisma Stara Štala / Pruga / Pod čeripnjon (So 24. 7. – Út 27. 7.).",
            "Vyhnout se předraženému západnímu pobřeží (Rovinj / Poreč) — vnitrozemí drží cenu pod 50 tis. Kč za 8 osob i soukromí.",
            "Březen–květen 2027: rezervovat mořské kajaky do jeskyní (Kamenjak / Galebove stijene) a ověřit slot na Zipline Pazin (souhlas rodičů pro děti pod 16 let).",
            "Červen 2027: dálniční známky AT + SI a offline mapy. Stačí občanské průkazy, platí běžný EU roaming.",
        ],
    },
    {
        "id": "vA",
        "group": "reversed",
        "transfer_day": 4,
        "z1_dates": ("2027-07-18", "2027-07-21"),
        "z2_dates": ("2027-07-21", "2027-07-27"),
        "z1_date_text": "18.–21. 7. 2027",
        "z2_date_text": "21.–27. 7. 2027",
        "z1_legend": "Ubytování Z1 (3 noci, moře + snídaně)",
        "z2_legend": "Ubytování Z2 (6 nocí, hory + kuchyň)",
        "z1_emoji": "☕",
        "z2_emoji": "🏠",
        "file": "varianta-a-grado-julske-alpy.html",
        "color": "#0284c7",
        "short_title": "A · Grado → Julské Alpy",
        "title": "Varianta A: Laguna Grado & Marano → Julské Alpy (Kranjska Gora / Mojstrana / Valbruna)",
        "subtitle": "Ne 18. 7. – Út 27. 7. 2027 · 3 noci italské moře se snídaní → 6 nocí Julské Alpy (vlastní vaření) · nejklidnější 40 HP laguna a extrémně krátký návrat do Prahy.",
        "badge": "Moře → Julské Alpy · 40 HP laguna",
        "country": "IT → SI / IT (100 % EU / Schengen)",
        "drive_summary": "~690 km tam / ~130 km přejezd / ~550 km zpět",
        "drive_route_note": "Tam: ČB → Linz → Tauern → Villach → Udine → Aquileia/Grado · Zpět: Gozd Martuljek → Villach → Tauern → Linz → ČB",
        "boat_summary": "Grado / Marano: klidná laguna, 1×8 (~250–310 €) nebo 2×4 (~340–440 €) + palivo",
        "lead_summary": "40 HP člun Grado/Marano + Grmečica (8–10+) + kajaky Predil",
        "castles_summary": "Duino, Fort Hensel, Grad Kamen, Bledský hrad",
        "ww2_summary": "Bunkr Kriegsmarine (1943) pod Duinem, Opera 4 Ugovizza (Vallo Alpino), objekty Valbruna / Rateče",
        "budget_stay_total": "41–49 tis. Kč",
        "budget_stay_fam": "20,5–24,5 tis. Kč",
        "budget_act_fam": "14–19 tis. Kč",
        "budget_total_fam": "60–76 tis. Kč",
        "z1_label": "Aquileia / Laguna Grado & Marano (3 noci: Ne 18. 7. – St 21. 7., se snídaní)",
        "z1_target": "16 000 – 20 000 Kč celkem za 8 os. (cca 210–265 €/noc za 2 rodinné pokoje / apartmány)",
        "z2_label": "Gozd Martuljek / Mojstrana / Valbruna (6 nocí: St 21. 7. – Út 27. 7., vlastní vaření)",
        "z2_target": "24 000 – 29 000 Kč celkem za 8 os. (cca 160–195 €/noc — mimo drahé centrum Kranjské Gory)",
        "z1_region": {"q": "Aquileia, Grado, Italy", "slug": "Aquileia--Italy"},
        "z2_region": {"q": "Kranjska Gora, Gozd Martuljek, Slovenia", "slug": "Kranjska-Gora--Slovenia"},
        "z1_note": "Ověřeno živě 30. 12. 2026: první 3 ubytování jsou volná pro 8 os., čtvrté (Ai Due Leoni) zatím nemá otevřený letní kalendář 2027 (je přidané níže k přímé poptávce). Původní Al Rosari bylo vyřazeno (pro 8 os. vyprodáno — zbývají jen 2 pokoje pro 4 os.).",
        "z2_note": "Ověřeno živě 30. 12. 2026: první 3 ubytování jsou volná pro 8 os., další 2 (Apartments Trata a Chalet Mia) zatím nemají otevřený letní kalendář 2027 na Bookingu (ponechána níže s označením ⏳ pro přímou poptávku). Původní Baita Alpenrose byla vyřazena — na 21.–27. 7. je vyprodaná.",
        "z1_rep": (45.7697, 13.3708),
        "z2_rep": (46.4836, 13.8350),
        "accommodations": [
            {
                "id": "va-z1-1", "zone": "z1", "name": "Agriturismo Mulino Delle Tolle", "place": "Bagnaria Arsa (12,7 km od Aquileie)",
                "lat": 45.8607, "lon": 13.2902, "price": "882 € celkem / 3 noci (2× čtyřlůžkový pokoj se snídaní)",
                "desc": "Stylový historický mlýn se zahradou, bazénem a domácí snídaní — pohodlné 2 čtyřlůžkové pokoje pro dvě rodiny, kousek od Aquileie i laguny Marano/Grado.",
                "tip": "Skvělý poměr cena/hodnocení (9,3/10) a 2 jasně potvrzené pokoje pro 4+4 se snídaní.",
                "url": "https://www.mulinodelletolle.it/", "url_label": "mulinodelletolle.it",
                "photo_url": "https://static.wixstatic.com/media/f5c301_2eb326c4e837415191f77645805921c4~mv2_d_5493_3674_s_4_2.jpg/v1/fill/w_1200,h_802,al_c/f5c301_2eb326c4e837415191f77645805921c4~mv2_d_5493_3674_s_4_2.jpg",
                "booking_q": "Agriturismo Mulino Delle Tolle Bagnaria Arsa",
                "booking_direct": "https://www.booking.com/hotel/it/agriturismo-mulino-delle-tolle.cs.html",
                "avail_badge": "✅ Volné 18.–21. 7. · 882 € · 9,3/10",
            },
            {
                "id": "va-z1-2", "zone": "z1", "name": "Agriturismo Pelos", "place": "Ruda (8,7 km od Aquileie)",
                "lat": 45.8382, "lon": 13.4019, "price": "883 € celkem / 3 noci (8 os.)",
                "desc": "Tichá rodinná venkovská usedlost kousek od Aquileie a ostrova Grado, výborné hodnocení hostů (9,4/10) a snadné parkování pro dvě auta.",
                "tip": "Na Bookingu potvrzeno volné pro 8 osob za velmi příznivou cenu.",
                "url": None, "url_label": None,
                "booking_q": "Agriturismo Pelos Ruda",
                "booking_direct": "https://www.booking.com/hotel/it/agriturismo-pelos.cs.html",
                "avail_badge": "✅ Volné 18.–21. 7. · 883 € · 9,4/10",
            },
            {
                "id": "va-z1-3", "zone": "z1", "name": "Agriturismo Ballaminut", "place": "Terzo di Aquileia",
                "lat": 45.7988, "lon": 13.3442, "price": "855 € celkem / 3 noci (2 pokoje se snídaní + apt., bezplatné storno)",
                "desc": "Tradiční statek s domácími koláči a marmeládami ke snídani a výborným dosahem jak na lagunu Grado, tak do Marano Lagunare.",
                "tip": "Nejlevnější z ověřených voleb (855 € vč. bezplatného storna) — vhodné i pro 40 HP člun.",
                "url": "https://www.ballaminut.it/", "url_label": "ballaminut.it",
                "booking_q": "Agriturismo Ballaminut Terzo di Aquileia",
                "booking_direct": "https://www.booking.com/hotel/it/agriturismo-ballaminut.cs.html",
                "avail_badge": "✅ Volné 18.–21. 7. · 855 € · 8,9/10",
            },
            {
                "id": "va-z1-4", "zone": "z1", "name": "Agriturismo Ai Due Leoni", "place": "Aquileia (12 min do Grada)",
                "lat": 45.7745, "lon": 13.3680, "price": "~210–255 €/noc celkem (orientačně — kalendář 07/2027 zatím neotevřen)",
                "desc": "Klidná venkovská usedlost se zahradou a domácí snídaní 12 min autem od přístavů v Gradu a 5 min od památek UNESCO v Aquileii. Na Bookingu je otevřena jen do začátku ledna 2027 (hodnocení 9,0/10; děti od 3 let se účtují jako dospělí).",
                "tip": "Letní kalendář 2027 na Bookingu ještě není otevřený — poptat napřímo přes ai-due-leoni.it nebo zkontrolovat později.",
                "url": "https://www.ai-due-leoni.it/", "url_label": "ai-due-leoni.it",
                "booking_q": "Agriturismo Ai Due Leoni Aquileia",
                "booking_direct": "https://www.booking.com/hotel/it/agriturismo-ai-due-leoni.cs.html",
                "avail_badge": "⏳ Kalendář 07/2027 zatím neotevřen (jen do 01/2027) · 9,0/10",
            },
            {
                "id": "va-z2-1", "zone": "z2", "name": "Sobe v Gozdu", "place": "Gozd Martuljek (SI)",
                "lat": 46.4836, "lon": 13.8350, "price": "2 002 € celkem / 6 nocí (3ložnicový dům 85 m², kuchyň)",
                "desc": "Útulný horský dům v tichém prostředí pod štíty Martuljek s vlastní kuchyní, zahradou a perfektní polohou mimo rušné centrum Kranjské Gory.",
                "tip": "Výborně hodnocené (9,6/10), ověřeno volné pro 8 os. jako 1 celý dům (no_rooms=1).",
                "url": "https://sobevgozdu.com/", "url_label": "sobevgozdu.com",
                "photo_url": "https://sobevgozdu.com/wp-content/uploads/2023/06/cropped-IMG_5509-scaled-2.jpg",
                "booking_q": "Sobe v Gozdu Gozd Martuljek",
                "booking_direct": "https://www.booking.com/hotel/si/sobe-v-gozdu.cs.html",
                "avail_badge": "✅ Volné 21.–27. 7. · 2 002 € · 9,6/10",
                "rooms": 1,
            },
            {
                "id": "va-z2-2", "zone": "z2", "name": "Apartments Ela", "place": "Rateče / Kranjska Gora (SI)",
                "lat": 46.4977, "lon": 13.7158, "price": "2 220 € celkem / 6 nocí (3ložnicový mezonet 130 m², kuchyň)",
                "desc": "Velmi prostorný mezonetový apartmán (130 m²) s kuchyní přímo u prameniště Zelenci, Planice a hranice do Itálie (Laghi di Fusine, Opera 4).",
                "tip": "Hodnocení 9,7/10 — ideální prostor pro dvě 4členné rodiny.",
                "url": None, "url_label": None,
                "booking_q": "Apartments Ela Ratece Kranjska Gora",
                "booking_direct": "https://www.booking.com/hotel/si/apartments-ela.cs.html",
                "avail_badge": "✅ Volné 21.–27. 7. · 2 220 € · 9,7/10",
                "rooms": 1,
            },
            {
                "id": "va-z2-3", "zone": "z2", "name": "Byt ZOJA Kranjska Gora", "place": "Kranjska Gora (SI)",
                "lat": 46.4502, "lon": 13.8434, "price": "2 749 € Airbnb / 2 801 € Booking celkem (6 nocí, 8 os.)",
                "desc": "Moderní prostorný apartmán přímo v Kranjské Goře, skvěle hodnocený na Airbnb (4,89/5) i Bookingu (9,6/10) — záložní volba, pokud jsou levnější domy obsazené.",
                "tip": "Na Airbnb vychází o něco levněji než na Bookingu (~52 € rozdíl).",
                "url": "https://www.airbnb.cz/rooms/764308830055755856", "url_label": "Airbnb (4,89/5)",
                "booking_q": "ZOJA Kranjska Gora",
                "avail_badge": "✅ Volné 21.–27. 7. · 2 749 € · 9,6/10",
                "rooms": 1,
            },
            {
                "id": "va-z2-4", "zone": "z2", "name": "Apartments Trata", "place": "Gozd Martuljek (SI)",
                "lat": 46.4848, "lon": 13.8295, "price": "~160–205 €/noc celkem (orientačně — kalendář 07/2027 zatím neotevřen)",
                "desc": "Dva sousední apartmány na okraji Triglavského NP s velkou loukou, letní kuchyní a grilem (hodnocení 9,6/10). Na Bookingu má zatím otevřený jen leden 2027.",
                "tip": "Letní termíny 2027 ještě nejsou na Bookingu vypuštěné — vyplatí se poptat napřímo přes trataresort.si.",
                "url": "https://www.trataresort.si/", "url_label": "trataresort.si",
                "photo_url": "https://www.trataresort.si/wp-content/uploads/2024/07/Trata_Resort-2024_115.jpg",
                "booking_q": "Apartments Trata Gozd Martuljek",
                "booking_direct": "https://www.booking.com/hotel/si/apartments-trata.cs.html",
                "avail_badge": "⏳ Kalendář 07/2027 zatím neotevřen (jen 01/2027) · 9,6/10",
                "rooms": 1,
            },
            {
                "id": "va-z2-5", "zone": "z2", "name": "Chalet Mia – Family Cottage", "place": "Gozd Martuljek (SI)",
                "lat": 46.4836, "lon": 13.8350, "price": "~170–215 €/noc celkem (orientačně — kalendář 2027 na Bookingu zatím neotevřen)",
                "desc": "Prostorná rodinná chalupa až pro 8 osob pod masivem Martuljek se zahradou, terasou a grilem (hodnocení 8,6/10). Na Bookingu zatím nemá vypsané žádné termíny pro rok 2027.",
                "tip": "Poptat napřímo přes chalet-mia.com (na Bookingu zatím bez alokace pro 2027).",
                "url": "https://www.chalet-mia.com/", "url_label": "chalet-mia.com",
                "booking_q": "Chalet Mia Family Cottage Gozd Martuljek",
                "booking_direct": "https://www.booking.com/hotel/si/chalet-mia.cs.html",
                "avail_badge": "⏳ Kalendář 2027 na Bookingu zatím neotevřen · 8,6/10",
                "rooms": 1,
            },
        ],
        "pois": [
            {"id": "va-p-aquileia", "cat": "hrad", "name": "Aquileia (UNESCO) — římské město & bazilika", "lat": 45.7697, "lon": 13.3708, "days": [1], "price": "Mozaiky dle ceníku / venkovní areál zdarma", "age": "Bez omezení", "desc": "Podvečerní procházka římským přístavem a raně křesťanskou bazilikou UNESCO přímo u první základny.", "url": None},
            {"id": "va-p-grado", "cat": "adrenalin", "name": "Grado — půjčení člunu 40 HP (ostrov Barbana & Banco d'Orio)", "lat": 45.6789, "lon": 13.3958, "days": [2], "price": "1×8 os. ~250–310 € nebo 2×4 ~340–440 € + palivo", "age": "Bez průkazu (senza patente)", "desc": "Nejbezpečnější laguna severní Itálie pro začátečníky: plavba kolem rybářských chýší casoni, poutní ostrov Isola di Barbana, divoká písečná kosa Banco d'Orio a Porto Buso. Včas ověřit na librettu homologaci pro 8 os.!", "url": None},
            {"id": "va-p-marano", "cat": "more", "name": "Marano Lagunare & rezervace Isola della Cona", "lat": 45.7636, "lon": 13.1672, "days": [2], "price": "Zdarma / rezervace malé vstupné", "age": "Bez omezení", "desc": "Západní část laguny s tradičními dřevěnými casoni, ptačí rezervací a volnými přístavy pro 40 HP čluny.", "url": None},
            {"id": "va-p-duino", "cat": "ww2", "name": "Castello di Duino + německý bunkr Kriegsmarine (1943)", "lat": 45.7722, "lon": 13.6039, "days": [3], "price": "Bunkr v ceně vstupenky na hrad", "age": "Bez omezení", "desc": "Hrad na vápencovém útesu nad mořem a pod ním 400 m² německého bunkru vytesaného 18 m do skály r. 1943. Navazuje útesová Rilke stezka.", "url": "https://www.castellodiduino.it/"},
            {"id": "va-p-sistiana", "cat": "more", "name": "Sistiana (zátoka pod útesy)", "lat": 45.7711, "lon": 13.6286, "days": [3], "price": "Zdarma (parkování placené)", "age": "Bez omezení", "desc": "Odpolední koupání a šnorchlování pod bílými vápencovými útesy ~25 min od Aquileie.", "url": None},
            {"id": "va-p-forthensel", "cat": "hrad", "name": "Fort Hensel (Malborghetto)", "lat": 46.5067, "lon": 13.4375, "days": [4], "price": "Exteriéry volně / muzeum dle webu", "age": "Bez omezení", "desc": "Monumentální rakousko-uherská pevnost z 19. století/1. sv. v. přímo u cesty do Julských Alp.", "url": None},
            {"id": "va-p-opera4", "cat": "ww2", "name": "Forte Beisner – Opera 4 (Ugovizza, Vallo Alpino)", "lat": 46.5142, "lon": 13.4728, "days": [4, 5], "price": "Dle vypsaného termínu", "age": "Bez omezení (rezervovat!)", "desc": "Velitelský podzemní bunkr italského Alpského valu ze 30. let, později využívaný NATO do r. 1992. Komentovaná prohlídka přes Frontiera Est / Malborghetto-Valbruna.", "url": "https://www.landscapesvalcanale.eu/"},
            {"id": "va-p-fusine", "cat": "priroda", "name": "Laghi di Fusine (ledovcová jezera)", "lat": 46.4792, "lon": 13.6711, "days": [5], "price": "Parkování v létě placené", "age": "Bez omezení", "desc": "Dvě smaragdová ledovcová jezera pod severními stěnami Mangartu — okruh lesem ve stínu.", "url": None},
            {"id": "va-p-predil", "cat": "adrenalin", "name": "Lago del Predil — kajaky & SUP", "lat": 46.4222, "lon": 13.5639, "days": [5], "price": "Dle půjčovny (kajaky/SUP)", "age": "Bez omezení", "desc": "Průzračné horské jezero pod průsmykem Predil obklopené štíty Julských Alp, ideální na odpolední pádlování a koupání.", "url": None},
            {"id": "va-p-pericnik", "cat": "priroda", "name": "Dolina Vrata, vodopád Peričnik & Martuljški slapovi", "lat": 46.4389, "lon": 13.8936, "days": [6], "price": "Parkování (Vrata / Peričnik)", "age": "Bez omezení", "desc": "Ikonický dvoustupňový vodopád Peričnik (dá se projít přímo za vodní clonou!) + ledovcová dolina pod severní stěnou Triglavu.", "url": None},
            {"id": "va-p-grmecica", "cat": "adrenalin", "name": "Canyoning Grmečica (u Bohinje, SI)", "lat": 46.2781, "lon": 13.9492, "days": [7], "price": "~75–105 €/os. (vč. výbavy)", "age": "OK od 8–10 let (min. 135 cm)", "desc": "Dobrodružná krasová soutěska se skoky, skluzavkami a slaňováním (~45 min z Mojstrany). Záložně Jerečica (8+) nebo italský Rio Pielungo / Cosa (12+, ~70 €).", "url": None},
            {"id": "va-p-bohinj", "cat": "priroda", "name": "Bohinjské jezero (SI)", "lat": 46.2789, "lon": 13.8617, "days": [7], "price": "Zdarma (parkování placené)", "age": "Bez omezení", "desc": "Ledovcové jezero na odpolední koupání a relax hned po canyoningu Grmečica.", "url": None},
            {"id": "va-p-kamen", "cat": "hrad", "name": "Grad Kamen (Begunje)", "lat": 46.3842, "lon": 14.2053, "days": [8], "price": "Zdarma", "age": "Bez omezení", "desc": "Dramatická zřícenina středověkého hradu na skalním ostrohu bez davů turistů.", "url": None},
            {"id": "va-p-bled", "cat": "hrad", "name": "Bledský hrad & Pokljuška soteska", "lat": 46.3694, "lon": 14.1008, "days": [8], "price": "Hrad dle ceníku / soutěska zdarma", "age": "Bez omezení", "desc": "Skalní hrad vysoko nad jezerem Bled + chladná divoká soutěska Pokljuška soteska s kamennými mosty a minimem lidí.", "url": None},
            {"id": "va-p-zelenci", "cat": "ww2", "name": "Zelenci, Planica & bunkry Vallo Alpino (Rateče / Valbruna)", "lat": 46.4925, "lon": 13.7381, "days": [9], "price": "Zdarma (Planica parkování)", "age": "Bez omezení", "desc": "Smaragdové prameniště Sávy Dolinky, skokanské můstky Planica a pozůstatky bunkrů Alpského valu na italsko-slovinském pomezí.", "url": None},
            {"id": "va-p-santandrea", "cat": "more", "local_tip": True, "name": "Místní tip: Isola di Sant'Andrea & Banco d'Orio (40 HP kotvení)", "lat": 45.7025, "lon": 13.1928, "days": [2], "price": "V ceně 40 HP člunu", "age": "Bez průkazu (hlídat příliv & briccole)", "desc": "Opuštěné písečné duny přístupné jen z vody v laguně Marano a Grado. Držet se mezi dřevěnými kůly (briccole) a hlídat příliv/odliv kvůli mělčinám.", "url": None},
            {"id": "va-p-aquasplash", "cat": "adrenalin", "local_tip": True, "name": "Místní tip: Aquasplash Lignano (aquapark pro 13–14leté)", "lat": 45.6761, "lon": 13.1114, "days": [3], "price": "Dle sezónního ceníku", "age": "Ideální pro teenagery", "desc": "Velký letní aquapark ~25 min od Marana s prudkými a rychlými skluzavkami: Kamikaze, Black Hole, Jaracaboa a Jungle Bowl.", "url": None},
            {"id": "va-p-lancovo", "cat": "priroda", "local_tip": True, "name": "Místní tip: Soutok Sávy Dolinky a Sávy Bohinjky (Lancovo)", "lat": 46.3389, "lon": 14.1722, "days": [8], "price": "Zdarma", "age": "Bez omezení", "desc": "Oblíbené divoké štěrkové pláže místních místo přeplněného Bledu — studená křišťálová voda na rychlé zchlazení.", "url": None},
            {"id": "va-p-paragliding", "cat": "adrenalin", "local_tip": True, "name": "Místní tip: Tandem paragliding — Monte Cuarnan (Gemona) / Kobala", "lat": 46.2836, "lon": 13.1683, "days": [5, 9], "price": "~140–160 €/os.", "age": "OK 13–14 let (min. 20–30 kg, souhlas rodiče)", "desc": "Tandemové lety nad Furlanskem (Monte Cuarnan) nebo přes hranici z legendární Kobaly nad Sočou (~150–160 €, od 6–8 let). Nutná přítomnost rodiče na startu.", "url": None},
        ],
        "days": [
            {"day": 1, "date": "Ne 18. 7.", "title": "Příjezd z Prahy do Aquileie", "plan": "Příjezd k moři (Ne mimo sobotní kolony), check-in v agriturismu se snídaní, podvečerní procházka římskou Aquileií (UNESCO).", "route": [PRAGUE, (45.7697, 13.3708)], "poi_ids": ["va-p-aquileia"]},
            {"day": 2, "date": "Po 19. 7.", "title": "Celodenní člun 40 HP: laguna Grado & Marano", "plan": "Plavba bez průkazu po klidné laguně kolem casoni, ostrov Isola di Barbana, divoká písečná kosa Banco d'Orio a Porto Buso (1×8 os. nebo 2×4 os. 40 HP).", "route": [(45.7697, 13.3708), (45.6789, 13.3958), (45.7636, 13.1672), (45.7697, 13.3708)], "poi_ids": ["va-p-grado", "va-p-marano"]},
            {"day": 3, "date": "Út 20. 7.", "title": "Hrad Duino, bunkr Kriegsmarine & Sistiana", "plan": "Castello di Duino vč. německého bunkru Kriegsmarine (1943) + útesová Rilke stezka + odpolední koupání v zátoce Sistiana.", "route": [(45.7697, 13.3708), (45.7722, 13.6039), (45.7711, 13.6286), (45.7697, 13.3708)], "poi_ids": ["va-p-duino", "va-p-sistiana"]},
            {"day": 4, "date": "St 21. 7.", "title": "Přesun do Julských Alp: Fort Hensel & Opera 4", "plan": "Přejezd z moře do hor (~1,5 h po dálnici) se zastávkou u pevnosti Fort Hensel a podle termínu u bunkru Opera 4 (Ugovizza). Check-in na 6 nocí (vlastní vaření).", "route": [(45.7697, 13.3708), (46.5067, 13.4375), (46.5142, 13.4728), (46.4836, 13.8350)], "poi_ids": ["va-p-forthensel", "va-p-opera4"]},
            {"day": 5, "date": "Čt 22. 7.", "title": "Laghi di Fusine & kajaky Lago del Predil", "plan": "Dopoledne okruh kolem smaragdových jezer Laghi di Fusine, odpoledne kajaky/SUP a koupání v Lago del Predil (příp. Opera 4 pokud nevyšel Den 4).", "route": [(46.4836, 13.8350), (46.4792, 13.6711), (46.4222, 13.5639), (46.5142, 13.4728), (46.4836, 13.8350)], "poi_ids": ["va-p-fusine", "va-p-predil", "va-p-opera4"]},
            {"day": 6, "date": "Pá 23. 7.", "title": "Dolina Vrata, vodopád Peričnik & Martuljek", "plan": "Velký horský den v Triglavském NP: průchod za vodopádem Peričnik, ledovcová dolina Vrata pod Triglavem a vodopády Martuljek.", "route": [(46.4836, 13.8350), (46.4389, 13.8936), (46.4836, 13.8350)], "poi_ids": ["va-p-pericnik"]},
            {"day": 7, "date": "So 24. 7.", "title": "Canyoning Grmečica & Bohinjské jezero", "plan": "Ráno canyoning Grmečica (~45 min, od 8–10 let, ~75–105 €/os.) + odpolední koupání a relax u Bohinjského jezera.", "route": [(46.4836, 13.8350), (46.2781, 13.9492), (46.2789, 13.8617), (46.4836, 13.8350)], "poi_ids": ["va-p-grmecica", "va-p-bohinj"]},
            {"day": 8, "date": "Ne 25. 7.", "title": "Grad Kamen, Bledský hrad & Pokljuška soteska", "plan": "Romantická zřícenina Grad Kamen (Begunje), výhledy z Bledského hradu a chladná soutěska Pokljuška soteska.", "route": [(46.4836, 13.8350), (46.3842, 14.2053), (46.3694, 14.1008), (46.4836, 13.8350)], "poi_ids": ["va-p-kamen", "va-p-bled"]},
            {"day": 9, "date": "Po 26. 7.", "title": "Zelenci, Planica & bunkry Vallo Alpino", "plan": "Volnější finální den: prameniště Zelenci, mamutí můstek v Planici, pozůstatky bunkrů Vallo Alpino u Rateče/Valbruny a rozlučkový gril.", "route": [(46.4836, 13.8350), (46.4925, 13.7381), (46.4836, 13.8350)], "poi_ids": ["va-p-zelenci"]},
            {"day": 10, "date": "Út 27. 7.", "title": "Krátký návrat do Prahy (~5,5–6 h)", "plan": "Nejkratší cesta domů ze všech variant přes Villach–Tauern–Linz–ČB mimo víkendové kolony.", "route": [(46.4836, 13.8350), PRAGUE], "poi_ids": []},
        ],
        "budget": [
            ("Ubytování (9 nocí)", "41 000 – 49 000 Kč", "20 500 – 24 500 Kč", "3 noci Aquileia se snídaní (16–20 tis.) + 6 nocí Gozd Martuljek / Valbruna (24–29 tis.)"),
            ("Aktivity & vstupy", "—", "14 000 – 19 000 Kč", "Podíl na 40 HP člunu (~4,5–5,5 tis.) + Grmečica (~7,5–10,5 tis.) + Duino, Opera 4, Bled, kajaky Predil"),
            ("Doprava (1 auto)", "—", "9 000 – 11 000 Kč", "Cca 1 550–1 650 km vč. výletů, AT + SI známka, tauernské mýto, IT dálnice"),
            ("Jídlo & pití", "—", "14 000 – 18 000 Kč", "3× domácí snídaně v ceně + 6 dní vlastní vaření + pár restaurací"),
            ("Celkem orientačně", "—", "57 500 – 72 500 Kč", "Nejklidnější 40 HP laguna + extrémně krátký úterní návrat do Prahy"),
        ],
        "checklist": [
            "Leden–únor 2027: poslat přímou poptávku na agriturisma v Aquileii (Ne 18. 7. – St 21. 7.) a na Chalet Mia / Apartments Trata / Baita Alpenrose (St 21. 7. – Út 27. 7.).",
            "Vyhnout se drahému centru Kranjské Gory — Gozd Martuljek, Mojstrana a italská Valbruna/Ugovizza drží rozpočet pod 50 tis. Kč.",
            "Březen–květen 2027: rezervovat 40 HP člun v Gradu / Marano Lagunare (při 1 lodi písemně ověřit homologaci pro 8 os. v librettu, jinak 2×4) a canyoning Grmečica (limit 8–10+).",
            "Ověřit letní termín prohlídky bunkru Opera 4 (Ugovizza) na malborghettovalbruna.ud.it (příp. naplánovat na Den 4 nebo Den 5).",
            "Červen 2027: dálniční známky AT + SI a offline mapy. Stačí občanské průkazy, platí běžný EU roaming.",
        ],
    },
    {
        "id": "vB",
        "group": "reversed",
        "transfer_day": 4,
        "z1_dates": ("2027-07-18", "2027-07-21"),
        "z2_dates": ("2027-07-21", "2027-07-27"),
        "z1_date_text": "18.–21. 7. 2027",
        "z2_date_text": "21.–27. 7. 2027",
        "z1_legend": "Ubytování Z1 (3 noci, moře + snídaně)",
        "z2_legend": "Ubytování Z2 (6 nocí, hory + kuchyň)",
        "z1_emoji": "☕",
        "z2_emoji": "🏠",
        "file": "varianta-b-duino-bohinj-rupnik.html",
        "color": "#be123c",
        "short_title": "B · Duino → Bohinj & Rupnik. l. ⭐",
        "title": "Varianta B: Terstský záliv (Duino / Sistiana) → Gorenjska (Bohinj & Rupnikova linie)",
        "subtitle": "Ne 18. 7. – Út 27. 7. 2027 · Nový favorit: 3 noci vápencové útesy nad mořem se snídaní → 6 nocí slovinské hory + Grmečica + bezkonkurenční 2. sv. válka (Kriegsmarine + Kleine Berlin + Goli vrh).",
        "badge": "⭐ Nový favorit: Moře → Rupnikova linie",
        "country": "IT → SI (100 % EU / Schengen)",
        "drive_summary": "~700 km tam / ~130 km přejezd / ~560 km zpět",
        "drive_route_note": "Tam: Vídeň → Graz → Maribor → Lublaň → Duino/Sistiana · Zpět: Poljanska dolina / Bohinj → Karavanky → Villach → Tauern → Linz → ČB",
        "boat_summary": "Sistiana / Grignano: 2×40 HP (~360–460 €) pod útesy Duina & Miramare (pozor na bóru) nebo mořské kajaky",
        "lead_summary": "Grmečica u základny (8–10+) + 2×40 HP / mořské kajaky Duino",
        "castles_summary": "6 hradů: Duino, Miramare, Predjama, Škofja Loka, Kamen, Bled",
        "ww2_summary": "Bunkr Kriegsmarine (1943) + Kleine Berlin + podzemní pevnost Rupnikovy linie Goli vrh + Franja",
        "budget_stay_total": "38–48 tis. Kč",
        "budget_stay_fam": "19–24 tis. Kč",
        "budget_act_fam": "14–19 tis. Kč",
        "budget_total_fam": "57–73 tis. Kč",
        "z1_label": "Zelený Kras nad mořem: Duino-Aurisina / Sgonico (3 noci: Ne 18. 7. – St 21. 7., se snídaní)",
        "z1_target": "16 000 – 20 000 Kč celkem za 8 os. (cca 210–265 €/noc za 2 rodinné pokoje)",
        "z2_label": "Gorenjska: Poljanska dolina / Sorica / Nomenj u Bohinje (6 nocí: St 21. 7. – Út 27. 7., vlastní vaření)",
        "z2_target": "22 000 – 28 000 Kč celkem za 8 os. (cca 150–195 €/noc — levnější než Kranjska Gora!)",
        "z1_region": {"q": "Duino Aurisina, Sistiana, Italy", "slug": "Duino-Aurisina--Italy"},
        "z2_region": {"q": "Bohinj, Gorenja Vas, Slovenia", "slug": "Bohinj--Slovenia"},
        "z1_note": "Původní tipy vyřazeny po živé kontrole 30. 12. 2026: Agriturismo Ostrouska je pouze pro dospělé (nepovoluje děti), Agriturismo Bajta je pro 8 osob vyprodané (zbývají 2 pokoje pro 4 os.), Terra del Carso není aktivní na Bookingu.",
        "z2_note": "Ověřeno živě 30. 12. 2026: všechna 3 vypsaná ubytování jsou volná jako 1 celý dům / apartmán (no_rooms=1). Původní Farmhouse Chalet Apartments (Nomenj) je sice volné, ale za 4 500–5 895 € výrazně nad rozpočtem.",
        "z1_rep": (45.7647, 13.6669),
        "z2_rep": (46.1061, 14.1472),
        "accommodations": [
            {
                "id": "vb-z1-1", "zone": "z1", "name": "Hotel Alla Dolina", "place": "Sistiana (4,7 km od Duina)",
                "lat": 45.7716, "lon": 13.6373, "price": "1 323 € celkem / 3 noci (1×2L + 2×3L se snídaní)",
                "desc": "Příjemný menší hotel se zahradou a snídaní v ceně přímo nad zátokou Sistiana — pěšky/pár minut k přístavu na 40 HP čluny i k hradu Duino.",
                "tip": "Ověřeno volné pro 8 osob (3 pokoje se snídaní, hodnocení 9,2/10).",
                "url": "https://www.hoteldolina.it/", "url_label": "hoteldolina.it",
                "booking_q": "Hotel Alla Dolina Sistiana",
                "booking_direct": "https://www.booking.com/hotel/it/alla-dolina.cs.html",
                "avail_badge": "✅ Volné 18.–21. 7. · 1 323 € · 9,2/10",
            },
            {
                "id": "vb-z1-2", "zone": "z1", "name": "Crocevia – Locanda carsica contemporanea", "place": "Aurisina / Terstský Kras (1,9 km)",
                "lat": 45.7504, "lon": 13.6709, "price": "1 477 € celkem / 3 noci (se snídaní)",
                "desc": "Moderní boutique krasová locanda se snídaní v tichém prostředí jen pár minut od útesů, zámku Miramare i jeskyní.",
                "tip": "Skvělé hodnocení (9,3/10) a stylové zázemí pro 2 rodiny.",
                "url": "https://crocevia173.it/it/", "url_label": "crocevia173.it",
                "photo_url": "https://crocevia173.it/neb/cnts/11767/316159.jpeg",
                "booking_q": "Crocevia Locanda carsica contemporanea",
                "booking_direct": "https://www.booking.com/hotel/it/crocevia-locanda-carsica-contemporanea.cs.html",
                "avail_badge": "✅ Volné 18.–21. 7. · 1 477 € · 9,3/10",
            },
            {
                "id": "vb-z1-3", "zone": "z1", "name": "Villa_a.mare", "place": "Aurisina (u útesů)",
                "lat": 45.7530, "lon": 13.6660, "price": "3 133 € celkem / 3 noci (3ložnicová vila 130 m², kuchyň)",
                "desc": "Prostorná 3ložnicová vila přímo nad mořem v Aurisině s vlastním vařením — jediné volné soukromé bydlení v těsném okolí útesů.",
                "tip": "Dražší vila přímo u moře; pro levnější variantu se snídaní zvažte Agriturismo Ballaminut (855 €, 20 min západně).",
                "url": None, "url_label": None,
                "booking_q": "Villa a mare Aurisina",
                "booking_direct": "https://www.booking.com/hotel/it/villa-a-mare-sorgenti-di-aurisina.cs.html",
                "avail_badge": "✅ Volné 18.–21. 7. · 3 133 € · 8,3/10",
                "rooms": 1,
            },
            {
                "id": "vb-z2-1", "zone": "z2", "name": "Holiday Home Na Vasi", "place": "Gorenja Vas (Poljanska dolina)",
                "lat": 46.1061, "lon": 14.1472, "price": "738–840 € celkem / 6 nocí (celý dům, 1 jedn.)",
                "desc": "Klidný venkovský dům přímo v srdci Rupnikovy linie: ~15 min k podzemní pevnosti Goli vrh, ~25 min do Škofja Loky a ~40 min k Bohinji.",
                "tip": "Ověřeno volné (na Bookingu zadat no_rooms=1!). Velmi bezpečně drží celý rozpočet hluboko pod limitem.",
                "url": None, "url_label": None,
                "booking_q": "Holiday Home Na Vasi Gorenja Vas",
                "booking_direct": "https://www.booking.com/hotel/si/na-vasi.cs.html",
                "avail_badge": "✅ Volné 21.–27. 7. · 738–840 € · 9,1/10",
                "rooms": 1,
            },
            {
                "id": "vb-z2-2", "zone": "z2", "name": "Pr Fajfarju", "place": "Spodnja Sorica (nad 800 m n. m.)",
                "lat": 46.2156, "lon": 14.0358, "price": "798–1 005 € celkem / 6 nocí (celý dům, 1 jedn.)",
                "desc": "Zrekonstruovaný horský dům/chalet mezi Bohinjí a Škofja Lokou s balkony a svěžím horským vzduchem bez letních veder.",
                "tip": "Absolutní favorit cena/hodnocení (9,7/10) — ověřeno volné jako 1 celý dům!",
                "url": None, "url_label": None,
                "booking_q": "Pr Fajfarju Spodnja Sorica",
                "booking_direct": "https://www.booking.com/hotel/si/pr-fajfarju.cs.html",
                "avail_badge": "✅ Volné 21.–27. 7. · 798–1 005 € · 9,7/10",
                "rooms": 1,
            },
            {
                "id": "vb-z2-3", "zone": "z2", "name": "Apartments Pri Boštjanovcu", "place": "Gorenja Vas (Poljanska dolina)",
                "lat": 46.1051, "lon": 14.1448, "price": "1 679 € celkem / 6 nocí (4ložnicový apt. 80 m², bazén)",
                "desc": "Turistická farma s bazénem a velkým 4ložnicovým apartmánem (80 m²) přímo v Poljanské dolině kousek od pevnosti Goli vrh.",
                "tip": "Skvělý upgrade s bazénem a výborným hodnocením (9,5/10).",
                "url": "https://www.turisticnakmetija.si/sl/", "url_label": "turisticnakmetija.si",
                "photo_url": "https://www.turisticnakmetija.si/wp-content/uploads/2016/03/DSC_1408-1400x933.jpg",
                "booking_q": "Apartments Pri Bostjanovcu Gorenja Vas",
                "booking_direct": "https://www.booking.com/hotel/si/apartment-pri-bostjanovcu.cs.html",
                "avail_badge": "✅ Volné 21.–27. 7. · 1 679 € · 9,5/10",
                "rooms": 1,
            },
        ],
        "pois": [
            {"id": "vb-p-duino", "cat": "ww2", "name": "Castello di Duino + bunkr Kriegsmarine (1943) & Rilke", "lat": 45.7722, "lon": 13.6039, "days": [1, 2], "price": "Bunkr v ceně vstupenky na hrad", "age": "Bez omezení", "desc": "Hrad na vápencovém útesu nad mořem a pod ním 400 m² německého bunkru vytesaného r. 1943 (otevřeno denně v létě) + panoramatická Rilke stezka.", "url": "https://www.castellodiduino.it/"},
            {"id": "vb-p-sistiana", "cat": "adrenalin", "name": "Sistiana / Grignano — 2× člun 40 HP nebo mořské kajaky", "lat": 45.7711, "lon": 13.6286, "days": [2], "price": "2×40 HP ~360–460 €/den (+ palivo) nebo půlden", "age": "Bez průkazu (pozor na bóru)", "desc": "Plavba přímo pod svislými útesy Duina a Rilke stezky až k bílému zámku Miramare a do zátok poloostrova Muggia. V otevřeném zálivu jsou lepší 2 obratnější 40 HP čluny než 1 přetížený; při větru záložně mořské kajaky!", "url": None},
            {"id": "vb-p-miramare", "cat": "hrad", "name": "Castello di Miramare", "lat": 45.7025, "lon": 13.7125, "days": [3], "price": "Park zdarma / zámek dle ceníku", "age": "Bez omezení", "desc": "Bílý habsburský zámek na skalnatém mysu nad mořem obklopený stinným parkem.", "url": None},
            {"id": "vb-p-kleine", "cat": "ww2", "name": "Kleine Berlin (Terst) — podzemní kryty 2. sv. války", "lat": 45.6531, "lon": 13.7753, "days": [3], "price": "Komentovaná prohlídka", "age": "Bez omezení (ověřit termín)", "desc": "Rozsáhlý komplex podzemních protileteckých krytů z 2. sv. války přímo v centru Terstu (14 °C — příjemný chládek uprostřed léta!).", "url": None},
            {"id": "vb-p-skocjan", "cat": "priroda", "name": "Škocjanské jeskyně (UNESCO, SI)", "lat": 45.6639, "lon": 13.9894, "days": [4], "price": "16 € dosp. / 7,50 € (6–17 let)", "age": "Bez omezení", "desc": "Obří podzemní kaňon se stálými 12 °C cestou z moře do hor — v létě rezervovat časový slot předem.", "url": None},
            {"id": "vb-p-predjama", "cat": "hrad", "name": "Predjamský hrad (SI)", "lat": 45.8156, "lon": 14.1267, "days": [4], "price": "Standardní vstupné", "age": "Bez omezení", "desc": "Největší skalní hrad světa zasazený v ústí obří jeskyně přímo na trase přesunu.", "url": None},
            {"id": "vb-p-golivrh", "cat": "ww2", "name": "Rupnikova linie — podzemní pevnost Goli vrh", "lat": 46.0883, "lon": 14.1039, "days": [5], "price": "7 €/os. (průvodce)", "age": "Bez omezení (8–10 °C, bundy!)", "desc": "Nejlépe dochovaná podzemní pevnost meziválečné Rupnikovy linie v Poljanské dolině. Pro skupinu 8 os. lze domluvit privátní termín přes Zavod Poljanska dolina (+386 31 720 573). Navazuje muzeum v Žiri.", "url": "https://www.poljanskadolina.com/"},
            {"id": "vb-p-skofja", "cat": "hrad", "name": "Škofjeloški grad (Škofja Loka)", "lat": 46.1656, "lon": 14.3061, "days": [5], "price": "Nízké vstupné / nádvoří volné", "age": "Bez omezení", "desc": "Monumentální hrad nad nejlépe zachovalým středověkým městem Slovinska.", "url": None},
            {"id": "vb-p-grmecica", "cat": "adrenalin", "name": "Canyoning Grmečica (u Bohinje, SI)", "lat": 46.2781, "lon": 13.9492, "days": [6], "price": "~75–105 €/os. (vč. výbavy)", "age": "OK od 8–10 let (min. 135 cm)", "desc": "Krasová soutěska se skoky, přírodními skluzavkami a slaňováním přímo u horské základny! Lehčí alternativa: Jerečica (od 8 let).", "url": None},
            {"id": "vb-p-bohinj", "cat": "adrenalin", "name": "Bohinjské jezero & kajaky na Sávě Bohinjce + Mostnica", "lat": 46.2789, "lon": 13.8617, "days": [6, 8], "price": "Jezero zdarma / kajaky dle půjčovny", "age": "Bez omezení", "desc": "Ledovcové jezero na koupání po canyoningu a v další den klidné pádlování po jezeře/Sávě Bohinjce + pěší soutěska Mostnica.", "url": None},
            {"id": "vb-p-franja", "cat": "ww2", "name": "Partyzánská nemocnice Franja (soutěska Pasica)", "lat": 46.1539, "lon": 14.0289, "days": [7], "price": "Standardní vstupné (ověřit otevření!)", "age": "Bez omezení", "desc": "Legendární tajná nemocnice z 2. světové války ukrytá v úzké skalní soutěsce Pasica — unikátní památka evropského odboje. (Před odjezdem ověřit stav po případných opravách.)", "url": None},
            {"id": "vb-p-vogel", "cat": "priroda", "name": "Horský den Sorica / Ratitovec nebo Vogel", "lat": 46.2633, "lon": 13.8358, "days": [7], "price": "Zdarma (túra) / lanovka Vogel", "age": "Bez omezení", "desc": "Chladný horský hřeben s 360° výhledy na Julské Alpy a Triglav.", "url": None},
            {"id": "vb-p-kamen", "cat": "hrad", "name": "Grad Kamen (Begunje) & Bledský hrad", "lat": 46.3842, "lon": 14.2053, "days": [9], "price": "Kamen zdarma / Bled dle ceníku", "age": "Bez omezení", "desc": "Tichá skalní zřícenina Kamen a pohlednicový Bledský hrad na závěr dovolené.", "url": None},
            {"id": "vb-p-canovella", "cat": "more", "local_tip": True, "name": "Místní tip: Canovella de' Zoppoli, I Filtri & Costa dei Barbari", "lat": 45.7556, "lon": 13.6531, "days": [2], "price": "Zdarma / 40 HP člun", "age": "Bez omezení (pozor bóra; část Barbari naturistická)", "desc": "Oblíbené místní zátoky pod útesy Costiera Triestina: malý přístav s kioskem Canovella, oblázkové I Filtri a divoká Costa dei Barbari nejlépe z vody (40 HP člun / kajak).", "url": None},
            {"id": "vb-p-rosandra", "cat": "priroda", "local_tip": True, "name": "Místní tip: Val Rosandra (Glinščica) — skalní tůně místních", "lat": 45.6164, "lon": 13.8617, "days": [3], "price": "Zdarma", "age": "Bez omezení", "desc": "Vápencový kaňon přímo za Terstem s vodopády a chladnými přírodními tůněmi (pozze), kam chodí místní na letní osvěžení.", "url": None},
            {"id": "vb-p-sora", "cat": "priroda", "local_tip": True, "name": "Místní tip: Řeka Sora (Puštal, Podlubnik & tůně u Gorenje vasi)", "lat": 46.1614, "lon": 14.3075, "days": [5], "price": "Zdarma", "age": "Bez omezení", "desc": "Koupání místních v řece Soře u Ďáblova mostu v Puštalu, Podlubniku a v klidných prodnatých tůních Poljanské Sory nad Gorenjou vasí.", "url": None},
            {"id": "vb-p-dovzan", "cat": "priroda", "local_tip": True, "name": "Místní tip: Dovžanova soteska (Tržič) & bývalý radar Pasja ravan", "lat": 46.3853, "lon": 14.3264, "days": [7, 9], "price": "Zdarma", "age": "Bez omezení", "desc": "Chráněná geologická soutěska bez davů se skalními věžemi (Dovžanova soteska) a tichý hřeben Pasja ravan (1 029 m) se zbytky bývalé vojenské základny.", "url": None},
            {"id": "vb-p-paragliding", "cat": "adrenalin", "local_tip": True, "name": "Místní tip: Tandem paragliding Vogel & Vodni park Bohinj", "lat": 46.2636, "lon": 13.8122, "days": [8], "price": "~150–190 €/os. (let) / bazén dle ceníku", "age": "OK od 10 let (souhlas rodiče)", "desc": "Tandemové lety z Vogelu nad Bohinjským jezerem (nutná přítomnost rodiče na startu). K dešti/večeru krytý Vodni park Bohinj se 2 tobogány (velký venkovní až Aquasplash Lignano ~45 min).", "url": None},
        ],
        "days": [
            {"day": 1, "date": "Ne 18. 7.", "title": "Příjezd z Prahy do Krasu nad Terstem", "plan": "Příjezd mimo sobotní kolony, ubytování v zeleném Krasu (se snídaní), podvečerní procházka útesovou Rilke stezkou u Duina.", "route": [PRAGUE, (45.7647, 13.6669)], "poi_ids": ["vb-p-duino"]},
            {"day": 2, "date": "Po 19. 7.", "title": "2× člun 40 HP pod útesy + hrad Duino & bunkr 1943", "plan": "Dopolední/celodenní plavba na 2×40 HP (4+4) pod útesy Duina k Miramare a Muggii (při bóře záložně mořské kajaky) + prohlídka hradu Duino vč. bunkru Kriegsmarine (1943).", "route": [(45.7647, 13.6669), (45.7711, 13.6286), (45.7722, 13.6039), (45.7647, 13.6669)], "poi_ids": ["vb-p-sistiana", "vb-p-duino"]},
            {"day": 3, "date": "Út 20. 7.", "title": "Kleine Berlin (Terst), Miramare & moře", "plan": "Chladné podzemní protiletecké kryty Kleine Berlin v Terstu + bílý zámek Miramare s parkem + odpolední koupání u Muggie / Grignana.", "route": [(45.7647, 13.6669), (45.6531, 13.7753), (45.7025, 13.7125), (45.7647, 13.6669)], "poi_ids": ["vb-p-kleine", "vb-p-miramare"]},
            {"day": 4, "date": "St 21. 7.", "title": "Přesun do hor: Škocjan & Predjamský hrad", "plan": "Cestou z moře do Gorenjsky dvě slovinské ikony: Škocjanské jeskyně (12 °C!) a skalní Predjamský hrad. Check-in na 6 nocí (vlastní vaření).", "route": [(45.7647, 13.6669), (45.6639, 13.9894), (45.8156, 14.1267), (46.1061, 14.1472)], "poi_ids": ["vb-p-skocjan", "vb-p-predjama"]},
            {"day": 5, "date": "Čt 22. 7.", "title": "Rupnikova linie: pevnost Goli vrh & Škofja Loka", "plan": "Komentovaná prohlídka podzemní pevnosti Goli vrh (7 €/os., stálých 8–10 °C — bundy & čelovky!) + muzeum v Žiri + odpolední Škofjeloški grad.", "route": [(46.1061, 14.1472), (46.0883, 14.1039), (46.1656, 14.3061), (46.1061, 14.1472)], "poi_ids": ["vb-p-golivrh", "vb-p-skofja"]},
            {"day": 6, "date": "Pá 23. 7.", "title": "Canyoning Grmečica & Bohinjské jezero", "plan": "Adrenalinový canyoning Grmečica (od 8–10 let, ~75–105 €/os.) + odpolední koupání v ledovcovém Bohinjském jezeře.", "route": [(46.1061, 14.1472), (46.2781, 13.9492), (46.2789, 13.8617), (46.1061, 14.1472)], "poi_ids": ["vb-p-grmecica", "vb-p-bohinj"]},
            {"day": 7, "date": "So 24. 7.", "title": "Partyzánská nemocnice Franja & horský hřeben", "plan": "Tajná nemocnice z 2. sv. války v soutěsce Pasica (předem ověřit otevření) + chladná túra Sorica / Ratitovec nebo Vogel.", "route": [(46.1061, 14.1472), (46.1539, 14.0289), (46.2633, 13.8358), (46.1061, 14.1472)], "poi_ids": ["vb-p-franja", "vb-p-vogel"]},
            {"day": 8, "date": "Ne 25. 7.", "title": "Kajaky na Bohinji / Sávě Bohinjce & Mostnica", "plan": "Pádlování po průzračném jezeře nebo řece Sávě Bohinjce + chladná pěší soutěska Mostnica (Korita Mostnice).", "route": [(46.1061, 14.1472), (46.2789, 13.8617), (46.1061, 14.1472)], "poi_ids": ["vb-p-bohinj"]},
            {"day": 9, "date": "Po 26. 7.", "title": "Grad Kamen, Bledský hrad & rozlučkový gril", "plan": "Klidnější poslední výletní den: skalní zřícenina Grad Kamen (Begunje), výhledy z Bledského hradu a společný večer u domu.", "route": [(46.1061, 14.1472), (46.3842, 14.2053), (46.1061, 14.1472)], "poi_ids": ["vb-p-kamen"]},
            {"day": 10, "date": "Út 27. 7.", "title": "Krátký návrat do Prahy (~5,5–6,5 h)", "plan": "Pohodlný úterní návrat tunelem Karavanky → Villach → Tauern → Linz → ČB.", "route": [(46.1061, 14.1472), PRAGUE], "poi_ids": []},
        ],
        "budget": [
            ("Ubytování (9 nocí)", "38 000 – 48 000 Kč", "19 000 – 24 000 Kč", "3 noci Kras se snídaní (16–20 tis.) + 6 nocí Gorenjska / Bohinj (22–28 tis.)"),
            ("Aktivity & vstupy", "—", "14 000 – 19 000 Kč", "2×40 HP půlden/den nebo kajaky (~3,5–5,5 tis.) + Grmečica (~7,5–10,5 tis.) + Škocjan, Predjama, Duino, Goli vrh (7 €)"),
            ("Doprava (1 auto)", "—", "9 000 – 11 500 Kč", "Cca 1 600–1 750 km vč. výletů, AT + SI známka, Karavanky + Tauern"),
            ("Jídlo & pití", "—", "14 000 – 18 000 Kč", "3× domácí snídaně v ceně + 6 dní vlastní vaření + pár restaurací"),
            ("Celkem orientačně", "—", "56 000 – 72 500 Kč", "Nejlepší celkový poměr: 6 hradů, špičková 2. sv. v., Grmečica i útesové moře"),
        ],
        "checklist": [
            "Leden–únor 2027: poptat agriturisma v Krasu (Ne 18. 7. – St 21. 7.) a Holiday Home Na Vasi / Pr Fajfarju / Nomenj (St 21. 7. – Út 27. 7.).",
            "Březen–květen 2027: rezervovat canyoning Grmečica (limit 8–10+, min. 135 cm) a časový slot na Škocjanské jeskyně.",
            "Domluvit privátní komentovanou prohlídku pevnosti Goli vrh pro 8 osob u Zavod Poljanska dolina (+386 31 720 573, zavod@poljanskadolina.com) a ověřit otevírací dobu Kleine Berlin + nemocnice Franja.",
            "U moře sledovat předpověď větru (bóra): podle ní potvrdit 2×40 HP člun v Sistianě/Grignanu nebo přehodit na mořské kajaky.",
            "Červen 2027: dálniční známky AT + SI a offline mapy. Stačí občanské průkazy, platí běžný EU roaming.",
        ],
    },
    {
        "id": "vC",
        "group": "reversed",
        "transfer_day": 4,
        "z1_dates": ("2027-07-18", "2027-07-21"),
        "z2_dates": ("2027-07-21", "2027-07-27"),
        "z1_date_text": "18.–21. 7. 2027",
        "z2_date_text": "21.–27. 7. 2027",
        "z1_legend": "Ubytování Z1 (3 noci, moře + snídaně)",
        "z2_legend": "Ubytování Z2 (6 nocí, hory + kuchyň)",
        "z1_emoji": "☕",
        "z2_emoji": "🏠",
        "file": "varianta-c-caorle-osttirol-dolomity.html",
        "color": "#d97706",
        "short_title": "C · Caorle → Osttirol & Dolomity",
        "title": "Varianta C: Caorle & rezervace Vallevecchia (Brussa) → Osttirol & Dolomity",
        "subtitle": "Ne 18. 7. – Út 27. 7. 2027 · 3 noci divoká pláž Vallevecchia & Hemingwayova laguna → 6 nocí Východní Tyrolsko (NE Korutany!) a okraj Dolomit s Vallo Alpino.",
        "badge": "Divoká pláž + Osttirol & Dolomity",
        "country": "IT → AT / IT (100 % EU / Schengen)",
        "drive_summary": "~730 km tam / ~190 km přejezd / ~580 km zpět",
        "drive_route_note": "Tam: ČB → Linz → Tauern → Udine → Brussa/Caorle · Zpět: Kartitsch/Sillian → Felbertauern → Salzburg → Linz → ČB",
        "boat_summary": "Caorle / Porto Santa Margherita: 2×40 HP (~360–480 €) nebo 1×8 (~260–300 €) — casoni + Vallevecchia",
        "lead_summary": "40 HP člun Caorle + Osttirol canyoning (8+/12+) + řeka Isel",
        "castles_summary": "Burg Heinfels, Schloss Bruck (Lienz), Portobuffolè",
        "ww2_summary": "Vallo Alpino: Sbarramento Passo Monte Croce Comelico (Opera 10) + Sbarramento Dobbiaco",
        "budget_stay_total": "39–49 tis. Kč",
        "budget_stay_fam": "19,5–24,5 tis. Kč",
        "budget_act_fam": "13,5–18,5 tis. Kč",
        "budget_total_fam": "58–74 tis. Kč",
        "z1_label": "Brussa / přírodní rezervace Vallevecchia u Caorle (3 noci: Ne 18. 7. – St 21. 7., se snídaní)",
        "z1_target": "16 000 – 20 000 Kč celkem za 8 os. (cca 205–265 €/noc — venkov bez hotelových letovisek)",
        "z2_label": "Osttirol: Kartitsch / Sillian (6 nocí: St 21. 7. – Út 27. 7., vlastní vaření)",
        "z2_target": "23 000 – 29 000 Kč celkem za 8 os. (cca 155–205 €/noc — dostupnější než Cortina!)",
        "z1_region": {"q": "Caorle, Brussa, Italy", "slug": "Caorle--Italy"},
        "z2_region": {"q": "Kartitsch, Sillian, Osttirol, Austria", "slug": "Sillian--Austria"},
        "z1_rep": (45.6611, 12.9508),
        "z2_rep": (46.7267, 12.4822),
        "accommodations": [
            {
                "id": "vc-z1-1", "zone": "z1", "name": "Brussa Horse Oasi (BHO)", "place": "Brussa / Caorle",
                "lat": 45.6611, "lon": 12.9508, "price": "~210–260 €/noc celkem (2 jedn.)",
                "desc": "Klidný agriturismo / ranč v přírodě se snídaní jen pár minut od divoké 4km neobydlené pláže Vallevecchia.",
                "tip": "Ověřit dostupnost 2 apartmánů/pokojů se snídaní na Ne 18. 7. – St 21. 7.",
                "url": "https://www.brussahorseoasi.it/", "url_label": "brussahorseoasi.it",
                "booking_q": "Brussa Horse Oasi Caorle",
            },
            {
                "id": "vc-z1-2", "zone": "z1", "name": "Agriturismo Ca' Lealtà", "place": "Brussa / Vallevecchia",
                "lat": 45.6542, "lon": 12.9481, "price": "~205–255 €/noc celkem",
                "desc": "Tradiční benátský statek u hranice přírodní rezervace Vallevecchia — ideální venkovský klid s domácí snídaní.",
                "tip": "Skvělý poměr cena/poloha mimo přelidněné Bibione a Caorle.",
                "url": "https://www.agriturismocalealta.it/", "url_label": "agriturismocalealta.it",
                "photo_url": "https://www.agriturismocalealta.it/wp-content/uploads/2015/12/9.jpg",
                "booking_q": "Agriturismo Ca Lealta Brussa",
            },
            {
                "id": "vc-z1-3", "zone": "z1", "name": "B&B Brussa 340", "place": "Brussa",
                "lat": 45.6689, "lon": 12.9531, "price": "~215–265 €/noc celkem (2 pokoje)",
                "desc": "Malé moderní rodinné ubytování přímo na jediné příjezdové cestě k rezervaci Vallevecchia s velmi chválenou bufetovou snídaní.",
                "tip": "Rychlá ranní cesta na pláž ještě před příjezdem denních návštěvníků.",
                "url": None, "url_label": None,
                "booking_q": "Brussa 340 Caorle",
            },
            {
                "id": "vc-z2-1", "zone": "z2", "name": "Die Waldruhe", "place": "Kartitsch (Osttirol, AT)",
                "lat": 46.7267, "lon": 12.4822, "price": "~155–200 €/noc celkem",
                "desc": "Tichý horský dům se zahradou a terasou v chladném údolí Gailtal / Osttirol, jen ~30 min od Lago di Braies i Dobbiaca (a NE v Korutanech!).",
                "tip": "Poptat napřímo pro 8 osob na 6 nocí (St 21. 7. – Út 27. 7.).",
                "url": "https://waldruhe.at/site/en/", "url_label": "waldruhe.at",
                "photo_url": "https://waldruhe.at/site/assets/img/hotel/waldruhe_old.jpg",
                "booking_q": "Die Waldruhe Kartitsch",
            },
            {
                "id": "vc-z2-2", "zone": "z2", "name": "Apartment Familie Webhofer", "place": "Kartitsch (Osttirol, AT)",
                "lat": 46.7294, "lon": 12.4864, "price": "~150–195 €/noc celkem (2 apt.)",
                "desc": "Dva prostorné apartmány v rodinném domě s balkony a panoramatickým výhledem na Karnské Alpy a Lienzské Dolomity.",
                "tip": "Výborná volba pro 2 rodiny se samostatným soukromím a kuchyněmi.",
                "url": None, "url_label": None,
                "booking_q": "Apartment Familie Webhofer Kartitsch",
            },
            {
                "id": "vc-z2-3", "zone": "z2", "name": "Chalet West", "place": "Sillian (Osttirol, AT)",
                "lat": 46.7486, "lon": 12.4189, "price": "~170–215 €/noc celkem",
                "desc": "Moderní chalet/apartmány s kuchyní, saunou a venkovním krbem přímo u hranic s Jižním Tyrolskem. (Italská alternativa: Chalet Le Coccole, Sappada.)",
                "tip": "Perfektní poloha na výjezdy do Dobbiaca, Braies i pod Tre Cime.",
                "url": "https://chalet-west.at/", "url_label": "chalet-west.at",
                "photo_url": "https://chaletwest5813.live-website.com/wp-content/uploads/2024/11/Chalet-West-Urlaub-Osttirol-Sudtirol-1-scaled.jpg",
                "booking_q": "Chalet West Sillian",
            },
        ],
        "pois": [
            {"id": "vc-p-vallevecchia", "cat": "more", "name": "Přírodní rezervace Vallevecchia (Brussa)", "lat": 45.6231, "lon": 12.9614, "days": [1, 3], "price": "Parkování / pláž volná", "age": "Bez omezení", "desc": "4 km divoké neobydlené písčité pláže bez lehátek, duny a piniové lesy — ráj bez masových resortů.", "url": None},
            {"id": "vc-p-caorle", "cat": "adrenalin", "name": "Caorle / Porto Santa Margherita — 40 HP člun lagunou", "lat": 45.5994, "lon": 12.8878, "days": [2], "price": "2×40 HP ~360–480 € nebo 1×8 ~260–300 € + palivo", "age": "Bez průkazu (senza patente)", "desc": "Unikátní kombinace: klidný labyrint lagunových kanálů kolem rákosových chat casoni (Hemingwayova laguna) + výjezd na moře podél divoké pláže Vallevecchia.", "url": None},
            {"id": "vc-p-concordia", "cat": "hrad", "name": "Concordia Sagittaria & Portogruaro", "lat": 45.7564, "lon": 12.8425, "days": [3], "price": "Zdarma", "age": "Bez omezení", "desc": "Římské vykopávky a benátské vodní mlýny kousek ve vnitrozemí od Brussy.", "url": None},
            {"id": "vc-p-portobuffole", "cat": "hrad", "name": "Portobuffolè (středověké městečko)", "lat": 45.8536, "lon": 12.5369, "days": [4], "price": "Zdarma", "age": "Bez omezení", "desc": "Malebná zastávka cestou z pobřeží nahoru do Osttirolu a Dolomit.", "url": None},
            {"id": "vc-p-heinfels", "cat": "hrad", "name": "Burg Heinfels („Královna Pustertalu“)", "lat": 46.7478, "lon": 12.4356, "days": [4, 5], "price": "Vstupné dle ceníku", "age": "Bez omezení", "desc": "Nově zrekonstruovaný obří hrad přímo nad Sillianem s interaktivní expozicí.", "url": None},
            {"id": "vc-p-vallo", "cat": "ww2", "name": "Vallo Alpino — Passo Monte Croce Comelico (Opera 10)", "lat": 46.6556, "lon": 12.4211, "days": [5], "price": "Exteriéry volně", "age": "Bez omezení", "desc": "Masivní podzemní pevnostní linie („Linea non mi fido“, 1939–1942) přímo na průsmyku mezi Jižním Tyrolskem a Venetem.", "url": None},
            {"id": "vc-p-dobbiaco", "cat": "ww2", "name": "Sbarramento di Dobbiaco (bunkry & protitankové příkopy)", "lat": 46.7031, "lon": 12.2194, "days": [5], "price": "Exteriéry volně", "age": "Bez omezení", "desc": "Betonové bunkry a opevnění údolí Pustertal z 2. světové války hned za rakousko-italskou hranicí.", "url": None},
            {"id": "vc-p-braies", "cat": "priroda", "name": "Lago di Braies (brzy ráno!) & Prato Piazza", "lat": 46.6943, "lon": 12.0854, "days": [6], "price": "Placené parkování / nutná rezervace v létě", "age": "Bez omezení", "desc": "Ikonické smaragdové jezero Dolomit (vyrazit brzy ráno!) + náhorní plošina Prato Piazza s výhledy a zbytky vojenských cest.", "url": None},
            {"id": "vc-p-galitzen", "cat": "adrenalin", "name": "Osttirol canyoning (8+/12+) & soutěska Galitzenklamm", "lat": 46.8092, "lon": 12.7186, "days": [7], "price": "~75–95 €/os. (canyoning) + soutěska dle ceníku", "age": "OK: rodinný od 8, sportovní od 12 let!", "desc": "Canyoning v soutěskách kolem Lienzu/Virgenu bez věkového omezení pro 13–14leté + pěší lávky a krátké ferraty v Galitzenklamm.", "url": None},
            {"id": "vc-p-bruck", "cat": "hrad", "name": "Schloss Bruck (Lienz) & ledovcová řeka Isel", "lat": 46.8325, "lon": 12.7536, "days": [7], "price": "Muzeum dle ceníku / řeka zdarma", "age": "Bez omezení", "desc": "Hrad nad Lienzem a poslední volně tekoucí ledovcová řeka Východních Alp (možnost raftingu / kajaků).", "url": None},
            {"id": "vc-p-trecime", "cat": "priroda", "name": "Lago di Misurina & Tre Cime di Lavaredo", "lat": 46.6187, "lon": 12.3028, "days": [8], "price": "Mýtná silnice / parkování (rezervace!)", "age": "Bez omezení", "desc": "Nejznámější silueta Dolomit — celodenní vysokohorská okružní túra bez úmorných veder (~2 300 m n. m.).", "url": None},
            {"id": "vc-p-umbal", "cat": "priroda", "name": "Umbalfälle (Virgental, Vysoké Taury)", "lat": 47.0189, "lon": 12.2631, "days": [9], "price": "Parkování", "age": "Bez omezení", "desc": "Dramatické ledovcové kaskády ve Virgentalu — klidný přírodní klenot mimo hlavní davy.", "url": None},
            {"id": "vc-p-sappada", "cat": "priroda", "name": "Sappada & soutěska Acquatona (záložní Den 9)", "lat": 46.5656, "lon": 12.6836, "days": [9], "price": "Zdarma", "age": "Bez omezení", "desc": "Tradiční dřevěná horská vesnice na italské straně Karnských Alp.", "url": None},
            {"id": "vc-p-aquafollie", "cat": "adrenalin", "local_tip": True, "name": "Místní tip: Aquafollie Caorle (Boomerang, Vortex, Kamikaze)", "lat": 45.6056, "lon": 12.8856, "days": [3], "price": "Dle sezónního ceníku", "age": "Skvělé pro 13–14leté", "desc": "Rodinný aquapark v Caorle s moderními adrenalinovými atrakcemi: 15m half-pipe Boomerang na nafukovačce, dvojitý vír Vortex a Kamikaze.", "url": None},
            {"id": "vc-p-villgraten", "cat": "priroda", "local_tip": True, "name": "Místní tip: Villgratental & Innervillgraten (Oberstalleralm)", "lat": 46.8197, "lon": 12.3578, "days": [6], "price": "Zdarma", "age": "Bez omezení (Bergsteigerdorf bez lanovek)", "desc": "Autentické horské údolí vědomě bez masových lanovek a mega-hotelů — dřevěné salaše Oberstalleralm/Unterstalleralm a přírodní Kneipp v ledovcových potocích.", "url": None},
            {"id": "vc-p-defereggen", "cat": "priroda", "local_tip": True, "name": "Místní tip: Defereggental (St. Jakob) & divoké břehy řeky Isel", "lat": 46.9169, "lon": 12.3303, "days": [9], "price": "Zdarma", "age": "Bez omezení", "desc": "Klidná boční dolina bez turistických davů — štěrkové břehy neregulované ledovcové řeky Isel a vysokohorská jezera u Staller Sattel (např. Uggl See).", "url": None},
            {"id": "vc-p-paragliding", "cat": "adrenalin", "local_tip": True, "name": "Místní tip: Paragliding Zettersfeld & Dolomitenbad Lienz (90m tobogán)", "lat": 46.8639, "lon": 12.7850, "days": [7], "price": "~159–229 €/os. (let) / bazén dle ceníku", "age": "OK od 5 let / 1 m (souhlas rodiče)", "desc": "Tandemové lety nad Lienzskými Dolomity (Airtime Austria, klasik ~159 €, akční ~179–229 €). Vedle ve městě Dolomitenbad Lienz s 90m LED tobogánem s časomírou!", "url": None},
        ],
        "days": [
            {"day": 1, "date": "Ne 18. 7.", "title": "Příjezd do Brussy / Vallevecchia", "plan": "Příjezd k moři mimo sobotní kolony, ubytování u rezervace se snídaní, podvečerní koupání na divoké pláži Vallevecchia.", "route": [PRAGUE, (45.6611, 12.9508), (45.6231, 12.9614)], "poi_ids": ["vc-p-vallevecchia"]},
            {"day": 2, "date": "Po 19. 7.", "title": "Člun 40 HP: laguna Caorle & casoni + Vallevecchia", "plan": "Celodenní plavba bez průkazu mezi rákosovými chatami casoni a podél divoké pláže Vallevecchia + podvečerní historické centrum Caorle.", "route": [(45.6611, 12.9508), (45.5994, 12.8878), (45.6611, 12.9508)], "poi_ids": ["vc-p-caorle"]},
            {"day": 3, "date": "Út 20. 7.", "title": "Pláž Vallevecchia, Concordia Sagittaria & Portogruaro", "plan": "Dopoledne moře / SUP na 4km prázdné pláži, odpoledne římská Concordia Sagittaria a vodní mlýny v Portogruaru.", "route": [(45.6611, 12.9508), (45.6231, 12.9614), (45.7564, 12.8425), (45.6611, 12.9508)], "poi_ids": ["vc-p-vallevecchia", "vc-p-concordia"]},
            {"day": 4, "date": "St 21. 7.", "title": "Přesun do Osttirolu: Portobuffolè & Burg Heinfels", "plan": "Přesun do Východního Tyrolska (~2,5 h) se zastávkou v Portobuffolè a u zrekonstruovaného hradu Burg Heinfels. Check-in na 6 nocí (vlastní vaření).", "route": [(45.6611, 12.9508), (45.8536, 12.5369), (46.7478, 12.4356), (46.7267, 12.4822)], "poi_ids": ["vc-p-portobuffole", "vc-p-heinfels"]},
            {"day": 5, "date": "Čt 22. 7.", "title": "Vallo Alpino: Opera 10 & Dobbiaco + Heinfels", "plan": "Bunkry 2. světové války hned za hranicí: Sbarramento Passo Monte Croce Comelico (Opera 10) a Sbarramento Dobbiaco + prohlídka Burg Heinfels.", "route": [(46.7267, 12.4822), (46.6556, 12.4211), (46.7031, 12.2194), (46.7478, 12.4356), (46.7267, 12.4822)], "poi_ids": ["vc-p-vallo", "vc-p-dobbiaco", "vc-p-heinfels"]},
            {"day": 6, "date": "Pá 23. 7.", "title": "Lago di Braies (brzy ráno) & Prato Piazza", "plan": "Časný výjezd k ikonickému Lago di Braies (nutná letní rezervace vjezdu) + chladná vysokohorská plošina Prato Piazza.", "route": [(46.7267, 12.4822), (46.6943, 12.0854), (46.7267, 12.4822)], "poi_ids": ["vc-p-braies"]},
            {"day": 7, "date": "So 24. 7.", "title": "Osttirol canyoning (12+), Galitzenklamm & Schloss Bruck", "plan": "Sportovní canyoning v Osttirolu (oficiálně od 12 let!) + soutěska Galitzenklamm + podvečerní hrad Schloss Bruck v Lienzu a řeka Isel.", "route": [(46.7267, 12.4822), (46.8092, 12.7186), (46.8325, 12.7536), (46.7267, 12.4822)], "poi_ids": ["vc-p-galitzen", "vc-p-bruck"]},
            {"day": 8, "date": "Ne 25. 7.", "title": "Lago di Misurina & Tre Cime di Lavaredo", "plan": "Královská okružní túra kolem Tre Cime di Lavaredo (~2 300 m, svěží horský vzduch!) + zastávka u Lago di Misurina.", "route": [(46.7267, 12.4822), (46.6187, 12.3028), (46.7267, 12.4822)], "poi_ids": ["vc-p-trecime"]},
            {"day": 9, "date": "Po 26. 7.", "title": "Umbalfälle (Virgental) nebo Sappada", "plan": "Volnější finální den: ledovcové vodopády Umbalfälle v údolí Virgental (nebo klidnější italská Sappada a Acquatona).", "route": [(46.7267, 12.4822), (47.0189, 12.2631), (46.7267, 12.4822)], "poi_ids": ["vc-p-umbal", "vc-p-sappada"]},
            {"day": 10, "date": "Út 27. 7.", "title": "Krátký návrat do Prahy (~6–6,5 h)", "plan": "Pohodlný úterní návrat přes Felbertauern → Salzburg → Linz → ČB.", "route": [(46.7267, 12.4822), PRAGUE], "poi_ids": []},
        ],
        "budget": [
            ("Ubytování (9 nocí)", "39 000 – 49 000 Kč", "19 500 – 24 500 Kč", "3 noci Brussa se snídaní (16–20 tis.) + 6 nocí Kartitsch / Sillian (23–29 tis.)"),
            ("Aktivity & vstupy", "—", "13 500 – 18 500 Kč", "Podíl na 40 HP člunu (~4,5–6 tis.) + canyoning Osttirol (~7,5–9,5 tis.) + Heinfels, Galitzenklamm, mýto Tre Cime"),
            ("Doprava (1 auto)", "—", "9 500 – 12 000 Kč", "Cca 1 700–1 850 km vč. výletů, AT známka, Tauern / Felbertauern, IT dálnice"),
            ("Jídlo & pití", "—", "14 000 – 18 000 Kč", "3× domácí snídaně v ceně + 6 dní vlastní vaření + pár restaurací"),
            ("Celkem orientačně", "—", "56 500 – 73 000 Kč", "Divoká 4km pláž + 40 HP laguna + Dolomity (Tre Cime, Braies) + Osttirol bez davů"),
        ],
        "checklist": [
            "Leden–únor 2027: poslat přímý e-mail na Brussa Horse Oasi / Ca' Lealtà / B&B Brussa 340 (Ne 18. 7. – St 21. 7.) a na Die Waldruhe / Familie Webhofer / Chalet West (St 21. 7. – Út 27. 7.).",
            "Březen–květen 2027: rezervovat 40 HP člun v Caorle / Porto Santa Margherita (ověřit homologaci pro 8 os., nebo vzít 2×4) a canyoning v Osttirolu (limit 12+ pro sportovní trasy).",
            "Před létem včas ověřit povinné rezervace vjezdu / parkování pro Lago di Braies a Tre Cime di Lavaredo (mýtná silnice Auronzo).",
            "Červen 2027: dálniční známka AT, poplatek Felbertauern (na cestu zpět) a offline mapy. Stačí občanské průkazy, platí běžný EU roaming.",
        ],
    },
    {
        "id": "vD",
        "group": "reversed",
        "transfer_day": 4,
        "z1_dates": ("2027-07-18", "2027-07-21"),
        "z2_dates": ("2027-07-21", "2027-07-27"),
        "z1_date_text": "18.–21. 7. 2027",
        "z2_date_text": "21.–27. 7. 2027",
        "z1_legend": "Ubytování Z1 (3 noci, moře + snídaně)",
        "z2_legend": "Ubytování Z2 (6 nocí, hory + kuchyň)",
        "z1_emoji": "☕",
        "z2_emoji": "🏠",
        "file": "varianta-d-delta-po-trentino.html",
        "color": "#059669",
        "short_title": "D · Delta del Po → Trentino",
        "title": "Varianta D: Delta del Po (Rosolina / Albarella) → Trentino (Val di Non & Val di Ledro)",
        "subtitle": "Ne 18. 7. – Út 27. 7. 2027 · Nejlevnější z nových variant: 3 noci divoké písečné ostrovy delty Pádu s nejlevnějším 40 HP člunem → 6 nocí Val di Non & Ledro s kajaky uvnitř kaňonu Rio Novella.",
        "badge": "Nejlevnější z nových · Kajaky v kaňonu",
        "country": "IT → IT (100 % EU / Schengen)",
        "drive_summary": "~820 km tam / ~210 km přejezd / ~640 km zpět",
        "drive_route_note": "Tam: Plzeň → Mnichov → Brenner → Verona → Padova → Delta del Po · Zpět: Val di Non → Brenner → Mnichov → Plzeň",
        "boat_summary": "Porto Levante / Albarella: nejlevnější 40 HP v IT (2×4 ~320–420 € + palivo) — Scanno Cavallari & Isola dell'Amore",
        "lead_summary": "Kajaky kaňonem Rio Novella (5+) + canyoning Rio Nero (8–12+)",
        "castles_summary": "Mesola, Beseno, Buonconsiglio, Castel Thun, San Romedio, Stenico",
        "ww2_summary": "Gallerie di Piedicastello (Trento), Forte Garda / Monte Brione (1943–45), Rovereto",
        "budget_stay_total": "36–46 tis. Kč",
        "budget_stay_fam": "18–23 tis. Kč",
        "budget_act_fam": "14–19 tis. Kč",
        "budget_total_fam": "56–72 tis. Kč",
        "z1_label": "Přírodní park Delta del Po (Taglio di Po / Rosolina / Porto Viro, 3 noci: Ne 18. 7. – St 21. 7., se snídaní)",
        "z1_target": "15 000 – 19 000 Kč celkem za 8 os. (cca 190–245 €/noc — naprostý klid přírodního parku)",
        "z2_label": "Trentino: Val di Non / Val di Ledro (6 nocí: St 21. 7. – Út 27. 7., vlastní vaření)",
        "z2_target": "21 000 – 27 000 Kč celkem za 8 os. (cca 140–190 €/noc — výrazně levnější než Garda či Dolomity)",
        "z1_region": {"q": "Delta del Po, Rosolina, Italy", "slug": "Rosolina--Italy"},
        "z2_region": {"q": "Val di Non, Trentino, Italy", "slug": "Val-di-Non--Italy"},
        "z1_rep": (45.0044, 12.2122),
        "z2_rep": (46.3653, 11.0339),
        "accommodations": [
            {
                "id": "vd-z1-1", "zone": "z1", "name": "Agriturismo La Presa", "place": "Taglio di Po (Delta del Po)",
                "lat": 44.9961, "lon": 12.2089, "price": "~195–240 €/noc celkem (2 pokoje)",
                "desc": "Historický venkovský dvůr přímo na břehu Pádu pár minut od Porto Viro, domácí snídaně, zahrada a kola k zapůjčení.",
                "tip": "Výborná poloha na výjezdy do Porto Levante i na jih ke hradu Mesola.",
                "url": "https://www.lapresa.it/", "url_label": "lapresa.it",
                "photo_url": "https://www.lapresa.it/wp-content/themes/lapresa/images/prenotazioni-agriturismo-lapresa.jpg",
                "booking_q": "Agriturismo La Presa Taglio di Po",
            },
            {
                "id": "vd-z1-2", "zone": "z1", "name": "Rifugio Natura Delta Po", "place": "Rosolina",
                "lat": 45.0844, "lon": 12.2886, "price": "~190–235 €/noc celkem",
                "desc": "Foresteria přírodního parku obklopená piniovým lesem a lagunou s italskou snídaní v ceně — klidné zázemí kousek od Rosolina Mare.",
                "tip": "Ideální pro rychlý dojezd k Chioggii i do přístavů v deltě.",
                "url": "https://www.venetodeltapo.it/", "url_label": "venetodeltapo.it",
                "photo_url": "https://www.venetodeltapo.it/wp-content/uploads/2023/03/museo-della-bonifica_-veneto-delta-del-po.jpg",
                "booking_q": "Rifugio Natura Delta Po Rosolina",
            },
            {
                "id": "vd-z1-3", "zone": "z1", "name": "Agriturismo La Fraterna", "place": "Porto Viro / Delta del Po",
                "lat": 45.0219, "lon": 12.2417, "price": "~195–245 €/noc celkem",
                "desc": "Rodinná farma s domácími koláči a marmeládami v tiché krajině ramen Pádu a rybářských údolí.",
                "tip": "Poptat napřímo 2 rodinné jednotky pro 4+4 na termín Ne 18. 7. – St 21. 7.",
                "url": "https://www.agriturismolafraterna.it/", "url_label": "agriturismolafraterna.it",
                "photo_url": "https://www.agriturismolafraterna.it/wp-content/uploads/2026/08/Agriturismo-La-Fraterna-Alloggiare-nel-Delta-del-Po-Via-Mentone-13-45015-Porto-Tolle-RO-25-400x267.jpg",
                "booking_q": "Agriturismo La Fraterna Porto Viro",
            },
            {
                "id": "vd-z2-1", "zone": "z2", "name": "Ciasa Erica", "place": "Cles (Val di Non)",
                "lat": 46.3653, "lon": 11.0339, "price": "~145–190 €/noc celkem (2 apt.)",
                "desc": "Prostorné apartmány se zahradou, terasou a plně vybavenými kuchyněmi přímo u Lago di Santa Giustina a kajaků v kaňonu Novella.",
                "tip": "Skvělý poměr cena/poloha i pro krátký úterní návrat přes Brenner.",
                "url": None, "url_label": None,
                "booking_q": "Ciasa Erica Cles Val di Non",
            },
            {
                "id": "vd-z2-2", "zone": "z2", "name": "Chalet La Nos", "place": "Molina di Ledro (Val di Ledro)",
                "lat": 45.8758, "lon": 10.7689, "price": "~155–200 €/noc celkem",
                "desc": "Dřevěný chalet v zeleni kousek od chladného horského jezera Lago di Ledro a startu canyoningu Rio Nero.",
                "tip": "Pokud upřednostníte delší dny u jezera Ledro a Gardy místo jablečných sadů Val di Non.",
                "url": None, "url_label": None,
                "booking_q": "Chalet La Nos Molina di Ledro",
            },
            {
                "id": "vd-z2-3", "zone": "z2", "name": "Venkovský dům / maso Fondo–Cavareno", "place": "Fondo / Cavareno (Val di Non)",
                "lat": 46.4375, "lon": 11.1356, "price": "~140–185 €/noc celkem",
                "desc": "Samostatný horský dům nebo zrekonstruovaný maso se zahradou (3–4 ložnice) přímo u soutěsky Canyon Rio Sass ve vyšší nadmořské výšce (~980 m).",
                "tip": "Nejchladnější zázemí ve Val di Non; hledat na Booking / Novasol pro 8 osob.",
                "url": None, "url_label": None,
                "booking_q": "Casa vacanze Fondo Cavareno Val di Non",
            },
        ],
        "pois": [
            {"id": "vd-p-rosolina", "cat": "more", "name": "Rosolina Mare & botanická zahrada delty", "lat": 45.1072, "lon": 12.3275, "days": [1], "price": "Pláž volná", "age": "Bez omezení", "desc": "Podvečerní koupání na rozlehlé písčité pláži mezi mořem a piniovými lesy po příjezdu z Prahy.", "url": None},
            {"id": "vd-p-boat", "cat": "adrenalin", "name": "Porto Levante — 40 HP čluny do delty Pádu", "lat": 45.0608, "lon": 12.3469, "days": [2], "price": "2×40 HP ~320–420 €/den + palivo (nejlevnější v IT!)", "age": "Bez průkazu (senza patente)", "desc": "Plavba rameny delty Pádu a lagunami k divokým písečným ostrovům Scanno Cavallari a Isola dell'Amore — volné koupání a pozorování plameňáků!", "url": None},
            {"id": "vd-p-mesola", "cat": "hrad", "name": "Castello di Mesola", "lat": 44.9206, "lon": 12.2294, "days": [2], "price": "Exteriéry volné / muzeum dle ceníku", "age": "Bez omezení", "desc": "Renesanční pevnost rodu Este na okraji delty Pádu a lesa Bosco della Mesola.", "url": None},
            {"id": "vd-p-chioggia", "cat": "more", "name": "Chioggia („Malé Benátky“) & ostrov Pellestrina", "lat": 45.2206, "lon": 12.2794, "days": [3], "price": "Zdarma (trajekt na Pellestrinu placený)", "age": "Bez omezení", "desc": "Autentické rybářské město s kanály bez davů Benátek a klidná úzká pláž na ostrově Pellestrina.", "url": None},
            {"id": "vd-p-beseno", "cat": "hrad", "name": "Castel Beseno (největší hrad Trentina)", "lat": 45.9325, "lon": 11.1114, "days": [4], "price": "Dle ceníku", "age": "Bez omezení", "desc": "Obří renesanční pevnost na kopci nad údolím Adige přímo na cestě z delty do Trenta.", "url": None},
            {"id": "vd-p-buonconsiglio", "cat": "ww2", "name": "Trento: Castello del Buonconsiglio & Gallerie di Piedicastello", "lat": 46.0714, "lon": 11.1269, "days": [4], "price": "Gallerie zdarma / hrad dle ceníku", "age": "Bez omezení", "desc": "Monumentální hrad v Trentu + obří silniční tunely Gallerie di Piedicastello proměněné v moderní muzeum 20. století a bombardování Trenta za 2. sv. války.", "url": None},
            {"id": "vd-p-novella", "cat": "adrenalin", "name": "Kajaky kaňonem Rio Novella (Lago di Santa Giustina)", "lat": 46.3731, "lon": 11.0642, "days": [5], "price": "60 € dosp. / 45 € (5–17 let)", "age": "OK od 5 let!", "desc": "Unikátní pádlování z jezera přímo dovnitř úzké skalní rozsedliny kaňonu Rio Novella (Parco Fluviale Novella — včas rezervovat slot!).", "url": "https://www.parcofluvialenovella.it/"},
            {"id": "vd-p-riosass", "cat": "priroda", "name": "Canyon Rio Sass (Fondo — lávková soutěska)", "lat": 46.4378, "lon": 11.1367, "days": [5], "price": "Vstupné s průvodcem", "age": "Bez věkového limitu", "desc": "Hluboká chladná soutěska s kovovými lávkami, vodopády a helmou — ideální odpolední doplněk ke kajakům.", "url": "https://www.canyonriosass.it/"},
            {"id": "vd-p-ledro", "cat": "adrenalin", "name": "Canyoning Rio Nero (Val di Ledro) & Lago di Ledro", "lat": 45.8819, "lon": 10.7514, "days": [6], "price": "~75–90 €/os. (vč. výbavy)", "age": "OK od 8–12 let (nebrat „advanced 16+“!)", "desc": "Hravý kaňon se skoky, skluzavkami a ~22m slaněním (záložně Palvico od 11–12 let / min. 35–40 kg) + odpolední koupání v chladném Lago di Ledro.", "url": None},
            {"id": "vd-p-fortegarda", "cat": "ww2", "name": "Forte Garda / Monte Brione (Riva del Garda — kryty 1943–45)", "lat": 45.8806, "lon": 10.8622, "days": [6], "price": "Volně přístupné (exteriéry / vyhlídka)", "age": "Bez omezení", "desc": "Rakousko-uherská pevnost nad Gardou a v podzemí Monte Brione německé kryty a podzemní továrny z let 1943–1945.", "url": None},
            {"id": "vd-p-thun", "cat": "hrad", "name": "Castel Thun (Val di Non)", "lat": 46.2669, "lon": 11.0933, "days": [7], "price": "Dle ceníku", "age": "Bez omezení", "desc": "Pohádkový renesanční hrad s věžemi a původním vybavením uprostřed jablečných sadů Val di Non.", "url": None},
            {"id": "vd-p-romedio", "cat": "hrad", "name": "Skalní poustevna San Romedio (soutěska)", "lat": 46.3669, "lon": 11.1097, "days": [7], "price": "Zdarma", "age": "Bez omezení", "desc": "Dramatický komplex pěti kostelů nalepený na 70m skalní věži — nádherná přístupová cesta vytesaná ve skále.", "url": None},
            {"id": "vd-p-tovel", "cat": "priroda", "name": "Lago di Tovel (Brentské Dolomity)", "lat": 46.2611, "lon": 10.9489, "days": [8], "price": "Placené parkování (v létě rezervace)", "age": "Bez omezení", "desc": "Křišťálové horské jezero v 1 178 m n. m. v srdci NP Adamello-Brenta — okruh lesem a odpolední koupání/piknik.", "url": None},
            {"id": "vd-p-molveno", "cat": "priroda", "name": "Lago di Molveno & Castel Stenico", "lat": 46.1389, "lon": 10.9628, "days": [9], "price": "Jezero zdarma / hrad dle ceníku", "age": "Bez omezení", "desc": "Jedno z nejhezčích italských horských jezer přímo pod masivem Brenty + středověký hrad Stenico na závěr.", "url": None},
            {"id": "vd-p-scanno", "cat": "more", "local_tip": True, "name": "Místní tip: Scanno Cavallari, Rifugio Il Ghebo & Sacca Scardovari", "lat": 45.0414, "lon": 12.3711, "days": [2], "price": "40 HP člun + ryby na písku", "age": "Přístup výhradně lodí", "desc": "3 km divokých písečných dun bez silnic (čerstvé ryby s nohama v písku v Rifugio Il Ghebo) a podvečerní Sacca degli Scardovari s rybářskými cavane a plameňáky.", "url": None},
            {"id": "vd-p-sangallo", "cat": "hrad", "local_tip": True, "name": "Místní tip: Eremo di San Gallo & Castel d'Altaguardia", "lat": 46.3789, "lon": 11.0619, "days": [7], "price": "Zdarma", "age": "Bez omezení (mimo davy)", "desc": "Poustevna ze 6. stol. vytesaná ve skále přímo nad Lago di Santa Giustina (jen pěšky sady) + zřícenina nejvyššího hradu Trentina nad Bresimem bez autobusů.", "url": None},
            {"id": "vd-p-tret", "cat": "priroda", "local_tip": True, "name": "Místní tip: Lago di Tret (San Felice) & Cascate di Valorz", "lat": 46.4692, "lon": 11.1586, "days": [8], "price": "Zdarma", "age": "Bez omezení", "desc": "Tiché lesní jezero v Alta Val di Non jako klidnější náhrada za Tovel a méně navštěvované vodopády Cascate di Valorz v údolí Val di Rabbi.", "url": None},
            {"id": "vd-p-paragliding", "cat": "adrenalin", "local_tip": True, "name": "Místní tip: Tandem paragliding Molveno / Paganella", "lat": 46.1436, "lon": 10.9669, "days": [9], "price": "~135–189 €/os.", "age": "OK 13–80 let (souhlas rodiče)", "desc": "Lety nad tyrkysovým Lago di Molveno a Brentskými Dolomity — přímo věková kategorie 13–80 let (Easy ~135–155 €, Thermal/video ~165–189 €).", "url": None},
            {"id": "vd-p-caneva", "cat": "adrenalin", "local_tip": True, "name": "Místní tip: Caneva Aquapark (Lazise, Garda — Stukas Boom)", "lat": 45.4811, "lon": 10.7272, "days": [4], "price": "Dle sezónního ceníku", "age": "Top aquapark pro 13–14leté", "desc": "Absolutní jednička pro teenagery v celé oblasti: pirátský areál s propadlištěm Stukas Boom, Twin Peaks, Black Hole 2 a Crazy River (ideálně při přejezdu nebo z Ledra).", "url": None},
        ],
        "days": [
            {"day": 1, "date": "Ne 18. 7.", "title": "Příjezd do Delty del Po & Rosolina Mare", "plan": "Cesta přes Brenner a Veronu (~8–8,5 h), ubytování v klidu přírodního parku se snídaní a podvečerní koupání v Rosolina Mare.", "route": [PRAGUE, (45.0044, 12.2122), (45.1072, 12.3275)], "poi_ids": ["vd-p-rosolina"]},
            {"day": 2, "date": "Po 19. 7.", "title": "2× člun 40 HP: Scanno Cavallari & Castello di Mesola", "plan": "Nejlevnější 40 HP plavba v Itálii (Porto Levante → Isola dell'Amore, Scanno Cavallari, plameňáci) + odpolední renesanční hrad Mesola.", "route": [(45.0044, 12.2122), (45.0608, 12.3469), (44.9206, 12.2294), (45.0044, 12.2122)], "poi_ids": ["vd-p-boat", "vd-p-mesola"]},
            {"day": 3, "date": "Út 20. 7.", "title": "Chioggia („Malé Benátky“) & ostrov Pellestrina", "plan": "Dopoledne rybářské kanály Chioggie bez benátských davů, odpoledne koupání na klidné pláži ostrova Pellestrina.", "route": [(45.0044, 12.2122), (45.2206, 12.2794), (45.0044, 12.2122)], "poi_ids": ["vd-p-chioggia"]},
            {"day": 4, "date": "St 21. 7.", "title": "Přesun do Trentina: Beseno, Trento & Gallerie Piedicastello", "plan": "Cestou z delty do hor hrad Castel Beseno, v Trentu Castello del Buonconsiglio a muzejní tunely 2. sv. války Gallerie di Piedicastello. Check-in ve Val di Non (6 nocí).", "route": [(45.0044, 12.2122), (45.9325, 11.1114), (46.0714, 11.1269), (46.3653, 11.0339)], "poi_ids": ["vd-p-beseno", "vd-p-buonconsiglio"]},
            {"day": 5, "date": "Čt 22. 7.", "title": "Kajaky kaňonem Rio Novella & Canyon Rio Sass", "plan": "Unikátní pádlování hlubokou skalní rozsedlinou z Lago di Santa Giustina (60 € / 45 €, od 5 let) + odpolední soutěska po lávkách Rio Sass.", "route": [(46.3653, 11.0339), (46.3731, 11.0642), (46.4378, 11.1367), (46.3653, 11.0339)], "poi_ids": ["vd-p-novella", "vd-p-riosass"]},
            {"day": 6, "date": "Pá 23. 7.", "title": "Canyoning Rio Nero (Val di Ledro) & Forte Garda", "plan": "Canyoning Rio Nero (standardní trasa 8–12+, ~75–90 €/os.) + koupání v Lago di Ledro + pevnost Forte Garda a válečné kryty Monte Brione (1943–45).", "route": [(46.3653, 11.0339), (45.8819, 10.7514), (45.8806, 10.8622), (46.3653, 11.0339)], "poi_ids": ["vd-p-ledro", "vd-p-fortegarda"]},
            {"day": 7, "date": "So 24. 7.", "title": "Castel Thun & skalní poustevna San Romedio", "plan": "Pohádkový renesanční hrad Castel Thun + pěší skalní cesta k poustevně San Romedio.", "route": [(46.3653, 11.0339), (46.2669, 11.0933), (46.3669, 11.1097), (46.3653, 11.0339)], "poi_ids": ["vd-p-thun", "vd-p-romedio"]},
            {"day": 8, "date": "Ne 25. 7.", "title": "Lago di Tovel (Brentské Dolomity)", "plan": "Chladný horský den u tyrkysového Lago di Tovel v srdci NP Adamello-Brenta (1 178 m n. m.).", "route": [(46.3653, 11.0339), (46.2611, 10.9489), (46.3653, 11.0339)], "poi_ids": ["vd-p-tovel"]},
            {"day": 9, "date": "Po 26. 7.", "title": "Lago di Molveno & Castel Stenico", "plan": "Odpočinkovější závěr pod stěnami Brenty: koupání u Lago di Molveno a návštěva hradu Stenico.", "route": [(46.3653, 11.0339), (46.1389, 10.9628), (46.3653, 11.0339)], "poi_ids": ["vd-p-molveno"]},
            {"day": 10, "date": "Út 27. 7.", "title": "Návrat do Prahy (~6,5–7 h)", "plan": "Rychlý dálniční návrat z Val di Non přes Brenner → Innsbruck → Mnichov → Plzeň.", "route": [(46.3653, 11.0339), PRAGUE], "poi_ids": []},
        ],
        "budget": [
            ("Ubytování (9 nocí)", "36 000 – 46 000 Kč", "18 000 – 23 000 Kč", "3 noci Delta del Po se snídaní (15–19 tis.) + 6 nocí Val di Non / Ledro (21–27 tis.)"),
            ("Aktivity & vstupy", "—", "14 000 – 19 000 Kč", "2×40 HP delta (~4–5,2 tis.) + kajaky Novella (~5,25 tis.) + canyoning Rio Nero (~7,5–9 tis.) + hrady/Rio Sass"),
            ("Doprava (1 auto)", "—", "10 500 – 13 000 Kč", "Cca 1 850–2 050 km vč. výletů, AT známka, Brenner mýto, IT dálnice"),
            ("Jídlo & pití", "—", "14 000 – 18 000 Kč", "3× domácí snídaně v ceně + 6 dní vlastní vaření + pár restaurací"),
            ("Celkem orientačně", "—", "56 500 – 73 000 Kč", "Největší cenová rezerva na ubytování + unikátní kajaky uvnitř skalního kaňonu"),
        ],
        "checklist": [
            "Leden–únor 2027: poptat napřímo agriturisma v deltě (Ne 18. 7. – St 21. 7.) a Ciasa Erica / Chalet La Nos / maso u Fondo (St 21. 7. – Út 27. 7.).",
            "Březen–květen 2027: rezervovat kajaky v kaňonu Rio Novella (parcofluvialenovella.it), canyoning Rio Nero (pozor: objednat standardní verzi 8–12+, ne „advanced 16+“!) a 40 HP čluny v Porto Levante.",
            "Ověřit letní rezervaci parkování u Lago di Tovel a případně zastávku v Museo Storico Italiano della Guerra (Rovereto).",
            "Červen 2027: dálniční známka AT, brennerské mýto a offline mapy. Stačí občanské průkazy, platí běžný EU roaming.",
        ],
    },
]


# ---------------------------------------------------------------------------
# DATA: Samostatná mapa ubytování ve slovinských horách (18.–23. 7. 2027, 7 os.)
# ---------------------------------------------------------------------------

SI_CHECKIN = "2027-07-18"
SI_CHECKOUT = "2027-07-23"
SI_EUR_CZK = 25

SI_MOUNTAIN_ZONES = [
    {
        "id": "sava",
        "name": "Horní Sáva",
        "full_name": "Horní Sáva (Kranjska Gora, Gozd Martuljek, Podkoren, Dovje, Mojstrana, Jesenice)",
        "emoji": "🏔️",
        "color": "#0b6e4f",
        "region_q": "Kranjska Gora, Mojstrana, Jesenice, Slovenia",
        "region_slug": "Kranjska-Gora--Slovenia",
        "desc": "Severní část mapy přímo pod stěnami Julských Alp a Karavanek — nejrychlejší příjezd z Prahy i do Itálie (Fusine, Opera 4) a Triglavského NP (Vrata, Peričnik).",
    },
    {
        "id": "bohinj",
        "name": "Bohinj a okolí",
        "full_name": "Bohinj a okolí (Stara Fužina, Ribčev Laz, Bohinjska Bistrica, Studor, Nomenj, Pokljuka)",
        "emoji": "🏞️",
        "color": "#0284c7",
        "region_q": "Bohinj, Bohinjska Bistrica, Stara Fuzina, Slovenia",
        "region_slug": "Bohinj--Slovenia",
        "desc": "Jihovýchodní část mapy kolem Bohinjského jezera, Pokljuky a soutěsky Mostnica — blízko canyoningu Grmečica i Bohinjské Bistrice.",
    },
    {
        "id": "soca",
        "name": "Údolí Soči / Posočje",
        "full_name": "Údolí Soči / Posočje (Srpenica, Kobarid, Drežniške Ravne, Tolmin, Most na Soči, Podbrdo)",
        "emoji": "🌊",
        "color": "#7c3aed",
        "region_q": "Bovec, Kobarid, Tolmin, Slovenia",
        "region_slug": "Bovec--Slovenia",
        "desc": "Západní a jižní část mapy podél smaragdové řeky Soči a Idrijce — ideální na rafting, kajaky, canyoning (Sušec, Kozjak) i horské túry nad Kobaridem.",
    },
]

SI_MOUNTAIN_ACCOMMODATIONS = [
    # ==================== HORNÍ SÁVA (12) ====================
    {
        "id": "si-sava-01", "subregion": "sava", "name": "Kiara Apartments & Rooms",
        "place": "Jesenice (Pionirska ulica 7)", "lat": 46.42544, "lon": 14.08510,
        "status": "available", "price_eur": 1255,
        "price_note": "Booking 1 255 € vč. daní (bezplatné storno do 13. 7. 2027); Airbnb 1 388 €",
        "unit_type": "house", "rooms": 1, "bedrooms": 3, "bathrooms": 2, "sofa_beds": 0,
        "beds": "Lož. 1: 3× jednolůžko · Lož. 2: 2× jednolůžko · Lož. 3: 2× jednolůžko (7 plnohodnotných postelí, 0 gaučů)",
        "kitchen": "Varná deska, trouba, lednice, myčka, mikrovlnka, konvice, toustovač, nádobí",
        "rating": 8.8, "rating_text": "8,8/10 (66 hodn., Booking)",
        "desc": "Prostorný 95 m² 3ložnicový apartmán se 2 koupelnami a 7 samostatnými pevnými postelemi — nejlevnější živě volný objekt v celé Horní Sávě.",
        "tip": "Booking (1 255 €) vychází o 133 € levněji než Airbnb (1 388 €) a má bezplatné storno.",
        "source_note": "Ověřeno živě na Booking.com pro 18.–23. 7. 2027 (30. 12. 2026).",
        "booking_q": "Kiara Apartments Rooms Jesenice",
        "booking_direct": "https://www.booking.com/hotel/si/kiara-1.en-gb.html",
        "airbnb_url": "https://www.airbnb.cz/rooms/1462898827471988782",
        "url": None, "url_label": None,
        "photo_url": "https://cf.bstatic.com/xdata/images/hotel/max1024x768/474758152.jpg?k=9c0ca088a04df08765108e1353ecc8f387ac28b9e0dedd48dd294c35cfcae338&o=",
    },
    {
        "id": "si-sava-02", "subregion": "sava", "name": "Guesthouse Veranda",
        "place": "Dovje / Mojstrana (Dovje 127c)", "lat": 46.46738, "lon": 13.92938,
        "status": "available", "price_eur": 1450,
        "price_note": "Booking 1 450 € vč. daní (2ložnicový apt. 1 013 € Saver + 2L pokoj 437 €; s balkonem 1 556 €)",
        "unit_type": "two_units", "rooms": 2, "bedrooms": 3, "bathrooms": 2, "sofa_beds": 0,
        "beds": "Apt. 70 m²: Lož. 1 manželská + Lož. 2 dvě patrové postele (4 místa) · 2L pokoj 18 m²: manželská (8 pevných míst, 0 gaučů)",
        "kitchen": "Sklokeramická deska, trouba, myčka, lednice, mikrovlnka, kávovar, nádobí (v apartmánu)",
        "rating": 8.8, "rating_text": "8,8/10 (506 hodn., Booking)",
        "desc": "Oblíbený penzion přímo pod Triglavem v Dovje u Mojstrany — kombinace velkého rodinného apartmánu a druhého pokoje se 2 koupelnami.",
        "tip": "Vhodné pro skupiny, které chtějí být hned u vjezdu do doliny Vrata (Peričnik).",
        "source_note": "Ověřeno živě na Booking.com pro 18.–23. 7. 2027 (30. 12. 2026).",
        "booking_q": "Guesthouse Veranda Dovje Mojstrana",
        "booking_direct": "https://www.booking.com/hotel/si/pension-villa-roza.en-gb.html",
        "airbnb_url": None, "url": None, "url_label": None,
        "photo_url": "https://cf.bstatic.com/xdata/images/hotel/max1024x768/148662065.jpg?k=4aed726769475c007a70230042998139b6e78fc6c3f3868d9c67f775abfd707d&o=",
    },
    {
        "id": "si-sava-03", "subregion": "sava", "name": "Apartmaji Bor (Apartma Bor III)",
        "place": "Kranjska Gora (Borovška cesta 33)", "lat": 46.48549, "lon": 13.79152,
        "status": "pending_2027", "price_eur": 1025,
        "price_note": "Ofic. ceník červenec/srpen: 170 €/noc (4–6 os.) + 12–20 € 7. os. = 910–950 € + ~75 € taxa (úklid v ceně)",
        "unit_type": "house", "rooms": 1, "bedrooms": 3, "bathrooms": 2, "sofa_beds": 0,
        "beds": "Lož. 1: manželská · Lož. 2: 2× jednolůžko · Lož. 3: manželská + přistýlka (7 pevných postelí, gauč nevyužit)",
        "kitchen": "Indukční deska, trouba, lednice s mrazákem, myčka, nádobí, kávovar na vyžádání",
        "rating": None, "rating_text": "Bez Booking skóre (přímý web)",
        "desc": "Podkrovní 72 m² apartmán se 3 ložnicemi, 2 koupelnami, balkonem a terasou přímo v Kranjské Goře — suverénně nejlepší cena v celé Horní Sávě.",
        "tip": "Rezervace napřímo přes apartma-bor.si; ověřit přesný příplatek za 7. osobu (12–20 €/noc) a termín 18.–23. 7. 2027.",
        "source_note": "Oficiální ceník Poletje (červenec–srpen) na apartma-bor.si/cenik/ (30. 12. 2026); poptat napřímo.",
        "booking_q": "Apartmaji Bor Kranjska Gora",
        "booking_direct": None, "airbnb_url": None,
        "url": "https://www.apartma-bor.si/apartma-bor-3/", "url_label": "apartma-bor.si",
        "photo_url": None,
    },
    {
        "id": "si-sava-04", "subregion": "sava", "name": "Apartmaji Mak",
        "place": "Jesenice (C. bratov Stražišarjev 38b)", "lat": 46.43142, "lon": 14.07405,
        "status": "pending_2027", "price_eur": 988,
        "price_note": "Booking 06/2027: 988 € (68 m² studio pro 5 os. 613 € + 33 m² studio pro 2 os. 375 €); 07–08/2027 neotevřen",
        "unit_type": "two_units", "rooms": 2, "bedrooms": 2, "bathrooms": 2, "sofa_beds": 1,
        "beds": "Jedn. 1 (68 m²): manželská + 2× jednolůžko + 1 gauč (dítě) · Jedn. 2 (33 m²): 2× jednolůžko (6 pevných + 1 gauč)",
        "kitchen": "2 soukromé kuchyně: varná deska, lednice, rychlovarná konvice, nádobí",
        "rating": 9.5, "rating_text": "9,5/10 (83 hodn., Booking)",
        "desc": "Výborně hodnocené 2 samostatné apartmány se 2 koupelnami a 2 kuchyněmi v Jesenicích — velmi nízká cena s velkou rezervou i pro případné letní navýšení.",
        "tip": "Booking má 6měsíční okno (07–08/2027 ještě neotevřen). Hlídat uvolnění července ~koncem ledna 2027.",
        "source_note": "Booking.com: 07–08/2027 uzavřeno; cena 988 € ověřena na 20.–25. 6. 2027 (30. 12. 2026).",
        "booking_q": "Apartmaji Mak Jesenice",
        "booking_direct": "https://www.booking.com/hotel/si/apartmaji-mak.en-gb.html",
        "airbnb_url": None, "url": None, "url_label": None,
        "photo_url": "https://cf.bstatic.com/xdata/images/hotel/max1024x768/306517738.jpg?k=9f7ed46f1ac3d811d96f51ed184417d45f248a8b4aad8052d1dad79431d367a7&o=",
    },
    {
        "id": "si-sava-05", "subregion": "sava", "name": "Apartments Slavec",
        "place": "Kranjska Gora (Borovška cesta 66)", "lat": 46.48518, "lon": 13.78649,
        "status": "pending_2027", "price_eur": 1329,
        "price_note": "Booking 06/2027: 1 329 € (1BR apt. 727 € + Deluxe studio 602 €); 07–08/2027 neotevřen",
        "unit_type": "two_units", "rooms": 2, "bedrooms": 2, "bathrooms": 2, "sofa_beds": 1,
        "beds": "1BR apt. (40 m²): manželská + palanda · Deluxe studio (33 m²): manželská + 1 gauč (dítě) (6 pevných + 1 gauč)",
        "kitchen": "2 kuchyně: varná deska, trouba, myčka, lednice, toustovač, konvice, nádobí",
        "rating": 9.4, "rating_text": "9,4/10 (202 hodn., Booking)",
        "desc": "Vysoce hodnocené apartmány s parkováním zdarma přímo v Kranjské Goře, 2 plně vybavené kuchyně včetně myčky a trouby.",
        "tip": "Booking otevírá léto s odstupem (~6 měsíců); cena v červenci může mírně stoupnout nad červnových 1 329 €.",
        "source_note": "Booking.com: 07–08/2027 uzavřeno; cena 1 329 € ověřena na 20.–25. 6. 2027 (30. 12. 2026).",
        "booking_q": "Apartments Slavec Kranjska Gora",
        "booking_direct": "https://www.booking.com/hotel/si/apartments-slavec.en-gb.html",
        "airbnb_url": None, "url": None, "url_label": None,
        "photo_url": "https://cf.bstatic.com/xdata/images/hotel/max1024x768/559111482.jpg?k=69e5d75d91c09daafccbd4ebbbc4e37b819ff12b19a40412a0e7b8269d00742e&o=",
    },
    {
        "id": "si-sava-06", "subregion": "sava", "name": "Apartments Marica",
        "place": "Podkoren / Kranjska Gora (Podkoren 78c)", "lat": 46.49281, "lon": 13.75514,
        "status": "pending_2027", "price_eur": 1351,
        "price_note": "Booking 06/2027: 1 351 € (2BR apt. 867 € + 1BR apt. 484 €, flex); 07–08/2027 neotevřen",
        "unit_type": "two_units", "rooms": 2, "bedrooms": 3, "bathrooms": 2, "sofa_beds": 1,
        "beds": "2BR apt. (70 m²): 2× velká manželská · 1BR apt. (40 m²): 1× velká manželská + 1 gauč (dítě) (6 pevných + 1 gauč)",
        "kitchen": "2 soukromé kuchyně: varná deska, trouba, lednice, mikrovlnka, konvice, nádobí",
        "rating": 9.6, "rating_text": "9,6/10 (109 hodn., Booking)",
        "desc": "Špičkově hodnocené apartmány v malebné vesnici Podkoren hned u hranic do Itálie (Laghi di Fusine) i Planice a Zelenci.",
        "tip": "Kvůli ~180dennímu limitu Bookingu pohlídat otevření července 2027 kolem 19. ledna 2027.",
        "source_note": "Booking.com: 07–08/2027 uzavřeno; cena 1 351 € ověřena na 14.–19. 6. 2027 (30. 12. 2026).",
        "booking_q": "Apartments Marica Podkoren Kranjska Gora",
        "booking_direct": "https://www.booking.com/hotel/si/apartmaji-marica.en-gb.html",
        "airbnb_url": None, "url": None, "url_label": None,
        "photo_url": "https://cf.bstatic.com/xdata/images/hotel/max1024x768/375221824.jpg?k=86bb6d9ce0bdfa72765830a253bbf1e67469c9a1b264866ac9fe556dc6a2700b&o=",
    },
    {
        "id": "si-sava-07", "subregion": "sava", "name": "Apartmaji Misotič (Apt. 2 + Apt. 4)",
        "place": "Gozd Martuljek (Zgornje Rute 69)", "lat": 46.48407, "lon": 13.83004,
        "status": "pending_2027", "price_eur": 1390,
        "price_note": "Ofic. ceník 07–08/2026: Apt. 2 (140 €/noc × 5) + Apt. 4 (120 €/noc × 5) + úklid 90 € = 1 390 € (+ taxa)",
        "unit_type": "two_units", "rooms": 2, "bedrooms": 3, "bathrooms": 2, "sofa_beds": 0,
        "beds": "Apt. 2: manželská + 2× jednolůžko · Apt. 4: manželská + jednolůžko (7 pevných postelí, gauče nevyužity)",
        "kitchen": "2 soukromé kuchyně: sporák, mikrovlnka, lednice, konvice, nádobí",
        "rating": None, "rating_text": "Bez Booking skóre (přímý web)",
        "desc": "Klidná rodinná poloha na stráni nad Gozd Martuljkem s výhledem na štíty Martuljek — 2 samostatné apartmány se 7 pevnými postelemi.",
        "tip": "Ceník 2027 ještě není zveřejněný; poptat napřímo přes apartmaji-misotic.si a ověřit konečnou cenu s turistickou taxou.",
        "source_note": "Oficiální ceník červenec–srpen 2026 na apartmaji-misotic.si (30. 12. 2026).",
        "booking_q": "Apartmaji Misotic Gozd Martuljek",
        "booking_direct": None, "airbnb_url": None,
        "url": "https://www.apartmaji-misotic.si/", "url_label": "apartmaji-misotic.si",
        "photo_url": None,
    },
    {
        "id": "si-sava-08", "subregion": "sava", "name": "Martinov dom",
        "place": "Kranjska Gora (Naselje Ivana Krivca 1)", "lat": 46.47578, "lon": 13.78213,
        "status": "pending_2027", "price_eur": 1430,
        "price_note": "Booking 06/2027: 1 430 € semi-flex (1 300 € Genius) / 1 576 € flex za 2× 2BR apt.; 07–08/2027 neotevřen",
        "unit_type": "two_units", "rooms": 2, "bedrooms": 4, "bathrooms": 2, "sofa_beds": 0,
        "beds": "2BR apt. #1 (40 m²): manželská + 2× jednolůžko · 2BR apt. #2 (40 m²): manželská + 2× jednolůžko (8 pevných postelí, 0 gaučů)",
        "kitchen": "2 soukromé kuchyně: varná deska, trouba, lednice, kávovar, konvice, nádobí",
        "rating": 9.3, "rating_text": "9,3/10 (229 hodn., Booking)",
        "desc": "Výborně situovaný dům cestou k jezeru Jasna — 4 samostatné ložnice, 2 koupelny a 8 plnohodnotných postelí bez jediného gauče.",
        "tip": "Booking otevírá léto s ~6měsíčním předstihem; s Genius účtem ještě větší rezerva pod 40 tis. Kč.",
        "source_note": "Booking.com: 07–08/2027 uzavřeno; cena 1 430 € ověřena na 20.–25. 6. 2027 (30. 12. 2026).",
        "booking_q": "Martinov dom Kranjska Gora",
        "booking_direct": "https://www.booking.com/hotel/si/martinov-dom.en-gb.html",
        "airbnb_url": None, "url": None, "url_label": None,
        "photo_url": "https://cf.bstatic.com/xdata/images/hotel/max1024x768/289624740.jpg?k=09be031ce3dbd74d55e68bf84f3e3ee6dce5528f164c984f6148da2c6230c2a5&o=",
    },
    {
        "id": "si-sava-09", "subregion": "sava", "name": "Apartmaji Biseri",
        "place": "Podkoren / Kranjska Gora (Podkoren 74)", "lat": 46.49376, "lon": 13.75480,
        "status": "pending_2027", "price_eur": 1454,
        "price_note": "Booking 06/2027: 1 454 € flex (2× 2BR apt. s bezplatným stornem); 07–08/2027 neotevřen",
        "unit_type": "two_units", "rooms": 2, "bedrooms": 4, "bathrooms": 2, "sofa_beds": 0,
        "beds": "2BR apt. (48 m²): manželská + 2× jednolůžko · 2BR s terasou (45 m²): manželská + 2× jednolůžko (8 pevných, 0 gaučů)",
        "kitchen": "2 kuchyně: trouba, varná deska, lednice, mikrovlnka, nádobí",
        "rating": 9.7, "rating_text": "9,7/10 (70 hodn., Booking)",
        "desc": "Nejlépe hodnocený objekt v Horní Sávě (9,7/10) — 4 ložnice, 2 koupelny, 8 pevných lůžek a klidná vesnice Podkoren.",
        "tip": "Kvůli 6měsíčnímu oknu Bookingu hlídat otevření termínu 18.–23. 7. 2027 během ledna 2027.",
        "source_note": "Booking.com: 07–08/2027 uzavřeno; cena 1 454 € ověřena na 20.–25. 6. 2027 (30. 12. 2026).",
        "booking_q": "Apartmaji Biseri Podkoren",
        "booking_direct": "https://www.booking.com/hotel/si/apartmaji-biseri.en-gb.html",
        "airbnb_url": None, "url": None, "url_label": None,
        "photo_url": "https://cf.bstatic.com/xdata/images/hotel/max1024x768/412536993.jpg?k=829d97d4339a21443ed457513408fa9fd082632164baed2b17d7e14a03987a3d&o=",
    },
    {
        "id": "si-sava-10", "subregion": "sava", "name": "Apartments Belopeški Dvori",
        "place": "Podkoren / Kranjska Gora (Podkoren 20)", "lat": 46.49391, "lon": 13.75657,
        "status": "pending_2027", "price_eur": 1494,
        "price_note": "Booking 06/2027: 1 494 € semi-flex (1 354 € Genius) / 1 599 € flex za 4BR duplex; 07–08/2027 neotevřen",
        "unit_type": "house", "rooms": 1, "bedrooms": 4, "bathrooms": 2, "sofa_beds": 0,
        "beds": "4BR mezonet (80 m²): 2× velká manželská + 2× jednolůžko + 4× jednolůžko (10 pevných míst, 0 gaučů)",
        "kitchen": "Soukromá kuchyň / kuchyňský kout: varná deska, lednice, jídelní kout, nádobí",
        "rating": 8.9, "rating_text": "8,9/10 (919 hodn., Booking)",
        "desc": "Velký 4ložnicový duplex až pro 10 osob se 2 koupelnami a téměř tisícovkou recenzí. Alternativně i jako 2 apartmány (1 508 € semi-flex).",
        "tip": "Otevírá do 21. 6. 2027 (~180 dnů dopředu) — lze poptat i napřímo přes belopeski-dvori.si.",
        "source_note": "Booking.com (07–08/2027 uzavřeno; cena z 14.–19. 6. 2027) a belopeski-dvori.si (30. 12. 2026).",
        "booking_q": "Apartments Belopeski Dvori Podkoren",
        "booking_direct": "https://www.booking.com/hotel/si/apartmaji-belopeski-dvori.en-gb.html",
        "airbnb_url": None,
        "url": "https://belopeski-dvori.si/home/", "url_label": "belopeski-dvori.si",
        "photo_url": "https://cf.bstatic.com/xdata/images/hotel/max1024x768/851354912.jpg?k=238f10c9cae9c4b244bf684895e31a34b0fb5ac32f25b7b430b4123a022e84e3&o=",
    },
    {
        "id": "si-sava-11", "subregion": "sava", "name": "Apartments Kamne (2× dřevěný apartmánový dům)",
        "place": "Dovje / Mojstrana (Dovje 9)", "lat": 46.46399, "lon": 13.95839,
        "status": "pending_2027", "price_eur": 1500,
        "price_note": "Ofic. ceník 07–08: dům 4–5 os. (160 €/noc) + dům 2–3 os. (120 €/noc) + úklid 100 € = 1 500 € (+ taxa)",
        "unit_type": "two_units", "rooms": 2, "bedrooms": 4, "bathrooms": 2, "sofa_beds": 0,
        "beds": "2 dvoupodlažní dřevěné domy (v každém nahoře 2 ložnice: manželská + jednolůžko & 2× jednolůžko = 10 pevných míst)",
        "kitchen": "2 kuchyně: elektrický sporák, lednice, dřez, nádobí, jídelní kout",
        "rating": None, "rating_text": "Bez Booking skóre (přímý web)",
        "desc": "Dva dvoupodlažní dřevěné apartmánové domy s vlastní koupelnou a kuchyní v klidné části Dovje s výhledem na Triglav.",
        "tip": "POZOR při poptávce: výslovně žádat 2 dvoupodlažní APARTMÁNOVÉ DOMKY s vlastní koupelnou (NE levnější kempové bungalovy bez tekoucí vody!).",
        "source_note": "Oficiální letní ceník na campingkamne.com + dispozice na mojstrana.com (30. 12. 2026); Phobs 07/2027 neotevřen.",
        "booking_q": "Camping Kamne Apartments Dovje Mojstrana",
        "booking_direct": None, "airbnb_url": None,
        "url": "https://www.campingkamne.com/index.php/en/", "url_label": "campingkamne.com",
        "photo_url": "https://www.campingkamne.com/images/galerija/apartmaji/app1.jpg",
    },
    {
        "id": "si-sava-12", "subregion": "sava", "name": "Mountain View House – Panoramic!",
        "place": "Gozd Martuljek (Kurirska pot 19)", "lat": 46.48304, "lon": 13.85657,
        "status": "pending_2027", "price_eur": 1580,
        "price_note": "Booking 06/2027: 1 580 € flex vč. daní (na vyžádání); 07–08/2027 neotevřen",
        "unit_type": "house", "rooms": 1, "bedrooms": 3, "bathrooms": 3, "sofa_beds": 1,
        "beds": "Lož. 1: extra velká manželská · Lož. 2: manželská + 1 gauč (dítě) · Lož. 3: 2× jednolůžko (6 pevných + 1 gauč)",
        "kitchen": "Kuchyň: trouba, myčka, lednice, mikrovlnka, kávovar, konvice, toustovač, gril",
        "rating": 9.5, "rating_text": "9,5/10 (2 hodn., Booking)",
        "desc": "Samostatný dům v Gozd Martuljku se 3 ložnicemi a rovnou 3 koupelnami plus grilem a myčkou — těsně pod stropem 1 600 €.",
        "tip": "Těsná rezerva k limitu (1 580 € v červnu); hlídat uvolnění července 2027 na Bookingu.",
        "source_note": "Booking.com: 07–08/2027 uzavřeno; cena 1 580 € ověřena na 20.–25. 6. 2027 (30. 12. 2026).",
        "booking_q": "Mountain View House Panoramic Gozd Martuljek",
        "booking_direct": "https://www.booking.com/hotel/si/mountain-view-house-panoramic.en-gb.html",
        "airbnb_url": None, "url": None, "url_label": None,
        "photo_url": "https://cf.bstatic.com/xdata/images/hotel/max1024x768/825952458.jpg?k=a38f7ef52dd71b25f2691afbd9a3aef09d1e431699ba174fdd63771fa6704495&o=",
    },

    # ==================== BOHINJ A OKOLÍ (10) ====================
    {
        "id": "si-bohinj-01", "subregion": "bohinj", "name": "Apartmaji Rupnik (Apartment c)",
        "place": "Nomenj / Bohinjska Bistrica (Nomenj 9)", "lat": 46.29229, "lon": 14.00314,
        "status": "available", "price_eur": 1550,
        "price_note": "Přímý Bentral 1 550 € (1 462,50 € + taxa); Booking 1 477 € Genius / 1 631 € běžně",
        "unit_type": "house", "rooms": 1, "bedrooms": 3, "bathrooms": 2, "sofa_beds": 1,
        "beds": "Lož. 1: extra velká manželská + 1 gauč (dítě) · Lož. 2: 2× jednolůžko · Lož. 3: 2× jednolůžko (6 pevných + 1 gauč)",
        "kitchen": "Lednice, myčka, kávovar, nádobí, venkovní gril plancha",
        "rating": 9.6, "rating_text": "9,6/10 (136 hodn., Booking) · 5,0/5 Airbnb",
        "desc": "80 m² tříložnicový apartmán s 11 m² balkonem a 2 koupelnami v Nomenji — kousek od Bohinjského jezera i canyoningu Grmečica.",
        "tip": "Rezervovat napřímo přes apartmajirupnik.com (1 550 € vč. taxy) nebo přes Booking Genius (1 477 €) — ušetříš oproti standardní ceně Bookingu (1 631 €).",
        "source_note": "Ověřeno živě 18.–23. 7. 2027 na Bentral widgetu (1 550 €) i Booking.com (30.–31. 12. 2026).",
        "booking_q": "Apartmaji Rupnik Nomenj Bohinj",
        "booking_direct": "https://www.booking.com/hotel/si/apartmaji-rupnik.html",
        "airbnb_url": "https://www.airbnb.com/rooms/1076602253281613367",
        "url": "https://www.apartmajirupnik.com/en/", "url_label": "apartmajirupnik.com",
        "photo_url": None,
    },
    {
        "id": "si-bohinj-02", "subregion": "bohinj", "name": "Apartments Bohinjskih 7 (Slap + Soteska)",
        "place": "Bohinjska Bistrica (Jelovška cesta 56)", "lat": 46.27046, "lon": 13.96384,
        "status": "available", "price_eur": 1595,
        "price_note": "Přímý web 1 595 € vč. úklidu (80 €) a taxy (75 €): Slap 895 € + Soteska 545 €",
        "unit_type": "two_units", "rooms": 2, "bedrooms": 2, "bathrooms": 2, "sofa_beds": 1,
        "beds": "Apt. Slap (52 m²): manželská + 2× jednolůžko + 1 kožený gauč (dítě) · Studio Soteska (31 m²): manželská (6 pevných + 1 gauč)",
        "kitchen": "2 soukromé kuchyně (jedna v každé jednotce), lednice, nádobí, klimatizace",
        "rating": 9.1, "rating_text": "9,1/10 (361 hodn., Booking)",
        "desc": "Živě volná kombinace 2 jednotek přímo v Bohinjské Bistrici s klimatizací a výborným zázemím pro výlety k jezeru i do hor.",
        "tip": "Těsně pod stropem 40 000 Kč — objednávat napřímo přes VikBooking na bohinjskih7.com.",
        "source_note": "Ověřeno živě 18.–23. 7. 2027 na bohinjskih7.com (VikBooking) + oficiální ceník 06.07.–24.07. (30.–31. 12. 2026).",
        "booking_q": "Apartments Bohinjskih 7 Bohinjska Bistrica",
        "booking_direct": "https://www.booking.com/hotel/si/apartments-bohinjskih.en-gb.html",
        "airbnb_url": None,
        "url": "https://www.bohinjskih7.com/en/", "url_label": "bohinjskih7.com",
        "photo_url": "https://www.bohinjskih7.com/components/com_vikbooking/resources/uploads/big_1slap.jpg",
    },
    {
        "id": "si-bohinj-03", "subregion": "bohinj", "name": "BOOA Rooms Irena (2BR apt. + 2L pokoj)",
        "place": "Ribčev Laz / Bohinj (Ribčev Laz 36)", "lat": 46.27464, "lon": 13.89169,
        "status": "available", "price_eur": 1500,
        "price_note": "Booking 1 500 € standard (1 450 € Genius) vč. daní: 2BR apt. 975 € + 2L pokoj s balkonem 525 €",
        "unit_type": "two_units", "rooms": 2, "bedrooms": 3, "bathrooms": 3, "sofa_beds": 1,
        "beds": "2BR apt. (54 m²): 2× XL manželská + 1 gauč (dítě) · 2L pokoj (19 m²): 1× XL manželská (6 pevných + 1 gauč)",
        "kitchen": "2BR apt.: soukromá kuchyň s myčkou a kávovarem · 2L pokoj: kuchyňský kout + sdílená kuchyň",
        "rating": 9.2, "rating_text": "9,2/10 (245 hodn., Booking)",
        "desc": "Výborná poloha přímo u Bohinjského jezera (Ribčev Laz) — 3 ložnice, 3 koupelny a živě volné za 1 500 €!",
        "tip": "POZOR při rezervaci: tabulka Bookingu u 2BR apt. zobrazuje ikonu pro 4 os., i když uvádí 2× XL manželskou + gauč — písemně potvrdit 5 hostů v apt.!",
        "source_note": "Ověřeno živě na Booking.com pro 18.–23. 7. 2027 (31. 12. 2026).",
        "booking_q": "BOOA Rooms Irena Ribcev Laz Bohinj",
        "booking_direct": "https://www.booking.com/hotel/si/booa-sobe-irena.en-gb.html",
        "airbnb_url": None, "url": None, "url_label": None,
        "photo_url": "https://cf.bstatic.com/xdata/images/hotel/max1024x768/782996957.jpg?k=6a013318e38186a01da8dca3778dc9c6b0ff19b0d0b8802546b910e19ac2b93d&o=",
    },
    {
        "id": "si-bohinj-04", "subregion": "bohinj", "name": "Čudoviti Bohinj – Apartma Fužina 1",
        "place": "Stara Fužina (Stara Fužina 190)", "lat": 46.28946, "lon": 13.89566,
        "status": "pending_2027", "price_eur": 1525,
        "price_note": "Ofic. ceník 10.07.–25.08.: 290 €/noc × 5 = 1 450 € + 75 € taxa = 1 525 € (úklid při ≥ 4 n. zdarma)",
        "unit_type": "house", "rooms": 1, "bedrooms": 3, "bathrooms": 2, "sofa_beds": 0,
        "beds": "Lož. 1: manželská (180×200) · Lož. 2: manželská + jednolůžko · Lož. 3: manželská + jednolůžko (8 pevných míst, 0 gaučů)",
        "kitchen": "Varná deska, trouba, digestoř, myčka, mikrovlnka, 2× lednice s mrazákem, kávovar, konvice, gril",
        "rating": 9.9, "rating_text": "4,99/5 (78 hodn., Airbnb)",
        "desc": "Špičkový 90 m² podkrovní apartmán přímo ve Stara Fužina kousek od jezera i soutěsky Mostnica — nadstandardně vybavená kuchyň i 2 lednice.",
        "tip": "Objednávka jen e-mailem napřímo (Airbnb 07/2027 zatím neotevřen). Poslat poptávku co nejdříve!",
        "source_note": "Oficiální ceník 2026 (10.07.–25.08.) na cudoviti-bohinj.si (30.–31. 12. 2026); přímá e-mail poptávka.",
        "booking_q": "Apartma Fuzina 1 Stara Fuzina Bohinj",
        "booking_direct": None,
        "airbnb_url": "https://www.airbnb.com/rooms/13306088",
        "url": "https://www.cudoviti-bohinj.si/apartmaji-bohinj/apartma-fuzina-1/", "url_label": "cudoviti-bohinj.si",
        "photo_url": "https://www.cudoviti-bohinj.si/wp-content/uploads/2025/01/20230311_111633-1024x768.jpg",
    },
    {
        "id": "si-bohinj-05", "subregion": "bohinj", "name": "Tourist Farm Gartner (Studor 1 + Studor 2)",
        "place": "Studor v Bohinju (Studor 3a)", "lat": 46.29411, "lon": 13.91364,
        "status": "pending_2027", "price_eur": 1110,
        "price_note": "Bentral kalkulace 18.–23. 7. 2027: 485 € (3+0) + 550 € (3+1) + 75 € taxa = 1 110 € (07/2027 neotevřen)",
        "unit_type": "two_units", "rooms": 2, "bedrooms": 2, "bathrooms": 2, "sofa_beds": 1,
        "beds": "Studor 1 (3+0): manželská + jednolůžko · Studor 2 (3+1): manželská + jednolůžko + 1 gauč (dítě) (6 pevných + 1 gauč)",
        "kitchen": "2 vybavené kuchyně: varná deska, trouba, lednice, konvice, nádobí",
        "rating": 9.5, "rating_text": "9,5/10 (43 hodn., Booking)",
        "desc": "Autentická turistická farma v malebném Studoru s výhledem na hory — bezkonkurenčně nejnižší cena v celém Bohinji (cca 27 750 Kč!).",
        "tip": "Bentral kalendář ukazuje pro červenec 2027 přesnou cenu 1 110 €, ale termíny jsou zatím zablokované — poptat napřímo přes bohinjgartner.com.",
        "source_note": "Bentral widget + bohinjgartner.com (30.–31. 12. 2026); 07/2027 zatím neotevřen.",
        "booking_q": "Turisticna kmetija Gartner Studor Bohinj",
        "booking_direct": "https://www.booking.com/hotel/si/turisticna-kmetija-gartner-3a.en-gb.html",
        "airbnb_url": None,
        "url": "https://bohinjgartner.com/en/apartments/", "url_label": "bohinjgartner.com",
        "photo_url": "https://cf.bstatic.com/xdata/images/hotel/max1024x768/77621978.jpg?k=2cb7779474f71783b6a0393c0ef9967e5f44ca06b61c3cbc14350e3dc77540ea&o=",
    },
    {
        "id": "si-bohinj-06", "subregion": "bohinj", "name": "Forest Apartments Pokljuka (2BR + 1BR)",
        "place": "Goreljek / Pokljuka (Goreljek 114)", "lat": 46.33693, "lon": 13.96722,
        "status": "pending_2027", "price_eur": 1333,
        "price_note": "Ofic. Bentral 01.07.–31.08.: 2BR 617,50 € + 1BR 570 € + úklid 70 € + taxa 75 € = 1 332,50 €",
        "unit_type": "two_units", "rooms": 2, "bedrooms": 3, "bathrooms": 2, "sofa_beds": 0,
        "beds": "2BR apt. (35 m²): manželská + 2× jednolůžko · 1BR apt. (30 m²): manželská + palanda (8 pevných míst, 0 gaučů)",
        "kitchen": "2 kuchyně: sporák, trouba, lednice, konvice, menší kávovar",
        "rating": 8.8, "rating_text": "8,8/10 (150 hodn., Booking)",
        "desc": "Vysoko v lesích náhorní plošiny Pokljuka (~1 270 m n. m.) — příjemně chladno i v červencových vedrech, 20 min k Bohinji i Bledu.",
        "tip": "Booking otevřen zatím jen do 1. 7. 2027; červenec–srpen podle Bentral ceníku vyjde velmi výhodně (~33 325 Kč).",
        "source_note": "Oficiální Bentral sezónní ceník 01/07–31/08 na forest-apartments-pokljuka.com (30.–31. 12. 2026).",
        "booking_q": "Forest Apartments Pokljuka Goreljek",
        "booking_direct": "https://www.booking.com/hotel/si/forest-apartments-pokljuka.en-gb.html",
        "airbnb_url": None,
        "url": "https://www.forest-apartments-pokljuka.com/accommodations.html", "url_label": "forest-apartments-pokljuka.com",
        "photo_url": "https://data.bentral.com/web/5f7a63304d415f4d/gallery/5f6a59774e775f4d/forest-apartments-pokljuka_property_9.jpg",
    },
    {
        "id": "si-bohinj-07", "subregion": "bohinj", "name": "Vila Vesna Pokljuka (2BR + 1BR Rabbit)",
        "place": "Goreljek / Pokljuka (Goreljek 100)", "lat": 46.33686, "lon": 13.96363,
        "status": "pending_2027", "price_eur": 1575,
        "price_note": "Booking 04.–09. 7. 2027: 1 575 € Saver (1 750 € Flex): 2BR 1 125 € + 1BR 450 € vč. daní",
        "unit_type": "two_units", "rooms": 2, "bedrooms": 3, "bathrooms": 2, "sofa_beds": 1,
        "beds": "2BR apt. (51 m²): XL manželská + 2× jednolůžko + 1 gauč (dítě) · 1BR Suite (34 m²): XL manželská (6 pevných + 1 gauč)",
        "kitchen": "2BR: myčka, lednice, kávovar · 1BR: sklokeramická deska, lednice/mrazák, toustovač, konvice, kávovar",
        "rating": 9.1, "rating_text": "9,1/10 (27 hodn., Booking)",
        "desc": "Moderní alpská vila uprostřed smrkových lesů Pokljuky — na 18.–23. 7. 2027 je 2BR apt. volný (1 125 €), 1BR je třeba poptat napřímo.",
        "tip": "Vybírat variantu Saver (1 575 €) přímo přes vila-vesna.si, aby zůstala pod limitem 1 600 €.",
        "source_note": "Booking.com: 4.–9. 7. 2027 (1 575 € Saver); na 18.–23. 7. volný jen 2BR apt., 1BR poptat napřímo (30.–31. 12. 2026).",
        "booking_q": "Vila Vesna Pokljuka Goreljek",
        "booking_direct": "https://www.booking.com/hotel/si/vila-vesna.en-gb.html",
        "airbnb_url": None,
        "url": "https://www.vila-vesna.si/", "url_label": "vila-vesna.si",
        "photo_url": "https://cf.bstatic.com/xdata/images/hotel/max1024x768/916530353.jpg?k=2bde3f0a0b48f1d460f0e199cda59ea079aac087f1ee47fbeacb0b4e51f7a2eb&o=",
    },
    {
        "id": "si-bohinj-08", "subregion": "bohinj", "name": "Apartmaji Colja (2BR + 1BR)",
        "place": "Bohinjska Bistrica (Zoisova ulica 23)", "lat": 46.26915, "lon": 13.94822,
        "status": "pending_2027", "price_eur": 1370,
        "price_note": "Booking léto 2027 (2 jednotky): 2BR 795 € (konec 07/2027) + 1BR 575 € (08/2027) ≈ 1 370 €",
        "unit_type": "two_units", "rooms": 2, "bedrooms": 3, "bathrooms": 2, "sofa_beds": 0,
        "beds": "2BR apt. (65 m²): manželská + jednolůžko & velká manželská · 1BR apt. (36 m²): velká manželská + jednolůžko (8 pevných, 0 gaučů)",
        "kitchen": "2 soukromé kuchyně, každá s myčkou, kávovarem a nádobím",
        "rating": 9.7, "rating_text": "9,7/10 (66 hodn., Booking)",
        "desc": "Nejlépe hodnocený objekt v Bohinji (9,7/10) — celkem 101 m², 3 ložnice, 2 koupelny, 2 myčky a 8 plnohodnotných postelí.",
        "tip": "Na 18.–23. 7. na Bookingu nedostupné; v přímé poptávce ověřit příplatek za vyšší počet osob (referenční ceny byly pro 2 os./jednotku).",
        "source_note": "Kombinace letních cen 2027 na Booking.com (31. 12. 2026) a tdbohinj.si; 18.–23. 7. poptat napřímo.",
        "booking_q": "Apartmaji Colja Bohinjska Bistrica",
        "booking_direct": "https://www.booking.com/hotel/si/apartmaji-ivanka-colja.en-gb.html",
        "airbnb_url": None,
        "url": "https://tdbohinj.si/td-accomodation/apartmaji-colja/", "url_label": "tdbohinj.si",
        "photo_url": None,
    },
    {
        "id": "si-bohinj-09", "subregion": "bohinj", "name": "Farmhouse Soklič (2BR + 1BR)",
        "place": "Polje / Bohinjska Bistrica (Polje 13)", "lat": 46.26739, "lon": 13.91057,
        "status": "pending_2027", "price_eur": 1440,
        "price_note": "Odhad 5n z Booking 2027: ~1 200–1 440 € (Booking vyžaduje 7+ nocí na 18.–23. 7.)",
        "unit_type": "two_units", "rooms": 2, "bedrooms": 3, "bathrooms": 2, "sofa_beds": 0,
        "beds": "2BR apt. (50 m²): manželská + 2× jednolůžko · 1BR apt. (50 m²): manželská + jednolůžko (7 pevných, 0 gaučů)",
        "kitchen": "2 soukromé kuchyně: myčka, mikrovlnka, varná deska, lednice, toustovač, konvice, nádobí",
        "rating": 9.6, "rating_text": "9,6/10 (268 hodn., Booking)",
        "desc": "Stylová tradiční farma u řeky Sávy Bohinjky s hodnocením 9,6/10, 2 velkými apartmány (50+50 m²) a 7 pevnými postelemi.",
        "tip": "Booking pro 18.–23. 7. vyžaduje min. 7 nocí — zkusit přímou poptávku na 5 nocí přes rezervační systém FidelityHotel.",
        "source_note": "Booking.com: min. 7 nocí v 07/2027; přepočet 5 nocí z 06/2027 2BR (755 €) a 07/2027 1BR (31. 12. 2026).",
        "booking_q": "Farmhouse Soklic Polje Bohinj",
        "booking_direct": "https://www.booking.com/hotel/si/farmhouse-soklic.en-gb.html",
        "airbnb_url": None,
        "url": "https://www.fidelityhotel.net/book/start/eng?hotel=3723&portal=103", "url_label": "Přímá rezervace",
        "photo_url": None,
    },
    {
        "id": "si-bohinj-10", "subregion": "bohinj", "name": "Apartmaji Štros (Slavko + Stane)",
        "place": "Stara Fužina (Stara Fužina 169)", "lat": 46.28793, "lon": 13.89366,
        "status": "pending_2027", "price_eur": 1500,
        "price_note": "Ofic. ceník 01.07.–31.08.: Slavko 142 €/noc + Stane 146 €/noc = 1 440 € + 60 € taxa",
        "unit_type": "two_units", "rooms": 2, "bedrooms": 4, "bathrooms": 2, "sofa_beds": 1,
        "beds": "Slavko (95 m², 3–4 lož.): manželská + 2× jednolůžko (0 gaučů) · Stane (1 lož., až 4 os.) — ověřit přesné postele ve Stane!",
        "kitchen": "2 soukromé kuchyně (Slavko: varná deska, trouba, lednice, kávovar, konvice; Stane: kuchyň s jídelnou)",
        "rating": 8.9, "rating_text": "8,9/10 (55 hodn., Booking Slavko)",
        "desc": "Příjemný rodinný dům přímo v centru Stara Fužina pár minut pěšky od jezera Bohinj (varianta Slavko + Klara už je 1 605 €).",
        "tip": "Objednávka pouze napřímo — v e-mailu si ověřit, že v apartmánu Stane jsou pevné postele (max 1 gauč pro dítě).",
        "source_note": "Oficiální ceník 01.07.–31.08. na apartmaji-stros-bohinj.com/cenik.php (30.–31. 12. 2026).",
        "booking_q": "Apartment Slavko Stara Fuzina Bohinj",
        "booking_direct": "https://www.booking.com/hotel/si/apartment-slavko.en-gb.html",
        "airbnb_url": None,
        "url": "https://apartmaji-stros-bohinj.com/cenik.php", "url_label": "apartmaji-stros-bohinj.com",
        "photo_url": None,
    },

    # ==================== ÚDOLÍ SOČI / POSOČJE (12) ====================
    {
        "id": "si-soca-01", "subregion": "soca", "name": "Apartment Lapanja",
        "place": "Slap ob Idrijci / Tolmin (37A)", "lat": 46.12335, "lon": 13.80136,
        "status": "available", "price_eur": 1050,
        "price_note": "Airbnb 1 050 € vč. poplatků · Booking 1 138 € vč. daní",
        "unit_type": "house", "rooms": 1, "bedrooms": 4, "bathrooms": 2, "sofa_beds": 0,
        "beds": "Lož. 1: velká manželská · Lož. 2: velká manželská · Lož. 3: 2× jednolůžko · Lož. 4: jednolůžko (7 pevných míst, 0 gaučů)",
        "kitchen": "Myčka, trouba, sporák, mikrovlnka, lednice, kávovar, nádobí, pračka",
        "rating": 9.8, "rating_text": "9,8/10 (44 hodn., Booking) · 4,92/5 Airbnb",
        "desc": "Absolutní šampion celého výběru: 4 ložnice, 2 koupelny, 7 pevných lůžek, myčka, hodnocení 9,8/10 a živě volné za pouhých 26 250 Kč!",
        "tip": "Rezervovat přes Airbnb (1 050 €) místo Bookingu (1 138 €) nebo napřímo přes idrijca.si.",
        "source_note": "Ověřeno živě 18.–23. 7. 2027 na Airbnb i Booking.com (30. 12. 2026).",
        "booking_q": "Apartment Lapanja Slap ob Idrijci",
        "booking_direct": "https://www.booking.com/hotel/si/apartment-lapanja.en-gb.html",
        "airbnb_url": "https://www.airbnb.com/rooms/11901633",
        "url": "https://idrijca.si/", "url_label": "idrijca.si",
        "photo_url": "https://cf.bstatic.com/xdata/images/hotel/max1024x768/95641356.jpg?k=25bd94ff9584d92bcd79708a151f25601c8c09c85685ec313f7f3423a4e95f39&o=",
    },
    {
        "id": "si-soca-02", "subregion": "soca", "name": "Apartma NADIŽA",
        "place": "Borjana / Kobarid (Borjana 74)", "lat": 46.25428, "lon": 13.47557,
        "status": "available", "price_eur": 1425,
        "price_note": "Booking 1 425 € standard (1 320 € Genius): Standard apt. 1 050 € + Economy 3L pokoj 375 €",
        "unit_type": "two_units", "rooms": 2, "bedrooms": 2, "bathrooms": 2, "sofa_beds": 0,
        "beds": "Apt.: manželská + palanda (4 místa) · Economy 3L pokoj: 3× jednolůžko (7 pevných míst, 0 gaučů)",
        "kitchen": "Kuchyň v apartmánu: lednice, mikrovlnka, trouba, plynový i elektrický vařič, jídelna, pračka",
        "rating": 8.5, "rating_text": "8,5/10 (446 hodn., Booking)",
        "desc": "Živě volné zázemí v údolí řeky Nadiži kousek od Kobaridu a koupacích tůní — 2 koupelny a 7 pevných postelí.",
        "tip": "Pro skupinu 7 osob sdílí druhá jednotka kuchyň s hlavním apartmánem; s Genius účtem 1 320 €.",
        "source_note": "Ověřeno živě na Booking.com pro 18.–23. 7. 2027 (30. 12. 2026).",
        "booking_q": "Apartma NADIZA Borjana Kobarid",
        "booking_direct": "https://www.booking.com/hotel/si/apartma-nadiza.en-gb.html",
        "airbnb_url": None, "url": None, "url_label": None,
        "photo_url": "https://cf.bstatic.com/xdata/images/hotel/max1024x768/585347911.jpg?k=e801a529c69e1a22df8f9ea1bea52cd2287f591b4d66977ed877371acb99dfd3&o=",
    },
    {
        "id": "si-soca-03", "subregion": "soca", "name": "Apartments Petrin",
        "place": "Sela pri Volčah / Tolmin (1a)", "lat": 46.14160, "lon": 13.72456,
        "status": "available", "price_eur": 1480,
        "price_note": "Booking 1 480 € (740 € 2BR + 740 € 1BR) · Holidu 1 465 €",
        "unit_type": "two_units", "rooms": 2, "bedrooms": 3, "bathrooms": 2, "sofa_beds": 1,
        "beds": "2BR apt. (40 m²): XL manželská + 2× jednolůžko · 1BR apt. (45 m²): XL manželská + 1 gauč (dítě) (6 pevných + 1 gauč)",
        "kitchen": "2 kuchyně: lednice, mikrovlnka, varná deska, trouba, myčka (ve 45 m² apt.), konvice, nádobí",
        "rating": 8.6, "rating_text": "8,6/10 (90 hodn., Booking)",
        "desc": "Dva dobře vybavené apartmány kousek od Tolminu a řeky Soči — živě volné pro 7 osob se 2 koupelnami a 2 kuchyněmi.",
        "tip": "Ověřit i Holidu (1 465 €), pokud ušetří ~15 € oproti Bookingu.",
        "source_note": "Ověřeno živě 18.–23. 7. 2027 na Booking.com i Holidu (30. 12. 2026).",
        "booking_q": "Apartments Petrin Sela pri Volcah Tolmin",
        "booking_direct": "https://www.booking.com/hotel/si/apartments-petrin.en-gb.html",
        "airbnb_url": None, "url": None, "url_label": None,
        "photo_url": "https://cf.bstatic.com/xdata/images/hotel/max1024x768/574342543.jpg?k=95409fcda7bbcfd96a7e54c96107ff63c642b24a503efab4f1860750c82b6fd2&o=",
    },
    {
        "id": "si-soca-04", "subregion": "soca", "name": "Apartment & Garden House among the Mountains",
        "place": "Podbrdo / Tolmin (Podbrdo 78A)", "lat": 46.21062, "lon": 13.97141,
        "status": "available", "price_eur": 1538,
        "price_note": "Booking 1 538 € vč. daní: apartmán 788 € + zahradní domek 750 €",
        "unit_type": "two_units", "rooms": 2, "bedrooms": 2, "bathrooms": 2, "sofa_beds": 1,
        "beds": "Domek: 2× palanda (4 místa) · Apt.: velká manželská + 1 gauč (dítě) (6 pevných + 1 gauč)",
        "kitchen": "Soukromá kuchyň v apartmánu + kuchyňka s lednicí a grilem u zahradního domku",
        "rating": 9.6, "rating_text": "9,6/10 (40 hodn., Booking)",
        "desc": "Skvěle hodnocená kombinace apartmánu a zahradního domku v tichém údolí Baška grapa (rychlý vlakový tunel i do Bohinjské Bistrice!).",
        "tip": "Super pro rodiny s teenagery (vlastní domek pro děti / druhou rodinu).",
        "source_note": "Ověřeno živě na Booking.com pro 18.–23. 7. 2027 (30. 12. 2026).",
        "booking_q": "Apartment and Garden house among the mountains Podbrdo",
        "booking_direct": "https://www.booking.com/hotel/si/apartment-among-the-mountains.en-gb.html",
        "airbnb_url": None, "url": None, "url_label": None,
        "photo_url": "https://cf.bstatic.com/xdata/images/hotel/max1024x768/333042580.jpg?k=c3c65c1cee642fc52877c4948f1e5f484e70b5ca15bb0b64aec95ff5a1a7d711&o=",
    },
    {
        "id": "si-soca-05", "subregion": "soca", "name": "Apartma Mountain View 3BR (Srpenica)",
        "place": "Srpenica / Bovec", "lat": 46.29230, "lon": 13.49817,
        "status": "pending_2027", "price_eur": 1320,
        "price_note": "Airbnb 25.–30. 6. 2027: 1 320 € vč. poplatků; kalendář od 1. 7. 2027 zatím neotevřen",
        "unit_type": "house", "rooms": 1, "bedrooms": 3, "bathrooms": 2, "sofa_beds": 0,
        "beds": "Lož. 1: manželská · Lož. 2: manželská · Lož. 3: jednolůžko + palanda (7 pevných míst, gauč nevyužit)",
        "kitchen": "Plná kuchyň: lednice/mrazák, trouba, sporák, toustovač, nádobí, venkovní gril, pračka",
        "rating": 9.5, "rating_text": "4,73/5 (80 hodn., Airbnb)",
        "desc": "Přímo u řeky Soči mezi Bovcem a Kobaridem (skvělý dojezd k vodopádu Boka i canyoningu Sušec!) — 3 ložnice, 2 koupelny, 7 pevných lůžek.",
        "tip": "Airbnb kalendář končí 30. 6. 2027 — sledovat otevření července nebo napsat hostiteli přímo přes Airbnb.",
        "source_note": "Airbnb.com: otevřeno do 30. 6. 2027 (1 320 € za 25.–30. 6.); 07/2027 zatím neotevřen (30. 12. 2026).",
        "booking_q": "Apartma mountain view Srpenica Bovec",
        "booking_direct": None,
        "airbnb_url": "https://www.airbnb.com/rooms/51698944",
        "url": None, "url_label": None,
        "photo_url": "https://a0.muscache.com/im/pictures/miso/Hosting-51698944/original/3e8b5273-b742-4237-94f1-c9aace194a8f.jpeg",
    },
    {
        "id": "si-soca-06", "subregion": "soca", "name": "Apartmaji Ivančič (APP3 + APP4)",
        "place": "Drežniške Ravne / Kobarid (30b)", "lat": 46.26988, "lon": 13.61045,
        "status": "pending_2027", "price_eur": 1053,
        "price_note": "Ofic. ceník 07–08: APP3 (88 €/noc) + APP4 (105 €/noc) + taxa 87,50 € = 1 052,50 € (APP3+APP6 max 1 127,50 €)",
        "unit_type": "two_units", "rooms": 2, "bedrooms": 3, "bathrooms": 2, "sofa_beds": 0,
        "beds": "Apt. 1 (50 m²): 3× jednolůžko · Apt. 2 (80 m²): Lož. 1 (3× jednolůžko) + Lož. 2 (2× jednolůžko) = 8 pevných míst, 0 gaučů",
        "kitchen": "2 kuchyně: Apt. 1 (plyn. sporák, lednice, mikrovlnka, kávovar) · Apt. 2 (deska, trouba, myčka, lednice, mikrovlnka, toustovač)",
        "rating": None, "rating_text": "Bez Booking skóre (přímý web)",
        "desc": "Nádherná horská poloha přímo pod masivem Krn nad Kobaridem — 130 m² prostoru, 8 pevných postelí a jedna z nejnižších cen v celém Slovinsku!",
        "tip": "Objednávka poptávkou přes apartmaji-ivancic.si — doporučuji zvážit i kombinaci APP3 + APP6 (~1 128 €).",
        "source_note": "Oficiální ceník červenec–srpen na apartmaji-ivancic.si/eng/cenik.php (30. 12. 2026).",
        "booking_q": "Apartmaji Ivancic Drezniske Ravne Kobarid",
        "booking_direct": None, "airbnb_url": None,
        "url": "https://www.apartmaji-ivancic.si/eng/index.php", "url_label": "apartmaji-ivancic.si",
        "photo_url": "https://www.apartmaji-ivancic.si/images/big/PA172559.jpg",
    },
    {
        "id": "si-soca-07", "subregion": "soca", "name": "Škvor Holiday House (Benečanka + Soba Vida)",
        "place": "Robidišče / Kobarid (Robidišče 10)", "lat": 46.21538, "lon": 13.41547,
        "status": "pending_2027", "price_eur": 1450,
        "price_note": "Ofic. Bentral 07–08: Benečanka 915 € (vč. úklidu) + Soba Vida 460 € + taxa 75 € = 1 450 €",
        "unit_type": "two_units", "rooms": 2, "bedrooms": 2, "bathrooms": 2, "sofa_beds": 1,
        "beds": "Benečanka (45 m²): 4× jednolůžko na patře + 1 gauč (dítě) · Soba Vida: kamenný pokoj s manželskou (6 pevných + 1 gauč)",
        "kitchen": "Soukromá kuchyň v přízemí domku Benečanka s jídelnou a obývacím koutem",
        "rating": None, "rating_text": "Bez Booking skóre (přímý web)",
        "desc": "Atmosférický kamenný domek v nejzápadnější vsi Slovinska nad řekou Nadižou — ticho, příroda a výhledy na hory.",
        "tip": "Bentral kalendář zatím končí únorem 2027; poslat přímou poptávku přes skvor-holidayhouse.com.",
        "source_note": "Oficiální ceník Bentral 07–08 na skvor-holidayhouse.com (30. 12. 2026); 07/2027 neotevřen.",
        "booking_q": "Skvor Holiday House Robidisce",
        "booking_direct": None, "airbnb_url": None,
        "url": "https://skvor-holidayhouse.com/dispersed-hotel/holiday-house-benecanka/", "url_label": "skvor-holidayhouse.com",
        "photo_url": "https://skvor-holidayhouse.com/wp-content/uploads/2020/02/Socavalley-Skvor-357.jpg",
    },
    {
        "id": "si-soca-08", "subregion": "soca", "name": "Apartmaji Utrinek (Julijana + Na pošti)",
        "place": "Podbrdo / Tolmin (Podbrdo 12a)", "lat": 46.21465, "lon": 13.97431,
        "status": "pending_2027", "price_eur": 1460,
        "price_note": "Ofic. ceník (červenec): Julijana 845 € + Na pošti 525 € + taxa 90 € = 1 460 €",
        "unit_type": "two_units", "rooms": 2, "bedrooms": 4, "bathrooms": 2, "sofa_beds": 1,
        "beds": "Julijana (3 lož.): manželská + 2× jednolůžko + 1 rozkládací pohovka 160×200 (dítě) · Na pošti (1 lož.): 2× jednolůžko (6 pevných + 1 gauč)",
        "kitchen": "2 plné kuchyně: deska, trouba, lednice, mikrovlnka, toustovač, kávovar, konvice, pračka/sušička",
        "rating": None, "rating_text": "Bez Booking skóre (přímý web)",
        "desc": "Přímo na trase Juliana Trail v Podbrdu — 4 ložnice, 2 koupelny, 2 výborně vybavené kuchyně i pračka se sušičkou.",
        "tip": "Rezervace pouze přímou poptávkou přes apartmaji-utrinek.si (v ceně i uvítací káva, čaj a sezónní ovoce).",
        "source_note": "Oficiální ceník pro hlavní sezónu na apartmaji-utrinek.si (30. 12. 2026).",
        "booking_q": "Apartmaji Utrinek Podbrdo",
        "booking_direct": None, "airbnb_url": None,
        "url": "https://apartmaji-utrinek.si/nastanitev-in-cenik-2/", "url_label": "apartmaji-utrinek.si",
        "photo_url": None,
    },
    {
        "id": "si-soca-09", "subregion": "soca", "name": "Apartments Ten Sen",
        "place": "Kred / Kobarid (Kred 56)", "lat": 46.25040, "lon": 13.51312,
        "status": "pending_2027", "price_eur": 1419,
        "price_note": "Booking 05/2027: 1 419 € (1 289 € Genius) · Holidu 1 387 €; 06–08/2027 neotevřen",
        "unit_type": "two_units", "rooms": 2, "bedrooms": 5, "bathrooms": 2, "sofa_beds": 0,
        "beds": "3BR apt. (70 m²): 2× velká manželská + 2× palanda · 2BR apt. (49 m²): manželská + palanda (12 pevných míst, 0 gaučů)",
        "kitchen": "2 plné kuchyně: lednice, varná deska, trouba, mikrovlnka, myčka, konvice, toustovač, gril",
        "rating": 9.4, "rating_text": "9,4/10 (67 hodn., Booking)",
        "desc": "Obří prostor (119 m², 5 ložnic, 12 pevných lůžek, 2 koupelny, 2 myčky a gril) jen pár minut od Kobaridu a řeky Nadiži.",
        "tip": "Booking kalendář končí 31. 5. 2027 — sledovat otevření července (cena v hlavní sezóně může stoupnout nad květnových 1 419 €).",
        "source_note": "Booking.com: 06–08/2027 uzavřeno; cena 1 419 € ověřena na 16.–21. 5. 2027 (30. 12. 2026).",
        "booking_q": "Apartments Ten Sen Kred Kobarid",
        "booking_direct": "https://www.booking.com/hotel/si/apartma-ten-sen.en-gb.html",
        "airbnb_url": None, "url": None, "url_label": None,
        "photo_url": "https://r-xx.bstatic.com/xdata/images/hotel/1200x630/471317333.jpg?k=86663a575155d7dbdf6f4c8ce9f4ec3d0970c2f0055a58f0e8c4700310599d84&o=",
    },
    {
        "id": "si-soca-10", "subregion": "soca", "name": "Apartments Valdi",
        "place": "Volarje / Tolmin (Volarje 22)", "lat": 46.20942, "lon": 13.67349,
        "status": "pending_2027", "price_eur": 1385,
        "price_note": "Booking 05/2027: 1 385 € (2BR 675 € + Apt. s balkonem 710 €; 7 os. 1 238–1 294 €); 06–09/2027 neotevřen",
        "unit_type": "two_units", "rooms": 2, "bedrooms": 4, "bathrooms": 2, "sofa_beds": 0,
        "beds": "2BR apt. (55 m²): velká manželská + palanda · Apt. s balkonem (50 m²): velká manželská + 2× jednolůžko (8 pevných, 0 gaučů)",
        "kitchen": "2 soukromé kuchyně: lednice, mikrovlnka, trouba, varná deska, toustovač, konvice, nádobí",
        "rating": 9.4, "rating_text": "9,4/10 (97 hodn., Booking)",
        "desc": "Moderní a skvěle hodnocené 2 apartmány přímo na levém břehu řeky Soči mezi Kobaridem a Tolminem — 4 ložnice, 8 pevných lůžek.",
        "tip": "Booking otevřen zatím do 31. 5. 2027; červenec může být o něco dražší než květnových 1 294–1 385 €.",
        "source_note": "Booking.com: 06–09/2027 uzavřeno; cena ověřena na 16.–21. 5. 2027 (30. 12. 2026).",
        "booking_q": "Apartments Valdi Volarje Tolmin",
        "booking_direct": "https://www.booking.com/hotel/si/apartments-valdi.en-gb.html",
        "airbnb_url": None, "url": None, "url_label": None,
        "photo_url": "https://r-xx.bstatic.com/xdata/images/hotel/1200x630/668946859.jpg?k=cb66d4b01ed388e9af9b36b7135e9c75b9a65e872cf0f7d388f7d532dfe38ece&o=",
    },
    {
        "id": "si-soca-11", "subregion": "soca", "name": "Apartment House Blazar",
        "place": "Volarje / Tolmin (Volarje 48a)", "lat": 46.20853, "lon": 13.67062,
        "status": "pending_2027", "price_eur": 1315,
        "price_note": "Booking 04/2027: 1 315–1 398 € (2BR 735–818 € + 1BR 580 €); 07/2027 neotevřen",
        "unit_type": "two_units", "rooms": 2, "bedrooms": 3, "bathrooms": 3, "sofa_beds": 1,
        "beds": "2BR apt. (64 m², 2 koup.): manželská + 2× jednolůžko + 1 gauč (dítě) · 1BR apt. (45 m², 1 koup.): manželská (6 pevných + 1 gauč)",
        "kitchen": "2 soukromé kuchyně: myčka, kávovar, gril, standardní vybavení",
        "rating": 9.3, "rating_text": "9,3/10 (48 hodn., Booking)",
        "desc": "Bonus navíc: hned 3 koupelny, 2 myčky a gril přímo ve vesnici Volarje u řeky Soči.",
        "tip": "Booking otevřen zatím do května 2027 — sledovat letní cenu (dubnová je 1 315–1 398 €, v červenci může narůst).",
        "source_note": "Booking.com: 06–07/2027 uzavřeno; cena ověřena na 18.–23. 4. 2027 (30. 12. 2026).",
        "booking_q": "Apartment House Blazar Volarje Tolmin",
        "booking_direct": "https://www.booking.com/hotel/si/apartment-hous-blazar.en-gb.html",
        "airbnb_url": None, "url": None, "url_label": None,
        "photo_url": "https://q-xx.bstatic.com/xdata/images/hotel/1200x630/867061415.jpg?k=7af9f1a0dac78f5f15e91cc3110ac0dde5a8e19c24be0a776df3f55e7379fcf3&o=",
    },
    {
        "id": "si-soca-12", "subregion": "soca", "name": "Apartments Lom",
        "place": "Tolminski lom / Most na Soči (30)", "lat": 46.13267, "lon": 13.74462,
        "status": "pending_2027", "price_eur": 1511,
        "price_note": "Booking 05/2027: 1 511 € (7 os. 1 423 €); 07–08/2027 neotevřen",
        "unit_type": "two_units", "rooms": 2, "bedrooms": 2, "bathrooms": 2, "sofa_beds": 1,
        "beds": "Apt. 90 m²: 4× jednolůžko + 1 gauč (dítě) · Apt. 40 m²: velká manželská (6 pevných + 1 gauč)",
        "kitchen": "2 kuchyně: lednice, varná deska, myčka (90 m²), kávovar, toustovač, konvice, pračka",
        "rating": 9.8, "rating_text": "9,8/10 (11 hodn., Booking)",
        "desc": "Vysoce hodnocené apartmány (9,8/10) vysoko nad smaragdovým jezerem Most na Soči s panoramatickým výhledem na Alpy.",
        "tip": "V červnu stoupl 90 m² apt. o +75 € oproti květnu — pohlídat, aby červencový součet nepřesáhl 1 600 €.",
        "source_note": "Booking.com: 07–08/2027 uzavřeno; cena ověřena na 16.–21. 5. 2027 (30. 12. 2026).",
        "booking_q": "Apartments Lom Most na Soci",
        "booking_direct": "https://www.booking.com/hotel/si/apartments-lom-most-na-soci.en-gb.html",
        "airbnb_url": None, "url": None, "url_label": None,
        "photo_url": "https://r-xx.bstatic.com/xdata/images/hotel/1200x630/838323686.jpg?k=70bbbd0b6451e01a50d1d01c04b30ee880f5871d310203feeaf54da9b620b439&o=",
    },
]


# ---------------------------------------------------------------------------
# Shared CSS & HTML building blocks (house style from html-prehled/htmlkit.py)
# ---------------------------------------------------------------------------

BASE_CSS = r"""
:root {
  --bg:#f6f7f9; --card:#fff; --ink:#1f2933; --muted:#616e7c; --line:#e4e7eb; --accent:#0b6e4f;
  --ok-bg:#e6f4ee; --ok-ink:#0b6e4f; --warn-bg:#fff4e5; --warn-ink:#8a4b00;
  --bad-bg:#fdecea; --bad-ink:#a12622; --info-bg:#e8f0fe; --info-ink:#1a4d9c;
  --vio-bg:#f3e8ff; --vio:#7c3aed; --cyan-bg:#e0f2fe; --cyan-ink:#0e7490;
}
* { box-sizing:border-box; }
html, body { margin:0; padding:0; max-width:100%; overflow-x:hidden; }
body { font:15px/1.5 -apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,Helvetica,Arial,sans-serif; color:var(--ink); background:var(--bg); }
header { background:var(--card); border-bottom:1px solid var(--line); padding:18px 28px 12px; max-width:100%; overflow-x:hidden; }
header .crumb { font-size:12px; color:var(--muted); margin-bottom:2px; }
header h1 { margin:0 0 4px; font-size:22px; line-height:1.25; }
header p { margin:0 0 10px; color:var(--muted); max-width:960px; }
nav.pages { display:flex; gap:6px; flex-wrap:wrap; align-items:center; }
nav.pages a { display:inline-flex; align-items:center; min-height:36px; padding:5px 12px; border:1px solid var(--line); border-radius:18px; color:var(--muted); text-decoration:none; font-weight:600; font-size:13px; background:#fff; transition:background .15s,color .15s,border-color .15s; }
nav.pages a:hover { background:#f1f3f5; color:var(--ink); }
nav.pages a.active { background:var(--accent); border-color:var(--accent); color:#fff; }
main { max-width:1320px; margin:0 auto; padding:18px 28px 64px; }
section { background:var(--card); border:1px solid var(--line); border-radius:12px; padding:18px 22px; margin-bottom:16px; }
h2 { margin:0 0 10px; font-size:19px; }
h3 { margin:14px 0 8px; font-size:15px; }
p { margin:7px 0; }
ul, ol { margin:6px 0; padding-left:20px; }
li { margin:4px 0; }
a { color:#1a4d9c; }
.muted { color:var(--muted); font-size:13px; }
.note { border-left:4px solid; padding:10px 14px; border-radius:6px; margin:12px 0; font-size:14px; }
.ok { background:var(--ok-bg); border-color:var(--accent); color:var(--ok-ink); }
.warn { background:var(--warn-bg); border-color:#d97706; color:var(--warn-ink); }
.info { background:var(--info-bg); border-color:#2563eb; color:var(--info-ink); }
.kpi { display:grid; grid-template-columns:repeat(auto-fit,minmax(175px,1fr)); gap:10px; margin:10px 0 14px; }
.kpi div { border:1px solid var(--line); border-radius:10px; padding:11px 14px; background:#fff; }
.kpi b { display:block; font-size:20px; line-height:1.15; margin-bottom:2px; }
.kpi small { color:var(--muted); font-size:12px; display:block; }
.kpi .g b { color:var(--ok-ink); } .kpi .o b { color:var(--warn-ink); } .kpi .v b { color:var(--vio); } .kpi .b b { color:var(--info-ink); }

/* Map section */
.map-card { padding:14px 16px 16px; }
.controls-row { display:flex; flex-wrap:wrap; gap:6px; align-items:center; margin-bottom:8px; }
.controls-row .lbl { font-size:12px; font-weight:700; color:var(--muted); text-transform:uppercase; letter-spacing:.02em; margin-right:4px; }
.btn { font:inherit; font-size:13px; font-weight:600; min-height:36px; padding:4px 10px; border:1px solid var(--line); border-radius:8px; background:#fff; color:var(--ink); cursor:pointer; display:inline-flex; align-items:center; gap:5px; transition:background .15s,border-color .15s,color .15s; }
.btn:hover { background:#f1f3f5; }
.btn.active { background:var(--accent); border-color:var(--accent); color:#fff; }
.btn.day.active { background:#1f2933; border-color:#1f2933; color:#fff; }
.btn.secondary { background:#f8fafc; }
.btn.kml { background:var(--info-bg); border-color:#93c5fd; color:var(--info-ink); margin-left:auto; }
.btn.kml:hover { background:#dbeafe; }
.btn-sm { font-size:12px; min-height:32px; padding:3px 9px; border-radius:6px; }
/* Interactive zero-CDN map */
.map-canvas, #map { position:relative; width:100%; height:580px; border-radius:10px; border:1px solid var(--line); background:#cfe5f5; overflow:hidden; touch-action:none; cursor:grab; user-select:none; }
.map-canvas.dragging, #map.dragging { cursor:grabbing; }
.map-tiles, .map-vector, .map-borders-overlay, .map-routes, .map-markers { position:absolute; inset:0; width:100%; height:100%; }
.map-tiles { overflow:hidden; pointer-events:none; }
.map-tiles img { position:absolute; width:256px; height:256px; max-width:none; pointer-events:none; }
.map-vector, .map-borders-overlay { pointer-events:none; }
.map-routes { pointer-events:none; }
.map-routes polyline.hit { pointer-events:stroke; cursor:pointer; }
.map-markers { pointer-events:none; }
.mk-btn { position:absolute; padding:0; margin:0; border:0; background:none; cursor:pointer; pointer-events:auto; transform:translate(-50%,-100%); z-index:4; }
.mk-btn:hover, .mk-btn:focus-visible { z-index:9; outline:none; transform:translate(-50%,-100%) scale(1.14); }
.map-zoom { position:absolute; top:10px; left:10px; z-index:12; display:flex; flex-direction:column; gap:4px; }
.map-zoom button { width:34px; height:34px; border:1px solid rgba(0,0,0,.18); border-radius:8px; background:rgba(255,255,255,.95); color:var(--ink); font:700 18px/1 sans-serif; cursor:pointer; box-shadow:0 1px 4px rgba(0,0,0,.15); display:flex; align-items:center; justify-content:center; }
.map-zoom button:hover { background:#fff; }
.map-attrib { position:absolute; right:6px; bottom:4px; z-index:11; background:rgba(255,255,255,.82); padding:1px 6px; border-radius:4px; font-size:10.5px; color:#334155; pointer-events:none; }
.map-tip { position:absolute; z-index:15; background:rgba(31,41,51,.93); color:#fff; font-size:12px; padding:4px 8px; border-radius:6px; pointer-events:none; max-width:280px; white-space:nowrap; overflow:hidden; text-overflow:ellipsis; display:none; box-shadow:0 2px 8px rgba(0,0,0,.22); }
.map-hover-card { position:absolute; z-index:18; width:248px; background:#fff; border:1px solid var(--line); border-radius:10px; padding:0; overflow:hidden; box-shadow:0 8px 24px rgba(15,23,42,.22); font:12.5px/1.38 -apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,sans-serif; display:none; pointer-events:none; }
.map-hover-card.open { display:block; }
.map-hover-card .hc-img { width:100%; height:112px; object-fit:cover; display:block; background:#e2e8f0; }
.map-hover-card .hc-body { padding:8px 10px 9px; }
.map-hover-card .hc-title { font-weight:700; font-size:13px; color:var(--ink); margin:2px 0 2px; line-height:1.25; }
.map-hover-card .hc-avail { display:inline-block; font-size:10.5px; font-weight:700; color:#065f46; background:#d1fae5; padding:1px 6px; border-radius:8px; margin:2px 0 3px; }
.map-hover-card .hc-avail.pending { color:#8a4b00; background:#fff4e5; border:1px solid #fcd34d; }
.map-hover-card .hc-meta { font-size:11px; color:var(--muted); margin-bottom:3px; }
.map-hover-card .hc-desc { font-size:11.5px; color:#334155; display:-webkit-box; -webkit-line-clamp:3; -webkit-box-orient:vertical; overflow:hidden; }
.map-hover-card .hc-foot { font-size:10.5px; color:#1a4d9c; font-weight:600; margin-top:5px; }
.map-popup { position:absolute; z-index:20; width:min(310px, calc(100% - 24px)); background:#fff; border:1px solid var(--line); border-radius:10px; padding:11px 13px; box-shadow:0 8px 28px rgba(0,0,0,.22); font:13px/1.4 -apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,sans-serif; display:none; pointer-events:auto; cursor:auto; user-select:text; }
.map-popup.open { display:block; }
.pop-close { position:absolute; top:6px; right:8px; width:24px; height:24px; border:0; background:#f1f3f5; border-radius:50%; cursor:pointer; font:700 15px/1 sans-serif; color:#475569; }
.pop-close:hover { background:#e2e8f0; color:#0f172a; }
.map-status { margin-top:8px; font-size:13px; color:var(--muted); display:flex; flex-wrap:wrap; justify-content:space-between; gap:8px; align-items:center; }
.legend-bar { display:flex; flex-wrap:wrap; gap:10px; font-size:12px; color:var(--muted); margin-top:6px; }
.legend-item { display:inline-flex; align-items:center; gap:4px; }
.dot { width:12px; height:12px; border-radius:50%; display:inline-block; border:1.5px solid #fff; box-shadow:0 0 0 1px rgba(0,0,0,.2); }

/* Custom map pins */
.pin { width:32px; height:32px; border-radius:50% 50% 50% 4px; transform:rotate(-45deg); display:flex; align-items:center; justify-content:center; border:2px solid #fff; box-shadow:0 2px 6px rgba(0,0,0,.32); }
.pin span { transform:rotate(45deg); font-size:15px; line-height:1; }
.pin-sm { width:26px; height:26px; }
.pin-sm span { font-size:13px; }
.pin-photo { position:relative; width:34px; height:34px; border-radius:9px; border:2px solid #fff; box-shadow:0 2px 7px rgba(15,23,42,.36); background:#e2e8f0; overflow:visible; transition:transform .14s; }
.pin-photo img { width:100%; height:100%; object-fit:cover; border-radius:7px; display:block; }
.pin-photo .pp-em { position:absolute; right:-5px; bottom:-5px; width:16px; height:16px; border-radius:50%; background:#fff; border:1px solid rgba(0,0,0,.22); display:flex; align-items:center; justify-content:center; font-size:9.5px; line-height:1; box-shadow:0 1px 3px rgba(0,0,0,.24); }
.pin-photo.pp-sm { width:28px; height:28px; border-radius:8px; }
.pin-photo.pp-sm img { border-radius:6px; }
.pin-photo.pp-ac { width:36px; height:36px; border-radius:50%; }
.pin-photo.pp-ac img { border-radius:50%; }
.mk-btn.is-ac { z-index:6; }
.pop-cat { display:inline-block; font-size:11px; font-weight:700; padding:1px 7px; border-radius:10px; color:#fff; margin-bottom:4px; }
.pop-title { font-weight:700; font-size:14.5px; margin:2px 24px 3px 0; color:var(--ink); }
.pop-avail { display:inline-block; font-size:11.5px; font-weight:700; color:#065f46; background:#d1fae5; border:1px solid #6ee7b7; padding:2px 7px; border-radius:8px; margin:2px 0 4px; }
.pop-avail.pending { color:#8a4b00; background:#fff4e5; border-color:#fcd34d; }
.pop-meta { font-size:12px; color:var(--muted); margin-bottom:4px; }
.pop-desc { margin:4px 0 6px; color:#334155; max-height:76px; overflow-y:auto; font-size:12.5px; }
.pop-links { display:flex; flex-wrap:wrap; gap:5px; margin-top:6px; }
.pop-links a { display:inline-flex; align-items:center; padding:3px 8px; border-radius:6px; background:#f1f3f5; color:#1a4d9c; text-decoration:none; font-size:12px; font-weight:600; border:1px solid var(--line); }
.pop-links a:hover { background:#e2e8f0; }
.pop-links a.bk { background:#003580; color:#fff; border-color:#003580; }
.pop-links a.bk:hover { background:#00265c; }
.pop-links a.ab { background:#fff1f2; color:#be123c; border-color:#fecdd3; }
.pop-links a.ab:hover { background:#ffe4e6; }
.pop-thumb { width:100%; height:106px; object-fit:cover; border-radius:7px; margin:2px 0 5px; display:block; border:1px solid var(--line); background:#e2e8f0; }
.pop-src { font-size:10px; color:var(--muted); margin:-3px 0 4px; }

/* Photo medallion strips */
.medallion-strip { display:flex; gap:10px; overflow-x:auto; padding:10px 2px 4px; margin-top:8px; border-top:1px solid var(--line); }
.medallion { flex:0 0 auto; width:146px; border:1px solid var(--line); border-radius:9px; padding:5px; background:#fff; cursor:pointer; text-align:left; font:inherit; color:var(--ink); transition:border-color .15s,box-shadow .15s,transform .15s; }
.medallion:hover { border-color:var(--accent); box-shadow:0 3px 10px rgba(0,0,0,.09); transform:translateY(-1px); }
.medallion img { width:100%; height:72px; object-fit:cover; border-radius:6px; display:block; margin-bottom:4px; }
.medallion b { display:block; font-size:11.5px; line-height:1.25; white-space:nowrap; overflow:hidden; text-overflow:ellipsis; }
.medallion small { display:block; font-size:10.5px; color:var(--muted); }
.mini-thumbs { display:flex; gap:4px; margin:5px 0 2px; }
.mini-thumbs img { width:44px; height:32px; object-fit:cover; border-radius:5px; border:1px solid var(--line); display:block; }

/* Sticky tabs */
.tabs { display:flex; flex-wrap:wrap; gap:4px; border-bottom:1px solid var(--line); margin:6px 0 14px; position:sticky; top:0; z-index:10; background:var(--bg); padding:6px 0 0; }
.tabs button { font:inherit; font-size:14px; font-weight:600; min-height:40px; border:0; background:none; color:var(--muted); padding:8px 14px; cursor:pointer; border-bottom:3px solid transparent; }
.tabs button:hover { color:var(--ink); }
.tabs button[aria-selected="true"] { color:var(--ink); border-bottom-color:var(--accent); }
.tabpanel[hidden] { display:none; }

/* Cards & Tables */
.avail-bar { background:#f8fafc; border:1px solid #cbd5e1; border-radius:10px; padding:11px 13px; margin:10px 0 12px; display:flex; flex-direction:column; gap:8px; }
.avail-bar .avail-controls { display:flex; flex-wrap:wrap; gap:8px; align-items:center; font-size:13px; }
.avail-bar label { display:inline-flex; align-items:center; gap:5px; font-weight:600; color:#334155; }
.avail-bar input[type="date"], .avail-bar select { font:inherit; font-size:13px; padding:4px 8px; border:1px solid #cbd5e1; border-radius:7px; background:#fff; color:var(--ink); min-height:34px; }
.avail-bar .avail-links { display:flex; flex-wrap:wrap; gap:6px; align-items:center; }
.avail-bar .avail-links a { display:inline-flex; align-items:center; gap:4px; min-height:34px; padding:4px 10px; border-radius:7px; text-decoration:none; font-size:12.5px; font-weight:700; border:1px solid var(--line); background:#fff; color:#1a4d9c; }
.avail-bar .avail-links a.bk-reg { background:#003580; border-color:#003580; color:#fff; }
.avail-bar .avail-links a.bk-reg:hover { background:#00265c; }
.avail-bar .avail-links a.ab-reg { background:#e11d48; border-color:#e11d48; color:#fff; }
.avail-bar .avail-links a.ab-reg:hover { background:#be123c; }
.avail-bar .avail-links a.ho-reg { background:#0b6e4f; border-color:#0b6e4f; color:#fff; }
.avail-bar .avail-links a.ho-reg:hover { background:#095a40; }
.avail-hint { font-size:12px; color:var(--muted); margin:0; }

.cards-grid { display:grid; grid-template-columns:repeat(auto-fit,minmax(300px,1fr)); gap:14px; margin-top:10px; }
.ac-card { border:1px solid var(--line); border-radius:10px; padding:0; overflow:hidden; background:#fff; display:flex; flex-direction:column; justify-content:space-between; }
.ac-card.z1 { border-top:4px solid #0b6e4f; }
.ac-card.z2 { border-top:4px solid #7c3aed; }
.ac-photo { position:relative; width:100%; aspect-ratio:16/9; background:#e2e8f0; overflow:hidden; }
.ac-photo img { width:100%; height:100%; object-fit:cover; display:block; }
.ac-photo .photo-badge { position:absolute; top:8px; left:8px; background:rgba(15,23,42,.78); color:#fff; font-size:11px; font-weight:600; padding:2px 8px; border-radius:10px; backdrop-filter:blur(2px); }
.ac-body { padding:13px 15px 6px; flex:1; }
.ac-card h4 { margin:0 0 2px; font-size:15.5px; }
.ac-avail { display:inline-block; font-size:11.5px; font-weight:700; color:#065f46; background:#d1fae5; border:1px solid #6ee7b7; padding:2px 8px; border-radius:10px; margin:5px 0 2px; }
.ac-avail.pending { color:#8a4b00; background:#fff4e5; border-color:#fcd34d; }
.ac-price { display:inline-block; font-size:12.5px; font-weight:700; padding:2px 8px; border-radius:10px; margin:6px 0; background:#f1f3f5; color:var(--ink); }
.ac-links { display:flex; flex-wrap:wrap; gap:6px; padding:8px 15px 14px; }
.ac-links a, .ac-links button { font:inherit; font-size:12.5px; font-weight:600; min-height:34px; padding:4px 9px; border-radius:6px; border:1px solid var(--line); background:#fff; color:#1a4d9c; text-decoration:none; cursor:pointer; display:inline-flex; align-items:center; gap:4px; }
.ac-links a:hover, .ac-links button:hover { background:#f1f3f5; }
.ac-links a.bk { background:#003580; border-color:#003580; color:#fff; }
.ac-links a.bk:hover { background:#00265c; }
.ac-links button.loc { background:var(--ok-bg); border-color:#9ccfb8; color:var(--ok-ink); }
.ac-links button.loc:hover { background:#d1fae5; }

.table-wrap { overflow-x:auto; }
table { width:100%; border-collapse:collapse; font-size:14px; }
th, td { text-align:left; vertical-align:top; padding:8px 10px; border-bottom:1px solid var(--line); }
th { background:#f1f3f5; font-weight:600; white-space:nowrap; }
td.num { text-align:right; font-variant-numeric:tabular-nums; white-space:nowrap; }
.pill { display:inline-block; font-size:11.5px; font-weight:700; padding:2px 8px; border-radius:10px; color:#fff; white-space:nowrap; }
.var-card { border:1px solid var(--line); border-radius:12px; padding:16px 18px; background:#fff; text-decoration:none; color:var(--ink); display:flex; flex-direction:column; gap:6px; border-top:5px solid var(--accent); transition:box-shadow .15s, transform .15s; }
.var-card:hover { box-shadow:0 6px 18px rgba(0,0,0,.08); transform:translateY(-2px); }
.var-card .badge { display:inline-block; font-size:11px; font-weight:700; padding:2px 8px; border-radius:10px; align-self:flex-start; }
.var-card h3 { margin:2px 0; font-size:17px; }
.var-card .go { margin-top:auto; padding-top:8px; font-weight:700; font-size:13.5px; color:var(--accent); }

/* Rating & Shortlist Export */
.rate-box { display:flex; flex-wrap:wrap; align-items:center; gap:6px; margin-top:8px; padding-top:8px; border-top:1px dashed var(--line); }
.rate-box.compact { margin-top:5px; padding-top:4px; border-top:0; gap:4px; }
.rate-box.inline { margin-top:0; padding-top:0; border-top:0; }
.rate-like { font:inherit; font-size:12px; font-weight:600; min-height:28px; padding:2px 9px; border:1px solid var(--line); border-radius:14px; background:#fff; color:#334155; cursor:pointer; display:inline-flex; align-items:center; gap:4px; white-space:nowrap; transition:background .12s,border-color .12s,color .12s; }
.rate-like:hover { background:#fef3c7; border-color:#f59e0b; }
.rate-like.active { background:#fef3c7; border-color:#d97706; color:#92400e; }
.rate-stars { display:inline-flex; align-items:center; gap:1px; }
.rate-star { border:0; background:none; padding:0 2px; font-size:18px; line-height:1; color:#cbd5e1; cursor:pointer; transition:color .1s,transform .1s; min-width:22px; min-height:26px; }
.rate-box.compact .rate-star { font-size:16px; min-width:20px; min-height:24px; padding:0 1px; }
.rate-star:hover { transform:scale(1.15); color:#fbbf24; }
.rate-star.on { color:#f59e0b; }
.rate-note { display:none; width:100%; font:inherit; font-size:12px; padding:4px 8px; border:1px solid #fcd34d; border-radius:6px; background:#fffbeb; color:var(--ink); margin-top:2px; }
.rate-box.is-liked .rate-note { display:block; }
.rate-box.inline.is-liked .rate-note { width:220px; margin-top:0; }
.ac-card.is-liked, .var-card.is-liked { border-color:#f59e0b; box-shadow:0 0 0 2px rgba(245,158,11,.22); }
tr.is-liked td { background:#fffbeb; }
.variant-rate-bar { display:flex; flex-wrap:wrap; align-items:center; justify-content:space-between; gap:10px; background:#fff; border:1px solid var(--line); border-left:4px solid #f59e0b; border-radius:10px; padding:9px 14px; margin:8px 0 12px; }
.variant-rate-bar .vr-label { font-size:13.5px; font-weight:700; color:var(--ink); }
.var-card-link { text-decoration:none; color:inherit; }
.var-card-link:hover h3 { color:var(--accent); text-decoration:underline; }

#prefs-fab { position:fixed; right:18px; bottom:18px; z-index:900; font:inherit; font-size:13.5px; font-weight:700; min-height:44px; padding:9px 16px; border-radius:24px; border:1px solid #cbd5e1; background:#1f2933; color:#fff; cursor:pointer; box-shadow:0 6px 22px rgba(15,23,42,.28); display:inline-flex; align-items:center; gap:7px; transition:transform .12s,background .15s; }
#prefs-fab:hover { transform:translateY(-1px); background:#0f172a; }
#prefs-fab.has-items { background:#0b6e4f; border-color:#065f46; }
#prefs-fab.has-items:hover { background:#095a40; }

#prefs-modal { position:fixed; inset:0; z-index:1000; background:rgba(15,23,42,.52); display:none; align-items:center; justify-content:center; padding:16px; }
#prefs-modal.open { display:flex; }
.prefs-dialog { width:min(760px, 100%); max-height:90vh; background:#fff; border-radius:14px; box-shadow:0 20px 60px rgba(15,23,42,.35); display:flex; flex-direction:column; overflow:hidden; }
.prefs-head { display:flex; align-items:center; justify-content:space-between; padding:14px 18px; border-bottom:1px solid var(--line); background:#f8fafc; }
.prefs-head h3 { margin:0; font-size:17px; }
.prefs-close { width:32px; height:32px; border:0; border-radius:50%; background:#e2e8f0; color:#334155; font:700 18px/1 sans-serif; cursor:pointer; }
.prefs-close:hover { background:#cbd5e1; }
.prefs-body { padding:14px 18px; overflow-y:auto; flex:1; }
.prefs-global label { display:block; font-size:12.5px; font-weight:700; color:#334155; margin-bottom:4px; }
.prefs-global textarea { width:100%; font:inherit; font-size:13px; min-height:58px; padding:7px 10px; border:1px solid #cbd5e1; border-radius:8px; resize:vertical; }
.prefs-group { margin-top:14px; }
.prefs-group h4 { margin:0 0 6px; font-size:13px; text-transform:uppercase; letter-spacing:.03em; color:var(--muted); }
.prefs-item { display:flex; flex-wrap:wrap; align-items:center; justify-content:space-between; gap:8px; padding:8px 10px; border:1px solid var(--line); border-radius:8px; margin-bottom:6px; background:#fff; }
.prefs-item-info { min-width:180px; flex:1; }
.prefs-item-info strong { font-size:13.5px; display:block; }
.prefs-item-info small { font-size:11.5px; color:var(--muted); display:block; }
.prefs-item-note { font-size:12px; color:#92400e; background:#fffbeb; border-radius:5px; padding:2px 6px; margin-top:3px; display:inline-block; }
.prefs-item-actions { display:flex; align-items:center; gap:6px; }
.prefs-del { border:1px solid var(--line); background:#fff; color:#64748b; width:26px; height:26px; border-radius:6px; cursor:pointer; font-weight:700; }
.prefs-del:hover { background:#fdecea; color:#a12622; border-color:#fca5a5; }
.prefs-empty { padding:20px 14px; text-align:center; color:var(--muted); background:#f8fafc; border:1px dashed #cbd5e1; border-radius:10px; margin-top:12px; font-size:13.5px; }
.prefs-foot { display:flex; flex-wrap:wrap; gap:8px; align-items:center; padding:12px 18px; border-top:1px solid var(--line); background:#f8fafc; }
.prefs-foot .btn.primary { background:#0b6e4f; border-color:#0b6e4f; color:#fff; }
.prefs-foot .btn.primary:hover { background:#095a40; }
.prefs-foot .btn.danger { color:#a12622; border-color:#fca5a5; margin-left:auto; }
.prefs-foot .btn.danger:hover { background:#fdecea; }
.prefs-msg { font-size:12px; font-weight:600; color:#0b6e4f; }
.ac-rate-wrap { padding:0 15px; }

@media (max-width:720px) {
  header { padding:14px 14px 10px; }
  header h1 { font-size:18px; overflow-wrap:anywhere; }
  header p { font-size:13.5px; }
  nav.pages a { font-size:12px; padding:4px 10px; }
  main { padding:10px 10px 44px; max-width:100vw; }
  section { padding:12px 12px; }
  .kpi { grid-template-columns:1fr 1fr; gap:8px; }
  .kpi div { padding:9px 10px; min-width:0; }
  .kpi b { font-size:16px; overflow-wrap:anywhere; }
  .controls-row { max-width:100%; }
  .controls-row .btn { font-size:12px; padding:4px 8px; }
  .map-canvas, #map { height:400px; }
  .btn, nav.pages a, .tabs button { min-height:38px; }
  .tabs button { font-size:13px; padding:6px 10px; }
  .btn.kml { margin-left:0; width:100%; justify-content:center; }
  .cards-grid { grid-template-columns:1fr; }
  .pin-photo { width:34px; height:34px; border-radius:9px; }
  .pin-photo.pp-sm { width:30px; height:30px; }
  .pin-photo.pp-ac { width:36px; height:36px; }
  .pin-photo .pp-em { width:16px; height:16px; font-size:9.5px; right:-4px; bottom:-4px; }
  .map-hover-card { display:none !important; }
  .map-status { flex-direction:column; align-items:flex-start; }
  .legend-bar { gap:6px; font-size:11.5px; }
  #prefs-fab { right:12px; bottom:12px; font-size:12.5px; padding:8px 13px; min-height:40px; }
  .rate-box.inline.is-liked .rate-note { width:100%; }
  .prefs-foot .btn.danger { margin-left:0; }
}
@media print {
  .controls-row, .tabs, nav.pages, #prefs-fab, #prefs-modal, .rate-box, .variant-rate-bar { display:none !important; }
  .tabpanel[hidden] { display:block !important; }
}
"""


def nav_html(active_file: str, with_data_view: bool = False) -> str:
    view_by_file = {"index.html": "overview"}
    for v in VARIANTS:
        view_by_file[v["file"]] = v["id"]
    links = []
    for fn, label in PAGES_NAV:
        cls = ' class="active"' if fn == active_file else ""
        dv = f' data-view="{esc(view_by_file[fn])}"' if with_data_view and fn in view_by_file else ""
        links.append(f'<a href="{esc(fn)}"{dv}{cls}>{esc(label)}</a>')
    return '<nav class="pages">' + "".join(links) + "</nav>"


def fmt_dur(minutes: int) -> str:
    if minutes < 60:
        return f"{minutes} min"
    h, m = divmod(minutes, 60)
    return f"{h} h {m:02d} min" if m else f"{h} h"


# Clean zero-CDN Web Mercator vector basemap (Adriatic sea + land + islands + borders + cities)
VEC_BASE_JS = r"""
const VEC_ADRIATIC = [
  [45.65,13.78],[45.77,13.60],[45.74,13.38],[45.68,13.10],[45.55,12.75],[45.45,12.33],
  [45.18,12.32],[44.83,12.48],[44.45,12.28],[44.06,12.57],[43.62,13.52],[43.18,13.80],
  [42.45,14.22],[41.88,16.18],[40.0,18.5],[40.0,19.8],[42.40,18.55],[42.65,18.08],
  [43.02,17.45],[43.29,17.02],[43.51,16.44],[43.74,15.89],[44.11,15.23],[44.28,15.46],
  [44.20,15.65],[44.31,15.42],[44.52,15.08],[44.70,14.90],[44.99,14.90],[45.16,14.68],
  [45.33,14.44],[45.28,14.27],[45.14,14.18],[44.87,13.84],[44.77,13.91],[44.93,13.75],
  [45.08,13.63],[45.23,13.59],[45.44,13.52],[45.52,13.57],[45.55,13.73],[45.65,13.78]
];
const VEC_ISLANDS = [
  [[45.25,14.54],[45.18,14.66],[45.03,14.77],[44.96,14.74],[45.00,14.55],[45.14,14.46],[45.25,14.54]],
  [[45.18,14.34],[45.06,14.43],[44.78,14.46],[44.62,14.52],[44.70,14.36],[44.95,14.33],[45.18,14.34]],
  [[44.84,14.72],[44.79,14.85],[44.70,14.81],[44.74,14.70],[44.84,14.72]],
  [[44.68,14.86],[44.55,14.98],[44.34,15.22],[44.31,15.10],[44.45,14.95],[44.63,14.78],[44.68,14.86]]
];
const VEC_BORDERS = [
  // CZ-DE & CZ-AT
  [[50.25,12.10],[49.85,12.50],[49.30,13.00],[48.80,13.83],[48.57,14.42],[48.95,15.05],[48.72,16.95]],
  // AT-DE (around Salzburg/Passau to Tyrol)
  [[48.55,13.45],[48.10,12.88],[47.68,13.02],[47.55,12.60],[47.42,12.15],[47.58,11.50],[47.45,10.65]],
  // AT-IT (Resia -> Brenner -> Carnic Alps)
  [[46.85,10.48],[47.00,11.50],[47.06,12.18],[46.68,12.40],[46.62,12.75],[46.58,13.10],[46.53,13.71]],
  // AT-SI
  [[46.53,13.71],[46.68,14.35],[46.64,14.88],[46.70,15.35],[46.72,15.98],[46.87,16.12]],
  // AT-HU
  [[48.02,17.16],[47.65,16.65],[47.18,16.40],[46.87,16.12]],
  // IT-SI
  [[46.53,13.71],[46.31,13.48],[46.02,13.49],[45.80,13.62],[45.58,13.73]],
  // SI-HR
  [[45.47,13.61],[45.43,14.08],[45.52,14.42],[45.48,14.95],[45.64,15.28],[45.84,15.65],[46.17,15.62],[46.42,16.36],[46.55,16.60]],
  // HR-BA
  [[45.22,15.75],[44.95,15.78],[44.70,15.98],[44.28,16.18],[43.80,16.65],[43.25,17.20],[42.65,18.25]]
];
const VEC_COUNTRIES = [
  [49.55,15.35,"CZ · ČESKO"],
  [47.55,14.35,"AT · RAKOUSKO"],
  [46.10,12.15,"IT · ITÁLIE"],
  [46.08,14.85,"SI · SLOVINSKO"],
  [45.05,15.65,"HR · CHORVATSKO"],
  [48.55,12.15,"DE · NĚMECKO"],
  [47.15,17.25,"HU · MAĎARSKO"],
  [44.45,16.65,"BA · BOSNA A H."]
];
const VEC_CITIES = [
  [50.0755,14.4378,"Praha"],[48.3069,14.2858,"Linz"],[48.2082,16.3738,"Vídeň"],
  [47.8095,13.0550,"Salzburg"],[47.0707,15.4395,"Graz"],[46.6103,13.8558,"Villach"],
  [46.0569,14.5058,"Lublaň"],[46.5547,15.6459,"Maribor"],[45.8150,15.9819,"Záhřeb"],
  [46.0711,13.2346,"Udine"],[45.6495,13.7768,"Terst"],[45.4408,12.3155,"Benátky"],
  [45.3271,14.4422,"Rijeka"],[44.8666,13.8496,"Pula"],[44.1194,15.2314,"Zadar"],
  [43.5081,16.4402,"Split"],[47.2692,11.4041,"Innsbruck"],[48.1351,11.5820,"Mnichov"],
  [46.4983,11.3548,"Bolzano"],[46.0748,11.1217,"Trento"],[46.8278,12.7690,"Lienz"],
  [45.2206,12.2794,"Chioggia"]
];

function createMercatorMap(target, opts) {
  const el = typeof target === 'string' ? document.getElementById(target) : target;
  el.innerHTML =
    '<svg class="map-vector" xmlns="http://www.w3.org/2000/svg"></svg>' +
    '<div class="map-tiles"></div>' +
    '<svg class="map-borders-overlay" xmlns="http://www.w3.org/2000/svg"></svg>' +
    '<svg class="map-routes" xmlns="http://www.w3.org/2000/svg"></svg>' +
    '<div class="map-markers"></div>' +
    '<div class="map-zoom"><button type="button" data-z="1" aria-label="Přiblížit">+</button><button type="button" data-z="-1" aria-label="Oddálit">−</button></div>' +
    '<div class="map-tip"></div>' +
    '<div class="map-hover-card"></div>' +
    '<div class="map-popup"><button type="button" class="pop-close" aria-label="Zavřít">×</button><div class="pop-body"></div></div>' +
    '<div class="map-attrib">Esri World Street · OSRM</div>';

  const svgVec = el.querySelector('.map-vector');
  const tilesEl = el.querySelector('.map-tiles');
  const svgBorders = el.querySelector('.map-borders-overlay');
  const svgRoutes = el.querySelector('.map-routes');
  const markersEl = el.querySelector('.map-markers');
  const tipEl = el.querySelector('.map-tip');
  const hoverCardEl = el.querySelector('.map-hover-card');
  const popupEl = el.querySelector('.map-popup');
  const popBody = el.querySelector('.pop-body');
  const attribEl = el.querySelector('.map-attrib');

  const TILE_PROVIDERS = {
    esri: { label: '© Esri / HERE / OSM · OSRM', url: (z,x,y) => `https://server.arcgisonline.com/ArcGIS/rest/services/World_Street_Map/MapServer/tile/${z}/${y}/${x}` },
    topo: { label: '© Esri World Topo · OSRM', url: (z,x,y) => `https://server.arcgisonline.com/ArcGIS/rest/services/World_Topo_Map/MapServer/tile/${z}/${y}/${x}` },
    osm: { label: '© OpenStreetMap · OSRM', url: (z,x,y) => `https://tile.openstreetmap.org/${z}/${x}/${y}.png` },
    offline: { label: 'Offline vektorová mapa · OSRM', url: null }
  };

  let state = { lat: 45.8, lon: 14.0, zoom: 7, provider: opts.provider || 'esri', showBorders: true, routes: [], markers: [], openId: null };
  let activePopupCoord = null;
  let dragging = false, dragStart = null, justDragged = false;
  let tileCache = {};

  function project(lat, lon, z) {
    const scale = 256 * Math.pow(2, z);
    const x = (lon + 180) / 360 * scale;
    const clat = Math.max(-85, Math.min(85, lat));
    const rad = clat * Math.PI / 180;
    const y = (1 - Math.log(Math.tan(rad) + 1 / Math.cos(rad)) / Math.PI) / 2 * scale;
    return [x, y];
  }
  function unproject(x, y, z) {
    const scale = 256 * Math.pow(2, z);
    const lon = x / scale * 360 - 180;
    const n = Math.PI - 2 * Math.PI * y / scale;
    const lat = 180 / Math.PI * Math.atan(0.5 * (Math.exp(n) - Math.exp(-n)));
    return [lat, lon];
  }
  function toScreen(lat, lon) {
    const w = el.clientWidth || 800, h = el.clientHeight || 520;
    const c = project(state.lat, state.lon, state.zoom);
    const p = project(lat, lon, state.zoom);
    return [w / 2 + (p[0] - c[0]), h / 2 + (p[1] - c[1])];
  }

  function polyAttr(coords) {
    return coords.map(pt => {
      const s = toScreen(pt[0], pt[1]);
      return s[0].toFixed(1) + ',' + s[1].toFixed(1);
    }).join(' ');
  }

  function drawVector() {
    const w = el.clientWidth || 800, h = el.clientHeight || 520;
    svgVec.setAttribute('viewBox', `0 0 ${w} ${h}`);
    const parts = [];
    // Soft green-beige land background
    parts.push(`<rect x="0" y="0" width="${w}" height="${h}" fill="#eef2e6"/>`);
    // Subtle lat/lon graticule
    for (let lo = 8; lo <= 20; lo += 2) {
      const x1 = toScreen(52, lo)[0];
      parts.push(`<line x1="${x1.toFixed(1)}" y1="0" x2="${x1.toFixed(1)}" y2="${h}" stroke="#dde3d2" stroke-width="1"/>`);
    }
    for (let la = 40; la <= 52; la += 2) {
      const y1 = toScreen(la, 14)[1];
      parts.push(`<line x1="0" y1="${y1.toFixed(1)}" x2="${w}" y2="${y1.toFixed(1)}" stroke="#dde3d2" stroke-width="1"/>`);
    }
    // Adriatic sea
    parts.push(`<polygon points="${polyAttr(VEC_ADRIATIC)}" fill="#bfe0f7" stroke="#7fb3d5" stroke-width="1.3"/>`);
    // Islands
    VEC_ISLANDS.forEach(isl => {
      parts.push(`<polygon points="${polyAttr(isl)}" fill="#eef2e6" stroke="#7fb3d5" stroke-width="1.1"/>`);
    });
    // Borders
    VEC_BORDERS.forEach(b => {
      parts.push(`<polyline points="${polyAttr(b)}" fill="none" stroke="#9aa5b1" stroke-width="1.4" stroke-dasharray="5,4"/>`);
    });
    // Reference cities (vector fallback)
    VEC_CITIES.forEach(([la, lo, name]) => {
      const [sx, sy] = toScreen(la, lo);
      if (sx < -40 || sx > w + 40 || sy < -20 || sy > h + 20) return;
      parts.push(`<circle cx="${sx.toFixed(1)}" cy="${sy.toFixed(1)}" r="2.8" fill="#64748b"/>`);
      parts.push(`<text x="${(sx + 5).toFixed(1)}" y="${(sy + 4).toFixed(1)}" font-size="11" font-weight="600" fill="#475569" stroke="#eef2e6" stroke-width="3" paint-order="stroke">${name}</text>`);
    });
    svgVec.innerHTML = parts.join('');
  }

  function drawBordersOverlay() {
    const w = el.clientWidth || 800, h = el.clientHeight || 520;
    svgBorders.setAttribute('viewBox', `0 0 ${w} ${h}`);
    if (!state.showBorders) { svgBorders.innerHTML = ''; return; }
    const parts = [];
    VEC_BORDERS.forEach(b => {
      const pts = polyAttr(b);
      parts.push(`<polyline points="${pts}" fill="none" stroke="#ffffff" stroke-width="5" stroke-opacity="0.88" stroke-linejoin="round" stroke-linecap="round"/>`);
      parts.push(`<polyline points="${pts}" fill="none" stroke="#be123c" stroke-width="2.6" stroke-dasharray="8,5" stroke-linejoin="round" stroke-linecap="round"/>`);
    });
    VEC_COUNTRIES.forEach(([la, lo, label]) => {
      const [sx, sy] = toScreen(la, lo);
      if (sx < -30 || sx > w + 30 || sy < -20 || sy > h + 20) return;
      const bw = label.length * 6.8 + 16;
      const bx = sx - bw / 2, by = sy - 10;
      parts.push(`<rect x="${bx.toFixed(1)}" y="${by.toFixed(1)}" width="${bw.toFixed(1)}" height="20" rx="10" fill="rgba(255,255,255,0.88)" stroke="#be123c" stroke-width="1.2"/>`);
      parts.push(`<text x="${sx.toFixed(1)}" y="${(sy + 4).toFixed(1)}" text-anchor="middle" font-size="10.5" font-weight="800" fill="#881337">${label}</text>`);
    });
    svgBorders.innerHTML = parts.join('');
  }

  function drawTiles() {
    const prov = TILE_PROVIDERS[state.provider];
    attribEl.textContent = prov.label;
    tilesEl.innerHTML = '';
    if (!prov.url) return;
    const w = el.clientWidth || 800, h = el.clientHeight || 520;
    const z = Math.round(state.zoom);
    const maxTile = Math.pow(2, z);
    const c = project(state.lat, state.lon, z);
    const x0 = Math.floor((c[0] - w / 2) / 256) - 0;
    const x1 = Math.floor((c[0] + w / 2) / 256) + 0;
    const y0 = Math.floor((c[1] - h / 2) / 256) - 0;
    const y1 = Math.floor((c[1] + h / 2) / 256) + 0;
    const frag = document.createDocumentFragment();
    for (let tx = x0; tx <= x1; tx++) {
      for (let ty = y0; ty <= y1; ty++) {
        if (ty < 0 || ty >= maxTile) continue;
        const wtx = ((tx % maxTile) + maxTile) % maxTile;
        const url = prov.url(z, wtx, ty);
        const img = document.createElement('img');
        img.alt = '';
        img.style.left = Math.round(w / 2 + tx * 256 - c[0]) + 'px';
        img.style.top = Math.round(h / 2 + ty * 256 - c[1]) + 'px';
        img.onerror = () => { img.remove(); };
        img.src = url;
        frag.appendChild(img);
      }
    }
    tilesEl.appendChild(frag);
  }

  function drawRoutes() {
    const w = el.clientWidth || 800, h = el.clientHeight || 520;
    svgRoutes.setAttribute('viewBox', `0 0 ${w} ${h}`);
    svgRoutes.innerHTML = '';
    const ns = 'http://www.w3.org/2000/svg';
    state.routes.forEach(r => {
      const pts = polyAttr(r.coords);
      // White halo for crispness
      const halo = document.createElementNS(ns, 'polyline');
      halo.setAttribute('points', pts);
      halo.setAttribute('fill', 'none');
      halo.setAttribute('stroke', '#ffffff');
      halo.setAttribute('stroke-opacity', '0.75');
      halo.setAttribute('stroke-width', (r.weight || 4) + 3);
      halo.setAttribute('stroke-linejoin', 'round');
      halo.setAttribute('stroke-linecap', 'round');
      svgRoutes.appendChild(halo);

      const line = document.createElementNS(ns, 'polyline');
      line.setAttribute('points', pts);
      line.setAttribute('fill', 'none');
      line.setAttribute('stroke', r.color);
      line.setAttribute('stroke-opacity', r.opacity ?? 0.88);
      line.setAttribute('stroke-width', r.weight || 4);
      line.setAttribute('stroke-linejoin', 'round');
      line.setAttribute('stroke-linecap', 'round');
      if (r.dash) line.setAttribute('stroke-dasharray', r.dash);
      svgRoutes.appendChild(line);

      if (r.tooltip || r.onClick) {
        const hit = document.createElementNS(ns, 'polyline');
        hit.setAttribute('points', pts);
        hit.setAttribute('fill', 'none');
        hit.setAttribute('stroke', 'transparent');
        hit.setAttribute('stroke-width', '14');
        hit.setAttribute('class', 'hit');
        hit.addEventListener('pointermove', ev => {
          if (!r.tooltip) return;
          const rect = el.getBoundingClientRect();
          tipEl.textContent = r.tooltip;
          tipEl.style.display = 'block';
          tipEl.style.left = Math.min(rect.width - 260, Math.max(8, ev.clientX - rect.left + 12)) + 'px';
          tipEl.style.top = Math.max(8, ev.clientY - rect.top - 30) + 'px';
        });
        hit.addEventListener('pointerleave', () => { tipEl.style.display = 'none'; });
        if (r.onClick) {
          hit.addEventListener('click', ev => {
            if (justDragged) return;
            ev.stopPropagation();
            r.onClick();
          });
        }
        svgRoutes.appendChild(hit);
      }
    });
  }

  function positionPopup() {
    if (!popupEl.classList.contains('open') || !activePopupCoord) return;
    const w = el.clientWidth || 800, h = el.clientHeight || 520;
    const [sx, sy] = toScreen(activePopupCoord[0], activePopupCoord[1]);
    const pw = Math.min(300, w - 24);
    const left = Math.max(12, Math.min(w - pw - 12, sx - pw / 2));
    const ph = popupEl.offsetHeight || 190;
    let top = sy - ph - 38;
    if (top < 12) top = sy + 14;
    top = Math.max(12, Math.min(h - ph - 12, top));
    popupEl.style.left = Math.round(left) + 'px';
    popupEl.style.top = Math.round(top) + 'px';
  }

  function hideHover() {
    hoverCardEl.classList.remove('open');
    hoverCardEl.innerHTML = '';
  }

  function showHover(m, sx, sy) {
    if (!m.hoverHtml) return;
    if (popupEl.classList.contains('open') && state.openId === m.id) return;
    hoverCardEl.innerHTML = m.hoverHtml;
    hoverCardEl.classList.add('open');
    const w = el.clientWidth || 800, h = el.clientHeight || 520;
    const cw = hoverCardEl.offsetWidth || 248;
    const ch = hoverCardEl.offsetHeight || 195;
    let left = sx + 22;
    if (left + cw > w - 10) left = sx - cw - 22;
    if (left < 10) left = Math.max(10, Math.min(w - cw - 10, sx - cw / 2));
    let top = sy - ch * 0.65;
    if (top < 10) top = 10;
    if (top + ch > h - 10) top = Math.max(10, h - ch - 10);
    hoverCardEl.style.left = Math.round(left) + 'px';
    hoverCardEl.style.top = Math.round(top) + 'px';
  }

  function drawMarkers() {
    const w = el.clientWidth || 800, h = el.clientHeight || 520;
    markersEl.innerHTML = '';
    const frag = document.createDocumentFragment();
    const placed = [];
    state.markers.forEach(m => {
      let [sx, sy] = toScreen(m.lat, m.lon);
      if (sx < -40 || sx > w + 40 || sy < -40 || sy > h + 40) return;
      // Gently fan out markers that would otherwise sit right on top of each other
      let ox = 0, oy = 0;
      for (let ring = 0; ring < 2; ring++) {
        const collision = placed.some(pt => Math.hypot((sx + ox) - pt[0], (sy + oy) - pt[1]) < 24);
        if (!collision) break;
        const rad = 24 + ring * 20;
        let found = false;
        for (let k = 0; k < 8; k++) {
          const ang = (k * Math.PI) / 4;
          const cx = Math.cos(ang) * rad, cy = Math.sin(ang) * rad;
          if (!placed.some(pt => Math.hypot((sx + cx) - pt[0], (sy + cy) - pt[1]) < 24)) {
            ox = cx; oy = cy; found = true; break;
          }
        }
        if (found) break;
      }
      const dx = sx + ox, dy = sy + oy;
      placed.push([dx, dy]);
      const btn = document.createElement('button');
      btn.type = 'button';
      btn.className = 'mk-btn' + (m.isAc ? ' is-ac' : '');
      btn.style.left = dx.toFixed(1) + 'px';
      btn.style.top = dy.toFixed(1) + 'px';
      btn.title = m.title || m.name || '';
      btn.innerHTML = m.html;
      btn.addEventListener('pointerenter', ev => {
        if (ev.pointerType === 'touch' || dragging) return;
        showHover(m, dx, dy);
      });
      btn.addEventListener('pointerleave', () => hideHover());
      btn.addEventListener('focus', () => showHover(m, dx, dy));
      btn.addEventListener('blur', () => hideHover());
      btn.addEventListener('click', ev => {
        ev.stopPropagation();
        hideHover();
        if (m.onClick) m.onClick();
        else if (m.popupHtml) api.openPopup(m.id, [m.lat, m.lon], m.popupHtml);
      });
      frag.appendChild(btn);
    });
    markersEl.appendChild(frag);
    positionPopup();
  }

  function draw() {
    drawVector();
    drawTiles();
    drawBordersOverlay();
    drawRoutes();
    drawMarkers();
  }

  const api = {
    setData(routes, markers, skipDraw) {
      state.routes = routes;
      state.markers = markers;
      if (!skipDraw) draw();
    },
    setProvider(p) {
      state.provider = TILE_PROVIDERS[p] ? p : 'esri';
      drawTiles();
    },
    setBorders(show) {
      state.showBorders = !!show;
      drawBordersOverlay();
    },
    setView(lat, lon, zoom) {
      state.lat = lat; state.lon = lon;
      state.zoom = Math.max(4, Math.min(16, Math.round(zoom)));
      draw();
    },
    fitBounds(coords, pad) {
      if (!coords || !coords.length) return;
      const w = el.clientWidth || 800, h = el.clientHeight || 520;
      const p = pad || 40;
      let minLa = 90, maxLa = -90, minLo = 180, maxLo = -180;
      coords.forEach(([la, lo]) => {
        if (la < minLa) minLa = la; if (la > maxLa) maxLa = la;
        if (lo < minLo) minLo = lo; if (lo > maxLo) maxLo = lo;
      });
      const cLat = (minLa + maxLa) / 2, cLon = (minLo + maxLo) / 2;
      let bestZ = 5;
      for (let z = 14; z >= 4; z--) {
        const a = project(maxLa, minLo, z);
        const b = project(minLa, maxLo, z);
        if (Math.abs(b[0] - a[0]) <= Math.max(120, w - 2 * p) && Math.abs(b[1] - a[1]) <= Math.max(120, h - 2 * p)) {
          bestZ = z; break;
        }
      }
      state.lat = cLat; state.lon = cLon; state.zoom = bestZ;
      draw();
    },
    openPopup(id, coord, html) {
      hideHover();
      state.openId = id;
      activePopupCoord = coord;
      popBody.innerHTML = html;
      popupEl.classList.add('open');
      if (window.syncPrefsUI) window.syncPrefsUI();
      positionPopup();
    },
    closePopup() {
      state.openId = null;
      activePopupCoord = null;
      popupEl.classList.remove('open');
    },
    destroy() {
      window.removeEventListener('resize', draw);
    }
  };

  popupEl.querySelector('.pop-close').addEventListener('click', () => api.closePopup());
  popupEl.addEventListener('pointerdown', e => e.stopPropagation());
  popupEl.addEventListener('click', e => e.stopPropagation());
  el.querySelectorAll('.map-zoom button').forEach(b => {
    b.addEventListener('click', e => {
      e.stopPropagation();
      const nz = Math.max(4, Math.min(16, state.zoom + parseInt(b.dataset.z, 10)));
      if (nz !== state.zoom) { state.zoom = nz; draw(); }
    });
  });
  el.addEventListener('pointerdown', e => {
    if (e.target.closest('.map-zoom') || e.target.closest('.map-popup') || e.target.closest('.mk-btn')) return;
    if (e.button !== 0 && e.pointerType === 'mouse') return;
    const c = project(state.lat, state.lon, state.zoom);
    dragStart = { x: e.clientX, y: e.clientY, cx: c[0], cy: c[1], pointerId: e.pointerId, moved: false };
    dragging = false;
  });
  el.addEventListener('pointermove', e => {
    if (!dragStart) return;
    const dx = e.clientX - dragStart.x, dy = e.clientY - dragStart.y;
    if (!dragStart.moved) {
      if (Math.hypot(dx, dy) <= 4) return;
      dragStart.moved = true;
      dragging = true;
      hideHover();
      el.classList.add('dragging');
      try { el.setPointerCapture(dragStart.pointerId); } catch (_) {}
    }
    const np = unproject(dragStart.cx - dx, dragStart.cy - dy, state.zoom);
    state.lat = Math.max(36, Math.min(56, np[0]));
    state.lon = Math.max(5, Math.min(25, np[1]));
    draw();
  });
  const endDrag = () => {
    if (dragStart && dragStart.moved) {
      justDragged = true;
      setTimeout(() => { justDragged = false; }, 60);
    }
    dragging = false;
    dragStart = null;
    el.classList.remove('dragging');
  };
  el.addEventListener('pointerup', endDrag);
  el.addEventListener('pointercancel', endDrag);
  el.addEventListener('wheel', e => {
    e.preventDefault();
    const nz = Math.max(4, Math.min(16, state.zoom + (e.deltaY < 0 ? 1 : -1)));
    if (nz !== state.zoom) { state.zoom = nz; draw(); }
  }, { passive: false });
  el.addEventListener('click', () => { if (!justDragged) api.closePopup(); });
  window.addEventListener('resize', draw);
  return api;
}
"""


VARIANT_CONTROLLER_JS = r"""
function escHtml(s) {
  return String(s || '').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
}
function xmlEsc(s) {
  return String(s || '').replace(/[<>&'"]/g, c => ({'<':'&lt;','>':'&gt;','&':'&amp;',"'":'&apos;','"':'&quot;'}[c]));
}

function mountVariantView(root, DATA, opts) {
  const syncHash = !(opts && opts.noHash);
  const mapEl = root.querySelector('.map-canvas');
  const mapSec = root.querySelector('.map-card');
  const status = root.querySelector('.status-text');
  const map = createMercatorMap(mapEl, { provider: 'esri' });

  function openTab(tabId) {
    root.querySelectorAll('.tabs [role="tab"]').forEach(btn => {
      const on = btn.dataset.tab === tabId;
      btn.setAttribute('aria-selected', on ? 'true' : 'false');
    });
    root.querySelectorAll('.tabpanel').forEach(panel => {
      panel.hidden = panel.dataset.panel !== tabId;
    });
    if (syncHash) {
      try { history.replaceState(null, '', '#' + tabId); } catch (e) {}
    }
  }
  root.querySelectorAll('.tabs [role="tab"]').forEach(btn => {
    btn.addEventListener('click', () => openTab(btn.dataset.tab));
  });
  if (syncHash) {
    const h = location.hash.replace('#', '');
    if (h) {
      const direct = root.querySelector('.tabpanel[data-panel="' + h + '"]');
      if (direct) openTab(h);
    }
  }

  function buildBookingHref(m, checkin, checkout, noRooms) {
    const p = new URLSearchParams();
    if (!m.bookingDirect) p.append('ss', m.bookingQ || m.name);
    p.append('checkin', checkin);
    p.append('checkout', checkout);
    p.append('group_adults', '4');
    p.append('group_children', '4');
    p.append('age', '13'); p.append('age', '13'); p.append('age', '14'); p.append('age', '14');
    p.append('no_rooms', String(noRooms));
    p.append('selected_currency', 'EUR');
    if (m.bookingDirect) {
      const sep = m.bookingDirect.includes('?') ? '&' : '?';
      return m.bookingDirect + sep + p.toString();
    }
    return 'https://www.booking.com/searchresults.html?' + p.toString();
  }
  function buildBookingRegionHref(q, checkin, checkout, noRooms) {
    const p = new URLSearchParams();
    p.append('ss', q);
    p.append('checkin', checkin);
    p.append('checkout', checkout);
    p.append('group_adults', '4');
    p.append('group_children', '4');
    p.append('age', '13'); p.append('age', '13'); p.append('age', '14'); p.append('age', '14');
    p.append('no_rooms', String(noRooms));
    p.append('selected_currency', 'EUR');
    return 'https://www.booking.com/searchresults.html?' + p.toString();
  }
  function buildAirbnbHref(slug, checkin, checkout) {
    const p = new URLSearchParams({ checkin, checkout, adults: '4', children: '4' });
    return 'https://www.airbnb.cz/s/' + encodeURIComponent(slug) + '/homes?' + p.toString();
  }
  function buildHoliduHref(slug, checkin, checkout) {
    const p = new URLSearchParams({ checkin, checkout, adults: '4', children: '4', childrenAges: '13,13,14,14' });
    return 'https://www.holidu.com/s/' + encodeURIComponent(slug) + '?' + p.toString();
  }

  let photoPins = true;

  function imgTag(cls, m) {
    const src = m.photoUrl || m.thumb;
    if (!src) return '';
    const fb = (m.photoUrl && m.thumb) ? ` data-fb="${escHtml(m.thumb)}" onerror="this.onerror=null;if(this.dataset.fb)this.src=this.dataset.fb;"` : '';
    const ref = m.photoUrl ? ' referrerpolicy="no-referrer"' : '';
    return `<img class="${cls}" src="${escHtml(src)}" alt="${escHtml(m.name)}"${ref}${fb}>`;
  }

  function pinHtml(m) {
    const imgSrc = m.photoUrl || m.thumb;
    if (photoPins && imgSrc) {
      const cls = (m.cat === 'z1' || m.cat === 'z2') ? 'pp-ac' : ((m.cat === 'praha' || m.cat === 'priroda' || m.cat === 'more') ? 'pp-sm' : '');
      const fb = (m.photoUrl && m.thumb) ? ` data-fb="${escHtml(m.thumb)}" onerror="this.onerror=null;if(this.dataset.fb)this.src=this.dataset.fb;"` : '';
      const ref = m.photoUrl ? ' referrerpolicy="no-referrer"' : '';
      return `<div class="pin-photo ${cls}" style="border-color:${m.color}"><img src="${escHtml(imgSrc)}" alt=""${ref}${fb}><span class="pp-em">${m.emoji}</span></div>`;
    }
    const sm = (m.cat === 'praha' || m.cat === 'priroda' || m.cat === 'more') ? ' pin-sm' : '';
    return `<div class="pin${sm}" style="background:${m.color}"><span>${m.emoji}</span></div>`;
  }

  function makeHoverHtml(m) {
    const thumb = imgTag('hc-img', m);
    const avail = m.availBadge ? `<div class="hc-avail${m.availBadge.startsWith('⏳') ? ' pending' : ''}">${escHtml(m.availBadge)}</div>` : '';
    const metaParts = [];
    if (m.place) metaParts.push(m.place);
    if (m.price) metaParts.push(m.price);
    if (m.cat !== 'z1' && m.cat !== 'z2' && m.cat !== 'praha' && m.days && m.days.length) {
      metaParts.push(m.days.map(d => 'Den ' + d).join(', '));
    }
    return `
      ${thumb}
      <div class="hc-body">
        <span class="pop-cat" style="background:${m.color};font-size:10px;padding:1px 6px;">${m.emoji} ${escHtml(m.catLabel)}</span>${m.localTip ? ' <span class="pop-cat" style="background:#0f766e;font-size:10px;padding:1px 6px;">🌿 Místní tip</span>' : ''}
        <div class="hc-title">${escHtml(m.name)}</div>
        ${avail}
        ${metaParts.length ? `<div class="hc-meta">${escHtml(metaParts.join(' · '))}</div>` : ''}
        <div class="hc-desc">${escHtml(m.desc)}</div>
        <div class="hc-foot">Klikni pro odkazy a detail →</div>
      </div>`;
  }

  function makePopupHtml(m) {
    const metaParts = [];
    if (m.place) metaParts.push(m.place);
    if (m.price) metaParts.push(m.price);
    if (m.age) metaParts.push(m.age);
    const links = [];
    if (m.booking) links.push(`<a class="bk" href="${escHtml(m.booking)}" target="_blank" rel="noopener">Booking 2027</a>`);
    if (m.airbnb) links.push(`<a class="ab" href="${escHtml(m.airbnb)}" target="_blank" rel="noopener">Airbnb oblast</a>`);
    if (m.holidu) links.push(`<a href="${escHtml(m.holidu)}" target="_blank" rel="noopener">Holidu oblast</a>`);
    if (m.url) links.push(`<a href="${escHtml(m.url)}" target="_blank" rel="noopener">${escHtml(m.urlLabel || 'Web')}</a>`);
    links.push(`<a href="${escHtml(m.mapycz)}" target="_blank" rel="noopener">Mapy.cz</a>`);
    links.push(`<a href="${escHtml(m.gmaps)}" target="_blank" rel="noopener">Google Maps</a>`);
    const days = (m.cat === 'z1' || m.cat === 'z2' || m.cat === 'praha') ? '' : `<div class="pop-meta">🗓️ ${m.days.map(d => 'Den ' + d).join(', ')}</div>`;
    const thumbHtml = imgTag('pop-thumb', m);
    const srcNote = m.photoUrl ? '<div class="pop-src">📷 Oficiální web ubytování (záloha: Wikimedia)</div>' : (m.thumb ? '<div class="pop-src">🗺️ Foto: Wikimedia Commons (CC BY-SA)</div>' : '');
    const availHtml = m.availBadge ? `<div class="pop-avail${m.availBadge.startsWith('⏳') ? ' pending' : ''}">${escHtml(m.availBadge)}</div>` : '';
    const rateHtml = m.cat === 'praha' ? '' : (window.renderRateBoxHtml ? window.renderRateBoxHtml((m.cat === 'z1' || m.cat === 'z2') ? 'accom' : 'poi', m.id, true) : '');
    return `
      ${thumbHtml}
      ${srcNote}
      <span class="pop-cat" style="background:${m.color}">${m.emoji} ${escHtml(m.catLabel)}</span>${m.localTip ? ' <span class="pop-cat" style="background:#0f766e;margin-left:4px;">🌿 Místní tip</span>' : ''}
      <div class="pop-title">${escHtml(m.name)}</div>
      ${availHtml}
      ${metaParts.length ? `<div class="pop-meta">${escHtml(metaParts.join(' · '))}</div>` : ''}
      ${days}
      <div class="pop-desc">${escHtml(m.desc)}</div>
      ${rateHtml}
      <div class="pop-links">${links.join('')}</div>`;
  }

  const markerById = {};
  DATA.markers.forEach(m => { markerById[m.id] = m; });

  let activeCat = 'all';
  let activeDay = 'all';

  function render(fitMode) {
    const routesToShow = [];
    const markersToShow = [];
    const boundsPts = [];

    DATA.routes.forEach(r => {
      const show = activeDay === 'all' ? !r.longTrip || fitMode === 'prague' : r.day === activeDay;
      if (!show) return;
      routesToShow.push({
        coords: r.coords,
        color: r.color,
        weight: activeDay === 'all' ? (r.longTrip ? 3 : 3.5) : 5,
        opacity: activeDay === 'all' ? (r.longTrip ? 0.72 : 0.8) : 0.95,
        dash: r.longTrip ? '8,7' : null,
        tooltip: `Den ${r.day} (${r.date}): ${r.title} · ${r.km} km · ~${r.dur}`
      });
      if (activeDay !== 'all' || fitMode === 'prague') r.coords.forEach(c => boundsPts.push(c));
    });

    DATA.markers.forEach(m => {
      const catOk = activeCat === 'all' ||
        (activeCat === 'accom' && (m.cat === 'z1' || m.cat === 'z2')) ||
        (activeCat === 'local' && !!m.localTip) ||
        m.cat === activeCat;
      const dayOk = activeDay === 'all' || m.days.includes(activeDay);
      if (activeDay === 'all' && m.cat === 'praha' && fitMode !== 'prague') return;
      if (catOk && dayOk) {
        markersToShow.push({
          id: m.id, lat: m.lat, lon: m.lon, title: m.name, isAc: (m.cat === 'z1' || m.cat === 'z2'),
          html: pinHtml(m), hoverHtml: makeHoverHtml(m), popupHtml: makePopupHtml(m)
        });
        if (activeDay !== 'all' || fitMode === 'prague' || m.cat !== 'praha') boundsPts.push([m.lat, m.lon]);
      }
    });

    map.setData(routesToShow, markersToShow, fitMode === 'prague' || fitMode === 'region' || fitMode === 'day');

    if (fitMode === 'prague') {
      map.fitBounds(boundsPts, 38);
      status.textContent = 'Zobrazena celá trasa z Prahy a zpět (čárkovaně dálkové přesuny).';
    } else if (fitMode === 'region') {
      const regPts = DATA.markers.filter(m => m.cat !== 'praha').map(m => [m.lat, m.lon]);
      map.fitBounds(regPts, 48);
      status.textContent = `Zobrazen region (${markersToShow.length} bodů). Klikni na špendlík pro odkazy.`;
    } else if (fitMode === 'day') {
      const rd = DATA.routes.find(r => r.day === activeDay);
      if (boundsPts.length) map.fitBounds(boundsPts, 56);
      if (rd) status.textContent = `Den ${rd.day} (${rd.date}): ${rd.title} — ${rd.km} km · ~${rd.dur} (${markersToShow.length} bodů).`;
    } else {
      status.textContent = `Filtr: zobrazeno ${markersToShow.length} bodů.`;
    }
  }

  root.querySelectorAll('[data-prov]').forEach(btn => {
    btn.addEventListener('click', () => {
      root.querySelectorAll('[data-prov]').forEach(b => b.classList.toggle('active', b === btn));
      map.setProvider(btn.dataset.prov);
    });
  });
  let bordersOn = true;
  root.querySelector('.btn-borders').addEventListener('click', e => {
    bordersOn = !bordersOn;
    e.currentTarget.classList.toggle('active', bordersOn);
    map.setBorders(bordersOn);
  });
  const btnPhotopins = root.querySelector('.btn-photopins');
  if (btnPhotopins) {
    btnPhotopins.addEventListener('click', e => {
      photoPins = !photoPins;
      e.currentTarget.classList.toggle('active', photoPins);
      e.currentTarget.textContent = photoPins ? '🖼️ Fotopiny' : '📍 Ikony';
      render(null);
    });
  }

  // On-demand availability bar updater (syncs Booking/Airbnb/Holidu links across bar, cards, and map markers)
  root.querySelectorAll('.avail-bar').forEach(bar => {
    const zone = bar.dataset.zone;
    const regQ = bar.dataset.regionQ;
    const regSlug = bar.dataset.regionSlug;
    const inEl = bar.querySelector('[data-avail-in]');
    const outEl = bar.querySelector('[data-avail-out]');
    const rmEl = bar.querySelector('[data-avail-rooms]');
    const bkReg = bar.querySelector('[data-avail-bk]');
    const abReg = bar.querySelector('[data-avail-ab]');
    const hoReg = bar.querySelector('[data-avail-ho]');
    function syncZoneLinks() {
      const ci = inEl.value;
      const co = outEl.value;
      const nr = parseInt(rmEl.value, 10) || 1;
      if (!ci || !co || co <= ci) return;
      if (bkReg) bkReg.href = buildBookingRegionHref(regQ, ci, co, nr);
      if (abReg) abReg.href = buildAirbnbHref(regSlug, ci, co);
      if (hoReg) hoReg.href = buildHoliduHref(regSlug, ci, co);
      root.querySelectorAll(`.ac-card.${zone} a.bk`).forEach(a => {
        const cardId = a.dataset.acId;
        const m = markerById[cardId];
        if (!m) return;
        const effRooms = m.roomsOverride ? nr : nr;
        a.href = buildBookingHref(m, ci, co, effRooms);
        m.booking = a.href;
        m.airbnb = buildAirbnbHref(regSlug, ci, co);
        m.holidu = buildHoliduHref(regSlug, ci, co);
      });
    }
    inEl.addEventListener('change', syncZoneLinks);
    outEl.addEventListener('change', syncZoneLinks);
    rmEl.addEventListener('change', syncZoneLinks);
  });

  root.querySelectorAll('[data-cat]').forEach(btn => {
    btn.addEventListener('click', () => {
      activeCat = btn.dataset.cat;
      root.querySelectorAll('[data-cat]').forEach(b => b.classList.toggle('active', b === btn));
      render(null);
    });
  });
  root.querySelectorAll('[data-day]').forEach(btn => {
    btn.addEventListener('click', () => {
      activeDay = btn.dataset.day === 'all' ? 'all' : parseInt(btn.dataset.day, 10);
      root.querySelectorAll('[data-day]').forEach(b => b.classList.toggle('active', b === btn));
      render(activeDay === 'all' ? 'region' : 'day');
    });
  });
  root.querySelector('.btn-region').addEventListener('click', () => {
    activeDay = 'all';
    root.querySelectorAll('[data-day]').forEach(b => b.classList.toggle('active', b.dataset.day === 'all'));
    map.closePopup();
    render('region');
  });
  root.querySelector('.btn-prague').addEventListener('click', () => {
    activeDay = 'all'; activeCat = 'all';
    root.querySelectorAll('[data-day]').forEach(b => b.classList.toggle('active', b.dataset.day === 'all'));
    root.querySelectorAll('[data-cat]').forEach(b => b.classList.toggle('active', b.dataset.cat === 'all'));
    map.closePopup();
    render('prague');
  });

  function focusMarker(id) {
    const m = markerById[id];
    if (!m) return;
    activeCat = 'all'; activeDay = 'all';
    root.querySelectorAll('[data-cat]').forEach(b => b.classList.toggle('active', b.dataset.cat === 'all'));
    root.querySelectorAll('[data-day]').forEach(b => b.classList.toggle('active', b.dataset.day === 'all'));
    render(null);
    mapSec.scrollIntoView({ behavior: 'smooth', block: 'start' });
    setTimeout(() => {
      map.setView(m.lat, m.lon, 11);
      map.openPopup(m.id, [m.lat, m.lon], makePopupHtml(m));
    }, 240);
  }
  root.querySelectorAll('[data-focus]').forEach(el => el.addEventListener('click', () => focusMarker(el.dataset.focus)));
  root.querySelectorAll('[data-day-btn]').forEach(el => {
    el.addEventListener('click', () => {
      const d = parseInt(el.dataset.dayBtn, 10);
      activeDay = d; activeCat = 'all';
      root.querySelectorAll('[data-cat]').forEach(b => b.classList.toggle('active', b.dataset.cat === 'all'));
      root.querySelectorAll('[data-day]').forEach(b => b.classList.toggle('active', parseInt(b.dataset.day, 10) === d));
      mapSec.scrollIntoView({ behavior: 'smooth', block: 'start' });
      setTimeout(() => render('day'), 180);
    });
  });

  root.querySelector('.btn-kml').addEventListener('click', () => {
    const parts = [
      '<?xml version="1.0" encoding="UTF-8"?>',
      '<kml xmlns="http://www.opengis.net/kml/2.2"><Document>',
      `<name>${xmlEsc(DATA.title)}</name>`,
      '<Folder><name>Ubytování a místa</name>',
    ];
    DATA.markers.forEach(m => {
      const desc = [m.catLabel, m.place, m.price, m.age, m.desc, m.booking ? 'Booking: ' + m.booking : '', m.url ? 'Web: ' + m.url : ''].filter(Boolean).join('\n');
      parts.push(`<Placemark><name>${xmlEsc(m.emoji + ' ' + m.name)}</name><description>${xmlEsc(desc)}</description><Point><coordinates>${m.lon},${m.lat},0</coordinates></Point></Placemark>`);
    });
    parts.push('</Folder><Folder><name>Trasy autem</name>');
    DATA.routes.forEach(r => {
      const coordText = r.coords.map(c => `${c[1]},${c[0]},0`).join(' ');
      parts.push(`<Placemark><name>${xmlEsc('Den ' + r.day + ' (' + r.date + '): ' + r.title + ' - ' + r.km + ' km')}</name><description>${xmlEsc(r.plan)}</description><LineString><tessellate>1</tessellate><coordinates>${coordText}</coordinates></LineString></Placemark>`);
    });
    parts.push('</Folder></Document></kml>');
    const blob = new Blob([parts.join('\n')], { type: 'application/vnd.google-earth.kml+xml;charset=utf-8' });
    const a = document.createElement('a');
    a.href = URL.createObjectURL(blob);
    a.download = DATA.fileSlug + '.kml';
    document.body.appendChild(a);
    a.click();
    setTimeout(() => { URL.revokeObjectURL(a.href); a.remove(); }, 500);
  });

  render('region');
  if (window.syncPrefsUI) window.syncPrefsUI();
  return () => map.destroy();
}
"""


def render_rate_box_html(item_type: str, item_id: str, compact: bool = False, inline: bool = False) -> str:
    cls = "rate-box"
    if compact:
        cls += " compact"
    if inline:
        cls += " inline"
    stars = "".join(
        f'<button type="button" class="rate-star" data-star="{i}" aria-label="{i} z 5 hvězdiček" title="{i}/5">★</button>'
        for i in range(1, 6)
    )
    return (
        f'<div class="{cls}" data-rate-type="{esc(item_type)}" data-rate-id="{esc(item_id)}">'
        f'<button type="button" class="rate-like" aria-pressed="false">🤍 Líbí se</button>'
        f'<span class="rate-stars" role="group" aria-label="Hodnocení 1 až 5 hvězdiček">{stars}</span>'
        f'<input type="text" class="rate-note" placeholder="Krátká poznámka (proč se líbí / co ověřit)..." maxlength="140">'
        f'</div>'
    )


def build_prefs_catalog() -> dict:
    variants_map: dict = {}
    accoms_map: dict = {}
    pois_map: dict = {}
    for v in VARIANTS:
        z1_dates = v.get("z1_dates", ("2027-07-18", "2027-07-24"))
        z2_dates = v.get("z2_dates", ("2027-07-24", "2027-07-27"))
        z1_def_rooms = default_zone_rooms(v, "z1")
        z2_def_rooms = default_zone_rooms(v, "z2")
        variants_map[v["id"]] = {
            "id": v["id"],
            "short_title": v["short_title"],
            "title": v["title"],
            "country": v["country"],
            "budget_stay_total": v["budget_stay_total"],
        }
        for ac in v["accommodations"]:
            z = ac["zone"]
            dates = z1_dates if z == "z1" else z2_dates
            nr = ac.get("rooms", z1_def_rooms if z == "z1" else z2_def_rooms)
            accoms_map[ac["id"]] = {
                "id": ac["id"],
                "variant_id": v["id"],
                "variant_title": v["short_title"],
                "zone": z,
                "dates": [dates[0], dates[1]],
                "name": ac["name"],
                "place": ac["place"],
                "price": ac["price"],
                "booking_url": booking_url(ac["booking_q"], z, z1_dates, z2_dates, no_rooms=nr, direct_url=ac.get("booking_direct")),
                "official_url": ac["url"],
                "avail_badge": ac.get("avail_badge"),
            }
        for p in v["pois"]:
            pois_map[p["id"]] = {
                "id": p["id"],
                "variant_id": v["id"],
                "variant_title": v["short_title"],
                "cat": p["cat"],
                "name": p["name"],
                "days": p["days"],
                "price": p["price"],
            }
    si_zone_map = {z["id"]: z for z in SI_MOUNTAIN_ZONES}
    for ac in SI_MOUNTAIN_ACCOMMODATIONS:
        z = si_zone_map[ac["subregion"]]
        czk = round(ac["price_eur"] * SI_EUR_CZK)
        avail_badge = (
            f"✅ Volné 18.–23. 7. 2027 · {ac['price_eur']} € (~{czk:,} Kč)".replace(",", " ")
            if ac["status"] == "available"
            else f"⏳ Kalendář 07/2027 neotevřen · orient. ~{ac['price_eur']} € (~{czk:,} Kč)".replace(",", " ")
        )
        bk_url = booking_url_7(ac["booking_q"], SI_CHECKIN, SI_CHECKOUT, no_rooms=ac["rooms"], direct_url=ac["booking_direct"]) if (ac["booking_direct"] or ac["booking_q"]) else None
        accoms_map[ac["id"]] = {
            "id": ac["id"],
            "variant_id": "si_hory",
            "variant_title": f"🇸🇮 Hory SI · {z['name']}",
            "zone": ac["subregion"],
            "dates": [SI_CHECKIN, SI_CHECKOUT],
            "name": ac["name"],
            "place": ac["place"],
            "price": f"{ac['price_eur']} € (~{czk:,} Kč) / 5 nocí".replace(",", " "),
            "booking_url": bk_url,
            "official_url": ac["url"] or ac["airbnb_url"],
            "avail_badge": avail_badge,
        }
    return {
        "variants": variants_map,
        "accommodations": accoms_map,
        "pois": pois_map,
    }


PREFS_JS = r"""
(function initPrefsSystem() {
  const STORE_KEY = 'dovolena2027_prefs_v1';

  function loadPrefs() {
    try {
      const raw = localStorage.getItem(STORE_KEY);
      if (raw) {
        const obj = JSON.parse(raw);
        if (obj && typeof obj === 'object' && obj.items && typeof obj.items === 'object') {
          return { items: obj.items, globalNote: typeof obj.globalNote === 'string' ? obj.globalNote : '' };
        }
      }
    } catch (_) {}
    return { items: {}, globalNote: '' };
  }

  let prefs = loadPrefs();
  function savePrefs() {
    try { localStorage.setItem(STORE_KEY, JSON.stringify(prefs)); } catch (_) {}
  }

  function escP(s) {
    return String(s || '').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
  }

  window.renderRateBoxHtml = function(type, id, compact) {
    let stars = '';
    for (let i = 1; i <= 5; i++) {
      stars += `<button type="button" class="rate-star" data-star="${i}" aria-label="${i} z 5 hvězdiček" title="${i}/5">★</button>`;
    }
    return `<div class="rate-box${compact ? ' compact' : ''}" data-rate-type="${escP(type)}" data-rate-id="${escP(id)}">`
      + `<button type="button" class="rate-like" aria-pressed="false">🤍 Líbí se</button>`
      + `<span class="rate-stars" role="group" aria-label="Hodnocení 1 až 5 hvězdiček">${stars}</span>`
      + `<input type="text" class="rate-note" placeholder="Krátká poznámka (proč se líbí / co ověřit)..." maxlength="140">`
      + `</div>`;
  };

  function getCatalogEntry(type, id) {
    if (typeof PREFS_CATALOG === 'undefined') return null;
    if (type === 'variant') return PREFS_CATALOG.variants[id] || null;
    if (type === 'accom') return PREFS_CATALOG.accommodations[id] || null;
    if (type === 'poi') return PREFS_CATALOG.pois[id] || null;
    return null;
  }

  function buildExportPayload() {
    const vars = [], accs = [], pois = [];
    Object.keys(prefs.items).forEach(id => {
      const st = prefs.items[id];
      if (!st || !st.liked) return;
      const meta = getCatalogEntry(st.type, id) || { id };
      const rec = Object.assign({}, meta, {
        stars: Number(st.stars) || 0,
        note: (st.note || '').trim(),
      });
      if (st.type === 'variant') vars.push(rec);
      else if (st.type === 'accom') accs.push(rec);
      else if (st.type === 'poi') pois.push(rec);
    });
    const byStars = (a, b) => (b.stars - a.stars) || String(a.name || a.short_title || '').localeCompare(String(b.name || b.short_title || ''), 'cs');
    vars.sort(byStars);
    accs.sort(byStars);
    pois.sort(byStars);
    return {
      schema: 'dovolena-2027-vyber-v1',
      exported_at: new Date().toISOString(),
      trip_dates: { start: '2027-07-18', end: '2027-07-27', guests: '4 dospělí + 4 děti (13, 13, 14, 14)' },
      global_note: (prefs.globalNote || '').trim(),
      summary: {
        total_selected: vars.length + accs.length + pois.length,
        variants_count: vars.length,
        accommodations_count: accs.length,
        pois_count: pois.length,
      },
      variants: vars,
      accommodations: accs,
      pois: pois,
    };
  }

  const fab = document.createElement('button');
  fab.id = 'prefs-fab';
  fab.type = 'button';
  fab.textContent = '⭐ Výběr (0)';
  document.body.appendChild(fab);

  const modal = document.createElement('div');
  modal.id = 'prefs-modal';
  modal.setAttribute('role', 'dialog');
  modal.setAttribute('aria-modal', 'true');
  modal.setAttribute('aria-label', 'Náš výběr pro finální vyhledávání');
  modal.innerHTML = `
    <div class="prefs-dialog">
      <div class="prefs-head">
        <h3>⭐ Náš výběr pro finální vyhledávání</h3>
        <button type="button" class="prefs-close" aria-label="Zavřít">×</button>
      </div>
      <div class="prefs-body">
        <div class="prefs-global">
          <label for="prefs-global-note">Společná poznámka pro agenta (rozpočet, bazén, vzdálenost, co preferujeme...)</label>
          <textarea id="prefs-global-note" placeholder="Např.: Nejraději varianta B nebo 2, bazén nebo vířivka, do 45 tis. Kč celkem..."></textarea>
        </div>
        <div id="prefs-list"></div>
      </div>
      <div class="prefs-foot">
        <button type="button" class="btn primary" id="prefs-download">⬇️ Stáhnout JSON pro agenta</button>
        <button type="button" class="btn" id="prefs-copy">📋 Kopírovat JSON</button>
        <label class="btn" style="cursor:pointer;">⬆️ Načíst JSON<input type="file" id="prefs-import" accept=".json,application/json" style="display:none;"></label>
        <span class="prefs-msg" id="prefs-msg"></span>
        <button type="button" class="btn danger" id="prefs-clear">🗑️ Vymazat výběr</button>
      </div>
    </div>`;
  document.body.appendChild(modal);

  const globalNoteEl = modal.querySelector('#prefs-global-note');
  const listEl = modal.querySelector('#prefs-list');
  const msgEl = modal.querySelector('#prefs-msg');

  function showMsg(txt) {
    msgEl.textContent = txt;
    setTimeout(() => { if (msgEl.textContent === txt) msgEl.textContent = ''; }, 3500);
  }

  function renderModalList() {
    const data = buildExportPayload();
    if (document.activeElement !== globalNoteEl) {
      globalNoteEl.value = prefs.globalNote || '';
    }
    if (data.summary.total_selected === 0) {
      listEl.innerHTML = '<div class="prefs-empty">Zatím není nic vybráno.<br>U jakékoli <strong>varianty</strong>, <strong>ubytování</strong>, <strong>výletního místa</strong> nebo přímo v <strong>popupu na mapě</strong> klikni na <em>🤍 Líbí se</em> nebo vyber <em>★ 1–5 hvězdiček</em>.</div>';
      return;
    }
    function renderGroup(title, arr, type) {
      if (!arr.length) return '';
      const itemsHtml = arr.map(it => {
        const label = type === 'variant' ? (it.short_title || it.title || it.id) : (it.name || it.id);
        let sub = '';
        if (type === 'variant') sub = [it.country, it.budget_stay_total].filter(Boolean).join(' · ');
        else if (type === 'accom') sub = [it.variant_title, it.place, it.price].filter(Boolean).join(' · ');
        else sub = [it.variant_title, (it.days && it.days.length ? it.days.map(d => 'Den ' + d).join(', ') : ''), it.price].filter(Boolean).join(' · ');
        let starsHtml = '';
        for (let i = 1; i <= 5; i++) {
          starsHtml += `<button type="button" class="rate-star${i <= it.stars ? ' on' : ''}" data-modal-rate="${i}" data-id="${escP(it.id)}" data-type="${type}" aria-label="${i} z 5">★</button>`;
        }
        const noteHtml = it.note ? `<span class="prefs-item-note">📝 ${escP(it.note)}</span>` : '';
        return `<div class="prefs-item">`
          + `<div class="prefs-item-info"><strong>${escP(label)}</strong><small>${escP(sub)}</small>${noteHtml}</div>`
          + `<div class="prefs-item-actions"><span class="rate-stars">${starsHtml}</span>`
          + `<button type="button" class="prefs-del" data-modal-del="${escP(it.id)}" title="Odebrat">×</button></div>`
          + `</div>`;
      }).join('');
      return `<div class="prefs-group"><h4>${title} (${arr.length})</h4>${itemsHtml}</div>`;
    }
    listEl.innerHTML =
      renderGroup('Varianty', data.variants, 'variant') +
      renderGroup('Ubytování', data.accommodations, 'accom') +
      renderGroup('Výletní místa', data.pois, 'poi');
  }

  function syncPrefsUI() {
    let count = 0;
    Object.keys(prefs.items).forEach(k => { if (prefs.items[k] && prefs.items[k].liked) count++; });
    fab.classList.toggle('has-items', count > 0);
    fab.textContent = count > 0 ? `⭐ Výběr (${count}) · Export JSON` : '⭐ Výběr (0)';

    document.querySelectorAll('.rate-box[data-rate-id]').forEach(box => {
      const id = box.dataset.rateId;
      const st = prefs.items[id];
      const liked = !!(st && st.liked);
      const stars = liked ? (Number(st.stars) || 0) : 0;
      box.classList.toggle('is-liked', liked);
      const likeBtn = box.querySelector('.rate-like');
      if (likeBtn) {
        likeBtn.classList.toggle('active', liked);
        likeBtn.setAttribute('aria-pressed', liked ? 'true' : 'false');
        likeBtn.textContent = liked ? (stars > 0 ? `❤️ ${stars}/5` : '❤️ Vybráno') : '🤍 Líbí se';
      }
      box.querySelectorAll('.rate-star').forEach(sb => {
        sb.classList.toggle('on', parseInt(sb.dataset.star, 10) <= stars);
      });
      const noteEl = box.querySelector('.rate-note');
      if (noteEl && document.activeElement !== noteEl) {
        noteEl.value = liked ? (st.note || '') : '';
      }
      const card = box.closest('.ac-card, .var-card, tr');
      if (card) card.classList.toggle('is-liked', liked);
    });

    if (modal.classList.contains('open')) {
      renderModalList();
    }
  }
  window.syncPrefsUI = syncPrefsUI;

  document.addEventListener('click', e => {
    const likeBtn = e.target.closest('.rate-like');
    if (likeBtn) {
      e.stopPropagation();
      const box = likeBtn.closest('.rate-box');
      if (!box) return;
      const id = box.dataset.rateId, type = box.dataset.rateType;
      if (prefs.items[id] && prefs.items[id].liked) {
        delete prefs.items[id];
      } else {
        prefs.items[id] = { type, liked: true, stars: 0, note: '' };
      }
      savePrefs();
      syncPrefsUI();
      return;
    }

    const starBtn = e.target.closest('.rate-box .rate-star');
    if (starBtn) {
      e.stopPropagation();
      const box = starBtn.closest('.rate-box');
      if (!box) return;
      const id = box.dataset.rateId, type = box.dataset.rateType;
      const n = parseInt(starBtn.dataset.star, 10);
      const cur = prefs.items[id];
      if (cur && cur.liked && cur.stars === n) {
        cur.stars = 0;
      } else {
        prefs.items[id] = { type, liked: true, stars: n, note: cur ? (cur.note || '') : '' };
      }
      savePrefs();
      syncPrefsUI();
      return;
    }

    const modalStar = e.target.closest('[data-modal-rate]');
    if (modalStar) {
      const id = modalStar.dataset.id, type = modalStar.dataset.type;
      const n = parseInt(modalStar.dataset.modalRate, 10);
      const cur = prefs.items[id] || { type, liked: true, stars: 0, note: '' };
      cur.liked = true;
      cur.stars = (cur.stars === n) ? 0 : n;
      prefs.items[id] = cur;
      savePrefs();
      syncPrefsUI();
      return;
    }

    const delBtn = e.target.closest('[data-modal-del]');
    if (delBtn) {
      e.stopPropagation();
      delete prefs.items[delBtn.dataset.modalDel];
      savePrefs();
      syncPrefsUI();
      return;
    }
  }, true);

  document.addEventListener('input', e => {
    const noteEl = e.target.closest('.rate-note');
    if (noteEl) {
      const box = noteEl.closest('.rate-box');
      if (!box) return;
      const id = box.dataset.rateId, type = box.dataset.rateType;
      if (!prefs.items[id]) prefs.items[id] = { type, liked: true, stars: 0, note: '' };
      prefs.items[id].note = noteEl.value;
      savePrefs();
    }
  });

  globalNoteEl.addEventListener('input', () => {
    prefs.globalNote = globalNoteEl.value;
    savePrefs();
  });

  fab.addEventListener('click', () => {
    modal.classList.add('open');
    renderModalList();
  });
  modal.querySelector('.prefs-close').addEventListener('click', () => modal.classList.remove('open'));
  modal.addEventListener('click', e => { if (e.target === modal) modal.classList.remove('open'); });
  document.addEventListener('keydown', e => { if (e.key === 'Escape' && modal.classList.contains('open')) modal.classList.remove('open'); });

  modal.querySelector('#prefs-download').addEventListener('click', () => {
    const json = JSON.stringify(buildExportPayload(), null, 2);
    const blob = new Blob([json], { type: 'application/json;charset=utf-8' });
    const a = document.createElement('a');
    a.href = URL.createObjectURL(blob);
    a.download = 'dovolena-2027-vyber.json';
    document.body.appendChild(a);
    a.click();
    setTimeout(() => { URL.revokeObjectURL(a.href); a.remove(); }, 500);
    showMsg('✅ Staženo dovolena-2027-vyber.json');
  });

  modal.querySelector('#prefs-copy').addEventListener('click', async () => {
    const json = JSON.stringify(buildExportPayload(), null, 2);
    try {
      await navigator.clipboard.writeText(json);
      showMsg('✅ Zkopírováno! Vlož do chatu.');
    } catch (_) {
      const ta = document.createElement('textarea');
      ta.value = json;
      ta.style.position = 'fixed';
      ta.style.opacity = '0';
      document.body.appendChild(ta);
      ta.select();
      try { document.execCommand('copy'); showMsg('✅ Zkopírováno! Vlož do chatu.'); } catch (__) { showMsg('⚠️ Použij tlačítko Stáhnout JSON'); }
      ta.remove();
    }
  });

  modal.querySelector('#prefs-import').addEventListener('change', e => {
    const file = e.target.files && e.target.files[0];
    if (!file) return;
    const reader = new FileReader();
    reader.onload = () => {
      try {
        const data = JSON.parse(String(reader.result || '{}'));
        let added = 0;
        if (typeof data.global_note === 'string') prefs.globalNote = data.global_note;
        [['variants', 'variant'], ['accommodations', 'accom'], ['pois', 'poi']].forEach(([k, type]) => {
          if (Array.isArray(data[k])) {
            data[k].forEach(it => {
              if (!it || !it.id) return;
              prefs.items[it.id] = { type, liked: true, stars: Number(it.stars) || 0, note: String(it.note || '') };
              added++;
            });
          }
        });
        savePrefs();
        syncPrefsUI();
        showMsg(`✅ Načteno ${added} položek`);
      } catch (_) {
        showMsg('⚠️ Neplatný JSON soubor');
      }
    };
    reader.readAsText(file, 'utf-8');
    e.target.value = '';
  });

  modal.querySelector('#prefs-clear').addEventListener('click', () => {
    if (!Object.keys(prefs.items).length && !prefs.globalNote) return;
    if (!window.confirm('Opravdu vymazat celý výběr a poznámky?')) return;
    prefs = { items: {}, globalNote: '' };
    savePrefs();
    syncPrefsUI();
    showMsg('Výběr vymazán');
  });

  window.addEventListener('storage', e => {
    if (e.key === STORE_KEY) {
      prefs = loadPrefs();
      syncPrefsUI();
    }
  });

  syncPrefsUI();
})();
"""


def build_variant_fragment(v: dict, routes_data: dict, thumbs: dict[str, str]) -> tuple[str, dict]:
    # Dynamic split parameters (defaults preserve original V1–V4: 6n Z1 -> 3n Z2, transfer day 7)
    transfer_day = v.get("transfer_day", 7)
    z1_dates = v.get("z1_dates", ("2027-07-18", "2027-07-24"))
    z2_dates = v.get("z2_dates", ("2027-07-24", "2027-07-27"))
    z1_date_text = v.get("z1_date_text", "18.–24. 7. 2027")
    z2_date_text = v.get("z2_date_text", "24.–27. 7. 2027")
    z1_legend = v.get("z1_legend", CAT_META["z1"][2])
    z2_legend = v.get("z2_legend", CAT_META["z2"][2])
    z1_emoji = v.get("z1_emoji", CAT_META["z1"][0])
    z2_emoji = v.get("z2_emoji", CAT_META["z2"][0])

    # Build JS payload
    pois_by_id = {p["id"]: p for p in v["pois"]}
    markers = []
    # Prague
    markers.append({
        "id": "praha", "cat": "praha", "emoji": CAT_META["praha"][0],
        "color": CAT_META["praha"][1], "catLabel": CAT_META["praha"][2],
        "name": "Praha (start a cíl)", "place": "Česko",
        "lat": PRAGUE[0], "lon": PRAGUE[1], "days": [1, 10],
        "price": "", "age": "", "desc": "Odjezd v neděli 18. 7. 2027, návrat v úterý 27. 7. 2027.",
        "gmaps": gmaps_url(*PRAGUE), "mapycz": mapycz_url(*PRAGUE),
        "booking": None, "bookingDirect": None, "bookingQ": None, "airbnb": None, "holidu": None,
        "availBadge": None, "url": None, "urlLabel": None, "thumb": thumbs.get("praha"), "photoUrl": None,
    })
    z1_reg = v.get("z1_region", {"q": v["z1_label"], "slug": "Italy"})
    z2_reg = v.get("z2_region", {"q": v["z2_label"], "slug": "Slovenia"})
    z1_def_rooms = default_zone_rooms(v, "z1")
    z2_def_rooms = default_zone_rooms(v, "z2")
    for ac in v["accommodations"]:
        z = ac["zone"]
        ac_emoji = z1_emoji if z == "z1" else z2_emoji
        ac_label = z1_legend if z == "z1" else z2_legend
        ac_days = list(range(1, transfer_day + 1)) if z == "z1" else list(range(transfer_day, 11))
        ac_dates = z1_dates if z == "z1" else z2_dates
        reg = z1_reg if z == "z1" else z2_reg
        nr = ac.get("rooms", z1_def_rooms if z == "z1" else z2_def_rooms)
        loc_key = ACCOM_LOCALITY_THUMBS.get(ac["id"])
        fb_thumb = thumbs.get(loc_key) if loc_key else None
        bk_href = booking_url(ac["booking_q"], z, z1_dates, z2_dates, no_rooms=nr, direct_url=ac.get("booking_direct"))
        markers.append({
            "id": ac["id"], "cat": z, "emoji": ac_emoji,
            "color": CAT_META[z][1], "catLabel": ac_label,
            "name": ac["name"], "place": ac["place"],
            "lat": ac["lat"], "lon": ac["lon"],
            "days": ac_days,
            "price": ac["price"], "age": "",
            "desc": ac["desc"],
            "gmaps": gmaps_search_url(f"{ac['name']} {ac['place']}"),
            "mapycz": mapycz_url(ac["lat"], ac["lon"]),
            "booking": bk_href,
            "bookingDirect": ac.get("booking_direct"),
            "bookingQ": ac["booking_q"],
            "airbnb": airbnb_region_url(reg["slug"], ac_dates[0], ac_dates[1]),
            "holidu": holidu_region_url(reg["slug"], ac_dates[0], ac_dates[1]),
            "availBadge": ac.get("avail_badge"),
            "roomsOverride": "rooms" in ac,
            "url": ac["url"], "urlLabel": ac["url_label"] or "Oficiální web",
            "thumb": fb_thumb,
            "photoUrl": ac.get("photo_url"),
        })
    for p in v["pois"]:
        cat = p["cat"]
        markers.append({
            "id": p["id"], "cat": cat, "emoji": CAT_META[cat][0],
            "color": CAT_META[cat][1], "catLabel": CAT_META[cat][2],
            "name": p["name"], "place": "",
            "lat": p["lat"], "lon": p["lon"], "days": p["days"],
            "price": p["price"], "age": p["age"], "desc": p["desc"],
            "gmaps": gmaps_url(p["lat"], p["lon"]),
            "mapycz": mapycz_url(p["lat"], p["lon"]),
            "booking": None, "bookingDirect": None, "bookingQ": None, "airbnb": None, "holidu": None,
            "availBadge": None,
            "url": p["url"], "urlLabel": "Oficiální web" if p["url"] else None,
            "thumb": thumbs.get(p["id"]), "photoUrl": None,
            "localTip": bool(p.get("local_tip")),
        })

    day_routes = []
    for i, d in enumerate(v["days"]):
        rd = routes_data[d["day"]]
        day_routes.append({
            "day": d["day"],
            "date": d["date"],
            "title": d["title"],
            "plan": d["plan"],
            "color": DAY_COLORS[i % len(DAY_COLORS)],
            "km": rd["km"],
            "min": rd["min"],
            "dur": fmt_dur(rd["min"]),
            "fallback": rd["fallback"],
            "coords": rd["coords"],
            "longTrip": d["day"] in (1, 10),
            "poiIds": d["poi_ids"],
        })

    # Real distances summary for KPI
    d1 = routes_data[1]
    d10 = routes_data[10]
    local_km = round(sum(routes_data[d["day"]]["km"] for d in v["days"] if d["day"] not in (1, 10)), 0)

    payload = {
        "variantId": v["id"],
        "fileSlug": v["file"].replace(".html", ""),
        "title": v["title"],
        "markers": markers,
        "routes": day_routes,
    }
    payload_json = json.dumps(payload, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")

    # On-demand availability bar HTML
    def render_avail_bar(zone: str) -> str:
        dates = z1_dates if zone == "z1" else z2_dates
        reg = z1_reg if zone == "z1" else z2_reg
        nr = z1_def_rooms if zone == "z1" else z2_def_rooms
        sel1 = " selected" if nr == 1 else ""
        sel2 = " selected" if nr == 2 else ""
        bk_reg = booking_region_url(reg["q"], dates[0], dates[1], nr)
        ab_reg = airbnb_region_url(reg["slug"], dates[0], dates[1])
        ho_reg = holidu_region_url(reg["slug"], dates[0], dates[1])
        gm_reg = gmaps_search_url(f"ubytování {reg['q']}")
        return f"""
      <div class="avail-bar" data-zone="{zone}" data-region-q="{esc(reg['q'])}" data-region-slug="{esc(reg['slug'])}">
        <div class="avail-controls">
          <strong style="color:#0f172a;">🔎 Kontrola dostupnosti na přání:</strong>
          <label>Od <input type="date" data-avail-in value="{dates[0]}"></label>
          <label>Do <input type="date" data-avail-out value="{dates[1]}"></label>
          <label>Jednotky <select data-avail-rooms>
            <option value="1"{sel1}>1 celý dům / chalupa (8 os.)</option>
            <option value="2"{sel2}>2 pokoje / rodiny (4+4)</option>
          </select></label>
        </div>
        <div class="avail-links">
          <a class="bk-reg" data-avail-bk href="{esc(bk_reg)}" target="_blank" rel="noopener">🔵 Booking – celá oblast (volná)</a>
          <a class="ab-reg" data-avail-ab href="{esc(ab_reg)}" target="_blank" rel="noopener">🔴 Airbnb – celá oblast (8 os.)</a>
          <a class="ho-reg" data-avail-ho href="{esc(ho_reg)}" target="_blank" rel="noopener">🟢 Holidu – domy &amp; chalupy (8 os.)</a>
          <a href="{esc(gm_reg)}" target="_blank" rel="noopener">📍 Google Maps – oblast</a>
        </div>
        <p class="avail-hint">Změnou termínu nebo volby „1 celý dům / 2 pokoje“ se okamžitě přepočítají odkazy na Booking, Airbnb i Holidu (včetně karet níže). Google Hotels podporuje max. 6 hostů, proto zde používáme portály pro 8 osob.</p>
      </div>"""

    # Accommodation cards HTML
    def render_ac_cards(zone: str) -> str:
        out = []
        nr_def = z1_def_rooms if zone == "z1" else z2_def_rooms
        for ac in v["accommodations"]:
            if ac["zone"] != zone:
                continue
            nr = ac.get("rooms", nr_def)
            bk_href = booking_url(ac["booking_q"], zone, z1_dates, z2_dates, no_rooms=nr, direct_url=ac.get("booking_direct"))
            loc_key = ACCOM_LOCALITY_THUMBS.get(ac["id"])
            fb_thumb = thumbs.get(loc_key) if loc_key else ""
            photo_url = ac.get("photo_url")
            main_img = photo_url or fb_thumb
            badge_lbl = "📷 Oficiální web" if photo_url else "🗺️ Okolí (Wikimedia)"
            if main_img:
                fb_attr = f' data-fb="{esc(fb_thumb)}" onerror="this.onerror=null;if(this.dataset.fb)this.src=this.dataset.fb;"' if (photo_url and fb_thumb) else ""
                ref_attr = ' referrerpolicy="no-referrer"' if photo_url else ""
                photo_html = f'<div class="ac-photo"><img src="{esc(main_img)}" alt="{esc(ac["name"])}" loading="lazy"{ref_attr}{fb_attr}><span class="photo-badge">{badge_lbl}</span></div>'
            else:
                photo_html = ""
            avail_badge = ac.get("avail_badge")
            avail_cls = "ac-avail pending" if (avail_badge and avail_badge.startswith("⏳")) else "ac-avail"
            avail_html = f'<div class="{avail_cls}">{esc(avail_badge)}</div>' if avail_badge else ""
            links = [
                f'<button type="button" class="loc" data-focus="{esc(ac["id"])}">📍 Ukázat na mapě</button>',
                f'<a class="bk" data-ac-id="{esc(ac["id"])}" href="{esc(bk_href)}" target="_blank" rel="noopener">Booking (tento objekt)</a>',
            ]
            if ac["url"]:
                links.append(f'<a href="{esc(ac["url"])}" target="_blank" rel="noopener">🌐 {esc(ac["url_label"])}</a>')
            links.append(f'<a href="{esc(mapycz_url(ac["lat"], ac["lon"]))}" target="_blank" rel="noopener">Mapy.cz</a>')
            links.append(f'<a href="{esc(gmaps_search_url(ac["name"] + " " + ac["place"]))}" target="_blank" rel="noopener">Google Maps (fotky)</a>')
            ac_em = z1_emoji if zone == "z1" else z2_emoji
            out.append(f"""
            <article class="ac-card {zone}">
              {photo_html}
              <div class="ac-body">
                <h4>{ac_em} {esc(ac["name"])}</h4>
                <div class="muted">{esc(ac["place"])}</div>
                {avail_html}
                <div class="ac-price">{esc(ac["price"])}</div>
                <p style="font-size:13.5px;margin:4px 0;">{esc(ac["desc"])}</p>
                <p class="muted" style="margin:6px 0 0;"><strong>Tip:</strong> {esc(ac["tip"])}</p>
                {render_rate_box_html("accom", ac["id"])}
              </div>
              <div class="ac-links">{"".join(links)}</div>
            </article>""")
        return '<div class="cards-grid">' + "".join(out) + "</div>"

    # Itinerary table HTML
    itin_rows = []
    for d, raw_d in zip(day_routes, v["days"]):
        trip_note = f"{d['km']} km · ~{d['dur']}" + (" (přibližně)" if d["fallback"] else "")
        gm_dir = gmaps_dir_url(raw_d["route"])
        itin_rows.append(f"""
        <tr>
          <td style="white-space:nowrap;"><strong>Den {d['day']}</strong><br><span class="muted">{esc(d['date'])}</span></td>
          <td><span class="pill" style="background:{d['color']};">{esc(d['title'])}</span><br><span style="font-size:13.5px;">{esc(d['plan'])}</span></td>
          <td class="num">{esc(trip_note)}</td>
          <td style="white-space:nowrap;"><div style="display:flex;gap:4px;flex-wrap:wrap;"><button type="button" class="btn btn-sm" data-day-btn="{d['day']}">🗺️ Den {d['day']}</button><a class="btn btn-sm" style="text-decoration:none;" href="{esc(gm_dir)}" target="_blank" rel="noopener">🧭 Google Maps</a></div></td>
        </tr>""")

    # Photo medallions strip under map (ALL accommodations + ALL POIs)
    medallions = []
    for ac in v["accommodations"]:
        loc_key = ACCOM_LOCALITY_THUMBS.get(ac["id"])
        fb = thumbs.get(loc_key) if loc_key else ""
        src = ac.get("photo_url") or fb
        if not src:
            continue
        em = z1_emoji if ac["zone"] == "z1" else z2_emoji
        fb_attr = f' data-fb="{esc(fb)}" onerror="this.onerror=null;if(this.dataset.fb)this.src=this.dataset.fb;"' if (ac.get("photo_url") and fb) else ""
        ref_attr = ' referrerpolicy="no-referrer"' if ac.get("photo_url") else ""
        ab = ac.get("avail_badge")
        sub_lbl = ("⏳ Neotevřený kal." if ab.startswith("⏳") else "✅ Volné") if ab else ("Základna 1" if ac["zone"] == "z1" else "Základna 2")
        medallions.append(
            f'<button type="button" class="medallion" data-focus="{esc(ac["id"])}" title="{esc(ac["name"])}">'
            f'<img src="{esc(src)}" alt="{esc(ac["name"])}" loading="lazy"{ref_attr}{fb_attr}>'
            f'<b>{em} {esc(ac["name"])}</b>'
            f'<small>{esc(sub_lbl)} · {esc(ac["place"].split(" (")[0])}</small></button>'
        )
    for p in v["pois"]:
        th = thumbs.get(p["id"])
        if not th:
            continue
        em = CAT_META[p["cat"]][0]
        day_lbl = ", ".join(f"Den {x}" for x in p["days"])
        short_name = p["name"].split(" — ")[0].split(" (")[0]
        medallions.append(
            f'<button type="button" class="medallion" data-focus="{esc(p["id"])}" title="{esc(p["name"])}">'
            f'<img src="{esc(th)}" alt="{esc(short_name)}" loading="lazy">'
            f'<b>{em} {esc(short_name)}</b>'
            f'<small>{esc(day_lbl)}</small></button>'
        )
    medallion_html = (
        f'<div class="medallion-strip">{"".join(medallions)}</div>'
        '<div class="muted" style="font-size:11px;margin-top:3px;">Fotomedailonky: oficiální weby ubytování + Wikimedia Commons (CC BY-SA) · najetím na ikonu v mapě se zobrazí náhled bez kliknutí, kliknutím skočí mapa na detail s odkazy.</div>'
        if medallions else ""
    )

    # Places grouped by category
    cat_order = ["adrenalin", "ww2", "hrad", "priroda", "more"]
    poi_sections = []
    for cat in cat_order:
        items = [p for p in v["pois"] if p["cat"] == cat]
        if not items:
            continue
        em, col, lbl = CAT_META[cat]
        rows = []
        for p in items:
            links = [
                f'<button type="button" class="btn btn-sm" data-focus="{esc(p["id"])}">📍 Na mapu</button>',
                f'<a href="{esc(mapycz_url(p["lat"], p["lon"]))}" target="_blank" rel="noopener">Mapy.cz</a>',
                f'<a href="{esc(gmaps_url(p["lat"], p["lon"]))}" target="_blank" rel="noopener">Google Maps</a>',
            ]
            if p["url"]:
                links.append(f'<a href="{esc(p["url"])}" target="_blank" rel="noopener">Web</a>')
            day_lbl = ", ".join(f"Den {x}" for x in p["days"])
            tip_badge = '<span class="pill" style="background:#0f766e;margin-right:5px;">🌿 Místní tip</span>' if p.get("local_tip") else ""
            rows.append(f"""
            <tr>
              <td>{tip_badge}<strong>{esc(p["name"])}</strong><br><span class="muted">{esc(day_lbl)}</span>{render_rate_box_html("poi", p["id"], compact=True)}</td>
              <td style="font-size:13.5px;">{esc(p["desc"])}</td>
              <td style="white-space:nowrap;font-size:13px;">{esc(p["price"])}<br><span class="muted">{esc(p["age"])}</span></td>
              <td><div style="display:flex;flex-wrap:wrap;gap:4px;">{"".join(links)}</div></td>
            </tr>""")
        poi_sections.append(f"""
        <h3><span class="pill" style="background:{col};">{em} {esc(lbl)}</span></h3>
        <div class="table-wrap"><table>
          <thead><tr><th>Místo</th><th>Popis</th><th>Cena / věkový limit</th><th>Odkazy</th></tr></thead>
          <tbody>{"".join(rows)}</tbody>
        </table></div>""")

    # Budget rows
    budget_rows = []
    for idx, (item, total8, fam, note) in enumerate(v["budget"]):
        strong = idx in (0, len(v["budget"]) - 1)
        b1, b2 = ("<strong>", "</strong>") if strong else ("", "")
        budget_rows.append(
            f"<tr><td>{b1}{esc(item)}{b2}</td><td class='num'>{b1}{esc(total8)}{b2}</td>"
            f"<td class='num'>{b1}{esc(fam)}{b2}</td><td style='font-size:13.5px;'>{esc(note)}</td></tr>"
        )

    day_buttons = ['<button type="button" class="btn day active" data-day="all">Celý pobyt</button>']
    for d in v["days"]:
        day_buttons.append(f'<button type="button" class="btn day" data-day="{d["day"]}">Den {d["day"]}</button>')

    n_ac = len(v["accommodations"])
    local_cnt = sum(1 for p in v["pois"] if p.get("local_tip"))
    cat_buttons = [
        '<button type="button" class="btn active" data-cat="all">Vše</button>',
        f'<button type="button" class="btn" data-cat="accom">🏠☕ Ubytování ({n_ac})</button>',
    ]
    if local_cnt:
        cat_buttons.append(f'<button type="button" class="btn" data-cat="local">🌿 Místní tipy ({local_cnt})</button>')
    cat_buttons.extend([
        '<button type="button" class="btn" data-cat="adrenalin">🌊 Canyoning / Kajaky</button>',
        '<button type="button" class="btn" data-cat="hrad">🏰 Hrady</button>',
        '<button type="button" class="btn" data-cat="ww2">🪖 2. sv. válka</button>',
        '<button type="button" class="btn" data-cat="priroda">⛰️ Hory &amp; jezera</button>',
        '<button type="button" class="btn" data-cat="more">🏖️ Moře</button>',
    ])

    checklist_html = "".join(f"<li>{esc(item)}</li>" for item in v["checklist"])

    main_html = f"""
  <div class="variant-rate-bar">
    <span class="vr-label">⭐ Líbí se vám tato varianta? Ohodnoťte ji a vyberte konkrétní ubytování / místa (tlačítko Export JSON vpravo dole):</span>
    {render_rate_box_html("variant", v["id"], inline=True)}
  </div>
  <div class="kpi">
    <div class="g"><b>{esc(v["budget_stay_total"])}</b><small>Ubytování 9 nocí CELKEM (8 os., cíl ≤ 50 tis.)</small></div>
    <div class="b"><b>{esc(v["budget_act_fam"])}</b><small>Aktivity &amp; vstupy (1 rodina = 4 os.)</small></div>
    <div class="v"><b>{d1["km"]} km · ~{fmt_dur(d1["min"])}</b><small>Tam Praha → Z1 · zpět {d10["km"]} km (~{fmt_dur(d10["min"])})</small></div>
    <div class="o"><b>~{int(local_km)} km výlety</b><small>Součet denních tras Dny 2–9 na místě</small></div>
  </div>

  <section class="map-card">
    <div class="controls-row">
      <span class="lbl">Filtr:</span>
      {"".join(cat_buttons)}
    </div>
    <div class="controls-row">
      <span class="lbl">Den &amp; trasa:</span>
      {"".join(day_buttons)}
    </div>
    <div class="controls-row">
      <span class="lbl">Pohled:</span>
      <button type="button" class="btn secondary btn-region">📍 Region</button>
      <button type="button" class="btn secondary btn-prague">🇨🇿 Celá trasa z Prahy</button>
      <span class="lbl" style="margin-left:8px;">Podklad:</span>
      <button type="button" class="btn btn-sm active" data-prov="esri">Esri</button>
      <button type="button" class="btn btn-sm" data-prov="topo">Topo</button>
      <button type="button" class="btn btn-sm" data-prov="osm">OSM</button>
      <button type="button" class="btn btn-sm" data-prov="offline">Offline vektor</button>
      <button type="button" class="btn btn-sm active btn-borders">🚧 Hranice</button>
      <button type="button" class="btn btn-sm active btn-photopins">🖼️ Fotopiny</button>
      <button type="button" class="btn kml btn-kml">⬇️ Stáhnout KML (Mapy.cz / Google Maps)</button>
    </div>
    <div class="map-canvas" aria-label="Interaktivní mapa varianty {esc(v['title'])}"></div>
    <div class="map-status">
      <span class="status-text">Zobrazen celý pobyt — klikni na špendlík pro odkazy na Booking, Mapy.cz a Google Maps.</span>
      <span class="muted">Reálné silniční trasy z OSRM + vestavěná offline mapa (funguje i bez internetu)</span>
    </div>
    <div class="legend-bar">
      <span class="legend-item"><span class="dot" style="background:#0b6e4f"></span>{esc(z1_legend)}</span>
      <span class="legend-item"><span class="dot" style="background:#7c3aed"></span>{esc(z2_legend)}</span>
      <span class="legend-item"><span class="dot" style="background:#2563eb"></span>Canyoning / Kajaky / Zipline</span>
      <span class="legend-item"><span class="dot" style="background:#d97706"></span>Hrady</span>
      <span class="legend-item"><span class="dot" style="background:#a12622"></span>2. sv. válka</span>
      <span class="legend-item"><span class="dot" style="background:#15803d"></span>Hory &amp; jezera</span>
      <span class="legend-item"><span class="dot" style="background:#0891b2"></span>Moře</span>
      <span class="legend-item"><span style="display:inline-block;width:18px;border-top:2.5px dashed #be123c;"></span>Státní hranice</span>
    </div>
    {medallion_html}
  </section>

  <div class="tabs" role="tablist" aria-label="Podrobnosti varianty">
    <button type="button" role="tab" aria-selected="true" data-tab="tab-ubyt">A · Ubytování ({n_ac} míst s odkazy)</button>
    <button type="button" role="tab" aria-selected="false" data-tab="tab-itin">B · Itinerář &amp; trasy autem</button>
    <button type="button" role="tab" aria-selected="false" data-tab="tab-mista">C · Místa, hrady &amp; 2. sv. válka</button>
    <button type="button" role="tab" aria-selected="false" data-tab="tab-budget">D · Rozpočet &amp; rezervace</button>
  </div>

  <div class="tabpanel" data-panel="tab-ubyt" role="tabpanel">
    <section>
      <h2>Základna 1 — {esc(v["z1_label"])}</h2>
      <p class="muted">Rozpočtový cíl: <strong>{esc(v["z1_target"])}</strong>. Výchozí termín: <strong>{esc(z1_date_text)}</strong>, 4 dospělí + 4 děti (13, 13, 14, 14 let), EUR.</p>
      {f'<p class="note info" style="margin:8px 0;">{esc(v["z1_note"])}</p>' if v.get("z1_note") else ""}
      {render_avail_bar("z1")}
      {render_ac_cards("z1")}
    </section>
    <section>
      <h2>Základna 2 — {esc(v["z2_label"])}</h2>
      <p class="muted">Rozpočtový cíl: <strong>{esc(v["z2_target"])}</strong>. Výchozí termín: <strong>{esc(z2_date_text)}</strong>, 4 dospělí + 4 děti (13, 13, 14, 14 let), EUR.</p>
      {f'<p class="note info" style="margin:8px 0;">{esc(v["z2_note"])}</p>' if v.get("z2_note") else ""}
      {render_avail_bar("z2")}
      {render_ac_cards("z2")}
    </section>
  </div>

  <div class="tabpanel" data-panel="tab-itin" role="tabpanel" hidden>
    <section>
      <h2>10denní itinerář &amp; reálné silniční trasy (OSRM)</h2>
      <p class="note info"><strong>Cesta autem:</strong> {esc(v["drive_route_note"])}. Kliknutím na <strong>Den N</strong> vpravo se mapa přepne na trasu a body daného dne.</p>
      <div class="table-wrap"><table>
        <thead><tr><th>Den</th><th>Plán</th><th class="num">Trasa autem (tam / okruh)</th><th>Mapa</th></tr></thead>
        <tbody>{"".join(itin_rows)}</tbody>
      </table></div>
    </section>
  </div>

  <div class="tabpanel" data-panel="tab-mista" role="tabpanel" hidden>
    <section>
      <h2>Kam jít — podle kategorií</h2>
      <p class="muted">Kliknutím na <strong>Na mapu</strong> odroluješ k mapě a otevřeš detail místa s navigací.</p>
      {"".join(poi_sections)}
    </section>
  </div>

  <div class="tabpanel" data-panel="tab-budget" role="tabpanel" hidden>
    <section>
      <h2>Orientační rozpočet (Ne 18. 7. – Út 27. 7. 2027)</h2>
      <p class="muted">Ubytování je uvedeno <strong>celkem za všech 8 osob</strong>; aktivity, doprava a jídlo za <strong>1 rodinu (4 osoby)</strong>. Přepočet počítá s kurzem ~25 Kč/€.</p>
      <div class="table-wrap"><table>
        <thead><tr><th>Položka</th><th class="num">CELKEM 8 osob</th><th class="num">Na 1 rodinu (4 os.)</th><th>Poznámka</th></tr></thead>
        <tbody>{"".join(budget_rows)}</tbody>
      </table></div>
      <h3>Akční checklist rezervací pro tuto variantu</h3>
      <ul>{checklist_html}</ul>
    </section>
  </div>"""
    return main_html, payload


def build_variant_page(v: dict, routes_data: dict, thumbs: dict[str, str], prefs_catalog_json: str) -> str:
    main_html, payload = build_variant_fragment(v, routes_data, thumbs)
    payload_json = json.dumps(payload, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    return f"""<!doctype html>
<html lang="cs">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="robots" content="noindex, nofollow">
<title>{esc(v["title"])} — Mapa &amp; itinerář 2027</title>
<style>{BASE_CSS}</style>
</head>
<body>
<header>
  <div class="crumb">Letní dovolená 2027 · 8 osob autem z Prahy · {esc(v["country"])}</div>
  <h1>{esc(v["title"])}</h1>
  <p>{esc(v["subtitle"])}</p>
  {nav_html(v["file"])}
</header>

<main>{main_html}</main>

<script>
const PREFS_CATALOG = {prefs_catalog_json};
{PREFS_JS}
{VEC_BASE_JS}
{VARIANT_CONTROLLER_JS}
const DATA = {payload_json};
mountVariantView(document.querySelector('main'), DATA);
</script>
</body>
</html>
"""


def build_index_page(all_routes: dict, thumbs: dict[str, str], prefs_catalog_json: str) -> str:
    # Overview map payload with Prague + all routes (Praha -> Z1 -> Z2)
    overview_items = []
    for v in VARIANTS:
        transfer_day = v.get("transfer_day", 7)
        r1 = all_routes[v["id"]][1]
        r_tr = all_routes[v["id"]][transfer_day]
        r10 = all_routes[v["id"]][10]
        is_rev = v.get("group") == "reversed"
        overview_items.append({
            "id": v["id"],
            "file": v["file"],
            "color": v["color"],
            "title": v["short_title"],
            "km": r1["km"],
            "dur": fmt_dur(r1["min"]),
            "retKm": r10["km"],
            "retDur": fmt_dur(r10["min"]),
            "coords1": r1["coords"],
            "coords7": r_tr["coords"],
            "z1": v["z1_rep"],
            "z2": v["z2_rep"],
            "z2Label": "Z2 · 6 nocí hory (vlastní vaření)" if is_rev else "Z2 · 3 noci snídaně",
        })
    overview_json = json.dumps(overview_items, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")

    def make_card(v: dict) -> str:
        r1 = all_routes[v["id"]][1]
        r10 = all_routes[v["id"]][10]
        is_fav = v["id"] in ("v2", "vB")
        badge_bg = "#ffe4e6" if v["id"] == "vB" else ("#f3e8ff" if is_fav else "#e6f4ee")
        badge_ink = "#be123c" if v["id"] == "vB" else ("#7c3aed" if is_fav else "#0b6e4f")
        mini = []
        for p in v["pois"]:
            th = thumbs.get(p["id"])
            if th and len(mini) < 4:
                mini.append(f'<img src="{esc(th)}" alt="{esc(p["name"])}" loading="lazy">')
        mini_html = f'<div class="mini-thumbs">{"".join(mini)}</div>' if mini else ""
        boat_line = f'<p style="font-size:13px;margin:2px 0;"><strong>40 HP člun:</strong> {esc(v["boat_summary"])}</p>' if v.get("boat_summary") else ""
        return f"""
        <article class="var-card" style="border-top-color:{v["color"]};">
          <span class="badge" style="background:{badge_bg};color:{badge_ink};">{esc(v["badge"])}</span>
          <a class="var-card-link" href="{esc(v["file"])}" data-view="{esc(v["id"])}"><h3>{esc(v["short_title"])}</h3></a>
          {mini_html}
          <div class="muted">{esc(v["country"])} · tam {r1["km"]} km (~{fmt_dur(r1["min"])}) · zpět {r10["km"]} km (~{fmt_dur(r10["min"])})</div>
          {boat_line}
          <p style="font-size:13.5px;margin:4px 0;"><strong>Adrenalin:</strong> {esc(v["lead_summary"])}</p>
          <p style="font-size:13.5px;margin:2px 0;"><strong>2. sv. válka:</strong> {esc(v["ww2_summary"])}</p>
          <p style="font-size:13.5px;margin:2px 0;"><strong>Ubytko (8 os.):</strong> {esc(v["budget_stay_total"])} · <strong>Aktivity (1 rod.):</strong> {esc(v["budget_act_fam"])}</p>
          {render_rate_box_html("variant", v["id"], compact=True)}
          <a class="go" href="{esc(v["file"])}" data-view="{esc(v["id"])}" style="color:{v["color"]};text-decoration:none;">Otevřít mapu, trasy a {len(v["accommodations"])} ubytování →</a>
        </article>"""

    rev_variants = [v for v in VARIANTS if v.get("group") == "reversed"]
    orig_variants = [v for v in VARIANTS if v.get("group") != "reversed"]
    cards_rev = [make_card(v) for v in rev_variants]
    cards_orig = [make_card(v) for v in orig_variants]

    table_rows = []
    for v in rev_variants + orig_variants:
        r1 = all_routes[v["id"]][1]
        r10 = all_routes[v["id"]][10]
        table_rows.append(f"""
        <tr>
          <td><a href="{esc(v["file"])}" data-view="{esc(v["id"])}"><strong>{esc(v["short_title"])}</strong></a><br><span class="muted">{esc(v["country"])}</span></td>
          <td class="num">{r1["km"]} km<br><span class="muted">~{fmt_dur(r1["min"])}</span></td>
          <td class="num"><strong>{r10["km"]} km</strong><br><span class="muted">~{fmt_dur(r10["min"])}</span></td>
          <td style="font-size:13.5px;">{esc(v["lead_summary"])}</td>
          <td style="font-size:13.5px;">{esc(v["castles_summary"])}</td>
          <td style="font-size:13.5px;">{esc(v["ww2_summary"])}</td>
          <td class="num"><strong>{esc(v["budget_stay_total"])}</strong><br><span class="muted">{esc(v["budget_stay_fam"])}/rod.</span></td>
          <td class="num">{esc(v["budget_act_fam"])}</td>
        </tr>""")

    n_var = len(VARIANTS)
    n_accom = sum(len(v["accommodations"]) for v in VARIANTS)

    # Embedded templates & payloads so all 8 variants open in-place inside index.html
    # (works identically on file://, http://, and sandboxed single-file HTML previews).
    templates_html = []
    all_variant_data = {}
    view_meta = {
        "overview": {
            "crumb": "Letní dovolená 2027 · Ne 18. 7. – Út 27. 7. 2027 · 10 dní / 9 nocí · 8 osob autem z Prahy",
            "title": f"Interaktivní mapy: {n_var} EU variant (4 nové obrácené + 4 původní)",
            "subtitle": "Klikni na variantu níže nebo přímo na trasu v mapě. V každém pohledu najdeš reálné silniční trasy autem po dnech, 6 ubytování s předvyplněnými odkazy na Booking 2027 (8 osob), Mapy.cz i Google Maps, všechna místa a export KML.",
        }
    }
    for v in VARIANTS:
        frag_html, frag_payload = build_variant_fragment(v, all_routes[v["id"]], thumbs)
        templates_html.append(f'<template id="tpl-{esc(v["id"])}">{frag_html}</template>')
        all_variant_data[v["id"]] = frag_payload
        view_meta[v["id"]] = {
            "crumb": f"Letní dovolená 2027 · 8 osob autem z Prahy · {v['country']}",
            "title": v["title"],
            "subtitle": v["subtitle"],
        }
    all_variant_data_json = json.dumps(all_variant_data, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    view_meta_json = json.dumps(view_meta, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")

    return f"""<!doctype html>
<html lang="cs">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="robots" content="noindex, nofollow">
<title>Letní dovolená 2027 — Interaktivní mapy ({n_var} EU variant)</title>
<style>{BASE_CSS}</style>
</head>
<body>
<header>
  <div class="crumb" id="hdr-crumb">{esc(view_meta["overview"]["crumb"])}</div>
  <h1 id="hdr-title">{esc(view_meta["overview"]["title"])}</h1>
  <p id="hdr-sub">{esc(view_meta["overview"]["subtitle"])}</p>
  {nav_html("index.html", with_data_view=True)}
</header>

<main>
  <div id="view-overview">
    <div class="kpi">
      <div class="g"><b>100 % EU / Schengen</b><small>Stačí občanky, běžný roaming, bez hranic mimo EU</small></div>
      <div class="b"><b>{n_accom} ubytování</b><small>v {n_var} variantách (mix kuchyň + snídaně)</small></div>
      <div class="v"><b>≤ 50 tis. Kč / 8 os.</b><small>Rozpočet na ubytování celkem za obě rodiny</small></div>
      <div class="o"><b>10–20 tis. Kč / rod.</b><small>Rezerva na aktivity (40 HP člun, canyoning, kajaky)</small></div>
    </div>

    <section class="map-card">
      <div class="controls-row">
        <span class="lbl">Podklad:</span>
        <button type="button" class="btn btn-sm active" data-ov-prov="esri">Esri</button>
        <button type="button" class="btn btn-sm" data-ov-prov="topo">Topo</button>
        <button type="button" class="btn btn-sm" data-ov-prov="osm">OSM</button>
        <button type="button" class="btn btn-sm" data-ov-prov="offline">Offline vektor</button>
        <button type="button" class="btn btn-sm active" id="ov-btn-borders">🚧 Hranice</button>
      </div>
      <div id="overview-map" class="map-canvas" style="height:500px;" aria-label="Přehledová mapa všech {n_var} tras z Prahy"></div>
      <div class="map-status">
        <span>Přehled reálných dálničních tras z Prahy do všech {n_var} regionů (barvy odpovídají kartám níže).</span>
        <span class="muted">Kliknutím na trasu nebo bod otevřeš detail varianty. Funguje i offline.</span>
      </div>
    </section>

    <section>
      <h2>4 nové obrácené varianty (IT moře 3 noci + člun 40 HP → hory 6 nocí, krátký návrat)</h2>
      <div class="cards-grid" style="grid-template-columns:repeat(auto-fit,minmax(260px,1fr));">
        {"".join(cards_rev)}
      </div>
    </section>

    <section>
      <h2>4 původní EU varianty (hory 6 nocí → zázemí / kras 3 noci)</h2>
      <div class="cards-grid" style="grid-template-columns:repeat(auto-fit,minmax(260px,1fr));">
        {"".join(cards_orig)}
      </div>
    </section>

    <section>
      <h2>Rychlé srovnání všech {n_var} variant</h2>
      <div class="table-wrap"><table>
        <thead><tr><th>Varianta</th><th class="num">Tam (OSRM)</th><th class="num">Zpět (OSRM)</th><th>Canyoning / Kajaky / Člun</th><th>Hrady</th><th>2. sv. válka</th><th class="num">Ubytko 8 os.</th><th class="num">Aktivity / rod.</th></tr></thead>
        <tbody>{"".join(table_rows)}</tbody>
      </table></div>
      <p class="note ok"><strong>Tip:</strong> Na každé stránce varianty je modré tlačítko <strong>Stáhnout KML</strong> — soubor pak na pár kliknutí nahraješ přímo do <em>Mapy.cz (Moje mapy)</em> nebo <em>Google My Maps</em> a máš celou trasu i ubytování v mobilu na cestu.</p>
    </section>
  </div>
  <div id="view-detail" hidden></div>
</main>

{"".join(templates_html)}

<script>
const PREFS_CATALOG = {prefs_catalog_json};
{PREFS_JS}
{VEC_BASE_JS}
{VARIANT_CONTROLLER_JS}
const OVERVIEW = {overview_json};
const ALL_VARIANT_DATA = {all_variant_data_json};
const VIEW_META = {view_meta_json};

const overviewEl = document.getElementById('view-overview');
const detailEl = document.getElementById('view-detail');
const hdrCrumb = document.getElementById('hdr-crumb');
const hdrTitle = document.getElementById('hdr-title');
const hdrSub = document.getElementById('hdr-sub');
let destroyDetail = null;

const overviewMap = createMercatorMap('overview-map', {{ provider: 'esri' }});
const routes = [];
const markers = [{{
  id: 'praha', lat: {PRAGUE[0]}, lon: {PRAGUE[1]}, title: 'Praha',
  html: '<div class="pin pin-sm" style="background:#1f2933"><span>🇨🇿</span></div>',
  popupHtml: '<div class="pop-title">🇨🇿 Praha</div><div class="pop-desc">Start 18. 7. 2027 · návrat 27. 7. 2027</div>'
}}];
const pts = [[{PRAGUE[0]}, {PRAGUE[1]}]];

OVERVIEW.forEach(item => {{
  routes.push({{
    coords: item.coords1, color: item.color, weight: 4, opacity: 0.88,
    tooltip: `${{item.title}} · tam ${{item.km}} km (~${{item.dur}}) · zpět ${{item.retKm}} km (~${{item.retDur}})`,
    onClick: () => openView(item.id)
  }});
  routes.push({{
    coords: item.coords7, color: item.color, weight: 3, opacity: 0.78, dash: '6,5',
    tooltip: `${{item.title}} · přejezd Z1 → Z2`,
    onClick: () => openView(item.id)
  }});
  markers.push({{
    id: item.id + '-z1', lat: item.z1[0], lon: item.z1[1], title: item.title,
    html: `<div class="pin pin-sm" style="background:${{item.color}}"><span>${{item.id.slice(1)}}</span></div>`,
    popupHtml: `<div class="pop-title">${{item.title}}</div><div class="pop-meta">Z1 · tam ${{item.km}} km (~${{item.dur}}) · zpět ${{item.retKm}} km (~${{item.retDur}})</div><div class="pop-links"><a href="${{item.file}}" data-view="${{item.id}}">Otevřít mapu varianty →</a></div>`
  }});
  markers.push({{
    id: item.id + '-z2', lat: item.z2[0], lon: item.z2[1], title: item.title + ' (Z2)',
    html: `<div style="width:14px;height:14px;border-radius:50%;background:${{item.color}};border:2px solid #fff;box-shadow:0 1px 4px rgba(0,0,0,.35)"></div>`,
    popupHtml: `<div class="pop-title">${{item.title}}</div><div class="pop-meta">${{item.z2Label}}</div><div class="pop-links"><a href="${{item.file}}" data-view="${{item.id}}">Otevřít mapu varianty →</a></div>`
  }});
  item.coords1.forEach(c => pts.push(c));
  pts.push(item.z2);
}});
overviewMap.setData(routes, markers, true);
overviewMap.fitBounds(pts, 40);

document.querySelectorAll('[data-ov-prov]').forEach(btn => {{
  btn.addEventListener('click', () => {{
    document.querySelectorAll('[data-ov-prov]').forEach(b => b.classList.toggle('active', b === btn));
    overviewMap.setProvider(btn.dataset.ovProv);
  }});
}});
let bordersOn = true;
document.getElementById('ov-btn-borders').addEventListener('click', e => {{
  bordersOn = !bordersOn;
  e.currentTarget.classList.toggle('active', bordersOn);
  overviewMap.setBorders(bordersOn);
}});

function openView(vid, pushHash = true) {{
  const target = (vid && vid !== 'overview' && ALL_VARIANT_DATA[vid]) ? vid : 'overview';
  if (destroyDetail) {{ destroyDetail(); destroyDetail = null; }}
  const meta = VIEW_META[target];
  hdrCrumb.textContent = meta.crumb;
  hdrTitle.textContent = meta.title;
  hdrSub.textContent = meta.subtitle;
  document.querySelectorAll('nav.pages a[data-view]').forEach(a => {{
    a.classList.toggle('active', a.dataset.view === target);
  }});
  if (target === 'overview') {{
    detailEl.hidden = true;
    detailEl.innerHTML = '';
    overviewEl.hidden = false;
    overviewMap.closePopup();
    overviewMap.fitBounds(pts, 40);
  }} else {{
    const tpl = document.getElementById('tpl-' + target);
    overviewEl.hidden = true;
    detailEl.innerHTML = '';
    detailEl.appendChild(tpl.content.cloneNode(true));
    detailEl.hidden = false;
    destroyDetail = mountVariantView(detailEl, ALL_VARIANT_DATA[target], {{ noHash: true }});
  }}
  if (window.syncPrefsUI) window.syncPrefsUI();
  if (pushHash) {{
    try {{ history.replaceState(null, '', target === 'overview' ? '#overview' : '#' + target); }} catch (_) {{}}
  }}
  window.scrollTo(0, 0);
}}

document.addEventListener('click', e => {{
  const a = e.target.closest('a[data-view]');
  if (!a) return;
  if (e.metaKey || e.ctrlKey || e.shiftKey || e.altKey || e.button !== 0) return;
  e.preventDefault();
  e.stopPropagation();
  openView(a.dataset.view);
}}, true);

window.addEventListener('hashchange', () => {{
  const h = location.hash.replace('#', '');
  if (h === 'overview' || !h) openView('overview', false);
  else if (ALL_VARIANT_DATA[h]) openView(h, false);
}});

(function initViewFromHash() {{
  const h = location.hash.replace('#', '');
  if (h && ALL_VARIANT_DATA[h]) openView(h, false);
}})();
</script>
</body>
</html>
"""


SI_EXTRA_CSS = r"""
.pin-photo.is-pending { border-style:dashed; box-shadow:0 2px 7px rgba(138,75,0,.38); }
.pin.is-pending { border-style:dashed; border-color:#fef08a; }
.si-specs { display:flex; flex-wrap:wrap; gap:5px; margin:6px 0 4px; }
.si-spec { display:inline-flex; align-items:center; gap:3px; font-size:11.5px; font-weight:600; padding:2px 7px; border-radius:8px; background:#f1f5f9; color:#334155; border:1px solid #e2e8f0; }
.si-spec.ok { background:#ecfdf5; color:#065f46; border-color:#a7f3d0; }
.si-spec.rate { background:#fef3c7; color:#92400e; border-color:#fde68a; }
.si-detail-line { font-size:12.5px; color:#334155; margin:3px 0; line-height:1.4; }
.si-detail-line strong { color:#0f172a; }
.ac-card.si-sava { border-top:4px solid #0b6e4f; }
.ac-card.si-bohinj { border-top:4px solid #0284c7; }
.ac-card.si-soca { border-top:4px solid #7c3aed; }
.ac-card.is-hidden-filter, .medallion.is-hidden-filter, tr.is-hidden-filter { display:none !important; }
.ac-links a.ab { background:#fff1f2; color:#be123c; border-color:#fecdd3; }
.ac-links a.ab:hover { background:#ffe4e6; }
.si-sort-bar { display:flex; flex-wrap:wrap; gap:6px; align-items:center; margin:8px 0 10px; }
.si-sub-empty { padding:14px; border:1px dashed #cbd5e1; border-radius:10px; background:#f8fafc; color:var(--muted); font-size:13.5px; margin-top:10px; display:none; }
.si-sub-empty.show { display:block; }
"""

SI_MOUNTAINS_JS = r"""
(function initSiMountains() {
  const map = createMercatorMap('si-map', { provider: 'esri' });
  const statusEl = document.getElementById('si-status');
  const mapSec = document.querySelector('.map-card');
  const byId = {};
  SI_DATA.items.forEach(m => { byId[m.id] = m; });

  let photoPins = true;
  let activeSub = 'all';
  let activeStatus = 'all';
  let activeType = 'all';
  let activeSort = 'price';

  function escHtml(s) {
    return String(s ?? '').replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;').replace(/"/g,'&quot;');
  }
  function xmlEsc(s) { return escHtml(s); }

  function buildBooking7(m, ci, co, nr) {
    const p = new URLSearchParams();
    if (!m.bookingDirect) p.append('ss', m.bookingQ || m.name);
    p.append('checkin', ci);
    p.append('checkout', co);
    p.append('group_adults', '5');
    p.append('group_children', '2');
    p.append('age', '13');
    p.append('age', '15');
    p.append('no_rooms', String(nr));
    p.append('selected_currency', 'EUR');
    if (m.bookingDirect) return m.bookingDirect.split('?')[0] + '?' + p.toString();
    return 'https://www.booking.com/searchresults.html?' + p.toString();
  }
  function buildBookingRegion7(q, ci, co, nr) {
    const p = new URLSearchParams({ ss: q, checkin: ci, checkout: co, group_adults: '5', group_children: '2', selected_currency: 'EUR' });
    p.append('age', '13'); p.append('age', '15'); p.append('no_rooms', String(nr));
    return 'https://www.booking.com/searchresults.html?' + p.toString();
  }
  function buildAirbnbRegion7(slug, ci, co) {
    const p = new URLSearchParams({ checkin: ci, checkout: co, adults: '5', children: '2' });
    return 'https://www.airbnb.cz/s/' + encodeURIComponent(slug) + '/homes?' + p.toString();
  }
  function buildAirbnbListing7(base, ci, co) {
    const p = new URLSearchParams({ check_in: ci, check_out: co, adults: '5', children: '2' });
    return base.split('?')[0] + '?' + p.toString();
  }
  function buildHoliduRegion7(slug, ci, co) {
    const p = new URLSearchParams({ checkin: ci, checkout: co, adults: '5', children: '2', childrenAges: '13,15' });
    return 'https://www.holidu.com/s/' + encodeURIComponent(slug) + '?' + p.toString();
  }

  function matches(m) {
    if (activeSub !== 'all' && m.subregion !== activeSub) return false;
    if (activeStatus !== 'all' && m.status !== activeStatus) return false;
    if (activeType !== 'all' && m.unitType !== activeType) return false;
    return true;
  }

  function pinHtml(m) {
    const imgSrc = m.photoUrl || m.thumb;
    const pendCls = m.status === 'pending_2027' ? ' is-pending' : '';
    const badgeEm = m.status === 'pending_2027' ? '⏳' : m.subEmoji;
    if (photoPins && imgSrc) {
      const fb = (m.photoUrl && m.thumb) ? ` data-fb="${escHtml(m.thumb)}" onerror="this.onerror=null;if(this.dataset.fb)this.src=this.dataset.fb;"` : '';
      const ref = m.photoUrl ? ' referrerpolicy="no-referrer"' : '';
      return `<div class="pin-photo pp-ac${pendCls}" style="border-color:${m.color}"><img src="${escHtml(imgSrc)}" alt=""${ref}${fb}><span class="pp-em">${badgeEm}</span></div>`;
    }
    return `<div class="pin${pendCls}" style="background:${m.color}"><span>${badgeEm}</span></div>`;
  }

  function imgTag(cls, m) {
    const src = m.photoUrl || m.thumb;
    if (!src) return '';
    const fb = (m.photoUrl && m.thumb) ? ` data-fb="${escHtml(m.thumb)}" onerror="this.onerror=null;if(this.dataset.fb)this.src=this.dataset.fb;"` : '';
    const ref = m.photoUrl ? ' referrerpolicy="no-referrer"' : '';
    return `<img class="${cls}" src="${escHtml(src)}" alt="${escHtml(m.name)}"${ref}${fb}>`;
  }

  function makeHoverHtml(m) {
    const thumb = imgTag('hc-img', m);
    const avCls = m.status === 'pending_2027' ? 'hc-avail pending' : 'hc-avail';
    const typeLbl = m.unitType === 'house' ? '1 celý dům' : '2 jednotky';
    return `
      ${thumb}
      <div class="hc-body">
        <span class="pop-cat" style="background:${m.color};font-size:10px;padding:1px 6px;">${m.subEmoji} ${escHtml(m.subName)}</span>
        <div class="hc-title">${escHtml(m.name)}</div>
        <div class="${avCls}">${escHtml(m.availBadge)}</div>
        <div class="hc-meta">${escHtml(m.place)} · ${typeLbl} · ${m.bedrooms} lož. · ${m.bathrooms} koup.</div>
        <div class="hc-desc">${escHtml(m.beds)}</div>
        <div class="hc-foot">Klikni pro odkazy a detail →</div>
      </div>`;
  }

  function makePopupHtml(m) {
    const thumb = imgTag('pop-thumb', m);
    const avCls = m.status === 'pending_2027' ? 'pop-avail pending' : 'pop-avail';
    const typeLbl = m.unitType === 'house' ? '1 celý dům' : '2 jednotky';
    const links = [];
    if (m.booking) links.push(`<a class="bk" href="${escHtml(m.booking)}" target="_blank" rel="noopener">Booking (7 os.)</a>`);
    if (m.airbnb) links.push(`<a class="ab" href="${escHtml(m.airbnb)}" target="_blank" rel="noopener">Airbnb</a>`);
    if (m.url) links.push(`<a href="${escHtml(m.url)}" target="_blank" rel="noopener">🌐 ${escHtml(m.urlLabel || 'Web')}</a>`);
    links.push(`<a href="${escHtml(m.mapycz)}" target="_blank" rel="noopener">Mapy.cz</a>`);
    links.push(`<a href="${escHtml(m.gmaps)}" target="_blank" rel="noopener">Google Maps</a>`);
    const rateHtml = `<div class="rate-box compact" data-rate-type="accom" data-rate-id="${escHtml(m.id)}"><button type="button" class="rate-like">♡ Líbí se</button><div class="rate-stars">${[1,2,3,4,5].map(n => `<button type="button" class="rate-star" data-star="${n}" aria-label="${n} z 5">★</button>`).join('')}</div></div>`;
    return `
      <span class="pop-cat" style="background:${m.color};">${m.subEmoji} ${escHtml(m.subName)}</span>
      <div class="pop-title">${escHtml(m.name)}</div>
      ${thumb}
      <div class="${avCls}">${escHtml(m.availBadge)}</div>
      <div class="pop-meta">${escHtml(m.place)}${m.ratingText ? ' · ⭐ ' + escHtml(m.ratingText) : ''}</div>
      <div class="pop-desc"><strong>${typeLbl} · ${m.bedrooms} lož. · ${m.bathrooms} koup. · ${m.sofaBeds} gauč</strong><br>${escHtml(m.beds)}<br><em>Kuchyň:</em> ${escHtml(m.kitchen)}<br>${escHtml(m.priceNote)}</div>
      ${rateHtml}
      <div class="pop-links">${links.join('')}</div>`;
  }

  function render(fitMode) {
    const shown = SI_DATA.items.filter(matches);
    const markers = shown.map(m => ({
      id: m.id, lat: m.lat, lon: m.lon, title: m.name, isAc: true,
      html: pinHtml(m), hoverHtml: makeHoverHtml(m), popupHtml: makePopupHtml(m),
    }));
    map.setData([], markers, fitMode === 'fit');
    if (fitMode === 'fit' && shown.length) {
      map.fitBounds(shown.map(m => [m.lat, m.lon]), 48);
    }

    // Sync cards, medallions, and comparison table rows
    document.querySelectorAll('.medallion[data-focus]').forEach(el => {
      const m = byId[el.dataset.focus];
      el.classList.toggle('is-hidden-filter', !m || !matches(m));
    });
    ['sava', 'bohinj', 'soca'].forEach(sid => {
      let vis = 0;
      document.querySelectorAll(`.ac-card.si-${sid}`).forEach(card => {
        const m = byId[card.dataset.id];
        const ok = !!m && matches(m);
        card.classList.toggle('is-hidden-filter', !ok);
        if (ok) vis++;
      });
      const emptyEl = document.getElementById(`si-empty-${sid}`);
      if (emptyEl) emptyEl.classList.toggle('show', vis === 0);
    });
    document.querySelectorAll('#si-table-body tr[data-id]').forEach(tr => {
      const m = byId[tr.dataset.id];
      tr.classList.toggle('is-hidden-filter', !m || !matches(m));
    });

    const avCnt = shown.filter(m => m.status === 'available').length;
    const pdCnt = shown.filter(m => m.status === 'pending_2027').length;
    statusEl.textContent = `Zobrazeno ${shown.length} / ${SI_DATA.items.length} ubytování (✅ ${avCnt} živě volných · ⏳ ${pdCnt} neotevřených pro 07/2027). Klikni na špendlík pro detail a odkazy.`;
    if (window.syncPrefsUI) window.syncPrefsUI();
  }

  function applySort() {
    const tbody = document.getElementById('si-table-body');
    const rows = Array.from(tbody.querySelectorAll('tr[data-id]'));
    rows.sort((a, b) => {
      const ma = byId[a.dataset.id], mb = byId[b.dataset.id];
      if (activeSort === 'price') return ma.priceEur - mb.priceEur;
      if (activeSort === 'rating') return (mb.rating || 0) - (ma.rating || 0) || ma.priceEur - mb.priceEur;
      if (activeSort === 'sub') return ma.subregion.localeCompare(mb.subregion) || ma.priceEur - mb.priceEur;
      return 0;
    });
    rows.forEach(r => tbody.appendChild(r));
  }

  function openTab(tabId) {
    document.querySelectorAll('.tabs [role="tab"]').forEach(btn => {
      btn.setAttribute('aria-selected', btn.dataset.tab === tabId ? 'true' : 'false');
    });
    document.querySelectorAll('.tabpanel').forEach(p => {
      p.hidden = p.dataset.panel !== tabId;
    });
    try { history.replaceState(null, '', '#' + tabId); } catch (_) {}
  }
  document.querySelectorAll('.tabs [role="tab"]').forEach(btn => {
    btn.addEventListener('click', () => openTab(btn.dataset.tab));
  });
  const initHash = location.hash.replace('#', '');
  if (initHash && document.querySelector(`.tabpanel[data-panel="${initHash}"]`)) openTab(initHash);

  // Basemap controls
  document.querySelectorAll('[data-prov]').forEach(btn => {
    btn.addEventListener('click', () => {
      document.querySelectorAll('[data-prov]').forEach(b => b.classList.toggle('active', b === btn));
      map.setProvider(btn.dataset.prov);
    });
  });
  let bordersOn = true;
  document.getElementById('si-btn-borders').addEventListener('click', e => {
    bordersOn = !bordersOn;
    e.currentTarget.classList.toggle('active', bordersOn);
    map.setBorders(bordersOn);
  });
  document.getElementById('si-btn-photopins').addEventListener('click', e => {
    photoPins = !photoPins;
    e.currentTarget.classList.toggle('active', photoPins);
    e.currentTarget.textContent = photoPins ? '🖼️ Fotopiny' : '📍 Ikony';
    render(null);
  });
  document.getElementById('si-btn-fit').addEventListener('click', () => {
    map.closePopup();
    render('fit');
  });

  // Filters
  document.querySelectorAll('[data-sub]').forEach(btn => {
    btn.addEventListener('click', () => {
      activeSub = btn.dataset.sub;
      document.querySelectorAll('[data-sub]').forEach(b => b.classList.toggle('active', b === btn));
      map.closePopup();
      render('fit');
      if (activeSub !== 'all') openTab(activeSub);
    });
  });
  document.querySelectorAll('[data-status]').forEach(btn => {
    btn.addEventListener('click', () => {
      activeStatus = btn.dataset.status;
      document.querySelectorAll('[data-status]').forEach(b => b.classList.toggle('active', b === btn));
      map.closePopup();
      render(null);
    });
  });
  document.querySelectorAll('[data-type]').forEach(btn => {
    btn.addEventListener('click', () => {
      activeType = btn.dataset.type;
      document.querySelectorAll('[data-type]').forEach(b => b.classList.toggle('active', b === btn));
      map.closePopup();
      render(null);
    });
  });
  document.querySelectorAll('[data-sort]').forEach(btn => {
    btn.addEventListener('click', () => {
      activeSort = btn.dataset.sort;
      document.querySelectorAll('[data-sort]').forEach(b => b.classList.toggle('active', b === btn));
      applySort();
    });
  });

  // Focus pin from card / medallion / table
  document.addEventListener('click', e => {
    const el = e.target.closest('[data-focus]');
    if (!el) return;
    const m = byId[el.dataset.focus];
    if (!m) return;
    if (!matches(m)) {
      activeSub = 'all'; activeStatus = 'all'; activeType = 'all';
      document.querySelectorAll('[data-sub]').forEach(b => b.classList.toggle('active', b.dataset.sub === 'all'));
      document.querySelectorAll('[data-status]').forEach(b => b.classList.toggle('active', b.dataset.status === 'all'));
      document.querySelectorAll('[data-type]').forEach(b => b.classList.toggle('active', b.dataset.type === 'all'));
      render(null);
    }
    mapSec.scrollIntoView({ behavior: 'smooth', block: 'start' });
    setTimeout(() => {
      map.setView(m.lat, m.lon, 12);
      map.openPopup(m.id, [m.lat, m.lon], makePopupHtml(m));
      if (window.syncPrefsUI) window.syncPrefsUI();
    }, 220);
  });

  // Avail bars per subregion (sync regional + item links for 7 guests)
  document.querySelectorAll('.avail-bar').forEach(bar => {
    const sid = bar.dataset.subregion;
    const regQ = bar.dataset.regionQ;
    const regSlug = bar.dataset.regionSlug;
    const inEl = bar.querySelector('[data-avail-in]');
    const outEl = bar.querySelector('[data-avail-out]');
    const rmEl = bar.querySelector('[data-avail-rooms]');
    const bkReg = bar.querySelector('[data-avail-bk]');
    const abReg = bar.querySelector('[data-avail-ab]');
    const hoReg = bar.querySelector('[data-avail-ho]');
    function syncLinks() {
      const ci = inEl.value, co = outEl.value, nr = parseInt(rmEl.value, 10) || 1;
      if (!ci || !co || co <= ci) return;
      if (bkReg) bkReg.href = buildBookingRegion7(regQ, ci, co, nr);
      if (abReg) abReg.href = buildAirbnbRegion7(regSlug, ci, co);
      if (hoReg) hoReg.href = buildHoliduRegion7(regSlug, ci, co);
      document.querySelectorAll(`.ac-card.si-${sid}`).forEach(card => {
        const m = byId[card.dataset.id];
        if (!m) return;
        const bkA = card.querySelector('a.bk');
        if (bkA) {
          bkA.href = buildBooking7(m, ci, co, nr);
          m.booking = bkA.href;
        }
        const abA = card.querySelector('a.ab');
        if (abA && m.airbnbBase) {
          abA.href = buildAirbnbListing7(m.airbnbBase, ci, co);
          m.airbnb = abA.href;
        }
      });
    }
    inEl.addEventListener('change', syncLinks);
    outEl.addEventListener('change', syncLinks);
    rmEl.addEventListener('change', syncLinks);
  });

  // KML export
  document.getElementById('si-btn-kml').addEventListener('click', () => {
    const parts = [
      '<?xml version="1.0" encoding="UTF-8"?>',
      '<kml xmlns="http://www.opengis.net/kml/2.2"><Document>',
      '<name>Slovinsko hory 2027 — 34 ubytování (18.–23. 7. 2027, 7 os., max 40 tis. Kč)</name>',
    ];
    SI_DATA.zones.forEach(z => {
      parts.push(`<Folder><name>${xmlEsc(z.emoji + ' ' + z.name)}</name>`);
      SI_DATA.items.filter(m => m.subregion === z.id).forEach(m => {
        const desc = [m.availBadge, m.place, `${m.bedrooms} lož., ${m.bathrooms} koup., ${m.sofaBeds} gauč`, m.beds, 'Kuchyň: ' + m.kitchen, m.priceNote, m.booking ? 'Booking: ' + m.booking : '', m.airbnb ? 'Airbnb: ' + m.airbnb : '', m.url ? 'Web: ' + m.url : ''].filter(Boolean).join('\n');
        parts.push(`<Placemark><name>${xmlEsc(m.name + ' (' + m.priceEur + ' €)')}</name><description>${xmlEsc(desc)}</description><Point><coordinates>${m.lon},${m.lat},0</coordinates></Point></Placemark>`);
      });
      parts.push('</Folder>');
    });
    parts.push('</Document></kml>');
    const blob = new Blob([parts.join('\n')], { type: 'application/vnd.google-earth.kml+xml;charset=utf-8' });
    const a = document.createElement('a');
    a.href = URL.createObjectURL(blob);
    a.download = 'ubytovani-slovinsko-hory-2027.kml';
    document.body.appendChild(a);
    a.click();
    setTimeout(() => { URL.revokeObjectURL(a.href); a.remove(); }, 500);
  });

  render('fit');
  applySort();
})();
"""


def build_si_mountains_page(thumbs: dict[str, str], prefs_catalog_json: str) -> str:
    zone_by_id = {z["id"]: z for z in SI_MOUNTAIN_ZONES}
    items_payload = []
    medallions = []
    total_avail = sum(1 for a in SI_MOUNTAIN_ACCOMMODATIONS if a["status"] == "available")
    total_pend = sum(1 for a in SI_MOUNTAIN_ACCOMMODATIONS if a["status"] == "pending_2027")
    total_cnt = len(SI_MOUNTAIN_ACCOMMODATIONS)

    for ac in SI_MOUNTAIN_ACCOMMODATIONS:
        z = zone_by_id[ac["subregion"]]
        czk = round(ac["price_eur"] * SI_EUR_CZK)
        czk_fmt = f"{czk:,}".replace(",", " ")
        avail_badge = (
            f"✅ Volné 18.–23. 7. 2027 · {ac['price_eur']} € (~{czk_fmt} Kč)"
            if ac["status"] == "available"
            else f"⏳ 07/2027 neotevřen · orient. ~{ac['price_eur']} € (~{czk_fmt} Kč)"
        )
        loc_key = ACCOM_LOCALITY_THUMBS.get(ac["id"])
        fb_thumb = thumbs.get(loc_key) if loc_key else None
        bk_href = booking_url_7(ac["booking_q"], SI_CHECKIN, SI_CHECKOUT, no_rooms=ac["rooms"], direct_url=ac["booking_direct"]) if (ac["booking_direct"] or ac["booking_q"]) else None
        ab_href = airbnb_listing_url_7(ac["airbnb_url"], SI_CHECKIN, SI_CHECKOUT) if ac["airbnb_url"] else None
        items_payload.append({
            "id": ac["id"],
            "subregion": ac["subregion"],
            "subName": z["name"],
            "subEmoji": z["emoji"],
            "color": z["color"],
            "name": ac["name"],
            "place": ac["place"],
            "lat": ac["lat"],
            "lon": ac["lon"],
            "status": ac["status"],
            "availBadge": avail_badge,
            "priceEur": ac["price_eur"],
            "priceCzk": czk,
            "priceNote": ac["price_note"],
            "unitType": ac["unit_type"],
            "rooms": ac["rooms"],
            "bedrooms": ac["bedrooms"],
            "bathrooms": ac["bathrooms"],
            "sofaBeds": ac["sofa_beds"],
            "beds": ac["beds"],
            "kitchen": ac["kitchen"],
            "rating": ac["rating"],
            "ratingText": ac["rating_text"],
            "booking": bk_href,
            "bookingDirect": ac["booking_direct"],
            "bookingQ": ac["booking_q"],
            "airbnb": ab_href,
            "airbnbBase": ac["airbnb_url"],
            "url": ac["url"],
            "urlLabel": ac["url_label"],
            "gmaps": gmaps_search_url(f"{ac['name']} {ac['place']}"),
            "mapycz": mapycz_url(ac["lat"], ac["lon"]),
            "thumb": fb_thumb,
            "photoUrl": ac["photo_url"],
        })
        src = ac["photo_url"] or fb_thumb
        if src:
            fb_attr = f' data-fb="{esc(fb_thumb)}" onerror="this.onerror=null;if(this.dataset.fb)this.src=this.dataset.fb;"' if (ac["photo_url"] and fb_thumb) else ""
            ref_attr = ' referrerpolicy="no-referrer"' if ac["photo_url"] else ""
            st_lbl = "✅ Volné" if ac["status"] == "available" else "⏳ Poptat"
            medallions.append(
                f'<button type="button" class="medallion" data-focus="{esc(ac["id"])}" title="{esc(ac["name"])}">'
                f'<img src="{esc(src)}" alt="{esc(ac["name"])}" loading="lazy"{ref_attr}{fb_attr}>'
                f'<b>{z["emoji"]} {esc(ac["name"])}</b>'
                f'<small>{st_lbl} · {ac["price_eur"]} €</small></button>'
            )

    def render_zone_panel(z: dict) -> str:
        z_items = sorted([a for a in SI_MOUNTAIN_ACCOMMODATIONS if a["subregion"] == z["id"]], key=lambda x: (0 if x["status"] == "available" else 1, x["price_eur"]))
        z_av = sum(1 for a in z_items if a["status"] == "available")
        z_pd = len(z_items) - z_av
        bk_reg = booking_region_url_7(z["region_q"], SI_CHECKIN, SI_CHECKOUT, 1)
        ab_reg = airbnb_region_url_7(z["region_slug"], SI_CHECKIN, SI_CHECKOUT)
        ho_reg = holidu_region_url_7(z["region_slug"], SI_CHECKIN, SI_CHECKOUT)
        gm_reg = gmaps_search_url(f"ubytování {z['region_q']}")
        cards = []
        for ac in z_items:
            czk = round(ac["price_eur"] * SI_EUR_CZK)
            czk_fmt = f"{czk:,}".replace(",", " ")
            is_pend = ac["status"] == "pending_2027"
            avail_cls = "ac-avail pending" if is_pend else "ac-avail"
            avail_txt = (
                f"⏳ Kalendář 07/2027 zatím neotevřen · orient. ~{ac['price_eur']} € (~{czk_fmt} Kč)"
                if is_pend
                else f"✅ Volné 18.–23. 7. 2027 · {ac['price_eur']} € (~{czk_fmt} Kč)"
            )
            loc_key = ACCOM_LOCALITY_THUMBS.get(ac["id"])
            fb_thumb = thumbs.get(loc_key) if loc_key else ""
            photo_url = ac["photo_url"]
            main_img = photo_url or fb_thumb
            badge_lbl = "📷 Zdroj / web" if photo_url else "🗺️ Okolí (Wikimedia)"
            if main_img:
                fb_attr = f' data-fb="{esc(fb_thumb)}" onerror="this.onerror=null;if(this.dataset.fb)this.src=this.dataset.fb;"' if (photo_url and fb_thumb) else ""
                ref_attr = ' referrerpolicy="no-referrer"' if photo_url else ""
                photo_html = f'<div class="ac-photo"><img src="{esc(main_img)}" alt="{esc(ac["name"])}" loading="lazy"{ref_attr}{fb_attr}><span class="photo-badge">{badge_lbl}</span></div>'
            else:
                photo_html = ""
            type_lbl = "🏠 1 celý dům" if ac["unit_type"] == "house" else "🏘️ 2 jednotky"
            sofa_lbl = "0 gaučů" if ac["sofa_beds"] == 0 else "1 gauč (jen dítě)"
            rate_pill = f'<span class="si-spec rate">⭐ {esc(ac["rating_text"])}</span>' if ac["rating"] else f'<span class="si-spec">{esc(ac["rating_text"])}</span>'
            bk_href = booking_url_7(ac["booking_q"], SI_CHECKIN, SI_CHECKOUT, no_rooms=ac["rooms"], direct_url=ac["booking_direct"]) if (ac["booking_direct"] or ac["booking_q"]) else None
            ab_href = airbnb_listing_url_7(ac["airbnb_url"], SI_CHECKIN, SI_CHECKOUT) if ac["airbnb_url"] else None
            links = [f'<button type="button" class="loc" data-focus="{esc(ac["id"])}">📍 Ukázat na mapě</button>']
            if bk_href:
                bk_lbl = "Booking (7 os.)" if ac["booking_direct"] else "Hledat na Bookingu"
                links.append(f'<a class="bk" href="{esc(bk_href)}" target="_blank" rel="noopener">{bk_lbl}</a>')
            if ab_href:
                links.append(f'<a class="ab" href="{esc(ab_href)}" target="_blank" rel="noopener">Airbnb</a>')
            if ac["url"]:
                links.append(f'<a href="{esc(ac["url"])}" target="_blank" rel="noopener">🌐 {esc(ac["url_label"] or "Oficiální web")}</a>')
            links.append(f'<a href="{esc(mapycz_url(ac["lat"], ac["lon"]))}" target="_blank" rel="noopener">Mapy.cz</a>')
            links.append(f'<a href="{esc(gmaps_search_url(ac["name"] + " " + ac["place"]))}" target="_blank" rel="noopener">Google Maps</a>')
            cards.append(f"""
            <article class="ac-card si-{esc(z['id'])}" data-id="{esc(ac['id'])}">
              {photo_html}
              <div class="ac-body">
                <h4>{z['emoji']} {esc(ac['name'])}</h4>
                <div class="muted">{esc(ac['place'])}</div>
                <div class="{avail_cls}">{esc(avail_txt)}</div>
                <div class="si-specs">
                  <span class="si-spec">{type_lbl}</span>
                  <span class="si-spec ok">{ac['bedrooms']} lož. · {ac['bathrooms']} koup.</span>
                  <span class="si-spec ok">{sofa_lbl}</span>
                  {rate_pill}
                </div>
                <p class="si-detail-line"><strong>Cena (5 n., 7 os.):</strong> {esc(ac['price_note'])}</p>
                <p class="si-detail-line"><strong>Postele:</strong> {esc(ac['beds'])}</p>
                <p class="si-detail-line"><strong>Kuchyň:</strong> {esc(ac['kitchen'])}</p>
                <p style="font-size:13.5px;margin:6px 0 3px;">{esc(ac['desc'])}</p>
                <p class="muted" style="margin:4px 0 0;"><strong>Tip:</strong> {esc(ac['tip'])}</p>
                <p class="muted" style="font-size:11.5px;margin:4px 0 0;"><em>Zdroj:</em> {esc(ac['source_note'])}</p>
                {render_rate_box_html("accom", ac["id"])}
              </div>
              <div class="ac-links">{"".join(links)}</div>
            </article>""")
        return f"""
        <section class="tabpanel" data-panel="{esc(z['id'])}"{"" if z['id'] == "sava" else " hidden"}>
          <h2>{z['emoji']} {esc(z['full_name'])}</h2>
          <p class="muted">{esc(z['desc'])} · Celkem <strong>{len(z_items)}</strong> ubytování (<strong>✅ {z_av} živě volných</strong> · <strong>⏳ {z_pd} zatím neotevřený kalendář 07/2027</strong>).</p>
          <div class="avail-bar" data-subregion="{esc(z['id'])}" data-region-q="{esc(z['region_q'])}" data-region-slug="{esc(z['region_slug'])}">
            <div class="avail-controls">
              <strong style="color:#0f172a;">🔎 Kontrola dostupnosti (5 dosp. + 2 děti 13 &amp; 15):</strong>
              <label>Od <input type="date" data-avail-in value="{SI_CHECKIN}"></label>
              <label>Do <input type="date" data-avail-out value="{SI_CHECKOUT}"></label>
              <label>Jednotky <select data-avail-rooms>
                <option value="1" selected>1 celý dům / apartmán (7 os.)</option>
                <option value="2">2 samostatné jednotky</option>
              </select></label>
            </div>
            <div class="avail-links">
              <a class="bk-reg" data-avail-bk href="{esc(bk_reg)}" target="_blank" rel="noopener">🔵 Booking – {esc(z['name'])} (7 os.)</a>
              <a class="ab-reg" data-avail-ab href="{esc(ab_reg)}" target="_blank" rel="noopener">🔴 Airbnb – {esc(z['name'])} (7 os.)</a>
              <a class="ho-reg" data-avail-ho href="{esc(ho_reg)}" target="_blank" rel="noopener">🟢 Holidu – {esc(z['name'])} (7 os.)</a>
              <a href="{esc(gm_reg)}" target="_blank" rel="noopener">📍 Google Maps – oblast</a>
            </div>
          </div>
          <div class="cards-grid">{"".join(cards)}</div>
          <div class="si-sub-empty" id="si-empty-{esc(z['id'])}">Aktuálním filtrům neodpovídá v této oblasti žádné ubytování. Zkus přepnout filtr dostupnosti nebo typu nad mapou.</div>
        </section>"""

    # Comparison table rows
    table_rows = []
    for ac in sorted(SI_MOUNTAIN_ACCOMMODATIONS, key=lambda x: x["price_eur"]):
        z = zone_by_id[ac["subregion"]]
        czk = round(ac["price_eur"] * SI_EUR_CZK)
        czk_fmt = f"{czk:,}".replace(",", " ")
        st_pill = '<span class="pill" style="background:#059669;">✅ Volné</span>' if ac["status"] == "available" else '<span class="pill" style="background:#d97706;">⏳ Neotevřen</span>'
        tp_lbl = "1 dům" if ac["unit_type"] == "house" else "2 jedn."
        bk_href = booking_url_7(ac["booking_q"], SI_CHECKIN, SI_CHECKOUT, no_rooms=ac["rooms"], direct_url=ac["booking_direct"]) if (ac["booking_direct"] or ac["booking_q"]) else None
        ab_href = airbnb_listing_url_7(ac["airbnb_url"], SI_CHECKIN, SI_CHECKOUT) if ac["airbnb_url"] else None
        links = [f'<button type="button" class="btn btn-sm" data-focus="{esc(ac["id"])}">📍 Mapa</button>']
        if bk_href:
            links.append(f'<a class="btn btn-sm" style="background:#003580;color:#fff;border-color:#003580;text-decoration:none;" href="{esc(bk_href)}" target="_blank" rel="noopener">Booking</a>')
        if ab_href:
            links.append(f'<a class="btn btn-sm" style="background:#fff1f2;color:#be123c;border-color:#fecdd3;text-decoration:none;" href="{esc(ab_href)}" target="_blank" rel="noopener">Airbnb</a>')
        if ac["url"]:
            links.append(f'<a class="btn btn-sm" style="text-decoration:none;" href="{esc(ac["url"])}" target="_blank" rel="noopener">Web</a>')
        table_rows.append(f"""
        <tr data-id="{esc(ac['id'])}">
          <td><strong>{esc(ac['name'])}</strong><br><span class="muted">{esc(ac['place'])}</span>{render_rate_box_html("accom", ac["id"], compact=True)}</td>
          <td><span class="pill" style="background:{z['color']};">{z['emoji']} {esc(z['name'])}</span></td>
          <td>{st_pill}</td>
          <td style="font-size:12.5px;"><strong>{tp_lbl} · {ac['bedrooms']} lož. · {ac['bathrooms']} koup.</strong><br>{esc(ac['beds'])}</td>
          <td style="font-size:12.5px;">{esc(ac['kitchen'])}</td>
          <td class="num"><strong>{ac['price_eur']} €</strong><br><span class="muted">~{czk_fmt} Kč</span></td>
          <td class="num">{f"⭐ {ac['rating']:.1f}" if ac['rating'] else "—"}</td>
          <td><div style="display:flex;flex-wrap:wrap;gap:4px;">{"".join(links)}</div></td>
        </tr>""")

    si_payload_json = json.dumps(
        {"zones": SI_MOUNTAIN_ZONES, "items": items_payload},
        ensure_ascii=False, separators=(",", ":")
    ).replace("</", "<\\/")

    z_counts = {z["id"]: sum(1 for a in SI_MOUNTAIN_ACCOMMODATIONS if a["subregion"] == z["id"]) for z in SI_MOUNTAIN_ZONES}
    sub_buttons = [f'<button type="button" class="btn btn-sm active" data-sub="all">Všechny ({total_cnt})</button>']
    for z in SI_MOUNTAIN_ZONES:
        sub_buttons.append(f'<button type="button" class="btn btn-sm" data-sub="{esc(z["id"])}">{z["emoji"]} {esc(z["name"])} ({z_counts[z["id"]]})</button>')

    panels_html = "".join(render_zone_panel(z) for z in SI_MOUNTAIN_ZONES)
    tab_buttons = "".join(
        f'<button type="button" role="tab" data-tab="{esc(z["id"])}" aria-selected="{"true" if z["id"] == "sava" else "false"}">{z["emoji"]} {esc(z["name"])} ({z_counts[z["id"]]})</button>'
        for z in SI_MOUNTAIN_ZONES
    ) + f'<button type="button" role="tab" data-tab="srovnani" aria-selected="false">📊 Srovnávací tabulka ({total_cnt})</button>'

    return f"""<!doctype html>
<html lang="cs">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="robots" content="noindex, nofollow">
<title>Slovinské hory 2027 — Mapa {total_cnt} ubytování (18.–23. 7., 7 os., ≤ 40 tis. Kč)</title>
<style>{BASE_CSS}{SI_EXTRA_CSS}</style>
</head>
<body>
<header>
  <div class="crumb">Letní dovolená 2027 · Výhradně Slovinsko · 5 nocí: Ne 18. 7. – Pá 23. 7. 2027 · 7 osob (5 dosp. + 2 děti 13 &amp; 15)</div>
  <h1>🇸🇮 Slovinské Julské Alpy: {total_cnt} ověřených ubytování do 40 000 Kč</h1>
  <p>Samostatná interaktivní mapa pro 3 podoblasti z mapy (Horní Sáva, Bohinj a okolí, Údolí Soči). Každý objekt splňuje strop ≤ 1 600 € / 5 nocí, ≥ 2 koupelny, 3+ ložnice (nebo 2 samostatné jednotky), pevné postele pro všechny dospělé a vybavenou kuchyň. Živě volné nabídky (✅) jsou jasně odděleny od objektů se zatím neotevřeným letním kalendářem 2027 (⏳).</p>
  {nav_html("ubytovani-slovinsko-hory.html")}
</header>

<main>
  <div class="kpi">
    <div class="g"><b>{total_cnt} ubytování</b><small>✅ {total_avail} živě volných · ⏳ {total_pend} neotevřených 07/2027</small></div>
    <div class="b"><b>≤ 40 000 Kč / 5 nocí</b><small>Strop ~1 600 € celkem za všech 7 osob (vlastní vaření)</small></div>
    <div class="v"><b>18.–23. 7. 2027</b><small>Ne–Pá · 5 dospělých + 2 děti (13 a 15 let)</small></div>
    <div class="o"><b>≥ 2 koupelny</b><small>1 dům (3+ lož.) nebo 2 jedn. · bez gaučů pro dospělé</small></div>
  </div>

  <p class="note info"><strong>Jak číst stavy 2027 (ověřeno 30.–31. 12. 2026):</strong> Řada slovinských ubytování má na Bookingu / Airbnb ~6měsíční okno (otevřeno zatím jen do května nebo června 2027), případně přijímá rezervace jen napřímo e-mailem. Objekty <strong>⏳</strong> proto nejsou vyřazené — jsou zřetelně označené <strong>čárkovaným rámečkem na mapě</strong> a mají uveden zdroj orientační ceny.</p>

  <section class="map-card">
    <div class="controls-row">
      <span class="lbl">Podklad:</span>
      <button type="button" class="btn btn-sm active" data-prov="esri">Esri</button>
      <button type="button" class="btn btn-sm" data-prov="topo">Topo</button>
      <button type="button" class="btn btn-sm" data-prov="osm">OSM</button>
      <button type="button" class="btn btn-sm" data-prov="offline">Offline vektor</button>
      <button type="button" class="btn btn-sm active" id="si-btn-borders">🚧 Hranice</button>
      <button type="button" class="btn btn-sm active" id="si-btn-photopins">🖼️ Fotopiny</button>
      <button type="button" class="btn btn-sm secondary" id="si-btn-fit">🔍 Přiblížit vše</button>
      <button type="button" class="btn btn-sm kml" id="si-btn-kml">📥 Stáhnout KML</button>
    </div>
    <div class="controls-row">
      <span class="lbl">Oblast:</span>
      {"".join(sub_buttons)}
      <span class="lbl" style="margin-left:10px;">Stav 2027:</span>
      <button type="button" class="btn btn-sm active" data-status="all">Vše</button>
      <button type="button" class="btn btn-sm" data-status="available">✅ Živě volné ({total_avail})</button>
      <button type="button" class="btn btn-sm" data-status="pending_2027">⏳ Neotevřený kalendář ({total_pend})</button>
    </div>
    <div class="controls-row">
      <span class="lbl">Typ:</span>
      <button type="button" class="btn btn-sm active" data-type="all">Vše</button>
      <button type="button" class="btn btn-sm" data-type="house">🏠 1 dům (3+ lož.)</button>
      <button type="button" class="btn btn-sm" data-type="two_units">🏘️ 2 samostatné jednotky</button>
    </div>
    <div id="si-map" class="map-canvas" style="height:540px;" aria-label="Interaktivní mapa {total_cnt} ubytování ve slovinských Julských Alpách"></div>
    <div class="map-status">
      <span id="si-status">Načítám mapu…</span>
      <span class="muted">Barva pinu = podoblast · plný rámeček = ✅ volné · čárkovaný rámeček = ⏳ neotevřený kalendář 07/2027.</span>
    </div>
    <div class="legend-bar">
      <span class="legend-item"><span class="dot" style="background:#0b6e4f;"></span>🏔️ Horní Sáva ({z_counts['sava']})</span>
      <span class="legend-item"><span class="dot" style="background:#0284c7;"></span>🏞️ Bohinj a okolí ({z_counts['bohinj']})</span>
      <span class="legend-item"><span class="dot" style="background:#7c3aed;"></span>🌊 Údolí Soči / Posočje ({z_counts['soca']})</span>
      <span class="legend-item">·</span>
      <span class="legend-item">✅ živě volné 18.–23. 7. 2027</span>
      <span class="legend-item">⏳ kalendář 07/2027 zatím neotevřen (poptat napřímo / hlídat otevření)</span>
    </div>
    <div class="medallion-strip">{"".join(medallions)}</div>
  </section>

  <div class="tabs" role="tablist">{tab_buttons}</div>
  {panels_html}

  <section class="tabpanel" data-panel="srovnani" hidden>
    <h2>📊 Srovnávací tabulka všech {total_cnt} ubytování</h2>
    <div class="si-sort-bar">
      <span class="muted"><strong>Seřadit:</strong></span>
      <button type="button" class="btn btn-sm active" data-sort="price">Cena ↑</button>
      <button type="button" class="btn btn-sm" data-sort="rating">Hodnocení ↓</button>
      <button type="button" class="btn btn-sm" data-sort="sub">Podoblast A→Z</button>
    </div>
    <div class="table-wrap"><table>
      <thead><tr><th>Objekt &amp; obec</th><th>Oblast</th><th>Stav 2027</th><th>Dispozice &amp; postele</th><th>Kuchyň</th><th class="num">Cena 5n (7 os.)</th><th class="num">Hodn.</th><th>Odkazy</th></tr></thead>
      <tbody id="si-table-body">{"".join(table_rows)}</tbody>
    </table></div>
  </section>
</main>

<script>
const PREFS_CATALOG = {prefs_catalog_json};
{PREFS_JS}
{VEC_BASE_JS}
const SI_DATA = {si_payload_json};
{SI_MOUNTAINS_JS}
</script>
</body>
</html>
"""


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    cache = load_cache()
    print("Stahuji / ověřuji náhledy z Wikimedia Commons...")
    thumbs = ensure_thumbnails()
    print(f"  -> k dispozici {len(thumbs)}/{len(THUMB_SOURCES)} fotomedailonků")
    prefs_catalog_json = json.dumps(build_prefs_catalog(), ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    all_routes: dict[str, dict[int, dict]] = {}
    fallbacks = 0

    for v in VARIANTS:
        print(f"Zpracovávám {v['short_title']}...")
        v_routes: dict[int, dict] = {}
        for d in v["days"]:
            rd = fetch_route(d["route"], cache)
            v_routes[d["day"]] = rd
            if rd["fallback"]:
                fallbacks += 1
        all_routes[v["id"]] = v_routes
        save_cache(cache)

        html = build_variant_page(v, v_routes, thumbs, prefs_catalog_json)
        out_path = OUT_DIR / v["file"]
        out_path.write_text(html, encoding="utf-8")
        print(f"  -> {out_path.name} ({len(html)//1024} KB)")

    index_html = build_index_page(all_routes, thumbs, prefs_catalog_json)
    index_path = OUT_DIR / "index.html"
    index_path.write_text(index_html, encoding="utf-8")
    print(f"  -> index.html ({len(index_html)//1024} KB)")

    si_html = build_si_mountains_page(thumbs, prefs_catalog_json)
    si_path = OUT_DIR / "ubytovani-slovinsko-hory.html"
    si_path.write_text(si_html, encoding="utf-8")
    print(f"  -> {si_path.name} ({len(si_html)//1024} KB, {len(SI_MOUNTAIN_ACCOMMODATIONS)} ubytování)")
    print(f"Hotovo! Cache klíčů: {len(cache)}, fallbacků: {fallbacks}")


if __name__ == "__main__":
    main()
