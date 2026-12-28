import os
import tempfile
import unittest
from types import SimpleNamespace as Obj

tmp = tempfile.TemporaryDirectory()
os.environ["JOURNAL_DB"] = os.path.join(tmp.name, "test.db")
import app
import bridge


def deal(i, side, volume, pnl):
    return Obj(time_msc=1700000000000+i, ticket=i, position_id=123,
               symbol="EURUSD", type=side, entry=side, price=1+i/100,
               volume=volume, commission=-1, swap=0, fee=-.5, profit=pnl)


class TestJournal(unittest.TestCase):
    def test_flow(self):
        c = app.app.test_client()
        base = app.home
        self.assertEqual(c.get(base+"data").status_code,403)
        c.get(base+"?pair="+app.key)
        self.assertEqual(c.get(base).status_code,200)
        rows = [deal(1,0,1,0),deal(2,1,.4,20),deal(3,1,.6,-5)]
        self.assertFalse(list(bridge.summarize(rows[:2],[])))
        self.assertFalse(list(bridge.summarize(rows,[Obj(identifier=123)])))
        a = Obj(server="Demo", login=42, currency="USD", balance=100, equity=100)
        mt = Obj(account_info=lambda:a,terminal_info=lambda:Obj(connected=True),
                 history_deals_total=lambda *_:len(rows),positions_get=lambda:[],history_deals_get=lambda *_:rows)
        bridge.sync(mt,app.get_db)
        data = c.get(base+"data").json
        self.assertEqual(data["rows"][0]["profit_loss"],10.5)
        self.assertAlmostEqual(data["rows"][0]["exit_price"],1.026)
        note = dict(account=data["account"],ticket="123",notes="review")
        self.assertEqual(c.post(base+"save",json=note).status_code,204)
        bridge.sync(mt,app.get_db)
        a.login = 43
        bridge.sync(mt,app.get_db)
        self.assertEqual(len(c.get(base+"data").json["accounts"]),2)
        a.login = 42
        bridge.sync(mt,app.get_db)
        self.assertEqual(c.get(base+"data").json["coverage"]["fills"],3)
        saved = c.get(base+"data").json["rows"]
        self.assertEqual(len(saved),1)
        self.assertEqual(saved[0]["notes"],"review")
        trade = dict(asset="JPY",trade_type="Sell",date="2026-03-01T12:00",entry="10",
                     stop_loss="11",lot_size="1",exit_price="12",profit_loss="-20")
        self.assertEqual(c.post(base+"save",json=trade).status_code,204)
        manual = c.get(base+"data?account=").json["rows"][0]
        self.assertEqual(manual["rr_ratio"],-2)
        self.assertEqual(c.post(base+"save",json=dict(trade,entry="nan")).status_code,400)
        self.assertEqual(c.post(base+"save",json={"id":manual["id"],"delete":True}).status_code,204)


    def test_model(self):
        from datetime import datetime, timedelta
        from model import evaluate
        rows=[]
        for i in range(200):
            d=datetime(2020,1,1)+timedelta(days=i)
            rows.append(dict(opened=d.isoformat(),date=(d+timedelta(hours=1)).isoformat(),
                             asset="A" if i%2 else "B",trade_type="Buy",profit_loss=1 if i%2 else -1))
        self.assertNotIn("accuracy",evaluate(rows[:149]))
        result=evaluate(rows)
        self.assertEqual(result["test"],40)
        self.assertEqual(sum(b["size"] for b in result["buckets"]),40)
        self.assertGreater(result["accuracy"],result["baseline"])
        for row in rows[-40:]:
            row["profit_loss"]*=-1
        self.assertLess(evaluate(rows)["accuracy"],50)

    def test_wifi(self):
        from unittest.mock import patch
        client=app.app.test_client()
        client.get(app.home+"?pair="+app.key)
        params=dict(ip="192.168.1.7",port="38412",pairPort="37771",code="123456")
        with patch("app.subprocess.run") as run:
            run.return_value=Obj(stdout="Successfully paired; connected to 192.168.1.7:38412",stderr=b"",returncode=0)
            self.assertEqual(client.post(app.home+"pair",json=params).status_code,204)
            self.assertEqual(run.call_args_list[2].args[0][1:4],["-s","192.168.1.7:38412","reverse"])
            self.assertEqual(client.post(app.home+"pair",json=dict(params,ip="invalid")).status_code,400)

    def test_idle_history(self):
        from unittest.mock import Mock
        a=Obj(server="Test",login=741,currency="USD",balance=0,equity=0)
        mt=Obj(account_info=lambda:a,terminal_info=lambda:Obj(connected=True),
               positions_get=lambda:[],history_deals_total=lambda *_:0,
               history_deals_get=Mock(return_value=[]))
        cache={}
        bridge.sync(mt,app.get_db,cache)
        bridge.sync(mt,app.get_db,cache)
        self.assertEqual(mt.history_deals_get.call_count,1)
        cache["deadline"]=0
        bridge.sync(mt,app.get_db,cache)
        self.assertEqual(mt.history_deals_get.call_count,2)

    def test_reuse_running_terminal(self):
        from unittest.mock import patch, Mock
        import sys
        mt = Mock()
        proc = Obj(pid=42, info={"name":"terminal64.exe","exe":"terminal64.exe"})
        processes = Mock()
        processes.process_iter.side_effect = [[proc],[proc],[]]
        with patch.dict(sys.modules, {"MetaTrader5":mt,"psutil":processes}), \
             patch("bridge.sync") as sync, patch("bridge.threading.Thread") as thread, \
             patch("bridge.time.sleep",side_effect=[None,None,SystemExit]):
            bridge.start(app.get_db)
            with self.assertRaises(SystemExit):
                thread.call_args.kwargs["target"]()
            mt.initialize.assert_called_once()
            mt.shutdown.assert_called_once()
            self.assertEqual(sync.call_count,2)
