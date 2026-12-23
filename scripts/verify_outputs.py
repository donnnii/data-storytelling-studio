#!/usr/bin/env python3
"""Verify a dashboard project folder.

Usage:
    python scripts/verify_outputs.py output/<project> [--screenshots] [--json build/verify/report.json]

Required deliverables: dashboard.html (interactive dashboard) + dashboard.pdf (static one-page PDF).
Recommended: dashboard-print.html (static source of the PDF), dashboard.png, data/story.json, README.md.
If dashboard-print.html exists it is rendered in print media to check the exact .page box, overflow,
text below 7 pt, PDF page count/size and PNG resolution.

Checks (static + headless browser via Chrome/Edge/Playwright):
  * required files exist; no {{placeholders}} remain; no external network dependencies
  * dashboard.html: no console/page errors, no external requests, charts rendered, no horizontal
    overflow at 1440x900 and 390x844, toggle/filter controls work, one h1, title/lang/viewport
  * dashboard-print.html (print media): exactly one .page, nothing clipped/outside, no text < 7pt, no scripts
  * dashboard.pdf: page count and page size; dashboard.png (optional): pixel size at 300 DPI
  * data/story.json parses as JSON; README.md exists
Exit code 0 = no FAIL items; 1 = at least one FAIL. WARN items are advisory.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from html.parser import HTMLParser
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

PT_TO_MM = 25.4 / 72.0
EXTERNAL_RE = re.compile(r"""(?:src|href|poster|data)\s*=\s*["']\s*(?:https?:)?//|url\(\s*["']?\s*(?:https?:)?//|@import\s+(?:url\()?\s*["']?\s*(?:https?:)?//""", re.I)
PLACEHOLDER_RE = re.compile(r"\{\{\s*[^{}]+\s*\}\}")
JS_EVENT_ATTR_RE = re.compile(r"\son[a-z]+\s*=\s*['\"]", re.I)


class ScanParser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.lang = None
        self.title = ""
        self._in_title = False
        self.has_viewport = False
        self.scripts = 0
        self.imgs_no_alt: list[str] = []
        self.imgs = 0
        self.forms = 0
        self.iframes = 0
        self.links_external: list[str] = []

    def handle_starttag(self, tag, attrs):
        a = {k.lower(): (v or "") for k, v in attrs}
        tag = tag.lower()
        if tag == "html":
            self.lang = a.get("lang")
        elif tag == "title":
            self._in_title = True
        elif tag == "meta" and a.get("name", "").lower() == "viewport":
            self.has_viewport = True
        elif tag == "script":
            self.scripts += 1
        elif tag == "img":
            self.imgs += 1
            if "alt" not in a:
                self.imgs_no_alt.append(a.get("src", "(no src)")[:60])
        elif tag == "form":
            self.forms += 1
        elif tag == "iframe":
            self.iframes += 1
        elif tag == "link" and a.get("href", "").strip().lower().startswith(("http://", "https://", "//")):
            self.links_external.append(a["href"])

    def handle_endtag(self, tag):
        if tag.lower() == "title":
            self._in_title = False

    def handle_data(self, data):
        if self._in_title:
            self.title += data


def _pdf_info(path: Path):
    try:
        from pypdf import PdfReader  # type: ignore
        r = PdfReader(str(path))
        box = r.pages[0].mediabox
        return len(r.pages), (float(box.width) * PT_TO_MM, float(box.height) * PT_TO_MM)
    except Exception:
        pass
    data = path.read_bytes()
    n = len(re.findall(rb"/Type\s*/Page[^s]", data))
    m = re.search(rb"/MediaBox\s*\[\s*([\d.]+)\s+([\d.]+)\s+([\d.]+)\s+([\d.]+)\s*\]", data)
    size = None
    if m:
        x0, y0, x1, y1 = (float(v) for v in m.groups())
        size = ((x1 - x0) * PT_TO_MM, (y1 - y0) * PT_TO_MM)
    return (n or None), size


def _png_size(path: Path):
    try:
        from PIL import Image  # type: ignore
        with Image.open(path) as im:
            return im.size
    except Exception:
        pass
    data = path.read_bytes()[:24]
    if data[:8] == b"\x89PNG\r\n\x1a\n":
        return int.from_bytes(data[16:20], "big"), int.from_bytes(data[20:24], "big")
    return None


HELPERS_JS = r"""
const __desc = (el) => {
  let s = el.tagName.toLowerCase();
  if (el.id) s += '#' + el.id;
  const cls = (typeof el.className === 'string' ? el.className : '').trim().split(/\s+/).filter(Boolean).slice(0, 2);
  if (cls.length) s += '.' + cls.join('.');
  return s;
};
const __visible = (el) => {
  const cs = getComputedStyle(el);
  if (cs.display === 'none' || cs.visibility === 'hidden' || parseFloat(cs.opacity) === 0) return false;
  const r = el.getBoundingClientRect();
  return r.width > 0 && r.height > 0;
};
const __skip = (el) => {
  if (el.closest('[aria-hidden="true"]')) return true;
  const cs = getComputedStyle(el);
  if (cs.position === 'fixed') return true;
  if (el.classList.contains('sr-only') || el.classList.contains('visually-hidden') || el.classList.contains('skip-link')) return true;
  const r = el.getBoundingClientRect();
  if (cs.position === 'absolute' && (r.right <= 0 || r.left >= innerWidth)) return true;
  return false;
};
"""

DASH_SCAN_JS = HELPERS_JS + r"""
() => {
  const vw = innerWidth;
  const docOverflow = document.documentElement.scrollWidth - vw;
  const offenders = [];
  for (const el of document.querySelectorAll('body *')) {
    if (el.namespaceURI !== 'http://www.w3.org/1999/xhtml') continue;
    if (!__visible(el) || __skip(el)) continue;
    const r = el.getBoundingClientRect();
    const out = Math.max(r.right - vw, -r.left);
    if (out > 2) offenders.push({ sel: __desc(el), out: Math.round(out) });
  }
  offenders.sort((a, b) => b.out - a.out);
  const svgs = [...document.querySelectorAll('svg')];
  const labelled = svgs.filter(s => s.getAttribute('role') === 'img' || s.getAttribute('aria-label') || s.querySelector(':scope > title')).length;
  return {
    title: document.title, lang: document.documentElement.lang,
    h1: document.querySelectorAll('h1').length,
    height: document.documentElement.scrollHeight,
    docOverflow: Math.round(docOverflow), offenders: offenders.slice(0, 8),
    svgCount: svgs.length, svgLabelled: labelled,
    buttons: document.querySelectorAll('button').length,
    pressed: document.querySelectorAll('button[aria-pressed]').length,
    radios: document.querySelectorAll('input[type="radio"], select, input[type="range"]').length,
    liveRegions: document.querySelectorAll('[aria-live]').length,
    textLength: (document.body.innerText || '').trim().length,
    emptyCharts: [...document.querySelectorAll('.chart, [data-chart]')].filter(c => c.clientHeight > 20 && !c.querySelector('svg, canvas')).length,
    pdfLinks: [...document.querySelectorAll('a[href$=".pdf"]')].map(a => a.getAttribute('href')),
  };
}
"""

PRINT_SCAN_JS = HELPERS_JS + r"""
() => {
  const pages = [...document.querySelectorAll('.page')];
  if (!pages.length) return { count: 0 };
  const page = pages[0];
  const pr = page.getBoundingClientRect();
  const outside = [], clipped = [];
  for (const el of page.querySelectorAll('*')) {
    const cs = getComputedStyle(el);
    if (cs.display === 'none' || cs.visibility === 'hidden') continue;
    const r = el.getBoundingClientRect();
    if (r.width === 0 || r.height === 0) continue;
    const out = Math.max(pr.left - r.left, r.right - pr.right, pr.top - r.top, r.bottom - pr.bottom);
    if (out > 1.5) outside.push({ sel: __desc(el), out: Math.round(out * 10) / 10 });
    const clipX = el.scrollWidth - el.clientWidth, clipY = el.scrollHeight - el.clientHeight;
    if (el.clientHeight > 0 && clipY > 2 && ['hidden', 'clip', 'auto', 'scroll'].includes(cs.overflowY)) clipped.push({ sel: __desc(el), out: clipY, axis: 'y' });
    else if (el.clientWidth > 0 && clipX > 2 && ['hidden', 'clip', 'auto', 'scroll'].includes(cs.overflowX)) clipped.push({ sel: __desc(el), out: clipX, axis: 'x' });
  }
  const small = [];
  let minPt = null;
  const seen = new Set();
  for (const el of page.querySelectorAll('*')) {
    if (el.closest('script, style, defs, title, desc')) continue;
    const cs = getComputedStyle(el);
    if (cs.display === 'none' || cs.visibility === 'hidden') continue;
    const fs = parseFloat(cs.fontSize);
    if (!isFinite(fs)) continue;
    let pt = null, txt = '';
    if (el.namespaceURI === 'http://www.w3.org/1999/xhtml') {
      const direct = [...el.childNodes].filter(n => n.nodeType === 3).map(n => n.textContent).join(' ').trim();
      if (!direct) continue;
      pt = fs * 0.75; txt = direct;
    } else if (el.tagName.toLowerCase() === 'text') {
      const svg = el.ownerSVGElement;
      if (!svg) continue;
      const vb = svg.viewBox && svg.viewBox.baseVal, rendered = svg.getBoundingClientRect().width;
      let scale = 1;
      if (vb && vb.width > 0 && rendered > 0) scale = rendered / vb.width;
      pt = fs * scale * 0.75; txt = el.textContent;
    }
    if (pt === null) continue;
    if (minPt === null || pt < minPt) minPt = pt;
    if (pt < 6.95) {
      const key = __desc(el) + '|' + pt.toFixed(1);
      if (!seen.has(key)) { seen.add(key); small.push({ sel: __desc(el), pt: Math.round(pt * 10) / 10, text: (txt || '').replace(/\s+/g, ' ').trim().slice(0, 40) }); }
    }
  }
  small.sort((a, b) => a.pt - b.pt);
  return {
    count: pages.length, wMm: pr.width * 25.4 / 96, hMm: pr.height * 25.4 / 96,
    pageScrollW: page.scrollWidth, pageClientW: page.clientWidth, pageScrollH: page.scrollHeight, pageClientH: page.clientHeight,
    outside: outside.slice(0, 10), clipped: clipped.slice(0, 10), small: small.slice(0, 10), minPt: minPt === null ? null : Math.round(minPt * 100) / 100,
    scripts: page.ownerDocument.querySelectorAll('script').length, textLength: (page.innerText || '').trim().length,
  };
}
"""


class Report:
    def __init__(self):
        self.items: list[dict] = []

    def add(self, level: str, check: str, detail: str = ""):
        self.items.append({"level": level, "check": check, "detail": detail})

    def count(self, level: str) -> int:
        return sum(1 for i in self.items if i["level"] == level)

    def print(self):
        icon = {"PASS": "[PASS]", "FAIL": "[FAIL]", "WARN": "[WARN]", "INFO": "[INFO]"}
        for i in self.items:
            line = f"{icon.get(i['level'], i['level']):7} {i['check']}"
            if i["detail"]:
                line += f" — {i['detail']}"
            print(line)
        print(f"\nSummary: {self.count('PASS')} passed, {self.count('FAIL')} failed, {self.count('WARN')} warnings, {self.count('INFO')} info")


def static_checks(project: Path, rep: Report):
    dash = project / "dashboard.html"
    prn = project / "dashboard-print.html"
    pdf = project / "dashboard.pdf"
    png = project / "dashboard.png"
    for p, label, required in [(dash, "dashboard.html", True), (pdf, "dashboard.pdf", True), (prn, "dashboard-print.html", False), (png, "dashboard.png", False)]:
        if not p.is_file():
            if required:
                rep.add("FAIL", f"Required file {label}", "missing")
            else:
                rep.add("WARN", f"Recommended file {label}", "missing")
        elif p.stat().st_size < 1000:
            rep.add("FAIL", f"File {label}", f"suspiciously small ({p.stat().st_size} bytes)")
    if prn.is_file():
        rep.add("PASS", "dashboard-print.html", "static PDF source present")
    story = project / "data" / "story.json"
    if story.is_file():
        try:
            json.loads(story.read_text(encoding="utf-8-sig"))
            rep.add("PASS", "data/story.json", "valid JSON")
        except Exception as exc:
            rep.add("FAIL", "data/story.json", f"invalid JSON: {exc}")
    else:
        rep.add("WARN", "data/story.json", "missing — dashboard and PDF should share one verified data bundle")
    if (project / "README.md").is_file():
        rep.add("PASS", "README.md", "present")
    else:
        rep.add("WARN", "README.md", "missing — explain files, edits, sources and caveats")

    for p, kind in [(dash, "dashboard"), (prn, "print")]:
        if not p.is_file():
            continue
        text = p.read_text(encoding="utf-8", errors="replace")
        name = p.name
        code = re.sub(r"<!--.*?-->", "", text, flags=re.S)
        parser = ScanParser()
        try:
            parser.feed(text)
        except Exception as exc:
            rep.add("WARN", f"{name}: HTML parse", str(exc))
        ph = PLACEHOLDER_RE.findall(code)
        if ph:
            rep.add("FAIL", f"{name}: placeholders", f"{len(ph)} unreplaced: " + ", ".join(dict.fromkeys(ph[:5])))
        else:
            rep.add("PASS", f"{name}: placeholders", "none")
        ext = sorted(set(EXTERNAL_RE.findall(code)))
        if ext:
            rep.add("FAIL", f"{name}: external dependencies", f"{len(ext)} found (must be offline): " + "; ".join(e.strip()[:80] for e in ext[:4]))
        elif parser.links_external:
            rep.add("FAIL", f"{name}: external links", ", ".join(parser.links_external[:3]))
        else:
            rep.add("PASS", f"{name}: offline", "no external src/href/url()")
        if not parser.title.strip():
            rep.add("WARN", f"{name}: <title>", "missing or empty")
        else:
            rep.add("PASS", f"{name}: <title>", parser.title.strip()[:70])
        if not parser.lang:
            rep.add("WARN", f"{name}: <html lang>", "missing")
        if parser.imgs_no_alt:
            rep.add("FAIL", f"{name}: image alt text", f"{len(parser.imgs_no_alt)} <img> without alt: " + ", ".join(parser.imgs_no_alt[:3]))
        if kind == "print":
            if parser.scripts or re.search(r"<script\b", code, re.I):
                rep.add("FAIL", f"{name}: static", "contains <script> — PDF source must render without JavaScript")
            else:
                rep.add("PASS", f"{name}: static", "no scripts")
            if parser.forms or parser.iframes:
                rep.add("FAIL", f"{name}: static", "contains form/iframe — not allowed in the static print source")
            if JS_EVENT_ATTR_RE.search(code):
                rep.add("WARN", f"{name}: inline event handlers", "on* attributes found in print HTML")
        else:
            if not parser.has_viewport:
                rep.add("FAIL", f"{name}: viewport meta", "missing (mobile layout will not work)")
            if not parser.scripts:
                rep.add("FAIL", f"{name}: scripts", "no <script> found — dashboard cannot work")
            else:
                rep.add("PASS", f"{name}: scripts", f"{parser.scripts} script block(s)")
    return (dash if dash.is_file() else None), (prn if prn.is_file() else None)


def run_browser_checks(project: Path, dash: Path | None, prn: Path | None, rep: Report, shots: bool, shot_dir: Path) -> None:
    if not (dash or prn):
        return
    try:
        from playwright.sync_api import sync_playwright
        from _browser import file_url, launch
    except Exception as exc:
        rep.add("FAIL", "Browser checks", f"playwright not available: {exc}")
        return
    if shots:
        shot_dir.mkdir(parents=True, exist_ok=True)

    def attach(page, bucket):
        page.on("console", lambda m: bucket["console"].append(m.text) if m.type == "error" else None)
        page.on("pageerror", lambda e: bucket["errors"].append(str(e)))
        page.on("request", lambda r: bucket["external"].append(r.url) if r.url.startswith(("http://", "https://")) else None)
        page.on("requestfailed", lambda r: bucket["failed"].append(f"{r.url[:80]} ({r.failure})"))

    try:
        with sync_playwright() as pw:
            browser = launch(pw)
            try:
                # ================= dashboard.html =================
                if dash:
                    for label, w, h, mobile in [("desktop 1440x900", 1440, 900, False), ("mobile 390x844", 390, 844, True)]:
                        ctx = browser.new_context(viewport={"width": w, "height": h}, device_scale_factor=1, is_mobile=mobile, has_touch=mobile)
                        page = ctx.new_page()
                        bucket = {"console": [], "errors": [], "external": [], "failed": []}
                        attach(page, bucket)
                        page.goto(file_url(dash), wait_until="load", timeout=60_000)
                        page.evaluate("async () => { try { await document.fonts.ready; } catch (e) {} }")
                        page.wait_for_timeout(500)
                        scan = page.evaluate(DASH_SCAN_JS)
                        tag = f"dashboard.html [{label}]"
                        rep.add("PASS" if not bucket["errors"] and not bucket["console"] else "FAIL", f"{tag}: console",
                                "no errors" if not (bucket["errors"] or bucket["console"]) else " | ".join((bucket["errors"] + bucket["console"])[:3])[:300])
                        rep.add("PASS" if not bucket["external"] else "FAIL", f"{tag}: offline requests",
                                "none" if not bucket["external"] else f"{len(set(bucket['external']))} external: " + ", ".join(sorted(set(bucket["external"]))[:3]))
                        if bucket["failed"]:
                            rep.add("WARN", f"{tag}: failed requests", "; ".join(bucket["failed"][:3]))
                        rep.add("PASS" if scan["svgCount"] > 0 and scan["emptyCharts"] == 0 else "FAIL", f"{tag}: visuals rendered",
                                f"{scan['svgCount']} svg (labelled {scan['svgLabelled']}), empty chart containers: {scan['emptyCharts']}")
                        if scan["svgCount"] and scan["svgLabelled"] == 0:
                            rep.add("WARN", f"{tag}: chart accessibility", "no svg has role=img/aria-label/<title>")
                        rep.add("PASS" if scan["textLength"] > 200 else "FAIL", f"{tag}: content", f"{scan['textLength']} chars of visible text")
                        rep.add("PASS" if scan["h1"] == 1 else ("WARN" if scan["h1"] > 1 else "FAIL"), f"{tag}: headings", f"{scan['h1']} <h1>")
                        if scan["docOverflow"] > 2 or scan["offenders"]:
                            det = f"document overflows by {scan['docOverflow']}px"
                            if scan["offenders"]:
                                det += "; " + "; ".join(f"{o['sel']} +{o['out']}px" for o in scan["offenders"][:4])
                            rep.add("FAIL", f"{tag}: horizontal overflow", det[:300])
                        else:
                            rep.add("PASS", f"{tag}: horizontal overflow", "none")
                        if scan["pressed"] < 1 and scan.get("radios", 0) < 1:
                            rep.add("WARN", f"{tag}: controls", "no aria-pressed buttons or radio/range controls found (controls may lack state semantics)")
                        if not scan["pdfLinks"]:
                            rep.add("WARN", f"{tag}: PDF download", "no link to a .pdf file found in the dashboard")
                        else:
                            rep.add("PASS", f"{tag}: PDF link", ", ".join(scan["pdfLinks"][:3]))
                        rep.add("INFO", f"{tag}: page height", f"{scan['height']} px at {w} px wide" + (f" ({scan['height'] / 900:.1f} viewports)" if not mobile else ""))
                        if shots:
                            suffix = "mobile" if mobile else "desktop"
                            page.screenshot(path=str(shot_dir / f"dashboard-{suffix}-top.png"))
                            if scan["height"] <= 16000:
                                page.screenshot(path=str(shot_dir / f"dashboard-{suffix}-full.png"), full_page=True)
                        # interactive smoke test: toggle segmented controls on desktop, then restore initial states
                        if not mobile and scan["buttons"] >= 2:
                            btns = page.locator("button[aria-pressed]")
                            n_btn = btns.count()
                            clicked = 0
                            try:
                                for i in range(min(n_btn, 4)):
                                    b = btns.nth(i)
                                    if b.get_attribute("aria-pressed") == "true":
                                        continue
                                    b.scroll_into_view_if_needed(timeout=3000)
                                    b.click(timeout=3000)
                                    clicked += 1
                                    page.wait_for_timeout(450)
                                    if clicked >= 2:
                                        break
                                # restore initial view on visible toggle groups (first button of each group)
                                groups = page.locator(".seg")
                                for g in range(groups.count()):
                                    first = groups.nth(g).locator("button").first
                                    if first.get_attribute("aria-pressed") != "true":
                                        first.click(timeout=3000)
                                        page.wait_for_timeout(350)
                                after = page.evaluate("document.querySelectorAll('.chart svg').length")
                                ok = (not bucket["errors"]) and after >= 1
                                rep.add("PASS" if ok else "FAIL", f"{tag}: toggle interaction",
                                        f"clicked {clicked} toggle(s), restored, {after} chart(s) still render" if ok else "charts disappeared after toggling")
                            except Exception as exc:
                                rep.add("WARN", f"{tag}: toggle interaction", f"could not complete: {str(exc)[:100]}")
                        ctx.close()

                # ================= dashboard-print.html + PDF/PNG =================
                info_scan = None
                if prn:
                    ctx = browser.new_context(viewport={"width": 1200, "height": 1400}, device_scale_factor=1)
                    page = ctx.new_page()
                    bucket = {"console": [], "errors": [], "external": [], "failed": []}
                    attach(page, bucket)
                    page.emulate_media(media="print")
                    page.goto(file_url(prn), wait_until="load", timeout=60_000)
                    page.evaluate("async () => { try { await document.fonts.ready; } catch (e) {}; const imgs=[...document.querySelectorAll('img')]; await Promise.all(imgs.map(i => i.complete ? 0 : new Promise(r => { i.onload = r; i.onerror = r; }))); }")
                    page.wait_for_timeout(250)
                    info_scan = page.evaluate(PRINT_SCAN_JS)
                    if not info_scan.get("count"):
                        rep.add("FAIL", "dashboard-print.html [print]: page box", "no .page element found (needed for exact-size export)")
                    else:
                        s = info_scan
                        rep.add("PASS" if s["count"] == 1 else "FAIL", "dashboard-print.html [print]: page count", f"{s['count']} .page element(s) — expected exactly 1" if s["count"] != 1 else "1 page")
                        rep.add("INFO", "dashboard-print.html [print]: page size", f"{s['wMm']:.1f} × {s['hMm']:.1f} mm (A4 portrait = 210 × 297 mm)")
                        if s["textLength"] < 150:
                            rep.add("FAIL", "dashboard-print.html [print]: content", f"only {s['textLength']} chars of text — looks empty")
                        probs = []
                        if s["pageScrollH"] - s["pageClientH"] > 1 or s["pageScrollW"] - s["pageClientW"] > 1:
                            probs.append(f".page content is {s['pageScrollH'] - s['pageClientH']}px taller / {s['pageScrollW'] - s['pageClientW']}px wider than the page")
                        if s["outside"]:
                            probs.append("outside page: " + ", ".join(f"{o['sel']} ({o['out']}px)" for o in s["outside"][:5]))
                        if s["clipped"]:
                            probs.append("clipped: " + ", ".join(f"{o['sel']} ({o['out']}px {o['axis']})" for o in s["clipped"][:5]))
                        rep.add("FAIL" if probs else "PASS", "dashboard-print.html [print]: overflow", " | ".join(probs)[:400] if probs else "nothing clipped or outside the page")
                        if s["small"]:
                            rep.add("FAIL", "dashboard-print.html [print]: tiny text", "below 7pt: " + "; ".join(f"{o['sel']} {o['pt']}pt '{o['text']}'" for o in s["small"][:5])[:300])
                        else:
                            rep.add("PASS", "dashboard-print.html [print]: tiny text", f"none below 7pt (smallest {s['minPt']}pt)" if s["minPt"] is not None else "no text found")
                        if s["scripts"]:
                            rep.add("FAIL", "dashboard-print.html [print]: scripts in DOM", f"{s['scripts']} script element(s)")
                        rep.add("PASS" if not bucket["errors"] and not bucket["console"] else "FAIL", "dashboard-print.html [print]: console",
                                "no errors" if not (bucket["errors"] or bucket["console"]) else " | ".join((bucket["errors"] + bucket["console"])[:3])[:300])
                        rep.add("PASS" if not bucket["external"] else "FAIL", "dashboard-print.html [print]: offline requests", "none" if not bucket["external"] else ", ".join(sorted(set(bucket["external"]))[:3]))
                        if shots:
                            loc = page.locator(".page").first
                            if loc.count():
                                loc.screenshot(path=str(shot_dir / "dashboard-print.png"))
                    ctx.close()

                pdf_path = project / "dashboard.pdf"
                if pdf_path.is_file():
                    n, size = _pdf_info(pdf_path)
                    if n is None:
                        rep.add("WARN", "dashboard.pdf: pages", "could not read page count (install pypdf for exact checks)")
                    else:
                        exp_n = (info_scan or {}).get("count") or 1
                        rep.add("PASS" if n == exp_n else "FAIL", "dashboard.pdf: pages", f"{n} page(s), expected {exp_n}")
                    if size and info_scan and info_scan.get("count"):
                        dw = abs(size[0] - info_scan["wMm"]); dh = abs(size[1] - info_scan["hMm"])
                        rep.add("PASS" if dw <= 1.0 and dh <= 1.0 else "WARN", "dashboard.pdf: page size", f"{size[0]:.1f} × {size[1]:.1f} mm (page box {info_scan['wMm']:.1f} × {info_scan['hMm']:.1f} mm)")
                png_path = project / "dashboard.png"
                if png_path.is_file() and info_scan and info_scan.get("count"):
                    dims = _png_size(png_path)
                    if dims is None:
                        rep.add("WARN", "dashboard.png: size", "could not read PNG dimensions")
                    else:
                        exp = (round(info_scan["wMm"] / 25.4 * 300), round(info_scan["hMm"] / 25.4 * 300))
                        ok = abs(dims[0] - exp[0]) <= 2 and abs(dims[1] - exp[1]) <= 2
                        rep.add("PASS" if ok else "WARN", "dashboard.png: resolution", f"{dims[0]} × {dims[1]} px (300 DPI target {exp[0]} × {exp[1]} px)")
            finally:
                browser.close()
    except Exception as exc:
        rep.add("FAIL", "Browser checks", f"browser could not run: {str(exc)[:300]}")


def main() -> int:
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
    ap = argparse.ArgumentParser(description="Verify a dashboard project folder")
    ap.add_argument("project", help="Project folder containing dashboard.html, dashboard.pdf, dashboard-print.html, data/story.json")
    ap.add_argument("--screenshots", action="store_true", help="Save review screenshots to <project>/build/verify/")
    ap.add_argument("--json", dest="json_out", default=None, help="Write the report as JSON to this path")
    ap.add_argument("--static-only", action="store_true", help="Skip browser checks")
    args = ap.parse_args()

    project = Path(args.project).resolve()
    rep = Report()
    print(f"Verifying: {project}\n")
    if not project.is_dir():
        print("ERROR: project folder not found")
        return 2
    dash, prn = static_checks(project, rep)
    if not args.static_only:
        run_browser_checks(project, dash, prn, rep, args.screenshots, project / "build" / "verify")
    rep.print()
    if args.json_out:
        out = Path(args.json_out)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps({"project": str(project), "items": rep.items}, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"JSON report: {out}")
    if args.screenshots:
        print(f"Screenshots: {project / 'build' / 'verify'}")
    return 1 if rep.count("FAIL") else 0


if __name__ == "__main__":
    raise SystemExit(main())
