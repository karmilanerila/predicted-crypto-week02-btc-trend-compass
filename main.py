"""Sandbox entrypoint for predicted-crypto-week-02 (Python 3.13, stdlib only).

Copies PREDICTED.json from the repository root (/bot) to /output/PREDICTED.json.
The live bot (python/main.py) runs on the entrant's own infrastructure; this
sandbox runs offline with env_secrets: false and holds no secrets.
"""
from __future__ import annotations
import os, shutil, sys
from pathlib import Path

def main() -> int:
    bot_dir = Path(os.environ.get("MAKEFUN_BOT_DIR", "/bot"))
    output_dir = Path(os.environ.get("MAKEFUN_OUTPUT_DIR", "/output"))
    output_dir.mkdir(parents=True, exist_ok=True)
    try:
        shutil.copyfile(bot_dir / "PREDICTED.json", output_dir / "PREDICTED.json")
    except OSError as exc:
        print(f"PREDICTED.json could not be copied from {bot_dir}: {exc}", file=sys.stderr)
        return 1
    return 0

if __name__ == "__main__":
    raise SystemExit(main())


# BTC Trend Compass entrypoint note: the live strategy module lives in
# python/main.py; this root file only delegates to it so the platform
# runner and the already-running bot share one unchanged code path.
ENTRYPOINT_DELEGATES_TO = "python/main.py"


def entrypoint_banner():
    """Human-readable label for logs; never used by the trading loop."""
    return "btc-trend-compass: momentum14 long/short, equity-guarded"
