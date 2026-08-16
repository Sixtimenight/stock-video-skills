# Stock Video Skills

Two installable Codex Skills for producing source-aware stock-history videos:

- `tiktok-stock-video`: English 9:16 videos, 36 seconds, 1080×1920.
- `stock-trend-video-factory`: Chinese 16:9 videos, 20 seconds by default, 1280×720.

## Install on Windows

Double-click `install.bat`, or run:

```powershell
./install.ps1
```

The installer copies both Skills into `~/.codex/skills` (or `$CODEX_HOME/skills`) and installs the Python packages needed by the renderers.

## Render

After installation, run the bundled renderer with `--help`. The package includes example asset/target JSON files, fonts, and the default BGM tracks:

```powershell
python ~/.codex/skills/tiktok-stock-video/scripts/render_tiktok_stock_video.py --assets-file ~/.codex/skills/tiktok-stock-video/examples/assets.json --start-index 0 --end-index 1
python ~/.codex/skills/stock-trend-video-factory/scripts/render_batch.py --targets-file ~/.codex/skills/stock-trend-video-factory/examples/targets.json --start-index 0 --end-index 1
```

Both renderers accept custom output/data/font/BGM paths. They use `imageio-ffmpeg` when a system FFmpeg is not available. The TikTok verifier can use the same fallback when `ffprobe` is missing.

## Included media

The bundled audio and font files are project assets supplied by the package owner. Their scope and redistribution statement are in each Skill's `assets/NOTICE.txt`; that notice is not a general license for unrelated use.
