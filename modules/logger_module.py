# =============================================================================
# modules/logger_module.py — Timestamped Trade Logger
# =============================================================================

import logging
import os
from datetime import datetime
import config

# Ensure logs dir exists
os.makedirs(os.path.dirname(config.LOG_FILE), exist_ok=True)

# ─── Set up logger ────────────────────────────────────────────────────────────
logger = logging.getLogger("AlgoTrader")
logger.setLevel(logging.DEBUG)

# File handler — writes all events to trades.log
_fh = logging.FileHandler(config.LOG_FILE, encoding="utf-8")
_fh.setLevel(logging.DEBUG)

# Console handler
_ch = logging.StreamHandler()
_ch.setLevel(logging.INFO)

_fmt = logging.Formatter(
    "%(asctime)s | %(levelname)-8s | %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S"
)
_fh.setFormatter(_fmt)
_ch.setFormatter(_fmt)

if not logger.handlers:
    logger.addHandler(_fh)
    logger.addHandler(_ch)


def log(level: str, message: str, reason: str = ""):
    """
    Unified log call.
    level   : 'info' | 'warning' | 'error' | 'debug' | 'trade'
    message : Short action description
    reason  : Why this action was taken (stored in log for audit)
    """
    full_msg = message
    if reason:
        full_msg = f"{message}  ▶ REASON: {reason}"

    lv = level.lower()
    if lv in ("trade", "info"):
        logger.info(full_msg)
    elif lv == "warning":
        logger.warning(full_msg)
    elif lv == "error":
        logger.error(full_msg)
    elif lv == "debug":
        logger.debug(full_msg)
    else:
        logger.info(full_msg)


def get_recent_logs(n: int = 100) -> list[dict]:
    """Return the last N log lines as list of dicts for dashboard."""
    lines = []
    try:
        with open(config.LOG_FILE, "r", encoding="utf-8") as f:
            all_lines = f.readlines()
        for line in reversed(all_lines[-n:]):
            line = line.strip()
            if not line:
                continue
            parts = line.split(" | ", 2)
            if len(parts) == 3:
                lines.append({
                    "timestamp": parts[0],
                    "level":     parts[1].strip(),
                    "message":   parts[2],
                })
            else:
                lines.append({
                    "timestamp": "",
                    "level":     "INFO",
                    "message":   line,
                })
    except FileNotFoundError:
        pass
    return list(reversed(lines))
