#!/usr/bin/env python3
import argparse, importlib.util, os, sys, tempfile, unittest, json, asyncio
from datetime import date
from fractions import Fraction as F
from pathlib import Path
from unittest.mock import patch

class BlockTests(unittest.TestCase):
    def setUp(self):
        td=tempfile.TemporaryDirectory();self.addCleanup(td.cleanup);self.app.DB=Path(td.name)/'test.sqlite3';self.app.init();self.s={'user_id':1,'csrf':'test-csrf'}
        with self.app.db() as c:
            c.execute('INSERT INTO overtime_config VALUES(?,?,?)',(1,2026,3000))
            c.execute('INSERT INTO work_days VALUES(?,?,?,?,?,?)',(1,'2026-01-05',480,'',150,''))
    def save(self,blocks):
        with self.app.db() as c:c.execute('INSERT OR REPLACE INTO overtime_options VALUES(?,?,?,?)',(1,'2026-01-05',150,json.dumps({'v':2,'blocks':blocks})))
    def test_legacy_amounts_and_new_default(self):
        ot=self.app._sm_ot
        self.assertEqual(ot.breakdown(150,3000,(150,json.dumps([[True,False,2500],[False,True,0],[True,True,5000]]))),(9000,5250,6000,0,0))
        self.assertEqual(ot.blocks(150)[0][0],150);self.assertEqual(ot.breakdown(150,3000),(7500,0,0,0,0))
        self.assertEqual(ot.breakdown(0,3000),(0,0,0,0,0))
    def test_minutes_and_combined_premiums(self):
        self.save([[35,True,True,2500,0,0,0,0,0,0],[115,True,True,2500,2000,0,0,0,0,0]])
        v=dict(self.app.annual_rows(1,2026))[date(2026,1,5)]
        expected=F(35*3750+115*4350,60)
        self.assertEqual((v['ot_total'],v['ot_net'],v['ot_soka']),(expected,)*3);self.assertEqual(v['extra'],150)
    def test_night_tax_and_sv_limits(self):
        ot=self.app._sm_ot
        b=[[60,True,True,2500,2500,0,0,25,0,3000]]
        self.assertEqual(ot.breakdown(60,3000,(60,json.dumps({'v':2,'blocks':b}))),(4500,4500,3750,750,625))
        b[0][9]=6000
        self.assertEqual(ot.breakdown(60,6000,(60,json.dumps({'v':2,'blocks':b}))),(9000,9000,7750,1250,625))
    def test_paid_premium_and_statutory_caps(self):
        ot=self.app._sm_ot
        # 20% actually paid at 30 EUR: 6 EUR tax free, 5 EUR SV free.
        b=[[60,True,True,2500,2000,0,0,25,0,3000]]
        self.assertEqual(ot.breakdown(60,3000,(60,json.dumps({'v':2,'blocks':b}))),(4350,4350,3750,600,500))
        b=[[60,True,True,0,4000,5000,12500,40,125,3000]]
        self.assertEqual(ot.breakdown(60,3000,(60,json.dumps({'v':2,'blocks':b}))),(9450,9450,4500,4950,4125))
    def test_independent_soka_net_and_actual_statement(self):
        a=self.app; before=a.soka_ledger(1,2026)[0]['ordinary']
        self.save([[60,True,False,0,2500,0,0,25,0,3000],[90,False,True,0,2500,0,0,25,0,3000]])
        v=dict(a.annual_rows(1,2026))[date(2026,1,5)]
        self.assertEqual((v['ot_soka'],v['ot_net'],v['ot_taxfree'],v['ot_svfree']),(3000,5625,1125,F(1875,2)))
        self.assertEqual(a.soka_ledger(1,2026)[0]['ordinary']-before,F(3000)*F('16.63')/100)
        with a.db() as c:c.execute('INSERT INTO soka_month VALUES(1,2026,1,300000,NULL)')
        self.assertEqual(a.soka_ledger(1,2026)[0]['ordinary'],F(300000)*F('16.63')/100)
        self.assertEqual(sum(v['ot_net'] for d,v in a.annual_rows(2,2026)),0)
    def test_payroll_exempt_amounts(self):
        a=self.app;self.save([[60,True,True,2500,2500,0,0,0,0,0],[90,False,False,0,0,0,0,0,0,0]])
        n=a.net_config(1,2026,1);before=dict(a.net_calculate(1,2026,1,n))
        self.save([[60,True,True,2500,2500,0,0,25,0,3000],[90,False,False,0,0,0,0,0,0,0]])
        after=dict(a.net_calculate(1,2026,1,n))
        self.assertEqual(after['Brutto vor Pensionskasse'],before['Brutto vor Pensionskasse']);self.assertEqual(before['Steuerbrutto']-after['Steuerbrutto'],750)
        self.assertEqual(after['Davon steuerfreie SFN-Zuschläge'],750);self.assertEqual(after['Davon SV-freie SFN-Zuschläge'],625)
        self.assertGreaterEqual(after['Voraussichtlicher Nettolohn'],before['Voraussichtlicher Nettolohn'])
    def test_block_validation_and_stale_post(self):
        a=self.app;fields={'csrf':'test-csrf','day':'2026-01-05','minutes':'150','block_count':'2','duration_0':'35','duration_1':'115','premium_0':'25','premium_1':'25','night_1':'20','night_cap_1':'25','tax_base_1':'30','soka_0':'1','net_1':'1'}
        class R:
            def __init__(self,f):self.f=f
            async def form(self):return self.f
        with patch.object(a,'session',return_value=self.s):
            def post(f):return asyncio.run(a.save_overtime_options(R(f))).status_code
            self.assertEqual(post(fields),303)
            with a.db() as c:original=c.execute('SELECT payload FROM overtime_options').fetchone()[0]
            for k,v in [('duration_0','36'),('duration_1','0'),('premium_1','NaN'),('tax_base_1',''),('night_cap_1','100'),('csrf','wrong')]:self.assertIn(post({**fields,k:v}),(400,403))
            self.assertEqual(post({'csrf':'test-csrf','day':'2026-01-05','minutes':'150','premium_0':'0','premium_1':'0','premium_2':'0'}),409)
            with a.db() as c:self.assertEqual(c.execute('SELECT payload FROM overtime_options').fetchone()[0],original)
        page=a.entry_page(self.s,2026,1).body
        self.assertIn(b'name="hours_1" value="1,9167"',page);self.assertIn(b'/overtime-ui.js',page);self.assertIn(b'data-ot-action="split"',page)
        self.assertIn(b'entry_blocks',a.overtime_ui().body);self.assertIn('block_count',__import__('inspect').getsource(a.parse_entry_blocks))
    def test_stale_duration_and_schema(self):
        a=self.app;self.save([[150,True,True,2500,0,0,0,0,0,0]])
        with a.db() as c:c.execute("UPDATE work_days SET extra=60 WHERE user_id=1 AND day='2026-01-05'");self.assertEqual(c.execute('PRAGMA user_version').fetchone()[0],3)
        v=dict(a.annual_rows(1,2026))[date(2026,1,5)];self.assertEqual((v['ot_total'],v['ot_net'],v['ot_soka']),(3000,0,0))

def main():
    p=argparse.ArgumentParser();p.add_argument('--app',default='/opt/stunden-manager/app/main.py');a=p.parse_args();app=Path(a.app).resolve()
    with tempfile.TemporaryDirectory() as td:
        os.environ['SM_DB']=str(Path(td)/'bootstrap.sqlite3');spec=importlib.util.spec_from_file_location('block_test_app',app);m=importlib.util.module_from_spec(spec);sys.modules[spec.name]=m;spec.loader.exec_module(m);BlockTests.app=m
        return 0 if unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.loadTestsFromTestCase(BlockTests)).wasSuccessful() else 1
if __name__=='__main__':raise SystemExit(main())
