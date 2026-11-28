"""Âm lịch Việt Nam (múi giờ UTC+7), can chi và ngày lễ.

Tính theo thuật toán thiên văn của Hồ Ngọc Đức (dựa trên Jean Meeus, "Astronomical
Algorithms"): xác định ngày sóc (trăng mới) và kinh độ Mặt Trời theo múi giờ UTC+7,
là quy ước của lịch Việt Nam (khác lịch Trung Quốc UTC+8 ở một số năm).

Chỉ dùng thư viện chuẩn của Python.
"""
from __future__ import annotations

import math
from dataclasses import dataclass
from datetime import date, timedelta

TZ = 7.0  # múi giờ Việt Nam

CAN = ["Giáp", "Ất", "Bính", "Đinh", "Mậu", "Kỷ", "Canh", "Tân", "Nhâm", "Quý"]
CHI = ["Tý", "Sửu", "Dần", "Mão", "Thìn", "Tỵ", "Ngọ", "Mùi", "Thân", "Dậu", "Tuất", "Hợi"]

WEEKDAYS = ["Thứ Hai", "Thứ Ba", "Thứ Tư", "Thứ Năm", "Thứ Sáu", "Thứ Bảy", "Chủ Nhật"]
WEEKDAYS_SHORT = ["T2", "T3", "T4", "T5", "T6", "T7", "CN"]

LUNAR_MONTH_NAMES = {
    1: "Giêng", 2: "Hai", 3: "Ba", 4: "Tư", 5: "Năm", 6: "Sáu",
    7: "Bảy", 8: "Tám", 9: "Chín", 10: "Mười", 11: "Một", 12: "Chạp",
}


# ----------------------------------------------------------------------------
# Thiên văn
# ----------------------------------------------------------------------------
def jd_from_date(d: date) -> int:
    """Số ngày Julius (JDN) của ngày dương lịch Gregorian."""
    a = (14 - d.month) // 12
    y = d.year + 4800 - a
    m = d.month + 12 * a - 3
    return d.day + (153 * m + 2) // 5 + 365 * y + y // 4 - y // 100 + y // 400 - 32045


def _new_moon(k: int) -> float:
    """JD (UT) của lần trăng mới thứ k kể từ 1/1/1900."""
    t = k / 1236.85
    t2 = t * t
    t3 = t2 * t
    dr = math.pi / 180
    jd1 = 2415020.75933 + 29.53058868 * k + 0.0001178 * t2 - 0.000000155 * t3
    jd1 += 0.00033 * math.sin((166.56 + 132.87 * t - 0.009173 * t2) * dr)
    m = 359.2242 + 29.10535608 * k - 0.0000333 * t2 - 0.00000347 * t3
    mpr = 306.0253 + 385.81691806 * k + 0.0107306 * t2 + 0.00001236 * t3
    f = 21.2964 + 390.67050646 * k - 0.0016528 * t2 - 0.00000239 * t3
    s = math.sin
    c1 = (0.1734 - 0.000393 * t) * s(m * dr) + 0.0021 * s(2 * dr * m)
    c1 = c1 - 0.4068 * s(mpr * dr) + 0.0161 * s(dr * 2 * mpr)
    c1 = c1 - 0.0004 * s(dr * 3 * mpr)
    c1 = c1 + 0.0104 * s(dr * 2 * f) - 0.0051 * s(dr * (m + mpr))
    c1 = c1 - 0.0074 * s(dr * (m - mpr)) + 0.0004 * s(dr * (2 * f + m))
    c1 = c1 - 0.0004 * s(dr * (2 * f - m)) - 0.0006 * s(dr * (2 * f + mpr))
    c1 = c1 + 0.0010 * s(dr * (2 * f - mpr)) + 0.0005 * s(dr * (2 * mpr + m))
    if t < -11:
        deltat = 0.001 + 0.000839 * t + 0.0002261 * t2 - 0.00000845 * t3 - 0.000000081 * t * t3
    else:
        deltat = -0.000278 + 0.000265 * t + 0.000262 * t2
    return jd1 + c1 - deltat


def _sun_longitude(jdn: float) -> float:
    """Kinh độ Mặt Trời (radian, 0..2π) tại JD."""
    t = (jdn - 2451545.0) / 36525
    t2 = t * t
    dr = math.pi / 180
    m = 357.52910 + 35999.05030 * t - 0.0001559 * t2 - 0.00000048 * t * t2
    l0 = 280.46645 + 36000.76983 * t + 0.0003032 * t2
    dl = (1.914600 - 0.004817 * t - 0.000014 * t2) * math.sin(dr * m)
    dl += (0.019993 - 0.000101 * t) * math.sin(dr * 2 * m) + 0.000290 * math.sin(dr * 3 * m)
    l = (l0 + dl) * dr
    # floor (không phải int) để kết quả luôn nằm trong [0, 2π) kể cả khi l âm (trước năm 2000)
    return l - math.pi * 2 * math.floor(l / (math.pi * 2))


def _sun_sector(day_number: int, tz: float) -> int:
    """Cung 30° (0..11) của Mặt Trời vào lúc nửa đêm đầu ngày (theo múi giờ tz)."""
    return int(_sun_longitude(day_number - 0.5 - tz / 24.0) / math.pi * 6)


def _new_moon_day(k: int, tz: float) -> int:
    return int(_new_moon(k) + 0.5 + tz / 24.0)


def _lunar_month11(year: int, tz: float) -> int:
    """JDN ngày mùng 1 tháng 11 âm lịch (tháng chứa Đông chí) trước hoặc trong năm dương `year`."""
    off = jd_from_date(date(year, 12, 31)) - 2415021
    k = int(off / 29.530588853) + 1
    nm = _new_moon_day(k, tz)
    # Lùi dần cho tới ngày sóc mà lúc đó Mặt Trời chưa qua Đông chí (cung < 9):
    # tháng bắt đầu từ ngày sóc đó là tháng chứa Đông chí.
    while _sun_sector(nm, tz) >= 9:
        k -= 1
        nm = _new_moon_day(k, tz)
    return nm


def _leap_month_offset(a11: int, tz: float) -> int:
    """Vị trí tháng nhuận kể từ tháng 11 (a11) trong năm có 13 tháng."""
    k = int((a11 - 2415021.076998695) / 29.530588853 + 0.5)
    i = 1
    arc = _sun_sector(_new_moon_day(k + i, tz), tz)
    while True:
        last = arc
        i += 1
        arc = _sun_sector(_new_moon_day(k + i, tz), tz)
        if not (arc != last and i < 14):
            break
    return i - 1


# ----------------------------------------------------------------------------
# Chuyển đổi
# ----------------------------------------------------------------------------
@dataclass(frozen=True)
class LunarDate:
    day: int
    month: int
    year: int
    leap: bool

    @property
    def month_label(self) -> str:
        return f"{self.month}{' nhuận' if self.leap else ''}"


def solar_to_lunar(d: date, tz: float = TZ) -> LunarDate:
    day_number = jd_from_date(d)
    k = int((day_number - 2415021.076998695) / 29.530588853)
    # Ngày mùng 1 của tháng chứa ngày này = ngày sóc muộn nhất không quá ngày đó.
    # Xét vài chỉ số quanh k vì k chỉ là ước lượng theo tháng trung bình.
    month_start = max(
        s for s in (_new_moon_day(i, tz) for i in range(k - 1, k + 3)) if s <= day_number
    )
    a11 = _lunar_month11(d.year, tz)
    b11 = a11
    if a11 >= month_start:
        lunar_year = d.year
        a11 = _lunar_month11(d.year - 1, tz)
    else:
        lunar_year = d.year + 1
        b11 = _lunar_month11(d.year + 1, tz)
    lunar_day = day_number - month_start + 1
    diff = int((month_start - a11) / 29)
    leap = False
    lunar_month = diff + 11
    if b11 - a11 > 365:
        leap_diff = _leap_month_offset(a11, tz)
        if diff >= leap_diff:
            lunar_month = diff + 10
            if diff == leap_diff:
                leap = True
    if lunar_month > 12:
        lunar_month -= 12
    if lunar_month >= 11 and diff < 4:
        lunar_year -= 1
    return LunarDate(lunar_day, lunar_month, lunar_year, leap)


# ----------------------------------------------------------------------------
# Can chi
# ----------------------------------------------------------------------------
def can_chi_day(d: date) -> str:
    jd = jd_from_date(d)
    return f"{CAN[(jd + 9) % 10]} {CHI[(jd + 1) % 12]}"


def can_chi_year(lunar_year: int) -> str:
    return f"{CAN[(lunar_year + 6) % 10]} {CHI[(lunar_year + 8) % 12]}"


def can_chi_month(lunar_month: int, lunar_year: int) -> str:
    """Can chi của tháng âm lịch (tháng nhuận lấy theo tháng chính đứng trước)."""
    year_can = (lunar_year + 6) % 10
    can = (year_can * 2 + lunar_month + 1) % 10
    chi = (lunar_month + 1) % 12
    return f"{CAN[can]} {CHI[chi]}"


# ----------------------------------------------------------------------------
# 24 tiết khí
# ----------------------------------------------------------------------------
# Thứ tự theo kinh độ Mặt Trời: 0°, 15°, 30°, ...
TERMS = [
    "Xuân phân", "Thanh minh", "Cốc vũ", "Lập hạ", "Tiểu mãn", "Mang chủng",
    "Hạ chí", "Tiểu thử", "Đại thử", "Lập thu", "Xử thử", "Bạch lộ",
    "Thu phân", "Hàn lộ", "Sương giáng", "Lập đông", "Tiểu tuyết", "Đại tuyết",
    "Đông chí", "Tiểu hàn", "Đại hàn", "Lập xuân", "Vũ thủy", "Kinh trập",
]


def _term_index(d: date, tz: float = TZ) -> int:
    """Tiết khí có hiệu lực vào cuối ngày d (giờ địa phương) = kinh độ Mặt Trời // 15°."""
    jd = jd_from_date(d) + 1  # nửa đêm bắt đầu ngày kế tiếp
    return int(_sun_longitude(jd - 0.5 - tz / 24.0) / (math.pi / 12)) % 24


def solar_term(d: date, tz: float = TZ) -> tuple[str, date]:
    """(tên tiết khí đang có hiệu lực, ngày bắt đầu tiết khí đó)."""
    idx = _term_index(d, tz)
    start = d
    while _term_index(start - timedelta(days=1), tz) == idx:
        start -= timedelta(days=1)
    return TERMS[idx], start


# ----------------------------------------------------------------------------
# Ngày lễ / sự kiện
# ----------------------------------------------------------------------------
SOLAR_EVENTS = {
    (1, 1): "Tết Dương lịch",
    (2, 3): "Thành lập Đảng CSVN",
    (2, 14): "Valentine",
    (3, 8): "Quốc tế Phụ nữ",
    (4, 30): "Giải phóng miền Nam",
    (5, 1): "Quốc tế Lao động",
    (6, 1): "Quốc tế Thiếu nhi",
    (7, 27): "Thương binh liệt sĩ",
    (9, 2): "Quốc khánh",
    (10, 10): "Giải phóng Thủ đô",
    (10, 20): "Phụ nữ Việt Nam",
    (11, 20): "Nhà giáo Việt Nam",
    (12, 22): "Quân đội nhân dân VN",
    (12, 25): "Giáng sinh",
}

LUNAR_EVENTS = {
    (1, 1): "Tết Nguyên Đán",
    (1, 2): "Mùng 2 Tết",
    (1, 3): "Mùng 3 Tết",
    (1, 15): "Tết Nguyên tiêu",
    (3, 3): "Tết Hàn thực",
    (3, 10): "Giỗ Tổ Hùng Vương",
    (4, 15): "Lễ Phật đản",
    (5, 5): "Tết Đoan ngọ",
    (7, 15): "Lễ Vu lan",
    (8, 15): "Tết Trung thu",
    (9, 9): "Tết Trùng cửu",
    (10, 15): "Tết Hạ nguyên",
    (12, 23): "Ông Công Ông Táo",
}


def events_for(d: date, lunar: LunarDate, custom: list[dict] | None = None) -> list[str]:
    """Danh sách tên ngày lễ / sự kiện của ngày d (tối đa vài mục, theo thứ tự ưu tiên)."""
    out: list[str] = []
    if not lunar.leap:
        name = LUNAR_EVENTS.get((lunar.month, lunar.day))
        if name:
            out.append(name)
        if lunar.month == 12 and solar_to_lunar(d + timedelta(days=1)).day == 1:
            out.append("Giao thừa")
    name = SOLAR_EVENTS.get((d.month, d.day))
    if name:
        out.append(name)
    for ev in custom or []:
        try:
            if "solar" in ev:
                mm, dd = (int(x) for x in ev["solar"].split("-"))
                if (mm, dd) == (d.month, d.day):
                    out.append(str(ev["name"]))
            elif "lunar" in ev:
                mm, dd = (int(x) for x in ev["lunar"].split("-"))
                if (mm, dd) == (lunar.month, lunar.day) and not lunar.leap:
                    out.append(str(ev["name"]))
        except (ValueError, KeyError, AttributeError):
            continue  # bỏ qua mục cấu hình sai
    return out


@dataclass(frozen=True)
class DayInfo:
    solar: date
    weekday: str
    lunar: LunarDate
    day_can_chi: str
    month_can_chi: str
    year_can_chi: str
    events: list[str]
    marker: str  # "Mùng 1", "Rằm" hoặc ""
    term: str  # tiết khí đang có hiệu lực
    term_start: date


def day_info(d: date, custom_events: list[dict] | None = None) -> DayInfo:
    lunar = solar_to_lunar(d)
    marker = ""
    if lunar.day == 1:
        marker = "Mùng 1"
    elif lunar.day == 15:
        marker = "Rằm"
    term, term_start = solar_term(d)
    return DayInfo(
        solar=d,
        weekday=WEEKDAYS[d.weekday()],
        lunar=lunar,
        day_can_chi=can_chi_day(d),
        month_can_chi=can_chi_month(lunar.month, lunar.year),
        year_can_chi=can_chi_year(lunar.year),
        events=events_for(d, lunar, custom_events),
        marker=marker,
        term=term,
        term_start=term_start,
    )
