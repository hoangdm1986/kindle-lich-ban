"""Vẽ lịch tháng (kiểu ứng dụng Lịch của macOS) từ một lịch iCloud công khai (.ics).

Ảnh màu 1600x1200 (tỉ lệ 4:3 của iPad mini) gồm: tháng hiện tại, mỗi ô ngày có số ngày, ngày âm
lịch (nhỏ), ngày lễ và các sự kiện lấy từ file .ics (kể cả sự kiện lặp lại).
"""
from __future__ import annotations

import calendar
import urllib.request
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

from PIL import Image, ImageDraw

import lunar
import render as R  # dùng chung font/hàm vẽ chữ với lịch ngày

MW, MH = 1600, 1200
VN = timezone(timedelta(hours=7))

BG = (255, 255, 255)
GRID = (222, 222, 226)
TEXT = (28, 28, 30)
GRAY = (142, 142, 147)
LIGHT_GRAY = (199, 199, 204)
RED = (235, 61, 52)
DEFAULT_COLOR = (0, 122, 255)

WD_MON = ["T2", "T3", "T4", "T5", "T6", "T7", "CN"]
WD_SUN = ["CN", "T2", "T3", "T4", "T5", "T6", "T7"]


# ----------------------------------------------------------------------------
# Tải và đọc lịch
# ----------------------------------------------------------------------------
def normalize_url(url: str) -> str:
    url = url.strip()
    if url.lower().startswith("webcal://"):
        url = "https://" + url[len("webcal://"):]
    return url


def fetch_ics(url: str, tries: int = 3, timeout: int = 30) -> str:
    """Tải file .ics (thử lại vài lần). Ném lỗi với thông báo KHÔNG chứa địa chỉ (địa chỉ là bí mật)."""
    import time

    last = "không rõ"
    for i in range(tries):
        try:
            req = urllib.request.Request(normalize_url(url), headers={"User-Agent": "lich-ban/1.0"})
            with urllib.request.urlopen(req, timeout=timeout) as resp:  # noqa: S310 - https do ta kiểm soát
                data = resp.read()
            text = data.decode("utf-8", errors="replace")
            if "BEGIN:VCALENDAR" not in text:
                raise ValueError("nội dung tải về không phải lịch .ics")
            return text
        except Exception as exc:  # noqa: BLE001
            last = type(exc).__name__ + (f" {getattr(exc, 'code', '')}" if hasattr(exc, "code") else "")
            if i < tries - 1:
                time.sleep(5 * (i + 1))
    raise RuntimeError(f"không tải được lịch ({last})")


def _hex_color(s: str | None):
    if not s:
        return None
    s = str(s).strip().lstrip("#")
    if len(s) >= 6:
        try:
            return tuple(int(s[i:i + 2], 16) for i in (0, 2, 4))
        except ValueError:
            return None
    return None


class Item:
    __slots__ = ("title", "all_day", "start", "color", "sort")

    def __init__(self, title: str, all_day: bool, start: datetime | None, color):
        self.title = title
        self.all_day = all_day
        self.start = start
        self.color = color
        self.sort = (0, "") if all_day else (1, start.strftime("%H%M") if start else "")


def _to_vn(v) -> datetime:
    if v.tzinfo is None:  # giờ "nổi": coi là giờ VN
        return v.replace(tzinfo=VN)
    return v.astimezone(VN)


def parse_events(ics_text: str, first: date, last: date) -> dict[date, list[Item]]:
    """Trả về {ngày: [sự kiện]} cho các ngày từ first đến last (gồm cả hai đầu), đã mở rộng sự kiện lặp."""
    import icalendar
    import recurring_ical_events

    cal = icalendar.Calendar.from_ical(ics_text)
    base_color = _hex_color(str(cal.get("X-APPLE-CALENDAR-COLOR", "") or "")) or DEFAULT_COLOR
    found = recurring_ical_events.of(cal).between(first, last + timedelta(days=1))

    out: dict[date, list[Item]] = {}
    for ev in found:
        if ev.get("STATUS") is not None and str(ev.get("STATUS")).upper() == "CANCELLED":
            continue
        title = str(ev.get("SUMMARY", "") or "").strip() or "(Không tiêu đề)"
        color = _hex_color(str(ev.get("COLOR", "") or "")) or base_color
        ds = ev.decoded("DTSTART")
        de = ev.decoded("DTEND") if ev.get("DTEND") is not None else None
        if not isinstance(ds, datetime):  # sự kiện cả ngày
            end_excl = de if isinstance(de, date) and not isinstance(de, datetime) else ds + timedelta(days=1)
            d = ds
            guard = 0
            while d < end_excl and guard < 400:
                if first <= d <= last:
                    out.setdefault(d, []).append(Item(title, True, None, color))
                d += timedelta(days=1)
                guard += 1
        else:
            st = _to_vn(ds)
            if first <= st.date() <= last:
                out.setdefault(st.date(), []).append(Item(title, False, st, color))
    for lst in out.values():
        lst.sort(key=lambda it: it.sort + (it.title,))
    return out


# ----------------------------------------------------------------------------
# Vẽ
# ----------------------------------------------------------------------------
def _tint(rgb, k=0.82):
    return tuple(int(c + (255 - c) * k) for c in rgb)


def _fit_text(weight: str, txt: str, max_w: float, size: int, min_size: int):
    """Như R.fit nhưng nếu ở cỡ nhỏ nhất vẫn dài quá thì cắt bớt và thêm dấu …"""
    txt = R.nfc(txt)
    ft = R.fit(weight, txt, max_w, size, min_size)
    if ft.getlength(txt) <= max_w:
        return ft, txt
    while len(txt) > 1 and ft.getlength(txt + "…") > max_w:
        txt = txt[:-1]
    return ft, txt.rstrip() + "…"


ROWS = 6


def window(target: date, week_start: str = "mon") -> tuple[date, date]:
    """Khoảng ngày hiển thị: từ đầu tuần có hôm nay, kéo dài ROWS tuần (hôm nay luôn ở hàng trên cùng)."""
    back = target.weekday() if week_start == "mon" else (target.weekday() + 1) % 7
    first = target - timedelta(days=back)
    return first, first + timedelta(days=7 * ROWS - 1)


def _weeks(target: date, week_start: str):
    first, _ = window(target, week_start)
    return [[first + timedelta(days=7 * r + c) for c in range(7)] for r in range(ROWS)]


def render_month(target: date, events: dict[date, list[Item]] | None, cfg: dict, now: datetime,
                 error: str | None = None) -> Image.Image:
    week_start = cfg.get("week_start", "mon")
    weeks = _weeks(target, week_start)
    last_day = weeks[-1][-1]
    img = Image.new("RGB", (MW, MH), BG)
    d = ImageDraw.Draw(img)
    f = R.font

    # Tiêu đề
    pad = 36
    title = f"Tháng {target.month}"
    R.put(d, (pad, 92), title, f("Bold", 72), TEXT)
    mw = f("Bold", 72).getlength(R.nfc(title))
    R.put(d, (pad + mw + 22, 92), str(target.year), f("Light", 72), RED)
    if (last_day.year, last_day.month) != (target.year, target.month):
        R.put(d, (pad + mw + 22 + f("Light", 72).getlength(str(target.year)) + 22, 92),
              f"→ T{last_day.month}/{last_day.year}", f("Regular", 34), GRAY)
    li = lunar.solar_to_lunar(target)
    R.put(d, (MW - pad, 52), f"Âm lịch: tháng {li.month_label} năm {lunar.can_chi_year(li.year)}",
          f("Regular", 26), GRAY, anchor="rs")
    stamp = f"Cập nhật {now.strftime('%H:%M %d/%m')}"
    R.put(d, (MW - pad, 92), error if error else stamp, f("Medium" if error else "Regular", 26),
          RED if error else LIGHT_GRAY, anchor="rs")

    # Hàng thứ
    top = 124
    head_h = 44
    names = WD_MON if week_start == "mon" else WD_SUN
    col_w = (MW - 2 * pad) / 7
    for i, nm in enumerate(names):
        weekend = nm in ("CN", "T7")
        R.put(d, (pad + col_w * i + col_w - 12, top + 32), nm, f("Medium", 26),
              RED if nm == "CN" else (GRAY if weekend else TEXT), anchor="rs")
    grid_top = top + head_h
    d.line([(pad, grid_top), (MW - pad, grid_top)], fill=GRID, width=2)

    bottom = MH - 28
    row_h = (bottom - grid_top) / len(weeks)
    for r, week in enumerate(weeks):
        y0 = grid_top + row_h * r
        if r:
            d.line([(pad, y0), (MW - pad, y0)], fill=GRID, width=2)
        for c, day in enumerate(week):
            x0 = pad + col_w * c
            if c:
                d.line([(x0, y0), (x0, y0 + row_h)], fill=GRID, width=2)
            in_month = day >= target  # ngày đã qua (trong tuần hiện tại) hiển thị mờ
            is_today = day == target
            if day.month % 2 != target.month % 2:  # tô nhẹ các tháng xen kẽ cho dễ phân biệt
                d.rectangle([x0 + 2, y0 + 2, x0 + col_w - 1, y0 + row_h - 1], fill=(246, 246, 249))
            info = lunar.day_info(day, cfg.get("custom_events"))
            lun = info.lunar

            # số ngày (góc phải trên)
            num = str(day.day)
            nf = f("Bold" if in_month else "Regular", 34)
            if day.day == 1:  # mùng 1 dương lịch: ghi thêm tên tháng nhỏ bên trái số ngày
                R.put(d, (x0 + col_w - 34 - nf.getlength(num) / 2 - 8, y0 + 42), f"thg {day.month}",
                      f("Bold", 22), TEXT if in_month else GRAY, anchor="rs")
            cx, cy = x0 + col_w - 34, y0 + 30
            if is_today:
                d.ellipse([cx - 25, cy - 25, cx + 25, cy + 25], fill=RED)
                R.put(d, (cx, cy + 12), num, nf, (255, 255, 255), anchor="ms")
            else:
                col = TEXT if in_month else LIGHT_GRAY
                if in_month and day.weekday() == 6:  # Chủ nhật
                    col = RED
                R.put(d, (cx, cy + 12), num, nf, col, anchor="ms")

            # âm lịch (góc trái trên): mùng 1 ghi cả tháng
            lt = f"{lun.day}/{lun.month_label}" if lun.day == 1 else str(lun.day)
            lcol = RED if lun.day in (1, 15) else (GRAY if in_month else LIGHT_GRAY)
            R.put(d, (x0 + 12, y0 + 40), lt, f("Medium" if lun.day in (1, 15) else "Regular", 22), lcol)

            # danh sách dòng: ngày lễ trước, rồi sự kiện từ lịch
            y = y0 + 62
            line_h = 30
            room = int((y0 + row_h - 6 - y) // line_h)
            lines: list = []
            if in_month:
                for ev in info.events:
                    lines.append(("holiday", ev))
            for it in (events or {}).get(day, []):
                lines.append(("item", it))
            show = lines
            extra = 0
            if len(lines) > room:
                keep = max(room - 1, 0)
                show, extra = lines[:keep], len(lines) - keep
            for kind, val in show:
                inner_w = col_w - 20
                if kind == "holiday":
                    ft, val = _fit_text("Medium", val, inner_w, 21, 17)
                    R.put(d, (x0 + 10, y + 22), val, ft, RED if in_month else LIGHT_GRAY)
                else:
                    it: Item = val
                    colr = it.color if in_month else _tint(it.color, 0.5)
                    if it.all_day:
                        d.rounded_rectangle([x0 + 8, y + 1, x0 + col_w - 8, y + line_h - 3], radius=5,
                                            fill=_tint(it.color, 0.78))
                        d.rectangle([x0 + 8, y + 1, x0 + 12, y + line_h - 3], fill=colr)
                        ft, tx = _fit_text("Medium", it.title, inner_w - 14, 21, 17)
                        R.put(d, (x0 + 18, y + 22), tx, ft, TEXT if in_month else GRAY)
                    else:
                        d.ellipse([x0 + 10, y + 9, x0 + 20, y + 19], fill=colr)
                        label = f"{it.start.strftime('%H:%M')} {it.title}"
                        ft, label = _fit_text("Regular", label, inner_w - 16, 21, 17)
                        R.put(d, (x0 + 26, y + 22), label, ft, TEXT if in_month else GRAY)
                y += line_h
            if extra:
                R.put(d, (x0 + 12, y + 22), f"+{extra} nữa", f("Medium", 19), GRAY)
    return img.convert("RGB")


# ----------------------------------------------------------------------------
# Xuất file
# ----------------------------------------------------------------------------
def write_month(out_dir: Path, img: Image.Image, now: datetime, ok: bool) -> None:
    import json

    out_dir.mkdir(parents=True, exist_ok=True)
    img.save(out_dir / "month.png", format="PNG", optimize=True)
    (out_dir / "meta.json").write_text(
        json.dumps({"generated_at": now.isoformat(timespec="seconds"), "ok": ok}) + "\n", encoding="utf-8")
    page = R.IPAD_HTML.replace("calendar_landscape.png", "month.png")
    (out_dir / "index.html").write_text(page, encoding="utf-8")
