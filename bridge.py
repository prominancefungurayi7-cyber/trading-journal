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
        yield dict(opened=datetime.fromtimestamp(first.time_msc/1000, timezone.utc).isoformat(),
                   ticket=str(key), asset=first.symbol,
                   trade_type="Mixed" if reversal else ("Buy" if first.type == 0 else "Sell"),
                   entry=None if reversal else price(True),
                   exit_price=None if reversal else price(False),
                   lot_size=None if reversal else sum(d.volume for d in rows if d.entry == 0),
                   costs=round(costs, 8), profit_loss=round(sum(d.profit for d in rows)+costs, 8),
                   date=datetime.fromtimestamp(last.time_msc/1000, timezone.utc).isoformat(),
                   status="closed")


def sync(mt, db, cache=None):
    a = mt.account_info()
    if not a or not mt.terminal_info().connected:
        raise ConnectionError
    account = f"{a.server} / {a.login} / {a.currency}"
    start_at = datetime(1970,1,1,tzinfo=timezone.utc)
    end_at = datetime.now(timezone.utc)+timedelta(days=1)
    total = mt.history_deals_total(start_at,end_at)
    if total is None or total < 0:
        raise ConnectionError
    signature = (account,total)
    reload = (cache is None or cache.get("signature") != signature
              or time.monotonic() >= cache.get("deadline",0))
    if reload:
        deals = mt.history_deals_get(start_at,end_at)
        if deals is None or total != len(deals):
            raise ConnectionError("History changed during sync")
    positions = mt.positions_get()
    check = mt.account_info()
    if positions is None or (a.login,a.server) != (check.login,check.server):
        raise ConnectionError
    if reload:
        with closing(db()) as conn, conn:
            conn.execute("""CREATE TABLE IF NOT EXISTS executions(
                account TEXT, ticket TEXT, payload TEXT, PRIMARY KEY(account,ticket))""")
            conn.executemany("""INSERT INTO executions VALUES(?,?,?)
                ON CONFLICT(account,ticket) DO UPDATE SET payload=excluded.payload
                WHERE payload != excluded.payload""",
                ((account,str(d.ticket),json.dumps(d._asdict() if hasattr(d,"_asdict") else vars(d)))
                 for d in deals))
            from types import SimpleNamespace
            history = [SimpleNamespace(**json.loads(r[0])) for r in conn.execute(
                "SELECT payload FROM executions WHERE account=?", (account,))]
            for row in summarize(history, positions):
                payload = json.dumps(row)
                conn.execute("""INSERT INTO imported(account,ticket,payload) VALUES(?,?,?)
                    ON CONFLICT(account,ticket) DO UPDATE SET payload=excluded.payload
                    WHERE payload != excluded.payload""", (account,row["ticket"],payload))
        if cache is not None:
            cache.update(signature=signature,deadline=time.monotonic()+900)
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
        session = None
        cache = {}
        while True:
            try:
                terminals = [(p.pid,p.info["exe"]) for p in psutil.process_iter(["name","exe"])
                             if p.info["name"] == "terminal64.exe" and p.info["exe"]]
                target = terminals[0] if len(terminals)==1 else None
                if session and session != target:
                    mt.shutdown()
                    session = None
                if not target:
                    state.update(message="Open one MT5 terminal", positions=[])
                else:
                    if session is None:
                        if not psutil.pid_exists(target[0]) or not mt.initialize(target[1],timeout=5000):
                            raise ConnectionError
                        session = target
                        cache.clear()
                    sync(mt,db,cache)
                time.sleep(15)
            except Exception as exc:
                state.update(message="MT5 unavailable · "+type(exc).__name__,positions=[])
                if session and not mt.terminal_info():
                    mt.shutdown()
                    session = None
                time.sleep(60)
    threading.Thread(target=poll, daemon=True).start()

