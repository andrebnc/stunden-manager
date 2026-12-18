#!/usr/bin/env python3
import argparse, asyncio, importlib.util, json, os, sys, tempfile, unittest
from pathlib import Path
from unittest.mock import patch

class HoursTests(unittest.TestCase):
    def setUp(self):
        td=tempfile.TemporaryDirectory();self.addCleanup(td.cleanup)
        self.app.DB=Path(td.name)/'test.sqlite3';self.app.init();self.s={'user_id':1,'csrf':'test-csrf'}
        with self.app.db() as c:
            c.execute('INSERT INTO overtime_config VALUES(?,?,?)',(1,2026,3000))
            c.execute('INSERT INTO work_days VALUES(?,?,?,?,?,?)',(1,'2026-01-05',480,'',150,''))
    def test_examples_and_all_minutes_round_trip(self):
        a=self.app;p=a._sm_ot.parse_block_hours
        for text,minutes in [('1,25',75),('1.25',75),('0,5',30),('2',120),('0,0167',1),('1,3333',80),('24',1440),(',5',30)]:
            self.assertEqual(p(text),minutes)
        for n in range(1,1441):self.assertEqual(p(a.fmt(n)),n)
    def test_invalid_hours(self):
        for value in ('','0','-1','24,0001','25','NaN','1e0','1:15','1,33333','1,33','1,2.3','0,0001'):
            with self.subTest(value=value),self.assertRaises(ValueError):self.app._sm_ot.parse_block_hours(value)
    def test_decimal_form_save_and_invalid_inputs_preserve_options(self):
        a=self.app;f={'csrf':'test-csrf','day':'2026-01-05','minutes':'150','block_count':'2','hours_0':'1,25','hours_1':'1.25','premium_0':'25','night_1':'20','net_0':'1','soka_1':'1'}
        class R:
            def __init__(self,f):self.f=f
            async def form(self):return self.f
        with patch.object(a,'session',return_value=self.s):
            def post(fields):return asyncio.run(a.save_overtime_options(R(fields))).status_code
            self.assertEqual(post(f),303)
            with a.db() as c:original=c.execute('SELECT payload FROM overtime_options').fetchone()[0]
            blocks=json.loads(original)['blocks'];self.assertEqual([b[0] for b in blocks],[75,75]);self.assertEqual(blocks[0][3],2500);self.assertEqual(blocks[1][4],2000)
            self.assertEqual(a._sm_ot.breakdown(150,3000,(150,original)),a._sm_ot.breakdown(150,3000,(150,json.dumps({'v':2,'blocks':blocks}))))
            for bad in ({**f,'hours_0':'1,5'},{**f,'hours_1':'0'},{**f,'duration_0':'75'},{**f,'hours_1':'1,33'}):self.assertEqual(post(bad),400)
            with a.db() as c:self.assertEqual(c.execute('SELECT payload FROM overtime_options').fetchone()[0],original)
        page=a.entry_page(self.s,2026,1).body
        self.assertIn(b'name="hours_0" value="1,25"',page);self.assertIn(b'name="hours_1" value="1,25"',page);self.assertIn(b'inputmode="decimal"',page);self.assertNotIn(b'name="duration_0"',page)
    def test_existing_blocks_and_cached_minute_form(self):
        a=self.app;payload=json.dumps({'v':2,'blocks':[[1,True,False,2500,0,0,0,0,0,0],[149,False,True,0,2000,0,0,25,0,3000]]})
        with a.db() as c:c.execute('INSERT INTO overtime_options VALUES(?,?,?,?)',(1,'2026-01-05',150,payload))
        before=a._sm_ot.breakdown(150,3000,(150,payload));page=a.entry_page(self.s,2026,1).body
        self.assertIn(b'name="hours_0" value="0,0167"',page);self.assertIn(b'name="hours_1" value="2,4833"',page)
        f={'block_count':'2','duration_0':'1','duration_1':'149','soka_0':'1','net_1':'1','premium_0':'25','night_1':'20','night_cap_1':'25','tax_base_1':'30'}
        new=a._sm_ot.parse_blocks(150,f);self.assertEqual(new,json.loads(payload)['blocks']);self.assertEqual(before,a._sm_ot.breakdown(150,3000,(150,json.dumps({'v':2,'blocks':new}))))
        with a.db() as c:self.assertEqual(c.execute('SELECT payload FROM overtime_options').fetchone()[0],payload)
    def test_split_and_merge_values(self):
        a=self.app
        for n in range(2,1441):
            left=(n+1)//2;right=n//2
            self.assertEqual(a._sm_ot.parse_block_hours(a.fmt(left))+a._sm_ot.parse_block_hours(a.fmt(right)),n)
        self.assertIn(b'toMinutes',a.overtime_ui().body);self.assertIn(b'toHours',a.overtime_ui().body)

def main():
    p=argparse.ArgumentParser();p.add_argument('--app',default='/opt/stunden-manager/app/main.py');a=p.parse_args();app=Path(a.app).resolve()
    with tempfile.TemporaryDirectory() as td:
        os.environ['SM_DB']=str(Path(td)/'bootstrap.sqlite3');spec=importlib.util.spec_from_file_location('hours_test_app',app);m=importlib.util.module_from_spec(spec);sys.modules[spec.name]=m;spec.loader.exec_module(m);HoursTests.app=m
        return 0 if unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.loadTestsFromTestCase(HoursTests)).wasSuccessful() else 1
if __name__=='__main__':raise SystemExit(main())
