#!/usr/bin/env python3
import argparse, importlib.util, os, sys, tempfile, unittest, json, re, asyncio
from datetime import date
from fractions import Fraction as F
from pathlib import Path
from unittest.mock import patch

class EntryTests(unittest.TestCase):
    def setUp(self):
        td=tempfile.TemporaryDirectory();self.addCleanup(td.cleanup)
        self.app.DB=Path(td.name)/'test.sqlite3';self.app.init()
        self.s={'user_id':1,'csrf':'test-csrf'}
    def day(self,d,code,h='0',extra='0',pay='0'):
        with patch.object(self.app,'session',return_value=self.s):
            return self.app.save_day(None,self.s['csrf'],d,h,code,extra,'','yes',pay)
    def week(self,begin,d,code,h='',pay='0',confirmed='',snapshot=''):
        with patch.object(self.app,'session',return_value=self.s):
            return self.app.save_week(None,self.s['csrf'],begin,code,'',h,[d],confirmed,snapshot,pay)
    def test_week_rejects_hours_for_nonworking_status_without_writes(self):
        for code in ('U','K','F','X','KK'):
            with self.subTest(code=code):
                result=self.week('2026-12-21','2026-12-21',code,'6,5')
                self.assertEqual(result.status_code,400)
                self.assertIn('Stunden löschen',result.body.decode())
        with self.app.db() as c:
            self.assertIsNone(c.execute("SELECT 1 FROM work_days WHERE day='2026-12-21'").fetchone())
        self.assertEqual(self.week('2026-12-21','2026-12-21','U').status_code,303)
    def test_holiday_paid_once(self):
        a=self.app;d=date(2026,12,25);rule={**a.RULE_DEFAULTS,'winter_fri':480}
        v=dict(minutes=480,code='',extra=0,lfz='',holiday_pay=1)
        out=a.calculate_day(d,v,'Weihnachtstag',0,120,rule=rule)
        self.assertEqual((out['work'],out['fest'],out['paid']),(480,0,480))
        out=a.calculate_day(d,{**v,'holiday_pay':0},'Weihnachtstag',0,120,rule=rule)
        self.assertEqual((out['work'],out['fest'],out['paid']),(0,480,480))
        out=a.calculate_day(d,{**v,'code':'F','minutes':0},'Weihnachtstag',0,120,rule=rule)
        self.assertEqual((out['work'],out['fest'],out['paid']),(0,480,480))
        out=a.calculate_day(d,{**v,'minutes':240,'extra':120},'Weihnachtstag',0,120,rule=rule)
        self.assertEqual((out['work'],out['fest'],out['paid']),(240,120,360))
    def test_premiums_normal_and_special_days(self):
        w=self.app._sm_worktime;r={'calendar_sfn_confirm':1}
        for d,credit in [(date(2026,6,4),1440),(date(2026,5,1),1440),(date(2026,4,5),1440),(date(2026,5,24),1440),(date(2027,10,3),840),(date(2027,12,26),840)]:
            with self.subTest(d=d):
                self.assertEqual(w.holiday_credit(d,480,0,r),credit)
                self.assertEqual(w.holiday_credit(d,480,1,r),credit-480)
                self.assertEqual(w.calendar_premium(d,480,2600,r),(0,0,0))
        self.assertEqual(w.holiday_credit(date(2026,10,4),480,0,r),0)
        self.assertEqual(w.calendar_premium(date(2026,10,4),480,2600,r),(15600,10400,10000))
        self.assertEqual(w.calendar_premium(date(2026,6,5),480,2600,r),(0,0,0))
        self.assertEqual(w.holiday_credit(date(2026,6,4),480,0,{'calendar_holiday_pct':150}),1200)
        self.assertEqual(w.holiday_credit(date(2027,10,3),2,1,r),2) # round 1.5 min up
    def test_weekend_and_holiday_vacation_rejected_both_routes(self):
        for begin,d in [('2026-04-06','2026-04-11'),('2026-06-01','2026-06-04')]:
            self.assertEqual(self.day(d,'U').status_code,400)
            self.assertEqual(self.week(begin,d,'U').status_code,400)
        with self.app.db() as c:self.assertEqual(c.execute('SELECT count(*) FROM work_days').fetchone()[0],0)
    def test_holiday_work_saved_by_both_routes(self):
        a=self.app
        self.assertEqual(self.day('2026-06-04','','8').status_code,303)
        self.assertEqual(self.week('2026-05-11','2026-05-14','','8').status_code,303)
        self.assertEqual(self.day('2026-05-01','','0').status_code,400)
        self.assertEqual(self.week('2026-06-01','2026-06-04','').status_code,303) # stored value retained
        self.assertEqual(self.week('2026-05-18','2026-05-24','U').status_code,400)
        self.assertEqual(self.day('2026-05-01','F','0','8').status_code,400)
        with a.db() as c:self.assertEqual([tuple(x) for x in c.execute('SELECT day,minutes,code FROM work_days ORDER BY day')],[('2026-05-14',480,''),('2026-06-04',480,'')])
    def test_au_protection_both_routes(self):
        a=self.app
        with patch.object(a,'au_groups_for_day',return_value=[1]),patch.object(a,'au_edit_blocked_page',wraps=a.au_edit_blocked_page) as blocked:
            self.assertEqual(self.day('2026-06-04','','8').status_code,409)
            self.assertEqual(self.week('2026-06-01','2026-06-04','','8').status_code,409)
            self.assertEqual(blocked.call_count,2)
        with a.db() as c:self.assertEqual(c.execute('SELECT count(*) FROM work_days').fetchone()[0],0)
    def test_annual_payroll_soka_separate_premium(self):
        a=self.app;uid=1;year=2026;d=date(2026,6,4)
        r=a.rules(uid,year);r['calendar_sfn_confirm']=1;r['summer_week']=480
        with a.db() as c:c.execute('INSERT INTO rules_config VALUES(?,?,?)',(uid,year,json.dumps(r)))
        before=dict(a.annual_rows(uid,year))[d]
        self.assertEqual(before['calendar_premium'],0)
        self.assertEqual(self.day(str(d),'','8','1').status_code,303)
        with a.db() as c:
            c.execute('INSERT INTO overtime_config VALUES(?,?,?)',(uid,year,3000))
            c.execute('INSERT INTO overtime_options VALUES(?,?,?,?)',(uid,str(d),60,json.dumps({'v':2,'blocks':[[60,True,True,2500,0,0,0,0,0,0]]})))
        for pay,expected in [('0',(0,480,480,1500)),('1',(480,0,480,1020))]:
            self.assertEqual(self.day(str(d),'','8','1',pay).status_code,303)
            after=dict(a.annual_rows(uid,year))[d]
            self.assertEqual((after['work'],after['fest'],after['paid'],after['extra']),expected)
            self.assertEqual((after['calendar_premium'],after['calendar_taxfree'],after['calendar_svfree'],after['ot_net']),(0,0,0,3750))
            self.assertEqual(after['actual_work'],480)
            cfg=a.config(uid,year);wc=a.winter_config(uid,year)
            t,rate,bonus,pension,gross,winter=a.month_totals([(d,after)],6,cfg,wc,r)
            self.assertEqual(gross+pension,20800+3750)
            self.assertEqual(a.soka_gains([after],2600,2600,F(100),F('14.6'),0,6)[0],20800+3750)
            self.assertEqual(a.soka_gains([after],2600,2600,F(100),F('14.6'),0,6,99999)[0],99999)
            n=dict(a.net_calculate(uid,year,6,a.net_config(uid,year,6)))
            self.assertEqual(n.get('Davon Sonn-/Feiertagszuschläge reguläre Arbeit',0),0)
            self.assertEqual(n.get('Davon steuerfrei (reguläre Arbeit)',0),0)
    def test_credit_week_confirm_repeat_and_clear(self):
        a=self.app;d=date(2026,6,4)
        self.assertEqual(self.week('2026-06-01',str(d),'','8').status_code,303)
        self.assertEqual(dict(a.annual_rows(1,2026))[d]['holiday_credit'],1440)
        res=self.week('2026-06-01',str(d),'','8','1')
        self.assertEqual(res.status_code,200)
        snap=re.search(rb'name="snapshot" value="([^"]+)"',res.body).group(1).decode()
        self.assertIn(b'name="holiday_pay" value="1"',res.body)
        self.assertEqual(self.week('2026-06-01',str(d),'','8','1','yes',snap).status_code,303)
        self.assertEqual(dict(a.annual_rows(1,2026))[d]['holiday_credit'],960)
        self.assertEqual(self.day(str(d),'','8','0','1').status_code,303)
        self.assertEqual(dict(a.annual_rows(1,2026))[d]['holiday_credit'],960)
        self.assertEqual(self.day(str(d),'F').status_code,303)
        self.assertEqual(dict(a.annual_rows(1,2026))[d]['holiday_credit'],0)
        with a.db() as c:self.assertEqual(c.execute('SELECT count(*) FROM holiday_work').fetchone()[0],0)
    def test_credit_allocation_payout_and_stale_options(self):
        a=self.app;d=date(2026,6,4)
        self.assertEqual(self.day(str(d),'','8','1').status_code,303)
        with a.db() as c:c.execute('INSERT INTO overtime_config VALUES(1,2026,3000)')
        class R:
            def __init__(self,f):self.f=f
            async def form(self):return self.f
        f={'csrf':self.s['csrf'],'day':str(d),'kind':'holiday','minutes':'1440','block_count':'2','hours_0':'12','hours_1':'12','net_0':'1','soka_1':'1'}
        with patch.object(a,'session',return_value=self.s):
            self.assertEqual(asyncio.run(a.save_overtime_options(R(f))).status_code,303)
            self.assertEqual(asyncio.run(a.save_overtime_options(R({**f,'holiday_0':'100'}))).status_code,400)
        row=dict(a.annual_rows(1,2026))[d]
        self.assertEqual((row['extra'],row['ot_total'],row['ot_net'],row['ot_soka']),(1500,75000,36000,36000))
        self.assertIn(b'Feiertagsgutschrift',a.overtime_page(self.s,2026).body)
        self.assertEqual(self.day(str(d),'','8','1').status_code,303)
        self.assertEqual(dict(a.annual_rows(1,2026))[d]['ot_net'],36000)
        self.assertEqual(self.day(str(d),'','8','1','1').status_code,303)
        self.assertEqual(dict(a.annual_rows(1,2026))[d]['ot_net'],0)
        with patch.object(a,'session',return_value=self.s):self.assertEqual(asyncio.run(a.save_overtime_options(R(f))).status_code,409)
    def test_au_restores_holiday_credit(self):
        a=self.app;d=date(2026,6,4)
        self.day(str(d),'','8','0','1')
        with a.db() as c:
            c.execute("INSERT INTO au_groups(id,user_id,label,icd,block,rate,remind,block_confirmed) VALUES(1,1,'Test','A00','',NULL,0,0)")
            c.execute("INSERT INTO au_periods VALUES(1,1,1,?,?)",(str(d),str(d)))
            a.au_sync_range(c,1,1,1,d,d)
        self.assertEqual(dict(a.annual_rows(1,2026))[d]['holiday_credit'],0)
        self.assertEqual(self.day(str(d),'K').status_code,303)
        with a.db() as c:
            a.au_release_period(c,1,1,1)
            c.execute('DELETE FROM au_periods WHERE id=1')
        self.assertEqual(dict(a.annual_rows(1,2026))[d]['holiday_credit'],960)
    def test_legacy_and_large_credits(self):
        a=self.app;d=date(2026,6,4)
        with a.db() as c:c.execute('INSERT INTO work_days VALUES(1,?,480,\'\',0,\'\')',(str(d),))
        old=dict(a.annual_rows(1,2026))[d];self.assertEqual((old['work'],old['holiday_credit'],old['calendar_premium']),(0,0,0))
        self.assertIn(b'Alt-Eintrag: f',a.entry_page(self.s,2026,6).body)
        self.assertEqual(self.day(str(d),'','24').status_code,303)
        row=dict(a.annual_rows(1,2026))[d];self.assertEqual(row['holiday_credit'],4320)
        self.assertEqual([x[0] for x in a._sm_ot.blocks(4320)],[1440,1440,1440])
        self.assertIn(b'72 h',a.overtime_page(self.s,2026).body)
        self.assertEqual(self.day(str(d),'','8','0','invalid').status_code,400)
    def test_schema3_migration_preserves_existing_data_and_rolls_back(self):
        a=self.app
        with a.db() as c:
            c.execute('DROP TABLE holiday_work');c.execute('PRAGMA user_version=2')
            c.execute("INSERT INTO work_days VALUES(1,'2026-06-04',0,'F',60,'')")
            c.execute("INSERT INTO overtime_options VALUES(1,'2026-06-04',60,?)",(json.dumps([[True,False,20000]]),))
        orig=a._sm_db._schema_v3
        def fail(c):
            orig(c);raise RuntimeError('simulated migration failure')
        with patch.object(a._sm_db,'_schema_v3',side_effect=fail):
            with self.assertRaises(RuntimeError):a.migrate_schema()
        with a.db() as c:
            self.assertEqual(c.execute('PRAGMA user_version').fetchone()[0],2)
            self.assertIsNone(c.execute("SELECT 1 FROM sqlite_master WHERE name='holiday_work'").fetchone())
        self.assertTrue(a.migrate_schema());self.assertFalse(a.migrate_schema())
        with a.db() as c:
            self.assertEqual(c.execute('PRAGMA user_version').fetchone()[0],3)
            self.assertEqual(c.execute('SELECT count(*) FROM holiday_work').fetchone()[0],0)
            self.assertEqual(tuple(c.execute('SELECT minutes,code,extra FROM work_days').fetchone()),(0,'F',60))
            self.assertEqual(c.execute('SELECT payload FROM overtime_options').fetchone()[0],json.dumps([[True,False,20000]]))
    def test_existing_overtime_unchanged_and_ui(self):
        a=self.app
        with a.db() as c:
            c.execute("INSERT INTO overtime_config VALUES(1,2026,3000)")
            c.execute("INSERT INTO work_days VALUES(1,'2026-06-04',0,'F',60,'')")
            c.execute("INSERT INTO overtime_options VALUES(1,'2026-06-04',60,?)",(json.dumps([[True,True,20000]]),))
        v=dict(a.annual_rows(1,2026))[date(2026,6,4)]
        self.assertEqual((v['ot_total'],v['calendar_premium']),(9000,0))
        self.assertIn(b'Alt-Eintrag mit',a.entry_page(self.s,2026,6).body)
        self.assertIn(b'calendar_sfn_confirm',a.settings_page(self.s,year=2026).body)
        self.assertEqual(self.day('2026-06-04','','8','1').status_code,303)
        self.assertIn(b'FT-Arbeit',a.calendar_page(self.s,2026,6).body)
        with a.db() as c:self.assertEqual(c.execute("SELECT payload FROM overtime_options WHERE day='2026-06-04'").fetchone()[0],json.dumps([[True,True,20000]]))

def main():
    p=argparse.ArgumentParser();p.add_argument('--app',default='/opt/stunden-manager/app/main.py');args=p.parse_args();app=Path(args.app).resolve()
    with tempfile.TemporaryDirectory() as td:
        os.environ['SM_DB']=str(Path(td)/'bootstrap.sqlite3');spec=importlib.util.spec_from_file_location('sm_entry_test_app',app);m=importlib.util.module_from_spec(spec);sys.modules[spec.name]=m;spec.loader.exec_module(m);EntryTests.app=m
        return 0 if unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.loadTestsFromTestCase(EntryTests)).wasSuccessful() else 1
if __name__=='__main__':raise SystemExit(main())
