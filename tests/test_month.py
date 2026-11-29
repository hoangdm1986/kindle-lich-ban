import sys
import unittest
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "generator"))

import month  # noqa: E402

SAMPLE = (ROOT / "tests" / "fixtures" / "sample.ics").read_text(encoding="utf-8")
VN = timezone(timedelta(hours=7))


class MonthTests(unittest.TestCase):
    def setUp(self):
        self.ev = month.parse_events(SAMPLE, date(2026, 12, 1), date(2026, 12, 31))

    def titles(self, d):
        return [i.title for i in self.ev.get(d, [])]

    def test_timed_event_and_exdate(self):
        self.assertIn("Họp giao ban", self.titles(date(2026, 12, 3)))
        self.assertNotIn("Tập thể dục", self.titles(date(2026, 12, 3)))  # bị EXDATE loại
        self.assertIn("Tập thể dục", self.titles(date(2026, 12, 1)))

    def test_multi_day_all_day(self):
        for d in (7, 8, 9):
            self.assertIn("Công tác Đà Nẵng", self.titles(date(2026, 12, d)))
        self.assertNotIn("Công tác Đà Nẵng", self.titles(date(2026, 12, 10)))  # DTEND không bao gồm

    def test_yearly_recurrence(self):
        self.assertIn("Sinh nhật bạn", self.titles(date(2026, 12, 15)))

    def test_utc_converted_to_vn(self):
        it = [i for i in self.ev[date(2026, 12, 20)]][0]
        self.assertEqual(it.start.strftime("%H:%M"), "09:00")

    def test_all_day_sorted_first(self):
        self.assertTrue(self.ev[date(2026, 12, 8)][0].all_day)

    def test_calendar_color(self):
        self.assertEqual(self.ev[date(2026, 12, 3)][0].color, (0x1B, 0xAD, 0xF8))

    def test_webcal_normalized(self):
        self.assertEqual(month.normalize_url("webcal://x.example/a"), "https://x.example/a")

    def test_render_size_and_error_banner(self):
        now = datetime(2026, 12, 8, 12, 30, tzinfo=VN)
        img = month.render_month(date(2026, 12, 8), self.ev, {}, now)
        self.assertEqual(img.size, (month.MW, month.MH))
        img2 = month.render_month(date(2026, 12, 8), None, {}, now, error="Lỗi lịch: test")
        self.assertEqual(img2.size, (month.MW, month.MH))

    def test_window_today_in_first_row(self):
        for ws in ("mon", "sun"):
            for k in range(14):
                t = date(2026, 11, 23) + timedelta(days=k)
                first, last = month.window(t, ws)
                self.assertLessEqual(first, t)
                self.assertLess((t - first).days, 7)  # hôm nay nằm trong hàng đầu
                self.assertEqual((last - first).days, 7 * month.ROWS - 1)
                self.assertEqual(first.weekday(), 0 if ws == "mon" else 6)

    def test_render_rolling(self):
        now = datetime(2026, 11, 29, 12, 0, tzinfo=VN)
        for ws in ("mon", "sun"):
            month.render_month(date(2026, 11, 29), {}, {"week_start": ws}, now)


if __name__ == "__main__":
    unittest.main()
