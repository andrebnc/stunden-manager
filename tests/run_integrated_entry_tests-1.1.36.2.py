#!/usr/bin/env python3
"""Atomic individual/week entry, with editable overtime blocks and legacy data."""
import argparse, importlib.util, json, os, re, sys, tempfile, unittest, html
from datetime import date
from pathlib import Path
from unittest.mock import patch

class IntegratedTests(unittest.TestCase):
    def setUp(self):
        td=tempfile.TemporaryDirectory();self.addCleanup(td.cleanup)
        self.a=self.app;self.a.DB=Path(td.name)/'test.sqlite3';self.a.init()
        self.s={'user_id':1,'csrf':'csrf-test'}
        with self.a.db() as c:c.execute('INSERT INTO overtime_config VALUES(1,2026,2600)')
    def item(self,day,extra='0',hours='8',code='',pay='0',manual=None,holiday=None):
        with self.a.db() as c:snapshot=self.a.entry_snapshot(c,1,date.fromisoformat(day))
        return {'snapshot':snapshot,'code':code,'hours':hours,'extra':extra,'lfz':'','holiday_pay':pay,'manual':manual or [],'holiday':holiday or []}
    def day(self,day,item,confirmed='yes'):
        with patch.object(self.a,'session',return_value=self.s):
            return self.a.save_day(None,self.s['csrf'],day,item['hours'],item['code'],item['extra'],item['lfz'],confirmed,item['holiday_pay'],json.dumps(item))
    def week(self,items,confirmed='',snapshot=''):
        with patch.object(self.a,'session',return_value=self.s):
            return self.a.save_week(None,self.s['csrf'],'2026-06-01','','','',list(items),confirmed,snapshot,'0',json.dumps(items))
    def row(self,d):return dict(self.a.annual_rows(1,2026))[date.fromisoformat(d)]
    def stored(self,day,table='overtime_options'):
        with self.a.db() as c:
            r=c.execute('SELECT payload FROM '+table+' WHERE user_id=1 AND day=?',(day,)).fetchone()
            return r[0] if r else None
    def test_day_creates_and_edits_blocks_atomically(self):
        d='2026-06-02'; item=self.item(d,'8',manual=[{'hours':'5','premium':'25','paid':'1'},{'hours':'3','premium':'50','paid':'0'}])
        self.assertEqual(self.day(d,item).status_code,303)
        v=self.row(d);self.assertEqual((v['manual_extra'],v['ot_total'],v['ot_net'],v['ot_soka']),(480,27950,16250,16250))
        item=self.item(d,'8',manual=[{'hours':'4','premium':'25','paid':'0'},{'hours':'2','premium':'50','paid':'1'},{'hours':'2','paid':'1'}])
        self.assertEqual(self.day(d,item).status_code,303)
        self.assertEqual([x[0] for x in json.loads(self.stored(d))['blocks']],[240,120,120])
        self.assertEqual(self.row(d)['ot_net'],13000)
        self.assertEqual(self.day(d,self.item(d,'0')).status_code,303)
        self.assertIsNone(self.stored(d));self.assertEqual(self.row(d)['ot_total'],0)
    def test_invalid_blocks_reject_every_change(self):
        d='2026-06-02'; good=self.item(d,'2',manual=[{'hours':'2','paid':'1'}]);self.assertEqual(self.day(d,good).status_code,303)
        old=self.stored(d)
        for b in ([{'hours':'1'}],[{'hours':'3','premium':'1001'}],[{'hours':'3','paid':'bad'}],[{'hours':'3','night_cap':'25'}]):
            self.assertEqual(self.day(d,self.item(d,'3',hours='7',manual=b)).status_code,400)
            self.assertEqual(self.stored(d),old);self.assertEqual(self.row(d)['actual_work'],480)
    def test_stale_snapshot_does_not_overwrite_newer_options(self):
        d='2026-06-02'; first=self.item(d,'2',manual=[{'hours':'2','paid':'1'}]);second=self.item(d,'3',manual=[{'hours':'3','paid':'0'}])
        self.assertEqual(self.day(d,first).status_code,303);self.assertEqual(self.day(d,second).status_code,409)
        self.assertEqual(self.row(d)['ot_net'],5200)
    def test_week_mixed_days_and_confirmation(self):
        a='2026-06-01'; b='2026-06-02'; initial=self.item(a,'1',manual=[{'hours':'1','paid':'1'}]);self.day(a,initial)
        items={a:self.item(a,'2',manual=[{'hours':'1','paid':'1','premium':'25'},{'hours':'1','paid':'0'}]),b:self.item(b,'1,5',hours='7',manual=[{'hours':'1,5','premium':'50','paid':'1'}])}
        confirm=self.week(items);self.assertEqual(confirm.status_code,200);self.assertIn(b'Wochen',confirm.body)
        self.assertEqual(self.row(a)['manual_extra'],60);self.assertIsNone(self.stored(b))
        token=re.search(rb'name="snapshot" value="([^"]+)"',confirm.body).group(1).decode()
        raw=html.unescape(re.search(rb'name="entry_blocks" value="([^"]+)"',confirm.body).group(1).decode());self.assertEqual(json.loads(raw),items)
        self.assertEqual(self.week(items,'yes',token).status_code,303)
        self.assertEqual(self.row(a)['ot_net'],3250);self.assertEqual(self.row(b)['ot_net'],5850)
        self.assertEqual(self.row(b)['actual_work'],420)
    def test_week_invalid_second_day_does_not_save_first(self):
        a='2026-06-01';b='2026-06-02';items={a:self.item(a,'2',manual=[{'hours':'2','paid':'1'}]),b:self.item(b,'2',manual=[{'hours':'1'}])}
        self.assertEqual(self.week(items).status_code,400)
        with self.a.db() as c:self.assertEqual(c.execute('SELECT count(*) FROM work_days').fetchone()[0],0)
    def test_holiday_credit_and_manual_separate_no_double_premium(self):
        d='2026-06-04'; item=self.item(d,'1',pay='0',manual=[{'hours':'1','premium':'25','paid':'1'}],holiday=[{'hours':'8','paid':'1'},{'hours':'16','paid':'0'}])
        self.assertEqual(self.day(d,item).status_code,303)
        v=self.row(d);self.assertEqual((v['holiday_credit'],v['manual_extra'],v['ot_net'],v['ot_soka']),(1440,60,24050,24050))
        bad=self.item(d,'0',pay='1',holiday=[{'hours':'16','premium':'25','paid':'1'}]);self.assertEqual(self.day(d,bad).status_code,400)
        good=self.item(d,'0',pay='1',holiday=[{'hours':'16','paid':'1'}]);self.assertEqual(self.day(d,good).status_code,303)
        v=self.row(d);self.assertEqual((v['holiday_credit'],v['ot_net'],v['paid']),(960,41600,510))
    def test_legacy_payload_is_not_rewritten_if_unchanged(self):
        d='2026-06-02';payload=json.dumps([[True,False,2500],[False,True,5000]])
        with self.a.db() as c:
            c.execute('INSERT INTO work_days VALUES(?,?,?,?,?,?)',(1,d,480,'',120,''));c.execute('INSERT INTO overtime_options VALUES(?,?,?,?)',(1,d,120,payload))
        item=self.item(d,'2',manual=[{'hours':'1','premium':'25','paid':'legacy_soka'},{'hours':'1','premium':'50','paid':'legacy_net'}])
        self.assertEqual(self.day(d,item).status_code,303);self.assertEqual(self.stored(d),payload)
    def test_au_restoration_and_no_overwrite(self):
        d='2026-06-04';original=self.item(d,'0',pay='1',holiday=[{'hours':'16','paid':'1'}]);self.assertEqual(self.day(d,original).status_code,303)
        old=self.stored(d,'holiday_work');day=date.fromisoformat(d)
        with self.a.db() as c:
            c.execute("INSERT INTO au_groups(id,user_id,label,icd,block,rate,remind,block_confirmed) VALUES(1,1,'Test','A00','',NULL,0,0)")
            c.execute('INSERT INTO au_periods VALUES(1,1,1,?,?)',(d,d));self.a.au_sync_range(c,1,1,1,day,day)
        item=self.item(d,'0',hours='0',code='K',pay='1');self.assertEqual(self.day(d,item).status_code,303);self.assertEqual(self.stored(d,'holiday_work'),old)
        self.assertEqual(self.day(d,self.item(d,'0',pay='1',holiday=[{'hours':'16','paid':'0'}])).status_code,409)
        with self.a.db() as c:self.a.au_release_period(c,1,1,1);c.execute('DELETE FROM au_periods WHERE id=1')
        self.assertEqual(self.row(d)['ot_net'],41600)
    def test_form_layout_and_snapshot_match(self):
        d='2026-06-02';self.day(d,self.item(d,'2',manual=[{'hours':'2','paid':'1'}]))
        page=self.a.entry_page(self.s,2026,6).body.decode();form=re.search(r'<form class="day [^>]+id="d2026-06-02".*?</form>',page,re.S).group(0)
        row=re.search(r'<details class="day-row [^>]+id="row-2026-06-02"([^>]*)><summary class="day-summary">(.*?)</summary>',page)
        self.assertEqual(row.group(1),'')
        self.assertIn('Gespeichert',row.group(2))
        self.assertIn('2 h Überstunden',row.group(2))
        opened=self.a.entry_page(self.s,2026,6,open_day=d).body.decode()
        self.assertIn('id="row-2026-06-02" open>',opened)
        self.assertIn('Woche bearbeiten',opened)
        self.assertIn('data-entry-form="day"',form);self.assertIn('data-kind="manual"',form);self.assertIn('Überstunden werden als Lohn ausgezahlt',form);self.assertIn('data-ot-action="add"',form)
        self.assertNotIn('<details class="ot-entry"',form);self.assertNotIn('action="/ueberstunden-optionen"',page)
        self.assertLess(form.index('class="entry-save"'),form.index('<details class="day-options">'))
        self.assertIn('Weitere Angaben · 2 h Überstunden',form)
        self.assertRegex(form,r'<details class="day-options">.*data-kind="manual"')
        with self.a.db() as c: self.assertIn('data-snapshot="'+self.a.entry_snapshot(c,1,date.fromisoformat(d))+'"',form)
        with patch.object(self.a,'session',return_value=self.s):week=self.a.week_page(None,'2026-06-01').body.decode()
        self.assertNotIn('data-entry-form="week"',week);self.assertNotIn('data-entry-day=',week);self.assertIn('Gleichen Status oder gleiche Arbeitsstunden',week)
    def test_decimal_comma_premiums_independent(self):
        d='2026-06-02'; item=self.item(d,'2',manual=[{'hours':'1','premium':'25,5','paid':'1'},{'hours':'1','premium':'50,25','paid':'0'}])
        self.assertEqual(self.day(d,item).status_code,303)
        blocks=json.loads(self.stored(d))['blocks'];self.assertEqual([x[3] for x in blocks],[2550,5025])
        page=self.a.entry_page(self.s,2026,6).body.decode();form=re.search(r'<form class="day [^>]+id="d2026-06-02".*?</form>',page,re.S).group(0)
        self.assertEqual(form.count('data-ot="premium" type="text" inputmode="decimal"'),2)
        self.assertIn('value="25.5"',form);self.assertIn('value="50.25"',form)
    def test_bulk_week_keeps_existing_overtime(self):
        d='2026-06-02';self.assertEqual(self.day(d,self.item(d,'2',manual=[{'hours':'1','premium':'25','paid':'1'},{'hours':'1','premium':'50','paid':'0'}])).status_code,303)
        old=self.stored(d)
        with patch.object(self.a,'session',return_value=self.s):
            args=(None,self.s['csrf'],'2026-06-01','','','7',[d,'2026-06-03'])
            confirm=self.a.save_week(*args);self.assertEqual(confirm.status_code,200)
            token=re.search(rb'name="snapshot" value="([^"]+)"',confirm.body).group(1).decode()
            self.assertEqual(self.a.save_week(*args,'yes',token).status_code,303)
        self.assertEqual(self.stored(d),old);self.assertEqual(self.row(d)['actual_work'],420);self.assertEqual(self.row('2026-06-03')['actual_work'],420)
    def test_no_js_marker_and_malformed_week_rejected(self):
        with patch.object(self.a,'session',return_value=self.s):
            self.assertEqual(self.a.save_day(None,self.s['csrf'],'2026-06-02','8','','2','','','0','pending').status_code,400)
            for raw in ('pending','null','{"2026-06-02":null}'):
                self.assertEqual(self.a.save_week(None,self.s['csrf'],'2026-06-01','','','',['2026-06-02'],'','','0',raw).status_code,400)
        with self.a.db() as c:self.assertEqual(c.execute('SELECT count(*) FROM work_days').fetchone()[0],0)

    def rule_post(self,values):
        import asyncio
        class Request:
            async def form(self):return values
        with patch.object(self.a,'session',return_value=self.s):
            return asyncio.run(self.a.save_rules(Request()))
    def preset_form(self,year='2026',**kw):
        return {'csrf':self.s['csrf'],'scope':'overtime','year':year,'calendar_sunday_pct':'80','calendar_holiday_pct':'225','calendar_sfn_confirm':'1','ot_default_premium_bp':'25,5','ot_default_night_bp':'30','ot_default_saturday_bp':'15','ot_default_paid':'1',**kw}
    def test_overtime_settings_moved_once(self):
        from html.parser import HTMLParser
        text=self.a.settings_page(self.s,year=2026).body.decode()
        self.assertIn('Überstunden und Zuschläge',text);self.assertNotIn('Urlaub und Überstunden',text)
        for k in ('calendar_sunday_pct','calendar_holiday_pct','calendar_sfn_confirm','ot_default_premium_bp','ot_default_night_bp','ot_default_saturday_bp','ot_default_paid'):
            self.assertEqual(text.count('name="'+k+'"'),1,k)
            self.assertGreater(text.index('name="'+k+'"'),text.index('Überstunden und Zuschläge'))
        self.assertEqual(text.count('action="/ueberstunden-satz"'),1)
    def test_presets_save_inherit_and_keep_other_values(self):
        before=self.a.rules(1,2026);before['summer_week']=525;before['rose']=0
        with self.a.db() as c:c.execute('INSERT INTO rules_config VALUES(?,?,?)',(1,2026,json.dumps(before)))
        self.assertEqual(self.rule_post(self.preset_form()).status_code,303)
        after=self.a.rules(1,2026);self.assertEqual((after['summer_week'],after['rose'],after['calendar_sunday_pct'],after['calendar_holiday_pct'],after['calendar_sfn_confirm']),(525,0,80,225,1))
        self.assertEqual((after['ot_default_premium_bp'],after['ot_default_night_bp'],after['ot_default_saturday_bp'],after['ot_default_paid']),(2550,3000,1500,1))
        self.assertEqual(self.a.rules(1,2027),after);self.assertEqual(self.a.rules(1,2025)['ot_default_premium_bp'],0)
        self.assertEqual(self.a.overtime_rate(1,2026),2600)
    def test_general_settings_preserve_presets(self):
        self.rule_post(self.preset_form());before=self.a.rules(1,2026)
        f={'csrf':self.s['csrf'],'scope':'general','year':'2026','rose':'1'}
        for k,label,lo,hi in self.a.RULE_FIELDS:
            if not k.startswith('calendar_'):f[k]=str(before[k]/60 if k in self.a.HOUR_FIELDS else before[k])
        f['summer_week']='9'
        self.assertEqual(self.rule_post(f).status_code,303)
        after=self.a.rules(1,2026);self.assertEqual(after['summer_week'],540)
        for k in ('calendar_sunday_pct','calendar_holiday_pct','calendar_sfn_confirm','ot_default_premium_bp','ot_default_night_bp','ot_default_saturday_bp','ot_default_paid'):self.assertEqual(after[k],before[k])
        f.pop('scope');self.assertEqual(self.rule_post(f).status_code,303);self.assertEqual(self.a.rules(1,2026)['ot_default_paid'],1)
    def test_vacation_options_save_independently_of_worktime(self):
        a=self.a; before=a.rules(1,2026)
        settings=a.settings_page(self.s,year=2026,section='urlaub').body.decode()
        vacation=re.search(r'<details id="urlaubseinstellungen" open>.*?</details>',settings,re.S).group()
        for key in ('rose','bridge','christmas'):
            self.assertEqual(settings.count(f'name="{key}"'),1)
            self.assertIn(f'name="{key}"',vacation)
        self.assertIn('/urlaub?year=2026#urlaubstage',vacation)
        base={'csrf':self.s['csrf'],'year':'2026'}
        saved=self.rule_post({**base,'scope':'vacation','bridge':'1'})
        self.assertEqual(saved.status_code,303)
        self.assertIn('bereich=urlaub',saved.headers['location'])
        expected={**before,'rose':0,'bridge':1,'christmas':0}
        self.assertEqual(a.rules(1,2026),expected)
        work={**base,'scope':'worktime'}
        for key,label,lo,hi in a.RULE_FIELDS:
            if not key.startswith('calendar_'):
                work[key]=str(expected[key]/60 if key in a.HOUR_FIELDS else expected[key])
        work['summer_week']='9'
        self.assertEqual(self.rule_post(work).status_code,303)
        self.assertEqual(a.rules(1,2026),{**expected,'summer_week':540})
    def test_invalid_presets_atomic(self):
        before=self.a.rules(1,2026)
        for f in (self.preset_form(ot_default_night_bp='1000,01'),self.preset_form(ot_default_premium_bp='NaN'),self.preset_form(calendar_sunday_pct='-1')):
            self.assertEqual(self.rule_post(f).status_code,400);self.assertEqual(self.a.rules(1,2026),before)
    def test_defaults_only_new_manual_blocks(self):
        d='2026-06-02';self.day(d,self.item(d,'2',manual=[{'hours':'2','premium':'10','paid':'0'}]));old=self.stored(d)
        self.rule_post(self.preset_form());rule=self.a.rules(1,2026)
        empty=self.a.entry_ot_editor(self.s,date(2026,6,3),'manual',0,None,2600,rule=rule)
        self.assertIn('data-default-premium="25.5"',empty);self.assertIn('data-default-paid="1"',empty);self.assertIn('name="premium_0" value="25.5"',empty);self.assertIn('data-ot-key="night" data-ot-value="30"',empty);self.assertIn('data-ot-key="holiday" data-ot-value="225"',empty)
        page=self.a.entry_page(self.s,2026,6).body.decode();form=re.search(r'<form class="day [^>]+id="d2026-06-02".*?</form>',page,re.S).group(0)
        self.assertIn('name="premium_0" value="10"',form);self.assertEqual(self.stored(d),old)
        credit=self.a.entry_ot_editor(self.s,date(2026,6,4),'holiday',960,None,2600,rule=rule)
        self.assertNotIn('data-ot-action="preset"',credit);self.assertIn('data-default-paid="0"',credit)

    def test_weighted_hours_for_every_premium_type(self):
        from decimal import Decimal
        for i,key in enumerate(('premium','night','sunday','holiday')):
            d=f'2026-06-{8+i:02d}'
            self.assertEqual(self.day(d,self.item(d,'4',manual=[{'hours':'4',key:'25','paid':'0'}])).status_code,303)
            v=self.row(d)
            self.assertEqual((v['manual_extra'],v['extra'],v['ot_weighted'],v['ot_total'],v['ot_net'],v['ot_soka']),(240,240,Decimal(300),13000,0,0),key)
        rows=list(self.a.annual_rows(1,2026)); t,*_=self.a.month_totals(rows,6,self.a.config(1,2026),self.a.winter_config(1,2026),self.a.rules(1,2026))
        self.assertEqual((t['extra'],t['ot_weighted']),(960,1200))
        overview=self.a.overview(self.s,2026,'/uebersicht').body.decode();ot=self.a.overtime_page(self.s,2026).body.decode()
        self.assertIn('Überstd. inkl. Zuschläge (h)',overview);self.assertIn('Überstunden inkl. Zuschläge (h)',ot);self.assertIn('<td>16</td><td>20</td>',ot)
        row=next(x for x in re.findall(r'<tr><td>Juni</td>.*?</tr>',overview,re.S) if x.count('<td')>=19);self.assertEqual(re.findall(r'<td[^>]*>(.*?)</td>',row)[10],'20')
    def test_weighted_automatic_holiday_only_once(self):
        for pay,expected in [('0',1440),('1',960)]:
            d='2026-06-04';self.assertEqual(self.day(d,self.item(d,'0',pay=pay,holiday=[{'hours':str(expected//60),'paid':'0'}])).status_code,303)
            v=self.row(d);self.assertEqual((v['holiday_credit'],v['extra'],v['ot_weighted'],v['ot_total']),(expected,expected,expected,expected*2600//60))
    def test_overtime_overview_separates_recording_payroll_and_holiday_credit(self):
        d='2026-06-02'
        with self.a.db() as c:
            c.execute('INSERT INTO work_days VALUES(?,?,?,?,?,?)',(1,d,480,'',120,''))
            c.execute('INSERT INTO overtime_options VALUES(?,?,?,?)',
                      (1,d,120,json.dumps([[True,False,2500],[False,True,5000]])))
            c.execute('INSERT INTO work_days VALUES(?,?,?,?,?,?)',(2,d,480,'',180,''))
        holiday='2026-06-04'
        item=self.item(holiday,'0',pay='1',holiday=[{'hours':'3','paid':'1'},{'hours':'13','paid':'0'}])
        self.assertEqual(self.day(holiday,item).status_code,303)
        page=self.a.overtime_page(self.s,2026).body.decode()
        self.assertIn('id="ot-erfasst">2 h</strong>',page)
        self.assertIn('id="ot-lohn">4 h</strong>',page)
        self.assertIn('id="ot-feiertag">16 h</strong>',page)
        self.assertIn('<details><summary>Aufschlüsselung nach Kalenderwoche</summary>',page)
        self.assertIn('/?year=2026&amp;month=6&amp;ueberstunden=2026-06-04#d2026-06-04',page)
        entry=self.a.entry_page(self.s,2026,6,overtime_day=holiday).body.decode()
        self.assertEqual(entry.count('<details class="day-options" open>'),1)
        form=re.search(r'<form class="day [^>]+id="d2026-06-04".*?</form>',entry,re.S).group(0)
        self.assertIn('<details class="day-options" open>',form)
        self.assertIn('keine Überstunden oder Feiertagsgutschriften',self.a.overtime_page(self.s,2027).body.decode())
    def test_weighted_exact_decimal_and_payout_unchanged(self):
        from decimal import Decimal
        d='2026-06-02';self.assertEqual(self.day(d,self.item(d,'2',manual=[{'hours':'1','premium':'25,5','night':'30','paid':'1'},{'hours':'1','holiday':'100','paid':'0'}])).status_code,303)
        v=self.row(d);self.assertEqual((v['extra'],v['ot_weighted']),(120,Decimal('213.30')))
        from fractions import Fraction
        self.assertEqual(v['ot_net'],Fraction(2600*15550,10000));self.assertEqual(v['ot_soka'],v['ot_net']);self.assertEqual(v['ot_total'],v['ot_net']+5200)
        rows=list(self.a.annual_rows(1,2026));t,*_=self.a.month_totals(rows,6,self.a.config(1,2026),self.a.winter_config(1,2026),self.a.rules(1,2026));self.assertEqual(t['ot_net'],round(v['ot_net']))
        m,daily,summary=next(self.a.export_data(1,2026,[6]));self.assertEqual(next(x[-1] for x in daily if str(x[0])==d),Decimal('213.30'));self.assertEqual(next(x[1] for x in summary if x[0]=='Überstunden inkl. Zuschläge (h)'),3.555)
    def test_holiday_presets_explain_total_and_surcharge(self):
        self.assertEqual(self.rule_post(self.preset_form(calendar_holiday_pct='200')).status_code,303)
        r=self.a.rules(1,2026);empty=self.a.entry_ot_editor(self.s,date(2026,6,3),'manual',0,None,2600,rule=r)
        self.assertIn('data-ot-key="holiday" data-ot-value="200"',empty);self.assertIn('200 % Zuschlag übernehmen (300 % gesamt)',empty)
        settings=self.a.settings_page(self.s,year=2026).body.decode();self.assertIn('200 % Zuschlag (300 % Gesamtvergütung)',settings)
        self.assertIn('Vorgabe übernommen:',self.a._sm_ui.ENTRY_OVERTIME_JS)
    def test_weighted_legacy_and_no_rate(self):
        from decimal import Decimal
        d='2026-06-02';payload=json.dumps([[False,False,2500],[False,True,5000]])
        with self.a.db() as c:
            c.execute('INSERT INTO work_days VALUES(?,?,?,?,?,?)',(1,d,480,'',120,''));c.execute('INSERT INTO overtime_options VALUES(?,?,?,?)',(1,d,120,payload));c.execute('DELETE FROM overtime_config WHERE user_id=1')
        v=self.row(d);self.assertEqual((v['extra'],v['ot_weighted'],v['ot_total']),(120,Decimal(165),0));self.assertEqual(self.stored(d),payload)

    def test_holiday_corrected_preset_and_all_additive(self):
        d='2026-06-02'
        self.assertEqual(self.day(d,self.item(d,'8',hours='8',manual=[{'hours':'8','holiday':'200','paid':'1'}])).status_code,303)
        v=self.row(d);self.assertEqual((v['manual_extra'],v['ot_weighted'],v['ot_total'],v['ot_net'],v['ot_soka']),(480,1440,62400,62400,62400))
        d='2026-06-03';self.assertEqual(self.day(d,self.item(d,'4',manual=[{'hours':'4','premium':'25','night':'25','sunday':'75','holiday':'200','paid':'0'}])).status_code,303)
        v=self.row(d);self.assertEqual((v['ot_weighted'],v['ot_total']),(1020,44200))
    def test_existing_holiday_payout_kept_new_credit_unpaid(self):
        d='2026-06-04'; payload=json.dumps({'v':2,'blocks':[[480,True,True,0,0,0,0,0,0,0],[480,False,False,0,0,0,0,0,0,0]]})
        with self.a.db() as c:
            c.execute('INSERT INTO work_days VALUES(?,?,?,?,?,?)',(1,d,480,'',0,''))
            c.execute('INSERT INTO holiday_work VALUES(?,?,?,?,?)',(1,d,0,960,payload))
        v=self.row(d);self.assertEqual((v['holiday_credit'],v['ot_weighted'],v['ot_net'],v['ot_soka'],v['ot_total']),(1440,1440,20800,20800,62400))
        page=self.a.entry_page(self.s,2026,6).body.decode();self.assertIn('zusätzliche Stunden sind zunächst nicht zur Auszahlung markiert',page)
        self.assertEqual(self.stored(d,'holiday_work'),payload)
        overview=self.a.overtime_page(self.s,2026).body.decode()
        self.assertIn('24 h Zeitwert · 8 h für Nettolohn vorgesehen',overview)
        self.assertEqual(self.day(d,self.item(d,'0',holiday=[{'hours':'8','paid':'1'},{'hours':'8','paid':'0'},{'hours':'8','paid':'0'}])).status_code,303)
        self.assertEqual(self.row(d)['ot_net'],20800)
    def test_holiday_zero_custom_and_sunday_exceptions(self):
        w=self.a._sm_worktime
        for pct in (0,25,200,225):
            rule={'calendar_holiday_pct':pct,'calendar_sunday_pct':75}
            for d in (date(2026,6,4),date(2026,4,5),date(2026,5,24),date(2022,5,1),date(2022,12,25)):
                self.assertEqual(w.holiday_credit(d,480,False,rule),480+480*pct//100)
                self.assertEqual(w.holiday_credit(d,480,True,rule),480*pct//100)
            for d in (date(2027,10,3),date(2027,12,26)):
                self.assertEqual(w.holiday_credit(d,480,False,rule),840)
                self.assertEqual(w.holiday_credit(d,480,True,rule),360)


def main():
    p=argparse.ArgumentParser();p.add_argument('--app',default='/opt/stunden-manager/app/main.py');a=p.parse_args();app=Path(a.app).resolve()
    with tempfile.TemporaryDirectory() as td:
        os.environ['SM_DB']=str(Path(td)/'bootstrap.sqlite3');spec=importlib.util.spec_from_file_location('integrated_entry_app',app);m=importlib.util.module_from_spec(spec);sys.modules[spec.name]=m;spec.loader.exec_module(m);IntegratedTests.app=m
        return 0 if unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.loadTestsFromTestCase(IntegratedTests)).wasSuccessful() else 1
if __name__=='__main__':raise SystemExit(main())
