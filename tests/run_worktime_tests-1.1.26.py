#!/usr/bin/env python3
import argparse, ast, hashlib, importlib.util, json, os, subprocess, sys, tempfile, unittest
from datetime import date, timedelta
from pathlib import Path
from unittest.mock import patch

BODY_HASHES = {'nrw_holidays': 'f5b9a0da25717913933bb145d60f90b244c2e748d42c1e30dbc8fe051dad35fa', 'rules': '89a7662a8fbca6073baa4a6e80975bd98881b2ff306842fe00d0bcc300185bb3', 'default_day': '6ccbf211924614c6a73fe20709f264b706598e949bd0b6ab50293c4e7a8f2bfb', 'validate_entry_status': 'fba422af19ebbfc35a72521d779d42dd13d15c9c5181c908b5afcfd65d80aaac', 'credit_holiday': '46bbb553a980476bdaebece1e4a4683049f438e5679665aba33fd425d3dfff55', 'holiday_credit': 'f1715cb2d0f2902dab2cc1121d88620f7c11602c035a89dbae352fcf96bfb70b', 'calendar_premium': '6de751e7a73cf46719287874be583f5ae1e5aefdfcc72afa53831601b5c8166d', 'status_minutes': '52b695db1823e68647498f667b555f58669771d932485ceec501f14c1c38ec62', 'day_rows': 'f4037e2a59b9a97222edd9540841f1b122eaed3b842b8ce046cc427380e1f2b5', 'week_dates': '19fbb8914b7ff488a88ae966b44da9a022d9d35690217f8c850b3b2421818f51', 'week_values': '5c9f858979167e0aafeb2d798303d428936ec88cb881276e776f2bd7fe5f8b63', 'overtime_rate': '723e7baade05706893aea3d9bb58539a85a230cfd6e7745b9ab7dd631395c362', 'winter_config': '702eb6caa600a937b6009bcd51f6807a4277c9fe3b46c0cf403bb05686eef3b1', 'winter_minutes': '5e9ca273997cda5480ecd496a3c2641b6d811b32f62251502b8ff452cb6c5287', 'scheduled': '898ea29de8f44cc1577f97d0c889fb06adad50cf0e47655d5a478ff77eb3ecba', 'calculate_day': '7e005f1d7b5e9028bd6e2fe75ca0be91156af5f505aab76b95ab13164407d39f'}

class WorktimeTests(unittest.TestCase):
    def setUp(self):
        td=tempfile.TemporaryDirectory(); self.addCleanup(td.cleanup)
        self.app.DB=Path(td.name)/'test.sqlite3'; self.app.init()
    def test_function_bodies_unchanged(self):
        tree=ast.parse((self.app_path.parent/'sm_worktime.py').read_text())
        actual={n.name:hashlib.sha256(ast.dump(ast.Module(body=n.body,type_ignores=[]),include_attributes=False).encode()).hexdigest() for n in tree.body if isinstance(n,ast.FunctionDef)}
        self.assertEqual(actual,BODY_HASHES)
    def test_standalone_import_does_not_create_database(self):
        db=self.app.DB.parent/'unused.sqlite3'
        env=dict(os.environ,SM_DB=str(db),PYTHONDONTWRITEBYTECODE='1')
        subprocess.run([sys.executable,'-c','import sys; sys.path.insert(0,sys.argv[1]); import sm_worktime; assert "main" not in sys.modules and len(sm_worktime.nrw_holidays(2027))==11',str(self.app_path.parent)],env=env,check=True,cwd=self.app.DB.parent)
        self.assertFalse(db.exists())
    def test_season_and_holiday_boundaries(self):
        a=self.app; h=a.nrw_holidays(2027)
        for day,minutes,code in [('2027-01-01',0,'F'),('2027-03-26',0,'F'),('2027-03-31',480,''),('2027-04-01',510,''),('2027-04-02',420,''),('2027-04-03',0,'X'),('2027-11-02',480,'')]:
            v=a.default_day(date.fromisoformat(day),h); self.assertEqual((v['minutes'],v['code']),(minutes,code),day)
        self.assertEqual(a.scheduled(date(2027,4,1)),510)
        self.assertEqual(a.winter_minutes(date(2027,12,14),480,15),0)
        self.assertEqual(a.winter_minutes(date(2027,12,15),480,15),480)
        self.assertEqual(a.winter_minutes(date(2027,3,1),480,15,3),480)
    def test_week_boundaries_and_stored_days(self):
        a=self.app
        with a.db() as c:
            c.execute("INSERT INTO work_days VALUES(1,'2027-04-30',370,'A',30,'')")
            c.execute("INSERT INTO work_days VALUES(2,'2027-04-30',100,'',0,'')")
        d,days=a.week_dates('2027-04-26'); self.assertEqual(days,[d+timedelta(days=i) for i in range(5)])
        values=a.week_values(1,days); self.assertEqual(values[date(2027,4,30)],({'user_id':1,'day':'2027-04-30','minutes':370,'code':'A','extra':30,'lfz':''},'',True))
        self.assertFalse(values[date(2027,4,29)][2]); self.assertEqual(len(list(a.day_rows(1,2028))),366)
        d,days=a.week_dates('2027-05-01'); self.assertEqual(days,[date(2027,5,1),date(2027,5,2)])
        for invalid in ('2027-04-02','1999-01-01','oops'):
            with self.assertRaises(ValueError): a.week_dates(invalid)
    def test_config_inheritance_and_user_isolation(self):
        a=self.app
        with a.db() as c:
            c.execute('INSERT INTO rules_config VALUES(?,?,?)',(1,2026,json.dumps({'summer_week':540})))
            c.execute('INSERT INTO overtime_config VALUES(?,?,?)',(1,2026,3200))
            c.execute('INSERT INTO winter_config VALUES(?,?,?,?)',(1,2026,150,10))
        self.assertEqual(a.rules(1,2027)['summer_week'],540); self.assertEqual(a.rules(2,2027)['summer_week'],510)
        self.assertEqual(a.overtime_rate(1,2027),3200); self.assertIsNone(a.overtime_rate(2,2027)); self.assertIsNone(a.overtime_rate(1,2025))
        self.assertEqual(a.winter_config(1,2027),dict(rate_cents=150,start_day=10)); self.assertEqual(a.winter_config(2,2027),dict(rate_cents=100,start_day=15))
    def test_status_and_daily_accounting(self):
        a=self.app; d=date(2027,4,5); v=dict(minutes=360,code='',extra=30,lfz='')
        for code in ('U','K','F','X','KK'): self.assertEqual(a.status_minutes(d,v,code,400),0)
        self.assertEqual(a.status_minutes(d,v,'A'),510); self.assertEqual(a.status_minutes(d,v,'',400),400); self.assertEqual(a.status_minutes(d,v,''),360)
        r=a.calculate_day(d,dict(v,code='A'),False,0,120); self.assertEqual((r['work'],r['doctor'],r['paid'],r['long'],r['extra']),(360,120,480,1,30))
        r=a.calculate_day(d,dict(v,code='SW'),False,0,120); self.assertEqual((r['work'],r['sw']),(360,150))
        r=a.calculate_day(d,dict(v,code='K'),False,43,120); self.assertEqual((r['sick'],r['unpaid']),(0,510))
        r=a.calculate_day(d,dict(v,code='K',lfz='Bezahlt'),False,43,120); self.assertEqual(r['sick'],510)
        r=a.calculate_day(d,dict(v,code='U'),False,0,120,False); self.assertEqual((r['vac'],r['vac_unpaid']),(0,1))
    def test_wrappers_use_current_dependencies(self):
        a=self.app; d=date(2027,4,5)
        with patch.object(a,'scheduled',return_value=600):
            self.assertEqual(a.calculate_day(d,dict(minutes=0,code='K',extra=0,lfz=''),False,1,120)['sick'],600)
        with patch.object(a,'day_rows',return_value=iter([(d,{'minutes':123},'',True)])):
            self.assertEqual(a.week_values(1,[d]),{d:({'minutes':123},'',True)})

def main():
    p=argparse.ArgumentParser(); p.add_argument('--app',default='/opt/stunden-manager/app/main.py'); a=p.parse_args(); app=Path(a.app).resolve()
    with tempfile.TemporaryDirectory() as td:
        os.environ['SM_DB']=str(Path(td)/'bootstrap.sqlite3')
        spec=importlib.util.spec_from_file_location('sm_worktime_test_app',app); m=importlib.util.module_from_spec(spec); sys.modules[spec.name]=m; spec.loader.exec_module(m)
        WorktimeTests.app=m; WorktimeTests.app_path=app
        return 0 if unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.loadTestsFromTestCase(WorktimeTests)).wasSuccessful() else 1
if __name__=='__main__': raise SystemExit(main())
