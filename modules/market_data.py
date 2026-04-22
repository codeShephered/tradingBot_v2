# =============================================================================
# modules/market_data.py — Market Data Feed
# Paper mode  → yfinance (delayed ~15min, real indices)
# Live mode   → Zerodha Kite Connect WebSocket / REST
# =============================================================================

from datetime import datetime
import yfinance as yf
import config
from modules.logger_module import log
from modules import state_manager as sm


# ─── Paper Mode ───────────────────────────────────────────────────────────────

def fetch_spot_paper(instrument: str) -> float | None:
    """
    Fetch spot price from yfinance for paper trading.
    Uses 1-minute interval, latest close.
    """
    sym = config.INSTRUMENTS[instrument]["spot_symbol"]
    try:
        ticker = yf.Ticker(sym)
        hist   = ticker.history(period="1d", interval="1m")
        if hist.empty:
            log("warning", f"[MarketData] No data from yfinance for {sym}",
                "Market may be closed or symbol incorrect.")
            return None
        price = float(hist["Close"].iloc[-1])
        log("debug", f"[MarketData][PAPER] {instrument} spot = {price:.2f}")
        return price
    except Exception as e:
        log("error", f"[MarketData] yfinance fetch error for {instrument}: {e}",
            "Check internet connection or yfinance library.")
        return None


def estimate_option_premium(spot: float, strike: int, instrument: str,
                             side: str = "CE") -> float:
    """
    Simple ATM option premium estimator for paper trading.
    CE: gains value when spot > strike
    PE: gains value when spot < strike
    """
    if side == "CE":
        intrinsic = max(0.0, spot - strike)
    else:  # PE
        intrinsic = max(0.0, strike - spot)

    base_tv  = config.PAPER_ENTRY_PREMIUM.get(instrument, 100)
    time_val = base_tv * (1 - min(1, abs(spot - strike) / (strike * 0.01)))
    premium  = round(intrinsic + max(20, time_val), 2)
    return premium


# ─── Live Mode (Zerodha Kite) ─────────────────────────────────────────────────

def fetch_spot_live(instrument: str) -> float | None:
    """
    Fetch spot price via Zerodha Kite Connect REST API.
    Requires KITE_API_KEY, KITE_API_SECRET, KITE_ACCESS_TOKEN in config.
    """
    try:
        from kiteconnect import KiteConnect
        kite = KiteConnect(api_key=config.KITE_API_KEY)
        kite.set_access_token(config.KITE_ACCESS_TOKEN)

        instr_map = {
            "NIFTY":     "NSE:NIFTY 50",
            "BANKNIFTY": "NSE:NIFTY BANK",
        }
        symbol = instr_map.get(instrument)
        if not symbol:
            return None

        quote  = kite.quote([symbol])
        price  = quote[symbol]["last_price"]
        log("debug", f"[MarketData][LIVE] {instrument} spot = {price:.2f}")
        return float(price)
    except ImportError:
        log("error", "[MarketData] kiteconnect not installed.",
            "Run: pip install kiteconnect")
        return None
    except Exception as e:
        log("error", f"[MarketData][LIVE] Kite fetch error: {e}",
            "Check API credentials and connectivity.")
        return None


def get_option_ltp_live(instrument: str, strike: int, expiry: str,
                         side: str = "CE") -> float | None:
    """
    Fetch live option LTP from Kite.
    expiry format: "DDMMMYY" e.g. "24APR25"
    """
    try:
        from kiteconnect import KiteConnect
        kite = KiteConnect(api_key=config.KITE_API_KEY)
        kite.set_access_token(config.KITE_ACCESS_TOKEN)

        kite_sym = config.INSTRUMENTS[instrument]["kite_symbol"]
        tradingsymbol = f"{kite_sym}{expiry}{strike}{side}"
        nfo_sym  = f"NFO:{tradingsymbol}"
        quote    = kite.quote([nfo_sym])
        ltp      = quote[nfo_sym]["last_price"]
        return float(ltp)
    except Exception as e:
        log("error", f"[MarketData][LIVE] Option LTP fetch error: {e}", "")
        return None


# ─── Unified API ──────────────────────────────────────────────────────────────

def get_spot_price(instrument: str) -> float | None:
    mode = sm.get("mode")
    if mode == "LIVE":
        return fetch_spot_live(instrument)
    else:
        return fetch_spot_paper(instrument)


def is_market_open() -> bool:
    now = datetime.now()
    if now.weekday() >= 5:      # Saturday / Sunday
        return False
    h, m = now.hour, now.minute
    open_min  = config.MARKET_OPEN_H  * 60 + config.MARKET_OPEN_M
    close_min = config.MARKET_CLOSE_H * 60 + config.MARKET_CLOSE_M
    curr_min  = h * 60 + m
    return open_min <= curr_min <= close_min


def no_new_trades_time() -> bool:
    now = datetime.now()
    curr_min = now.hour * 60 + now.minute
    cutoff   = config.NO_NEW_TRADE_H * 60 + config.NO_NEW_TRADE_M
    return curr_min >= cutoff


def get_weekly_expiry() -> str:
    """Get nearest Thursday expiry string in DDMMMYY format for Kite."""
    from datetime import timedelta
    today = datetime.today()
    days_ahead = (3 - today.weekday()) % 7   # 3 = Thursday
    expiry = today + timedelta(days=days_ahead)
    return expiry.strftime("%d%b%y").upper()
