#!/usr/bin/env python3
"""Pure helper equivalence checks, using synthetic inputs only."""
import argparse, ast, importlib.util, os, re, subprocess, sys, tempfile, unittest
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP, localcontext
from fractions import Fraction
from pathlib import Path

EXPECTED = {'fmt': "def fmt(minutes):\n    return format(Decimal(minutes)/60,'.4f').rstrip('0').rstrip('.').replace('.',',') or '0'", 'parse_hours': "def parse_hours(value):\n    try:\n        n=Decimal(value.strip().replace(',','.'))\n        if not n.is_finite() or not 0<=n<=24: raise ValueError()\n        m=n*60\n        if abs(m-m.to_integral_value())>Decimal('0.01'): raise ValueError()\n        return int(m.to_integral_value())\n    except (InvalidOperation,ValueError): raise ValueError('Stunden zwischen 0 und 24 in ganzen Minuten eingeben (z. B. 7,5).')", 'money': "def money(cents):\n    return f'{Decimal(cents)/100:,.2f}'.replace(',','_').replace('.',',').replace('_','.')+' €'", 'hour_amount': 'def hour_amount(minutes,rate):\n    return round(Decimal(minutes)*rate/60)', 'carry_storage': "def carry_storage(value):\n    value=Fraction(value)\n    # SQLite INTEGER affinity preserves nonnumeric fraction strings losslessly.\n    return f'{value.numerator}/{value.denominator}'", 'carry_input': "def carry_input(value):\n    value=Fraction(value)\n    return f'{Decimal(value.numerator)/Decimal(value.denominator):.12f}'.rstrip('0').rstrip('.') or '0'", 'parse_carry': "def parse_carry(raw,previous):\n    raw=raw.strip().replace(',','.')\n    if raw==carry_input(previous): return previous\n    if not re.fullmatch(r'[0-9]{1,6}(?:\\.[0-9]{1,12})?',raw): raise ValueError('Ungültiger Übertrag')\n    value=Fraction(raw)\n    if not 0<=value<=366: raise ValueError('Ungültiger Übertrag')\n    return value", 'decdays': "def decdays(n):\n    n=Fraction(n)\n    return f'{Decimal(n.numerator)/Decimal(n.denominator):.2f}'.replace('.',',')", 'whole': 'def whole(n): return str(Fraction(n).__floor__())', 'cents_round': 'def cents_round(x): return int(Decimal(x).quantize(Decimal(1),rounding=ROUND_HALF_UP))'}

class HelperTests(unittest.TestCase):
    def compare(self,name,inputs):
        def outcome(fn,args):
            try:
                value=fn(*args)
                return ('ok',type(value),value)
            except Exception as e:
                return ('error',type(e),str(e))
        for args in inputs:
            with self.subTest(name=name,args=args):
                self.assertEqual(outcome(self.old[name],args),outcome(getattr(self.helpers,name),args))
    def test_function_bodies_unchanged(self):
        source=self.helper_path.read_text(); tree=ast.parse(source)
        functions={n.name:ast.get_source_segment(source,n) for n in tree.body if isinstance(n,ast.FunctionDef)}
        self.assertEqual(functions,EXPECTED)
        self.assertTrue(all(isinstance(n,(ast.Import,ast.ImportFrom,ast.Expr,ast.FunctionDef)) for n in tree.body))
    def test_hours_all_minutes_and_invalid_inputs(self):
        self.compare('fmt',[(n,) for n in range(1441)])
        self.compare('parse_hours',[(self.old['fmt'](n),) for n in range(1441)]+[(s,) for s in ('',' ','-1','24,01','24','1,01','NaN','Infinity','abc','7.5','7,50',' 8,25 ')])
    def test_money_hour_amount_and_rounding(self):
        amounts=[-1234567,-101,-1,0,1,99,100,1234567,Decimal('3.5'),Decimal('-3.5')]
        self.compare('money',[(n,) for n in amounts])
        self.compare('hour_amount',[(m,r) for m in (-60,0,1,15,30,59,60,450,1440) for r in (0,1,2500,2600)])
        self.compare('cents_round',[(Decimal(str(n)),) for n in ('-2.5','-1.5','-0.5','0','0.49','0.5','1.5','2.5','1000.005')])
        with localcontext() as c:
            c.prec=12
            self.compare('hour_amount',[(450,2600),(59,2500)])
    def test_fraction_storage_and_display(self):
        vals=[Fraction(n,d) for n in (-1,0,1,7,16,366) for d in (1,3,7,12)]
        for name in ('carry_storage','carry_input','decdays','whole'):
            self.compare(name,[(v,) for v in vals])
        self.compare('parse_carry',[(raw,p) for p in (Fraction(1,3),Fraction(16)) for raw in ('','-1','0','366','367','0,333333333333','0.333333333333','16','1.1234567890123','abc')])
        p=Fraction(1,3); self.assertIs(self.helpers.parse_carry(self.helpers.carry_input(p),p),p)
    def test_app_reexports_helpers_and_standalone_import(self):
        with tempfile.TemporaryDirectory() as td:
            db=Path(td)/'must_not_exist.sqlite3'; env=dict(os.environ,SM_DB=str(db),PYTHONDONTWRITEBYTECODE='1')
            code='import sys; sys.path.insert(0,sys.argv[1]); import sm_helpers; assert sm_helpers.fmt(450)=="7,5"; from pathlib import Path; import os; assert not Path(os.environ["SM_DB"]).exists()'
            subprocess.run([sys.executable,'-c',code,str(self.helper_path.parent)],cwd=td,env=env,check=True)
            # New app must import in a separate process, even from a different cwd.
            code='import importlib.util,sys; p=sys.argv[1]; s=importlib.util.spec_from_file_location("sm_test_app",p); m=importlib.util.module_from_spec(s); sys.modules[s.name]=m; s.loader.exec_module(m); import sm_helpers as h; assert all(getattr(m,n) is getattr(h,n) for n in '+repr(tuple(EXPECTED))+')'
            subprocess.run([sys.executable,'-c',code,str(self.app_path)],cwd=td,env=env,check=True)

def main():
    p=argparse.ArgumentParser(); p.add_argument('--app',default='/opt/stunden-manager/app/main.py'); a=p.parse_args()
    app=Path(a.app).resolve(); helper=app.parent/'sm_helpers.py'
    ns=dict(Decimal=Decimal,InvalidOperation=InvalidOperation,ROUND_HALF_UP=ROUND_HALF_UP,Fraction=Fraction,re=re)
    exec('\n\n'.join(EXPECTED.values()),ns)
    spec=importlib.util.spec_from_file_location('sm_helpers_test',helper); m=importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
    HelperTests.old=ns; HelperTests.helpers=m; HelperTests.helper_path=helper; HelperTests.app_path=app
    return 0 if unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.loadTestsFromTestCase(HelperTests)).wasSuccessful() else 1
if __name__=='__main__': raise SystemExit(main())
