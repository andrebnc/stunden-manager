#!/usr/bin/env python3
import argparse, asyncio, copy, importlib.util, os, re, sys, tempfile, unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from fractions import Fraction
from starlette.requests import Request
from starlette.responses import PlainTextResponse

class ReleaseTests(unittest.TestCase):
    def setUp(self):
        td=tempfile.TemporaryDirectory(); self.addCleanup(td.cleanup)
        self.app.DB=Path(td.name)/'test.sqlite3'; self.app.init()
        with self.app.db() as c:
            c.execute('INSERT INTO year_config VALUES(?,?,?,?,?,?)',(1,2026,2500,2600,15000,120))
        self.log=self.app._sm_log
    def request(self,method='GET',host='localhost',scheme='http'):
        return Request({'type':'http','method':method,'scheme':scheme,'path':'/private/DO-NOT-LOG','query_string':b'token=PRIVATE-QUERY','headers':[(b'host',host.encode()),(b'cookie',b'PRIVATE-COOKIE'),(b'authorization',b'PRIVATE-HEADER')],'route':SimpleNamespace(name='sample_route'),'server':(host,8000),'client':('203.0.113.100',1234)})
    def test_january_placeholder_is_display_only(self):
        for year in (2026,2027):
            with self.subTest(year=year):
                ledger=self.app.soka_ledger(1,year); before=copy.deepcopy(ledger)
                with patch.object(self.app,'soka_ledger',return_value=ledger):
                    result=self.app.soka_detail(1,year)
                row=f'<tr><td>Januar</td><td>{year}</td><td>0,00</td><td>–</td></tr>'
                self.assertEqual(result.count(row),1); self.assertEqual(ledger,before)
                self.assertEqual(self.app.soka_ledger(1,year),before)
                if self.old:
                    self.old.DB=self.app.DB
                    self.assertEqual(result.replace(row,''),self.old.soka_detail(1,year))
    def test_january_existing_current_year_not_duplicated(self):
        ledger=self.app.soka_ledger(1,2026); ledger[0]['rates'].append((2026,Fraction(1),Fraction(25000)))
        with patch.object(self.app,'soka_ledger',return_value=ledger):
            result=self.app.soka_detail(1,2026)
        self.assertEqual(result.count('<tr><td>Januar</td><td>2026</td>'),1)
        self.assertNotIn('<td>2026</td><td>0,00</td><td>–</td>',result)
    def test_http_exception_is_redacted_and_has_matching_reference(self):
        async def fail(r): raise RuntimeError('PRIVATE-EXCEPTION 0000000000:TEST0TEST0TEST0TEST0TEST0TEST0TEST0X')
        with self.assertLogs('uvicorn.error',level='ERROR') as logs:
            response=asyncio.run(self.app.headers(self.request(),fail))
        self.assertEqual(response.status_code,500)
        ref=response.headers['X-Stunden-Fehler-ID']; self.assertRegex(ref,r'^[0-9a-f]{12}$')
        self.assertIn(ref,response.body.decode()); self.assertIn('ref='+ref,logs.output[0]); self.assertIn('route=sample_route',logs.output[0]); self.assertIn('exception=RuntimeError',logs.output[0]); self.assertNotIn('PRIVATE',str(logs.output)); self.assertNotIn('PRIVATE',response.body.decode())
        self.assertIn('no-store',response.headers['Cache-Control']); self.assertEqual(response.headers['X-Frame-Options'],'DENY')
    def test_explicit_503_logged_once_preserves_response(self):
        async def fail(r): return PlainTextResponse('Existing message',503)
        with self.assertLogs('uvicorn.error',level='ERROR') as logs:
            response=asyncio.run(self.app.headers(self.request(),fail))
        self.assertEqual(response.body,b'Existing message'); self.assertEqual(response.status_code,503); self.assertEqual(len(logs.output),1); self.assertIn('status=503',logs.output[0]); self.assertIn(response.headers['X-Stunden-Fehler-ID'],logs.output[0])
    def test_normal_and_client_error_responses_unchanged(self):
        for status in (200,303,400,401,403,429):
            async def respond(r): return PlainTextResponse('unchanged',status)
            with patch.object(self.log,'report') as report:
                response=asyncio.run(self.app.headers(self.request(),respond))
            self.assertEqual(response.status_code,status); self.assertEqual(response.body,b'unchanged'); self.assertNotIn('X-Stunden-Fehler-ID',response.headers); report.assert_not_called()
        with patch.object(self.log,'report') as report:
            response=asyncio.run(self.app.headers(self.request(host='public.example'),respond))
        self.assertEqual(response.status_code,403); report.assert_not_called()
    def test_https_security_headers_survive_error(self):
        async def fail(r): raise ValueError('PRIVATE')
        with self.assertLogs('uvicorn.error',level='ERROR'):
            response=asyncio.run(self.app.headers(self.request(host='public.example',scheme='https'),fail))
        self.assertEqual(response.headers['Strict-Transport-Security'],'max-age=31536000'); self.assertIn('frame-ancestors',response.headers['Content-Security-Policy'])
    def test_handled_telegram_failure_does_not_log_credentials(self):
        token='0'*10+':'+'TEST0'*7+'X'; chat='0'*8
        with patch('urllib.request.build_opener',side_effect=OSError('PRIVATE '+token+' '+chat)):
            with self.assertLogs('uvicorn.error',level='WARNING') as logs:
                self.assertFalse(self.app.telegram_send(token,chat,'PRIVATE MESSAGE'))
        text=' '.join(logs.output); self.assertIn('operation=telegram-send',text); self.assertIn('exception=OSError',text); self.assertNotIn(token,text); self.assertNotIn(chat,text); self.assertNotIn('PRIVATE',text)
    def test_handled_import_failures_keep_existing_behavior(self):
        s={'user_id':1,'csrf':'test-csrf'}
        with patch.object(self.app,'session',return_value=s),patch.object(self.app,'settings_page',return_value='existing-error') as page,patch.object(self.app,'refresh_kug',side_effect=OSError('PRIVATE')):
            with self.assertLogs('uvicorn.error',level='WARNING') as logs:
                self.assertEqual(self.app.kug_refresh(None,'test-csrf',2026),'existing-error')
            self.assertEqual(page.call_args.args[2],400); self.assertIn('operation=kug-refresh',logs.output[0]); self.assertNotIn('PRIVATE',logs.output[0])

def load(path,name,db):
    os.environ['SM_DB']=str(db)
    spec=importlib.util.spec_from_file_location(name,path); m=importlib.util.module_from_spec(spec); sys.modules[name]=m; spec.loader.exec_module(m); return m

def main():
    p=argparse.ArgumentParser(); p.add_argument('--app',default='/opt/stunden-manager/app/main.py'); p.add_argument('--old'); args=p.parse_args()
    with tempfile.TemporaryDirectory() as td:
        ReleaseTests.app=load(Path(args.app).resolve(),'sm_131_test_app',Path(td)/'bootstrap.sqlite3')
        ReleaseTests.old=load(Path(args.old).resolve(),'sm_130_test_app',Path(td)/'old-bootstrap.sqlite3') if args.old else None
        result=unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.loadTestsFromTestCase(ReleaseTests)); return 0 if result.wasSuccessful() else 1
if __name__=='__main__': raise SystemExit(main())
