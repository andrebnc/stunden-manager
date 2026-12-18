#!/usr/bin/env python3
import argparse, importlib.util, os, sys, tempfile, unittest
from pathlib import Path
from datetime import date
from html.parser import HTMLParser
class MenuParser(HTMLParser):
    def __init__(self):
        super().__init__();self.details=[];self.summaries=[];self.forms=[];self.summary=False;self.text=''
    def handle_starttag(self,tag,attrs):
        attrs=dict(attrs)
        if tag=='details':self.details.append('')
        elif tag=='summary':self.summary=True;self.text=''
        elif tag=='form':self.forms.append((tuple(self.details),attrs.get('action')))
    def handle_data(self,data):
        if self.summary:self.text+=data
    def handle_endtag(self,tag):
        if tag=='summary':
            self.summary=False;self.details[-1]=self.text.strip();self.summaries.append(tuple(self.details))
        elif tag=='details':self.details.pop()
class DisplayTests(unittest.TestCase):
    def setUp(self):
        td=tempfile.TemporaryDirectory();self.addCleanup(td.cleanup);self.app.DB=Path(td.name)/'test.sqlite3';self.app.init();self.s={'user_id':1,'csrf':'test-csrf'}
        with self.app.db() as c:
            c.execute('INSERT INTO year_config VALUES(?,?,?,?,?,?)',(1,2026,2500,2600,15000,120))
            c.execute('INSERT INTO work_days VALUES(?,?,?,?,?,?)',(1,'2026-01-05',0,'SW',0,''))
    def test_existing_status_and_entry_option(self):
        a=self.app;self.assertEqual(a.CODES['SW'],'Saisonkurzarbeit');self.assertEqual(a.STATUS_STYLE['SW'],('sw','Saisonkurzarbeit','#FDD835'))
        self.assertIn(b'<option value="SW" selected>Saisonkurzarbeit</option>',a.entry_page(self.s,2026,1).body)
        with a.db() as c:self.assertEqual(c.execute("SELECT code FROM work_days WHERE day='2026-01-05'").fetchone()[0],'SW')
    def test_calendar_and_overview(self):
        a=self.app;html=a.calendar_page(self.s,2026,1).body.decode();self.assertIn('Saisonkurzarbeit',html);self.assertIn('<small>SKA</small>',html);self.assertNotIn('Schlechtwetter',html)
        html=a.overview(self.s,2026,'/uebersicht').body.decode();self.assertIn('title="Saisonkurzarbeit">SKA h',html);self.assertNotIn('Schlechtwetter',html)
    def test_planning_calendar(self):
        html=self.app.proposal_calendar(1,date(2026,1,5),1,set());self.assertIn('05.01.2026 · Saisonkurzarbeit',html);self.assertIn('>SKA</small>',html)
    def test_export_labels(self):
        m,days,summary=next(self.app.export_data(1,2026,[1]));row=next(r for r in days if r[0]==date(2026,1,5));self.assertEqual(row[1:4],('SW','#FDD835','Saisonkurzarbeit'));self.assertTrue(any(r[0]=='Saisonkurzarbeit (h)' for r in summary))
    def test_payroll_labels_only(self):
        a=self.app;details={'tax':[],'months':[],'kug':[('Schlechtwetterstunden','42 h'),('Entgeltausfall Schlechtwetter','100 €')]};html=a.net_diagnostics(details);self.assertIn('Saisonkurzarbeitsstunden',html);self.assertIn('Entgeltausfall Saisonkurzarbeit',html);self.assertNotIn('Schlechtwetter',html);self.assertEqual(details['kug'][0],('Schlechtwetterstunden','42 h'));self.assertNotIn(b'Schlechtwetter',a.net_page(self.s,2026,1).body)
    def test_soka_menu_and_existing_forms(self):
        html=self.app.settings_page(self.s,year=2026).body.decode();p=MenuParser();p.feed(html)
        soka=('Erweitert','SOKA-BAU')
        self.assertEqual(p.summaries.count(soka),1)
        self.assertEqual([x[-1] for x in p.summaries if x[:-1]==soka],['Kontoauszug / Stichtag','Berechnungswerte','Fristenkontrolle'])
        for name,action in [('Kontoauszug / Stichtag','/soka-stichtag'),('Berechnungswerte','/soka-werte'),('Berechnungswerte','/soka-monat'),('Fristenkontrolle','/soka-frist')]:self.assertIn((soka+(name,),action),p.forms)
        self.assertIn(soka+('Kontoauszug / Stichtag','Archiv der Kontostände'),p.summaries)
        self.assertIn((('Wartung und Konto','App-Passwort ändern'),'/passwort'),p.forms)
        self.assertIn(((),'/jahreswerte'),p.forms)
        self.assertIn('<details><summary>SOKA-BAU</summary>',html)
def main():
    p=argparse.ArgumentParser();p.add_argument('--app',default='/opt/stunden-manager/app/main.py');a=p.parse_args();app=Path(a.app).resolve()
    with tempfile.TemporaryDirectory() as td:
        os.environ['SM_DB']=str(Path(td)/'bootstrap.sqlite3');spec=importlib.util.spec_from_file_location('display_test_app',app);m=importlib.util.module_from_spec(spec);sys.modules[spec.name]=m;spec.loader.exec_module(m);DisplayTests.app=m
        return 0 if unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.loadTestsFromTestCase(DisplayTests)).wasSuccessful() else 1
if __name__=='__main__':raise SystemExit(main())
