# =============================================================================
# modules/state_manager.py — Shared State (Thread-safe)
# =============================================================================

import json
import threading
import os
from datetime import datetime
import config

_lock = threading.Lock()

# ─── In-memory state ──────────────────────────────────────────────────────────
_state = {
    "mode":            "PAPER",         # "PAPER" | "LIVE"
    "engine_running":  False,
    "positions":       {},              # { trade_id: position_dict }
    "closed_trades":   [],              # list of closed trade dicts
    "spot_prices":     {},              # { "NIFTY": 24300.5, "BANKNIFTY": 56500.0 }
    "total_pnl":       0.0,
    "last_update":     "",
    "rules":           {},              # Parsed from Rule.txt
    "alerts":          [],              # Recent alert messages
}


def get(key: str):
    with _lock:
        return _state.get(key)


def set_value(key: str, value):
    with _lock:
        _state[key] = value
        _state["last_update"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    _persist()


def get_all() -> dict:
    with _lock:
        return json.loads(json.dumps(_state))   # deep copy


def add_position(trade_id: str, position: dict):
    with _lock:
        _state["positions"][trade_id] = position
        _state["last_update"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    _persist()


def update_position(trade_id: str, updates: dict):
    with _lock:
        if trade_id in _state["positions"]:
            _state["positions"][trade_id].update(updates)
            _state["last_update"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    _persist()


def close_position(trade_id: str, exit_price: float, reason: str):
    with _lock:
        if trade_id not in _state["positions"]:
            return
        pos = _state["positions"].pop(trade_id)
        pos["exit_premium"] = exit_price
        pos["exit_time"]    = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        pos["exit_reason"]  = reason
        pos["pnl"]          = round(
            (exit_price - pos["entry_premium"]) * pos["lot_size"] * pos.get("lots", 1), 2
        )
        _state["closed_trades"].append(pos)
        _state["total_pnl"]   = round(
            sum(t.get("pnl", 0) for t in _state["closed_trades"]), 2
        )
        _state["last_update"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    _persist()


def add_alert(msg: str):
    with _lock:
        ts = datetime.now().strftime("%H:%M:%S")
        _state["alerts"].insert(0, f"[{ts}] {msg}")
        _state["alerts"] = _state["alerts"][:20]   # Keep last 20


def toggle_mode() -> str:
    with _lock:
        _state["mode"] = "LIVE" if _state["mode"] == "PAPER" else "PAPER"
        mode = _state["mode"]
    _persist()
    return mode


def _persist():
    """Save state snapshot to disk for crash recovery."""
    try:
        os.makedirs(os.path.dirname(config.STATE_FILE), exist_ok=True)
        with _lock:
            snapshot = {k: v for k, v in _state.items()
                        if k not in ("engine_running",)}
        with open(config.STATE_FILE, "w") as f:
            json.dump(snapshot, f, indent=2)
    except Exception:
        pass


def load_from_disk():
    """Restore state from last session if available."""
    try:
        if os.path.exists(config.STATE_FILE):
            with open(config.STATE_FILE, "r") as f:
                saved = json.load(f)
            with _lock:
                for k in ("mode", "closed_trades", "total_pnl", "rules"):
                    if k in saved:
                        _state[k] = saved[k]
    except Exception:
        pass
