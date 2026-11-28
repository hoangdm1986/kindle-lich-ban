"""Kiểm tra âm lịch / can chi với các ngày đã biết.

Chạy:  python -m unittest discover -s tests -v   (từ thư mục gốc của repo)
"""
import sys
import unittest
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "generator"))

import lunar  # noqa: E402


def L(y, m, d):
    x = lunar.solar_to_lunar(date(y, m, d))
    return (x.day, x.month, x.year, x.leap)


class TestLunar(unittest.TestCase):
    def test_mung_mot_tet(self):
        # Mùng 1 Tết Nguyên Đán các năm (lịch Việt Nam)
        tet = {
            2020: (1, 25), 2021: (2, 12), 2022: (2, 1), 2023: (1, 22),
            2024: (2, 10), 2025: (1, 29), 2026: (2, 17), 2027: (2, 6),
        }
        for y, (m, d) in tet.items():
            with self.subTest(year=y):
                self.assertEqual(L(y, m, d), (1, 1, y, False))
                # ngày liền trước là cuối tháng Chạp năm trước
                prev = lunar.solar_to_lunar(date(y, m, d).fromordinal(date(y, m, d).toordinal() - 1))
                self.assertEqual((prev.month, prev.year), (12, y - 1))

    def test_ngay_le_am_lich(self):
        self.assertEqual(L(2026, 9, 25), (15, 8, 2026, False))   # Trung thu 2026
        self.assertEqual(L(2026, 3, 3), (15, 1, 2026, False))    # Rằm tháng Giêng 2026
        self.assertEqual(L(2025, 9, 6), (15, 7, 2025, False))    # Vu lan 2025

    def test_thang_nhuan(self):
        self.assertEqual(L(2025, 7, 25), (1, 6, 2025, True))     # nhuận tháng 6 năm Ất Tỵ
        self.assertEqual(L(2025, 8, 22), (29, 6, 2025, True))    # hoặc ngày cuối tháng nhuận
        self.assertEqual(L(2025, 8, 23), (1, 7, 2025, False))
        self.assertEqual(L(2023, 3, 22), (1, 2, 2023, True))     # nhuận tháng 2 năm Quý Mão

    def test_dau_thap_ky(self):
        self.assertEqual(L(2000, 1, 1), (25, 11, 1999, False))

    def test_truoc_nam_2000(self):
        # Lỗi cũ: kinh độ Mặt Trời âm trước năm 2000 làm sai số tháng (5/12 bị tính thành 5/11)
        self.assertEqual(L(1990, 1, 1), (5, 12, 1989, False))
        self.assertEqual(L(1990, 1, 27), (1, 1, 1990, False))   # Tết Canh Ngọ

    def test_hom_nay_du_kien(self):
        # 27/11/2026: tháng 10 bắt đầu ngày 9/11 → 19/10 Bính Ngọ
        self.assertEqual(L(2026, 11, 27), (19, 10, 2026, False))
        self.assertEqual(L(2026, 11, 9), (1, 10, 2026, False))
        self.assertEqual(L(2026, 12, 9), (1, 11, 2026, False))


class TestCanChi(unittest.TestCase):
    def test_ngay(self):
        self.assertEqual(lunar.can_chi_day(date(2000, 1, 1)), "Mậu Ngọ")
        self.assertEqual(lunar.can_chi_day(date(2024, 2, 10)), "Giáp Thìn")

    def test_nam(self):
        self.assertEqual(lunar.can_chi_year(2026), "Bính Ngọ")
        self.assertEqual(lunar.can_chi_year(2027), "Đinh Mùi")
        self.assertEqual(lunar.can_chi_year(2024), "Giáp Thìn")
        self.assertEqual(lunar.can_chi_year(2000), "Canh Thìn")
        self.assertEqual(lunar.can_chi_year(1999), "Kỷ Mão")

    def test_thang(self):
        # Năm Giáp: tháng Giêng Bính Dần; năm Ất: Mậu Dần; năm Bính: Canh Dần
        self.assertEqual(lunar.can_chi_month(1, 2024), "Bính Dần")
        self.assertEqual(lunar.can_chi_month(1, 2025), "Mậu Dần")
        self.assertEqual(lunar.can_chi_month(1, 2026), "Canh Dần")
        # tháng 11 luôn là Tý, tháng 12 là Sửu, tháng 10 là Hợi
        self.assertTrue(lunar.can_chi_month(11, 2026).endswith("Tý"))
        self.assertTrue(lunar.can_chi_month(12, 2026).endswith("Sửu"))
        self.assertEqual(lunar.can_chi_month(10, 2026), "Kỷ Hợi")

    def test_chu_ky_60_ngay(self):
        base = date(2024, 2, 10)
        again = date.fromordinal(base.toordinal() + 60)
        self.assertEqual(lunar.can_chi_day(base), lunar.can_chi_day(again))


class TestTerms(unittest.TestCase):
    def test_tiet_khi(self):
        cases = {
            date(2026, 11, 7): "Lập đông", date(2026, 11, 22): "Tiểu tuyết",
            date(2026, 12, 7): "Đại tuyết", date(2026, 12, 22): "Đông chí",
            date(2027, 1, 5): "Tiểu hàn", date(2027, 2, 4): "Lập xuân",
        }
        for d, name in cases.items():
            with self.subTest(day=d):
                self.assertEqual(lunar.solar_term(d), (name, d))          # ngày bắt đầu tiết
                self.assertEqual(lunar.solar_term(d + (date(2000, 1, 3) - date(2000, 1, 1)))[0], name)

    def test_hom_nay(self):
        self.assertEqual(lunar.solar_term(date(2026, 11, 27)), ("Tiểu tuyết", date(2026, 11, 22)))


class TestEvents(unittest.TestCase):
    def test_giao_thua_va_tet(self):
        # 16/2/2026 là 30 tháng Chạp (hôm sau là mùng 1 Tết)
        info = lunar.day_info(date(2026, 2, 16))
        self.assertIn("Giao thừa", info.events)
        info = lunar.day_info(date(2026, 2, 17))
        self.assertIn("Tết Nguyên Đán", info.events)
        self.assertEqual(info.marker, "Mùng 1")

    def test_duong_lich(self):
        self.assertIn("Quốc khánh", lunar.day_info(date(2026, 9, 2)).events)

    def test_su_kien_rieng(self):
        custom = [
            {"name": "Sinh nhật A", "solar": "11-27"},
            {"name": "Giỗ B", "lunar": "10-19"},
            {"name": "hỏng", "solar": "abc"},
        ]
        ev = lunar.day_info(date(2026, 11, 27), custom).events
        self.assertIn("Sinh nhật A", ev)
        self.assertIn("Giỗ B", ev)
        self.assertNotIn("hỏng", ev)

    def test_ngay_thuong_khong_su_kien(self):
        self.assertEqual(lunar.day_info(date(2026, 11, 27)).events, [])


if __name__ == "__main__":
    unittest.main()
