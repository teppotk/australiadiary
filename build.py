#!/usr/bin/env python3
"""EXITPLAN 2004 · build: content/ -> dist/ (static site for GitHub Pages)

    python3 build.py            # photos and music are symlinked into dist/ (local preview)
    python3 build.py --copy     # photos and music are copied (CI deploy)

Needs only the standard library and `markdown`. Every page is pre-rendered HTML with
relative links, so the site works under any path (github.io/australiadiary/ or a domain root).
"""
import html
import json
import os
import re
import shutil
import sys
from collections import Counter, defaultdict
from datetime import date, timedelta
from pathlib import Path

import markdown

ROOT = Path(__file__).resolve().parent
CONTENT = ROOT / "content"
DIST = ROOT / "dist"

SITE = "EXITPLAN 2004"
REMASTER = "Remastered 2026"
TRIP_START, TRIP_END = date(2004, 2, 9), date(2004, 7, 4)
SOUNDTRACK = {"file": "music/thomas-australia-2005.mp3", "title": "Australia", "artist": "Thomas", "year": "2005"}

MONTHS = ["", "January", "February", "March", "April", "May", "June", "July", "August",
          "September", "October", "November", "December"]
WEEKDAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
METRICS = [("mood", "😊", "Mood", 10), ("stress", "😤", "Stress", 10),
           ("beer", "🍺", "Beers", 10), ("coffee", "☕", "Coffees", 5)]

esc = html.escape


# ─── Content loading ──────────────────────────────────────────────────────

def parse_frontmatter(text):
    """Minimal YAML subset: `key: value` scalars (JSON-quoted strings allowed) and
    `key:` followed by `  - item` lists."""
    m = re.match(r"^---\n(.*?)\n---\n?(.*)$", text, re.S)
    if not m:
        return {}, text
    meta, key = {}, None
    for line in m.group(1).split("\n"):
        if not line.strip():
            continue
        item = re.match(r"^\s+-\s+(.*)$", line)
        if item and key:
            meta.setdefault(key, []).append(scalar(item.group(1)))
            continue
        kv = re.match(r"^([A-Za-z_]+):\s*(.*)$", line)
        if kv:
            key = kv.group(1)
            meta[key] = scalar(kv.group(2)) if kv.group(2) else []
    return meta, m.group(2)


def scalar(v):
    v = v.strip()
    if v.startswith('"'):
        return json.loads(v)
    return v


def load_entries():
    md = markdown.Markdown(extensions=["nl2br", "sane_lists"])
    entries = []
    for f in sorted((CONTENT / "diary").glob("*.md")):
        if f.name.endswith(".en.md"):
            continue
        meta, body = parse_frontmatter(f.read_text(encoding="utf-8"))
        md.reset()
        en_file = f.with_name(f.stem + ".en.md")
        title_en = html_en = None
        if en_file.exists():
            en_meta, en_body = parse_frontmatter(en_file.read_text(encoding="utf-8"))
            title_en = en_meta.get("title") or None
            md.reset()
            html_en = md.convert(en_body.strip())
            md.reset()
        entries.append({
            "title_en": title_en,
            "html_en": html_en,
            "date": date.fromisoformat(str(meta["date"])),
            "title": meta.get("title", ""),
            "legacy_id": meta.get("legacy_id", ""),
            "now_playing": meta.get("now_playing") or [],
            "html": md.convert(body.strip()),
            "words": len(re.findall(r"\w+", body)),
            "file": f.name,
        })
    entries.sort(key=lambda e: (e["date"], e["file"]))
    return entries


# English one-line day headlines written in 2004 for the visual diary chart (April only)
TITLES_2004 = {}


def title_2004(d):
    return TITLES_2004.get(str(d))


def h2004(d):
    """' · <headline>' for chart tooltips, or ''."""
    return " · " + esc(TITLES_2004[str(d)]) if str(d) in TITLES_2004 else ""


def load_json(path, default):
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else default


# ─── Formatting helpers ───────────────────────────────────────────────────

def short_date(d):
    return f"{WEEKDAYS[d.weekday()][:3]} {d.day:02d}.{d.month:02d}"


def long_date(d):
    return f"{WEEKDAYS[d.weekday()]} {d.day} {MONTHS[d.month]} {d.year}"


def day_href(d):
    return f"{d.isoformat()}.html"


def bi(fi, en, tag="span"):
    """Both language versions of a piece of text; CSS shows the one chosen with the FI/EN
    switch. Without a translation the Finnish text is shown in both modes."""
    if not en:
        return fi if tag == "span" else f"<{tag}>{fi}</{tag}>"
    return f'<{tag} class="lang-fi" lang="fi">{fi}</{tag}><{tag} class="lang-en" lang="en">{en}</{tag}>'


def plural(n, one, many):
    return f"{n} {one if n == 1 else many}"


def lang_switch(cls=""):
    return (f'<div class="lang-switch {cls}" role="group" aria-label="Diary language">'
            '<button type="button" data-lang="fi" lang="fi">Suomi</button>'
            '<button type="button" data-lang="en" lang="en">English</button></div>')


def head(title, description=""):
    return f"""<!DOCTYPE html>
<html lang="fi">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{esc(title)}</title>
<meta name="description" content="{esc(description or 'Travel diary from Melbourne, Australia, February–July 2004.')}">
<meta property="og:title" content="{esc(title)}">
<meta property="og:type" content="website">
<link rel="icon" href="assets/favicon.ico">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Playfair+Display:ital,wght@0,400;0,700;1,400&amp;family=Inter:wght@400;500;600&amp;family=Lora:ital,wght@0,400;0,600;1,400&amp;display=swap" rel="stylesheet">
<link rel="stylesheet" href="assets/style.css">
<script>
// Diary language: saved choice, else English for browsers not set to Finnish
(function () {{
  var l = null;
  try {{ l = localStorage.getItem('diary-lang'); }} catch (e) {{}}
  if (!l) l = /^fi\b/i.test(navigator.language || '') ? 'fi' : 'en';
  document.documentElement.classList.add('lang-' + l);
}})();
</script>
<script src="assets/lang.js" defer></script>
</head>
<body>
"""


def header(active, compact=True):
    links = [("index.html", "Diary", "diary"), ("photos.html", "Photos", "photos"), ("stats.html", "Stats", "stats")]
    nav = "".join(f'<a class="site-nav-link" href="{h}"{" aria-current=\"page\"" if k == active else ""}>{t}</a>'
                  for h, t, k in links)
    hero = "" if compact else f"""
    <div class="site-hero">
      <span class="remaster-tag">{REMASTER}</span>
      <h1 class="site-hero-title">Australia</h1>
      <p class="site-hero-subtitle">Melbourne · February – July 2004</p>
    </div>"""
    return f"""<header class="site-header{' is-compact' if compact else ''}">
  <img class="site-header-bg" src="assets/hero.jpg" alt="">
  <div class="site-header-inner">
    <nav class="site-nav"><a class="site-nav-brand" href="index.html">{SITE}</a>{nav}{lang_switch('is-header')}</nav>{hero}
  </div>
</header>
"""


def soundtrack(small=False):
    s = SOUNDTRACK
    return f"""<div class="soundtrack{' is-small' if small else ''}">
  <div class="soundtrack-text"><span class="soundtrack-label">Soundtrack</span>
  <span class="soundtrack-title">{esc(s['artist'])} – {esc(s['title'])} <em>({s['year']})</em></span></div>
  <audio controls preload="none" src="{s['file']}"></audio>
</div>"""


def footer(extra_script=""):
    return f"""<footer class="site-footer">
  <div class="container">
    <p class="footer-text"><strong>{SITE}</strong> · {REMASTER}<br>Diary and photos from Melbourne, 9.2.–4.7.2004</p>
    <p class="footer-text"><a href="index.html">Diary</a> · <a href="photos.html">Photos</a> · <a href="stats.html">Stats</a></p>
  </div>
</footer>
{extra_script}</body>
</html>
"""


# ─── Pages ────────────────────────────────────────────────────────────────

def metric_cells(rec):
    out = []
    for key, icon, label, mx in METRICS:
        if key in rec:
            v = rec[key]
            out.append(f'<div class="log-cell is-{key}"><div class="log-top"><span class="log-icon">{icon}</span>'
                       f'<span class="log-value">{v}</span><span class="log-max">/{mx}</span></div>'
                       f'<div class="log-bar"><i style="width:{min(v, mx) / mx * 100:.0f}%"></i></div>'
                       f'<div class="log-label">{label}</div></div>')
    return "".join(out)


def day_log(d, data):
    multi = len(data) > 1
    groups = []
    for r in data:
        loc = f'<p class="log-loc">{esc(r.get("location", ""))}</p>' if multi else ""
        groups.append(f'<div class="log-group">{loc}<div class="log-grid">{metric_cells(r)}</div></div>')
    # The whole card links to the stats; the pill inside is a span so the link isn't nested
    return (f'<a class="day-log" href="stats.html#d{d}" aria-label="Daily log: see this day in the stats">'
            f'<div class="day-log-head"><span class="section-label">Daily log</span>'
            f'<span class="stats-link">See this day in the stats →</span></div>{"".join(groups)}</a>')


def day_locations(day_data):
    seen = []
    for r in day_data:
        if r.get("location") and r["location"] not in seen:
            seen.append(r["location"])
    return seen


def sparkline(agg, key, color, w=600, h=56):
    first, last = min(agg), max(agg)
    n = (last - first).days + 1
    pts = [(i, agg.get(first + timedelta(i), {}).get(key)) for i in range(n)]
    xy = " ".join(f"{i / (n - 1) * w:.1f},{h - 4 - v / 10 * (h - 8):.1f}" for i, v in pts if v is not None)
    return (f'<svg class="spark" viewBox="0 0 {w} {h}" preserveAspectRatio="none" aria-hidden="true">'
            f'<polyline fill="none" stroke="{color}" stroke-width="2" stroke-linejoin="round" points="{xy}"/></svg>')


def mood_icon(v):
    return "😊" if v >= 7 else ("😐" if v >= 4 else "😩")


def log_marker(a):
    tip = (f"Daily log · mood {a.get('mood', '–'):g}, stress {a.get('stress', '–'):g}, "
           f"{a.get('beer', 0):g} beers, {a.get('coffee', 0):g} coffees")
    return f'<span class="log-pill" title="{tip}">{mood_icon(a.get("mood", 0))}<b>{a.get("mood", 0):g}</b></span>'


def stats_teaser(day_data):
    if not day_data:
        return ""
    agg = daily_agg({str(k): v for k, v in day_data.items()})
    s = log_summary(agg)
    nums = [(s["beer"], "🍺", "beers"), (s["coffee"], "☕", "coffees"), (f"{s['mood']:.1f}", "😊", "average mood")]
    cells = "".join(f'<div class="teaser-num"><span class="teaser-value">{v}</span><span class="teaser-label">{i} {l}</span></div>'
                    for v, i, l in nums)
    period = f"{s['first'].day}.{s['first'].month}.–{s['last'].day}.{s['last'].month}."
    return f"""<a class="stats-teaser" href="stats.html">
  <div class="teaser-head"><span class="section-label">Daily log {period}</span><span class="teaser-cta">See the stats →</span></div>
  <div class="teaser-body"><div class="teaser-nums">{cells}</div>{sparkline(agg, "mood", "#4A7C2F")}</div>
</a>"""


def build_index(days, by_day, media_by_day, day_data, entries):
    months = defaultdict(list)
    for d in days:
        months[(d.year, d.month)].append(d)
    parts = []
    for (y, mth), ds in sorted(months.items()):
        rows = []
        for d in ds:
            es = by_day.get(d, [])
            media = media_by_day.get(d, [])
            if es:
                titles = '<span class="sep">·</span>'.join(bi(esc(e["title"]), esc(e["title_en"]) if e["title_en"] else None) for e in es)
                tcls = "day-titles"
            else:
                titles, tcls = "Photos only", "day-titles is-empty"
            meta = ""
            if d in day_data:
                meta += log_marker(daily_agg({str(d): day_data[d]})[d])
            if media:
                meta += f'<span class="pill">{len(media)}</span>'
            rows.append(f'<a class="day-row" id="d{d}" href="{day_href(d)}"><time class="day-date" datetime="{d}">{short_date(d)}</time>'
                        f'<span class="{tcls}">{titles}</span><span class="day-meta">{meta}</span></a>')
        parts.append(f'<section class="month-group"><h2 class="month-label"><span>{MONTHS[mth]} {y}</span></h2>'
                     f'<div class="day-list">{"".join(rows)}</div></section>')

    n_photos = sum(len(v) for v in media_by_day.values())
    lede = ("Five months as an exchange student in Melbourne in 2004: the diary as it was written "
            "then, with the photos from both cameras and the daily mood, stress, beer and coffee log.")
    body = f"""{head(f'{SITE} · Australia 2004')}{header('diary', compact=False)}
<main class="container">
  <div class="page-intro"><p class="eyebrow">Diary</p>
    <p class="page-intro-meta">{plural(len(entries), 'entry', 'entries')} · {n_photos:,} photos &amp; videos</p></div>
  <div class="lang-card">
    <p class="lang-card-text"><span lang="en">Written in Finnish in 2004, now also in English.</span>
      <span lang="fi">Kirjoitettu suomeksi 2004, nyt myös englanniksi.</span></p>
    <div class="lang-card-pick"><span>Read the diary in</span>{lang_switch('is-large')}</div>
  </div>
  <p class="lede">{lede}</p>
  {soundtrack()}
  {stats_teaser(day_data)}
  <p class="index-legend"><span class="log-pill">😊<b>8</b></span> marks a day with the daily log: mood (0–10), stress, beers and coffees.</p>
  <div class="day-index">{''.join(parts)}</div>
</main>
{footer()}"""
    (DIST / "index.html").write_text(body, encoding="utf-8")


def build_day(d, prev_d, next_d, es, media, data):
    title = " · ".join(e["title"] for e in es) if es else "Photos"
    tags = "".join(f'<span class="location-tag">{esc(l)}</span>' for l in day_locations(data))
    data_html = day_log(d, data) if data else ""

    def nav(cls=""):
        prev = (f'<a class="nav-btn" href="{day_href(prev_d)}" rel="prev">← {short_date(prev_d)}</a>' if prev_d
                else '<span class="nav-btn is-disabled">←</span>')
        nxt = (f'<a class="nav-btn" href="{day_href(next_d)}" rel="next">{short_date(next_d)} →</a>' if next_d
               else '<span class="nav-btn is-disabled">→</span>')
        return f'<nav class="day-nav {cls}"><a class="nav-btn is-up" href="index.html#d{d}">All days</a>{prev}{nxt}</nav>'

    entries_html = ""
    for e in es:
        np = ""
        if e["now_playing"]:
            np = ('<div class="now-playing"><span class="now-playing-label">Now playing</span>'
                  + "<br>".join(esc(x) for x in e["now_playing"]) + "</div>")
        t_en = esc(e["title_en"]) if e["title_en"] else None
        h2 = "" if len(es) == 1 else f'<h2 class="entry-title">{bi(esc(e["title"]), t_en)}</h2>'
        body = (f'<div class="diary-body lang-fi" lang="fi">{e["html"]}</div><div class="diary-body lang-en" lang="en">{e["html_en"]}</div>'
                if e["html_en"] else f'<div class="diary-body" lang="fi">{e["html"]}</div>')
        entries_html += (f'<article class="diary-entry" id="entry-{esc(str(e["legacy_id"]))}">{h2}{body}{np}</article>')

    photos_html = ""
    if media:
        thumbs = []
        for i, m in enumerate(media):
            cap = m.get("caption_fi") or m.get("caption_en") or ""
            cls = "thumb" + (" has-caption" if cap else "") + (" is-video" if m["type"] == "video" else "")
            alt = esc(cap) if cap else ("Video" if m["type"] == "video" else "")
            thumbs.append(f'<a class="{cls}" href="photos/{esc(m["file"])}" data-index="{i}"'
                          f'{f" title={chr(34)}{esc(cap)}{chr(34)}" if cap else ""}>'
                          f'<img src="photos/{esc(m["thumb"])}" alt="{alt}" loading="lazy" width="400" height="300"></a>')
        n_vid = sum(1 for m in media if m["type"] == "video")
        label = plural(len(media) - n_vid, "photo", "photos") + (f" · {plural(n_vid, 'video', 'videos')}" if n_vid else "")
        items = [{k: m.get(k, "") for k in ("id", "type", "file", "poster", "w", "h", "taken", "camera", "caption_fi", "caption_en", "location")}
                 for m in media]
        payload = json.dumps(items, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
        photos_html = (f'<section class="day-photos" id="photos"><span class="section-label">{label}</span>'
                       f'<div class="photo-grid">{"".join(thumbs)}</div></section>'
                       f'<script type="application/json" id="media-data" data-base="photos/">{payload}</script>')

    heading = bi(esc(es[0]["title"]), esc(es[0]["title_en"]) if es[0]["title_en"] else None) if len(es) == 1 else long_date(d)
    dateline = long_date(d) if len(es) == 1 else ""
    if not es:
        heading, dateline = long_date(d), "No diary entry"
    desc = re.sub(r"<[^>]+>", " ", es[0]["html"])[:180].strip() if es else f"Photos from {long_date(d)}"
    text_html = (f'<div class="read-in"><span>Read in</span>{lang_switch('is-large')}</div>{entries_html}' if es else "")
    side = bool(es and media)
    # Desktop: photos in a column right of the text, so they can be browsed while reading
    day_body = (f'<div class="day-body"><div class="day-text">{text_html}</div>{photos_html}</div>' if side
                else text_html + photos_html)
    body = f"""{head(f'{title} · {d.day}.{d.month}.{d.year} · {SITE}', desc)}{header(None)}
<main class="container {'is-xwide' if side else 'is-wide'}"><div class="page">
  <header class="day-header">
    {f'<p class="dateline">{dateline}</p>' if dateline else ''}
    {f'<p class="headline-2004" title="The day’s headline in the 2004 visual diary">2004 headline: <q>{esc(title_2004(d))}</q></p>' if title_2004(d) else ''}
    <h1 class="day-heading">{heading}</h1>
    {f'<div class="tags">{tags}</div>' if tags else ''}
    {nav()}
  </header>
  {data_html}
  {day_body}
  {nav('is-bottom')}
</div></main>
{footer('<script src="assets/app.js"></script>' if media else '')}"""
    (DIST / day_href(d)).write_text(body, encoding="utf-8")


def build_photos(days, by_day, media_by_day):
    months = defaultdict(list)
    for d in days:
        if media_by_day.get(d):
            months[(d.year, d.month)].append(d)
    parts = []
    for (y, mth), ds in sorted(months.items()):
        covers = []
        for d in ds:
            media = media_by_day[d]
            pick = next((m for m in media if m.get("caption_fi") or m.get("caption_en")), media[len(media) // 2])
            es = by_day.get(d, [])
            t = bi(esc(es[0]["title"]), esc(es[0]["title_en"]) if es[0]["title_en"] else None) if es else '<span style="color:var(--text-muted)">Photos only</span>'
            covers.append(f'<a class="cover" href="{day_href(d)}#photos"><span class="thumb"><img src="photos/{esc(pick["thumb"])}" alt="" loading="lazy" width="400" height="300"></span>'
                          f'<span class="cover-date"><span>{short_date(d)}</span><span>{len(media)}</span></span><span class="cover-title">{t}</span></a>')
        parts.append(f'<section class="month-group"><h2 class="month-label"><span>{MONTHS[mth]} {y}</span></h2>'
                     f'<div class="cover-grid">{"".join(covers)}</div></section>')
    total = sum(len(v) for v in media_by_day.values())
    body = f"""{head(f'Photos · {SITE}')}{header('photos')}
<main class="container is-wide">
  <div class="page-intro"><p class="eyebrow">Photos</p><p class="page-intro-meta">{total:,} photos &amp; videos on {len(media_by_day)} days</p></div>
  {''.join(parts)}
</main>
{footer()}"""
    (DIST / "photos.html").write_text(body, encoding="utf-8")


def svg_chart(series_days, series, kind, ymax, height=220):
    """series: list of (key, color, label). kind: 'line' or 'bar'."""
    W, H, L, R, T, B = 1000, height, 34, 12, 14, 28
    n = len(series_days)
    step = (W - L - R) / max(n, 1)
    x = lambda i: L + step * (i + 0.5)
    y = lambda v: T + (H - T - B) * (1 - v / ymax)
    out = [f'<svg class="chart" viewBox="0 0 {W} {H}" role="img" preserveAspectRatio="none">']
    for v in range(0, ymax + 1, max(1, ymax // 5)):
        out.append(f'<line class="grid" x1="{L}" x2="{W - R}" y1="{y(v):.1f}" y2="{y(v):.1f}"/><text x="{L - 8}" y="{y(v) + 4:.1f}" text-anchor="end">{v}</text>')
    for i, (d, _) in enumerate(series_days):
        out.append(f'<rect class="band" data-d="{d}" x="{x(i) - step / 2:.1f}" y="{T}" width="{step:.1f}" height="{H - T - B}">'
                   f'<title>{short_date(d)}{h2004(d)}</title></rect>')
    prev_month = None
    for i, (d, _) in enumerate(series_days):
        if d.month != prev_month:
            out.append(f'<line class="axis" x1="{x(i) - step / 2:.1f}" x2="{x(i) - step / 2:.1f}" y1="{T}" y2="{H - B}"/>'
                       f'<text x="{x(i) - step / 2 + 4:.1f}" y="{H - 9}">{MONTHS[d.month][:3]}</text>')
            prev_month = d.month
    if kind == "bar":
        key, color, label = series[0]
        bw = max(step * 0.7, 1.5)
        for i, (d, vals) in enumerate(series_days):
            v = vals.get(key)
            if v:
                out.append(f'<a href="{day_href(d)}"><rect x="{x(i) - bw / 2:.1f}" y="{y(min(v, ymax)):.1f}" width="{bw:.1f}" height="{y(0) - y(min(v, ymax)):.1f}" fill="{color}" rx="1">'
                           f'<title>{short_date(d)}: {label} {v:g}{h2004(d)}</title></rect></a>')
    else:
        for key, color, label in series:
            pts, seg = [], []
            for i, (d, vals) in enumerate(series_days):
                v = vals.get(key)
                if v is None:
                    if len(seg) > 1:
                        pts.append(seg)
                    seg = []
                    continue
                seg.append((x(i), y(v), d, v))
            if len(seg) > 1:
                pts.append(seg)
            for seg in pts:
                out.append(f'<polyline fill="none" stroke="{color}" stroke-width="2" stroke-linejoin="round" points="'
                           + " ".join(f"{a:.1f},{b:.1f}" for a, b, _, _ in seg) + '"/>')
            for i, (d, vals) in enumerate(series_days):
                v = vals.get(key)
                if v is not None:
                    out.append(f'<a href="{day_href(d)}"><circle cx="{x(i):.1f}" cy="{y(v):.1f}" r="3" fill="{color}"><title>{short_date(d)}: {label} {v:g}{h2004(d)}</title></circle></a>')
    out.append("</svg>")
    return "".join(out)


def daily_agg(day_data):
    """One value per day: mood/stress averaged over the day's places, beers/coffees summed."""
    agg = {}
    for ds, recs in day_data.items():
        d = date.fromisoformat(ds)
        a = {}
        for key in ("mood", "stress"):
            vals = [r[key] for r in recs if key in r]
            if vals:
                a[key] = round(sum(vals) / len(vals), 1)
        for key in ("beer", "coffee"):
            vals = [r[key] for r in recs if key in r]
            if vals:
                a[key] = sum(vals)
        agg[d] = a
    return agg


def log_summary(agg):
    moods = [a["mood"] for a in agg.values() if "mood" in a]
    return {"beer": sum(a.get("beer", 0) for a in agg.values()),
            "coffee": sum(a.get("coffee", 0) for a in agg.values()),
            "mood": sum(moods) / len(moods), "first": min(agg), "last": max(agg)}


def april_block(agg):
    if not TITLES_2004:
        return ""
    rows = []
    for k in sorted(TITLES_2004):
        d = date.fromisoformat(k)
        a = agg.get(d, {})
        nums = " · ".join(f"{l} {a[key]:g}" for key, l in (("mood", "mood"), ("beer", "beers")) if a.get(key) is not None)
        rows.append(f'<li id="h{k}"><a href="{day_href(d)}"><span class="h-date">{short_date(d)}</span>'
                    f'<span class="h-title">{esc(TITLES_2004[k])}</span>'
                    f'<span class="h-nums">{nums}</span></a></li>')
    return f"""<section class="chart-block">
    <div class="chart-head"><h2 class="chart-title">April 2004 in one line a day</h2></div>
    <p class="note">The headlines written for each day in 2004 for the original visual diary chart.</p>
    <ol class="headlines-2004">{"".join(rows)}</ol>
  </section>"""


def build_stats(entries, day_data, media_by_day):
    agg = daily_agg(day_data)
    first, last = min(agg), max(agg)
    series_days = [(first + timedelta(i), agg.get(first + timedelta(i), {})) for i in range((last - first).days + 1)]

    summ = log_summary(agg)
    tot_beer, tot_coffee = summ["beer"], summ["coffee"]
    words = sum(e["words"] for e in entries)
    n_media = sum(len(v) for v in media_by_day.values())
    n_video = sum(1 for v in media_by_day.values() for m in v if m["type"] == "video")
    tiles = [(len(entries), "Diary entries"), (f"{words:,}".replace(",", " "), "Words"),
             (f"{n_media - n_video:,}".replace(",", " "), "Photos"), (n_video, "Videos"),
             (tot_beer, "Beers logged"), (tot_coffee, "Coffees logged"),
             (f"{summ['mood']:.1f}", "Average mood")]
    tiles_html = "".join(f'<div class="tile"><div class="tile-value">{v}</div><div class="tile-label">{l}</div></div>' for v, l in tiles)

    loc_days = Counter()
    for recs in day_data.values():
        for l in set(r.get("location") for r in recs if r.get("location")):
            loc_days[l] += 1
    loc_rows = "".join(f"<tr><td>{esc(l)}</td><td>{plural(n, 'day', 'days')}</td></tr>" for l, n in loc_days.most_common())

    period = f"{first.day}.{first.month}.–{last.day}.{last.month}.2004"
    body = f"""{head(f'Stats · {SITE}')}{header('stats')}
<main class="container is-wide">
  <div class="page-intro"><p class="eyebrow">Stats</p><p class="page-intro-meta">Daily log {period}</p></div>
  <div class="stat-tiles">{tiles_html}</div>
  <div class="hl-banner" id="hl-banner" hidden></div>

  <section class="chart-block">
    <div class="chart-head"><h2 class="chart-title">Mood &amp; stress</h2>
      <div class="legend"><span><i style="background:var(--mood)"></i>Mood</span><span><i style="background:var(--stress)"></i>Stress</span></div></div>
    {svg_chart(series_days, [("mood", "#4A7C2F", "Mood"), ("stress", "#B5874A", "Stress")], "line", 10)}
    <p class="note">Scale 0–10, logged daily from {first.day}.{first.month}. Travel days with several places show the average.</p>
  </section>
  <section class="chart-block">
    <div class="chart-head"><h2 class="chart-title">Beers</h2></div>
    {svg_chart(series_days, [("beer", "#C99A2E", "Beers")], "bar", 20, 180)}
    <p class="note">The 2004 form went up to 10 per place, so “10” often meant “a lot”.</p>
  </section>
  <section class="chart-block">
    <div class="chart-head"><h2 class="chart-title">Coffees</h2></div>
    {svg_chart(series_days, [("coffee", "#6B4A2E", "Coffees")], "bar", 5, 150)}
  </section>
  {april_block(agg)}
  <section class="chart-block">
    <div class="chart-head"><h2 class="chart-title">Places</h2></div>
    <table class="loc-table">{loc_rows}</table>
  </section>
  {soundtrack()}
</main>
<script type="application/json" id="day-labels">{json.dumps({str(d): long_date(d) + (" · “" + title_2004(d) + "”" if title_2004(d) else "") for d in agg})}</script>
<script>
(function () {{
  // stats.html#d2004-03-28 highlights that day in every chart
  var m = location.hash.match(/^#d(\\d{{4}}-\\d{{2}}-\\d{{2}})$/);
  if (!m) return;
  var d = m[1], labels = JSON.parse(document.getElementById('day-labels').textContent);
  document.querySelectorAll('.band[data-d="' + d + '"]').forEach(function (b) {{ b.classList.add('is-hl'); }});
  var el = document.getElementById('hl-banner');
  el.innerHTML = 'Highlighted: <strong>' + (labels[d] || d) + '</strong> <a href="' + d + '.html">← back to the day</a>';
  el.hidden = false;
}})();
</script>
{footer()}"""
    (DIST / "stats.html").write_text(body, encoding="utf-8")


def build_404(legacy):
    """GitHub Pages serves 404.html for unknown paths. It forwards the old PHP addresses
    (entry_show.php?entry_id=N etc.) to the new pages."""
    m = json.dumps(legacy, separators=(",", ":"))
    body = f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>{SITE}</title>
<style>body{{font-family:system-ui,sans-serif;background:#F4F1EC;color:#1A1814;display:grid;place-items:center;min-height:90vh;margin:0}}
main{{text-align:center;padding:2rem}}h1{{font-family:Georgia,serif;font-weight:400;font-size:2rem}}a{{color:#2D5016}}p{{color:#6B6355}}</style>
<script>
(function () {{
  var legacy = {m};
  var p = location.pathname, q = new URLSearchParams(location.search);
  var base = '/';
  if (/\\.github\\.io$/.test(location.hostname)) base = '/' + p.split('/')[1] + '/';
  var id = q.get('entry_id'), day = id && legacy[id], to = null;
  if (/entry_show\\.php$/.test(p) && day) to = day + '.html';
  else if (/photos_(show|single)\\.php$/.test(p) && day) to = day + '.html#photos';
  else if (/tilas\\.php$/.test(p) || /visual_diary/.test(p)) to = 'stats.html';
  else if (/(entry_list|index)\\.php$/.test(p) || /\\/australia2004\\/?$/.test(p)) to = '';
  if (to !== null) {{ location.replace(base + to); return; }}
  window.__base = base;
}})();
</script></head>
<body><main><h1>Page not found</h1><p>This page is not part of the diary.</p>
<p><a id="home" href="/">{SITE} · Australia 2004</a></p></main>
<script>document.getElementById('home').href = window.__base || '/';</script>
</body></html>
"""
    (DIST / "404.html").write_text(body, encoding="utf-8")


# ─── Static files ─────────────────────────────────────────────────────────

def clear(dst):
    """Remove dst from dist/. A symlink is unlinked, never followed, and nothing outside
    dist/ is ever deleted (dist/photos can be a symlink into content/)."""
    if dst.is_symlink() or dst.is_file():
        dst.unlink()
    elif dst.is_dir():
        real = dst.resolve()
        if DIST.resolve() not in real.parents:
            raise RuntimeError(f"refusing to delete {real}: it is outside dist/")
        shutil.rmtree(real)


def place(src, dst, copy):
    """Put src (file or folder) at dst: symlink for local preview, real copy for deploy."""
    clear(dst)
    dst.parent.mkdir(parents=True, exist_ok=True)
    if copy:
        (shutil.copytree if src.is_dir() else shutil.copy2)(src, dst)
    else:
        dst.symlink_to(os.path.relpath(src, dst.parent))


def main():
    copy = "--copy" in sys.argv
    DIST.mkdir(exist_ok=True)
    for f in DIST.glob("*.html"):
        f.unlink()

    entries = load_entries()
    day_data = load_json(CONTENT / "days.json", {})
    media = load_json(CONTENT / "photos/media.json", [])
    legacy = load_json(CONTENT / "legacy_ids.json", {})
    TITLES_2004.update({k: v for k, v in load_json(CONTENT / "day_titles_2004.json", {}).items() if not k.startswith("_")})

    by_day = defaultdict(list)
    for e in entries:
        by_day[e["date"]].append(e)
    media_by_day = defaultdict(list)
    for m in media:
        media_by_day[date.fromisoformat(m["date"])].append(m)
    data_by_day = {date.fromisoformat(k): v for k, v in day_data.items()}

    days = sorted(set(by_day) | set(media_by_day))
    for i, d in enumerate(days):
        build_day(d, days[i - 1] if i else None, days[i + 1] if i + 1 < len(days) else None,
                  by_day.get(d, []), media_by_day.get(d, []), data_by_day.get(d, []))
    build_index(days, by_day, media_by_day, data_by_day, entries)
    build_photos(days, by_day, media_by_day)
    build_stats(entries, day_data, media_by_day)
    build_404(legacy)

    place(ROOT / "assets", DIST / "assets", copy)
    place(CONTENT / "music", DIST / "music", copy)
    if copy:
        clear(DIST / "photos")
        for sub in ("web", "thumbs"):
            place(CONTENT / "photos" / sub, DIST / "photos" / sub, True)
    else:
        place(CONTENT / "photos", DIST / "photos", False)
    (DIST / ".nojekyll").touch()

    print(f"{len(entries)} entries, {len(days)} day pages, {len(media)} media items -> {DIST.relative_to(ROOT)}/"
          + (" (media copied)" if copy else " (media symlinked)"))


if __name__ == "__main__":
    main()
