# IFR-StaffVRCList

Lists read by the Infurred VRChat world, published with GitHub Pages at
https://pupbrutus.github.io/IFR-StaffVRCList/ (VRChat only loads text and images from allowlisted hosts such as
`*.github.io`; `raw.githubusercontent.com` is not one of them).

| File | Used for |
|---|---|
| `staff` | One VRChat display name per line. Staff access (AccessTXL), the BTS staff tag and the staff board. |
| `djs` | One display name per line. DJ booth auto-unlock. |
| `board.tsv` | Staff board titles and pictures (instructions at the top of the file). |
| `title-order.txt` | Title ranking for the staff board (Director first). Staff are sorted by title, then name. |
| `photos/` | Pictures referenced from `board.tsv`, plus `Default_pfp.jpg` for anyone without one. Any size; they are cropped square and shrunk to 128 px. |

Every push to `main` runs `.github/workflows/pages.yml`, which runs `tools/build_site.py` and publishes `staff`, `djs`,
`board.txt` and `atlas.png`. Players get changes within about 10 minutes (Pages caching), the next time they join.

To check a change locally: `pip install pillow`, then `python tools/build_site.py` and look in `_site/`.
