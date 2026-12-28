import unittest
import subprocess
import sys
import os


class PreviewTest(unittest.TestCase):
    def test_read_only_preview(self):
        subprocess.run([sys.executable,'-c','''
import app
c=app.app.test_client()
assert c.get('/health').json['status']=='ok'
assert c.get('/').status_code==200
data=c.get('/data?account=manual').json
assert data['preview'] and data['model']['test']>0
assert c.post('/save',json={}).status_code==403
assert c.post('/pair',json={}).status_code==403
'''], env=dict(os.environ,JOURNAL_PREVIEW='1'),check=True)
