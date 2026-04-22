# =============================================================================
# modules/strategy_engine.py — Core Strategy Engine (v2 — CALL + PUT)
#
# CALL Entry: Spot falls within entry_zone ABOVE support → Buy ATM Call
#             Target = nearest resistance above | SL = support - sl_buffer
#
# PUT  Entry: Spot rises within entry_zone BELOW resistance → Buy ATM Put
#             Target = nearest support below   | SL = resistance + sl_buffer
#
# Bias field in Rule.txt controls which strategies are active per instrument:
#   Bias: CALL  → only call entries
#   Bias: PUT   → only put entries
#   Bias: BOTH  → both (default)
# =============================================================================

import threading
from datetime import datetime
import config
from modules.logger_module import log
from modules import state_manager as sm
from modules import market_data as md
from modules import rule_parser as rp
from modules import order_manager as om


class StrategyEngine:
    def __init__(self):
        self._thread   = None
        self._stop_evt = threading.Event()

    def start(self):
        if sm.get("engine_running"):
            log("warning", "[Engine] Already running.", "")
            return
        self._stop_evt.clear()
        self._thread = threading.Thread(target=self._loop, daemon=True)
        self._thread.start()
        sm.set_value("engine_running", True)
        log("info", "[Engine] Strategy engine STARTED.",
            f"Polling every {config.POLL_INTERVAL_SEC}s. Watching CALL + PUT setups.")

    def stop(self):
        self._stop_evt.set()
        sm.set_value("engine_running", False)
        log("info", "[Engine] Strategy engine STOPPED.", "Stop event set.")

    def is_running(self):
        return sm.get("engine_running")

    def _loop(self):
        log("info", "[Engine] Loop thread started.")
        while not self._stop_evt.is_set():
            try:
                rules = rp.parse_rules()
                sm.set_value("rules", rules)

                if not md.is_market_open():
                    log("debug", "[Engine] Market closed — waiting.")
                    self._stop_evt.wait(60)
                    continue

                spot_prices = {}
                for instr in config.INSTRUMENTS:
                    price = md.get_spot_price(instr)
                    if price:
                        spot_prices[instr] = price
                sm.set_value("spot_prices", spot_prices)

                self._monitor_positions(spot_prices)

                if not md.no_new_trades_time():
                    for instr, spot in spot_prices.items():
                        if instr in rules:
                            bias = rules[instr].get("bias", "BOTH").upper()
                            if bias in ("CALL", "BOTH"):
                                self._check_call_entry(instr, spot, rules[instr])
                            if bias in ("PUT", "BOTH"):
                                self._check_put_entry(instr, spot, rules[instr])
                else:
                    log("debug", "[Engine] Past 3:00 PM — no new trades.")

            except Exception as e:
                log("error", f"[Engine] Loop error: {e}", "Will retry next tick.")

            self._stop_evt.wait(config.POLL_INTERVAL_SEC)

        log("info", "[Engine] Loop exited.")

    # ── CALL Entry ────────────────────────────────────────────────────────────
    def _check_call_entry(self, instrument, spot, rule):
        cfg         = config.INSTRUMENTS[instrument]
        entry_zone  = cfg["entry_zone"]
        sl_buffer   = cfg["sl_buffer"]
        strike_step = cfg["strike_step"]

        nearest_sup = rp.nearest_support(spot, rule["support"])
        if nearest_sup is None:
            return
        gap = spot - nearest_sup
        if not (0 <= gap <= entry_zone):
            return

        open_pos = sm.get("positions")
        if any(p["instrument"]==instrument and p.get("type")=="CE"
               and abs(p.get("entry_spot",0) - nearest_sup) <= entry_zone
               for p in open_pos.values()):
            return
        if self._at_limit(instrument, open_pos):
            return

        strike      = rp.round_to_strike(spot, strike_step)
        target_spot = rp.nearest_resistance(spot, rule["resistance"])
        if target_spot is None:
            return
        stop_spot = nearest_sup - sl_buffer

        log("info",
            f"[Strategy] CALL SIGNAL | {instrument} | Spot:{spot:.0f} | "
            f"Support:{nearest_sup:.0f} | Gap:{gap:.0f}pts | "
            f"Strike:{strike}CE | Target:{target_spot:.0f} | SL:{stop_spot:.0f}",
            f"Spot {spot:.0f} within {entry_zone}pts above support {nearest_sup:.0f}. "
            f"Buying ATM Call. Target resistance {target_spot:.0f}. SL {stop_spot:.0f}.")
        om.buy_call(instrument, spot, strike, target_spot, stop_spot)

    # ── PUT Entry ─────────────────────────────────────────────────────────────
    def _check_put_entry(self, instrument, spot, rule):
        cfg         = config.INSTRUMENTS[instrument]
        entry_zone  = cfg["entry_zone"]
        sl_buffer   = cfg["sl_buffer"]
        strike_step = cfg["strike_step"]

        nearest_res = rp.nearest_resistance(spot, rule["resistance"])
        if nearest_res is None:
            return
        gap = nearest_res - spot   # distance below resistance
        if not (0 <= gap <= entry_zone):
            return

        open_pos = sm.get("positions")
        if any(p["instrument"]==instrument and p.get("type")=="PE"
               and abs(p.get("entry_spot",0) - nearest_res) <= entry_zone
               for p in open_pos.values()):
            return
        if self._at_limit(instrument, open_pos):
            return

        strike      = rp.round_to_strike(spot, strike_step)
        target_spot = rp.nearest_support(spot, rule["support"])
        if target_spot is None:
            return
        stop_spot = nearest_res + sl_buffer   # SL above resistance for PUT

        log("info",
            f"[Strategy] PUT SIGNAL | {instrument} | Spot:{spot:.0f} | "
            f"Resistance:{nearest_res:.0f} | Gap:{gap:.0f}pts | "
            f"Strike:{strike}PE | Target:{target_spot:.0f} | SL:{stop_spot:.0f}",
            f"Spot {spot:.0f} within {entry_zone}pts BELOW resistance {nearest_res:.0f}. "
            f"Rejection zone — buying ATM Put. Target support {target_spot:.0f}. "
            f"SL if spot breaks above {stop_spot:.0f}.")
        om.buy_put(instrument, spot, strike, target_spot, stop_spot)

    # ── Monitor ───────────────────────────────────────────────────────────────
    def _monitor_positions(self, spot_prices):
        open_pos = sm.get("positions")
        if not open_pos:
            return

        for trade_id, pos in list(open_pos.items()):
            instrument = pos["instrument"]
            spot = spot_prices.get(instrument)
            if spot is None:
                continue

            strike        = pos["strike"]
            opt_type      = pos.get("type", "CE")
            target_spot   = pos["target_spot"]
            stop_spot     = pos["stop_spot"]
            entry_premium = pos["entry_premium"]

            current_prem = md.estimate_option_premium(spot, strike, instrument, opt_type)
            pnl = round((current_prem - entry_premium) * pos["lot_size"] * pos["lots"], 2)
            sm.update_position(trade_id, {"current_pnl": pnl, "current_premium": current_prem})

            log("debug", f"[Monitor] {trade_id}({opt_type}) Spot:{spot:.0f} "
                f"Prem:{current_prem:.0f} P&L:₹{pnl:.0f}")

            # Target hit
            if opt_type == "CE" and spot >= target_spot:
                log("info", f"[Monitor] TARGET HIT {trade_id} | CE spot {spot:.0f} >= {target_spot:.0f}",
                    f"CALL target resistance reached. Exiting for profit.")
                om.sell_option(trade_id, spot, f"CALL target hit @ {spot:.0f}")
                continue
            if opt_type == "PE" and spot <= target_spot:
                log("info", f"[Monitor] TARGET HIT {trade_id} | PE spot {spot:.0f} <= {target_spot:.0f}",
                    f"PUT target support reached. Exiting for profit.")
                om.sell_option(trade_id, spot, f"PUT target hit @ {spot:.0f}")
                continue

            # SL hit
            if opt_type == "CE" and spot <= stop_spot:
                log("warning", f"[Monitor] SL HIT {trade_id} | CE spot {spot:.0f} <= {stop_spot:.0f}",
                    f"CALL SL — support broken. Exiting to limit loss.")
                om.sell_option(trade_id, spot, f"CALL SL hit @ {spot:.0f}")
                continue
            if opt_type == "PE" and spot >= stop_spot:
                log("warning", f"[Monitor] SL HIT {trade_id} | PE spot {spot:.0f} >= {stop_spot:.0f}",
                    f"PUT SL — resistance broken upward. Exiting to limit loss.")
                om.sell_option(trade_id, spot, f"PUT SL hit @ {spot:.0f}")
                continue

            # Premium decay SL
            sl_prem = entry_premium * (1 - config.SL_PREMIUM_PCT / 100)
            if current_prem <= sl_prem:
                log("warning", f"[Monitor] PREMIUM SL {trade_id} | {current_prem:.0f} <= {sl_prem:.0f}",
                    f"Premium dropped {config.SL_PREMIUM_PCT}% from entry. Protecting capital.")
                om.sell_option(trade_id, spot,
                               f"Premium SL — dropped {config.SL_PREMIUM_PCT}% from ₹{entry_premium:.0f}")

    def _at_limit(self, instrument, open_pos):
        count = sum(1 for p in open_pos.values() if p["instrument"] == instrument)
        if count >= config.MAX_ACTIVE_TRADES:
            return True
        return False
