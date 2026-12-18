#!/usr/bin/env python3
import argparse, ast, hashlib, importlib.util, os, subprocess, sys, tempfile, unittest
from datetime import date, timedelta
from pathlib import Path
from unittest.mock import patch

BODY_HASHES = {'au_step': '9cf2601bd2d605d7abac0a4a1aff59704eedc6b1151cab7e1041e563a32d1666', 'au_lfz_day_counts': 'e669087dc9e99f665c0a43bc61d418433bb2c2603d69493c4ab183d8a049a467', 'au_metrics': 'ae513ac4ec392096e6809bcbc3d89cb897631b54b12fc8b5cc4a2721e90203ed', 'au_icd_parts': '5cf3bf66b1afd2680f17fce8ef1d37e761f38c0d562dc767ab968c768fc280c4', 'au_icd_key': '954e7e0edc34fd1e5e00f0ec1305a3e2a5b4bee65b6d02293c6f426de4ab4b25', 'au_display_label': 'd4b89ade21e78b82faaebbef9c638385324feb38e74a9aa25c885dead593aac8', 'au_icd_union': 'bea2da7eb457ec92ae2c8898435fb5e23f3b001a5f74a8f49c127810778d0cd5', 'au_match_groups': 'bcf7d6fb6508a5f0733b1ac8a969968242f758691ee38173105284c23da69c11', 'au_groups': '79a328e78b6a31bab2ff8678ee1e7d3a7eda44f03ce72003cbbba753503da7e2', 'au_restore_original_day': '450a361b997f496fbc40dd2ce6fead604f3aecc799a6b3d261c7f64333139f6a', 'au_sync_range': 'c28bf6108f2734f092aeec5f6c2673ea9d093c924d7ad85b215721e5047e814c', 'au_release_period': '3b8746ea58b9af7c6f3ae497ce960007d1c5f30f93d0133a7a738f7c7c9583fa', 'au_backfill_work_days': 'a637943b3466804afd8a2cbd1478033b06aab0482b65f421e671be9254810fb7', 'au_parse_date': '36ffdf2e0c21d56b15e2d44d73cacf0aca230c6f35bd5276413d17b87bf198eb'}

class AUTests(unittest.TestCase):
    def setUp(self):
        td=tempfile.TemporaryDirectory(); self.addCleanup(td.cleanup)
        self.app.DB=Path(td.name)/'test.sqlite3'; self.app.init()
    def group(self,c,uid=1,label='Testgruppe A',icd='A12.3'):
        return c.execute('INSERT INTO au_groups(user_id,label,icd,block,rate,remind) VALUES(?,?,?,?,?,?)',(uid,label,icd,'',None,0)).lastrowid
    def period(self,c,gid,start,end,uid=1):
        return c.execute('INSERT INTO au_periods(user_id,group_id,start,end) VALUES(?,?,?,?)',(uid,gid,start.isoformat(),end.isoformat())).lastrowid
    def row(self,c,d,uid=1):
        r=c.execute('SELECT minutes,code,extra,lfz FROM work_days WHERE user_id=? AND day=?',(uid,d.isoformat())).fetchone()
        return tuple(r) if r is not None else None
    def test_function_bodies_unchanged(self):
        tree=ast.parse((self.app_path.parent/'sm_au.py').read_text())
        actual={n.name:hashlib.sha256(ast.dump(ast.Module(body=n.body,type_ignores=[]),include_attributes=False).encode()).hexdigest() for n in tree.body if isinstance(n,ast.FunctionDef)}
        self.assertEqual(actual,BODY_HASHES)
    def test_standalone_import_does_not_create_database(self):
        db=self.app.DB.parent/'unused.sqlite3'
        env=dict(os.environ,SM_DB=str(db),PYTHONDONTWRITEBYTECODE='1')
        subprocess.run([sys.executable,'-c','import sys; sys.path.insert(0,sys.argv[1]); import sm_au; assert "main" not in sys.modules and sm_au.au_icd_key("A12.3 G L")=="A123"',str(self.app_path.parent)],env=env,check=True,cwd=self.app.DB.parent)
        self.assertFalse(db.exists())
    def test_icd_and_date_input(self):
        a=self.app
        self.assertEqual(a.au_icd_parts(' a12.3; B45.6\nA12.3 '),['A12.3','B45.6'])
        self.assertEqual(a.au_icd_union('A12.3','A12.3; B45.6'),'A12.3, B45.6')
        groups=[dict(id=1,icd='A12.3 G L'),dict(id=2,icd='B45.6'),dict(id=3,icd='A12.4')]
        self.assertEqual([g['id'] for g in a.au_match_groups(groups,'A123; B45.6',exclude=2)],[1])
        for value in ('2027-01-02','2.1.2027','02012027'):
            self.assertEqual(a.au_parse_date(value),date(2027,1,2))
        for value in ('31.02.2027','2027-13-01','oops'):
            with self.assertRaises(ValueError): a.au_parse_date(value)
    def test_group_order_and_user_isolation(self):
        a=self.app; d=date(2027,1,2)
        with a.db() as c:
            g1=self.group(c,label='Zähne'); g2=self.group(c,label='Ärger'); self.group(c,uid=2,label='A'); p=self.period(c,g2,d,d)
        result=a.au_groups(1)
        self.assertEqual([g['id'] for g in result],[g2,g1]); self.assertEqual(result[0]['periods'],[(d,d,p)])
        self.assertEqual(len(a.au_groups(2)),1)
    def test_overlapping_release_keeps_coverage_and_original(self):
        a=self.app; d=date(2027,1,4); e=d+timedelta(days=1); f=e+timedelta(days=1)
        with a.db() as c:
            c.execute('INSERT INTO work_days VALUES(?,?,?,?,?,?)',(1,e.isoformat(),300,'A',30,'Bezahlt'))
            c.execute('INSERT INTO work_days VALUES(?,?,?,?,?,?)',(2,e.isoformat(),200,'',0,''))
            g1=self.group(c); g2=self.group(c,icd='B45.6'); p1=self.period(c,g1,d,e); p2=self.period(c,g2,e,f)
            a.au_sync_range(c,1,g1,p1,d,e); a.au_sync_range(c,1,g2,p2,e,f)
            c.execute("UPDATE work_days SET lfz='Unbezahlt' WHERE user_id=1 AND day=?",(e.isoformat(),))
            a.au_release_period(c,1,g1,p1); c.execute('DELETE FROM au_periods WHERE id=?',(p1,))
            self.assertIsNone(self.row(c,d)); self.assertEqual(self.row(c,e),(0,'K',0,'Unbezahlt'))
            a.au_release_period(c,1,g2,p2); c.execute('DELETE FROM au_periods WHERE id=?',(p2,))
            self.assertEqual(self.row(c,e),(300,'A',30,'Bezahlt')); self.assertIsNone(self.row(c,f)); self.assertEqual(self.row(c,e,2),(200,'',0,''))
            self.assertEqual(c.execute('SELECT count(*) FROM au_period_work_backup').fetchone()[0],0)
    def test_shorten_and_rollback(self):
        a=self.app; d=date(2027,1,4); e=d+timedelta(days=1)
        with a.db() as c:
            g=self.group(c); p=self.period(c,g,d,e); a.au_sync_range(c,1,g,p,d,e)
        with self.assertRaises(RuntimeError):
            with a.db() as c:
                c.execute('UPDATE au_periods SET end=? WHERE id=?',(d.isoformat(),p)); a.au_sync_range(c,1,g,p,d,d); raise RuntimeError('Test rollback')
        with a.db() as c:
            self.assertEqual(self.row(c,e),(0,'K',0,'')); c.execute('UPDATE au_periods SET end=? WHERE id=?',(d.isoformat(),p)); a.au_sync_range(c,1,g,p,d,d); self.assertIsNone(self.row(c,e)); self.assertEqual(self.row(c,d),(0,'K',0,''))
    def test_lfz_and_calendar_boundaries(self):
        a=self.app; d=date(2026,12,20); e=d+timedelta(days=41); f=e+timedelta(days=1)
        with a.db() as c:
            g=self.group(c); self.period(c,g,d,e); self.period(c,g,e,f); other=self.group(c,uid=2); self.period(c,other,d,d,uid=2)
        counts=a.au_lfz_day_counts(1); self.assertEqual((counts[d],counts[e],counts[f],len(counts)),(1,42,43,43)); self.assertEqual(a.au_lfz_day_counts(2),{d:1})
        r=a.au_metrics([(d,e),(e,f)],d,f); self.assertEqual((r['used'],r['lfz'],r['remaining']),(43,0,503))
        self.assertEqual(a.au_step(date(2027,1,2),dict(code='X',minutes=0),False,3),4)
        self.assertEqual(a.au_step(date(2027,1,4),dict(code='',minutes=510),False,3),0)
    def test_wrappers_keep_current_dependencies(self):
        a=self.app; d=date(2027,1,4)
        with patch.object(a,'au_icd_parts',return_value=['X']): self.assertEqual(a.au_icd_union('ignored'),'X')
        with a.db() as c:
            g=self.group(c); p=self.period(c,g,d,d)
        with patch.object(a,'au_sync_range',return_value=0) as sync:
            a.au_backfill_work_days(); self.assertEqual(sync.call_count,1); self.assertEqual(sync.call_args.args[1:],(1,g,p,d,d))

def main():
    p=argparse.ArgumentParser(); p.add_argument('--app',default='/opt/stunden-manager/app/main.py'); a=p.parse_args(); app=Path(a.app).resolve()
    with tempfile.TemporaryDirectory() as td:
        os.environ['SM_DB']=str(Path(td)/'bootstrap.sqlite3')
        spec=importlib.util.spec_from_file_location('sm_au_test_app',app); m=importlib.util.module_from_spec(spec); sys.modules[spec.name]=m; spec.loader.exec_module(m)
        AUTests.app=m; AUTests.app_path=app
        return 0 if unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.loadTestsFromTestCase(AUTests)).wasSuccessful() else 1
if __name__=='__main__': raise SystemExit(main())
