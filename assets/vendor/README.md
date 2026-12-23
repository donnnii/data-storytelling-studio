# Vendored libraries (bundled for offline use)

| File | Library | Version | License | Source |
|---|---|---|---|---|
| `d3.v7.min.js` | D3.js (UMD bundle, exposes global `d3`) | 7.9.0 | ISC | https://cdn.jsdelivr.net/npm/d3@7.9.0/dist/d3.min.js |

Why vendored + why this build?

- The studio must work **offline** and straight from `file://`. CDN links break offline; ES-module
  imports from local files are blocked by browser CORS rules on `file://`.
- D3 v7 UMD is the current v7 line and exposes a global `d3` when loaded with a plain `<script>`.
- Copy `d3.v7.min.js` into a project as `assets/vendor/d3.v7.min.js` so `dashboard.html` can load
  it with a relative path.

No modifications were made to the library file. License: D3 — ISC (Mike Bostock).
