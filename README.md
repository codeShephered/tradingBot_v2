# AlgoTrader India — Options Trading System

A modular, rule-based Python trading system for Indian markets (NIFTY & BANK NIFTY options).  
Supports **Paper Trading** (default) and **Live Trading** via Zerodha Kite Connect.

---

## 📁 Project Structure

```
AlgoTrader_India/
├── main.py                    ← Entry point — run this
├── config.py                  ← All settings (ports, thresholds, API keys)
├── Rule.txt                   ← YOUR trading rules (edit this daily)
├── requirements.txt
├── modules/
│   ├── rule_parser.py         ← Reads Rule.txt
│   ├── market_data.py         ← Fetches spot prices (yfinance / Kite)
│   ├── strategy_engine.py     ← Core strategy logic
│   ├── order_manager.py       ← Places paper/live orders
│   ├── logger_module.py       ← Timestamped logging
│   └── state_manager.py       ← Thread-safe shared state
├── web/
│   ├── app.py                 ← Flask REST API
│   └── templates/
│       └── dashboard.html     ← Browser dashboard
├── logs/
│   ├── trades.log             ← Every action with timestamp + reason
│   └── state.json             ← Session state (auto-saved)
├── install_windows.bat
├── install_linux_mac.sh
├── start_windows.bat
└── start_linux_mac.sh
```

---

## 🚀 Installation

### Requirements
- Python 3.10 or higher
- Internet connection (for yfinance data in paper mode)

---

### Windows

```batch
1. Double-click:  install_windows.bat
2. Then run:      start_windows.bat
3. Browser opens: http://127.0.0.1:5050
```

---

### Linux / macOS

```bash
chmod +x install_linux_mac.sh start_linux_mac.sh
./install_linux_mac.sh
./start_linux_mac.sh
```

---

### Manual (any OS)

```bash
python3 -m venv venv
source venv/bin/activate          # Windows: venv\Scripts\activate
pip install -r requirements.txt
mkdir -p logs
python3 main.py
```

Then open: **http://127.0.0.1:5050**

---

## 📋 How to Use Rule.txt

Edit `Rule.txt` every morning before market open with your levels:

```
NIFTY SPOT:
Support level: 24250 , 24180, 24100
Resistance level: 24390, 24450, 24530

BANK NIFTY SPOT:
Support level:  56400, 56250, 56080
Resistance level:  56720, 56900, 57060
```

**Rules:**
- Levels are comma-separated
- Support = where you expect price to bounce
- Resistance = targets for the call option

After editing, click **"↻ Reload"** in the Rules card on the dashboard (no restart needed).

---

## 📈 Strategy Logic

| Step | Action |
|------|--------|
| 1 | Read support/resistance from `Rule.txt` |
| 2 | Fetch NIFTY and BANK NIFTY spot prices every 30 seconds |
| 3 | **Entry**: When spot is within `entry_zone` pts ABOVE a support level → BUY ATM CALL |
| 4 | Strike = spot rounded to nearest 50 (NIFTY) or 100 (BANK NIFTY) |
| 5 | **Target**: Nearest resistance level above entry spot |
| 6 | **Stop Loss**: `support - sl_buffer` points (set in config.py) |
| 7 | **Secondary SL**: If option premium drops 40% from entry |
| 8 | No new trades after 3:00 PM IST |
| 9 | Engine stops tracking expired positions automatically |

---

## 🖥️ Dashboard Features

| Feature | Description |
|---------|-------------|
| **Live Spot Prices** | NIFTY and BANK NIFTY with S/R levels highlighted |
| **Open Positions** | Real-time P&L, premium, target, SL per trade |
| **Closed Trades** | History with entry/exit premium and reason |
| **▶ Start / ⏹ Stop** | Start or stop the trading engine |
| **🛑 SQUARE OFF ALL** | Emergency button — closes all positions immediately |
| **Exit (per trade)** | Manual close a single position |
| **PAPER / LIVE toggle** | Switch modes (confirmation required for LIVE) |
| **Trade Log** | Every action logged with timestamp and reasoning |
| **Alerts Panel** | Real-time trade alerts |

---

## ⚙️ Configuration (config.py)

| Setting | Default | Description |
|---------|---------|-------------|
| `POLL_INTERVAL_SEC` | 30 | How often to check prices |
| `INSTRUMENTS["NIFTY"]["entry_zone"]` | 60 | Entry trigger range above support |
| `INSTRUMENTS["NIFTY"]["sl_buffer"]` | 40 | SL = support minus this many points |
| `SL_PREMIUM_PCT` | 40 | Premium-based SL percentage |
| `MAX_ACTIVE_TRADES` | 2 | Max open positions per instrument |
| `DASHBOARD_PORT` | 5050 | Change if port is busy |

---

## 🔴 Live Trading Setup (Zerodha Kite)

1. Open account at [zerodha.com](https://zerodha.com)
2. Get Kite Connect API access at [kite.trade](https://kite.trade)
3. In `requirements.txt`: uncomment `kiteconnect>=4.2.0`
4. Run: `pip install kiteconnect`
5. In `config.py`, fill in:
   ```python
   KITE_API_KEY    = "your_api_key"
   KITE_API_SECRET = "your_api_secret"
   KITE_ACCESS_TOKEN = "generated_daily_token"
   ```
6. Generate `KITE_ACCESS_TOKEN` daily before market opens using Kite login flow.
7. On the dashboard, click the **PAPER** badge → confirm to switch to **LIVE**.

> ⚠️ **IMPORTANT**: The system places MARKET orders in LIVE mode. Test thoroughly in PAPER mode first. Always use Zerodha's MIS product type (auto-squareoff at 3:20 PM as backup).

---

## 📜 Log File

All trades are logged to `logs/trades.log`:

```
2025-04-22 10:32:15 | INFO     | [ORDER][PAPER] BUY NIFTY24350CE | Spot:24312 | Premium:₹118 | Lots:1 | Target Spot:24390 | SL Spot:24210  ▶ REASON: Spot 24312 is within 60pts entry zone above support 24250. Buying ATM call at strike 24350 with estimated premium ₹118.
2025-04-22 10:58:42 | INFO     | [Monitor] 🎯 TARGET HIT | NIFTY_24350CE_A1B2C3 | Spot:24395 ≥ Target:24390  ▶ REASON: Spot reached resistance target 24390. Squaring off for profit.
```

---

## ❓ FAQ

**Q: Does it work when market is closed?**  
A: The engine runs but skips all actions. It will start trading automatically when market opens.

**Q: Will it place trades automatically?**  
A: Yes, in both PAPER and LIVE mode — once the engine is started. Use the dashboard to monitor.

**Q: What if I get a `yfinance` error?**  
A: Ensure you have internet access. yfinance data is delayed ~15 min — sufficient for paper trading.

**Q: Can I change lot size?**  
A: Yes — in `config.py` under `INSTRUMENTS["NIFTY"]["lot_size"]`.

**Q: Sharekhan API instead of Kite?**  
A: In `modules/order_manager.py`, replace the `live_buy_call` / `live_sell_call` functions with Sharekhan's TradeSmart API calls. The rest of the system stays the same.

---

## ⚠️ Disclaimer

This system is for **educational and paper trading purposes**. Options trading involves significant risk of loss. Always test in paper mode before going live. Past performance does not guarantee future results. The developers are not responsible for any financial losses.

---

*AlgoTrader India v1.0 — Built for NSE Options Trading*
