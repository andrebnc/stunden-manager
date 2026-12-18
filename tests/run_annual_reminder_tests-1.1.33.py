#!/usr/bin/env python3
import argparse, datetime as dt, runpy, sqlite3, sys, tempfile, unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from zoneinfo import ZoneInfo

class AnnualReminderTests(unittest.TestCase):
    def setUp(self):
        td=tempfile.TemporaryDirectory(); self.addCleanup(td.cleanup)
        self.db=Path(td.name)/'test.sqlite3'
        self.schema.migrate_schema(lambda: self.schema.db(self.db))
        with sqlite3.connect(self.db) as c:
            c.execute('INSERT INTO telegram_config(id,enabled,token,chat,revision) VALUES(1,1,?,?,1)',('test-token','000'))
        self.mod=runpy.run_path(str(self.monitor),run_name='annual_monitor_test')
        self.ns=self.mod['notify'].__globals__; self.ns['DB']=self.db
        self.ns['_tg']=SimpleNamespace(decrypt=lambda x:x)
        self.calls=[]; self.ok=True
        def send(token,chat,text):
            self.calls.append(text); return self.ok
        self.ns['telegram_send']=send
    def run_at(self,year,month,day,hour=19,minute=5):
        at=dt.datetime(year,month,day,hour,minute,tzinfo=ZoneInfo('Europe/Berlin'))
        with patch.object(self.ns['time'],'time',return_value=at.timestamp()):
            return self.mod['notify']({'checks':[]})
    def years(self):
        with sqlite3.connect(self.db) as c: return [r[0] for r in c.execute('SELECT year FROM payroll_reminder_sent ORDER BY year')]
    def test_schedule(self):
        for args in [(2027,1,4,19),(2027,1,5,18),(2027,1,5,20),(2027,2,5,19),(2026,12,5,19)]: self.run_at(*args)
        self.assertEqual(self.calls,[]); self.assertEqual(self.years(),[])
        self.run_at(2027,1,5); self.assertEqual(len(self.calls),1)
    def test_prompt_and_year(self):
        self.run_at(2027,1,5); text=self.calls[0]
        for term in ('2027','PAP','Sozialversicherung','Krankengeld','Entgeltfortzahlung','SOKA-BAU','Urlaubsvergütung','Saisonkurzarbeitergeld','Wintergeld','Mindestlohn','NRW','offizielle Quellen','Quellcode','Regressionstests','nicht ohne Rücksprache','KuG-Tabelle','ChatGPT-Projekt'):
            self.assertIn(term,text)
        self.assertLess(len(text.encode('utf-16-le'))//2,4096)
    def test_one_success_per_year_and_next_year(self):
        self.run_at(2027,1,5); self.run_at(2027,1,5,19,20); self.run_at(2027,1,6)
        self.assertEqual(self.years(),[2027]); self.assertEqual(len(self.calls),1)
        self.run_at(2028,1,5); self.assertEqual(self.years(),[2027,2028]); self.assertEqual(len(self.calls),2); self.assertIn('2028',self.calls[-1])
    def test_failed_delivery_and_catchup(self):
        self.ok=False; result=self.run_at(2027,1,5); self.assertEqual(result['level'],'warning'); self.assertEqual(self.years(),[])
        self.ok=True; result=self.run_at(2027,1,8); self.assertEqual(result['level'],'ok'); self.assertEqual(self.years(),[2027]); self.assertEqual(len(self.calls),2)
    def test_disabled_telegram(self):
        with sqlite3.connect(self.db) as c: c.execute('UPDATE telegram_config SET enabled=0 WHERE id=1')
        self.assertIsNone(self.run_at(2027,1,5)); self.assertEqual(self.calls,[]); self.assertEqual(self.years(),[])

if __name__=='__main__':
    p=argparse.ArgumentParser(); p.add_argument('--app',required=True); p.add_argument('--monitor',required=True); a=p.parse_args()
    sys.path.insert(0,str(Path(a.app).resolve().parent)); import sm_database
    AnnualReminderTests.schema=sm_database; AnnualReminderTests.monitor=a.monitor
    sys.exit(0 if unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.loadTestsFromTestCase(AnnualReminderTests)).wasSuccessful() else 1)
