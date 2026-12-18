#!/usr/bin/env python3
import argparse, ast, hashlib, importlib.util, json, os, subprocess, sys, tempfile, unittest
import asyncio
from datetime import date
from decimal import Decimal as D
from fractions import Fraction
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from starlette.datastructures import FormData

BODY_HASHES = {'month_totals': 'f23e1226ed9a58bed957ee13c525667c73bfaa8fbe69add40503e49c0bf2da18', 'net_config': '2429a69ea519c4aa7ce65ed4c343f017e646b5c89505643eccbd65b387d99ac0', 'net_correction': 'd06a6ef846b8f82050565b9c2049ab5e2a5654a907e162b839479ee2267c7da6', 'correction_positions': '402350b731628326ebd5db0f96abb06b34051de9ad60a2a34a79279463779217', 'position_totals': '27493fa25bb7d24c37e8864f52efcd21c8eac4faa98dd2281ac10447c4c129fa', 'monthly_vl': '6a36f75dd138951ef163d6b34bf87df0c4a3d83d83063f39eb88da46b5c4e355', 'net_month_inputs': '41de4b55a3bda986bb5862fe7183c17383b1ce612618875dbfd4ef100a31da92', 'kug_index': 'ddd4a08afbbb529a3995ca18fc892f1315853537a9ebaae26d7a3b9594736e56', 'kug_lookup': '21a2d27bfdc6cd628e5c98a43f3e292d45e975e7b43e94637b3e9121cba6ab17', 'kug_auto_entgelte': 'c9f57474a4484aa359a32ca81b4082f3caa3dee1019a5a8d10e842d16f89d8b9', 'kug_estimate': '29287582bffaf9435a9641f31725bcf3edc223bf9279f14552065e11ebffc252', 'net_advance': '70f0b69d058d34df77d3834efed0b3e977c7abfefa0e61dfe8452bfd50032ee6', 'net_calculate': '7d14e686fa2197e1c1e878d573f8fa6753f879a6a98350d696e071eb18ced3cb', 'net_display': 'ce4b5fda6db41e664ca3765fa785c2e67901ba33fc11501061b60d165dfd95d6'}

def load_app(path, name, db):
    os.environ['SM_DB']=str(db)
    spec=importlib.util.spec_from_file_location(name,path); m=importlib.util.module_from_spec(spec); sys.modules[name]=m; spec.loader.exec_module(m); return m

class PayrollTests(unittest.TestCase):
    def setUp(self):
        td=tempfile.TemporaryDirectory(); self.addCleanup(td.cleanup)
        self.app.DB=Path(td.name)/'test.sqlite3'; self.app.init()
        if self.old: self.old.DB=self.app.DB
    def seed(self):
        a=self.app
        with a.db() as c:
            c.execute('INSERT INTO year_config VALUES(?,?,?,?,?,?)',(1,2026,2500,2600,15000,120))
            c.execute('INSERT INTO net_config VALUES(?,?)',(1,json.dumps({'klasse':'3','zkf':'1','kids':'1','young':'1'})))
            c.execute('INSERT INTO net_effective VALUES(?,?,?)',(1,2026*12+7,json.dumps({'klasse':'4','factor':'0.95'})))
            c.executemany('INSERT INTO work_days VALUES(?,?,?,?,?,?)',[(1,'2026-01-05',480,'',0,''),(1,'2026-01-06',0,'S',0,''),(1,'2026-04-07',510,'',60,''),(1,'2026-09-07',0,'K',0,'')])
            c.execute('INSERT INTO net_corrections VALUES(?,?,?,?)',(1,2026,1,json.dumps({'kug':'85','gross':'12.34','advance':'50','payout_adjust':'-1.23'})))
    def test_function_bodies_unchanged(self):
        tree=ast.parse((self.app_path.parent/'sm_payroll.py').read_text(encoding='utf-8'))
        actual={n.name:hashlib.sha256(ast.dump(ast.Module(body=n.body,type_ignores=[]),include_attributes=False).encode()).hexdigest() for n in tree.body if isinstance(n,ast.FunctionDef)}
        self.assertEqual(actual,BODY_HASHES)
    def test_standalone_import_does_not_create_database(self):
        db=self.app.DB.parent/'unused.sqlite3'; env=dict(os.environ,SM_DB=str(db),PYTHONDONTWRITEBYTECODE='1')
        subprocess.run([sys.executable,'-c','import sys; sys.path.insert(0,sys.argv[1]); import sm_payroll; assert "main" not in sys.modules',str(self.app_path.parent)],env=env,check=True,cwd=self.app.DB.parent)
        self.assertFalse(db.exists())
    def test_profiles_corrections_and_user_isolation(self):
        self.seed(); a=self.app
        self.assertEqual(a.net_config(1,2026,6)['klasse'],'3'); self.assertEqual(a.net_config(1,2026,7)['klasse'],'4'); self.assertEqual(a.net_config(2,2026,7)['klasse'],'1')
        self.assertEqual(a.net_correction(1,2026,1)['gross'],'12.34'); self.assertEqual(a.net_correction(2,2026,1)['gross'],'0')
    def submit_comparison(self, handler, **values):
        async def form():
            return FormData({'year':'2026','month':'1','csrf':'test-csrf',**values})
        with patch.object(self.app,'session',return_value={'user_id':1,'csrf':'test-csrf'}):
            return asyncio.run(handler(SimpleNamespace(form=form)))
    def test_comparison_preserves_forecast_and_other_monthly_values(self):
        self.seed()
        a=self.app
        profile=a.net_config(1,2026,1)
        expected=a.net_calculate(1,2026,1,profile)
        self.assertEqual(self.submit_comparison(a.save_net_comparison,payout_actual='1245,78',
                                                wage_tax='0',pension_total='150,00').status_code,303)
        correction=a.net_correction(1,2026,1)
        self.assertEqual(correction['payout_actual'],'1245.78')
        self.assertEqual(correction['statement_actual'],{'wage_tax':0,'pension_total':15000})
        self.assertEqual(correction['gross'],'12.34')
        self.assertEqual(correction['advance'],'50')
        self.assertEqual(a.net_calculate(1,2026,1,profile),expected)
        self.assertEqual(a.net_correction(1,2026,2)['payout_actual'],'')
        self.assertEqual(a.net_correction(2,2026,1)['payout_actual'],'')
        self.assertEqual(self.submit_comparison(a.save_net_correction,note='Test').status_code,303)
        self.assertEqual(a.net_correction(1,2026,1)['payout_actual'],'1245.78')
        self.assertEqual(a.net_correction(1,2026,1)['statement_actual'],correction['statement_actual'])
    def test_comparison_accepts_zero_and_clear_and_keeps_invalid_draft(self):
        self.seed()
        a=self.app
        self.assertEqual(self.submit_comparison(a.save_net_comparison,payout_actual='0',wage_tax='25').status_code,303)
        self.assertEqual(a.net_correction(1,2026,1)['payout_actual'],'0')
        error=self.submit_comparison(a.save_net_comparison,payout_actual='30,50',wage_tax='2,555')
        self.assertEqual(error.status_code,400)
        self.assertIn(b'value="30,50"',error.body)
        self.assertIn(b'value="2,555" aria-invalid="true"',error.body)
        self.assertIn(b'<details open><summary>Einzelbetr',error.body)
        self.assertEqual(a.net_correction(1,2026,1)['statement_actual'],{'wage_tax':2500})
        self.assertEqual(self.submit_comparison(a.save_net_comparison,csrf='falsch').status_code,403)
        self.assertEqual(self.submit_comparison(a.save_net_comparison,payout_actual='',wage_tax='').status_code,303)
        self.assertEqual(a.net_correction(1,2026,1)['payout_actual'],'')
        self.assertEqual(a.net_correction(1,2026,1)['statement_actual'],{})
    def test_comparison_renders_legacy_payout_even_without_forecast(self):
        a=self.app
        with a.db() as c:
            c.execute('INSERT INTO net_corrections VALUES(?,?,?,?)',(1,2028,1,json.dumps({'payout_actual':'42.10'})))
        page=a.net_page({'user_id':1,'csrf':'test-csrf'},2028,1).body.decode()
        self.assertIn('id="vergleich-prognose">Nicht berechenbar',page)
        self.assertIn('id="vergleich-ist">42,10',page)
        self.assertIn('id="vergleich-abweichung">–',page)
    def test_existing_gross_correction_keeps_sign_and_affects_only_its_month(self):
        self.seed()
        a = self.app
        year = 2026
        rows = list(a.annual_rows(1, year))
        cfg = a.config(1, year)
        winter = a.winter_config(1, year)
        rule = a.rules(1, year)

        def monthly_inputs(month):
            return a.net_month_inputs(1, year, month, rows, cfg, winter, rule)

        january_before = monthly_inputs(1)
        february_before = monthly_inputs(2)
        self.assertEqual(january_before['cash'], 1234)
        with a.db() as c:
            c.execute('UPDATE net_corrections SET payload=? WHERE user_id=? AND year=? AND month=?',
                      (json.dumps({'gross': '-5.67'}), 1, year, 1))
        january_after = monthly_inputs(1)
        self.assertEqual(january_after['cash'], -567)
        self.assertEqual(january_after['regular'], january_before['regular'] - 1801)
        self.assertEqual(january_after['bonus'], january_before['bonus'])
        self.assertEqual(monthly_inputs(2), february_before)
    def submit_positions(self, year, month, positions, *, removed=(), csrf='test-csrf', revision=None):
        a = self.app
        before = a._sm_payroll.correction_positions(a.net_correction(1,year,month), cents_round=a.cents_round)
        if revision is None:
            revision = a.positions_revision(before)
        fields = [('year',str(year)),('month',str(month)),('csrf',csrf),('revision',revision)]
        for values in positions:
            fields.extend(zip(('name','amount','tax','sv','soka'),values))
        fields.extend(('remove',str(i)) for i in removed)
        async def form():
            return FormData(fields)
        with patch.object(a,'session',return_value={'user_id':1,'csrf':'test-csrf'}):
            return asyncio.run(a.save_net_positions(SimpleNamespace(form=form)))
    def test_positions_migrate_legacy_amount_and_keep_other_fields(self):
        self.seed()
        a = self.app
        year, month = 2026, 1
        profile = a.net_config(1,year,month)
        before = dict(a.net_calculate(1,year,month,profile))
        data = [('Bisherige Bruttokorrektur','12,34','regular','regular','legacy'),
                ('','','regular','regular','no')]
        self.assertEqual(self.submit_positions(year,month,data).status_code,303)
        after = dict(a.net_calculate(1,year,month,profile))
        for key in ('Bruttokorrektur','Brutto vor Pensionskasse','Steuerbrutto','KuG-Istentgelt',
                    'SKA-Abzug','Lohnsteuer gesamt','Rentenversicherung','Voraussichtliche Auszahlung'):
            self.assertEqual(before[key],after[key],key)
        cor = a.net_correction(1,year,month)
        self.assertEqual((cor['gross'],cor['advance'],cor['positions'][0]['cents']),('12.34','50',1234))
        self.assertNotIn('positions',a.net_correction(2,year,month))
        conflict=self.submit_positions(year,month,data,revision='stale')
        self.assertEqual(conflict.status_code,409)
        self.assertIn(b'value="12,34"',conflict.body)
        self.assertNotIn(b'Positionen speichern',conflict.body)
        self.assertEqual(self.submit_positions(year,month,data,csrf='wrong').status_code,403)
        self.assertEqual(self.submit_positions(year,month,data,removed=(0,)).status_code,303)
        self.assertEqual(a.net_correction(1,year,month)['positions'],[])
        self.assertEqual(dict(a.net_calculate(1,year,month,profile))['Bruttokorrektur'],0)
    def test_positions_independently_affect_tax_sv_and_soka(self):
        self.seed()
        a = self.app
        year, month = 2026, 4
        profile = a.net_config(1,year,month)
        with patch.object(a,'pap2026',wraps=a.pap2026) as prior_tax:
            before = dict(a.net_calculate(1,year,month,profile))
        ordinary = a.soka_ledger(1,year)[month-1]['ordinary']
        data = [('Zulage <Test>','100,00','regular','none','yes')]
        self.assertEqual(self.submit_positions(year,month,data).status_code,303)
        data.append(('Prämie','200','once','once','no'))
        self.assertEqual(self.submit_positions(year,month,data).status_code,303)
        data.append(('Abzug','-30,00','once','once','yes'))
        self.assertEqual(self.submit_positions(year,month,data).status_code,303)
        with patch.object(a,'pap2026',wraps=a.pap2026) as tax:
            after = dict(a.net_calculate(1,year,month,profile))
        self.assertEqual(tax.call_args.kwargs['SONSTB']-prior_tax.call_args.kwargs['SONSTB'],17000)
        self.assertEqual(after['Brutto vor Pensionskasse']-before['Brutto vor Pensionskasse'],27000)
        self.assertEqual(after['Steuerbrutto']-before['Steuerbrutto'],27000)
        self.assertEqual(after['KuG-Istentgelt'],before['KuG-Istentgelt'])
        self.assertEqual(after['Davon einmalig SV-pflichtig'],17000)
        self.assertEqual(after['Rentenversicherung']-before['Rentenversicherung'],1581)
        rate = Fraction(a.vacation_pay_config(1,year)[1])/100
        self.assertEqual(a.soka_ledger(1,year)[month-1]['ordinary']-ordinary,7000*rate)
        with a.db() as c:
            c.execute('INSERT INTO soka_month VALUES(?,?,?,?,?)',(1,year,month,200000,None))
        self.assertEqual(a.soka_ledger(1,year)[month-1]['ordinary'],200000*rate)
        page=a.net_page({'user_id':1,'csrf':'test-csrf'},year,month).body.decode()
        self.assertIn('Zulage &lt;Test&gt;',page)
    def test_positions_reject_invalid_values_and_warn_for_unresolved_refunds(self):
        self.seed()
        a = self.app
        year, month = 2026, 4
        error=self.submit_positions(year,month,[('Test <Entwurf>','1,001','regular','regular','no')])
        self.assertEqual(error.status_code,400)
        self.assertIn(b'Test &lt;Entwurf&gt;',error.body)
        self.assertIn(b'value="1,001"',error.body)
        self.assertIn(b'id="positions-error"',error.body)
        self.assertEqual(self.submit_positions(year,month,[('Test','1','regular','regular','legacy')]).status_code,400)
        self.assertNotIn('positions',a.net_correction(1,year,month))
        data=[('Rückforderung','-10000','once','once','no')]
        self.assertEqual(self.submit_positions(year,month,data).status_code,303)
        with self.assertRaisesRegex(ValueError,'ursprünglichen Abrechnungsmonat'):
            a.net_calculate(1,year,month,a.net_config(1,year,month))
        self.assertEqual(a.net_correction(1,year,month)['positions'][0]['cents'],-1000000)
        self.assertEqual(self.submit_positions(year,2,[('Hohe Einmalzahlung','120000','once','once','no')]).status_code,303)
        with self.assertRaisesRegex(ValueError,'Zuordnung zum Vorjahr'):
            a.net_calculate(1,year,2,a.net_config(1,year,2))
        with self.assertRaisesRegex(ValueError,'Februar: Die Einmalzahlung'):
            a.net_calculate(1,year,3,a.net_config(1,year,3))
    def test_employer_vl_is_remitted_to_pension_and_counted_in_payroll_bases(self):
        self.seed()
        a = self.app
        year, month = 2026, 1
        profile = a.net_config(1, year, month)
        rows = list(a.annual_rows(1, year))
        before = dict(a.net_calculate(1, year, month, profile, rows))
        with patch.object(a, 'pap2026', wraps=a.pap2026) as tax:
            after = dict(a.net_calculate(1, year, month, {**profile, 'vl_enabled': '1', 'vl': '40.00'}, rows))
            self.assertEqual(tax.call_args.kwargs['RE4'] + tax.call_args.kwargs['SONSTB'],
                             after['Steuerbrutto'])
        self.assertEqual(after['Arbeitgeber-VL zur Pensionskasse'], 4000)
        self.assertEqual(after['Pensionskasse gesamt'], 19000)
        self.assertEqual(after['Steuerbrutto'] - before['Steuerbrutto'], 4000)
        self.assertEqual(after['KuG-Istentgelt'] - before['KuG-Istentgelt'], 4000)
        self.assertEqual(after['KuG-Sollentgelt'] - before['KuG-Sollentgelt'], 4000)
        deductions = ('Lohnsteuer gesamt', 'Solidaritätszuschlag', 'Kirchensteuer',
                      'Krankenversicherung / private KV+PV', 'Pflegeversicherung',
                      'Rentenversicherung', 'Arbeitslosenversicherung')
        self.assertEqual(after['Voraussichtlicher Nettolohn'] - before['Voraussichtlicher Nettolohn'],
                         -sum(after[key] - before[key] for key in deductions))
    def test_employer_vl_respects_effective_month_and_full_sickness(self):
        self.seed()
        a = self.app
        year = 2026
        with a.db() as c:
            c.execute('INSERT INTO net_effective VALUES(?,?,?)',
                      (1, year*12+2, json.dumps({'vl_enabled': '1', 'vl': '31.25'})))
            c.executemany('INSERT INTO work_days VALUES(?,?,?,?,?,?)',
                          [(1, f'2026-02-{day:02}', 0, 'K', 0, 'Unbezahlt')
                           for day in range(1, 29)])
        self.assertEqual(a.net_config(1, year, 1)['vl_enabled'], '0')
        profile = a.net_config(1, year, 2)
        self.assertEqual(profile['vl'], '31.25')
        rows = list(a.annual_rows(1, year))
        self.assertGreater(sum(v['unpaid'] for d, v in rows if d.month == 2), 0)
        self.assertEqual(sum(v['paid'] for d, v in rows if d.month == 2), 0)
        result = dict(a.net_calculate(1, year, 2, profile, rows))
        self.assertEqual(result['Arbeitgeber-VL zur Pensionskasse'], 0)
        self.assertEqual(result['Pensionskasse gesamt'], 0)
    def test_employer_vl_in_soka_estimate_and_manual_gross_precedence(self):
        self.seed()
        a = self.app
        year = 2026
        before = a.soka_ledger(1, year)[0]['ordinary']
        with a.db() as c:
            c.execute('INSERT INTO net_effective VALUES(?,?,?)',
                      (1, year*12+1, json.dumps({'vl_enabled': '1', 'vl': '40.00'})))
        after = a.soka_ledger(1, year)[0]['ordinary']
        rate = Fraction(a.vacation_pay_config(1, year)[1]) / 100
        self.assertEqual(after - before, 4000 * rate)
        with a.db() as c:
            c.execute('INSERT INTO soka_month VALUES(?,?,?,?,?)', (1, year, 1, 200000, None))
        self.assertEqual(a.soka_ledger(1, year)[0]['ordinary'], 200000 * rate)
    def test_advance_boundaries_and_manual_override(self):
        a=self.app; q={'advance':D('1000')}
        self.assertEqual([a.net_advance(q,{'advance':''},v) for v in (-1,0,99999,100000,100001,200000)],[0,0,0,100000,100000,100000])
        self.assertEqual(a.net_advance(q,{'advance':'75.25'},0),7525)
    def test_kug_boundaries_and_manual_values(self):
        a=self.app; table={'1':[[0,100,200,300,400,500],[0,110,210,310,410,510]]}
        self.assertEqual([a.kug_index(table,v,1) for v in (0,999,1000,2999,3000,99999)],[0,0,1,1,2,2]); self.assertEqual(a.kug_lookup(table,3000,4,1),110)
        self.seed(); cfg=a.config(1,2026); rule=a.rules(1,2026); wc=a.winter_config(1,2026); rows=list(a.annual_rows(1,2026)); x=a.net_month_inputs(1,2026,1,rows,cfg,wc,rule)
        q={k:D(v) for k,v in a.net_config(1,2026,1).items()}; self.assertEqual(a.kug_estimate(1,2026,1,x,q,100000)[:2],(8500,'manuell'))
    def test_wrappers_use_current_dependencies(self):
        a=self.app
        with patch.object(a,'cents_round',return_value=12345): self.assertEqual(a.net_advance({'advance':D('1000')},{'advance':''},200000),12345)
        with patch.object(a,'kug_index',return_value=1): self.assertEqual(a.kug_lookup({'1':[[0,42,0,0,0,0]]},0,1,1),42)
        with patch.object(a,'money',return_value='Test'): self.assertEqual(a.net_display(5),'Test')
    def test_monthly_payroll_and_diagnostics_comparison(self):
        self.seed(); a=self.app; rows=list(a.annual_rows(1,2026)); results=[]
        for month in range(1,13):
            with self.subTest(month=month):
                n=a.net_config(1,2026,month); details={}; out=a.net_calculate(1,2026,month,n,rows,details)
                self.assertEqual(set(details),{'tax','months','kug'}); self.assertIn('Voraussichtliche Auszahlung',dict(out))
                if self.old:
                    old_details={}; old_out=self.old.net_calculate(1,2026,month,n,list(self.old.annual_rows(1,2026)),old_details)
                    self.assertEqual((out,details),(old_out,old_details))
                results.append((out,details))
        jan=dict(results[0][0]); self.assertEqual(jan['Abschlag'],-5000); self.assertEqual(jan['Saison-KuG (manuell)'],8500); self.assertEqual(jan['Nachträgliche Auszahlungsdifferenzen'],-123)
        # Snapshot of the existing calculation, not an independent legal validation.
        self.assertEqual(hashlib.sha256(json.dumps(results,ensure_ascii=False,sort_keys=True).encode()).hexdigest(), 'fc6ed20bf59e3cc54152b75b92c0a52b39f9efad836a55e61bdeca576e8df23e')
        with self.assertRaises(ValueError): a.net_calculate(1,2028,1,a.net_config(1,2028,1),rows)

def main():
    p=argparse.ArgumentParser(); p.add_argument('--app',default='/opt/stunden-manager/app/main.py'); p.add_argument('--old'); args=p.parse_args(); app=Path(args.app).resolve()
    with tempfile.TemporaryDirectory() as td:
        m=load_app(app,'sm_payroll_test_app',Path(td)/'bootstrap.sqlite3')
        PayrollTests.app=m; PayrollTests.app_path=app; PayrollTests.old=load_app(Path(args.old).resolve(),'sm_payroll_old_app',Path(td)/'old-bootstrap.sqlite3') if args.old else None
        return 0 if unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.loadTestsFromTestCase(PayrollTests)).wasSuccessful() else 1
if __name__=='__main__': raise SystemExit(main())
