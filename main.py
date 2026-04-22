#!/usr/bin/env python3
# =============================================================================
# main.py — AlgoTrader India — Entry Point
# Usage: python main.py
# Then open: http://127.0.0.1:5050
# =============================================================================

import sys
import os
import threading

# Add project root to path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import config
from modules.logger_module  import log
from modules                import state_manager as sm
from modules.rule_parser    import parse_rules
from modules.strategy_engine import StrategyEngine
from web.app                 import app, set_engine


def banner():
    print("""
╔══════════════════════════════════════════════════════╗
║       AlgoTrader India — Options Trading System      ║
║       Mode: PAPER  |  Dashboard: http://127.0.0.1:{:4d} ║
╚══════════════════════════════════════════════════════╝
""".format(config.DASHBOARD_PORT))


def main():
    banner()

    # ── Load persisted state ─────────────────────────────────────────
    sm.load_from_disk()

    # ── Parse rules ──────────────────────────────────────────────────
    rules = parse_rules()
    sm.set_value("rules", rules)

    if not rules:
        log("warning",
            "[Main] No valid rules found in Rule.txt — engine will not place trades.",
            "Edit Rule.txt with valid NIFTY and BANK NIFTY levels and restart.")

    # ── Create strategy engine ───────────────────────────────────────
    engine = StrategyEngine()
    set_engine(engine)

    # ── Auto-start engine ────────────────────────────────────────────
    # Comment out the next line if you prefer to start from dashboard.
    engine.start()

    # ── Start Flask dashboard ────────────────────────────────────────
    log("info",
        f"[Main] Dashboard starting at http://{config.DASHBOARD_HOST}:{config.DASHBOARD_PORT}",
        "Open this URL in your browser to monitor the system.")

    print(f"\n  ✅ Open your browser → http://{config.DASHBOARD_HOST}:{config.DASHBOARD_PORT}\n")

    app.run(
        host   = config.DASHBOARD_HOST,
        port   = config.DASHBOARD_PORT,
        debug  = False,
        use_reloader = False,   # Must be False — we manage threads manually
    )


if __name__ == "__main__":
    main()
