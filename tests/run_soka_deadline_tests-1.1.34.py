#!/usr/bin/env python3
import argparse, importlib.util, os, sys, tempfile, unittest, copy
from datetime import date
from fractions import Fraction as F
from pathlib import Path
class DeadlineTests(unittest.TestCase):
    def setUp(self):
        td=tempfile.TemporaryDirectory(); self.addCleanup(td.cleanup)
        self.app.DB=Path(td.name)/'test.sqlite3'; self.app.init()
        self.s={'user_id':1,'csrf':'test-csrf'}
    def test_regular_and_seasonal_boundaries(self):
        f=self.app._sm_vacation.soka_deadline_status
        for k in ('regular','seasonal'):
            self.assertEqual(f(2025,k,date(2026,12,31)),(date(2026,12,31),date(2027,12,31),'Reguläre Urlaubsfrist läuft'))
            self.assertIn('Entschädigung prüfen',f(2025,k,date(2027,1,1))[2]); self.assertIn('Entschädigung prüfen',f(2025,k,date(2027,12,31))[2]); self.assertIn('abgelaufen',f(2025,k,date(2028,1,1))[2])
    def test_sickness_boundaries(self):
        f=self.app._sm_vacation.soka_deadline_status
        self.assertEqual(f(2025,'sickness',date(2027,3,31)),(date(2027,3,31),date(2028,3,31),'Reguläre Urlaubsfrist läuft'))
        self.assertIn('Entschädigung prüfen',f(2025,'sickness',date(2027,4,1))[2]); self.assertIn('Entschädigung prüfen',f(2025,'sickness',date(2028,3,31))[2]); self.assertIn('abgelaufen',f(2025,'sickness',date(2028,4,1))[2])
        with self.assertRaises(ValueError): f(2025,'unknown',date(2027,1,1))
    def test_projection_risks_are_read_only(self):
        ledger=[dict(month=m,rates=[(2025,F(12),F(25000)),(2026,F(1),F(20000)),(2024,F(0),F(0))]) for m in range(1,13)]
        before=copy.deepcopy(ledger); f=self.app._sm_vacation.soka_projection_risks
        self.assertEqual(f(ledger,2026),[]); risks=f(ledger,2027);self.assertEqual([(o,m,n) for o,m,n,s in risks],[(2025,1,F(12)),(2025,4,F(12))]);self.assertEqual(ledger,before)
    def test_old_balance_warning_and_snapshot_authority(self):
        a=self.app
        with a.db() as c:c.execute("INSERT INTO soka_snapshots(user_id,day,days,cents,created) VALUES(1,'2025-12-31','12',400000,'2026-01-01')")
        self.assertEqual(a.vacation_config(1,2028)['carry'],82)
        self.assertIn('trotz erreichter Regelfrist',a.soka_detail(1,2028))
        self.assertIn(b'Alturlaub: Bestand unter Vorbehalt',a.planning_page(self.s,2028).body)
        with a.db() as c:c.execute("INSERT INTO soka_snapshots(user_id,day,days,cents,created) VALUES(1,'2027-12-31','0',0,'2028-01-01')")
        self.assertEqual(a.vacation_config(1,2028)['carry'],0);self.assertNotIn('trotz erreichter Regelfrist',a.soka_detail(1,2028))
        self.assertEqual(a.vacation_ledger(a.vacation_config(1,2028),set())[0]['opening'],0)
    def test_separate_record_status_and_user_isolation(self):
        a=self.app
        with a.db() as c:
            c.execute("INSERT INTO soka_deadlines VALUES(1,2022,'regular',123456)")
            c.execute("INSERT INTO soka_deadlines VALUES(2,2022,'regular',876543)")
        html=a.soka_settings(self.s,2026); self.assertIn('Regelfristen abgelaufen',html);self.assertIn(a.money(123456),html);self.assertNotIn(a.money(876543),html)
        with a.db() as c:self.assertEqual(c.execute('SELECT COUNT(*) FROM soka_deadlines').fetchone()[0],2)
    def test_existing_month_model_and_january_placeholder(self):
        a=self.app;cfg=dict(carry=F(12),allowance=35,snapshots={})
        d=date(2026,1,5);before=a.vacation_ledger(cfg,{d}); table=a.budget_table(cfg,{d});self.assertIn('Alturlaub: Bestand unter Vorbehalt',table);self.assertEqual(a.vacation_ledger(cfg,{d}),before)
        self.assertEqual(before[0]['paid'],[d]);self.assertEqual(before[1]['opening'],F(132)+F(3600,103))
        self.assertIn('<tr><td>Januar</td><td>2026</td><td>0,00</td><td>–</td></tr>',a.soka_detail(1,2026))
def main():
    p=argparse.ArgumentParser();p.add_argument('--app',default='/opt/stunden-manager/app/main.py');a=p.parse_args();app=Path(a.app).resolve()
    with tempfile.TemporaryDirectory() as td:
        os.environ['SM_DB']=str(Path(td)/'bootstrap.sqlite3');spec=importlib.util.spec_from_file_location('deadline_test_app',app);m=importlib.util.module_from_spec(spec);sys.modules[spec.name]=m;spec.loader.exec_module(m);DeadlineTests.app=m
        return 0 if unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.loadTestsFromTestCase(DeadlineTests)).wasSuccessful() else 1
if __name__=='__main__':raise SystemExit(main())
