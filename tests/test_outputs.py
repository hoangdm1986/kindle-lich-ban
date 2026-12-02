import sys
import tempfile
import unittest
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "generator"))

import lunar  # noqa: E402
import render as R  # noqa: E402
import weather as wx  # noqa: E402
from PIL import Image, ImageChops  # noqa: E402

VN = timezone(timedelta(hours=7))


class OutputTests(unittest.TestCase):
    def setUp(self):
        self.day = date(2026, 12, 2)
        self.info = lunar.day_info(self.day, [])
        self.now = datetime(2026, 12, 2, 3, 0, tzinfo=VN)
        self.img = R.render(self.info, None, "Hà Nội", self.now)

    def write(self, flip):
        d = tempfile.mkdtemp()
        R.write_outputs(Path(d), self.img, self.info, self.now, False, flip=flip)
        return Path(d)

    def same(self, a, b):
        return ImageChops.difference(Image.open(a).convert("L"), Image.open(b).convert("L")).getbbox() is None

    def test_flip_swaps_rot_files(self):
        n, f = self.write(False), self.write(True)
        self.assertTrue(self.same(n / "calendar_rot90.png", f / "calendar_rot270.png"))
        self.assertTrue(self.same(n / "calendar_rot270.png", f / "calendar_rot90.png"))
        self.assertFalse(self.same(n / "calendar_rot90.png", f / "calendar_rot90.png"))
        self.assertTrue(self.same(n / "calendar_landscape.png", f / "calendar_landscape.png"))  # iPad không đổi
        self.assertEqual(Image.open(f / "calendar_rot90.png").size, (1264, 1680))

    def test_weather_cache_roundtrip_and_stale(self):
        fc = [wx.DayForecast(date(2026, 12, 1) + timedelta(days=i), 3, 25, 19, 20) for i in range(4)]
        back = wx.from_json(wx.to_json(fc), date(2026, 12, 2))
        self.assertEqual([f.day for f in back], [date(2026, 12, 2), date(2026, 12, 3), date(2026, 12, 4)])
        with self.assertRaises(ValueError):
            wx.from_json(wx.to_json(fc), date(2026, 12, 9))  # đã quá cũ

    def test_write_weather_json(self):
        fc = [wx.DayForecast(self.day, 0, 27, 18, None)]
        d = Path(tempfile.mkdtemp())
        R.write_outputs(d, self.img, self.info, self.now, True, forecast=fc)
        self.assertTrue((d / "weather.json").exists())


if __name__ == "__main__":
    unittest.main()
