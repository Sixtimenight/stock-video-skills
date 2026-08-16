---
name: tiktok-stock-video
description: Generate and batch-produce portable TikTok-style vertical stock-history videos from historical market data, with configurable assets, Yahoo Finance snapshots, optional licensed BGM, font fallback, media verification, and versioned outputs. Use when Codex needs to create, revise, or mass-produce a 36-second English stock/asset走势视频 or install this repeatable video workflow for another machine.
---

# TikTok Stock Video

Use the bundled renderer and configuration flags. Do not depend on the user's private Obsidian project unless `--project-root` is explicitly supplied.

## Default production contract

- 36 seconds; 1080×1920; 30fps; H.264 video with AAC audio.
- English copy: `POV: You invested $1,000 in`, uppercase asset name, `HODL THROUGH THE VOLATILITY`, `FINAL RETURN`, and `Not investment advice`.
- Use the first available daily close as the buy price and show the historical simulation from daily closes. Record source, price basis, cutoff date, principal, and fee policy.
- Keep the full history on one fixed x-axis, dark navy background, orange/green state colors, outlined endpoint pill, and final dimmed return card.
- The share package includes `assets/audio/tiktok-bgm-36s.m4a` and the two required Alibaba PuHuiTi font files. Use them by default, or override with `--bgm` and `--font-dir`. If no BGM is available, the renderer creates a silent AAC track and records that fallback in the manifest.

## Installation and entry point

The share bundle's `install.ps1` or `install.py` copies this Skill into the user's Codex skills directory and installs `numpy`, `Pillow`, and `imageio-ffmpeg`. The actual renderer is:

    scripts/render_tiktok_stock_video.py

Run `python scripts/render_tiktok_stock_video.py --help` before rendering. A portable batch can be rendered without a private project:

    python scripts/render_tiktok_stock_video.py --assets-file examples/assets.json --start-index 0 --end-index 4

For the existing project, pass its root and an explicitly licensed BGM if needed:

    python scripts/render_tiktok_stock_video.py --project-root ".../股票走势量产视频" --bgm ".../licensed.m4a"

Useful options are `--assets-file`, `--project-root`, `--output-dir`, `--data-dir`, `--font-dir`, `--bgm`, `--end-date`, `--principal`, `--duration`, and `--fps`. Do not edit the renderer just to change a ticker list.

## Asset input

`--assets-file` accepts either a JSON list or an object with an `assets` list. Every item must contain:

    {"symbol": "KO", "name": "COCA-COLA", "slug": "coca-cola", "start": "2014-01-02"}

Use an uppercase display name and lowercase hyphenated slug. The default cutoff is the current UTC date; pass `--end-date` for a reproducible historical run.

## Data and safety

- Yahoo Finance chart API daily close is the default source; record the retrieval URL and cutoff.
- Do not fabricate missing history. Record ticker changes, splits, merges, suspensions, and data gaps.
- Treat returns as historical visualization, not a forecast or recommendation. Keep `Not investment advice` in the English variant.
- The bundled BGM and fonts are project-owned distribution assets and are described in `assets/NOTICE.txt`; do not treat that notice as a broader license. The renderer searches `--font-dir`, the existing project's font folder, the bundled Skill assets, and common system fonts.

## Verification and outputs

Keep an input JSON, Yahoo snapshot JSON, MP4, preview image, and manifest. Never overwrite an existing versioned output. Run:

    python scripts/verify_tiktok_video.py path/to/video.mp4

The verifier prefers `ffprobe` and falls back to `ffmpeg` or `imageio-ffmpeg`, checking duration, H.264, 1080×1920, 30fps, AAC, 44.1kHz, and stereo audio. Inspect an opening, middle, and final frame for legibility and the complete curve.

Read `references/production-spec.md` for the visual contract and `references/data-policy.md` for source and historical-asset boundaries.
