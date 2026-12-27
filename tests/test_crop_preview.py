"""The launcher-art skill's crop previews: the part of a picture a screen shows, and the icon masks.

usage: python -m unittest discover -s tests   (the pictures need Pillow)
"""
import contextlib
import importlib.util
import io
from pathlib import Path
import sys
import tempfile
import unittest
from unittest import mock

SKILL = Path(__file__).resolve().parents[1] / "plugin/skills/launcher-art"
sys.path.insert(0, str(SKILL / "tools"))
import crop_preview  # noqa: E402


class Cover(unittest.TestCase):
    def test_24_9_loses_only_its_sides_on_every_sideways_screen(self):
        for name, a, b in crop_preview.SIDEWAYS:
            left, top, right, bottom = crop_preview.cover((2880, 1080), (a, b))
            self.assertEqual((top, bottom), (0, 1080), name)
            self.assertGreaterEqual(right - left, 0.45 * 2880, name)

    def test_5_6_loses_only_its_sides_on_every_upright_screen(self):
        for name, a, b in crop_preview.UPRIGHT:
            left, top, right, bottom = crop_preview.cover((1600, 1920), (a, b))
            self.assertEqual((top, bottom), (0, 1920), name)
            self.assertGreaterEqual(right - left, 0.5 * 1600, name)

    def test_16_9_loses_height_on_a_wide_phone(self):
        self.assertEqual(crop_preview.cover((1920, 1080), (20, 9)), (0, 108, 1920, 972))

    def test_android_colours(self):
        self.assertEqual(crop_preview.color("#99010203"), (1, 2, 3, 0x99))
        self.assertEqual(crop_preview.color("#010203"), (1, 2, 3, 255))


@unittest.skipUnless(importlib.util.find_spec("PIL"), "needs Pillow")
class Sheets(unittest.TestCase):
    def test_masks_keep_the_safe_circle(self):
        from PIL import Image, ImageChops, ImageDraw
        safe = Image.new("L", (288, 288), 0)
        edge = 288 * (1 - 66 / 72) / 2
        ImageDraw.Draw(safe).ellipse((edge + 1, edge + 1, 287 - edge, 287 - edge), fill=255)
        for kind in crop_preview.MASKS:
            lost = ImageChops.multiply(safe, ImageChops.invert(crop_preview.mask(kind, 288)))
            self.assertLess(lost.getextrema()[1], 8, kind)

    def test_every_kind_writes_a_sheet(self):
        from PIL import Image
        with tempfile.TemporaryDirectory() as folder:
            picture, out = Path(folder) / "picture.png", Path(folder) / "new" / "sheet.png"
            Image.new("RGB", (480, 180), (200, 30, 30)).save(picture)
            for arguments in (["splash"], ["backdrop", "--upright", str(picture)], ["icon", "--inset", "28.5"]):
                command = ["crop_preview.py", arguments[0], str(picture), *arguments[1:], "--out", str(out)]
                with mock.patch.object(sys, "argv", command), contextlib.redirect_stdout(io.StringIO()):
                    crop_preview.main()
                with Image.open(out) as sheet:
                    self.assertGreater(sheet.width, 900, arguments)
                out.unlink()


if __name__ == "__main__":
    unittest.main()
