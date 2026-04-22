# =============================================================================
# modules/order_manager.py — Order Placement (Paper & Live)
# =============================================================================

import uuid
from datetime import datetime
import config
from modules.logger_module import log
from modules import state_manager as sm
from modules import market_data as md


# ─── Paper Order Engine ───────────────────────────────────────────────────────

def paper_buy_call(instrument: str, spot: float, strike: int,
                   target_spot: float, stop_spot: float, lots: int = 1) -> str | None:
    """
    Simulate a BUY CALL order for paper trading.
    Returns trade_id if successful.
    """
    premium   = md.estimate_option_premium(spot, strike, instrument, "CE")
    lot_size  = config.INSTRUMENTS[instrument]["lot_size"]
    trade_id  = f"{instrument}_{strike}CE_{uuid.uuid4().hex[:6].upper()}"
    expiry    = md.get_weekly_expiry()

    position = {
        "trade_id":      trade_id,
        "instrument":    instrument,
        "type":          "CE",
        "strike":        strike,
        "expiry":        expiry,
        "entry_time":    datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "entry_spot":    spot,
        "entry_premium": premium,
        "target_spot":   target_spot,
        "stop_spot":     stop_spot,
        "lot_size":      lot_size,
        "lots":          lots,
        "mode":          "PAPER",
        "status":        "OPEN",
        "current_pnl":   0.0,
    }

    sm.add_position(trade_id, position)
    log("trade",
        f"[ORDER][PAPER] BUY {instrument}{strike}CE | Expiry:{expiry} | "
        f"Spot:{spot:.0f} | Premium:₹{premium:.0f} | Lots:{lots} | "
        f"Target Spot:{target_spot:.0f} | SL Spot:{stop_spot:.0f}",
        f"Spot {spot:.0f} is within entry zone of support. "
        f"Buying ATM call at strike {strike} with estimated premium ₹{premium:.0f}.")
    sm.add_alert(f"📈 BUY {instrument}{strike}CE @ ₹{premium:.0f} (PAPER)")
    return trade_id


def paper_sell_call(trade_id: str, exit_spot: float, reason: str) -> float:
    """
    Simulate squaring off a CALL position.
    Returns exit premium.
    """
    positions = sm.get("positions")
    if trade_id not in positions:
        log("warning", f"[ORDER][PAPER] Trade {trade_id} not found to square off.", "")
        return 0.0

    pos          = positions[trade_id]
    exit_premium = md.estimate_option_premium(
        exit_spot, pos["strike"], pos["instrument"], "CE"
    )
    pnl = round((exit_premium - pos["entry_premium"]) * pos["lot_size"] * pos["lots"], 2)

    sm.close_position(trade_id, exit_premium, reason)

    sign = "+" if pnl >= 0 else ""
    log("trade",
        f"[ORDER][PAPER] SELL {pos['instrument']}{pos['strike']}CE | "
        f"ExitSpot:{exit_spot:.0f} | ExitPremium:₹{exit_premium:.0f} | "
        f"P&L:{sign}₹{pnl:.0f}",
        reason)
    sm.add_alert(f"{'✅' if pnl>=0 else '❌'} SELL {pos['instrument']}{pos['strike']}CE "
                 f"| P&L: {sign}₹{pnl:.0f} | {reason}")
    return exit_premium


# ─── Live Order Engine (Zerodha Kite) ─────────────────────────────────────────

def live_buy_call(instrument: str, spot: float, strike: int,
                  target_spot: float, stop_spot: float, lots: int = 1) -> str | None:
    """Place an actual BUY order via Kite Connect."""
    try:
        from kiteconnect import KiteConnect
        kite     = KiteConnect(api_key=config.KITE_API_KEY)
        kite.set_access_token(config.KITE_ACCESS_TOKEN)

        expiry      = md.get_weekly_expiry()
        kite_sym    = config.INSTRUMENTS[instrument]["kite_symbol"]
        tradingsym  = f"{kite_sym}{expiry}{strike}CE"
        lot_size    = config.INSTRUMENTS[instrument]["lot_size"]
        quantity    = lot_size * lots

        order_id = kite.place_order(
            variety     = kite.VARIETY_REGULAR,
            exchange    = config.INSTRUMENTS[instrument]["segment"],
            tradingsymbol = tradingsym,
            transaction_type = kite.TRANSACTION_TYPE_BUY,
            quantity    = quantity,
            product     = kite.PRODUCT_MIS,
            order_type  = kite.ORDER_TYPE_MARKET,
        )

        # Fetch LTP for premium
        premium = md.get_option_ltp_live(instrument, strike, expiry, "CE") or 0

        trade_id = f"{instrument}_{strike}CE_{order_id}"
        position = {
            "trade_id":      trade_id,
            "kite_order_id": order_id,
            "instrument":    instrument,
            "type":          "CE",
            "strike":        strike,
            "expiry":        expiry,
            "tradingsymbol": tradingsym,
            "entry_time":    datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "entry_spot":    spot,
            "entry_premium": premium,
            "target_spot":   target_spot,
            "stop_spot":     stop_spot,
            "lot_size":      lot_size,
            "lots":          lots,
            "mode":          "LIVE",
            "status":        "OPEN",
            "current_pnl":   0.0,
        }

        sm.add_position(trade_id, position)
        log("trade",
            f"[ORDER][LIVE] BUY {tradingsym} | OrderID:{order_id} | "
            f"Spot:{spot:.0f} | Premium:~₹{premium:.0f} | Qty:{quantity}",
            f"Spot {spot:.0f} within entry zone of support. Market BUY placed.")
        sm.add_alert(f"📈 LIVE BUY {tradingsym} OrderID:{order_id}")
        return trade_id

    except ImportError:
        log("error", "[ORDER][LIVE] kiteconnect not installed.", "pip install kiteconnect")
    except Exception as e:
        log("error", f"[ORDER][LIVE] BUY order failed: {e}", "Check Kite credentials.")
    return None


def live_sell_call(trade_id: str, reason: str) -> bool:
    """Place a SELL (square-off) order via Kite Connect."""
    positions = sm.get("positions")
    if trade_id not in positions:
        return False
    pos = positions[trade_id]

    try:
        from kiteconnect import KiteConnect
        kite = KiteConnect(api_key=config.KITE_API_KEY)
        kite.set_access_token(config.KITE_ACCESS_TOKEN)

        lot_size = pos["lot_size"]
        quantity = lot_size * pos["lots"]

        order_id = kite.place_order(
            variety      = kite.VARIETY_REGULAR,
            exchange     = config.INSTRUMENTS[pos["instrument"]]["segment"],
            tradingsymbol = pos["tradingsymbol"],
            transaction_type = kite.TRANSACTION_TYPE_SELL,
            quantity     = quantity,
            product      = kite.PRODUCT_MIS,
            order_type   = kite.ORDER_TYPE_MARKET,
        )

        exit_premium = md.get_option_ltp_live(
            pos["instrument"], pos["strike"], pos["expiry"], "CE"
        ) or pos["entry_premium"]

        sm.close_position(trade_id, exit_premium, reason)
        log("trade",
            f"[ORDER][LIVE] SELL {pos['tradingsymbol']} | OrderID:{order_id} | "
            f"ExitPremium:~₹{exit_premium:.0f}",
            reason)
        sm.add_alert(f"✅ LIVE SELL {pos['tradingsymbol']} | {reason}")
        return True

    except Exception as e:
        log("error", f"[ORDER][LIVE] SELL order failed: {e}", "Manual intervention needed.")
        return False


# ─── Paper PUT buy/sell ───────────────────────────────────────────────────────

def paper_buy_put(instrument: str, spot: float, strike: int,
                  target_spot: float, stop_spot: float, lots: int = 1) -> str | None:
    """Simulate a BUY PUT order for paper trading."""
    premium   = md.estimate_option_premium(spot, strike, instrument, "PE")
    lot_size  = config.INSTRUMENTS[instrument]["lot_size"]
    trade_id  = f"{instrument}_{strike}PE_{uuid.uuid4().hex[:6].upper()}"
    expiry    = md.get_weekly_expiry()

    position = {
        "trade_id":      trade_id,
        "instrument":    instrument,
        "type":          "PE",
        "strike":        strike,
        "expiry":        expiry,
        "entry_time":    datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "entry_spot":    spot,
        "entry_premium": premium,
        "target_spot":   target_spot,   # For PUT: target is BELOW entry
        "stop_spot":     stop_spot,     # For PUT: SL is ABOVE entry
        "lot_size":      lot_size,
        "lots":          lots,
        "mode":          "PAPER",
        "status":        "OPEN",
        "current_pnl":   0.0,
        "direction":     "PUT",
    }

    sm.add_position(trade_id, position)
    log("trade",
        f"[ORDER][PAPER] BUY {instrument}{strike}PE | Expiry:{expiry} | "
        f"Spot:{spot:.0f} | Premium:₹{premium:.0f} | Lots:{lots} | "
        f"Target Spot:{target_spot:.0f} | SL Spot:{stop_spot:.0f}",
        f"Spot {spot:.0f} rejected resistance. "
        f"Buying ATM PUT at strike {strike} with estimated premium ₹{premium:.0f}. "
        f"Target: {target_spot:.0f} | SL: {stop_spot:.0f}")
    sm.add_alert(f"📉 BUY {instrument}{strike}PE @ ₹{premium:.0f} (PAPER)")
    return trade_id


def paper_sell_put(trade_id: str, exit_spot: float, reason: str) -> float:
    """Simulate squaring off a PUT position."""
    positions = sm.get("positions")
    if trade_id not in positions:
        return 0.0

    pos          = positions[trade_id]
    exit_premium = md.estimate_option_premium(
        exit_spot, pos["strike"], pos["instrument"], "PE"
    )
    pnl = round((exit_premium - pos["entry_premium"]) * pos["lot_size"] * pos["lots"], 2)

    sm.close_position(trade_id, exit_premium, reason)
    sign = "+" if pnl >= 0 else ""
    log("trade",
        f"[ORDER][PAPER] SELL {pos['instrument']}{pos['strike']}PE | "
        f"ExitSpot:{exit_spot:.0f} | ExitPremium:₹{exit_premium:.0f} | "
        f"P&L:{sign}₹{pnl:.0f}",
        reason)
    sm.add_alert(f"{'✅' if pnl>=0 else '❌'} SELL {pos['instrument']}{pos['strike']}PE "
                 f"| P&L: {sign}₹{pnl:.0f} | {reason}")
    return exit_premium


# ─── Live PUT order (Kite) ────────────────────────────────────────────────────

def live_buy_put(instrument: str, spot: float, strike: int,
                 target_spot: float, stop_spot: float, lots: int = 1) -> str | None:
    """Place a BUY PUT order via Kite Connect."""
    try:
        from kiteconnect import KiteConnect
        kite = KiteConnect(api_key=config.KITE_API_KEY)
        kite.set_access_token(config.KITE_ACCESS_TOKEN)

        expiry      = md.get_weekly_expiry()
        kite_sym    = config.INSTRUMENTS[instrument]["kite_symbol"]
        tradingsym  = f"{kite_sym}{expiry}{strike}PE"
        lot_size    = config.INSTRUMENTS[instrument]["lot_size"]
        quantity    = lot_size * lots

        order_id = kite.place_order(
            variety          = kite.VARIETY_REGULAR,
            exchange         = config.INSTRUMENTS[instrument]["segment"],
            tradingsymbol    = tradingsym,
            transaction_type = kite.TRANSACTION_TYPE_BUY,
            quantity         = quantity,
            product          = kite.PRODUCT_MIS,
            order_type       = kite.ORDER_TYPE_MARKET,
        )

        premium  = md.get_option_ltp_live(instrument, strike, expiry, "PE") or 0
        trade_id = f"{instrument}_{strike}PE_{order_id}"

        position = {
            "trade_id":      trade_id,
            "kite_order_id": order_id,
            "instrument":    instrument,
            "type":          "PE",
            "strike":        strike,
            "expiry":        expiry,
            "tradingsymbol": tradingsym,
            "entry_time":    datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "entry_spot":    spot,
            "entry_premium": premium,
            "target_spot":   target_spot,
            "stop_spot":     stop_spot,
            "lot_size":      lot_size,
            "lots":          lots,
            "mode":          "LIVE",
            "status":        "OPEN",
            "current_pnl":   0.0,
            "direction":     "PUT",
        }

        sm.add_position(trade_id, position)
        log("trade",
            f"[ORDER][LIVE] BUY {tradingsym} | OrderID:{order_id} | "
            f"Spot:{spot:.0f} | Premium:~₹{premium:.0f} | Qty:{quantity}",
            f"Spot {spot:.0f} rejected resistance. Market BUY PUT placed.")
        sm.add_alert(f"📉 LIVE BUY {tradingsym} OrderID:{order_id}")
        return trade_id

    except ImportError:
        log("error", "[ORDER][LIVE] kiteconnect not installed.", "pip install kiteconnect")
    except Exception as e:
        log("error", f"[ORDER][LIVE] BUY PUT order failed: {e}", "Check Kite credentials.")
    return None


# ─── Unified API ──────────────────────────────────────────────────────────────

def buy_call(instrument: str, spot: float, strike: int,
             target_spot: float, stop_spot: float, lots: int = 1) -> str | None:
    mode = sm.get("mode")
    if mode == "LIVE":
        return live_buy_call(instrument, spot, strike, target_spot, stop_spot, lots)
    return paper_buy_call(instrument, spot, strike, target_spot, stop_spot, lots)


def buy_put(instrument: str, spot: float, strike: int,
            target_spot: float, stop_spot: float, lots: int = 1) -> str | None:
    mode = sm.get("mode")
    if mode == "LIVE":
        return live_buy_put(instrument, spot, strike, target_spot, stop_spot, lots)
    return paper_buy_put(instrument, spot, strike, target_spot, stop_spot, lots)


def sell_option(trade_id: str, exit_spot: float, reason: str):
    """Unified exit — works for both CE and PE."""
    mode      = sm.get("mode")
    positions = sm.get("positions")
    if trade_id not in positions:
        return
    opt_type = positions[trade_id].get("type", "CE")

    if mode == "LIVE":
        live_sell_call(trade_id, reason)    # Kite sell works for both CE/PE
    else:
        if opt_type == "PE":
            paper_sell_put(trade_id, exit_spot, reason)
        else:
            paper_sell_call(trade_id, exit_spot, reason)


# Keep backward-compat alias
def sell_call(trade_id: str, exit_spot: float, reason: str):
    sell_option(trade_id, exit_spot, reason)


def square_off_all(reason: str = "Manual square-off by user"):
    """Emergency: close all open positions immediately."""
    positions = sm.get("positions")
    if not positions:
        log("info", "[ORDER] Square-off requested but no open positions.", "")
        return
    spots = sm.get("spot_prices") or {}
    for trade_id in list(positions.keys()):
        pos  = positions[trade_id]
        spot = spots.get(pos["instrument"], pos["entry_spot"])
        log("warning", f"[ORDER] Squaring off {trade_id}", reason)
        sell_option(trade_id, spot, reason)
