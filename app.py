from flask import Flask, render_template, request, redirect, jsonify
import sqlite3
from datetime import datetime
import shutil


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

import json
import os
import secrets
import subprocess
import sys

import webbrowser
from pathlib import Path
from contextlib import closing
from math import isfinite
from flask import abort, send_file
import bridge
os.environ["OPENBLAS_NUM_THREADS"]="1"
import model
from functools import lru_cache

@lru_cache(maxsize=4)
def analytics(account, sample):
    return model.evaluate([dict(zip(('opened','date','asset','trade_type','profit_loss'),r)) for r in sample])

DATABASE = os.getenv("JOURNAL_DB", str(Path(sys.executable if getattr(sys,"frozen",False) else __file__).with_name("trading_journal.db")))
HOSTED = os.getenv("RENDER")=="true" or os.getenv("JOURNAL_PREVIEW")=="1"
if not HOSTED:
    init_db()
    with closing(get_db()) as conn, conn:
        conn.execute("""CREATE TABLE IF NOT EXISTS imported(
            account TEXT, ticket TEXT, payload TEXT, journal TEXT DEFAULT '{}',
            PRIMARY KEY(account,ticket))""")
    

key = secrets.token_hex(32)
port = 5786
home = f"http://127.0.0.1:{port}/"


@app.before_request
def protect():
    if request.path == "/health" and request.method in ("HEAD","GET"):
        return jsonify(status="ok")
    if HOSTED:
        if request.method not in ("GET","HEAD") or request.path not in ("/","/data","/example","/favicon.ico"):
            abort(403)
        if request.path=="/data":
            return jsonify(**example(),accounts=["Example · USD"],preview=True)
        return None
    if request.host != f"127.0.0.1:{port}":
        abort(403)
    if request.args.get("pair") == key:
        response = redirect("/")
        response.set_cookie("journal",key,httponly=True,samesite="Strict")
        return response
    if request.cookies.get("journal") != key:
        return "Reopen Journal on Windows or pair Android again.",403
    if request.method == "POST" and not request.is_json:
        abort(415)


@app.after_request
def private(response):
    response.headers.update({"Cache-Control":"no-store","Referrer-Policy":"no-referrer",
                             "X-Frame-Options":"DENY"})
    return response


@app.get("/favicon.ico")
def favicon():
    return send_file(Path(__file__).with_name("journal.ico"))


@app.get("/")
def dashboard():
    return render_template("journal.html")


@app.get("/example")
@lru_cache(maxsize=1)
def example():
    from datetime import timedelta,timezone
    from random import Random
    rng=Random(73)
    rows=[]
    for day in range(140):
        start=datetime(2025,9,1,tzinfo=timezone.utc)+timedelta(days=day)
        if start.weekday()>4:
            continue
        for i in range(1+rng.randrange(3)):
            opened=start+timedelta(hours=7+4*i,minutes=rng.randrange(60))
            asset,price=rng.choice([("XAUUSD",3500),("EURUSD",1.17),("USDJPY",148),("GBPUSD",1.32)])
            pnl=round(rng.uniform(-180,230),2)
            side=rng.choice(["Buy","Sell"])
            rows.append(dict(asset=asset,trade_type=side,entry=price,lot_size=.1,exit_price=None,
                profit_loss=pnl,date=(opened+timedelta(minutes=45)).isoformat(),opened=opened.isoformat(),
                strategy=rng.choice(["Breakout","Pullback","Retest"]),status="closed"))
    return dict(rows=rows,model=model.evaluate(rows),account="Example · USD",
                live=dict(message="Sample journal",updated=0,account="",positions=[]))


@app.get("/data")
def data():
    snapshot = bridge.state.copy()
    with closing(get_db()) as conn:
        accounts = [r[0] for r in conn.execute("SELECT DISTINCT account FROM imported")]
        if snapshot["account"] and snapshot["account"] not in accounts:
            accounts.append(snapshot["account"])
        account = request.args.get("account",snapshot["account"] or (accounts[0] if accounts else ""))
        coverage = None
        if account:
            if conn.execute("SELECT 1 FROM sqlite_master WHERE name='executions'").fetchone():
                coverage = dict(conn.execute("""SELECT count(*) AS fills,
                    min(json_extract(payload,'$.time_msc')) AS first,
                    max(json_extract(payload,'$.time_msc')) AS last FROM executions
                    WHERE account=? AND json_extract(payload,'$.type') IN (0,1)""",(account,)).fetchone())
            rows = [dict(json.loads(r[0]), **json.loads(r[1])) for r in conn.execute(
                "SELECT payload,journal FROM imported WHERE account=?", (account,))]
        else:
            rows = [dict(r) for r in conn.execute("SELECT * FROM trades")]
    sample = tuple((r.get("opened"),r["date"],r["asset"],r["trade_type"],r["profit_loss"]) for r in rows)
    return jsonify(model=analytics(account,sample) if account else None,coverage=coverage,account=account,accounts=accounts,rows=rows,live=snapshot)


@app.post("/save")
def save():
    form = request.json
    fields = {k:str(form.get(k,"")).strip() for k in
              "strategy timeframe session emotion_before emotion_after mistakes notes".split()}
    with closing(get_db()) as conn, conn:
        if form.get("account"):
            result = conn.execute("UPDATE imported SET journal=? WHERE account=? AND ticket=?",
                                  (json.dumps(fields),form["account"],form["ticket"]))
        elif form.get("delete"):
            result = conn.execute("DELETE FROM trades WHERE id=?", (form["id"],))
        else:
            try:
                for k in "entry exit_price lot_size profit_loss stop_loss take_profit".split():
                    if not form.get(k) and k in ("stop_loss","take_profit"):
                        fields[k] = None
                        continue
                    value = float(form[k])
                    if not isfinite(value) or (k!="profit_loss" and value<=0):
                        abort(400)
                    fields[k] = value
                fields.update(asset=form["asset"].strip(),trade_type=form["trade_type"],
                              date=datetime.fromisoformat(form["date"]).isoformat(),status="closed")
                if not fields["asset"] or fields["trade_type"] not in ("Buy","Sell"):
                    abort(400)
            except (KeyError,TypeError,ValueError):
                abort(400)
            distance = abs(fields["entry"]-fields["stop_loss"]) if fields["stop_loss"] else 0
            direction = 1 if fields["trade_type"]=="Buy" else -1
            fields.update(risk=None,reward=None,rr_ratio=direction*(fields["exit_price"]-fields["entry"])/distance if distance else None)
            if form.get("id"):
                sets = ",".join(k+"=?" for k in fields)
                result = conn.execute(f"UPDATE trades SET {sets} WHERE id=?",(*fields.values(),form["id"]))
            else:
                names = ",".join(fields)
                params = ",".join("?" for _ in fields)
                result = conn.execute(f"INSERT INTO trades ({names}) VALUES ({params})",tuple(fields.values()))
        if not result.rowcount:
            abort(404)
    return "",204


@app.post("/pair")
def pair():
    adb = shutil.which("adb") or str(Path(os.environ["LOCALAPPDATA"])/"Android/Sdk/platform-tools/adb.exe")
    import ipaddress
    target = []
    if request.json.get("ip"):
        try:
            ip = ipaddress.IPv4Address(request.json["ip"])
            if not ip.is_private or ip.is_loopback or ip.is_unspecified:
                abort(400)
            def endpoint(field):
                number = int(request.json[field])
                if not 1 <= number <= 65535:
                    abort(400)
                return f"{ip}:{number}"
            address = endpoint("port")
            code = request.json.get("code","").strip()
            if code:
                if not code.isdecimal() or len(code)!=6:
                    abort(400)
                pair_result = subprocess.run([adb,"pair",endpoint("pairPort")], input=code+"\n",
                                             capture_output=True,text=True,timeout=25,
                                             creationflags=subprocess.CREATE_NO_WINDOW)
                if "Successfully paired" not in pair_result.stdout:
                    abort(409)
            link = subprocess.run([adb,"connect",address],capture_output=True,text=True,
                                  timeout=20,creationflags=subprocess.CREATE_NO_WINDOW)
            if "connected to "+address not in link.stdout:
                abort(503)
            target = ["-s",address]
        except (ValueError,KeyError):
            abort(400)
        except (OSError,subprocess.TimeoutExpired):
            abort(503)
    for args in [["reverse","tcp:5786","tcp:5786"],
                 ["shell","am","start","-S","-n","local.trade.journal/.Journal","--es","pair",key]]:
        try:
            p = subprocess.run([adb,*target,*args],capture_output=True,timeout=15,creationflags=subprocess.CREATE_NO_WINDOW)
            if p.returncode or b"Error" in p.stderr:
                abort(503)
        except (OSError,subprocess.TimeoutExpired):
            abort(503)
    return "",204


if __name__ == "__main__":
    if HOSTED:
        from waitress import serve
        serve(app,host="0.0.0.0",port=int(os.getenv("PORT","10000")))
        sys.exit()
    if "--check" in sys.argv:
        import numpy, MetaTrader5, psutil
        client = app.test_client()
        client.get(home+"?pair="+key)
        assert client.get(home).status_code == client.get(home+"data").status_code == 200
        print("Ready", MetaTrader5.__version__, numpy.__version__)
        sys.exit()
    from waitress import create_server
    import threading
    import ctypes
    def notice(message):
        ctypes.windll.user32.MessageBoxW(None, message, "Trade Journal", 0x40)

    try:
        server = create_server(app,host="127.0.0.1",port=port)
    except OSError:
        notice("Trade Journal is already running or port 5786 is in use.")
        sys.exit(1)
    bridge.start(get_db)
    threading.Thread(target=server.run,daemon=True).start()
    url = home+"?pair="+key
    browsers = [Path(os.environ.get(root,"")) / path for root in
                ("ProgramFiles(x86)", "ProgramFiles", "LOCALAPPDATA")
                for path in ("Microsoft/Edge/Application/msedge.exe","Google/Chrome/Application/chrome.exe")]
    browser = next((p for p in browsers if p.is_file()),None)
    if not browser:
        notice("Install Microsoft Edge or Chrome to open Trade Journal.")
        sys.exit(1)
    profile = Path(os.environ["LOCALAPPDATA"])/"Trade Journal"/"Window"
    try:
        subprocess.run([str(browser),"--user-data-dir="+str(profile),"--app="+url,
                        "--disable-extensions","--no-first-run","--no-default-browser-check","--disable-background-mode",
                        "--disable-features=msEdgeFirstRunExperience","--window-size=1350,900"])
    finally:
        server.close()


