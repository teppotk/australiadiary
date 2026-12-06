# EXITPLAN 2004 · Australia

Travel diary from Melbourne, February–July 2004: 196 diary entries (in Finnish), about 7,100 photos, 56 videos, a daily log of mood, stress, beers and coffees, and Thomas's track "Australia" (2005) as the soundtrack.

*Remastered 2026*: rebuilt from the old PHP/MySQL site as a static site generated from Markdown and JSON.

## Build

```bash
pip install -r requirements.txt
python3 build.py
python3 -m http.server 8777 --directory dist
```

Then open http://127.0.0.1:8777/. Every push to `main` deploys to GitHub Pages (`.github/workflows/pages.yml`).

## Editing

- Diary text: `content/diary/YYYY-MM-DD-N.md`
- Photo captions: `content/photos/media.json`
- Daily log: `content/days.json`

See `CLAUDE.md` for how the content was converted and how photos are assigned to days.
