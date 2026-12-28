"""Read the currently selected desktop terminal, without login or trade requests."""
import json
import time
import threading
from datetime import datetime, timezone, timedelta
from collections import defaultdict
from contextlib import closing

state = dict(message="Waiting for MT5", updated=0, account="", positions=[])


def summarize(deals, positions):
    groups = defaultdict(list)
    live = {p.identifier for p in positions}
    for d in deals:
        if d.type in (0, 1) and d.position_id:
            groups[d.position_id].append(d)
    for key, rows in groups.items():
        if key in live:
            continue
        rows.sort(key=lambda d: (d.time_msc, d.ticket))
        first, last = rows[0], rows[-1]
        if first.entry != 0 or last.entry not in (1, 3):
            continue
        if abs(sum(d.volume * (1 if d.type == 0 else -1) for d in rows)) > 1e-7:
            continue
        def price(entry):
            legs = [d for d in rows if (d.entry == 0) == entry]
            return sum(d.price*d.volume for d in legs)/sum(d.volume for d in legs)
        costs = sum(d.commission+d.swap+d.fee for d in rows)
        reversal = any(d.entry == 2 for d in rows)
        yield dict(ticket=str(key), asset=first.symbol,
                   trade_type="Mixed" if reversal else ("Buy" if first.type == 0 else "Sell"),
                   entry=None if reversal else price(True),
                   exit_price=None if reversal else price(False),
                   lot_size=None if reversal else sum(d.volume for d in rows if d.entry == 0),
                   costs=round(costs, 8), profit_loss=round(sum(d.profit for d in rows)+costs, 8),
                   date=datetime.fromtimestamp(last.time_msc/1000, timezone.utc).isoformat(),
                   status="closed")


def sync(mt, db):
    a = mt.account_info()
    if not a or not mt.terminal_info().connected:
        raise ConnectionError
    account = f"{a.server} / {a.login} / {a.currency}"
    deals = mt.history_deals_get(datetime(1970,1,1,tzinfo=timezone.utc),
                                 datetime.now(timezone.utc)+timedelta(days=1))
    positions = mt.positions_get()
    check = mt.account_info()
    if deals is None or positions is None or (a.login,a.server) != (check.login,check.server):
        raise ConnectionError
    with closing(db()) as conn, conn:
        for row in summarize(deals, positions):
            payload = json.dumps(row)
            conn.execute("""INSERT INTO imported(account,ticket,payload) VALUES(?,?,?)
                ON CONFLICT(account,ticket) DO UPDATE SET payload=excluded.payload
                WHERE payload != excluded.payload""", (account,row["ticket"],payload))
    state.update(message="MT5 connected", updated=time.time(), account=account,
                 equity=a.equity, balance=a.balance,
                 positions=[dict(asset=p.symbol, trade_type="Buy" if p.type == 0 else "Sell",
                                 entry=p.price_open, lot_size=p.volume, profit_loss=p.profit+p.swap,
                                 status="open",ticket=str(p.identifier)) for p in positions])


def start(db):
    def poll():
        try:
            import MetaTrader5 as mt
            import psutil
        except ImportError:
            state.update(message="Install Windows dependencies for MT5")
            return
        while True:
            try:
                terminals = {p.info["exe"] for p in psutil.process_iter(["name","exe"])
                             if p.info["name"] == "terminal64.exe" and p.info["exe"]}
                if len(terminals) != 1:
                    state.update(message="Open one MT5 terminal", positions=[])
                elif mt.initialize(terminals.pop(), timeout=5000):
                    sync(mt, db)
                else:
                    raise ConnectionError
            except Exception as exc:
                state.update(message="MT5 unavailable · "+type(exc).__name__, positions=[])
            finally:
                mt.shutdown()
            time.sleep(10)
    threading.Thread(target=poll, daemon=True).start()

