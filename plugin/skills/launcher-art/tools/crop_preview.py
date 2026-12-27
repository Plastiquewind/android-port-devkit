"""What a port's pictures look like on differently shaped screens: a contact sheet to look at before building.

    python crop_preview.py splash PICTURE --out SHEET.png
    python crop_preview.py backdrop PICTURE [--upright PICTURE] [--shade #99000000] --out SHEET.png
    python crop_preview.py icon FOREGROUND.png [--background PICTURE|#RRGGBB] [--inset 16.667] --out SHEET.png

splash and backdrop are cropped as the apps do it: scaled to fill the screen, centred, the overflow cut (ImageView's
CENTER_CROP, the launcher's Ui.Backdrop). The splash is shown sideways only. --upright is the launcher's picture for a
screen held upright (drawable-port-nodpi). An icon layer is a picture over the whole 108 dp canvas, or with --inset one
set in by that percentage on each side; it is drawn under the masks that home screens use, with the 66 dp safe circle.
The numbers printed are the part of the picture each screen shows. Nothing is judged: look at the sheet. Needs Pillow.
"""
import argparse
from pathlib import Path

SIDEWAYS = [("21:9 phone", 21, 9), ("20:9 phone", 20, 9), ("16:9 handheld", 16, 9), ("16:10 tablet", 16, 10),
            ("4:3 tablet", 4, 3), ("unfolded, 6:5", 6, 5)]
UPRIGHT = [(name, h, w) for name, w, h in SIDEWAYS]
MASKS = ("circle", "squircle", "rounded square", "teardrop")
CANVAS, SEEN, SAFE = 108, 72, 66   # dp of an adaptive icon: the layers, what a mask can show, what no mask cuts


def cover(size, shape):
    """The box of a picture that a screen of this shape shows: as large as possible, centred."""
    (w, h), (a, b) = size, shape
    if w * b > h * a:
        part = max(1, h * a // b)
        return (w - part) // 2, 0, (w - part) // 2 + part, h
    part = max(1, w * b // a)
    return 0, (h - part) // 2, w, (h - part) // 2 + part


def color(text):
    """(r, g, b, a) of Android's #RRGGBB or #AARRGGBB."""
    digits = text.lstrip("#")
    if len(digits) not in (6, 8):
        raise SystemExit(f"{text}: expected #RRGGBB or #AARRGGBB")
    values = [int(digits[i:i + 2], 16) for i in range(0, len(digits), 2)]
    return (*values, 255) if len(values) == 3 else (*values[1:], values[0])


def screens(picture, shapes, shade=None, area=90000):
    """(label, view) per screen shape, all of about the same area."""
    from PIL import Image
    views = []
    for name, a, b in shapes:
        box = cover(picture.size, (a, b))
        scale = (area / (a * b)) ** 0.5
        view = picture.resize((round(a * scale), round(b * scale)), Image.LANCZOS, box=box)
        if shade:
            view = Image.alpha_composite(view.convert("RGBA"), Image.new("RGBA", view.size, shade)).convert("RGB")
        shown = f"{100 * (box[2] - box[0]) / picture.width:.0f}% of the width, {100 * (box[3] - box[1]) / picture.height:.0f}% of the height"
        print(f"{name} {'upright' if b > a else 'sideways'}: {shown}")
        views.append((f"{name}: {shown}", view))
    return views


def mask(kind, size):
    from PIL import Image, ImageDraw
    big = size * 4
    image = Image.new("L", (big, big), 0)
    draw = ImageDraw.Draw(image)
    if kind == "circle":
        draw.ellipse((0, 0, big - 1, big - 1), fill=255)
    elif kind == "squircle":
        half = big / 2
        for y in range(big):
            reach = half * (1 - abs((y + 0.5 - half) / half) ** 4) ** 0.25
            draw.line((half - reach, y, half + reach, y), fill=255)
    elif kind == "rounded square":
        draw.rounded_rectangle((0, 0, big - 1, big - 1), big * 0.2, fill=255)
    else:
        draw.ellipse((0, 0, big - 1, big - 1), fill=255)
        draw.rounded_rectangle((big // 2, big // 2, big - 1, big - 1), big * 0.1, fill=255)
    return image.resize((size, size), Image.LANCZOS)


def icon(foreground, background, inset, seen=288):
    """(label, view) per mask, then the picture with the safe circle drawn over it."""
    from PIL import Image, ImageDraw
    size = seen * CANVAS // SEEN
    canvas = background.convert("RGBA").resize((size, size), Image.LANCZOS)
    margin = round(size * inset / 100)
    layer = foreground.convert("RGBA").resize((size - 2 * margin,) * 2, Image.LANCZOS)
    canvas.alpha_composite(layer, (margin, margin))
    start = (size - seen) // 2
    middle = canvas.crop((start, start, start + seen, start + seen)).convert("RGB")
    views = []
    for kind in MASKS:
        view = Image.new("RGB", (seen, seen), (128, 128, 128))
        view.paste(middle, (0, 0), mask(kind, seen))
        views.append((kind, view))
    guide = middle.copy()
    edge = round(seen * (1 - SAFE / SEEN) / 2)
    ImageDraw.Draw(guide).ellipse((edge, edge, seen - edge, seen - edge), outline=(255, 0, 255), width=3)
    return views + [("safe circle: keep all that matters inside", guide)]


def sheet(views, target, columns=3, gap=16, line=20):
    from PIL import Image, ImageDraw
    rows = [views[i:i + columns] for i in range(0, len(views), columns)]
    cell = max(max(view.width for _, view in views), 330)
    heights = [max(view.height for _, view in row) + line + gap for row in rows]
    page = Image.new("RGB", (gap + columns * (cell + gap), gap + sum(heights)), (40, 40, 40))
    draw, y = ImageDraw.Draw(page), gap
    for row, height in zip(rows, heights):
        for column, (label, view) in enumerate(row):
            x = gap + column * (cell + gap)
            draw.text((x, y), label, fill=(255, 255, 255))
            page.paste(view, (x, y + line))
        y += height
    target.parent.mkdir(parents=True, exist_ok=True)
    page.save(target)
    print(target)


def main():
    from PIL import Image
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("kind", choices=("splash", "backdrop", "icon"))
    parser.add_argument("picture", type=Path)
    parser.add_argument("--upright", type=Path)
    parser.add_argument("--shade", default="#99000000")
    parser.add_argument("--background", default="#202020")
    parser.add_argument("--inset", type=float, default=0)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    if not 0 <= args.inset < 50:
        parser.error("--inset is a percentage from 0 to below 50")
    picture = Image.open(args.picture)
    if args.kind == "icon":
        behind = (Image.new("RGBA", (8, 8), color(args.background)) if args.background.startswith("#")
                  else Image.open(args.background))
        return sheet(icon(picture, behind, args.inset), args.out)
    views = screens(picture.convert("RGB"), SIDEWAYS, color(args.shade) if args.kind == "backdrop" else None)
    if args.kind == "backdrop":
        upright = Image.open(args.upright) if args.upright else picture
        views += screens(upright.convert("RGB"), UPRIGHT, color(args.shade))
    sheet(views, args.out)


if __name__ == "__main__":
    main()
