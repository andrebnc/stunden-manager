#!/usr/bin/env python3
import argparse, importlib.util, json, os, runpy, sqlite3, sys, tempfile, unittest
from contextlib import closing
from pathlib import Path
from unittest.mock import patch
from types import SimpleNamespace

class SchemaTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup)
        self.app.DB=Path(self.tmp.name)/'test.sqlite3'
    def query(self,sql,args=()):
        with self.app.db() as c: return [tuple(x) for x in c.execute(sql,args).fetchall()]
    def version(self): return self.query('PRAGMA user_version')[0][0]
    def test_new_database_gets_version_and_complete_schema(self):
        self.app.init()
        self.assertEqual(self.version(),3)
        self.assertEqual(len(self.app._SCHEMA_V1_COLUMNS),36)
        self.assertEqual(self.query('PRAGMA integrity_check'),[('ok',)])
        self.assertEqual(self.query('SELECT count(*) FROM payroll_pap_archive'),[(0,)])
    def test_archive_preserved_on_startup(self):
        self.app.init()
        self.query("INSERT INTO payroll_pap_archive VALUES(?,?,?,?)", (2026, 'synthetic-digest', b'synthetic archival test data', '2026-01-01'))
        self.app.init()
        self.assertEqual(self.query('SELECT year,sha256,xml FROM payroll_pap_archive'), [(2026, 'synthetic-digest', b'synthetic archival test data')])
    def test_legacy_column_added_without_losing_data(self):
        self.query('CREATE TABLE au_groups(id INTEGER PRIMARY KEY AUTOINCREMENT,user_id INTEGER NOT NULL,label TEXT NOT NULL,icd TEXT NOT NULL,block TEXT NOT NULL,rate INTEGER,remind INTEGER NOT NULL DEFAULT 0)')
        self.query("INSERT INTO au_groups VALUES(7,42,'Test','A00','',NULL,1)")
        self.assertTrue(self.app.migrate_schema())
        self.assertEqual(self.query('SELECT * FROM au_groups'),[(7,42,'Test','A00','',None,1,0)])
        self.assertEqual(self.version(),3)
    def test_repeat_skips_schema_but_runs_startup_maintenance(self):
        self.app.init()
        self.query("INSERT INTO work_days VALUES(42,'2026-04-01',120,'K',0,'Unbezahlt')")
        with patch.object(self.app,'_schema_v1',side_effect=AssertionError('Schema rerun')):
            self.app.init()
        self.assertEqual(self.query('SELECT minutes,lfz FROM work_days'),[(0,'Unbezahlt')])
    def test_failed_migration_rolls_back_ddl_and_version(self):
        self.query('CREATE TABLE existing(id INTEGER PRIMARY KEY)')
        self.query('INSERT INTO existing VALUES(1)')
        original=self.app._schema_v1
        def fail(c):
            original(c)
            c.execute('PRAGMA user_version=1')
            raise sqlite3.OperationalError('simulated migration failure')
        with patch.object(self.app,'_schema_v1',side_effect=fail):
            with self.assertRaises(sqlite3.OperationalError): self.app.migrate_schema()
        self.assertEqual(self.version(),0)
        self.assertEqual(self.query("SELECT name FROM sqlite_master WHERE type='table'"),[('existing',)])
        self.assertEqual(self.query('SELECT * FROM existing'),[(1,)])
    def test_future_version_rejected_without_writes(self):
        self.query('PRAGMA user_version=4')
        with self.assertRaises(RuntimeError): self.app.init()
        self.assertEqual(self.version(),4)
        self.assertEqual(self.query("SELECT name FROM sqlite_master WHERE type='table'"),[])
    def test_versioned_but_incomplete_database_is_rejected(self):
        self.app.init(); self.query('DROP TABLE au_periods')
        with self.assertRaises(RuntimeError): self.app.init()
        self.assertEqual(self.version(),3)
        self.assertEqual(self.query("SELECT name FROM sqlite_master WHERE name='au_periods'"),[])
    def test_backup_schema_version_preflight(self):
        if not self.backup: self.skipTest('Backup-Datei nicht angegeben')
        mod=runpy.run_path(str(self.backup),run_name='sm_schema_backup_test'); ns=mod['restore'].__globals__
        events=[]; ns['_restore_original']=lambda source: events.append('restore')
        def fake(args,**kw):
            events.append(args[1]); return SimpleNamespace(returncode=0)
        with patch.object(ns['subprocess'],'run',side_effect=fake):
            self.query('PRAGMA user_version=4')
            with self.assertRaises(RuntimeError): mod['restore'](self.app.DB)
            self.assertEqual(events,[])
            for version in (0,1,2,3):
                self.query('PRAGMA user_version='+str(version)); events.clear()
                mod['restore'](self.app.DB)
                self.assertEqual(events,['is-active','stop','restore','start'])
    def test_snapshot_preserves_version_and_old_snapshot_migrates(self):
        self.app.init()
        self.query("INSERT INTO work_days VALUES(42,'2026-04-01',510,'',0,'')")
        dest=Path(self.tmp.name)/'backup.sqlite3'
        with sqlite3.connect(self.app.DB) as c, sqlite3.connect(dest) as d: c.backup(d)
        self.app.DB=dest
        self.assertEqual(self.version(),3)
        self.assertFalse(self.app.migrate_schema())
        self.query('DROP TABLE holiday_work');self.query('DROP TABLE overtime_options'); self.query('DROP TABLE vacation_unpaid_periods'); self.query('PRAGMA user_version=0')
        self.assertTrue(self.app.migrate_schema())
        self.assertEqual(self.query('SELECT minutes,code FROM work_days'),[(510,'')])
        self.assertEqual(self.version(),3)

    def test_payroll_data_survives_snapshot_and_restore(self):
        self.app.init()
        active = self.app.DB
        backup = Path(self.tmp.name) / 'payroll-backup.sqlite3'
        restored = Path(self.tmp.name) / 'payroll-restored.sqlite3'
        owner, other, year = 1, 2, 2026
        corrections = [
            (owner, year, 3, json.dumps({'gross': '-12.34', 'note': 'Altbestand'})),
            (owner, year, 4, json.dumps({'gross': '0', 'positions': [
                dict(name='Prämie', cents=2500, tax='once', sv='once', soka='no'),
                dict(name='Korrektur', cents=-500, tax='regular', sv='none', soka='yes'),
            ]})),
            (other, year, 4, json.dumps({'gross': '1.23'})),
        ]
        with self.app.db() as c:
            c.executemany('INSERT INTO net_corrections VALUES(?,?,?,?)', corrections)
            c.execute('INSERT INTO net_effective VALUES(?,?,?)',
                      (owner, year*12+4, json.dumps({'vl_enabled': '1', 'vl': '40.00'})))
            c.execute('INSERT INTO work_days VALUES(?,?,?,?,?,?)',
                      (owner, '2026-04-07', 480, '', 0, ''))
            c.execute('INSERT INTO sessions VALUES(?,?,?,?)', ('test-session', owner, 1, 'test-csrf'))

        def result():
            return self.app.net_calculate(owner, year, 4, self.app.net_config(owner, year, 4))

        expected = result()
        self.assertEqual(dict(expected)['Arbeitgeber-VL zur Pensionskasse'], 4000)
        self.assertEqual(dict(expected)['Bruttokorrektur'], 2000)
        tables = ('net_corrections', 'net_effective', 'work_days')
        before = {table: self.query(f'SELECT * FROM {table} ORDER BY 1,2') for table in tables}

        def copy_database(source, target):
            with closing(sqlite3.connect(source.as_uri()+'?mode=ro', uri=True)) as src:
                with closing(sqlite3.connect(target)) as dst:
                    src.backup(dst)

        copy_database(active, backup)
        with self.app.db() as c:
            c.execute('DELETE FROM net_corrections WHERE user_id=?', (owner,))
            c.execute('DELETE FROM net_effective WHERE user_id=?', (owner,))
        self.assertNotEqual(result(), expected)

        copy_database(backup, restored)
        self.app.DB = restored
        self.query('DELETE FROM sessions')
        integrity = self.query('PRAGMA integrity_check')
        self.assertEqual(integrity, [('ok',)])
        self.assertFalse(self.app.migrate_schema())
        self.assertEqual(self.version(), 3)
        self.assertEqual(self.query('SELECT count(*) FROM sessions'), [(0,)])
        self.assertEqual({table: self.query(f'SELECT * FROM {table} ORDER BY 1,2') for table in tables}, before)
        self.assertEqual(result(), expected)

def main():
    p=argparse.ArgumentParser(); p.add_argument('--app',default='/opt/stunden-manager/app/main.py'); p.add_argument('--backup',default='/usr/local/sbin/stunden-manager-backup'); a=p.parse_args()
    with tempfile.TemporaryDirectory() as td:
        os.environ['SM_DB']=str(Path(td)/'bootstrap.sqlite3')
        spec=importlib.util.spec_from_file_location('sm_schema_app',a.app); app=importlib.util.module_from_spec(spec); sys.modules[spec.name]=app; spec.loader.exec_module(app)
        SchemaTests.app=app; SchemaTests.backup=a.backup
        result=unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.loadTestsFromTestCase(SchemaTests))
        return 0 if result.wasSuccessful() else 1
if __name__=='__main__': raise SystemExit(main())
