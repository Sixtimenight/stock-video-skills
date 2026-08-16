---
name: stock-trend-video-factory
description: Create and batch-render portable source-aware stock-style timeline videos from historical prices, company or commodity cycles, and clearly labeled abstract indicators. Use when Codex needs short Chinese chart videos with smooth interpolated curves, dynamic subtitles, fixed typography, optional licensed BGM, terminal settlement cards, configurable target JSON, and visual quality control.
---

# 股票走势量产视频工厂

Use `scripts/render_batch.py` as the single entry point. It is self-contained and does not require the user's private Obsidian folder unless `--project-root` is supplied.

## Installation and quick start

The share bundle's `install.ps1` or `install.py` copies this Skill into the user's Codex skills directory and installs `numpy`, `Pillow`, and `imageio-ffmpeg`. The renderer accepts portable output paths and optional assets:

    python scripts/render_batch.py --start-index 0 --end-index 1

Inspect the available options first:

    python scripts/render_batch.py --help

Use `--targets-file examples/targets.json` to provide a JSON list or `{\"targets\": [...]}` object. The share package includes `assets/audio/stock-trend-bgm-45s.m4a` and the two required Alibaba PuHuiTi font files. Use `--output-dir`, `--raw-dir`, `--font-dir`, `--bgm`, `--project-root`, `--batch-name`, `--principal`, `--duration`, and `--fps` to configure a run. Without a BGM, the renderer adds a silent AAC track and records the fallback in the manifest; use `--require-bgm` for strict publishing runs.

## Work boundary

- Separate factual nodes from visual interpolation. Anchor nodes may come from market data, historical records, or authoritative science sources; the smooth curve between nodes is an estimate proxy, not a daily ledger or precise population count.
- For real stocks, choose one price basis—unadjusted, adjusted, or total return—and record source, dates, currency, splits, and dividends.
- For abstract targets, display `历史节点 + 平滑估值代理 · 仅作抽象演示` and include `proxy_definition` in the input JSON.
- Do not present a chart as investment advice or imply future returns.
- Bundled BGM and fonts are described in `assets/NOTICE.txt`; that notice is not a broader license.

## Target schema

Each target must include `name`, `start_title`, `header`, `mode`, `sources`, `anchors`, `final_note`, and `bankrupt`. Anchors are ordered and contain `time`, `value`, and `phase`; `value` is a multiple of the starting principal.

    {
      "slug": "tulip",
      "name": "郁金香",
      "kind": "year",
      "start_title": "1634年",
      "header": "1634—1637 · 郁金香狂热",
      "mode": "历史泡沫代理",
      "bankrupt": true,
      "final_note": "1637年泡沫破裂 · 合约价值近乎归零",
      "sources": ["https://example.org/source"],
      "anchors": [
        {"time": 1634, "value": 1.0, "phase": "普通花卉 · 市场尚未发热"},
        {"time": 1636.8, "value": 25.0, "phase": "郁金香狂热 · 泡沫膨胀"},
        {"time": 1637, "value": 0.0, "phase": "泡沫破裂 · 价值断崖归零"}
      ]
    }

See [references/data-schema.md](references/data-schema.md) for field rules and [references/quality-checklist.md](references/quality-checklist.md) before publishing.

## Production rules

- Default output is 1280×720, 30fps, 20 seconds, dark gradient background, Alibaba PuHui or a discovered system CJK font, and the original BGM when supplied.
- Use four to eight anchors with a clear narrative arc. Keep `time` in historical order, including geological timelines that decrease numerically.
- Keep event text in the dynamic subtitle. Do not add event lines to the chart unless explicitly requested.
- Render in batches without concurrent writes to one manifest. Versioned filenames prevent overwrites.
- Preserve source URLs in every input JSON and manifest. Explicitly label estimates, indirect holdings, proxy series, and uncertain facts.

## Acceptance

- Run the renderer's Python syntax check and confirm no `_raw.mp4` remains.
- Inspect output streams with FFmpeg/FFprobe: H.264, 1280×720, requested fps; AAC, 44.1kHz, stereo; duration within about 0.1 seconds.
- Inspect the opening, middle, and final frame for Chinese font rendering, title fit, smooth curve, dynamic phase, endpoint marker, and readable settlement card.
- A zero endpoint must show `-100.00%` and `破产清算`; a positive endpoint must show final valuation.
