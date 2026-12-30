# AGENTS.md

Repository instructions for AI agents working in `dovolena-2027`.

## Source of truth
- `build_maps.py` is the single source of truth for all HTML pages (`index.html` and `varianta-*.html`).
- Never hand-edit generated HTML files; make all data, copy, link, and layout changes in `build_maps.py` and regenerate.

## Build & verification
- Regenerate all pages with:
  ```bash
  python3 build_maps.py
  ```
- Keep `routes_cache.json` committed so regeneration is fast and deterministic (0 OSRM fallbacks).
- After any change to HTML, CSS, JS, SVG, or routes, verify generated pages (`index.html` and affected `varianta-*.html`) in headless Playwright: 0 local console/page errors, working route/pin clicks, popup links, day filters, tabs, and offline vector mode.

## Privacy & GitHub Pages rules
- This repository is publicly hosted on GitHub Pages (`zdenekzed/dovolena-2027-f61d7eee4aea`) with an unguessable slug.
- Never commit personal or work data, emails, phone numbers, credentials, or local absolute home paths.
- Keep `.nojekyll`, `robots.txt` (`Disallow: /`), and `<meta name="robots" content="noindex, nofollow">` in all generated HTML files intact.
- Use the personal git identity configured via `~/.gitconfig` `includeIf` (never commit with a work email).
