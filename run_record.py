"""Write a per-run record: config.json with data sizes, hashes, code version and hardware.

    python run_record.py --results_dir results/02_graded_pairs_seed0 \
        --data_dir data --set epochs=3 max_length=256 seed=0

Existing keys in config.json are kept; new values are merged in. Nothing here
contacts the network.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import platform
import subprocess
from datetime import datetime, timezone
from pathlib import Path

CODE_VERSION = "v7"
HERE = Path(__file__).resolve().parent


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def code_version() -> str:
    """git commit if this folder is a git checkout, else the CODE_VERSION string."""
    try:
        commit = subprocess.check_output(
            ["git", "-C", str(HERE), "rev-parse", "HEAD"], text=True, stderr=subprocess.DEVNULL
        ).strip()
        dirty = subprocess.run(
            ["git", "-C", str(HERE), "diff", "--quiet"], stderr=subprocess.DEVNULL
        ).returncode != 0
        return f"git:{commit}{'-dirty' if dirty else ''}"
    except Exception:
        return CODE_VERSION


def cpu_model() -> str:
    try:
        for line in Path("/proc/cpuinfo").read_text().splitlines():
            if line.lower().startswith("model name"):
                return line.split(":", 1)[1].strip()
    except OSError:
        pass
    return platform.processor() or platform.machine()


def hardware_info() -> dict:
    info = {
        "cpu_model": cpu_model(),
        "cpu_count": os.cpu_count(),
        "platform": platform.platform(),
        "python": platform.python_version(),
        "gpu": None,
    }
    try:
        import torch

        info["torch"] = torch.__version__
        if torch.cuda.is_available():
            info["gpu"] = torch.cuda.get_device_name(0)
            info["cuda"] = torch.version.cuda
    except Exception as exc:  # torch missing is not fatal for a record
        info["torch"] = f"unavailable: {exc}"
    return info


def data_info(data_dir: Path) -> dict:
    out = {}
    for name in ("train.jsonl", "val.jsonl", "dev_pairs.jsonl", "dalaj_pairs.jsonl"):
        path = data_dir / name
        if path.exists():
            with path.open(encoding="utf-8") as f:
                n = sum(1 for line in f if line.strip())
            out[name] = {"rows": n, "sha256": sha256_file(path)}
    stats = data_dir / "stats.json"
    if stats.exists():
        out["stats"] = json.loads(stats.read_text(encoding="utf-8"))
    return out


def parse_value(raw: str):
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        return raw


def update_config(results_dir: Path, data_dir: Path | None, extra: dict) -> Path:
    results_dir.mkdir(parents=True, exist_ok=True)
    path = results_dir / "config.json"
    config = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
    config.update(extra)
    config["code_version"] = code_version()
    config["hardware"] = hardware_info()
    config["recorded_utc"] = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%MZ")
    if data_dir is not None:
        config["data_dir"] = str(data_dir)
        config["data"] = data_info(data_dir)
    path.write_text(json.dumps(config, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return path


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--results_dir", type=Path, required=True)
    p.add_argument("--data_dir", type=Path, default=None)
    p.add_argument("--set", nargs="*", default=[], metavar="KEY=VALUE", help="extra config values")
    args = p.parse_args()
    extra = {}
    for item in args.set:
        key, _, value = item.partition("=")
        extra[key] = parse_value(value)
    print("Wrote", update_config(args.results_dir, args.data_dir, extra))


if __name__ == "__main__":
    main()
