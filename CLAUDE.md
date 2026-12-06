# CLAUDE.md

This file guides Claude Code (claude.ai/code) when working with code in this repository.

## Project purpose

**EXITPLAN 2004 · Remastered 2026**: the Australia travel diary (Melbourne, 9.2.–4.7.2004), written in Finnish, with the trip's photos, videos and daily mood/stress/beer/coffee log. It replaces the old PHP/MySQL site (`voidobjects.com/australia2004/`) with a static site built from Markdown and JSON, published on GitHub Pages. No database is needed any more.

This is a personal project. Use the **teppotk** GitHub account for it.

The 2026 PHP version is kept for reference on the local Homebrew Apache server (`/opt/homebrew/var/www/australia2004`, MySQL database `voidobjectscom`, files owned by the macOS user `void`). Don't change it from here.

## Repository structure

```
australiadiary/
├── content/                      # Source of truth: edit these
│   ├── diary/YYYY-MM-DD-N.md         # One file per entry: frontmatter (date, title, legacy_id, now_playing) + Markdown
│   ├── diary/YYYY-MM-DD-N.en.md      # English translation: frontmatter (title) + Markdown
│   ├── days.json                     # Daily log per date: list of {location, mood, stress, beer, coffee}
│   ├── day_titles_2004.json          # English one-line day headlines from the 2004 visual diary (April only)
│   ├── legacy_ids.json               # Old aus_diary id -> date (for the old-URL redirects)
│   ├── music/thomas-australia-2005.mp3   # Thomas's track, the site's soundtrack
│   └── photos/
│       ├── media.json                # Every photo/video: date, file, size, time, camera, captions, location
│       ├── damaged.json              # Photos damaged on the 2004 DVD: keep_top crop or hide
│       ├── restored_2004/            # Intact 2004 web versions of 31 damaged photos
│       ├── captions_2004.json        # Captions from the 2004 database (input to process_photos.py)
│       ├── web/<date>/               # 1024 px web versions, panoramas 640 px high, videos (mp4 + poster)
│       └── thumbs/<date>/            # 400x300 grid thumbnails
├── assets/                       # style.css, app.js (photo lightbox), lang.js (Suomi/English switch), hero.jpg, favicon.ico
├── build.py                      # content/ -> dist/ (static HTML)
├── scripts/
│   ├── export_db.php                 # One-off: MySQL -> archive/db_export.json (done)
│   ├── convert_db.py                 # One-off: db_export.json -> content/ (done; --force overwrites edits!)
│   └── process_photos.py             # Camera exports in Dropbox -> content/photos/ (incremental)
├── archive/db_export.json        # Raw snapshot of the aus_* tables, December 2026
└── .github/workflows/pages.yml   # Builds and deploys on every push to main
```

`dist/` is not committed; the workflow builds it.

## Commands

```bash
pip install -r requirements.txt
python3 build.py                     # dist/ with photos/music/assets symlinked
python3 -m http.server 8777 --directory dist
python3 build.py --copy              # what CI runs: real copies, ready to upload
python3 scripts/process_photos.py    # after changing damaged.json or the photo source
```

## Key facts

- **Entry dates.** The 2004 admin stored timestamps at local midnight, most in Finnish time but 40 entries in Melbourne time. `convert_db.py` takes whichever zone gives midnight. The old PHP site read them all as Finnish time and shows those 40 a day early.
- **Photo days.** Both cameras were on Finnish time until late February (+9 h to Melbourne), and photos taken before 04:00 belong to the previous diary day. A photo captioned in 2004 keeps the day the 2004 site gave it. Videos take the day of the nearest-numbered Sony photo. See the docstring in `process_photos.py`.
- **Photo source.** `~/Dropbox (Personal)/PHOTOS_MASTER_dropbox/PHOTOS JPG - ALL YEARS/2004 JPG Photos Exports (Australia only) (not full res maybe?)`: 7137 JPGs and 56 MP4s, full camera resolution (Canon 3072x2048). About 45 photos were already damaged there (the bottom part replaced by black, grey or green); they are listed in `damaged.json`. For 31 of them the 400 px web version published in 2004 (from `/opt/homebrew/var/www/australia_photos/` and the Dropbox copy `2_AREA/VOIDOBJECTS/.../australia_photos-orig2004set-FebMissingSome/`) is intact; those are in `content/photos/restored_2004/` and replace the damaged picture; its README.md lists every restored and still-damaged photo, to look for full-resolution originals in the HQ archive later. The 2023 "midres" folder in Dropbox is the same 2015 export (pixel-identical), so it offers nothing more.
- **Size budget.** GitHub Pages allows a 1 GB site. Photos + thumbnails + videos are about 750 MB, which is why the web versions are 1024 px.
- **Captions** are edited in `media.json` (`caption_fi`, `caption_en`, `location`). `process_photos.py` keeps them when re-run.
- **Entry text** is Markdown with single newlines kept as line breaks (`nl2br`). Entries 141 and 11 had 2004 copy-paste duplications, fixed in `convert_db.py`.
- **Links are relative**, so the site works both at `teppotk.github.io/australiadiary/` and on its own domain.
- **Old URLs.** `404.html` forwards `entry_show.php?entry_id=N`, `photos_show.php`, `entry_list.php`, `tilas.php` and `visual_diary/` to the new pages. It works only for requests that reach this site; the old voidobjects.com addresses need DNS or a redirect on that server (not decided yet).
- **Softened passages.** In December 2026 a dozen 2004 jokes aimed at nationalities or ethnic groups (entries 2004-02-10-2, 02-26-2, 03-02-2, 03-12-2, 03-30-1, 04-15-1, 05-21-1, 06-10-2, 06-27-1, 06-28-1, 06-29-1, and the English of 06-17-2) were rewritten in both languages so the joke lands on the writers or the situation instead. The untouched 2004 text is in `archive/db_export.json`. Re-running `convert_db.py --force` would bring the originals back.
- **Two languages.** Every entry has an English translation (`.en.md`, December 2026, written to keep the casual, sarcastic tone of the original). Pages carry both versions; the Suomi/English switch (header and above the entries) sets `lang-fi`/`lang-en` on `<html>` and CSS hides the other. The choice is saved in localStorage; the default is Finnish for Finnish browsers and English otherwise. An entry without a `.en.md` shows the Finnish text in both modes. Photo captions follow the same switch.
- **Daily log** exists only for 20.3.–28.5.2004: the feature was added to the 2004 site around 20.3. The front page marks those days with a mood pill.
- **2004 headlines.** `day_titles_2004.json` holds the headlines written in 2004 for the visual diary chart (1.–30.4.). They appear above the title on April day pages, in the chart tooltips and in the "April 2004 in one line a day" list on the stats page.
- **Design.** The Nordic look of the 2026 PHP remaster (Playfair Display, Lora, Inter; linen/forest green/amber). UI labels in English; diary text in Finnish or English.
