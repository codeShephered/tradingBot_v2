# =============================================================================
# config.py — Central Configuration
# AlgoTrader India | Indian Options Trading System
# =============================================================================

import os

# ─── Paths ────────────────────────────────────────────────────────────────────
BASE_DIR        = os.path.dirname(os.path.abspath(__file__))
RULE_FILE       = os.path.join(BASE_DIR, "Rule.txt")
LOG_FILE        = os.path.join(BASE_DIR, "logs", "trades.log")
STATE_FILE      = os.path.join(BASE_DIR, "logs", "state.json")

# ─── Market Hours (IST) ───────────────────────────────────────────────────────
MARKET_OPEN_H   = 9
MARKET_OPEN_M   = 15
MARKET_CLOSE_H  = 15
MARKET_CLOSE_M  = 30
NO_NEW_TRADE_H  = 15   # No fresh entries after 3:00 PM
NO_NEW_TRADE_M  = 0

# ─── Instrument Settings ──────────────────────────────────────────────────────
INSTRUMENTS = {
    "NIFTY": {
        "spot_symbol":   "^NSEI",         # yfinance symbol
        "lot_size":      25,
        "strike_step":   50,              # Round to nearest 50
        "entry_zone":    60,              # Buy call when spot is within 60pts of support
        "sl_buffer":     40,              # SL = support - sl_buffer (in spot points)
        "segment":       "NFO",           # Live trading segment
        "kite_symbol":   "NIFTY",
    },
    "BANKNIFTY": {
        "spot_symbol":   "^NSEBANK",
        "lot_size":      15,
        "strike_step":   100,
        "entry_zone":    80,
        "sl_buffer":     60,
        "segment":       "NFO",
        "kite_symbol":   "BANKNIFTY",
    },
}

# ─── Strategy Settings ────────────────────────────────────────────────────────
POLL_INTERVAL_SEC   = 30    # How often to check prices (seconds)
MAX_ACTIVE_TRADES   = 2     # Max simultaneous open positions per instrument
SL_PREMIUM_PCT      = 40    # Stop loss at 40% drop in premium (paper trade backup)
PAPER_ENTRY_PREMIUM = {     # Simulated flat entry premium if live data unavailable
    "NIFTY":     120,
    "BANKNIFTY": 200,
}

# ─── Zerodha Kite Connect (Live Trading) ─────────────────────────────────────
# Fill these in for LIVE mode. Leave blank for PAPER trading.
KITE_API_KEY        = ""
KITE_API_SECRET     = ""
KITE_ACCESS_TOKEN   = ""    # Generate via KiteConnect login flow

# ─── Flask Dashboard ─────────────────────────────────────────────────────────
DASHBOARD_HOST      = "127.0.0.1"
DASHBOARD_PORT      = 5050
SECRET_KEY          = "algo_trader_secret_2024"
