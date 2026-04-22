# =============================================================================
# web/app.py — Flask Dashboard + REST API
# =============================================================================

import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from flask import Flask, render_template, jsonify, request
import config
from modules import state_manager as sm
from modules import order_manager as om
from modules.logger_module import get_recent_logs, log

app = Flask(__name__, template_folder="templates")
app.secret_key = config.SECRET_KEY

# Engine reference (set by main.py)
_engine = None

def set_engine(engine):
    global _engine
    _engine = engine


# ─── Pages ────────────────────────────────────────────────────────────────────

@app.route("/")
def dashboard():
    return render_template("dashboard.html")


# ─── API Endpoints ────────────────────────────────────────────────────────────

@app.route("/api/status")
def api_status():
    state      = sm.get_all()
    open_pos   = state.get("positions", {})
    closed     = state.get("closed_trades", [])
    spot_prices = state.get("spot_prices", {})

    # Enrich positions with current premium
    positions_list = []
    for tid, pos in open_pos.items():
        p = dict(pos)
        p["trade_id"] = tid
        positions_list.append(p)

    return jsonify({
        "mode":           state.get("mode", "PAPER"),
        "engine_running": state.get("engine_running", False),
        "spot_prices":    spot_prices,
        "positions":      positions_list,
        "closed_trades":  closed[-20:],      # Last 20 closed
        "total_pnl":      state.get("total_pnl", 0.0),
        "alerts":         state.get("alerts", []),
        "last_update":    state.get("last_update", ""),
        "rules":          state.get("rules", {}),
    })


@app.route("/api/logs")
def api_logs():
    n    = int(request.args.get("n", 50))
    logs = get_recent_logs(n)
    return jsonify({"logs": logs})


@app.route("/api/engine/start", methods=["POST"])
def api_start():
    if _engine is None:
        return jsonify({"success": False, "message": "Engine not initialized"}), 500
    if not sm.get("engine_running"):
        _engine.start()
        return jsonify({"success": True, "message": "Engine started"})
    return jsonify({"success": False, "message": "Already running"})


@app.route("/api/engine/stop", methods=["POST"])
def api_stop():
    if _engine and sm.get("engine_running"):
        _engine.stop()
        return jsonify({"success": True, "message": "Engine stopped"})
    return jsonify({"success": False, "message": "Engine not running"})


@app.route("/api/squareoff", methods=["POST"])
def api_squareoff():
    data   = request.get_json() or {}
    tid    = data.get("trade_id")
    spots  = sm.get("spot_prices") or {}

    if tid:
        positions = sm.get("positions")
        if tid not in positions:
            return jsonify({"success": False, "message": "Trade not found"})
        pos  = positions[tid]
        spot = spots.get(pos["instrument"], pos["entry_spot"])
        om.sell_call(tid, spot, "Manual square-off via dashboard")
        return jsonify({"success": True, "message": f"Squared off {tid}"})
    else:
        om.square_off_all("Manual EMERGENCY square-off via dashboard")
        return jsonify({"success": True, "message": "All positions squared off"})


@app.route("/api/toggle_mode", methods=["POST"])
def api_toggle_mode():
    new_mode = sm.toggle_mode()
    log("info", f"[Dashboard] Trading mode switched to {new_mode}.",
        "User toggled Paper/Live mode via dashboard.")
    sm.add_alert(f"⚙️ Mode switched to {new_mode}")
    return jsonify({"success": True, "mode": new_mode})


@app.route("/api/reload_rules", methods=["POST"])
def api_reload_rules():
    from modules import rule_parser as rp
    rules = rp.parse_rules()
    sm.set_value("rules", rules)
    log("info", "[Dashboard] Rules reloaded from Rule.txt.", "User triggered reload.")
    return jsonify({"success": True, "rules": rules})
