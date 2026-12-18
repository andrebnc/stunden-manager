#!/usr/bin/env python3
import argparse, importlib.util, os, runpy, sys, tempfile, unittest
from pathlib import Path
from datetime import date, timedelta
D=date.fromisoformat

class LFZTests(unittest.TestCase):
    def setUp(self):
        td=tempfile.TemporaryDirectory(); self.addCleanup(td.cleanup)
        self.app.DB=Path(td.name)/'test.sqlite3'; self.app.init()
    def seed(self, periods, block, uid=1):
        with self.app.db() as c:
            gid=c.execute('INSERT INTO au_groups(user_id,label,icd,block,rate,remind) VALUES(?,?,?,?,?,?)',(uid,'Test','A01',block,None,0)).lastrowid
            for a,b in periods:
                pid=c.execute('INSERT INTO au_periods(user_id,group_id,start,end) VALUES(?,?,?,?)',(uid,gid,a.isoformat(),b.isoformat())).lastrowid
                self.app.au_sync_range(c,uid,gid,pid,a,b)
        return gid
    def metric(self,periods,block,today):
        a=self.app.au_metrics(periods,D(block),D(today))
        b=self.monitor['au_metrics'](periods,D(block),D(today))
        self.assertEqual(a,b); return a
    def test_expired_block_synthetic_payroll_case(self):
        periods=[(D('2026-01-15'),D('2026-02-25')),(D('2026-02-27'),D('2026-03-06'))]
        self.seed(periods,'2023-01-15')
        counts=self.app.au_lfz_day_counts(1)
        self.assertEqual(counts[D('2026-02-27')],43)
        row=dict(self.app.annual_rows(1,2026,False))[D('2026-02-27')]
        self.assertEqual(row['sick'],0); self.assertGreater(row['unpaid'],0)
        m=self.metric(periods,'2023-01-15','2026-03-06')
        self.assertEqual((m['lfz'],m['used'],m['remaining'],m['active'],m['due']),(0,0,546,False,None))
    def test_new_block_retains_previous_history(self):
        periods=[(D('2025-11-20'),D('2025-12-31')),(D('2026-01-02'),D('2026-01-08'))]
        self.seed(periods,'2026-01-01')
        self.assertEqual(self.app.au_lfz_day_counts(1)[D('2026-01-02')],43)
        m=self.metric(periods,'2026-01-01','2026-01-08')
        self.assertEqual((m['lfz'],m['used'],m['remaining']),(0,7,539))
    def test_continuous_across_block_boundary_overlap(self):
        periods=[(D('2025-12-01'),D('2026-01-10')),(D('2025-12-31'),D('2026-01-12'))]
        self.seed(periods,'2023-01-01')
        c=self.app.au_lfz_day_counts(1)
        self.assertEqual((len(c),c[D('2026-01-11')],c[D('2026-01-12')]),(43,42,43))
        m=self.metric(periods,'2023-01-01','2026-01-12')
        self.assertEqual((m['used'],m['lfz']),(31,0))
    def test_six_month_boundary_outside_block(self):
        p=[(D('2026-01-01'),D('2026-02-11')),(D('2026-08-12'),D('2026-08-14'))]
        self.seed(p,'2023-01-01'); self.assertEqual(self.app.au_lfz_day_counts(1)[D('2026-08-12')],1)
        self.assertEqual(self.metric(p,'2023-01-01','2026-08-14')['lfz'],39)
    def test_twelve_month_boundary_outside_block(self):
        p=[(D('2025-01-01'),D('2025-02-11')),(D('2025-06-01'),D('2025-06-10')),(D('2025-11-01'),D('2025-11-10')),(D('2026-01-01'),D('2026-01-03'))]
        self.seed(p,'2026-01-01'); self.assertEqual(self.app.au_lfz_day_counts(1)[D('2026-01-01')],1)
        self.assertEqual(self.metric(p,'2026-01-01','2026-01-03')['lfz'],39)
    def test_future_days_not_used_in_display(self):
        p=[(D('2026-02-01'),D('2026-03-30')),(D('2026-12-01'),D('2026-12-10'))]
        self.seed(p,'2023-01-01')
        self.assertEqual(self.metric(p,'2023-01-01','2026-02-10')['lfz'],32)
    def test_manual_paid_override_after_expired_block(self):
        p=[(D('2026-01-01'),D('2026-02-11')),(D('2026-02-13'),D('2026-02-20'))]
        self.seed(p,'2023-01-01')
        with self.app.db() as c: c.execute("UPDATE work_days SET lfz='Bezahlt' WHERE user_id=1 AND day='2026-02-13'")
        row=dict(self.app.annual_rows(1,2026,False))[D('2026-02-13')]
        self.assertGreater(row['sick'],0); self.assertEqual(row['unpaid'],0)
    def test_changing_block_does_not_change_lfz_counts(self):
        p=[(D('2026-01-01'),D('2026-02-11')),(D('2026-02-13'),D('2026-02-20'))]
        gid=self.seed(p,'2023-01-01'); self.seed([(D('2026-02-13'),D('2026-02-13'))],'2026-01-01',uid=2)
        before=self.app.au_lfz_day_counts(1)
        for block in ('2026-02-13','','2027-01-01'):
            with self.app.db() as c: c.execute('UPDATE au_groups SET block=? WHERE id=?',(block,gid))
            self.assertEqual(self.app.au_lfz_day_counts(1),before)
        self.assertEqual(len(before),50); self.assertEqual(self.app.au_lfz_day_counts(2),{D('2026-02-13'):1})
    def test_kg_limit_unchanged(self):
        p=[(D('2025-01-01'),D('2026-12-31'))]
        m=self.metric(p,'2025-01-01','2026-12-31')
        self.assertEqual(m['used'],730); self.assertEqual(m['remaining'],0); self.assertEqual(m['due'],D('2025-01-01')+timedelta(days=545))
        self.assertEqual(m['lfz'],0)

def main():
    p=argparse.ArgumentParser(); p.add_argument('--app',required=True); p.add_argument('--monitor',required=True); a=p.parse_args()
    with tempfile.TemporaryDirectory() as td:
        os.environ['SM_DB']=str(Path(td)/'bootstrap.sqlite3')
        path=Path(a.app).resolve(); sys.path.insert(0,str(path.parent))
        spec=importlib.util.spec_from_file_location('lfz_test_app',path); m=importlib.util.module_from_spec(spec); sys.modules[spec.name]=m; spec.loader.exec_module(m)
        LFZTests.app=m; LFZTests.monitor=runpy.run_path(a.monitor,run_name='lfz_monitor_test')
        return 0 if unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.loadTestsFromTestCase(LFZTests)).wasSuccessful() else 1
if __name__=='__main__': raise SystemExit(main())
