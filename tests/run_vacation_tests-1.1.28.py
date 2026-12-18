#!/usr/bin/env python3
import argparse, ast, hashlib, importlib.util, os, subprocess, sys, tempfile, unittest
from datetime import date
from fractions import Fraction as F
from decimal import Decimal
from pathlib import Path
from unittest.mock import patch
from types import SimpleNamespace

BODY_HASHES = {'vacation_pay_config': '782d7472a1aa62afb58defda27d53cf9d2d4d248b109804ddda18e7f7eb2b74d', 'soka_config': 'bde84fb752811b456a29326d2d1cc58e6eca42b18db83e91de6b06a80007806a', 'soka_gains': '3bce68d8a1cbd833db38e79768663d8dcbf54489ccabab1293b68c6900d21ab3', 'reconcile_vacation_buckets': '6e619485c6b98af27b9d3afd22b00794a791edf98c688cd8ec7df5d671ab93ef', 'consume_vacation': 'cd8d5566a9d9cccb3bea203a8fd3ba27291333dcf0234606234cc444c558ab87', 'apply_vacation_pay': '4d7795ae141b561aabf623d4903f37f36c04855b7d359d39a592149df998c0f4', 'soka_ledger': 'ad11317bb6d1df04708a42871f6c20236b5ecaec505bf931854ce9ac8cfcc737', 'unpaid_vacation_dates': '4d615b0148c89d66738a4db8ffb3e0fd406a096acfb7f295f9beb9d162f07646', 'vacation_config': '128787a8ed95ee8dd70049dbeabd0dcaf86dec277723648b5d20122e91cc2dec', 'vacation_days': '36a93e83adb1bc3971721b7b291c12d17e6dc440d67aeb29d55d16e88a0acf6b', 'has_prior_statement': '1afb5a987bceee0013aaf7e1edd054496eea08320477877beaff290bf23a5761', 'opening_statement': '0ec2b3bac32a10cfc2ef9c4fe7f193b6ac2174b1000c7f814fc8c7f2d95030e4', 'soka_snapshots': '1d2454ff349278e2f9cd6bb791b285717935bdc6157c68faf47a00c6ce36e4b2', 'employment_days': '601d1c7d22e261adc79c63bf37330fdc04c12d0e56916bfa5b07ca4fc69d9180', 'monthly_gain': '5be77636e81f77c031886145bd2ce211345bd1c206d515954e778c2e4051a539', 'vacation_ledger': '264063477c888c253edd0166e31f43c6831ede6d45be73e98bbd279c3d8a905f', 'vacation_carry': '6c016156614df6121fb80d9bdb91e6c1ce7ed9078e020a6322034b7342378893', 'balances': '6091745d99f14755b2b0beb44999ad8b91cfc95d69d3506a38b6924b9c33ba81', 'deficit': 'd616f3e3479ea3555364529afa6a80adbc8c4444f3125cad91dfd8bd03b5e4da', 'new_deficits': '6aa24da12806b58c89def756e97385b73a1d598436ac2c8b3384d70102118742', 'soka_deadline_status': '06b595dcbfbd6fe39c83bbf35e5e4fc0db4ebaa520d7d4984bb406b7b3fd2636', 'soka_projection_risks': '9a346a2f2a8f788e08147ef411f3ee993b35007cde47bd9087659bd9e727d6af'}

class VacationTests(unittest.TestCase):
    def setUp(self):
        td=tempfile.TemporaryDirectory(); self.addCleanup(td.cleanup)
        self.app.DB=Path(td.name)/'test.sqlite3'; self.app.init()
    def test_function_bodies_unchanged(self):
        tree=ast.parse((self.app_path.parent/'sm_vacation.py').read_text())
        actual={n.name:hashlib.sha256(ast.dump(ast.Module(body=n.body,type_ignores=[]),include_attributes=False).encode()).hexdigest() for n in tree.body if isinstance(n,ast.FunctionDef)}
        self.assertEqual(actual,BODY_HASHES)
    def test_standalone_import_does_not_create_database(self):
        db=self.app.DB.parent/'unused.sqlite3'; env=dict(os.environ,SM_DB=str(db),PYTHONDONTWRITEBYTECODE='1')
        subprocess.run([sys.executable,'-c','import sys; sys.path.insert(0,sys.argv[1]); import sm_vacation; assert "main" not in sys.modules',str(self.app_path.parent)],env=env,check=True,cwd=self.app.DB.parent)
        self.assertFalse(db.exists())
    def test_exact_monthly_accrual_and_year_end(self):
        a=self.app; cfg=dict(carry=F(5,2),allowance=35,snapshots={})
        rows=a.vacation_ledger(cfg,set()); self.assertEqual(len(rows),12)
        for i,r in enumerate(rows):
            self.assertEqual(r['opening'],30+F(3600,103)*i); self.assertEqual(r['next_balance'],30+F(3600,103)*(i+1) if i<11 else 450)
        self.assertEqual(a.vacation_carry(cfg,set()),F(75,2))
    def test_deficit_and_statement(self):
        a=self.app; d=date(2026,1,5); e=date(2026,1,6); f=date(2026,2,2)
        cfg=dict(carry=F(1),allowance=35,snapshots={date(2026,1,31):(F(1,2),10000)})
        rows=a.vacation_ledger(cfg,{d,e,f}); self.assertEqual(rows[0]['paid'],[d]); self.assertEqual(rows[0]['unpaid'],[e]); self.assertEqual(rows[1]['opening'],6)
        self.assertEqual(a.deficit(cfg,{d,e,f}),[(1,1),(2,1)]); self.assertEqual(a.new_deficits(cfg,{d,e},{d,e,f}),[(2,1)])
        self.assertEqual(a.balances(cfg,{d,e,f})[:2],[(1,F(-1)),(2,F(-1,2))])
    def test_config_inheritance_and_user_isolation(self):
        a=self.app
        with a.db() as c:
            c.execute('INSERT INTO vacation_pay_config VALUES(?,?,?,?)',(1,2026,200000,'17.5'))
            c.execute('INSERT INTO vacation_pay_actual VALUES(?,?,?,?)',(1,2026,1,12000))
            c.execute('INSERT INTO soka_rates VALUES(?,?,?,?,?)',(1,2026,'15.2',2500,3000))
        self.assertEqual(a.vacation_pay_config(1,2026),(200000,Decimal('17.5'),{1:12000})); self.assertEqual(a.vacation_pay_config(1,2027),(None,Decimal('17.5'),{}))
        self.assertEqual(a.vacation_pay_config(2,2026),(None,Decimal('16.63'),{})); self.assertEqual(a.soka_config(1,2027)[:3],(Decimal('15.2'),3000,3000)); self.assertEqual(a.soka_config(2,2027)[:3],(Decimal('14.6'),None,None))
    def test_financial_ledger_and_actual_payout(self):
        a=self.app
        with a.db() as c:
            c.execute('INSERT INTO vacation_config VALUES(1,2026,35,3,0)')
            c.execute('INSERT INTO vacation_pay_config VALUES(?,?,?,?)',(1,2026,160000,'16.63'))
            c.execute('INSERT INTO vacation_pay_actual VALUES(?,?,?,?)',(1,2026,1,11000))
            c.execute('INSERT INTO work_days VALUES(?,?,?,?,?,?)',(1,'2026-01-05',0,'U',0,''))
        ledger=a.soka_ledger(1,2026); self.assertEqual(len(ledger),12); self.assertEqual(ledger[0]['opening'],160000); self.assertEqual(ledger[0]['payout'],11000); self.assertTrue(ledger[0]['actual']); self.assertTrue(ledger[0]['known']); self.assertEqual(ledger[1]['opening'],ledger[0]['transfer'])
        rows=dict(a.annual_rows(1,2026)); self.assertEqual(rows[date(2026,1,5)]['vac_money'],11000)
    def test_wrappers_use_current_dependencies(self):
        a=self.app
        with patch.object(a,'vacation_ledger',return_value=[dict(next_balance=F(7),unpaid={date(2026,1,1)})]):
            self.assertEqual(a.vacation_carry({},set()),F(7,12)); self.assertEqual(a.unpaid_vacation_dates(1,2026),{date(2026,1,1)})
        with patch.object(a,'hour_amount',return_value=10000):
            self.assertEqual(a.soka_gains([dict(paid=60,vac=0,unpaid=0,sw=0)],100,100,10,15,0,1)[0],1000)

def main():
    p=argparse.ArgumentParser(); p.add_argument('--app',default='/opt/stunden-manager/app/main.py'); a=p.parse_args(); app=Path(a.app).resolve()
    with tempfile.TemporaryDirectory() as td:
        os.environ['SM_DB']=str(Path(td)/'bootstrap.sqlite3')
        spec=importlib.util.spec_from_file_location('sm_vacation_test_app',app); m=importlib.util.module_from_spec(spec); sys.modules[spec.name]=m; spec.loader.exec_module(m)
        VacationTests.app=m; VacationTests.app_path=app
        return 0 if unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.loadTestsFromTestCase(VacationTests)).wasSuccessful() else 1
if __name__=='__main__': raise SystemExit(main())
