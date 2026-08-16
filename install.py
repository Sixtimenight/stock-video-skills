from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys
from datetime import datetime
from pathlib import Path


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Install the two stock-video Codex Skills.")
    parser.add_argument("--codex-home", type=Path, help="Codex home; defaults to CODEX_HOME or ~/.codex")
    parser.add_argument("--destination", type=Path, help="Skill installation root; overrides --codex-home/skills")
    parser.add_argument("--skip-dependencies", action="store_true", help="Only copy Skills; do not run pip")
    return parser.parse_args()


def default_codex_home() -> Path:
    configured = os.environ.get("CODEX_HOME")
    if configured:
        return Path(configured).expanduser().resolve()
    return (Path.home() / ".codex").resolve()


def install_skills(source_root: Path, destination: Path) -> list[Path]:
    source_skills = source_root / "skills"
    if not source_skills.exists():
        raise FileNotFoundError(f"Missing package directory: {source_skills}")
    destination.mkdir(parents=True, exist_ok=True)
    installed: list[Path] = []
    ignore = shutil.ignore_patterns("__pycache__", "*.pyc", "*.pyo", "output", "data")
    for source in sorted(path for path in source_skills.iterdir() if path.is_dir()):
        target = destination / source.name
        shutil.copytree(source, target, dirs_exist_ok=True, ignore=ignore)
        installed.append(target)
    return installed


def install_dependencies(source_root: Path) -> None:
    requirements = source_root / "requirements.txt"
    if not requirements.exists():
        raise FileNotFoundError(requirements)
    if sys.version_info < (3, 10):
        raise RuntimeError("Python 3.10 or newer is required")
    try:
        subprocess.run([sys.executable, "-m", "pip", "--version"], check=True, capture_output=True)
    except subprocess.CalledProcessError:
        subprocess.run([sys.executable, "-m", "ensurepip", "--upgrade"], check=True)
    pip_args = [sys.executable, "-m", "pip", "install"]
    if sys.prefix == sys.base_prefix:
        pip_args.append("--user")
    subprocess.run(
        [*pip_args, "-r", str(requirements)],
        check=True,
    )


def main() -> None:
    args = parse_args()
    source_root = Path(__file__).resolve().parent
    destination = (args.destination or ((args.codex_home or default_codex_home()) / "skills")).expanduser().resolve()
    installed = install_skills(source_root, destination)
    if not args.skip_dependencies:
        install_dependencies(source_root)
    print(f"Installed {len(installed)} Skills into: {destination}")
    for path in installed:
        print(f"- {path}")
    print("Python dependencies: " + ("skipped" if args.skip_dependencies else "installed"))
    print("Bundled BGM and font assets are included; see each Skill's assets/NOTICE.txt.")
    print("Run the renderer with --help after installation.")


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print(f"Install failed: {exc}", file=sys.stderr)
        raise SystemExit(1)
