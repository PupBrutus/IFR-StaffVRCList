"""Builds the GitHub Pages site for the Infurred staff board.

Output folder (default _site/):
  staff, djs   copies (line endings normalised to LF). The world's AccessTXL lists read these, so they must never
               change shape.
  board.txt    what the in-world staff board reads (format below)
  atlas.png    every staff picture in one grid image (one download in VRChat instead of one per person)
  index.html   a plain page so the site root isn't a 404

Only names in `staff` reach the board: a row in board.tsv for someone who has been removed from `staff` is ignored,
even if their picture is still listed. Staff without a board.tsv row still appear, with no title and the default picture.

Board order: by title as ranked in title-order.txt (unranked titles next, alphabetically; no title last), then by
name (case-insensitive, leading symbols ignored). The world puts staff who are in the instance first and keeps this
order within each group.

board.txt format (UTF-8, LF, tab-separated):
  line 1:  IFRBOARD <tab> 1 <tab> <grid>          grid = cells per side of the atlas
  then:    <name> <tab> <title> <tab> <cell> <tab> <shown name>
           name = exact VRChat display name (used to spot them in the instance)
           cell = atlas index (row-major from the top left), -1 = no picture
           shown name = the name with symbols the world's menu font lacks swapped for lookalikes (e.g. ∗ -> *)

Picture failures (bad URL, not an image, too big) are reported and skipped; they never fail the build, so the staff
and DJ lists are always published.
"""

import argparse
import io
import os
import shutil
import sys
import unicodedata
import urllib.request

from PIL import Image, ImageOps

ATLAS_SIZE = 1024
GRID = 8                      # 8 x 8 cells of 128 px = 64 pictures
CELL = ATLAS_SIZE // GRID
MAX_DOWNLOAD = 10 * 1024 * 1024
DEFAULT_PICTURE = "Default_pfp.jpg"   # in photos/; used for anyone with no picture (or a broken one)
USER_AGENT = "IFR-StaffVRCList-site-builder"


def read_lines(path):
    with open(path, "r", encoding="utf-8-sig") as f:
        return [line.rstrip("\r\n") for line in f]


# Symbols seen in staff names that the world's menu fonts don't have, and what to show instead
LOOKALIKES = {
    "∗": "*",   # asterisk operator
    "≺": "<",   # precedes
    "≻": ">",   # succeeds
    "–": "-", "—": "-", "−": "-",
    "‘": "'", "’": "'", "“": '"', "”": '"',
}


def shown_name(name):
    text = unicodedata.normalize("NFKC", name)
    return "".join(LOOKALIKES.get(c, c) for c in text)


def load_title_order(path):
    """Title -> rank (0 = top), case-insensitive. One title per line; # comments and blank lines ignored."""
    ranks = {}
    if os.path.exists(path):
        for line in read_lines(path):
            title = clean(line)
            if title and not title.startswith("#") and title.casefold() not in ranks:
                ranks[title.casefold()] = len(ranks)
    return ranks


def name_sort_key(name):
    # Case-insensitive, ignoring leading symbols, so "- Vorath -" sorts under V and "*RK9 Scorch*" under R
    shown = shown_name(name).casefold()
    i = 0
    while i < len(shown) and not shown[i].isalnum():
        i += 1
    return shown[i:] or shown


def board_sort_key(name, title, ranks):
    t = title.casefold()
    if t in ranks:
        group = (0, ranks[t], "")
    elif t:
        group = (1, 0, t)          # titles not in title-order.txt: after the ranked ones, alphabetically
    else:
        group = (2, 0, "")         # no title: last
    return group + (name_sort_key(name), name)


def clean(text):
    return " ".join(text.replace("\t", " ").split())


def load_board_rows(path):
    rows = {}
    order = []
    if not os.path.exists(path):
        return rows, order
    for n, line in enumerate(read_lines(path), 1):
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        parts = line.split("\t")
        name = parts[0].strip()
        if not name:
            continue
        if name in rows:
            print(f"board.tsv:{n}: duplicate row for {name!r}, keeping the first")
            continue
        title = clean(parts[1]) if len(parts) > 1 else ""
        picture = parts[2].strip() if len(parts) > 2 else ""
        rows[name] = (title, picture)
        order.append(name)
    return rows, order


def open_picture(ref, repo):
    if ref.lower().startswith(("http://", "https://")):
        req = urllib.request.Request(ref, headers={"User-Agent": USER_AGENT})
        with urllib.request.urlopen(req, timeout=20) as resp:
            data = resp.read(MAX_DOWNLOAD + 1)
        if len(data) > MAX_DOWNLOAD:
            raise ValueError("larger than 10 MB")
        return Image.open(io.BytesIO(data))
    path = os.path.normpath(os.path.join(repo, "photos", ref))
    if not path.startswith(os.path.normpath(os.path.join(repo, "photos")) + os.sep):
        raise ValueError("picture paths must stay inside photos/")
    return Image.open(path)


def make_cell(img):
    img = ImageOps.exif_transpose(img)
    img = img.convert("RGBA")
    return ImageOps.fit(img, (CELL, CELL), method=Image.LANCZOS, centering=(0.5, 0.4))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo", default=os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    ap.add_argument("--out", default="_site")
    args = ap.parse_args()
    repo = args.repo
    out = args.out if os.path.isabs(args.out) else os.path.join(repo, args.out)

    if os.path.isdir(out):
        shutil.rmtree(out)
    os.makedirs(out)

    # Same content, LF line endings only (a Windows checkout may have CRLF)
    for name in ("staff", "djs"):
        with open(os.path.join(repo, name), "rb") as f:
            data = f.read().replace(b"\r\n", b"\n")
        with open(os.path.join(out, name), "wb") as f:
            f.write(data)

    staff = []
    for line in read_lines(os.path.join(repo, "staff")):
        if line.strip() and line not in staff:
            staff.append(line)
    staff_set = set(staff)

    rows, order = load_board_rows(os.path.join(repo, "board.tsv"))
    for name in order:
        if name not in staff_set:
            print(f"board.tsv: {name!r} is not in staff, left off the board")

    # Board order (the world then lifts whoever is in the instance to the top, keeping this order within each group):
    # by title as ranked in title-order.txt, then unranked titles alphabetically, then no title; then by name
    ranks = load_title_order(os.path.join(repo, "title-order.txt"))
    for name in order:
        title = rows[name][0]
        if name in staff_set and title and title.casefold() not in ranks:
            print(f"board.tsv: title {title!r} ({name!r}) is not in title-order.txt, sorted after the ranked titles")
    board = sorted(staff, key=lambda n: board_sort_key(n, rows.get(n, ("", ""))[0], ranks))

    atlas = Image.new("RGBA", (ATLAS_SIZE, ATLAS_SIZE), (0, 0, 0, 0))
    lines = [f"IFRBOARD\t1\t{GRID}"]
    next_cell = 0

    # photos/Default_pfp.jpg (if present) takes cell 0 and is shown for anyone without a working picture of their own
    default_cell = -1
    default_path = os.path.join(repo, "photos", DEFAULT_PICTURE)
    if os.path.exists(default_path):
        try:
            atlas.paste(make_cell(Image.open(default_path)), (0, 0))
            default_cell = 0
            next_cell = 1
        except Exception as e:
            print(f"default picture {DEFAULT_PICTURE!r} skipped: {e}")

    for name in board:
        title, picture = rows.get(name, ("", ""))
        cell = default_cell
        if picture:
            if next_cell >= GRID * GRID:
                print(f"{name!r}: atlas is full ({GRID * GRID} pictures), no picture")
            else:
                try:
                    tile = make_cell(open_picture(picture, repo))
                    atlas.paste(tile, ((next_cell % GRID) * CELL, (next_cell // GRID) * CELL))
                    cell = next_cell
                    next_cell += 1
                except Exception as e:  # any bad picture is skipped, never fatal
                    print(f"{name!r}: picture {picture!r} skipped: {e}")
        lines.append(f"{name}\t{title}\t{cell}\t{shown_name(name)}")

    with open(os.path.join(out, "board.txt"), "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(lines) + "\n")
    atlas.save(os.path.join(out, "atlas.png"), optimize=True)
    with open(os.path.join(out, "index.html"), "w", encoding="utf-8", newline="\n") as f:
        f.write("<!doctype html><meta charset=utf-8><title>IFR Staff List</title>"
                "<p>Data for the Infurred VRChat world: staff, djs, board.txt, atlas.png.</p>\n")

    print(f"board: {len(board)} staff, {next_cell} pictures; wrote {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
