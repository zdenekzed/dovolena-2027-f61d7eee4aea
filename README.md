# Letní dovolená 2027 — interaktivní mapy a itineráře

Plánování letní dovolené **18.–27. 7. 2027** (10 dní / 9 nocí, 8 osob, 2 auta z Prahy, 100 % EU / Schengen). Obsahuje **8 EU variant** (4 obrácené: italské moře 3 noci + člun 40 HP → hory 6 nocí; 4 původní: hory 6 nocí → zázemí / kras 3 noci).

- **Živá mapa (GitHub Pages):** https://zdenekzed.github.io/dovolena-2027-f61d7eee4aea/

## Struktura projektu

- `build_maps.py` — **jediný zdroj pravdy** a generátor všech HTML stránek (mapy, OSRM trasy, fotomedailonky, tabulky, KML export).
- `routes_cache.json` — lokální cache reálných silničních tras z OSRM.
- `index.html` — hlavní přehled s plynulým přepínáním všech 8 variant v jedné stránce.
- `ubytovani-slovinsko-hory.html` — samostatná interaktivní mapa ověřených ubytování ve slovinských horách (Horní Sáva, Bohinj a okolí, Údolí Soči; 18.–23. 7. 2027, 7 osob, strop ≤ 40 000 Kč / 1 600 €).
- `varianta-*.html` — samostatné vygenerované stránky pro každou variantu.
- `img/` — stažené náhledy z Wikimedia Commons (pro offline i rychlé načítání).
- `docs/` — textové podklady a podrobné 10denní itineráře v Markdownu:
  - `docs/dovolena-leto-2027-4-obracene-varianty-ABCD.md`
  - `docs/dovolena-leto-2027-4-varianty.md`
- `.nojekyll`, `robots.txt` — konfigurace GitHub Pages a zákaz indexování vyhledávači.

## Jak aktualizovat

1. Uprav data nebo šablony v `build_maps.py` (vygenerované `*.html` soubory neupravuj ručně).
2. Přegeneruj web:
   ```bash
   python3 build_maps.py
   ```
3. Ověř stránky v prohlížeči a změny nahraj na GitHub Pages:
   ```bash
   git add . && git commit -m "chore(maps): update itineraries" && git push
   ```
