"""Export game images as transparent PNGs and render level maps.

Needs Pillow and the JSON produced by dtm_parser.py.

  python export_assets.py <game_dir> <data_dtm.json> <out_dir> [--levels Level_1_1,Level_5_2 | --all-levels] [--no-sprites]

Sprites: every image resource (colour .jpg/.gif) is combined with its sibling
"_<name>.gif" greyscale alpha mask (SexyApp convention) and written as PNG.

Level maps: each Level_X_Y screen is drawn by compositing its image nodes
(types 3 and 7) at their quad positions, then hidden objects (type 7) are
outlined and labelled with their _keyText.
"""
import json
import os
import sys

from PIL import Image, ImageDraw

HIDDEN_OBJECT = 7
IMAGE = 3


def load_sprite(game_dir, rel_path, cache={}):
    if rel_path in cache:
        return cache[rel_path]
    p = os.path.join(game_dir, rel_path.replace("\\", os.sep))
    im = Image.open(p).convert("RGB")
    d, b = os.path.split(os.path.splitext(p)[0])
    mask_path = os.path.join(d, "_" + b + ".gif")
    if os.path.exists(mask_path):
        m = Image.open(mask_path).convert("L")
        if m.size == im.size:
            im = im.convert("RGBA")
            im.putalpha(m)
    cache[rel_path] = im
    return im


def export_sprites(game_dir, res, out_dir):
    n = 0
    for r in res.values():
        try:
            im = load_sprite(game_dir, r["path"])
        except Exception as e:  # noqa: BLE001
            print("skip", r["path"], e)
            continue
        dst = os.path.join(out_dir, "sprites", os.path.splitext(r["path"].replace("\\", os.sep))[0] + ".png")
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        im.save(dst)
        n += 1
    print(f"exported {n} sprites")


def walk(n):
    yield n
    for c in n["children"]:
        yield from walk(c)


def render_level(game_dir, res, node, out_path):
    canvas = Image.new("RGBA", (800, 600), (0, 0, 0, 255))
    objects = []
    for n in walk(node):
        if n["type"] not in (IMAGE, HIDDEN_OBJECT):
            continue
        key = n["props"].get("_keyImg")
        if not key or key not in res:
            continue
        if int(n["props"].get("_iAlph", "255") or 255) == 0 and n["type"] == IMAGE:
            continue  # hidden alternate layers
        x, y = int(n["quad"][0]), int(n["quad"][1])
        try:
            spr = load_sprite(game_dir, res[key]["path"])
        except Exception:  # noqa: BLE001
            continue
        if spr.mode == "RGBA":
            canvas.alpha_composite(spr, (max(x, 0), max(y, 0)))
        else:
            canvas.paste(spr, (max(x, 0), max(y, 0)))
        if n["type"] == HIDDEN_OBJECT:
            objects.append((x, y, spr.size, n["props"].get("_keyText", n["name"]), n["props"].get("_iGroup")))
    draw = ImageDraw.Draw(canvas)
    for x, y, (w, h), label, group in objects:
        colour = (255, 60, 60, 255) if group in (None, "1") else (60, 200, 255, 255)
        draw.rectangle([x, y, x + w, y + h], outline=colour, width=2)
        draw.text((x + 2, y + 1), label, fill=(255, 255, 0, 255))
    canvas.convert("RGB").save(out_path)
    return len(objects)


def main():
    game_dir, dtm_json, out_dir = sys.argv[1:4]
    flags = sys.argv[4:]
    doc = json.load(open(dtm_json, encoding="utf-8"))
    res = {r["key"]: r for r in doc["resources"]}
    os.makedirs(out_dir, exist_ok=True)
    if "--no-sprites" not in flags:
        export_sprites(game_dir, res, out_dir)
    levels = []
    if "--all-levels" in flags:
        levels = [c["name"] for c in doc["root"]["children"] if c["name"].startswith("Level_")]
    if "--levels" in flags:
        levels = flags[flags.index("--levels") + 1].split(",")
    screens = {c["name"]: c for c in doc["root"]["children"]}
    os.makedirs(os.path.join(out_dir, "levels"), exist_ok=True)
    for name in levels:
        node = screens[name]
        out = os.path.join(out_dir, "levels", f"{name}_{node['props'].get('type_game', 'x')}.png")
        cnt = render_level(game_dir, res, node, out)
        print(f"{name}: {node['props'].get('type_game')} -> {cnt} hidden objects -> {out}")


if __name__ == "__main__":
    main()
