#!/usr/bin/env python3
"""Vẽ ảnh lịch để bàn cho Kindle Oasis 2 (màn hình 300 ppi, ảnh xám 8-bit, không alpha).

Tạo ra trong thư mục --out:
  calendar_landscape.png   1680x1264 – ảnh nằm ngang, để xem thử / dùng nếu Kindle tự xoay
  calendar_rot90.png       1264x1680 – xoay 90° ngược chiều kim đồng hồ (khung hình gốc của Kindle)
  calendar_rot270.png      1264x1680 – xoay 90° cùng chiều kim đồng hồ
  date.txt                 ngày (YYYY-MM-DD, giờ VN) mà ảnh hiển thị – Kindle dùng để biết ảnh đã mới chưa
  meta.json, index.html    thông tin và trang xem trước
  ipad.html                trang toàn màn hình cho iPad/máy tính bảng (tự làm mới khi có ảnh mới)
"""
from __future__ import annotations

import argparse
import html
import json
import math
import sys
import unicodedata
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import lunar  # noqa: E402
import weather as wx  # noqa: E402

W, H = 1680, 1264
VN = timezone(timedelta(hours=7))

INK, DARK, MID, SOFT, PAPER = 0, 40, 105, 175, 255  # mức xám (0 = đen)
MARGIN = 72
SPLIT = 900  # vị trí đường kẻ dọc giữa hai cột

# ----------------------------------------------------------------------------
# Chữ
# ----------------------------------------------------------------------------
_fonts: dict[tuple[str, int], ImageFont.FreeTypeFont] = {}


def font(weight: str, size: int) -> ImageFont.FreeTypeFont:
    key = (weight, size)
    if key not in _fonts:
        _fonts[key] = ImageFont.truetype(str(HERE / "fonts" / f"FiraSans-{weight}.ttf"), size)
    return _fonts[key]


def nfc(s: str) -> str:
    return unicodedata.normalize("NFC", s)


def fit(weight: str, txt: str, max_w: float, size: int, min_size: int = 18) -> ImageFont.FreeTypeFont:
    """Chọn cỡ chữ lớn nhất (≤ size) để dòng chữ vừa chiều rộng max_w."""
    txt = nfc(txt)
    while size > min_size and font(weight, size).getlength(txt) > max_w:
        size -= 2
    return font(weight, size)


def put(d: ImageDraw.ImageDraw, xy, txt: str, f, fill=INK, anchor: str = "ls") -> None:
    d.text(xy, nfc(txt), font=f, fill=fill, anchor=anchor)


def put_spaced(d: ImageDraw.ImageDraw, x: float, y: float, txt: str, f, fill, spacing: float) -> None:
    for ch in nfc(txt):
        d.text((x, y), ch, font=f, fill=fill, anchor="ls")
        x += f.getlength(ch) + spacing


# ----------------------------------------------------------------------------
# Biểu tượng thời tiết (vẽ ở độ phân giải gấp 4 rồi thu nhỏ cho mịn cạnh)
# ----------------------------------------------------------------------------
SS = 4


def _cloud(d, k, ox, oy, v, grow=0.0):
    """Đám mây trong hộp 100x100 đơn vị; k = số điểm ảnh/đơn vị; (ox, oy) dịch chuyển."""
    for cx, cy, r in ((34, 58, 14), (52, 46, 20), (71, 57, 14)):
        x, y, rr = (cx + ox) * k, (cy + oy) * k, (r + grow) * k
        d.ellipse([x - rr, y - rr, x + rr, y + rr], fill=v)
    d.rounded_rectangle(
        [(20 + ox - grow) * k, (58 + oy - grow) * k, (85 + ox + grow) * k, (72 + oy + grow) * k],
        radius=(7 + grow) * k, fill=v,
    )


def _sun(d, k, cx, cy, r, ray_in, ray_out, w, v=255, skip=()):
    d.ellipse([(cx - r) * k, (cy - r) * k, (cx + r) * k, (cy + r) * k], fill=v)
    for i in range(8):
        if i in skip:
            continue
        a = i * math.pi / 4
        p1 = (cx + math.cos(a) * ray_in, cy + math.sin(a) * ray_in)
        p2 = (cx + math.cos(a) * ray_out, cy + math.sin(a) * ray_out)
        d.line([(p1[0] * k, p1[1] * k), (p2[0] * k, p2[1] * k)], fill=v, width=round(w * k))
        for px, py in (p1, p2):
            d.ellipse([(px - w / 2) * k, (py - w / 2) * k, (px + w / 2) * k, (py + w / 2) * k], fill=v)


def _line(d, k, p1, p2, w, v=255):
    d.line([(p1[0] * k, p1[1] * k), (p2[0] * k, p2[1] * k)], fill=v, width=round(w * k))
    for px, py in (p1, p2):
        d.ellipse([(px - w / 2) * k, (py - w / 2) * k, (px + w / 2) * k, (py + w / 2) * k], fill=v)


def icon_mask(kind: str, size: int) -> Image.Image:
    """Mặt nạ 'L' (255 = nét vẽ) kích thước size x size cho loại thời tiết `kind`."""
    big = Image.new("L", (size * SS, size * SS), 0)
    d = ImageDraw.Draw(big)
    k = size * SS / 100.0

    if kind == "clear":
        _sun(d, k, 50, 50, 21, 31, 45, 6.5)
    elif kind == "partly":
        _sun(d, k, 35, 36, 14, 22, 31, 5, skip=(0, 1, 2))  # chỉ vẽ tia ở phía trên-trái, không bị mây cắt
        _cloud(d, k, 8, 12, 0, grow=3.5)   # khe trắng giữa mặt trời và mây
        _cloud(d, k, 8, 12, 255)
    elif kind == "cloudy":
        _cloud(d, k, 16, -8, 255)          # mây phía sau
        _cloud(d, k, -2, 8, 0, grow=3.5)   # khe trắng
        _cloud(d, k, -2, 8, 255)           # mây phía trước
    elif kind == "fog":
        _cloud(d, k, 0, -12, 255)
        for y, (x0, x1) in ((70, (20, 80)), (82, (30, 90)), (94, (20, 70))):
            _line(d, k, (x0, y), (x1, y), 6)
    elif kind == "drizzle":
        _cloud(d, k, 0, -8, 255)
        for x in (34, 52, 70):
            _line(d, k, (x, 72), (x - 4, 82), 5)
    elif kind == "rain":
        _cloud(d, k, 0, -10, 255)
        for x in (30, 46, 62, 78):
            _line(d, k, (x, 68), (x - 6, 88), 5.5)
    elif kind == "shower":
        _cloud(d, k, 0, -10, 255)
        for x in (36, 54, 72):
            _line(d, k, (x, 68), (x - 8, 92), 7.5)
    elif kind == "thunder":
        _cloud(d, k, 0, -10, 255)
        bolt = [(56, 56), (38, 82), (51, 82), (44, 100), (70, 72), (56, 72), (64, 56)]
        d.polygon([(x * k, y * k) for x, y in bolt], fill=255)
    elif kind == "snow":
        _cloud(d, k, 0, -10, 255)
        for cx, cy in ((34, 82), (52, 90), (70, 82)):
            for i in range(3):
                a = i * math.pi / 3
                _line(d, k, (cx - math.cos(a) * 7, cy - math.sin(a) * 7),
                      (cx + math.cos(a) * 7, cy + math.sin(a) * 7), 3.6)
    else:  # không rõ -> mây
        _cloud(d, k, 0, 10, 255)
    return big.resize((size, size), Image.LANCZOS)


def paste_icon(img: Image.Image, kind: str, x: int, y: int, size: int, value: int = INK) -> None:
    mask = icon_mask(kind, size)
    img.paste(Image.new("L", mask.size, value), (x, y), mask)


# ----------------------------------------------------------------------------
# Bố cục
# ----------------------------------------------------------------------------
def render(info: lunar.DayInfo, forecast: list[wx.DayForecast] | None, city: str,
           updated: datetime) -> Image.Image:
    img = Image.new("L", (W, H), PAPER)
    d = ImageDraw.Draw(img)
    s = info.solar

    # ---- Cột trái: dương lịch ----------------------------------------------
    left_x0, left_x1 = MARGIN, SPLIT - MARGIN
    left_cx = (left_x0 + left_x1) // 2

    put(d, (left_x0, 156), f"Tháng {s.month}", font("Bold", 84))
    put(d, (left_x1, 156), str(s.year), font("Light", 84), fill=DARK, anchor="rs")
    d.line([(left_x0, 196), (left_x1, 196)], fill=INK, width=4)

    # Cụm "số ngày – thứ – sự kiện" được căn giữa theo chiều dọc trong khoảng trống của cột trái
    f_day = fit("Black", "88", left_x1 - left_x0, 640)  # cỡ chữ cố định theo số 2 chữ số rộng nhất
    f_wd = fit("Bold", info.weekday, left_x1 - left_x0, 150)
    digit_h = -f_day.getbbox("0123456789", anchor="ls")[1]
    wd_h = round(f_wd.size * 0.70)
    events = info.events[:2]
    extra = (26 + 62 * len(events)) if events else 0
    if info.marker:
        extra += 36 + 64
    stack = digit_h + 72 + wd_h + extra
    area_top, area_bot = 214, H - 140
    y_day = area_top + (area_bot - area_top - stack) / 2 + digit_h
    put(d, (left_cx, y_day), str(s.day), f_day, anchor="ms")
    y_wd = y_day + 72 + wd_h
    put(d, (left_cx, y_wd), info.weekday, f_wd, anchor="ms")

    y = y_wd + 26 + 40
    for ev in events:
        put(d, (left_cx, y), ev, fit("Medium", ev, left_x1 - left_x0, 52), fill=DARK, anchor="ms")
        y += 62
    if info.marker:
        y += 6 if events else 0
        f_pill = font("Bold", 44)
        tw = f_pill.getlength(nfc(info.marker.upper()))
        px0, px1 = left_cx - tw / 2 - 34, left_cx + tw / 2 + 34
        d.rounded_rectangle([px0, y - 34, px1, y + 30], radius=32, fill=INK)
        put(d, (left_cx, y + 12), info.marker.upper(), f_pill, fill=PAPER, anchor="ms")

    put(d, (left_x0, H - MARGIN + 4),
        f"Cập nhật {updated:%H:%M} · {updated:%d/%m/%Y}", font("Regular", 26), fill=MID)

    # ---- Đường kẻ dọc -----------------------------------------------------------
    d.line([(SPLIT, MARGIN), (SPLIT, H - MARGIN)], fill=SOFT, width=3)

    # ---- Cột phải: âm lịch ----------------------------------------------------------
    rx0, rx1 = SPLIT + 60, W - MARGIN
    put_spaced(d, rx0, 112, "ÂM LỊCH", font("Bold", 30), MID, 6)

    lun = info.lunar
    f_lday = font("Black", 230)
    put(d, (rx0, 330), str(lun.day), f_lday)
    lx = rx0 + f_lday.getlength(str(lun.day)) + 40
    tw = rx1 - lx
    put(d, (lx, 262), f"tháng {lun.month_label}", fit("Bold", f"tháng {lun.month_label}", tw, 62))
    term_txt = f"tiết {info.term}"
    put(d, (lx, 326), term_txt, fit("Medium", term_txt, tw, 50), fill=DARK)

    rows = (("Ngày", info.day_can_chi), ("Tháng", info.month_can_chi), ("Năm", info.year_can_chi))
    y = 428
    for label, value in rows:
        put(d, (rx0, y), label, font("Regular", 36), fill=MID)
        put(d, (rx0 + 150, y), value, fit("Bold", value, rx1 - rx0 - 150, 52))
        y += 66

    d.line([(rx0, 632), (rx1, 632)], fill=SOFT, width=3)

    # ---- Cột phải: thời tiết -------------------------------------------------------
    put_spaced(d, rx0, 690, f"{city.upper()} · HÔM NAY", font("Bold", 30), MID, 5)

    if not forecast:
        put(d, (rx0, 820), "Chưa có dự báo thời tiết", font("Medium", 44), fill=MID)
    else:
        today = next((f for f in forecast if f.day == s), forecast[0])
        nxt = [f for f in forecast if f.day > s][:3]

        paste_icon(img, today.icon, rx0 - 8, 712, 190)
        tx = rx0 + 206
        t_txt = f"{today.tmin}–{today.tmax}"
        f_t = fit("Black", t_txt, rx1 - tx - 90, 104)
        put(d, (tx, 812), t_txt, f_t)
        # "°C" nhỏ hơn, ngang đỉnh chữ số (tránh khoảng hở khó coi giữa ° và C)
        f_u = font("Bold", 52)
        put(d, (tx + f_t.getlength(t_txt) + 8, 812 - round(f_t.size * 0.69) + round(52 * 0.69)), "°C", f_u)
        put(d, (tx, 868), today.text, fit("Medium", today.text, rx1 - tx, 50), fill=DARK)
        if today.rain_prob is not None:
            put(d, (tx, 916), f"Khả năng mưa {today.rain_prob}%", fit("Regular", f"Khả năng mưa {today.rain_prob}%", rx1 - tx, 38), fill=MID)

        d.line([(rx0, 952), (rx1, 952)], fill=SOFT, width=3)

        col_w = (rx1 - rx0) / 3
        for i, f in enumerate(nxt):
            cx = rx0 + col_w * (i + 0.5)
            label = f"{lunar.WEEKDAYS_SHORT[f.day.weekday()]} {f.day:%d/%m}"
            put(d, (cx, 1004), label, font("Bold", 36), anchor="ms")
            paste_icon(img, f.icon, round(cx - 52), 1018, 104)
            put(d, (cx, 1160), f"{f.tmin}–{f.tmax}°", font("Bold", 42), anchor="ms")
            if f.rain_prob is not None:
                put(d, (cx, 1198), f"Mưa {f.rain_prob}%", font("Regular", 30), fill=MID, anchor="ms")
    return img


# ----------------------------------------------------------------------------
# Xuất file
# ----------------------------------------------------------------------------
def save_png(img: Image.Image, path: Path) -> None:
    assert img.mode == "L"
    img.save(path, format="PNG", optimize=True)


INDEX_HTML = """<!doctype html>
<html lang="vi"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="robots" content="noindex,nofollow">
<title>Lịch để bàn Kindle</title>
<style>body{{font:16px/1.5 system-ui,sans-serif;margin:24px;background:#fafafa;color:#111}}
img{{max-width:100%;height:auto;border:1px solid #bbb}}code{{background:#eee;padding:1px 5px}}</style></head>
<body><h1>Lịch để bàn Kindle</h1>
<p>Ngày hiển thị: <b>{day}</b> · tạo lúc {stamp} (giờ VN)</p>
<p><img src="calendar_landscape.png" alt="Lịch ngày {day}"></p>
<p>Ảnh cho Kindle: <a href="calendar_rot90.png"><code>calendar_rot90.png</code></a> ·
<a href="calendar_rot270.png"><code>calendar_rot270.png</code></a> ·
<a href="calendar_landscape.png"><code>calendar_landscape.png</code></a></p>
<p>Trang toàn màn hình cho iPad: <a href="ipad.html"><code>ipad.html</code></a></p>
</body></html>
"""

# Trang toàn màn hình cho iPad mini đời đầu (Safari iOS 9): chỉ dùng cú pháp ES5 và CSS cũ
# (không dùng let/const/mũi tên/fetch/object-fit). Cứ 10 phút hỏi meta.json (rất nhỏ) và chỉ
# tải lại ảnh khi máy chủ có ảnh mới. Thêm ?poll=5 vào địa chỉ để thử với chu kỳ 5 giây.
IPAD_HTML = """<!doctype html>
<html lang="vi"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1,maximum-scale=1,user-scalable=no">
<meta name="apple-mobile-web-app-capable" content="yes">
<meta name="apple-mobile-web-app-status-bar-style" content="black">
<meta name="apple-mobile-web-app-title" content="Lịch">
<meta name="robots" content="noindex,nofollow">
<title>Lịch để bàn</title>
<style>
html,body{margin:0;padding:0;height:100%;background:#fff;overflow:hidden}
#cal{position:absolute;top:0;left:0;right:0;bottom:0;background:#fff center center no-repeat;background-size:contain}
</style></head>
<body><div id="cal"></div>
<script>
(function () {
  var el = document.getElementById("cal");
  var shown = "";
  var m = /[?&]poll=(\\d+)/.exec(location.search);
  var every = (m ? parseInt(m[1], 10) : 600) * 1000;

  function show(stamp) {
    shown = stamp;
    el.style.backgroundImage = "url(calendar_landscape.png?v=" + encodeURIComponent(stamp) + ")";
  }

  function poll() {
    var xhr = new XMLHttpRequest();
    xhr.open("GET", "meta.json?t=" + new Date().getTime(), true);
    xhr.onreadystatechange = function () {
      if (xhr.readyState !== 4 || xhr.status !== 200) { return; }
      try {
        var stamp = JSON.parse(xhr.responseText).generated_at;
        if (stamp && stamp !== shown) { show(stamp); }
      } catch (e) { /* giữ nguyên ảnh đang hiển thị */ }
    };
    xhr.send(null);
  }

  poll();
  setInterval(poll, every);
  document.addEventListener("visibilitychange", function () { if (!document.hidden) { poll(); } });
})();
</script>
</body></html>
"""


def previous_forecast(cfg: dict, today: date):
    """Dự báo đã lưu từ lần chạy trước (file weather.json trên GitHub Pages), hoặc None nếu không có."""
    import os

    url = cfg.get("weather_cache_url")
    if not url:
        repo = os.environ.get("GITHUB_REPOSITORY", "")
        if "/" not in repo:
            return None
        owner, name = repo.split("/", 1)
        url = f"https://{owner.lower()}.github.io/{name}/weather.json"
    try:
        return wx.load_previous(url, today)
    except Exception as exc:  # noqa: BLE001
        print(f"::warning::Không có dự báo đã lưu để dùng tạm: {exc}")
        return None


def write_outputs(out: Path, img: Image.Image, info: lunar.DayInfo, updated: datetime, weather_ok: bool,
                  forecast=None, flip: bool = False) -> None:
    out.mkdir(parents=True, exist_ok=True)
    save_png(img, out / "calendar_landscape.png")
    # flip: xoay thêm 180° cho ảnh Kindle (hai file rot90/rot270 đổi chỗ cho nhau); trang iPad không bị ảnh hưởng
    a, b = (270, 90) if flip else (90, 270)
    save_png(img.rotate(a, expand=True), out / "calendar_rot90.png")
    save_png(img.rotate(b, expand=True), out / "calendar_rot270.png")
    if forecast:
        (out / "weather.json").write_text(json.dumps(wx.to_json(forecast), ensure_ascii=False) + "\n",
                                          encoding="utf-8")
    day = info.solar.isoformat()
    (out / "date.txt").write_text(day + "\n", encoding="utf-8")
    lun = info.lunar
    meta = {
        "date": day,
        "generated_at": updated.isoformat(timespec="seconds"),
        "lunar": f"{lun.day}/{lun.month_label} {info.year_can_chi}",
        "day_can_chi": info.day_can_chi,
        "weather_ok": weather_ok,
    }
    (out / "meta.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    (out / "index.html").write_text(
        INDEX_HTML.format(day=html.escape(day), stamp=html.escape(updated.strftime("%H:%M %d/%m/%Y"))),
        encoding="utf-8",
    )
    (out / "ipad.html").write_text(IPAD_HTML, encoding="utf-8")
    (out / ".nojekyll").write_text("", encoding="utf-8")


def build_month_page(out: Path, target: date, cfg: dict, now: datetime, ics_file: str | None) -> None:
    """Lịch tháng cho iPad lấy từ lịch iCloud công khai. Chỉ chạy khi có ICS_URL (hoặc --ics-file) và
    PAGE_TOKEN (cả hai đặt trong GitHub Secrets). Trang nằm ở thư mục tên PAGE_TOKEN để khó đoán địa chỉ.
    Lỗi ở đây không bao giờ làm hỏng phần lịch ngày cho Kindle."""
    import os

    url = (os.environ.get("ICS_URL") or cfg.get("ics_url") or "").strip()
    token = (os.environ.get("PAGE_TOKEN") or cfg.get("month_path") or "lich-thang").strip()
    if not (url or ics_file):
        return
    if not token.replace("-", "").replace("_", "").isalnum():
        print("::warning::month_path/PAGE_TOKEN chỉ được gồm chữ, số, - và _: bỏ qua lịch tháng iPad")
        return
    try:
        import month

        first, last = month.window(target, cfg.get("week_start", "mon"))
        error = None
        events = None
        try:
            text = Path(ics_file).read_text(encoding="utf-8") if ics_file else month.fetch_ics(url)
            events = month.parse_events(text, first, last)
        except Exception as exc:  # noqa: BLE001
            error = f"Lỗi lịch: {str(exc)[:60]}"
            print(f"::warning::Lịch tháng iPad: {str(exc)[:120]}")  # không in địa chỉ lịch
        img = month.render_month(target, events, cfg, now, error)
        month.write_month(out / token, img, now, error is None)
        print(f"Đã vẽ lịch tháng iPad ({sum(len(v) for v in (events or {}).values())} sự kiện)")
    except Exception as exc:  # noqa: BLE001
        print(f"::warning::Không vẽ được lịch tháng iPad: {type(exc).__name__}")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", default="site", help="thư mục xuất (mặc định: site)")
    ap.add_argument("--config", default=str(HERE.parent / "config.json"))
    ap.add_argument("--date", help="ép ngày hiển thị (YYYY-MM-DD), mặc định là hôm nay theo giờ VN")
    ap.add_argument("--now", help="ép thời điểm 'cập nhật' (ISO 8601, giờ VN) – dùng khi thử")
    ap.add_argument("--weather-json", help="đọc dự báo từ file JSON kiểu Open-Meteo thay vì gọi mạng (để thử)")
    ap.add_argument("--no-weather", action="store_true", help="không lấy thời tiết")
    ap.add_argument("--ics-file", help="đọc lịch tháng từ file .ics trên đĩa (để thử) thay vì tải từ ICS_URL")
    args = ap.parse_args(argv)

    cfg = json.loads(Path(args.config).read_text(encoding="utf-8"))
    now = datetime.fromisoformat(args.now).replace(tzinfo=VN) if args.now else datetime.now(VN)
    target = date.fromisoformat(args.date) if args.date else now.date()

    forecast = None
    stale = False
    if not args.no_weather:
        try:
            if args.weather_json:
                forecast = wx.parse_forecast(json.loads(Path(args.weather_json).read_text(encoding="utf-8")))
            else:
                forecast = wx.fetch_forecast(cfg["latitude"], cfg["longitude"], cfg.get("timezone", "Asia/Bangkok"),
                                             int(cfg.get("forecast_days", 4)))
        except Exception as exc:  # noqa: BLE001 – lịch vẫn phải ra dù thiếu thời tiết
            print(f"::warning::Không lấy được thời tiết: {exc}")
            forecast = previous_forecast(cfg, target)
            stale = forecast is not None

    info = lunar.day_info(target, cfg.get("custom_events"))
    img = render(info, forecast, cfg.get("city", "Hà Nội"), now)
    write_outputs(Path(args.out), img, info, now, forecast is not None, forecast=forecast,
                  flip=bool(cfg.get("kindle_flip", False)))
    if stale:
        print("::warning::Đang dùng dự báo thời tiết đã lưu từ lần chạy trước")

    build_month_page(Path(args.out), target, cfg, now, args.ics_file)

    lun = info.lunar
    print(f"{info.weekday} {target:%d/%m/%Y} = {lun.day}/{lun.month_label}/{lun.year} âm lịch; "
          f"ngày {info.day_can_chi}, tháng {info.month_can_chi}, năm {info.year_can_chi}; "
          f"thời tiết: {'có' if forecast else 'KHÔNG có'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
