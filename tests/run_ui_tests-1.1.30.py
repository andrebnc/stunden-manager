#!/usr/bin/env python3
import argparse, ast, hashlib, importlib.util, json, os, re, subprocess, sys, tempfile, unittest
from pathlib import Path
from unittest.mock import patch
from types import SimpleNamespace

BODY_HASHES = {'page': '2a39ce61f0629d7a57a3019a5dbdce4374657ecc32fed6a36128a48a0af7a700', 'login_page': '381053ddf20ebbd85c69ddfce89d5250766973d5086542db2c9e63f7f6da8983', 'opts': 'aae31598e9d736efc25c758c0173856bfd4d47394e76040f43c05a1bf04e9b73', 'yearnav': '90122bfbd7db527bfed68441f26e77dd8d798896348015d11f6695bcf82d9621', 'entry_page': '18f095fdd579f9bcad42752132747eef61be1b9028d16e0ba3f5599900dda873', 'entry_week_day': '4d164013df4b34bc1ad1be695dd7e046a08708436af4a2128c42aed2c99c7ee3', 'week_hidden': 'd9395763366dec2069419ea0b3cbb0870201c45d986da0bfda738cbe60cd9afd', 'vacation_pay_form': 'ef68e3a4880d0cdc9aac827ace5695c7f672200eade771195472f3b4d8881601', 'calendar_page': '4d92aa788ff61bd099ec791ca5c89e0512eb3448d1a6e838ffd80f175fdb2967', 'export_links': '88d2f40f9a43fe5fe70988e6b5d0de0b4e238c4ddd3272e57c4e828a9982a633', 'overview': '010d2a51fe5a69df23c9b4ea90045ed1b62ce867d48a1d7fa67ccee30c5e9a89', 'hidden': 'f66cc2f37bf7b83a952a468627b40b578e693285a9793f10fbfc2d1680a54801', 'budget_table': '9f40b02c166e850798cad9883928be9c0a9d8ec0918db072101721a428b79edc', 'proposal_calendar': '1a558495112ed9eabd7ac836728cef6109ec76c92d13a7e90b1d66e71ba2a5a6', 'planning_page': '077124dff467525b34943869e2ea496d8d97c4ec3f401e6812729051a6b75265', 'confirm_vacation': 'ca44c3d6b06d014282bc0c989ceb67c58268eeab40d73767853174d51d7c7737', 'vacation_section': 'cc43e034e5a183e1eaedf206d6acee3c6c198dab0ab745868ab4e518241a7db4', 'rule_section': '24bd17e5c29db3441d0a5afc57ee9c8f130adec570a41c2c79386d5912aa4520', 'telegram_section': 'a9ed15122b89eec858dbf8708dda45f08d952b12b272f4afb95bf826cc99b5c9', 'payroll_archive_section': 'aa14c62b6562bd229d520f7659c11bf42c94004490f6539cf5f51563b15c6eb2', 'snapshot_section': 'd8f62dcddd6d8f27f721ce75ea3c5c8d93b367bca86ab0b78104d36c4103d039', 'soka_settings': '53a27b95d2eb95c128c968b30ff33288ce1e0f12ed1117a7947a3c2674b61be4', 'settings_page': '0eb6e9dd6d10ca1a2d8436fb399be6907cb01020c929919454f788a1559c8465', 'kug_section': '59bd6784ae492248f7d567efc21eafb376f0968267848257c868526007e9ab93', 'net_positions_form': 'c32510ed8332c744e0e22fb2dfa73574a39b4bab65d21f3d0c6688a3d37b91ec', 'net_correction_form': 'adfeb46d9d4319dc497c388fbe4c3481d5f7ff9c13dd2858c56513dc5e729c9c', 'net_diagnostics': '667cae197feaf3ba73df9ed7c27ff693e47682896f64e338fd88ab901c7a305f', 'net_comparison_form': '9cd116866feaae7083917bfdf1967ce4e91dbeebb9073e9cd17e305c2bfce743', 'net_page': '36ae98432ad19fe4e28187ae831054f463ab203c4cc9267afd2f56b25016b330', 'au_page': '9bb35566cc6c65cb624357c0f8790d8a6fe291b18c36209acd35e43d8d49b1cc'}
ASSET_NAMES = ['CSS', 'STATUS_STYLE', 'SAVE_JS', 'SETTINGS_JS', 'MONTH_JS', 'PDF_SHARE_JS', 'PWA_ICONS', 'PWA_MANIFEST', 'PAGES']

def load_app(path,name,db):
    os.environ['SM_DB']=str(db)
    spec=importlib.util.spec_from_file_location(name,path); m=importlib.util.module_from_spec(spec); sys.modules[name]=m; spec.loader.exec_module(m); return m

def normalized(response):
    return (response.status_code, response.media_type, re.sub(rb'Version \d+(?:\.\d+)+(?:-oss-rc\d+)?(?=</footer>| \xc2\xb7 )',b'Version TEST',response.body))

class UITests(unittest.TestCase):
    def setUp(self):
        td=tempfile.TemporaryDirectory(); self.addCleanup(td.cleanup)
        self.app.DB=Path(td.name)/'test.sqlite3'; self.app.init()
        if self.old: self.old.DB=self.app.DB
        self.session={'user_id':1,'csrf':'test-csrf'}
        with self.app.db() as c:
            c.execute('INSERT INTO year_config VALUES(?,?,?,?,?,?)',(1,2026,2500,2600,15000,120))
            c.executemany('INSERT INTO work_days VALUES(?,?,?,?,?,?)',[(1,'2026-01-05',480,'',0,''),(1,'2026-04-07',510,'',60,''),(1,'2026-09-07',0,'K',0,'')])
    def compare(self,name,*args):
        result=getattr(self.app,name)(*args)
        if self.old:
            old=getattr(self.old,name)(*args)
            if hasattr(result,'body'): self.assertEqual(normalized(result),normalized(old),name)
            else: self.assertEqual(result,old,name)
        return result
    def test_function_bodies_unchanged(self):
        tree=ast.parse((self.app_path.parent/'sm_ui.py').read_text(encoding='utf-8'))
        actual={n.name:hashlib.sha256(ast.dump(ast.Module(body=n.body,type_ignores=[]),include_attributes=False).encode()).hexdigest() for n in tree.body if isinstance(n,ast.FunctionDef)}
        self.assertEqual(actual,BODY_HASHES)
    def test_week_starts_with_work(self):
        with patch.object(self.app,'session',return_value=self.session):
            page=self.app.week_page(None,'2026-12-21').body.decode()
        self.assertIn('<option value="" selected>Arbeit</option>',page)
        self.assertIn('aria-describedby="week-hint"',page)
        self.assertRegex(page, r'<a class="button" href="/\?[^"]+">Zur Monatseingabe</a>')
    def test_pdf_download_independent_of_share(self):
        a=self.app
        with patch.object(a,'session',return_value=None):
            self.assertEqual(a.download_report(None,'pdf',2026,download=True).status_code,303)
        with patch.object(a,'session',return_value=self.session):
            for month,suffix in [(None,''),(12,'-12')]:
                page=a.download_report(None,'pdf',2026,month).body.decode()
                self.assertIn('<a class="button" id="pdf-download"',page)
                self.assertIn('id="pdf-share"',page)
                self.assertIn('download=1',page)
                response=a.download_report(None,'pdf',2026,month,download=True)
                self.assertEqual(response.media_type,'application/pdf')
                self.assertEqual(response.headers['content-disposition'],f'attachment; filename="Stundenbericht_2026{suffix}.pdf"')
                self.assertTrue(response.body.startswith(b'%PDF'))
            report=a.download_report(None,'pdf',2026,4,back='/kalender').body.decode()
            self.assertIn('href="/kalender?year=2026&amp;month=4"',report)
            report=a.download_report(None,'pdf',2026,4,back='//example.invalid').body.decode()
            self.assertIn('href="/uebersicht?year=2026"',report)
    def test_assets_and_pwa(self):
        a=self.app
        for name in ASSET_NAMES:
            if self.old: self.assertEqual(getattr(a,name),getattr(self.old,name),name)
        self.assertIn('viewport',a.page('').body.decode()); self.assertIn('safe-area-inset',a.CSS)
        for name in ('save_ui','settings_ui','month_ui','pwa_manifest','pwa_init','pwa_worker'):
            self.compare(name)
        for size in (180,192,512,999): self.compare('pwa_icon',size)
    def test_login_and_navigation(self):
        r=self.compare('login_page','<Fehler>',401); self.assertIn(b'&lt;Fehler&gt;',r.body)
        self.assertNotIn(b'csrf',r.body)
        for path in self.app.PAGES:
            r=self.compare('page','<section>Test</section>',self.session,path,200)
            self.assertIn(f'class="active" href="{path}"'.encode(),r.body); self.assertIn(b'test-csrf',r.body)
        self.compare('opts',{'<':'&'},'<'); self.compare('yearnav',2026,'/'); self.compare('week_hidden',[('day','<"')]); self.compare('hidden',self.session,2026); self.compare('export_links',2026,1,'/')
    def test_entry_calendar_and_overview(self):
        for month in (1,4,9,12):
            self.compare('entry_page',self.session,2026,month,'<Test>'); self.compare('calendar_page',self.session,2026,month)
        self.compare('overview',self.session,2026,'/uebersicht'); self.compare('overview',self.session,2026,'/zusatzstunden')
        self.assertRegex(self.app.entry_page(self.session,2026,12).body.decode(), r'<a class="button" href="/\?[^"]+&amp;tag=(\d{4}-\d{2}-\d{2})#row-\1">Heute</a>')
        self.assertRegex(self.app.calendar_page(self.session,2026,12).body.decode(), r'<a class="button" href="/kalender\?[^"]+">Aktueller Monat</a>')
        entry=self.app.entry_page(self.session,2026,4).body
        calendar=self.app.calendar_page(self.session,2026,4).body
        self.assertNotIn(b'href="/export/',entry)
        self.assertIn(b'href="/export/pdf?year=2026&amp;month=4&amp;back=%2Fkalender">PDF Monat</a>',calendar)
        self.assertIn(b'href="/export/xlsx?year=2026&amp;month=4">Excel Monat</a>',calendar)
    def test_vacation_and_payroll_pages(self):
        self.compare('planning_page',self.session,2026)
        self.compare('net_page',self.session,2026,1); self.compare('net_page',self.session,2026,9,'<Test>'); self.assertIn(b'Vorl\xc3\xa4ufige Nettolohnprognose 2027',self.app.net_page(self.session,2027,1).body); self.compare('net_page',self.session,2026,13)
    def test_au_and_settings_pages(self):
        with self.app.db() as c:
            c.execute("INSERT INTO au_groups(id,user_id,label,icd,block,rate,remind,block_confirmed) VALUES(1,1,'Test <AU>','A00','2026-09-07',NULL,0,0)")
        self.compare('au_page',self.session,0,0); r=self.compare('au_page',self.session,1,1); self.assertIn(b'id="au-1" open',r.body)
        settings = self.compare('settings_page',self.session,'<Test>',200,2026)
        self.assertIn('Die Eingabe übernimmt die geänderte Arbeitszeit automatisch nur für Tage, die noch nicht gespeichert sind.'.encode(), settings.body)
    def test_standalone_import_and_dynamic_dependencies(self):
        db=self.app.DB.parent/'unused.sqlite3'; env=dict(os.environ,SM_DB=str(db),PYTHONDONTWRITEBYTECODE='1')
        subprocess.run([sys.executable,'-c','import sys; sys.path.insert(0,sys.argv[1]); import sm_ui; assert "main" not in sys.modules',str(self.app_path.parent)],env=env,check=True,cwd=self.app.DB.parent)
        self.assertFalse(db.exists())
        with patch.object(self.app,'page',return_value='Test') as p:
            self.assertEqual(self.app.login_page('Fehler',401),'Test'); p.assert_called_once()

def main():
    p=argparse.ArgumentParser(); p.add_argument('--app',default='/opt/stunden-manager/app/main.py'); p.add_argument('--old'); args=p.parse_args(); app=Path(args.app).resolve()
    with tempfile.TemporaryDirectory() as td:
        m=load_app(app,'sm_ui_test_app',Path(td)/'bootstrap.sqlite3')
        UITests.app=m; UITests.app_path=app; UITests.old=load_app(Path(args.old).resolve(),'sm_ui_old_app',Path(td)/'old-bootstrap.sqlite3') if args.old else None
        return 0 if unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.loadTestsFromTestCase(UITests)).wasSuccessful() else 1
if __name__=='__main__': raise SystemExit(main())
