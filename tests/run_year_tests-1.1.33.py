#!/usr/bin/env python3
import argparse, importlib.util, os, sys, tempfile, unittest, json
from pathlib import Path
from decimal import Decimal as D
from unittest.mock import patch

class YearTests(unittest.TestCase):
    def setUp(self):
        td=tempfile.TemporaryDirectory(); self.addCleanup(td.cleanup)
        self.a.DB=Path(td.name)/'test.sqlite3'; self.a.init()
        self.s={'user_id':1,'csrf':'test-csrf'}
    def result(self,year,regular,**profile):
        a=self.a; n=a.net_config(1,year,1); n.update(dict(klasse='1',kids='1',young='1',kvz='2.9',pkv='0',rv='1',av='1',**profile))
        # Fixed monthly taxable/SV gross via fixture; isolate the contribution formula from hours and pension.
        cor=a.net_correction(1,year,1); x=dict(regular=regular,pension=0,bonus=0,holiday_bonus=0,winter=0,cor=cor,rate=3000,vacation=0,hours=0,cash=0,kug_minutes=0,t={'sw':0})
        with patch.object(a,'net_month_inputs',return_value=x):
            details={}; out=dict(a.net_calculate(1,year,1,n,[],details)); return out,details
    def test_new_account_neutral_defaults(self):
        a=self.a; cfg=a.config(1,2026); net=a.net_config(1,2026,1)
        self.assertEqual((cfg['jan_cents'],cfg['apr_cents'],cfg['pension_cents']),(2500,2600,0))
        self.assertEqual(a.vacation_config(1,2026)['carry'],0)
        self.assertEqual((net['advance'],net['vl'],net['church']),('0','0','0'))
        self.assertEqual(a._sm_payroll.monthly_vl({'vl_enabled':'1'},60,0,cents_round=a.cents_round),(0,0))
    def test_caps_2027(self):
        out,_=self.result(2027,1000000)
        self.assertEqual(out['Krankenversicherung / private KV+PV'],55781)
        self.assertEqual(out['Pflegeversicherung'],11475)
        self.assertEqual(out['Rentenversicherung'],82305)
        self.assertEqual(out['Arbeitslosenversicherung'],11505)
    def test_caps_2026_unchanged(self):
        out,_=self.result(2026,1000000)
        self.assertEqual(out['Krankenversicherung / private KV+PV'],50859)
        self.assertEqual(out['Pflegeversicherung'],10463)
        self.assertEqual(out['Rentenversicherung'],78585)
        self.assertEqual(out['Arbeitslosenversicherung'],10985)
    def test_below_caps(self):
        out,_=self.result(2027,400000)
        self.assertEqual([out[k] for k in ('Krankenversicherung / private KV+PV','Pflegeversicherung','Rentenversicherung','Arbeitslosenversicherung')],[35000,7200,37200,5200])
    def test_pap_transition_uses_same_algorithm_and_inputs(self):
        a=self.a
        with patch.object(a,'pap2026',wraps=a.pap2026) as p:
            out,details=self.result(2027,400000)
            args=p.call_args.kwargs; tax=a.pap2026(**args)
            self.assertEqual(out['Lohnsteuer laufend'],tax['LSTLZZ']); self.assertEqual(args['RE4'],400000)
            self.assertIn(('Lohnsteuer-Grundlage','PAP 2026 – BMF-Übergangsregelung vom 04.12.2026'),details['tax'])
    def test_future_year_not_released(self):
        with self.assertRaises(ValueError):self.result(2028,400000)
    def test_kug_no_previous_year_table_fallback(self):
        a=self.a
        with a.db() as c:c.execute('INSERT INTO kug_tables VALUES(?,?,?,?)',(2026,json.dumps({'1':[],'2':[]}), 'test','2026-01-01'))
        q={k:D(v) for k,v in a.net_config(1,2027,1).items()}; x=dict(t={'sw':60},cor=a.net_correction(1,2027,1),kug_minutes=480,rate=3000,pension=0)
        self.assertIsNone(a.kug_estimate(1,2027,1,x,q,10000)[0]); x['cor']['kug']='42.00';self.assertEqual(a.kug_estimate(1,2027,1,x,q,10000)[0],4200)
    def test_ui_provisional_and_future(self):
        a=self.a; b=a.net_page(self.s,2027,1).body.decode(); self.assertIn('Vorläufige Nettolohnprognose 2027',b); self.assertIn('Voraussichtliche Auszahlung',b); self.assertIn('KV-Zusatzbeitrag',b)
        self.assertNotIn('Vorläufige Nettolohnprognose 2027',a.net_page(self.s,2026,1).body.decode());self.assertIn('noch nicht freigegeben',a.net_page(self.s,2028,1).body.decode())
    def test_advance_2027(self):
        a=self.a; out,_=self.result(2027,50000,advance='1000');self.assertEqual(out['Abschlag'],0);out,_=self.result(2027,400000,advance='1000');self.assertEqual(out['Abschlag'],-100000)

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--app',required=True);args=p.parse_args()
    with tempfile.TemporaryDirectory() as td:
        os.environ['SM_DB']=str(Path(td)/'bootstrap.sqlite3');spec=importlib.util.spec_from_file_location('year_test_app',args.app);a=importlib.util.module_from_spec(spec);sys.modules[spec.name]=a;spec.loader.exec_module(a);YearTests.a=a
        sys.exit(0 if unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.loadTestsFromTestCase(YearTests)).wasSuccessful() else 1)
