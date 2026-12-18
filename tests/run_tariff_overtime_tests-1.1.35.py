#!/usr/bin/env python3
import argparse, importlib.util, os, sys, tempfile, unittest, sqlite3, json, asyncio
from datetime import date
from fractions import Fraction as F
from pathlib import Path
from unittest.mock import patch
from types import SimpleNamespace

class TariffTests(unittest.TestCase):
    def setUp(self):
        td=tempfile.TemporaryDirectory();self.addCleanup(td.cleanup);self.app.DB=Path(td.name)/'test.sqlite3';self.app.init();self.s={'user_id':1,'csrf':'test-csrf'}
    def seed(self):
        with self.app.db() as c:
            c.execute('INSERT INTO overtime_config VALUES(?,?,?)',(1,2026,3000))
            c.execute('INSERT INTO work_days VALUES(?,?,?,?,?,?)',(1,'2026-01-05',480,'',150,''))
    def choose(self,items):
        with self.app.db() as c:c.execute('INSERT OR REPLACE INTO overtime_options VALUES(?,?,?,?)',(1,'2026-01-05',150,json.dumps(items)))
    def test_exact_monthly_gain_for_30_and_35(self):
        a=self.app
        for allowance,expected in [(30,F(5,2)),(35,F(300,103))]:
            cfg=dict(carry=F(0),allowance=allowance,snapshots={})
            rows=a.vacation_ledger(cfg,set());self.assertEqual(rows[0]['opening'],0);self.assertEqual(rows[1]['opening']/12,expected);self.assertEqual(rows[0]['pending']/12,expected);self.assertEqual(a.vacation_carry(cfg,set()),allowance)
    def test_unpaid_intervals_14_15_and_year_boundary(self):
        calc=self.app._sm_vacation.employment_days
        self.assertEqual(calc(2026,[(date(2026,2,1),date(2026,2,14))])[2],30)
        self.assertEqual(calc(2026,[(date(2026,2,1),date(2026,2,15))])[2],13)
        self.assertEqual(calc(2026,[(date(2026,2,1),date(2026,2,28))])[2],0)
        periods=[(date(2026,12,24),date(2027,1,3)),(date(2027,1,3),date(2027,1,8))]
        self.assertEqual(calc(2026,periods)[12],23);self.assertEqual(calc(2027,periods)[1],23)
    def test_real_config_and_user_isolation(self):
        a=self.app
        with a.db() as c:c.execute("INSERT INTO vacation_unpaid_periods(user_id,start,end) VALUES(1,'2026-04-01','2026-04-15')")
        self.assertEqual(a.vacation_config(1,2026)['employment_days'][4],15);self.assertEqual(a.vacation_config(2,2026)['employment_days'][4],30)
        self.assertEqual(a.vacation_ledger(a.vacation_config(1,2026),set())[3]['pending']/12,F(150,103))
        self.assertEqual(sum(v['work'] for d,v in a.annual_rows(1,2026)),sum(v['work'] for d,v in a.annual_rows(2,2026)))
    def test_year_end_rounds_current_balance_and_keeps_confirmed_snapshot(self):
        a=self.app;cfg=dict(carry=F(5,2),allowance=35,snapshots={},employment_days={12:20})
        self.assertEqual(a.vacation_carry(cfg,set()),F(73,2)) # 350/10.3 -> 34, plus 2.5 older
        cfg['snapshots']={date(2026,12,31):(F(7,3),12345)}
        self.assertEqual(a.vacation_carry(cfg,set()),F(7,3))
    def test_financial_and_day_ledger_share_balance_and_latest_statement(self):
        a=self.app
        with a.db() as c:
            c.execute("INSERT INTO vacation_pay_config VALUES(1,2026,200000,'16.63')")
            c.execute("INSERT INTO soka_snapshots(user_id,day,days,cents,created) VALUES(1,'2026-04-15','20',180000,'a')")
            c.execute("INSERT INTO soka_snapshots(user_id,day,days,cents,created) VALUES(1,'2026-04-30','21',190000,'b')")
        financial=a.soka_ledger(1,2026);ledger=a.vacation_ledger(a.vacation_config(1,2026),set())
        self.assertEqual(financial[3]['transfer'],190000)
        for f,d in zip(financial,ledger):self.assertEqual(sum(b[1] for b in f['buckets']),d['next_balance']/12)
    def test_overtime_legacy_and_per_hour_independent_options(self):
        a=self.app;self.seed();before=dict(a.annual_rows(1,2026))[date(2026,1,5)]
        self.assertEqual((before['ot_total'],before['ot_net'],before['ot_soka']),(7500,0,0))
        self.choose([(True,False,2500),(False,True,0),(True,True,5000)])
        after=dict(a.annual_rows(1,2026))[date(2026,1,5)]
        self.assertEqual((after['ot_total'],after['ot_net'],after['ot_soka']),(9000,5250,6000))
        self.assertEqual(after['extra'],150);self.assertEqual(after['work'],before['work'])
        self.assertEqual(sum(v['ot_net'] for d,v in a.annual_rows(2,2026)),0)
    def test_overtime_payroll_soka_and_actual_override(self):
        a=self.app;self.seed();before=a.soka_ledger(1,2026)[0]['ordinary'];r0=dict(a.net_calculate(1,2026,1,a.net_config(1,2026,1)))
        self.choose([(True,False,2500),(False,True,0),(True,True,5000)])
        after=a.soka_ledger(1,2026)[0]['ordinary'];r1=dict(a.net_calculate(1,2026,1,a.net_config(1,2026,1)))
        self.assertEqual(after-before,F(6000)*F('16.63')/100);self.assertEqual(r1['Brutto vor Pensionskasse']-r0['Brutto vor Pensionskasse'],5250);self.assertEqual(r1['Davon Überstundenvergütung'],5250)
        with a.db() as c:c.execute('INSERT INTO soka_month VALUES(1,2026,1,300000,NULL)')
        self.assertEqual(a.soka_ledger(1,2026)[0]['ordinary'],F(300000)*F('16.63')/100)
    def test_overtime_route_validation_and_stale_duration(self):
        a=self.app;self.seed();fields={'csrf':'test-csrf','day':'2026-01-05','minutes':'150','soka_0':'1','premium_0':'25','premium_1':'0','net_1':'1','premium_2':'50'}
        class R:
            def __init__(self,f):self.f=f
            async def form(self):return self.f
        with patch.object(a,'session',return_value=self.s):
            self.assertEqual(asyncio.run(a.save_overtime_options(R(fields))).status_code,303)
            self.assertEqual(asyncio.run(a.save_overtime_options(R({**fields,'minutes':'120'}))).status_code,409)
            self.assertEqual(asyncio.run(a.save_overtime_options(R({**fields,'csrf':'falsch'}))).status_code,403)
            self.assertEqual(asyncio.run(a.save_overtime_options(R({**fields,'premium_0':'NaN'}))).status_code,400)
        self.assertIn(b'name="premium_2"',a.entry_page(self.s,2026,1).body)
        with a.db() as c:c.execute("UPDATE work_days SET extra=60 WHERE user_id=1 AND day='2026-01-05'")
        self.assertEqual(dict(a.annual_rows(1,2026))[date(2026,1,5)]['ot_soka'],0)
    def test_unpaid_route_and_settings(self):
        a=self.app
        with patch.object(a,'session',return_value=self.s):
            self.assertEqual(a.save_unpaid_period(None,'test-csrf',2026,'2026-01-01','2026-01-15',0).status_code,303)
            self.assertEqual(a.save_unpaid_period(None,'wrong',2026,'2026-02-01','2026-02-15',0).status_code,403)
            self.assertEqual(a.save_unpaid_period(None,'test-csrf',2026,'2026-02-15','2026-02-01',0).status_code,400)
        self.assertIn(b'action="/soka-unbezahlt"',a.settings_page(self.s,year=2026).body)
        with a.db() as c:pid=c.execute('SELECT id FROM vacation_unpaid_periods').fetchone()[0]
        with patch.object(a,'session',return_value={'user_id':2,'csrf':'test-csrf'}):a.save_unpaid_period(None,'test-csrf',2026,'','',pid)
        self.assertEqual(a.vacation_config(1,2026)['employment_days'][1],16)
        with patch.object(a,'session',return_value=self.s):a.save_unpaid_period(None,'test-csrf',2026,'','',pid)
        self.assertEqual(a.vacation_config(1,2026)['employment_days'][1],30)
    def test_migrate_v1_preserves_records_and_repeat_is_safe(self):
        a=self.app;self.seed()
        with a.db() as c:
            c.execute('DROP TABLE holiday_work');c.execute('DROP TABLE overtime_options');c.execute('DROP TABLE vacation_unpaid_periods');c.execute('PRAGMA user_version=1')
        self.assertTrue(a.migrate_schema());self.assertFalse(a.migrate_schema())
        with a.db() as c:
            self.assertEqual(c.execute('PRAGMA user_version').fetchone()[0],3);self.assertEqual(c.execute('SELECT extra FROM work_days').fetchone()[0],150);self.assertEqual(c.execute('SELECT count(*) FROM overtime_options').fetchone()[0],0)
    def test_schema_v2_migration_rollback(self):
        a=self.app
        with a.db() as c:
            c.execute('DROP TABLE holiday_work');c.execute('DROP TABLE overtime_options');c.execute('DROP TABLE vacation_unpaid_periods');c.execute('PRAGMA user_version=1')
        original=a._sm_db._schema_v2
        def fail(c):original(c);raise RuntimeError('Test')
        with patch.object(a._sm_db,'_schema_v2',side_effect=fail):
            with self.assertRaises(RuntimeError):a.migrate_schema()
        with a.db() as c:
            self.assertEqual(c.execute('PRAGMA user_version').fetchone()[0],1);self.assertFalse(c.execute("SELECT 1 FROM sqlite_master WHERE name='overtime_options'").fetchone())

def main():
    p=argparse.ArgumentParser();p.add_argument('--app',default='/opt/stunden-manager/app/main.py');a=p.parse_args();app=Path(a.app).resolve()
    with tempfile.TemporaryDirectory() as td:
        os.environ['SM_DB']=str(Path(td)/'bootstrap.sqlite3');spec=importlib.util.spec_from_file_location('tariff_test_app',app);m=importlib.util.module_from_spec(spec);sys.modules[spec.name]=m;spec.loader.exec_module(m);TariffTests.app=m
        return 0 if unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.loadTestsFromTestCase(TariffTests)).wasSuccessful() else 1
if __name__=='__main__':raise SystemExit(main())
