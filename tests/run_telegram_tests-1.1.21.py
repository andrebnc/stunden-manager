#!/usr/bin/env python3
import argparse, importlib.util, os, shutil, sqlite3, sys, tempfile, unittest, runpy
from pathlib import Path
from unittest.mock import patch
from types import SimpleNamespace
from cryptography.fernet import Fernet

TOKEN='0'*10+':'+'TEST7'*7+'X'
TOKEN2='0'*10+':'+'TEST8'*7+'X'

class TelegramTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup)
        self.path=Path(self.tmp.name)
        self.app.DB=self.path/'app.sqlite3'; self.app.init()
        self.tg=self.app._tg
        self.oldkey=self.tg.KEY_PATH
        self.tg.KEY_PATH=self.path/'key'; self.tg.KEY_PATH.write_bytes(Fernet.generate_key())
        self.addCleanup(setattr,self.tg,'KEY_PATH',self.oldkey)
        self.s={'csrf':'csrf','user_id':1,'username':'test'}
    def sql(self,sql,args=()):
        with self.app.db() as c: return c.execute(sql,args).fetchall()
    def seed(self,value=TOKEN):
        self.sql('INSERT INTO telegram_config VALUES(1,1,?,?,?)',(value,'000','revision'))
    def row(self): return self.sql('SELECT * FROM telegram_config')[0]
    def migrate(self):
        with self.app.db() as c: return self.tg.migrate(c)
    def save(self,token='',reminder='19:15'):
        with patch.object(self.app,'session',return_value=self.s),patch.object(self.app,'settings_page',return_value='OK'):
            return self.app.telegram_config_save(None,'csrf',2026,'1',token,'000',reminder)
    def test_migration_preserves_config_and_reminder_state(self):
        self.seed(); self.sql('INSERT INTO telegram_schedule VALUES(1,?)',('18:30',))
        self.sql('INSERT INTO telegram_daily VALUES(?,?)',('revision','2026-12-15'))
        self.assertTrue(self.migrate()); row=self.row(); stored=row['token']
        self.assertTrue(stored.startswith(self.tg.PREFIX)); self.assertNotEqual(stored,TOKEN)
        self.assertEqual(self.tg.decrypt(stored),TOKEN); self.assertEqual(row['revision'],'revision')
        self.assertEqual(self.sql('SELECT reminder_time FROM telegram_schedule')[0][0],'18:30')
        self.assertEqual(self.sql('SELECT day FROM telegram_daily')[0][0],'2026-12-15')
        self.assertFalse(self.migrate()); self.assertEqual(self.row()['token'],stored)
        self.assertNotIn(TOKEN.encode(),self.app.DB.read_bytes())
    def test_save_blank_keeps_token_revision_and_alert_state(self):
        self.seed(); self.migrate(); old=self.row()['token']
        self.sql('INSERT INTO telegram_daily VALUES(?,?)',('revision','2026-12-15'))
        self.assertEqual(self.save(),'OK'); self.assertEqual(self.row()['token'],old)
        self.assertEqual(self.row()['revision'],'revision')
        self.assertEqual(len(self.sql('SELECT * FROM telegram_daily')),1)
        self.assertEqual(self.sql('SELECT reminder_time FROM telegram_schedule')[0][0],'19:15')
    def test_new_token_encrypted_and_revision_changes(self):
        self.seed(); self.migrate(); self.assertEqual(self.save(TOKEN2),'OK')
        row=self.row(); self.assertEqual(self.tg.decrypt(row['token']),TOKEN2)
        self.assertNotEqual(row['revision'],'revision'); self.assertNotEqual(row['token'],TOKEN2)
        self.assertEqual(self.save('invalid').status_code,400)
        self.assertEqual(self.tg.decrypt(self.row()['token']),TOKEN2)
    def test_no_plaintext_or_ciphertext_in_settings_and_test_send(self):
        self.seed(); self.migrate(); page=self.app.telegram_section(self.s,2026)
        self.assertNotIn(TOKEN,page); self.assertNotIn(self.row()['token'],page)
        with patch.object(self.app,'session',return_value=self.s),patch.object(self.app,'settings_page',return_value='OK'),patch.object(self.app,'telegram_send',return_value=True) as send:
            self.app.telegram_test(None,'csrf',2026)
            send.assert_called_once_with(TOKEN,'000','Stunden-Manager: Testnachricht erfolgreich.')
    def test_wrong_missing_key_and_tamper_are_rejected(self):
        self.seed(); self.migrate(); stored=self.row()['token']; key=self.tg.KEY_PATH.read_bytes()
        tampered=stored[:-8]+('AAAAAAAA' if stored[-8:]!='AAAAAAAA' else 'BBBBBBBB')
        with self.assertRaises(self.tg.TokenError): self.tg.decrypt(tampered)
        self.tg.KEY_PATH.write_bytes(Fernet.generate_key())
        with self.assertRaises(self.tg.TokenError): self.migrate()
        self.assertEqual(self.row()['token'],stored)
        self.tg.KEY_PATH.unlink()
        with self.assertRaises(self.tg.TokenError): self.tg.validate_legacy(TOKEN)
        self.tg.KEY_PATH.write_bytes(key)
        self.assertEqual(self.tg.decrypt(stored),TOKEN)
    def test_monitor_uses_decrypted_token(self):
        if not self.monitor: self.skipTest('Monitor-Datei nicht angegeben')
        self.seed(); self.migrate(); mod=runpy.run_path(str(self.monitor),run_name='sm_monitor_test'); ns=mod['notify'].__globals__
        calls=[]
        ns['DB']=self.app.DB; ns['telegram_send']=lambda token,chat,text: calls.append((token,chat,text)) or True
        result=mod['notify']({'checks':[{'name':'Testalarm','level':'warning','detail':'Test'}]})
        self.assertEqual(result['level'],'ok'); self.assertTrue(calls)
        self.assertTrue(all(a==TOKEN and b=='000' for a,b,_ in calls))
    def test_restore_checks_key_and_preserves_monitor_timer(self):
        if not self.backup: self.skipTest('Backup-Datei nicht angegeben')
        self.seed(); self.migrate(); mod=runpy.run_path(str(self.backup),run_name='sm_backup_test'); ns=mod['restore'].__globals__
        events=[]; ns['_restore_original']=lambda source: events.append('restore')
        def fake_run(args,**kw):
            events.append(args[1]); return SimpleNamespace(returncode=0)
        with patch.object(ns['subprocess'],'run',side_effect=fake_run):
            mod['restore'](self.app.DB)
            self.assertEqual(events,['is-active','stop','restore','start'])
            self.tg.KEY_PATH.write_bytes(Fernet.generate_key()); events.clear()
            with self.assertRaises(self.tg.TokenError): mod['restore'](self.app.DB)
            self.assertEqual(events,[])

    def test_update_retention_keeps_five_valid_backups_across_both_locations(self):
        if not self.backup:
            self.skipTest('Backup-Datei nicht angegeben')
        retention = runpy.run_path(str(self.backup))['expired_update_backups']
        legacy = self.path / 'legacy'
        modern = self.path / 'modern'
        legacy.mkdir()
        modern.mkdir()

        def fixture(path, *, full=True, corrupt=False):
            path.mkdir()
            if corrupt:
                (path / 'app.sqlite3').write_bytes(b'keine SQLite-Datenbank')
            else:
                shutil.copyfile(self.app.DB, path / 'app.sqlite3')
            if path.parent == modern and full:
                app = path / 'app-vorher'
                app.mkdir()
                (app / 'main.py').touch()
                (path / 'telegram.key').touch()
                (path / 'datenbank-rechte').touch()
            return path

        first = fixture(legacy / 'update-20261210-030000-100')
        second = fixture(modern / 'update-1.1.37-20261211-030000.Bbb00000')
        for day in (12, 14, 16):
            fixture(legacy / f'update-202612{day}-030000-101')
        for day in (13, 15):
            fixture(modern / f'update-1.2-202612{day}-030000.Aaa00000')
        fixture(modern / 'update-1.2-20261217-030000.Aaa00000', full=False)
        fixture(modern / 'update-1.2-20261218-030000.Ccc00000', corrupt=True)
        fixture(legacy / 'update-20261315-030000-102')
        fixture(legacy / 'daily-20261218-030000-000000')
        self.assertEqual(retention(legacy, modern), ([second, first], 5))
        self.assertEqual(retention(legacy, None), ([], 4))

def main():
    p=argparse.ArgumentParser(); p.add_argument('--app',default='/opt/stunden-manager/app/main.py'); p.add_argument('--monitor',default='/usr/local/sbin/stunden-manager-monitor'); p.add_argument('--backup',default='/usr/local/sbin/stunden-manager-backup'); a=p.parse_args()
    with tempfile.TemporaryDirectory() as td:
        os.environ['SM_DB']=str(Path(td)/'bootstrap.sqlite3')
        spec=importlib.util.spec_from_file_location('sm_telegram_test_app',a.app); app=importlib.util.module_from_spec(spec); sys.modules[spec.name]=app; spec.loader.exec_module(app)
        TelegramTests.app=app; TelegramTests.monitor=a.monitor; TelegramTests.backup=a.backup
        result=unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.loadTestsFromTestCase(TelegramTests))
        return 0 if result.wasSuccessful() else 1
if __name__=='__main__': raise SystemExit(main())
