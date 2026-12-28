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
    original=app.dashboard
    def test_views():
        return original().replace("</html>", """<script>
        window.onunhandledrejection=e=>document.body.dataset.failure=e.reason.stack
        const probe=setInterval(async()=>{
          if(!data)return
          clearInterval(probe)
          const visible=id=>$(id).getClientRects().length>0
          const results=[visible('overview')&&!visible('trades')&&!visible('metrics')]
          const checkThemes=()=>{
            for(const mode of ['light','dark']){
              const button=document.querySelector('[data-theme='+mode+']')
              button.click()
              results.push(button.getAttribute('aria-pressed')==='true'&&localStorage.getItem('theme')===mode&&document.body.classList.contains('dark')===(mode==='dark'))
            }
          }
          checkThemes()
          document.querySelector('[data-date]').click()
          checkThemes()
          results.push(!visible('overview')&&visible('trades')&&!visible('metrics')&&$('rows').textContent.includes('EURUSD'))
          document.querySelector('[data-tab="Analytics"]').click()
          results.push(!visible('overview')&&!visible('trades')&&visible('metrics'))
          checkThemes()
          document.querySelector('[data-tab="AI review"]').click()
          results.push(visible('ai')&&$('score').innerText.includes('MT5'))
          await showSample()
          results.push(visible('monthDesk')&&visible('sampleBanner'))
          document.querySelector('[data-tab="AI review"]').click()
          results.push(visible('ai')&&$('score').innerText.includes('Model accuracy'))
          document.querySelector('[data-tab="Overview"]').click()
          $('markets').querySelector('button').click()
          results.push(visible('dayFilter')&&visible('reviewFilter'))
          $('motion').click()
          $('motion').click()
          leaveSample()
          document.querySelector('[data-tab="Analytics"]').click()
          document.body.dataset.passed=String(results.every(Boolean))
        },100)
        </script></html>""")
    app.app.view_functions['dashboard']=test_views
    server=create_server(app.app,host="127.0.0.1",port=5786)
    threading.Thread(target=server.run,daemon=True).start()
    for width in [390,1280]:
        html=subprocess.check_output([r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe","--headless=new","--disable-extensions","--disable-background-networking","--no-first-run","--disable-gpu","--user-data-dir="+d+"/profile",f"--window-size={width},850","--virtual-time-budget=3500","--dump-dom",app.home+"?pair="+app.key],stderr=subprocess.DEVNULL,timeout=35).decode()
        print(width,len(html),"EURUSD" in html,"50.0%" in html, "20.00" in html,html[html.index('<body'):html.index('<body')+240] if '<body' in html else html[:100])
        assert 'data-passed="true"' in html
        assert "50.0%" in html and "EURUSD" in html and "20.00" in html
    server.close()
