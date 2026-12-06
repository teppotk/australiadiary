#!/usr/bin/env python3
"""Camera exports (Dropbox) -> content/photos/{web,thumbs}/<date>/ + content/photos/media.json

Source: the 2004 JPG/MP4 exports in Dropbox (7137 photos, 56 videos), named
IMG_<yyyymmdd>_<camera stem>_<model>.jpg. They are a superset of what the old PHP site served.

    python3 scripts/process_photos.py [--src DIR] [--jobs 8]

Photos damaged on the 2004 DVD are listed in content/photos/damaged.json: the lost bottom
part is cropped away (keep_top) or the photo is left out (hide). When the small 2004 web
version of a damaged photo survived intact, it is kept in content/photos/restored_2004/<id>.jpg
and used instead (whole picture, 400 px), overriding keep_top and hide.

Re-running is incremental (existing outputs are kept) and keeps every caption, date and
location already in media.json, so edits made there survive. Delete an output file to
regenerate it.

Which diary day a photo belongs to:
 1. A photo captioned in the 2004 database keeps the day the 2004 site gave it.
 2. Otherwise the EXIF time decides, corrected for the camera clocks: both cameras were still
    on Finnish time (UTC+2) when we arrived, 9 hours behind Melbourne. The Sony was set to
    local time on 26.2., the Canon between 29.2. and 6.3. Photos taken before 04:00 belong to
    the previous day (nights out end after midnight). The 2004 captions confirm the rule.
 3. Videos have no EXIF time; they take the day of the Sony photo with the nearest number
    (MOV and DSC share one counter).
"""
import argparse
import json
import re
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_SRC = Path.home() / "Dropbox (Personal)/PHOTOS_MASTER_dropbox/PHOTOS JPG - ALL YEARS/2004 JPG Photos Exports (Australia only) (not full res maybe?)"
OUT = ROOT / "content/photos"
WEB_EDGE = 1024          # long edge of the web version
PANO_HEIGHT = 640        # panoramas (aspect > 2.2) keep their width, up to this height
THUMB = "400x300"        # centre-cropped grid thumbnail

NAME_RE = re.compile(r"^IMG_(\d{8})_(.+?)(?:_(CYBERSHOT|Canon EOS 300D DIGITAL(?:-2)?|E775))?_?\.(jpg|mp4)$", re.I)
CAMERAS = {"CYBERSHOT": "Sony Cyber-shot", "Canon EOS 300D DIGITAL": "Canon EOS 300D",
           "Canon EOS 300D DIGITAL-2": "Canon EOS 300D", "E775": "Nikon Coolpix 775"}
SONY_LOCAL_FROM = datetime(2004, 2, 26, 12, 0)
CANON_LOCAL_FROM = datetime(2004, 3, 3, 0, 0)
NIGHT_ENDS = 4


def run(cmd):
    subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)


def exif_times(src):
    out = subprocess.run(["exiftool", "-q", "-j", "-r", "-ext", "jpg", "-ext", "mp4",
                          "-DateTimeOriginal", "-ImageWidth", "-ImageHeight", "-Orientation#", str(src)],
                         check=True, capture_output=True, text=True).stdout
    return {Path(r["SourceFile"]).name: r for r in json.loads(out)}


def safe(stem):
    return re.sub(r"[^A-Za-z0-9_-]+", "-", stem).strip("-_")


def local_time(dt_str, camera):
    t = datetime.strptime(dt_str[:19], "%Y:%m:%d %H:%M:%S")
    if (camera == "Sony Cyber-shot" and t < SONY_LOCAL_FROM) or (camera == "Canon EOS 300D" and t < CANON_LOCAL_FROM):
        t += timedelta(hours=9)
    return t


def diary_day(t):
    return (t - timedelta(hours=NIGHT_ENDS)).date().isoformat()


def make_image(src, web, thumb, pano, keep_top=None, force=False):
    # Damaged photos are always regenerated, so a changed keep_top takes effect
    if keep_top or force:
        web.unlink(missing_ok=True)
        thumb.unlink(missing_ok=True)
    if not web.exists():
        web.parent.mkdir(parents=True, exist_ok=True)
        size = f"x{PANO_HEIGHT}>" if pano else f"{WEB_EDGE}x{WEB_EDGE}>"
        crop = ["-gravity", "north", "-crop", f"100%x{keep_top * 100:g}%+0+0", "+repage"] if keep_top else []
        run(["magick", str(src), "-auto-orient", *crop, "-resize", size, "-strip", "-interlace", "Plane",
             "-sampling-factor", "4:2:0", "-quality", "74", str(web)])
    if not thumb.exists():
        thumb.parent.mkdir(parents=True, exist_ok=True)
        run(["magick", str(web), "-thumbnail", THUMB + "^", "-gravity", "center", "-extent", THUMB,
             "-strip", "-quality", "70", str(thumb)])


def make_video(src, web, poster, thumb):
    if not web.exists():
        web.parent.mkdir(parents=True, exist_ok=True)
        run(["ffmpeg", "-y", "-v", "error", "-i", str(src), "-c:v", "libx264", "-crf", "24", "-preset", "slow",
             "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "64k", "-movflags", "+faststart", str(web)])
    if not poster.exists():
        run(["ffmpeg", "-y", "-v", "error", "-ss", "0.5", "-i", str(web), "-frames:v", "1", "-q:v", "3", str(poster)])
    if not thumb.exists():
        thumb.parent.mkdir(parents=True, exist_ok=True)
        run(["magick", str(poster), "-thumbnail", THUMB + "^", "-gravity", "center", "-extent", THUMB,
             "-strip", "-quality", "70", str(thumb)])


def probe_size(path):
    out = subprocess.run(["magick", "identify", "-format", "%w %h", str(path)], capture_output=True, text=True, check=True).stdout
    w, h = out.split()[:2]
    return int(w), int(h)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", type=Path, default=DEFAULT_SRC)
    ap.add_argument("--jobs", type=int, default=8)
    args = ap.parse_args()
    if not args.src.is_dir():
        sys.exit(f"source folder not found: {args.src}")

    captions = json.loads((OUT / "captions_2004.json").read_text(encoding="utf-8"))
    damaged = {k: v for k, v in json.loads((OUT / "damaged.json").read_text(encoding="utf-8")).items()
               if not k.startswith("_")} if (OUT / "damaged.json").exists() else {}
    restored = {p.stem: p for p in (OUT / "restored_2004").glob("*.jpg")}
    media_path = OUT / "media.json"
    old = {m["id"]: m for m in json.loads(media_path.read_text(encoding="utf-8"))} if media_path.exists() else {}

    print("reading EXIF ...", flush=True)
    exif = exif_times(args.src)
    files = sorted(p for p in args.src.rglob("*") if p.suffix.lower() in (".jpg", ".mp4") and not p.name.startswith("."))

    items, used = [], set()
    for p in files:
        m = NAME_RE.match(p.name)
        if not m:
            print("skipping unrecognised file name:", p.name)
            continue
        fdate, stem, model, ext = m.groups()
        camera = CAMERAS.get(model or "", "")
        if not camera and stem.startswith("DSC"):
            camera = "Sony Cyber-shot"
        name = safe(stem)
        while name in used:
            name += "-2"
        used.add(name)
        if damaged.get(name, {}).get("hide") and name not in restored:
            continue
        is_video = ext.lower() == "mp4"
        e = exif.get(p.name, {})
        dt = e.get("DateTimeOriginal")
        t = local_time(dt, camera) if dt and not dt.startswith("0000") else None
        items.append({"src": p, "id": name, "stem": stem, "fdate": fdate, "camera": camera,
                      "type": "video" if is_video else "image", "t": t,
                      "w": e.get("ImageWidth"), "h": e.get("ImageHeight"), "orient": e.get("Orientation")})

    # Day for each item
    sony = sorted((int(i["stem"][3:]), i) for i in items
                  if i["stem"].startswith("DSC") and i["stem"][3:].isdigit() and i["t"])
    mismatch = []
    for i in items:
        cap = captions.get(i["stem"])
        rule = diary_day(i["t"]) if i["t"] else None
        if i["type"] == "video" and not rule:
            num = re.match(r"MOV(\d+)", i["stem"])
            if num and sony:
                n = int(num.group(1))
                rule = diary_day(min(sony, key=lambda s: abs(s[0] - n))[1]["t"])
        if not rule:
            rule = f"{i['fdate'][:4]}-{i['fdate'][4:6]}-{i['fdate'][6:]}"
        if cap and cap["diary_date"] and cap["diary_date"] != rule:
            mismatch.append((i["stem"], cap["diary_date"], rule))
        i["date"] = cap["diary_date"] if cap and cap["diary_date"] else rule

    # Build outputs
    def work(i):
        d = i["date"]
        thumb = OUT / "thumbs" / d / f"{i['id']}.jpg"
        if i["type"] == "image":
            pano = bool(i["w"] and i["h"]) and max(i["w"], i["h"]) / min(i["w"], i["h"]) > 2.2
            web = OUT / "web" / d / f"{i['id']}.jpg"
            if i["id"] in restored:
                make_image(restored[i["id"]], web, thumb, False, force=True)
            else:
                make_image(i["src"], web, thumb, pano, damaged.get(i["id"], {}).get("keep_top"))
            i["web"], i["poster"] = web, None
        else:
            web = OUT / "web" / d / f"{i['id']}.mp4"
            poster = OUT / "web" / d / f"{i['id']}.poster.jpg"
            make_video(i["src"], web, poster, thumb)
            i["web"], i["poster"] = web, poster
        i["thumb"] = thumb
        i["size"] = probe_size(poster if i["type"] == "video" else web)
        return i

    print(f"processing {len(items)} files with {args.jobs} jobs ...", flush=True)
    done = 0
    with ThreadPoolExecutor(args.jobs) as ex:
        for _ in ex.map(work, items):
            done += 1
            if done % 500 == 0:
                print(f"  {done}/{len(items)}", flush=True)

    # Remove outputs that no longer belong to any item (e.g. after a date change)
    keep = {str(p) for i in items for p in (i["web"], i["thumb"], i["poster"]) if p}
    for sub in ("web", "thumbs"):
        for f in (OUT / sub).rglob("*"):
            if f.is_file() and str(f) not in keep:
                f.unlink()
        for dpath in sorted((OUT / sub).glob("*"), reverse=True):
            if dpath.is_dir() and not any(dpath.iterdir()):
                dpath.rmdir()

    media = []
    for i in sorted(items, key=lambda i: (i["date"], i["t"] or datetime.min, i["id"])):
        cap = captions.get(i["stem"], {})
        prev = old.get(i["id"], {})
        rec = {
            "id": i["id"],
            "date": i["date"],
            "type": i["type"],
            "file": i["web"].relative_to(OUT).as_posix(),
            "thumb": i["thumb"].relative_to(OUT).as_posix(),
            "w": i["size"][0], "h": i["size"][1],
            "taken": i["t"].strftime("%Y-%m-%d %H:%M") if i["t"] else "",
            "camera": i["camera"],
            "caption_fi": prev.get("caption_fi", cap.get("caption_fi", "")),
            "caption_en": prev.get("caption_en", cap.get("caption_en", "")),
            "location": prev.get("location", cap.get("location", "")),
        }
        if i["poster"]:
            rec["poster"] = i["poster"].relative_to(OUT).as_posix()
        media.append(rec)
    media_path.write_text("[\n" + ",\n".join(json.dumps(m, ensure_ascii=False) for m in media) + "\n]\n", encoding="utf-8")

    n_cap = sum(1 for m in media if m["caption_fi"] or m["caption_en"])
    print(f"{len(media)} items ({sum(m['type'] == 'video' for m in media)} videos), {n_cap} with captions, "
          f"{len({m['date'] for m in media})} days")
    if mismatch:
        print(f"{len(mismatch)} captioned photos where the 2004 day differs from the EXIF rule (2004 day kept):")
        for s, a, b in mismatch[:20]:
            print(f"  {s}: 2004 {a}, rule {b}")


if __name__ == "__main__":
    main()
