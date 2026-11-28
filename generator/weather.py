"""Dự báo thời tiết từ Open-Meteo (miễn phí cho mục đích phi thương mại, không cần khóa API)."""
from __future__ import annotations

import json
import time
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass
from datetime import date

API = "https://api.open-meteo.com/v1/forecast"

# Mã thời tiết WMO -> (mô tả tiếng Việt, loại biểu tượng)
WMO = {
    0: ("Trời quang", "clear"),
    1: ("Ít mây", "partly"),
    2: ("Có mây", "partly"),
    3: ("Nhiều mây", "cloudy"),
    45: ("Sương mù", "fog"),
    48: ("Sương mù", "fog"),
    51: ("Mưa phùn nhẹ", "drizzle"),
    53: ("Mưa phùn", "drizzle"),
    55: ("Mưa phùn dày", "drizzle"),
    56: ("Mưa phùn lạnh", "drizzle"),
    57: ("Mưa phùn lạnh", "drizzle"),
    61: ("Mưa nhỏ", "rain"),
    63: ("Mưa vừa", "rain"),
    65: ("Mưa to", "rain"),
    66: ("Mưa lạnh", "rain"),
    67: ("Mưa lạnh", "rain"),
    71: ("Tuyết nhẹ", "snow"),
    73: ("Tuyết", "snow"),
    75: ("Tuyết dày", "snow"),
    77: ("Hạt tuyết", "snow"),
    80: ("Mưa rào nhẹ", "shower"),
    81: ("Mưa rào", "shower"),
    82: ("Mưa rào lớn", "shower"),
    85: ("Mưa tuyết", "snow"),
    86: ("Mưa tuyết lớn", "snow"),
    95: ("Dông", "thunder"),
    96: ("Dông, mưa đá", "thunder"),
    97: ("Dông lớn", "thunder"),
    99: ("Dông, mưa đá", "thunder"),
}


@dataclass(frozen=True)
class DayForecast:
    day: date
    code: int
    tmax: int
    tmin: int
    rain_prob: int | None  # phần trăm, None nếu không có

    @property
    def text(self) -> str:
        return WMO.get(self.code, ("Không rõ", "cloudy"))[0]

    @property
    def icon(self) -> str:
        return WMO.get(self.code, ("Không rõ", "cloudy"))[1]


def build_url(lat: float, lon: float, tz: str, days: int) -> str:
    q = {
        "latitude": f"{lat:.4f}",
        "longitude": f"{lon:.4f}",
        "daily": "weather_code,temperature_2m_max,temperature_2m_min,precipitation_probability_max",
        "timezone": tz,
        "forecast_days": str(days),
    }
    return f"{API}?{urllib.parse.urlencode(q)}"


def parse_forecast(payload: dict) -> list[DayForecast]:
    """Đọc JSON trả về của Open-Meteo (khóa `daily`). Bỏ qua các ngày thiếu số liệu."""
    daily = payload["daily"]
    times = daily["time"]
    codes = daily["weather_code"]
    tmax = daily["temperature_2m_max"]
    tmin = daily["temperature_2m_min"]
    rain = daily.get("precipitation_probability_max") or [None] * len(times)
    out: list[DayForecast] = []
    for i, t in enumerate(times):
        if codes[i] is None or tmax[i] is None or tmin[i] is None:
            continue
        out.append(
            DayForecast(
                day=date.fromisoformat(t),
                code=int(codes[i]),
                tmax=round(tmax[i]),
                tmin=round(tmin[i]),
                rain_prob=None if rain[i] is None else int(round(rain[i])),
            )
        )
    if not out:
        raise ValueError("Open-Meteo không trả về ngày nào có đủ số liệu")
    return out


def fetch_forecast(lat: float, lon: float, tz: str = "Asia/Bangkok", days: int = 4,
                   retries: int = 3, timeout: int = 20) -> list[DayForecast]:
    url = build_url(lat, lon, tz, days)
    req = urllib.request.Request(url, headers={"User-Agent": "kindle-lich-ban/1.0"})
    last: Exception | None = None
    for attempt in range(1, retries + 1):
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                return parse_forecast(json.load(resp))
        except (urllib.error.URLError, TimeoutError, ValueError, KeyError, OSError) as exc:
            last = exc
            if attempt < retries:
                time.sleep(2 * attempt)
    raise RuntimeError(f"Không lấy được thời tiết sau {retries} lần thử: {last}")
