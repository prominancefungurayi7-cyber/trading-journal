from flask import Flask, render_template, request, redirect, jsonify, send_file
import sqlite3
from datetime import datetime
import csv
import io

app = Flask(__name__)
DATABASE = "trading_journal.db"

# ---------------- DATABASE ----------------
def get_db():
    conn = sqlite3.connect(DATABASE)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    conn = get_db()
    cur = conn.cursor()
    cur.execute('''CREATE TABLE IF NOT EXISTS trades (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        asset TEXT,
        trade_type TEXT,
        entry REAL,
        stop_loss REAL,
        take_profit REAL,
        exit_price REAL,
        lot_size REAL,
        strategy TEXT,
        timeframe TEXT,
        session TEXT,
        risk REAL,
        reward REAL,
        profit_loss REAL,
        rr_ratio REAL,
        emotion_before TEXT,
        emotion_after TEXT,
        mistakes TEXT,
        notes TEXT,
        date TEXT,
        status TEXT DEFAULT 'closed',
        screenshot TEXT
    )''')
    conn.commit()
    conn.close()

init_db()

# ---------------- HELPERS ----------------
def compute_stats(trades):
    total = len(trades)
    if total == 0:
        return dict(total_trades=0, wins=0, losses=0, win_rate=0,
                    net_profit=0, avg_rr=0, best_trade=0, worst_trade=0,
                    avg_profit=0, profit_factor=0, consecutive_wins=0, consecutive_losses=0)
    wins = [t for t in trades if t["profit_loss"] > 0]
    losses = [t for t in trades if t["profit_loss"] <= 0]
    pls = [t["profit_loss"] for t in trades]
    gross_profit = sum(p for p in pls if p > 0)
    gross_loss = abs(sum(p for p in pls if p < 0))
    profit_factor = gross_profit / gross_loss if gross_loss != 0 else float('inf')
    rrs = [t["rr_ratio"] for t in trades if t["rr_ratio"]]
    avg_rr = sum(rrs) / len(rrs) if rrs else 0

    # Consecutive streaks
    max_wins = max_losses = cur_wins = cur_losses = 0
    for t in sorted(trades, key=lambda x: x["date"]):
        if t["profit_loss"] > 0:
            cur_wins += 1; cur_losses = 0
        else:
            cur_losses += 1; cur_wins = 0
        max_wins = max(max_wins, cur_wins)
        max_losses = max(max_losses, cur_losses)

    return dict(
        total_trades=total,
        wins=len(wins),
        losses=len(losses),
        win_rate=round(len(wins) / total * 100, 1),
        net_profit=round(sum(pls), 2),
        avg_rr=round(avg_rr, 2),
        best_trade=round(max(pls), 2),
        worst_trade=round(min(pls), 2),
        avg_profit=round(sum(pls) / total, 2),
        profit_factor=round(profit_factor, 2) if profit_factor != float('inf') else '∞',
        consecutive_wins=max_wins,
        consecutive_losses=max_losses,
        max_drawdown=round(max_drawdown(trades), 2) if total > 0 else 0
    )

def max_drawdown(trades):
    """Calculate maximum drawdown from equity curve"""
    if not trades:
        return 0
    sorted_trades = sorted(trades, key=lambda x: x["date"])
    equity = 0
    peak = 0
    max_dd = 0
    
    for t in sorted_trades:
        equity += t["profit_loss"]
        if equity > peak:
            peak = equity
        drawdown = (peak - equity) / peak * 100 if peak > 0 else 0
        if drawdown > max_dd:
            max_dd = drawdown
    
    return max_dd

# ---------------- DASHBOARD ----------------
@app.route("/")
def dashboard():
    conn = get_db()
    trades = conn.execute("SELECT * FROM trades ORDER BY id DESC").fetchall()
    conn.close()
    stats = compute_stats(trades)
    # Chart data: cumulative P/L over time
    sorted_trades = sorted(trades, key=lambda x: x["date"])
    cumulative = []
    running = 0
    for t in sorted_trades:
        running += t["profit_loss"]
        cumulative.append({"date": t["date"][:10], "value": round(running, 2), "asset": t["asset"]})
    # Asset breakdown
    asset_stats = {}
    for t in trades:
        a = t["asset"]
        if a not in asset_stats:
            asset_stats[a] = {"trades": 0, "profit": 0, "wins": 0}
        asset_stats[a]["trades"] += 1
        asset_stats[a]["profit"] += t["profit_loss"]
        if t["profit_loss"] > 0:
            asset_stats[a]["wins"] += 1
    return render_template("index.html",
                           page="dashboard",
                           trades=trades,
                           stats=stats,
                           cumulative=cumulative,
                           asset_stats=asset_stats)

# ---------------- ADD TRADE ----------------
@app.route("/add_trade", methods=["GET", "POST"])
def add_trade():
    if request.method == "POST":
        entry = float(request.form["entry"])
        exit_price = float(request.form["exit_price"])
        stop_loss = float(request.form["stop_loss"])
        take_profit = request.form.get("take_profit") or 0
        lot_size = float(request.form["lot_size"])
        trade_type = request.form["trade_type"]

        # Direction-aware P/L
        if trade_type == "Buy":
            profit = (exit_price - entry) * lot_size
        else:
            profit = (entry - exit_price) * lot_size

        risk = abs(entry - stop_loss) * lot_size
        reward = abs(exit_price - entry) * lot_size
        rr_ratio = round(reward / risk, 2) if risk != 0 else 0

        conn = get_db()
        conn.execute("""INSERT INTO trades (
            asset, trade_type, entry, stop_loss, take_profit, exit_price, lot_size,
            strategy, timeframe, session,
            risk, reward, profit_loss, rr_ratio,
            emotion_before, emotion_after, mistakes,
            notes, date, status
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
        (
            request.form["asset"],
            trade_type,
            entry,
            stop_loss,
            take_profit,
            exit_price,
            lot_size,
            request.form.get("strategy", ""),
            request.form.get("timeframe", ""),
            request.form.get("session", ""),
            risk,
            reward,
            profit,
            rr_ratio,
            request.form.get("emotion_before", ""),
            request.form.get("emotion_after", ""),
            request.form.get("mistakes", ""),
            request.form.get("notes", ""),
            datetime.now().strftime("%Y-%m-%d %H:%M"),
            "closed"
        ))
        conn.commit()
        conn.close()
        return redirect("/")
    return render_template("index.html", page="add_trade")

# ---------------- TRADE DETAIL ----------------
@app.route("/trade/<int:trade_id>")
def trade_detail(trade_id):
    conn = get_db()
    trade = conn.execute("SELECT * FROM trades WHERE id = ?", (trade_id,)).fetchone()
    conn.close()
    if not trade:
        return redirect("/")
    return render_template("index.html", page="trade_detail", trade=trade)

# ---------------- DELETE TRADE ----------------
@app.route("/delete/<int:trade_id>", methods=["POST"])
def delete_trade(trade_id):
    conn = get_db()
    conn.execute("DELETE FROM trades WHERE id = ?", (trade_id,))
    conn.commit()
    conn.close()
    return redirect("/")

# ---------------- EDIT TRADE ----------------
@app.route("/edit/<int:trade_id>", methods=["GET", "POST"])
def edit_trade(trade_id):
    conn = get_db()
    if request.method == "POST":
        entry = float(request.form["entry"])
        exit_price = float(request.form["exit_price"])
        stop_loss = float(request.form["stop_loss"])
        lot_size = float(request.form["lot_size"])
        trade_type = request.form["trade_type"]
        if trade_type == "Buy":
            profit = (exit_price - entry) * lot_size
        else:
            profit = (entry - exit_price) * lot_size
        risk = abs(entry - stop_loss) * lot_size
        reward = abs(exit_price - entry) * lot_size
        rr_ratio = round(reward / risk, 2) if risk != 0 else 0
        conn.execute("""UPDATE trades SET
            asset=?, trade_type=?, entry=?, stop_loss=?, take_profit=?,
            exit_price=?, lot_size=?, strategy=?, timeframe=?, session=?,
            risk=?, reward=?, profit_loss=?, rr_ratio=?,
            emotion_before=?, emotion_after=?, mistakes=?, notes=?
            WHERE id=?""",
        (
            request.form["asset"], trade_type, entry, stop_loss,
            request.form.get("take_profit", 0), exit_price, lot_size,
            request.form.get("strategy", ""), request.form.get("timeframe", ""),
            request.form.get("session", ""), risk, reward, profit, rr_ratio,
            request.form.get("emotion_before", ""), request.form.get("emotion_after", ""),
            request.form.get("mistakes", ""), request.form.get("notes", ""),
            trade_id
        ))
        conn.commit()
        conn.close()
        return redirect("/")
    trade = conn.execute("SELECT * FROM trades WHERE id = ?", (trade_id,)).fetchone()
    conn.close()
    return render_template("index.html", page="edit_trade", trade=trade)

# ---------------- ANALYTICS ----------------
@app.route("/analytics")
def analytics():
    conn = get_db()
    trades = conn.execute("SELECT * FROM trades ORDER BY date ASC").fetchall()
    conn.close()
    stats = compute_stats(trades)

    # By strategy
    strat_stats = {}
    for t in trades:
        s = t["strategy"] or "Unknown"
        if s not in strat_stats:
            strat_stats[s] = {"trades": 0, "profit": 0, "wins": 0}
        strat_stats[s]["trades"] += 1
        strat_stats[s]["profit"] += t["profit_loss"]
        if t["profit_loss"] > 0:
            strat_stats[s]["wins"] += 1

    # By session
    session_stats = {}
    for t in trades:
        s = t["session"] or "Unknown"
        if s not in session_stats:
            session_stats[s] = {"trades": 0, "profit": 0, "wins": 0}
        session_stats[s]["trades"] += 1
        session_stats[s]["profit"] += t["profit_loss"]
        if t["profit_loss"] > 0:
            session_stats[s]["wins"] += 1

    # By day of week
    dow_stats = {d: {"trades": 0, "profit": 0, "wins": 0} for d in
                 ["Monday","Tuesday","Wednesday","Thursday","Friday","Saturday","Sunday"]}
    for t in trades:
        try:
            d = datetime.strptime(t["date"][:10], "%Y-%m-%d").strftime("%A")
            dow_stats[d]["trades"] += 1
            dow_stats[d]["profit"] += t["profit_loss"]
            if t["profit_loss"] > 0:
                dow_stats[d]["wins"] += 1
        except:
            pass

    # Emotion analysis
    emotion_stats = {}
    for t in trades:
        e = t["emotion_before"] or "Unknown"
        if e not in emotion_stats:
            emotion_stats[e] = {"trades": 0, "profit": 0, "wins": 0}
        emotion_stats[e]["trades"] += 1
        emotion_stats[e]["profit"] += t["profit_loss"]
        if t["profit_loss"] > 0:
            emotion_stats[e]["wins"] += 1

    return render_template("index.html",
                           page="analytics",
                           stats=stats,
                           strat_stats=strat_stats,
                           session_stats=session_stats,
                           dow_stats=dow_stats,
                           emotion_stats=emotion_stats,
                           trades=trades)

# ---------------- EXPORT TRADES ----------------
@app.route("/export")
def export_trades():
    conn = get_db()
    trades = conn.execute("SELECT * FROM trades ORDER BY date DESC").fetchall()
    conn.close()
    
    output = io.StringIO()
    writer = csv.writer(output)
    
    # Header
    writer.writerow(['ID', 'Asset', 'Type', 'Entry', 'Stop Loss', 'Take Profit', 'Exit Price', 
                    'Lot Size', 'Strategy', 'Timeframe', 'Session', 'Risk', 'Reward', 
                    'Profit/Loss', 'R:R Ratio', 'Emotion Before', 'Emotion After', 
                    'Mistakes', 'Notes', 'Date', 'Status'])
    
    # Data
    for trade in trades:
        writer.writerow([
            trade['id'], trade['asset'], trade['trade_type'], trade['entry'],
            trade['stop_loss'], trade['take_profit'], trade['exit_price'],
            trade['lot_size'], trade['strategy'], trade['timeframe'], trade['session'],
            trade['risk'], trade['reward'], trade['profit_loss'], trade['rr_ratio'],
            trade['emotion_before'], trade['emotion_after'], trade['mistakes'],
            trade['notes'], trade['date'], trade['status']
        ])
    
    output.seek(0)
    return send_file(
        io.BytesIO(output.getvalue().encode('utf-8')),
        mimetype='text/csv',
        as_attachment=True,
        download_name=f'trading_journal_{datetime.now().strftime("%Y%m%d")}.csv'
    )

# ---------------- RUN ----------------
if __name__ == "__main__":
    app.run()