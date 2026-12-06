#!/usr/bin/env python3
"""One-off: archive/db_export.json (MySQL snapshot) -> content/diary/*.md + content/days.json
+ content/photos/captions.json.

Done once in December 2026. After this, content/ is the source of truth; do not re-run
unless you mean to throw away edits made in content/.

Dates: the 2004 admin stored each entry as a Unix timestamp at local midnight. Most were
entered at Finnish midnight, but 40 (ids 21-26 and 134-180) at Melbourne midnight. Read
naively in one zone, those land a day early (the 2026 PHP site shows "Easy perjantai" on a
Thursday). So: a timestamp that is midnight in Helsinki gives the Helsinki date, one that is
midnight in Melbourne gives the Melbourne date.
"""
import json
import re
import sys
from collections import defaultdict
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parent.parent
HEL = ZoneInfo("Europe/Helsinki")
MEL = ZoneInfo("Australia/Melbourne")

ATTR_KEYS = {"2": "mood", "3": "stress", "9": "beer", "11": "coffee"}


def to_date(ts):
    ts = int(ts)
    for tz in (HEL, MEL):
        t = datetime.fromtimestamp(ts, tz)
        if t.hour == 0 and t.minute == 0:
            return t.date()
    # Not midnight anywhere (does not happen in the 2004 data): fall back to Melbourne.
    return datetime.fromtimestamp(ts, MEL).date()


def clean_text(s):
    s = s.replace("\r\n", "\n").replace("\r", "\n")
    s = re.sub(r'\\+(["\'])', r"\1", s)          # magic-quotes escaping, sometimes doubled
    s = s.replace("\\\\", "\\")
    s = s.replace("&#61514;", ":)")              # Wingdings smiley from a Word paste
    s = re.sub(r"[ \t]+\n", "\n", s)
    return s.strip()


def fix_known_errors(entry_id, text):
    # Entry 141: in 2004 the text was pasted into the middle of itself (already so in the
    # 2017 SQL backup). The complete text is the copy that starts at the second "Huhhuh"
    # and ends at "Kärsin."; the rest is duplicate fragments.
    if entry_id == "141":
        start = text.index("Huhhuh", 1)
        end = text.index("Kärsin.", start) + len("Kärsin.")
        text = text[start:end]
    # Entry 11: the whole text was pasted twice, the copies glued after "Hyvää yötä."
    if entry_id == "11":
        end = text.index("Hyvää yötä.") + len("Hyvää yötä.")
        text = text[:end]
    return text


def to_markdown(text):
    """Plain 2004 text -> Markdown. Blank lines stay paragraph breaks; single newlines are
    kept and rendered as <br> by the build (nl2br). Bare URLs become autolinks."""
    text = clean_text(text)
    text = re.sub(r"(?<![<(])\b((?:https?://|www\.)[^\s<>()]+[^\s<>().,!?;:])",
                  lambda m: "<" + (m.group(1) if m.group(1).startswith("http") else "http://" + m.group(1)) + ">",
                  text)
    return text


def yaml_str(s):
    return json.dumps(s, ensure_ascii=False)


def main():
    src = json.loads((ROOT / "archive/db_export.json").read_text(encoding="utf-8"))
    out_dir = ROOT / "content/diary"
    if any(out_dir.glob("*.md")) and "--force" not in sys.argv:
        sys.exit("content/diary already has entries; pass --force to overwrite them")
    out_dir.mkdir(parents=True, exist_ok=True)
    for f in out_dir.glob("*.md"):
        f.unlink()

    locations = {r["id"]: r["name"].strip() for r in src["aus_location"]}

    # Entries: grouped by date, ordered by id within a day (the order the 2004 site used)
    by_day = defaultdict(list)
    for r in src["aus_diary"]:
        by_day[to_date(r["datetimestamp"])].append(r)
    legacy = {}
    n = 0
    for day in sorted(by_day):
        for i, r in enumerate(sorted(by_day[day], key=lambda r: int(r["id"])), 1):
            name = f"{day.isoformat()}-{i}.md"
            lines = ["---",
                     f"date: {day.isoformat()}",
                     f"title: {yaml_str(clean_text(r['title']))}",
                     f"legacy_id: {r['id']}"]
            np = [l.strip() for l in clean_text(r["now_playing_text"]).split("\n") if l.strip()]
            if np:
                lines.append("now_playing:")
                lines += [f"  - {yaml_str(l)}" for l in np]
            lines += ["---", "", to_markdown(fix_known_errors(r["id"], r["entry"])), ""]
            (out_dir / name).write_text("\n".join(lines), encoding="utf-8")
            legacy[r["id"]] = day.isoformat()
            n += 1

    # Day data: one set of mood/stress/beer/coffee per (day, location). Travel days have
    # several locations. Late March was partly entered twice (once at Helsinki midnight,
    # once at Melbourne midnight) with the same values, so identical sets are merged.
    raw = defaultdict(lambda: defaultdict(dict))
    skipped = 0
    for r in src["aus_diary_attribute"]:
        if not r["datetimestamp"]:
            skipped += 1
            continue
        raw[(to_date(r["datetimestamp"]).isoformat(), r["datetimestamp"])][r["location_id"]][ATTR_KEYS[r["attribute_id"]]] = int(r["amount"])
    days_out = defaultdict(list)
    for (d, _ts) in sorted(raw):
        for loc_id, vals in sorted(raw[(d, _ts)].items(), key=lambda kv: int(kv[0])):
            rec = {"location": locations.get(loc_id, "")}
            rec.update({k: vals[k] for k in ("mood", "stress", "beer", "coffee") if k in vals})
            if rec not in days_out[d]:
                days_out[d].append(rec)
    days_out = dict(sorted(days_out.items()))
    (ROOT / "content/days.json").write_text(
        "{\n" + ",\n".join(f' "{d}": [' + ", ".join(json.dumps(r, ensure_ascii=False) for r in recs) + "]"
                             for d, recs in days_out.items()) + "\n}\n", encoding="utf-8")

    # Photo captions from the 2004 database, keyed by camera file stem
    caps = {}
    for r in src["aus_picture"]:
        stem = Path(r["filename"]).stem
        if not stem:
            continue
        fi, en = clean_text(r["description_fin"]), clean_text(r["description_eng"])
        loc = locations.get(r["location_id"], "") if r["location_id"] not in ("0", "") else ""
        caps[stem] = {"diary_date": r["path"].replace("_", "-"), "caption_fi": fi, "caption_en": en, "location": loc}
    (ROOT / "content/photos").mkdir(parents=True, exist_ok=True)
    (ROOT / "content/photos/captions_2004.json").write_text(
        json.dumps(caps, ensure_ascii=False, indent=1, sort_keys=True) + "\n", encoding="utf-8")

    (ROOT / "content/legacy_ids.json").write_text(json.dumps(dict(sorted(legacy.items(), key=lambda kv: int(kv[0]))), indent=1) + "\n")
    print(f"{n} entries on {len(by_day)} days, {len(days_out)} day-data rows ({skipped} rows without a date skipped), {len(caps)} captions")


if __name__ == "__main__":
    main()
