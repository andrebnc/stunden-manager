#!/usr/bin/env python3
import argparse, asyncio, importlib.util, json, os, sys, tempfile, unittest
from pathlib import Path
from datetime import date
from unittest.mock import patch
from fractions import Fraction
class R:
    def __init__(self,f=None):self.f=f
    async def form(self):return self.f
class EntryPayoutTests(unittest.TestCase):
    def setUp(self):
        td=tempfile.TemporaryDirectory();self.addCleanup(td.cleanup)
        self.a=self.app;self.a.DB=Path(td.name)/'test.sqlite3';self.a.init();self.s={'user_id':1,'csrf':'test-csrf'}
        with self.a.db() as c:
            c.execute('INSERT INTO overtime_config VALUES(1,2026,3000)')
            c.execute("INSERT INTO work_days VALUES(1,'2026-01-05',480,'',120,'')")
        self.f={'csrf':'test-csrf','day':'2026-01-05','minutes':'120','kind':'manual','block_count':'1','hours_0':'2','premium_0':'25','unified':'1','entry_origin':''}
    def post(self,fields):
        with patch.object(self.a,'session',return_value=self.s):return asyncio.run(self.a.save_overtime_options(R(fields)))
    def row(self,d=date(2026,1,5)):return dict(self.a.annual_rows(1,2026))[d]
    def test_paid_checkbox_and_monthly_payroll(self):
        before=dict(self.a.net_calculate(1,2026,1,self.a.net_config(1,2026,1)))['Brutto vor Pensionskasse']
        soka0=self.a.soka_ledger(1,2026)[0]['ordinary']
        r=self.post({**self.f,'paid_0':'1'});self.assertEqual(r.status_code,303);self.assertEqual(r.headers['location'],'/?year=2026&month=1#ot-2026-01-05')
        v=self.row();self.assertEqual((v['ot_total'],v['ot_net'],v['ot_soka']),(7500,7500,7500))
        self.assertEqual(dict(self.a.net_calculate(1,2026,1,self.a.net_config(1,2026,1)))['Brutto vor Pensionskasse']-before,7500)
        self.assertEqual(self.a.soka_ledger(1,2026)[0]['ordinary']-soka0,Fraction(7500)*Fraction('16.63')/100)
        self.assertEqual(self.post(self.f).status_code,303)
        v=self.row();self.assertEqual((v['ot_total'],v['ot_net'],v['ot_soka']),(7500,0,0))
    def test_tax_free_unchanged(self):
        self.assertEqual(self.post({**self.f,'paid_0':'1','night_0':'25','night_cap_0':'25','tax_base_0':'30'}).status_code,303)
        v=self.row();self.assertEqual((v['ot_total'],v['ot_net'],v['ot_soka'],v['ot_taxfree'],v['ot_svfree']),(9000,9000,7500,1500,1250))
    def test_legacy_preserved_and_deliberate_conversion(self):
        old=json.dumps({'v':2,'blocks':[[120,True,False,2500,0,0,0,0,0,0]]})
        with self.a.db() as c:c.execute('INSERT INTO overtime_options VALUES(?,?,?,?)',(1,'2026-01-05',120,old))
        p=self.a.entry_page(self.s,2026,1).body;self.assertIn(b'legacy_soka',p);self.assertIn(b'Altzuordnung beibehalten',p)
        self.assertEqual(self.post({**self.f,'paid_0':'legacy_soka'}).status_code,303)
        self.assertEqual((self.row()['ot_net'],self.row()['ot_soka']),(0,7500))
        self.assertEqual(self.post({**self.f,'paid_0':'1'}).status_code,303)
        self.assertEqual((self.row()['ot_net'],self.row()['ot_soka']),(7500,7500))
    def test_moved_controls_and_week_return(self):
        p=self.a.entry_page(self.s,2026,1).body;overview=self.a.overtime_page(self.s,2026).body
        self.assertIn(b'berstunden werden als Lohn ausgezahlt',p);self.assertIn(b'ot-amounts',p);self.assertIn(b'Gesamtwert:',p);self.assertIn(b'name="paid_0"',p)
        self.assertNotIn(b'action="/ueberstunden-optionen"',overview);self.assertIn(b'In Eingabe bearbeiten',overview)
        with patch.object(self.a,'session',return_value=self.s):w=self.a.week_page(R(),'2026-01-05').body
        self.assertNotIn(b'name="paid_0"',w);self.assertNotIn(b'data-entry-day=',w);self.assertIn(b'name="days"',w)
        r=self.post({**self.f,'entry_origin':'2026-01-05','paid_0':'1'});self.assertEqual(r.headers['location'],'/woche?beginn=2026-01-05#ot-2026-01-05')
        self.assertEqual(self.post({**self.f,'entry_origin':'2026-01-12'}).status_code,400)
    def test_holiday_credit_paid_without_double_bonus(self):
        with patch.object(self.a,'session',return_value=self.s):self.assertEqual(self.a.save_day(R(),'test-csrf','2026-06-04','8','','0','','','0').status_code,303)
        d=date(2026,6,4);p=self.a.entry_page(self.s,2026,6).body;self.assertIn(b'Feiertagsgutschrift',p);self.assertIn(b'name="paid_0"',p)
        f={**self.f,'day':str(d),'kind':'holiday','minutes':'1440','hours_0':'24','premium_0':'0','paid_0':'1'}
        self.assertEqual(self.post(f).status_code,303);v=self.row(d);self.assertEqual((v['holiday_credit'],v['ot_net'],v['ot_soka']),(1440,72000,72000))
        self.assertEqual(self.post({**f,'premium_0':'25'}).status_code,400)
        self.assertEqual(self.post({**f,'paid_0':'0'}).status_code,303);self.assertEqual(self.row(d)['ot_net'],0)
    def test_invalid_stale_and_csrf(self):
        for fields,code in [({'paid_0':'bad'},400),({'minutes':'60','hours_0':'1'},409),({'csrf':'wrong'},403),({'hours_0':'1'},400)]:self.assertEqual(self.post({**self.f,**fields}).status_code,code)
        with self.a.db() as c:self.assertEqual(c.execute('SELECT count(*) FROM overtime_options').fetchone()[0],0)
    def test_ajax_refresh_and_live_preview_contract(self):
        save=self.a.save_ui().body;ot=self.a.overtime_ui().body
        self.assertIn(b'freshEditor',save);self.assertIn(b'sm-overtime-refresh',save);self.assertIn(b'sm-overtime-refresh',ot);self.assertIn(b'out.textContent',ot);self.assertIn(b'entry_blocks',ot);self.assertIn(b'data-entry-form',ot);self.assertIn(b'dataset.otReady',ot)
def main():
    p=argparse.ArgumentParser();p.add_argument('--app',default='/opt/stunden-manager/app/main.py');a=p.parse_args();app=Path(a.app).resolve()
    with tempfile.TemporaryDirectory() as td:
        os.environ['SM_DB']=str(Path(td)/'bootstrap.sqlite3');spec=importlib.util.spec_from_file_location('entry_payout_test_app',app);m=importlib.util.module_from_spec(spec);sys.modules[spec.name]=m;spec.loader.exec_module(m);EntryPayoutTests.app=m
        return 0 if unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.loadTestsFromTestCase(EntryPayoutTests)).wasSuccessful() else 1
if __name__=='__main__':raise SystemExit(main())
