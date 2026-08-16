from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
from pathlib import Path


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Verify a TikTok stock video media contract.")
    parser.add_argument("video", type=Path)
    parser.add_argument("--expected-duration", type=float, default=36.0)
    parser.add_argument("--ffprobe", type=Path, help="Optional ffprobe executable")
    parser.add_argument("--ffmpeg", type=Path, help="Optional ffmpeg executable used when ffprobe is unavailable")
    return parser.parse_args()


def _resolve_ffprobe(explicit: Path | None) -> str | None:
    if explicit and explicit.exists():
        return str(explicit)
    configured = os.environ.get("FFPROBE_BINARY")
    if configured and Path(configured).exists():
        return configured
    return shutil.which("ffprobe")


def _resolve_ffmpeg(explicit: Path | None) -> str:
    if explicit and explicit.exists():
        return str(explicit)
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
        raise FileNotFoundError("Neither ffprobe nor ffmpeg was found") from exc


def probe_with_ffprobe(path: Path, executable: str) -> dict:
    command = [
        executable,
        "-v",
        "error",
        "-show_entries",
        "format=duration:stream=index,codec_type,codec_name,width,height,r_frame_rate,channels,sample_rate",
        "-of",
        "json",
        str(path),
    ]
    result = subprocess.run(command, check=True, capture_output=True, text=True)
    return json.loads(result.stdout)


def probe_with_ffmpeg(path: Path, executable: str) -> dict:
    result = subprocess.run(
        [executable, "-hide_banner", "-i", str(path)],
        check=False,
        capture_output=True,
        text=True,
    )
    output = result.stderr + "\n" + result.stdout
    duration_match = re.search(r"Duration:\s*(\d+):(\d+):(\d+(?:\.\d+)?)", output)
    if not duration_match:
        raise RuntimeError(f"Could not read media duration with ffmpeg: {output[-1000:]}")
    hours, minutes, seconds = duration_match.groups()
    duration = int(hours) * 3600 + int(minutes) * 60 + float(seconds)
    video_line = next((line for line in output.splitlines() if "Video:" in line), "")
    audio_line = next((line for line in output.splitlines() if "Audio:" in line), "")
    video_match = re.search(
        r"Video:\s*([^,\s]+).*?(\d{2,5})x(\d{2,5}).*?(\d+(?:\.\d+)?)\s*fps",
        video_line,
    )
    audio_match = re.search(
        r"Audio:\s*([^,\s]+).*?(\d+)\s*Hz,\s*(mono|stereo|\d+\s*channels)",
        audio_line,
    )
    video = None
    if video_match:
        codec, width, height, fps = video_match.groups()
        video = {
            "index": 0,
            "codec_name": codec,
            "codec_type": "video",
            "width": int(width),
            "height": int(height),
            "r_frame_rate": "30/1" if abs(float(fps) - 30.0) < 0.01 else fps,
        }
    audio = None
    if audio_match:
        codec, sample_rate, channels = audio_match.groups()
        audio = {
            "index": 1,
            "codec_name": codec,
            "codec_type": "audio",
            "sample_rate": sample_rate,
            "channels": 2 if channels == "stereo" else 1 if channels == "mono" else int(channels.split()[0]),
        }
    return {
        "format": {"duration": duration},
        "streams": [item for item in (video, audio) if item is not None],
        "probe_tool": "ffmpeg-fallback",
    }


def main() -> None:
    args = parse_args()
    if not args.video.exists():
        raise FileNotFoundError(args.video)
    ffprobe = _resolve_ffprobe(args.ffprobe)
    payload = probe_with_ffprobe(args.video, ffprobe) if ffprobe else probe_with_ffmpeg(args.video, _resolve_ffmpeg(args.ffmpeg))
    streams = payload.get("streams", [])
    video = next((item for item in streams if item.get("codec_type") == "video"), None)
    audio = next((item for item in streams if item.get("codec_type") == "audio"), None)
    duration = float(payload["format"]["duration"])
    errors: list[str] = []
    if abs(duration - args.expected_duration) > 0.05:
        errors.append(f"duration={duration:.3f}, expected={args.expected_duration:.3f}")
    if not video or video.get("codec_name") != "h264":
        errors.append("missing H.264 video stream")
    if video and (video.get("width"), video.get("height")) != (1080, 1920):
        errors.append(f"size={(video.get('width'), video.get('height'))}, expected=(1080, 1920)")
    if video and video.get("r_frame_rate") != "30/1":
        errors.append(f"fps={video.get('r_frame_rate')}, expected=30/1")
    if not audio or audio.get("codec_name") != "aac":
        errors.append("missing AAC audio stream")
    if audio and (audio.get("sample_rate"), audio.get("channels")) != ("44100", 2):
        errors.append(
            f"audio={(audio.get('sample_rate'), audio.get('channels'))}, expected=('44100', 2)"
        )
    result = {
        "video": str(args.video),
        "duration": duration,
        "video_stream": video,
        "audio_stream": audio,
        "status": "ok" if not errors else "failed",
        "errors": errors,
    }
    print(json.dumps(result, ensure_ascii=False, indent=2))
    if errors:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
