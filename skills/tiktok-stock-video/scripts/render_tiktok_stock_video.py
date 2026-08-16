from __future__ import annotations

import json
import math
import argparse
import os
import shutil
import subprocess
import sys
import time
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

try:
    import numpy as np
    from PIL import Image, ImageDraw, ImageFilter, ImageFont, features
except ImportError as exc:  # Keep --help usable before installation finishes.
    np = None
    Image = ImageDraw = ImageFilter = ImageFont = None
    _IMPORT_ERROR = exc
else:
    _IMPORT_ERROR = None


W, H = 1080, 1920
FPS = 30
DURATION = 36.0
START_DEFAULT = "2014-01-02"
END_DATE = None
PRINCIPAL = 1000.0
RUN_DATE = datetime.now(timezone.utc).date().isoformat()

BG_TOP = (10, 17, 24)
BG_BOTTOM = (5, 10, 15)
GRID = (30, 43, 53)
TEXT = (239, 243, 246)
MUTED = (132, 147, 157)
ORANGE = (247, 147, 26)
GREEN = (42, 231, 157)
TEXT_STROKE = (3, 8, 12)

SKILL_DIR = Path(__file__).resolve().parents[1]
PROJECT_DIR: Path | None = None
RAW_DIR = SKILL_DIR / "assets"
OUTPUT_DIR = Path.cwd() / "tiktok-stock-video-output"
DATA_DIR = OUTPUT_DIR / "data"
BGM: Path | None = None
FFMPEG_PATH: str | None = None

DEFAULT_ASSETS = [
    {"symbol": "BTC-USD", "name": "BITCOIN", "slug": "bitcoin", "start": "2014-09-17"},
    {"symbol": "ETH-USD", "name": "ETHEREUM", "slug": "ethereum", "start": "2017-11-09"},
    {"symbol": "NVDA", "name": "NVIDIA", "slug": "nvidia", "start": START_DEFAULT},
    {"symbol": "TSLA", "name": "TESLA", "slug": "tesla", "start": START_DEFAULT},
    {"symbol": "AAPL", "name": "APPLE", "slug": "apple", "start": START_DEFAULT},
    {"symbol": "MSFT", "name": "MICROSOFT", "slug": "microsoft", "start": START_DEFAULT},
    {"symbol": "AMZN", "name": "AMAZON", "slug": "amazon", "start": START_DEFAULT},
    {"symbol": "GOOGL", "name": "ALPHABET", "slug": "alphabet", "start": START_DEFAULT},
    {"symbol": "META", "name": "META", "slug": "meta", "start": START_DEFAULT},
    {"symbol": "AMD", "name": "AMD", "slug": "amd", "start": START_DEFAULT},
    {"symbol": "AVGO", "name": "BROADCOM", "slug": "broadcom", "start": START_DEFAULT},
    {"symbol": "MSTR", "name": "STRATEGY", "slug": "strategy", "start": START_DEFAULT},
    {"symbol": "COIN", "name": "COINBASE", "slug": "coinbase", "start": "2021-04-14"},
    {"symbol": "PLTR", "name": "PALANTIR", "slug": "palantir", "start": "2020-09-30"},
    {"symbol": "NFLX", "name": "NETFLIX", "slug": "netflix", "start": START_DEFAULT},
    {"symbol": "GME", "name": "GAMESTOP", "slug": "gamestop", "start": START_DEFAULT},
    {"symbol": "AMC", "name": "AMC", "slug": "amc", "start": START_DEFAULT},
    {"symbol": "SPY", "name": "S&P 500", "slug": "sp500", "start": START_DEFAULT},
    {"symbol": "QQQ", "name": "NASDAQ 100", "slug": "nasdaq100", "start": START_DEFAULT},
    {"symbol": "GLD", "name": "GOLD", "slug": "gold", "start": START_DEFAULT},
    {"symbol": "KO", "name": "COCA-COLA", "slug": "coca-cola", "start": START_DEFAULT},
]

ASSETS = list(DEFAULT_ASSETS)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Render portable TikTok stock-history videos.")
    parser.add_argument("--start-index", type=int, default=0)
    parser.add_argument("--end-index", type=int, default=None)
    parser.add_argument("--assets-file", type=Path, help="JSON file containing an asset list or {\"assets\": [...]}")
    parser.add_argument("--project-root", type=Path, help="Optional existing project root containing 06_原始材料 and TikTok股票")
    parser.add_argument("--output-dir", type=Path, help="Directory for MP4s, previews, and manifests")
    parser.add_argument("--data-dir", type=Path, help="Directory for source snapshots and input JSON")
    parser.add_argument("--font-dir", type=Path, help="Directory containing the preferred font files")
    parser.add_argument("--bgm", type=Path, help="Optional licensed BGM file; silent AAC is used when omitted")
    parser.add_argument("--require-bgm", action="store_true", help="Fail instead of using a silent AAC fallback")
    parser.add_argument("--end-date", help="Historical cutoff date (YYYY-MM-DD); defaults to today")
    parser.add_argument("--run-date", help="Filename/manifest date (YYYY-MM-DD); defaults to today")
    parser.add_argument("--principal", type=float, default=1000.0)
    parser.add_argument("--duration", type=float, default=36.0)
    parser.add_argument("--fps", type=int, default=30)
    return parser.parse_args()


def load_font(path: Path, size: int) -> ImageFont.FreeTypeFont:
    if features.check("raqm"):
        return ImageFont.truetype(str(path), size=size, layout_engine=ImageFont.Layout.RAQM)
    return ImageFont.truetype(str(path), size=size)


FONT_DIR: Path | None = None


def _font_roots() -> list[Path]:
    roots: list[Path] = []
    for root in (FONT_DIR, RAW_DIR, SKILL_DIR / "assets" / "fonts"):
        if root and root.exists() and root not in roots:
            roots.append(root)
    if os.name == "nt":
        roots.append(Path(os.environ.get("WINDIR", r"C:\\Windows")) / "Fonts")
    else:
        roots.extend([
            Path("/usr/share/fonts/truetype/noto"),
            Path("/usr/share/fonts/opentype/noto"),
            Path("/usr/share/fonts/truetype/dejavu"),
        ])
    return roots


def find_font(filename: str) -> Path:
    aliases = [filename]
    if "Heavy" in filename:
        aliases += ["AlibabaPuHuiTi-3-85-Bold.ttf", "msyhbd.ttc", "simhei.ttf", "NotoSansCJK-Bold.ttc", "NotoSansCJK-Bold.otf", "DejaVuSans-Bold.ttf"]
    else:
        aliases += ["AlibabaPuHuiTi-3-55-Regular.ttf", "msyh.ttc", "simsun.ttc", "NotoSansCJK-Regular.ttc", "NotoSansCJK-Regular.otf", "DejaVuSans.ttf"]
    for root in _font_roots():
        for candidate_name in aliases:
            direct = root / candidate_name
            if direct.exists():
                return direct
            if root.exists():
                matches = list(root.rglob(candidate_name))
                if matches:
                    return matches[0]
    searched = ", ".join(str(root) for root in _font_roots())
    raise FileNotFoundError(f"No usable font found for {filename}; searched: {searched}")


def ensure_runtime() -> None:
    if _IMPORT_ERROR is not None:
        raise RuntimeError(
            "Missing Python packages. Run the bundle installer or install: numpy Pillow imageio-ffmpeg"
        ) from _IMPORT_ERROR


def resolve_ffmpeg() -> str:
    configured = os.environ.get("FFMPEG_BINARY")
    if configured and Path(configured).exists():
        return configured
    located = shutil.which("ffmpeg")
    if located:
        return located
    try:
        import imageio_ffmpeg
        return imageio_ffmpeg.get_ffmpeg_exe()
    except Exception as exc:
        raise FileNotFoundError(
            "FFmpeg not found. Run the bundle installer or set FFMPEG_BINARY."
        ) from exc


def load_assets(path: Path | None) -> list[dict]:
    if path is None:
        return list(DEFAULT_ASSETS)
    payload = json.loads(path.expanduser().read_text(encoding="utf-8"))
    assets = payload.get("assets") if isinstance(payload, dict) else payload
    if not isinstance(assets, list) or not assets:
        raise ValueError("assets-file must contain a non-empty JSON list or an {\"assets\": [...]} object")
    required = {"symbol", "name", "slug", "start"}
    for index, asset in enumerate(assets, start=1):
        if not isinstance(asset, dict) or not required.issubset(asset):
            raise ValueError(f"Asset {index} must contain symbol, name, slug, and start")
    return assets


def configure_runtime(args: argparse.Namespace) -> None:
    global ASSETS, PROJECT_DIR, RAW_DIR, OUTPUT_DIR, DATA_DIR, BGM, FONT_DIR
    global FFMPEG_PATH, END_DATE, PRINCIPAL, DURATION, FPS, RUN_DATE

    ensure_runtime()
    ASSETS = load_assets(args.assets_file)
    now = datetime.now(timezone.utc).date().isoformat()
    END_DATE = args.end_date or now
    RUN_DATE = args.run_date or now
    for label, value in (("end-date", END_DATE), ("run-date", RUN_DATE)):
        try:
            datetime.strptime(value, "%Y-%m-%d")
        except ValueError as exc:
            raise ValueError(f"{label} must use YYYY-MM-DD") from exc
    if args.principal <= 0 or args.duration <= 0 or args.fps <= 0:
        raise ValueError("principal, duration, and fps must be positive")
    PRINCIPAL, DURATION, FPS = args.principal, args.duration, args.fps

    explicit_root = args.project_root.expanduser().resolve() if args.project_root else None
    if explicit_root and explicit_root.name == "TikTok股票":
        tiktok_root = explicit_root
        PROJECT_DIR = explicit_root.parent
    elif explicit_root:
        PROJECT_DIR = explicit_root
        tiktok_root = explicit_root / "TikTok股票"
        if not tiktok_root.exists():
            tiktok_root = explicit_root
    else:
        tiktok_root = None
        PROJECT_DIR = None

    if PROJECT_DIR:
        RAW_DIR = PROJECT_DIR / "06_原始材料"
        default_output = tiktok_root / "07_产出物"
        default_data = tiktok_root / "06_数据"
        default_font = RAW_DIR / "字体_阿里巴巴普惠体3.0"
        bgm_candidates = sorted(RAW_DIR.glob("*36秒*.m4a")) + sorted(RAW_DIR.glob("*活化石*.m4a"))
    else:
        RAW_DIR = SKILL_DIR / "assets"
        default_output = Path.cwd() / "tiktok-stock-video-output"
        default_data = default_output / "data"
        default_font = None
        bgm_candidates = sorted((SKILL_DIR / "assets" / "audio").glob("*.m4a"))

    OUTPUT_DIR = (args.output_dir or default_output).expanduser().resolve()
    DATA_DIR = (args.data_dir or default_data).expanduser().resolve()
    FONT_DIR = args.font_dir.expanduser().resolve() if args.font_dir else default_font
    BGM = args.bgm.expanduser().resolve() if args.bgm else (bgm_candidates[0] if bgm_candidates else None)
    if args.require_bgm and (BGM is None or not BGM.exists()):
        raise FileNotFoundError("--require-bgm was set, but no BGM file was found")
    FFMPEG_PATH = resolve_ffmpeg()


def fmt_money(value: float) -> str:
    sign = "-" if value < 0 else ""
    amount = abs(value)
    if amount >= 1_000_000_000:
        return f"{sign}${amount / 1_000_000_000:.2f}B"
    if amount >= 1_000_000:
        return f"{sign}${amount / 1_000_000:.2f}M"
    if amount >= 1_000:
        return f"{sign}${amount / 1_000:.1f}K"
    return f"{sign}${amount:,.0f}"


def fmt_axis(value: float) -> str:
    if value >= 1_000_000:
        scaled = value / 1_000_000
        return f"${scaled:.1f}M" if scaled < 10 else f"${scaled:.0f}M"
    if value >= 1_000:
        scaled = value / 1_000
        return f"${scaled:.1f}K" if scaled < 10 else f"${scaled:.0f}K"
    return f"${value:,.0f}"


def fmt_percent(value: float) -> str:
    return f"{value * 100:+,.2f}%"


def nice_max(value: float) -> float:
    if value <= 0:
        return 1.0
    magnitude = 10 ** math.floor(math.log10(value))
    normalized = value / magnitude
    if normalized <= 1:
        step = 1
    elif normalized <= 2:
        step = 2
    elif normalized <= 5:
        step = 5
    else:
        step = 10
    return step * magnitude


def blend_color(base: tuple[int, int, int], alpha: float) -> tuple[int, int, int, int]:
    return (*base, int(255 * alpha))


def draw_center(draw: ImageDraw.ImageDraw, center: tuple[float, float], text: str, font, fill, stroke_width=0) -> None:
    box = draw.textbbox((0, 0), text, font=font, stroke_width=stroke_width)
    width = box[2] - box[0]
    height = box[3] - box[1]
    draw.text(
        (center[0] - width / 2 - box[0], center[1] - height / 2 - box[1]),
        text,
        font=font,
        fill=fill,
        stroke_width=stroke_width,
        stroke_fill=TEXT_STROKE,
    )


def draw_right(draw: ImageDraw.ImageDraw, right: float, top: float, text: str, font, fill, stroke_width=0) -> None:
    box = draw.textbbox((0, 0), text, font=font, stroke_width=stroke_width)
    draw.text(
        (right - (box[2] - box[0]) - box[0], top),
        text,
        font=font,
        fill=fill,
        stroke_width=stroke_width,
        stroke_fill=TEXT_STROKE,
    )


def fetch_yahoo_chart(symbol: str, start_date: str, end_date: str) -> dict:
    start = datetime.strptime(start_date, "%Y-%m-%d").replace(tzinfo=timezone.utc)
    end = datetime.strptime(end_date, "%Y-%m-%d").replace(tzinfo=timezone.utc) + timedelta(days=1)
    params = {
        "period1": int(start.timestamp()),
        "period2": int(end.timestamp()),
        "interval": "1d",
        "events": "history",
        "includeAdjustedClose": "true",
    }
    url = "https://query1.finance.yahoo.com/v8/finance/chart/" + urllib.parse.quote(symbol, safe="") + "?" + urllib.parse.urlencode(params)
    request = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(request, timeout=30) as response:
        payload = json.loads(response.read().decode("utf-8"))
    result = payload["chart"]["result"][0]
    timestamps = result.get("timestamp", [])
    quote = result["indicators"]["quote"][0]
    closes = quote.get("close", [])
    rows: list[dict] = []
    for index, timestamp in enumerate(timestamps):
        close = closes[index] if index < len(closes) else None
        if close is None:
            continue
        iso_date = datetime.fromtimestamp(timestamp, tz=timezone.utc).date().isoformat()
        if iso_date <= end_date:
            rows.append({"date": iso_date, "timestamp": timestamp, "close": float(close)})
    if not rows:
        raise RuntimeError(f"No {symbol} rows returned from Yahoo Finance")
    return {
        "source_url": url,
        "source": "Yahoo Finance chart API",
        "symbol": symbol,
        "currency": result["meta"].get("currency", "USD"),
        "exchange": result["meta"].get("exchangeName", ""),
        "timezone": result["meta"].get("exchangeTimezoneName", "UTC"),
        "retrieved_at": datetime.now(timezone.utc).isoformat(),
        "rows": rows,
    }


def gradient_background() -> Image.Image:
    pixels = np.zeros((H, W, 3), dtype=np.uint8)
    top = np.array(BG_TOP, dtype=np.float32)
    bottom = np.array(BG_BOTTOM, dtype=np.float32)
    for y in range(H):
        ratio = y / max(1, H - 1)
        pixels[y, :, :] = (top * (1 - ratio) + bottom * ratio).astype(np.uint8)
    return Image.fromarray(pixels, mode="RGB")


def render_frame(
    idx: int,
    rows: list[dict],
    symbol: str,
    asset_name: str,
    principal: float,
    buy_price: float,
    end_price: float,
    fonts: dict[str, ImageFont.FreeTypeFont],
    final_alpha: float,
) -> np.ndarray:
    image = gradient_background()
    current = rows[idx]
    current_price = current["close"]
    value = principal * current_price / buy_price
    roi = current_price / buy_price - 1
    stat_color = ORANGE if roi >= 0 else GREEN
    draw = ImageDraw.Draw(image)

    draw_center(draw, (W / 2, 92), "POV: You invested $1,000 in", fonts["title"], TEXT, 2)
    draw_center(draw, (W / 2, 167), asset_name, fonts["asset"], ORANGE, 2)
    draw_center(draw, (W / 2, 235), "HODL THROUGH THE VOLATILITY", fonts["subtitle"], TEXT, 1)

    draw.text((70, 304), "STARTING CASH", font=fonts["label"], fill=MUTED, stroke_width=1, stroke_fill=TEXT_STROKE)
    draw.text((70, 337), fmt_money(principal), font=fonts["start"], fill=TEXT, stroke_width=1, stroke_fill=TEXT_STROKE)
    draw_right(draw, 1010, 304, "RETURN", fonts["label"], MUTED)
    draw_right(draw, 1010, 331, fmt_percent(roi), fonts["stat"], stat_color, 1)
    draw_right(draw, 1010, 388, fmt_money(value), fonts["profit"], stat_color, 1)
    draw_right(draw, 1010, 430, current["date"], fonts["date"], TEXT, 1)

    chart_left, chart_top, chart_right, chart_bottom = 130, 520, 980, 1500
    history = rows[: idx + 1]
    max_plot_points = 2400
    if len(history) > max_plot_points:
        stride = math.ceil((len(history) - 1) / (max_plot_points - 1))
        visible = history[::stride]
        if visible[-1] is not history[-1]:
            visible.append(history[-1])
    else:
        visible = history
    values = [principal * row["close"] / buy_price for row in visible]
    y_max = nice_max(max(max(values), principal) * 1.08)
    y_min = 0.0

    for grid_index in range(6):
        y = chart_bottom - (chart_bottom - chart_top) * (grid_index / 5)
        draw.line((chart_left, y, chart_right, y), fill=GRID, width=2)
        label_value = y_min + (y_max - y_min) * (grid_index / 5)
        draw_right(draw, chart_left - 20, y - 16, fmt_axis(label_value), fonts["axis"], MUTED)

    def point_for(position: int, row: dict) -> tuple[int, int]:
        row_value = principal * row["close"] / buy_price
        total = max(1, len(visible) - 1)
        x = chart_left + (chart_right - chart_left) * (position / total)
        y = chart_bottom - (chart_bottom - chart_top) * ((row_value - y_min) / max(1.0, y_max - y_min))
        return int(round(x)), int(round(y))

    points = [point_for(position, row) for position, row in enumerate(visible)]
    fill_layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    fill_draw = ImageDraw.Draw(fill_layer)
    if len(points) >= 2:
        area_points = points + [(points[-1][0], chart_bottom), (points[0][0], chart_bottom)]
        fill_draw.polygon(area_points, fill=blend_color(stat_color, 0.14))
    image = Image.alpha_composite(image.convert("RGBA"), fill_layer).convert("RGB")

    glow_layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    glow_draw = ImageDraw.Draw(glow_layer)
    segments: list[tuple[tuple[int, int], tuple[int, int], tuple[int, int, int]]] = []
    for p1, p2, r1, r2 in zip(points[:-1], points[1:], visible[:-1], visible[1:]):
        v1 = principal * r1["close"] / buy_price
        v2 = principal * r2["close"] / buy_price
        segment_color = ORANGE if (v1 + v2) / 2 >= principal else GREEN
        segments.append((p1, p2, segment_color))
        glow_draw.line((p1, p2), fill=blend_color(segment_color, 0.28), width=13)
    glow_layer = glow_layer.filter(ImageFilter.GaussianBlur(7))
    image = Image.alpha_composite(image.convert("RGBA"), glow_layer).convert("RGB")
    draw = ImageDraw.Draw(image)
    for p1, p2, segment_color in segments:
        draw.line((p1, p2), fill=segment_color, width=5)

    endpoint = points[-1]
    for y in range(chart_top + 10, chart_bottom, 22):
        draw.line((endpoint[0], y, endpoint[0], min(y + 10, chart_bottom)), fill=stat_color, width=3)
    pill_w, pill_h = 186, 54
    pill_x = max(chart_left, min(chart_right - pill_w, endpoint[0] - pill_w // 2))
    pill_y = chart_bottom + 22
    draw.rounded_rectangle((pill_x, pill_y, pill_x + pill_w, pill_y + pill_h), radius=9, outline=stat_color, width=2)
    draw_center(draw, (pill_x + pill_w / 2, pill_y + pill_h / 2), current["date"][:7], fonts["pill"], stat_color, 1)

    endpoint_glow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    endpoint_draw = ImageDraw.Draw(endpoint_glow)
    endpoint_draw.ellipse((endpoint[0] - 28, endpoint[1] - 28, endpoint[0] + 28, endpoint[1] + 28), fill=blend_color(stat_color, 0.72))
    endpoint_glow = endpoint_glow.filter(ImageFilter.GaussianBlur(16))
    image = Image.alpha_composite(image.convert("RGBA"), endpoint_glow).convert("RGB")
    draw = ImageDraw.Draw(image)
    draw.ellipse((endpoint[0] - 10, endpoint[1] - 10, endpoint[0] + 10, endpoint[1] + 10), fill=stat_color)

    value_text = fmt_money(value)
    value_box = draw.textbbox((0, 0), value_text, font=fonts["point"], stroke_width=1)
    value_width = value_box[2] - value_box[0]
    value_x = max(chart_left + value_width + 18, min(chart_right - 18, endpoint[0] - 16))
    value_y = max(chart_top + 24, endpoint[1] - 68)
    draw_right(draw, value_x, value_y, value_text, fonts["point"], stat_color, 1)

    draw.text((72, 1655), f"Historical simulation  •  {symbol} daily close  •  no fees", font=fonts["footnote"], fill=MUTED, stroke_width=1, stroke_fill=TEXT_STROKE)
    draw.text((72, 1692), "Not investment advice", font=fonts["footnote"], fill=MUTED, stroke_width=1, stroke_fill=TEXT_STROKE)
    draw_right(draw, 1010, 1655, f"Buy ${buy_price:,.2f}", fonts["footnote"], TEXT, 1)
    draw_right(draw, 1010, 1692, f"End ${end_price:,.2f}", fonts["footnote"], TEXT, 1)

    if final_alpha > 0:
        overlay = Image.new("RGBA", (W, H), (3, 7, 11, int(225 * final_alpha)))
        image = Image.alpha_composite(image.convert("RGBA"), overlay).convert("RGB")
        draw = ImageDraw.Draw(image)
        draw_center(draw, (W / 2, 710), "FINAL RETURN", fonts["final_label"], TEXT, 2)
        draw_center(draw, (W / 2, 835), fmt_percent(roi), fonts["final_stat"], ORANGE if roi >= 0 else GREEN, 2)
        draw_center(draw, (W / 2, 965), f"$1,000  ->  {fmt_money(value)}", fonts["final_value"], ORANGE if roi >= 0 else GREEN, 2)
        draw_center(draw, (W / 2, 1085), f"{rows[0]['date'][:4]} - {rows[-1]['date'][:4]}  •  {symbol}", fonts["final_note"], MUTED, 1)

    return np.asarray(image, dtype=np.uint8)


def build_fonts() -> dict[str, ImageFont.FreeTypeFont]:
    heavy_font = find_font("AlibabaPuHuiTi-3-105-Heavy.ttf")
    regular_font = find_font("AlibabaPuHuiTi-3-55-Regular.ttf")
    return {
        "title": load_font(heavy_font, 39),
        "asset": load_font(heavy_font, 62),
        "subtitle": load_font(heavy_font, 24),
        "label": load_font(regular_font, 22),
        "start": load_font(heavy_font, 31),
        "stat": load_font(heavy_font, 46),
        "profit": load_font(heavy_font, 31),
        "date": load_font(heavy_font, 24),
        "axis": load_font(regular_font, 22),
        "pill": load_font(heavy_font, 22),
        "point": load_font(heavy_font, 38),
        "footnote": load_font(regular_font, 19),
        "final_label": load_font(heavy_font, 39),
        "final_stat": load_font(heavy_font, 86),
        "final_value": load_font(heavy_font, 44),
        "final_note": load_font(regular_font, 25),
    }


def versioned_path(directory: Path, stem: str, suffix: str) -> Path:
    directory.mkdir(parents=True, exist_ok=True)
    for version in range(1, 100):
        candidate = directory / f"{stem}_v{version:02d}{suffix}"
        if not candidate.exists():
            return candidate
    raise RuntimeError(f"Too many versions for {stem}")


def mux_audio(silent_video: Path, final_video: Path) -> str:
    """Attach licensed BGM, or a silent AAC track when no BGM was supplied."""
    if FFMPEG_PATH is None:
        raise RuntimeError("FFmpeg has not been configured")
    if BGM and BGM.exists():
        command = [
            FFMPEG_PATH, "-y", "-loglevel", "error", "-i", str(silent_video), "-i", str(BGM),
            "-t", str(DURATION), "-map", "0:v:0", "-map", "1:a:0", "-c:v", "copy",
            "-c:a", "aac", "-b:a", "192k", "-ar", "44100", "-ac", "2", "-shortest",
            "-movflags", "+faststart", str(final_video),
        ]
        subprocess.run(command, check=True)
        return "licensed BGM"

    command = [
        FFMPEG_PATH, "-y", "-loglevel", "error", "-i", str(silent_video),
        "-f", "lavfi", "-i", "anullsrc=channel_layout=stereo:sample_rate=44100",
        "-t", str(DURATION), "-map", "0:v:0", "-map", "1:a:0", "-c:v", "copy",
        "-c:a", "aac", "-b:a", "192k", "-ar", "44100", "-ac", "2", "-shortest",
        "-movflags", "+faststart", str(final_video),
    ]
    subprocess.run(command, check=True)
    return "silent AAC fallback"


def render_asset(asset: dict, fonts: dict[str, ImageFont.FreeTypeFont]) -> dict:
    symbol = asset["symbol"]
    name = asset["name"]
    start_date = asset["start"]
    data = fetch_yahoo_chart(symbol, start_date, END_DATE)
    rows = data["rows"]
    buy_row = rows[0]
    end_row = rows[-1]
    buy_price = buy_row["close"]
    for row in rows:
        row["value"] = PRINCIPAL * row["close"] / buy_price
        row["profit"] = row["value"] - PRINCIPAL
        row["roi"] = row["close"] / buy_price - 1

    snapshot_path = DATA_DIR / f"{RUN_DATE}_snapshot_{asset['slug']}_{symbol}_{start_date}_to_{END_DATE}.json"
    snapshot_path.write_text(json.dumps({
        **data,
        "display_name": name,
        "buy_date": buy_row["date"],
        "buy_price": buy_price,
        "end_date": end_row["date"],
        "end_price": end_row["close"],
        "principal": PRINCIPAL,
        "price_basis": "Yahoo Finance daily close; no fees",
    }, ensure_ascii=False, indent=2), encoding="utf-8")

    input_path = DATA_DIR / f"{RUN_DATE}_input_TikTok_{asset['slug']}.json"
    input_path.write_text(json.dumps({
        "platform": "TikTok",
        "format": "vertical 9:16",
        "asset": symbol,
        "display_name": name,
        "title": f"POV: You invested $1,000 in {name}",
        "buy_date": buy_row["date"],
        "end_date": end_row["date"],
        "principal": PRINCIPAL,
        "currency": "USD",
        "buy_price": buy_price,
        "end_price": end_row["close"],
        "price_basis": "Yahoo Finance daily close",
        "fees_policy": "excluded",
        "bgm": str(BGM) if BGM else None,
        "audio_policy": "licensed BGM when supplied; otherwise silent AAC fallback",
        "data_source": data["source_url"],
    }, ensure_ascii=False, indent=2), encoding="utf-8")

    final_video = versioned_path(OUTPUT_DIR, f"{RUN_DATE}_TikTok_{asset['slug']}_what-if_{int(DURATION)}s", ".mp4")
    silent_video = final_video.with_name(final_video.stem + "_silent.mp4")
    total_frames = int(round(DURATION * FPS))
    hold_frames = int(round(min(4.0, DURATION * 0.16) * FPS))
    animate_frames = max(1, total_frames - hold_frames)
    if FFMPEG_PATH is None:
        raise RuntimeError("FFmpeg has not been configured")
    encoder = subprocess.Popen([
        FFMPEG_PATH, "-y", "-loglevel", "error", "-f", "rawvideo", "-vcodec", "rawvideo",
        "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-", "-an",
        "-c:v", "libx264", "-threads", "8", "-preset", "medium", "-crf", "18", "-pix_fmt", "yuv420p",
        str(silent_video),
    ], stdin=subprocess.PIPE)
    try:
        for frame_index in range(total_frames):
            if frame_index < animate_frames:
                ratio = frame_index / max(1, animate_frames - 1)
                data_index = int(round(ratio * (len(rows) - 1)))
                final_alpha = 0.0
            else:
                data_index = len(rows) - 1
                fade_index = frame_index - animate_frames
                final_alpha = min(1.0, fade_index / max(1, int(FPS * 0.8)))
            frame = render_frame(data_index, rows, symbol, name, PRINCIPAL, buy_price, end_row["close"], fonts, final_alpha)
            assert encoder.stdin is not None
            encoder.stdin.write(frame.tobytes())
            if frame_index % (FPS * 6) == 0:
                print(f"{symbol}: rendered {frame_index + 1}/{total_frames}", flush=True)
    finally:
        if encoder.stdin is not None:
            encoder.stdin.close()
        encoder.wait()
    if encoder.returncode != 0:
        raise RuntimeError(f"Video encoder failed for {symbol}: {encoder.returncode}")

    audio_policy = mux_audio(silent_video, final_video)
    silent_video.unlink(missing_ok=True)

    preview_path = versioned_path(OUTPUT_DIR, f"{RUN_DATE}_TikTok_{asset['slug']}_preview_{int(DURATION)}s", ".jpg")
    final_frame = render_frame(len(rows) - 1, rows, symbol, name, PRINCIPAL, buy_price, end_row["close"], fonts, 1.0)
    Image.fromarray(final_frame, mode="RGB").save(preview_path, quality=92)
    return {
        "symbol": symbol,
        "name": name,
        "video": str(final_video),
        "preview": str(preview_path),
        "snapshot": str(snapshot_path),
        "input": str(input_path),
        "duration_seconds": DURATION,
        "width": W,
        "height": H,
        "rows": len(rows),
        "buy_date": buy_row["date"],
        "end_date": end_row["date"],
        "buy_price": buy_price,
        "end_price": end_row["close"],
        "roi_percent": (end_row["close"] / buy_price - 1) * 100,
        "final_value": end_row["value"],
        "audio_policy": audio_policy,
    }


def main() -> None:
    args = parse_args()
    configure_runtime(args)
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    fonts = build_fonts()
    if args.require_bgm and (BGM is None or not BGM.exists()):
        raise FileNotFoundError(f"BGM not found: {BGM}")
    end_index = len(ASSETS) if args.end_index is None else args.end_index
    if not 0 <= args.start_index < len(ASSETS):
        raise ValueError("start-index out of range")
    if end_index > len(ASSETS):
        end_index = len(ASSETS)
    if end_index <= args.start_index:
        raise ValueError("end-index must be greater than start-index")
    results: list[dict] = []
    failures: list[dict] = []
    selected_assets = ASSETS[args.start_index:end_index]
    for local_index, asset in enumerate(selected_assets, start=1):
        index = args.start_index + local_index
        print(f"[{index}/{len(ASSETS)}] {asset['symbol']} {asset['name']}", flush=True)
        try:
            results.append(render_asset(asset, fonts))
        except Exception as exc:
            failures.append({"symbol": asset["symbol"], "name": asset["name"], "error": str(exc)})
            print(f"ERROR {asset['symbol']}: {exc}", file=sys.stderr, flush=True)
        if local_index < len(selected_assets):
            time.sleep(0.5)
    manifest = {
        "created_at": datetime.now(timezone.utc).isoformat(),
        "platform": "TikTok",
        "duration_seconds": DURATION,
        "fps": FPS,
        "size": [W, H],
        "principal": PRINCIPAL,
        "end_date": END_DATE,
        "bgm": str(BGM) if BGM else None,
        "audio_policy": "licensed BGM when supplied; otherwise silent AAC fallback",
        "selection": [args.start_index, end_index],
        "results": results,
        "failures": failures,
    }
    manifest_path = OUTPUT_DIR / f"{RUN_DATE}_TikTok股票_manifest_{args.start_index + 1:02d}-{end_index:02d}.json"
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({"manifest": str(manifest_path), "completed": len(results), "failed": len(failures)}, ensure_ascii=False, indent=2))
    if failures:
        raise RuntimeError(f"{len(failures)} assets failed")


if __name__ == "__main__":
    main()
