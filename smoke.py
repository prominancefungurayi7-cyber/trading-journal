import tempfile, os, subprocess, threading
from pathlib import Path
from waitress import create_server
with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as d:
    os.environ["JOURNAL_DB"]=str(Path(d)/"demo.db")
    import app
    with app.get_db() as conn:
        for value in [-5,10,0,15]:
            conn.execute("insert into trades(asset,date,profit_loss,trade_type) values('EURUSD','2026-01-01',?,'Buy')",(value,))
    conn.close()
    server=create_server(app.app,host="127.0.0.1",port=5786)
    threading.Thread(target=server.run,daemon=True).start()
    for width in [390,1280]:
        html=subprocess.check_output([r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe","--headless=new","--no-first-run","--disable-gpu","--user-data-dir="+d+"/profile",f"--window-size={width},850","--virtual-time-budget=3500","--dump-dom",app.home+"?pair="+app.key],stderr=subprocess.DEVNULL,timeout=35).decode()
        print(width,len(html),"EURUSD" in html,"50.0%" in html, "20.00" in html,html[:90])
        assert "50.0%" in html and "EURUSD" in html and "20.00" in html
    server.close()
