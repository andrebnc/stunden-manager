#!/usr/bin/env python3
"""Isolated regression tests for Stunden-Manager 1.1.17.

Uses only a temporary SQLite database. It never opens the production DB unless
an explicit --app path is supplied (the app source itself is read-only).
Run with the same virtualenv/interpreter as the Stunden-Manager.
"""
from __future__ import annotations

import argparse
import importlib.util
import os
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from datetime import date, timedelta
from decimal import Decimal
from fractions import Fraction
from pathlib import Path
from unittest.mock import patch


def load_app(app_path: Path):
    # main.py currently runs its AU startup migration during import. Prepare
    # only the table that migration expects, in a disposable database.
    bootstrap = tempfile.TemporaryDirectory(prefix="stunden-manager-tests-bootstrap-")
    db_path = Path(bootstrap.name) / "bootstrap.sqlite3"
    with sqlite3.connect(db_path) as con:
        con.execute(
            "CREATE TABLE au_periods("
            "id INTEGER PRIMARY KEY,user_id INTEGER,group_id INTEGER,"
            "start TEXT,end TEXT)"
        )
    os.environ["SM_DB"] = str(db_path)
    os.environ["SM_LOCAL_HOSTS"] = ""
    os.environ["SM_TRUSTED_CF_PROXY_IPS"] = "198.51.100.22"
    spec = importlib.util.spec_from_file_location("stunden_manager_test_app", app_path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"Kann Programmdatei nicht laden: {app_path}")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module, bootstrap


class StundenManagerTests(unittest.TestCase):
    app = None
    app_path: Path | None = None

    def test_school_fetch_checks_redirects_before_following(self):
        from email.message import Message
        from io import BytesIO
        from unittest.mock import Mock

        a = self.app
        for target in ('https://kmk.org/ferien.ics', 'https://example.invalid/ferien.ics',
                       'http://www.kmk.org/ferien.ics', 'https://www.kmk.org:444/ferien.ics'):
            with self.subTest(target=target):
                requested=[]
                def build(handler):
                    def open_request(request, timeout):
                        requested.append(request.full_url)
                        follow=handler.redirect_request(request,None,302,'Found',Message(),target)
                        requested.append(follow.full_url)
                        response=BytesIO(b'BEGIN:VCALENDAR\nEND:VCALENDAR')
                        response.geturl=lambda: follow.full_url
                        return response
                    return Mock(open=open_request)
                with patch('urllib.request.build_opener',side_effect=build):
                    if target=='https://kmk.org/ferien.ics':
                        self.assertIn('BEGIN:VCALENDAR',a.fetch_school(a.KMK_URL))
                        self.assertEqual(requested,[a.KMK_URL,target])
                    else:
                        with self.assertRaisesRegex(ValueError,'Ferienquelle'):
                            a.fetch_school(a.KMK_URL)
                        self.assertEqual(requested,[a.KMK_URL])

    def test_school_fetch_rejects_unapproved_initial_url_before_opening(self):
        with patch('urllib.request.build_opener') as opener:
            with self.assertRaisesRegex(ValueError,'Ferienquelle'):
                self.app.fetch_school('http://www.kmk.org/ferien.ics')
            opener.assert_not_called()

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="stunden-manager-test-")
        self.db_path = Path(self.temp.name) / "test.sqlite3"
        self.app.DB = self.db_path
        # init() creates the complete schema and runs the safe AU backfill.
        self.app.init()
        self.uid = 731

    def tearDown(self):
        self.temp.cleanup()

    def execute(self, sql, params=()):
        with self.app.db() as con:
            return con.execute(sql, params)

    # Input / timekeeping -------------------------------------------------
    def test_hours_parser_and_formatter(self):
        self.assertEqual(self.app.parse_hours("7,5"), 450)
        self.assertEqual(self.app.parse_hours("7.5"), 450)
        self.assertEqual(self.app.parse_hours("24"), 1440)
        self.assertEqual(self.app.fmt(510), "8,5")
        self.assertEqual(self.app.fmt(450), "7,5")
        for invalid in ("-1", "24,01", "1,01", "NaN", "", "abc"):
            with self.subTest(invalid=invalid):
                with self.assertRaises(ValueError):
                    self.app.parse_hours(invalid)

    def test_nrw_public_holidays_2027(self):
        holidays = self.app.nrw_holidays(2027)
        self.assertEqual(holidays[date(2027, 5, 6)], "Christi Himmelfahrt")
        self.assertEqual(holidays[date(2027, 5, 17)], "Pfingstmontag")
        self.assertEqual(holidays[date(2027, 5, 27)], "Fronleichnam")
        self.assertEqual(holidays[date(2027, 3, 26)], "Karfreitag")
        # Rosenmontag is a company rule, not a statutory NRW public holiday.
        self.assertNotIn(date(2027, 2, 8), holidays)

    def test_default_working_hours_by_season_and_weekday(self):
        holidays = self.app.nrw_holidays(2026)
        self.assertEqual(self.app.default_day(date(2026, 4, 1), holidays)["minutes"], 510)
        self.assertEqual(self.app.default_day(date(2026, 4, 10), holidays)["minutes"], 420)
        self.assertEqual(self.app.default_day(date(2026, 1, 7), holidays)["minutes"], 480)
        saturday = self.app.default_day(date(2026, 4, 4), holidays)
        self.assertEqual((saturday["minutes"], saturday["code"]), (0, "X"))
        holiday = self.app.default_day(date(2026, 5, 1), holidays)
        self.assertEqual((holiday["minutes"], holiday["code"]), (0, "F"))

    def test_sick_pay_boundary_and_manual_override(self):
        d = date(2026, 4, 1)  # 8.5 scheduled hours under current rules
        sick = {"code": "K", "minutes": 0, "extra": 0, "lfz": ""}
        paid = self.app.calculate_day(d, sick, "", 42, 120)
        unpaid = self.app.calculate_day(d, sick, "", 43, 120)
        self.assertEqual(paid["sick"], 510)
        self.assertEqual(paid["unpaid"], 0)
        self.assertEqual(unpaid["sick"], 0)
        self.assertEqual(unpaid["unpaid"], 510)
        forced_paid = self.app.calculate_day(
            d, {**sick, "lfz": "Bezahlt"}, "", 60, 120
        )
        forced_unpaid = self.app.calculate_day(
            d, {**sick, "lfz": "Unbezahlt"}, "", 1, 120
        )
        self.assertEqual(forced_paid["sick"], 510)
        self.assertEqual(forced_unpaid["unpaid"], 510)

    def test_doctor_schlechtwetter_and_child_sickness(self):
        d = date(2026, 4, 1)
        doctor = self.app.calculate_day(
            d, {"code": "A", "minutes": 300, "extra": 0, "lfz": ""}, "", 0, 120
        )
        self.assertEqual((doctor["work"], doctor["doctor"], doctor["paid"]), (300, 120, 420))
        bad_weather = self.app.calculate_day(
            d, {"code": "SW", "minutes": 300, "extra": 0, "lfz": ""}, "", 0, 120
        )
        self.assertEqual((bad_weather["work"], bad_weather["sw"]), (300, 210))
        child = self.app.calculate_day(
            d, {"code": "KK", "minutes": 0, "extra": 60, "lfz": ""}, "", 0, 120
        )
        self.assertEqual((child["child"], child["paid"], child["extra"]), (1, 0, 0))

    def test_vacation_day_is_unpaid_when_not_covered(self):
        result = self.app.calculate_day(
            date(2026, 4, 1), {"code": "U", "minutes": 0, "extra": 0, "lfz": ""}, "", 0, 120,
            vacation_paid=False,
        )
        self.assertEqual(result["vac"], 0)
        self.assertEqual(result["vac_unpaid"], 1)
        self.assertEqual(result["paid"], 0)

    def test_winter_minutes_period(self):
        f = self.app.winter_minutes
        self.assertEqual(f(date(2026, 1, 10), 480, 15), 480)
        self.assertEqual(f(date(2026, 3, 1), 480, 15), 0)
        self.assertEqual(f(date(2026, 12, 14), 480, 15), 0)
        self.assertEqual(f(date(2026, 12, 15), 480, 15), 480)

    # AU / absence --------------------------------------------------------
    def test_au_metrics_merge_overlapping_periods_without_double_counting(self):
        periods = [
            (date(2026, 1, 1), date(2026, 1, 20)),
            (date(2026, 1, 10), date(2026, 1, 30)),
        ]
        result = self.app.au_metrics(periods, date(2026, 1, 1), date(2026, 1, 30))
        self.assertEqual(result["merged"], [(date(2026, 1, 1), date(2026, 1, 30))])
        self.assertEqual(result["used"], 30)
        self.assertEqual(result["remaining"], 516)
        self.assertEqual(result["lfz"], 12)

    def test_au_metrics_lfz_resets_after_six_month_gap(self):
        periods = [
            (date(2026, 1, 1), date(2026, 2, 11)),  # 42 calendar days
            (date(2026, 8, 12), date(2026, 8, 20)),  # six months after the next day
        ]
        result = self.app.au_metrics(periods, date(2026, 1, 1), date(2026, 8, 20))
        self.assertEqual(result["lfz"], 33)

    def test_icd_normalization_and_union(self):
        self.assertEqual(self.app.au_icd_parts("a12.3, A12.3; b45.6\nB45.6"), ["A12.3", "B45.6"])
        self.assertEqual(self.app.au_icd_key("A12.3 G L"), "A123")
        self.assertEqual(self.app.au_icd_key("A123"), "A123")
        self.assertEqual(self.app.au_icd_union("A12.3", "A12.3, B45.6"), "A12.3, B45.6")

    def test_au_release_restores_exact_original_workday(self):
        day = date(2026, 4, 1)
        with self.app.db() as con:
            con.execute(
                "INSERT INTO work_days VALUES(?,?,?,?,?,?)",
                (self.uid, day.isoformat(), 360, "A", 45, "Bezahlt"),
            )
            cur = con.execute(
                "INSERT INTO au_groups(user_id,label,icd,block,rate,remind) VALUES(?,?,?,?,?,?)",
                (self.uid, "Testgruppe A", "A12.3", "", None, 0),
            )
            gid = cur.lastrowid
            cur = con.execute(
                "INSERT INTO au_periods(user_id,group_id,start,end) VALUES(?,?,?,?)",
                (self.uid, gid, day.isoformat(), day.isoformat()),
            )
            pid = cur.lastrowid
            self.app.au_sync_range(con, self.uid, gid, pid, day, day)
            self.app.au_release_period(con, self.uid, gid, pid)
            restored = con.execute(
                "SELECT minutes,code,extra,lfz FROM work_days WHERE user_id=? AND day=?",
                (self.uid, day.isoformat()),
            ).fetchone()
        self.assertEqual(tuple(restored), (360, "A", 45, "Bezahlt"))

    # Vacation / SOKA -----------------------------------------------------
    def test_vacation_accrual_becomes_available_in_following_month(self):
        cfg = {"carry": Fraction(12), "allowance": 35, "snapshots": {}, "prior_statement": False}
        ledger = self.app.vacation_ledger(cfg, set())
        # Balances are stored in twelfths of a day: 35 means 35/12 days monthly.
        self.assertEqual(ledger[0]["opening"], Fraction(12 * 12))
        self.assertEqual(ledger[0]["next_balance"], Fraction(12 * 12) + Fraction(3600,103))
        self.assertEqual(ledger[1]["opening"], Fraction(12 * 12) + Fraction(3600,103))
        self.assertEqual(ledger[1]["gain"], Fraction(3600,103))

    def test_vacation_deficit_is_monthly_and_does_not_consume_future_accrual(self):
        cfg = {"carry": Fraction(1), "allowance": 35, "snapshots": {}, "prior_statement": False}
        days = {date(2026, 1, 5), date(2026, 1, 6)}
        ledger = self.app.vacation_ledger(cfg, days)
        self.assertEqual(len(ledger[0]["paid"]), 1)
        self.assertEqual(len(ledger[0]["unpaid"]), 1)
        self.assertEqual(ledger[0]["rest"], Fraction(0))
        self.assertEqual(ledger[0]["company"], Fraction(-12))
        self.assertEqual(ledger[1]["opening"], Fraction(3600,103))

    def test_month_end_statement_overrides_next_month_opening_balance(self):
        cfg = {
            "carry": Fraction(12), "allowance": 35,
            "snapshots": {date(2026, 1, 31): (Fraction(10), 123456)},
            "prior_statement": False,
        }
        ledger = self.app.vacation_ledger(cfg, set())
        self.assertEqual(ledger[0]["next_balance"], Fraction(120))
        self.assertEqual(ledger[1]["opening"], Fraction(120))

    def test_soka_gains_ordinary_sickness_and_seasonal_components(self):
        group = [{"paid": 480, "vac": 0, "unpaid": 480, "sw": 480}]
        ordinary, sickness, seasonal_jan = self.app.soka_gains(
            group, rate=3000, tariff=1500, pct=Fraction(114, 10),
            minimum=Fraction(146, 10), amount=0, month=1,
        )
        self.assertEqual(ordinary, Fraction(2736))
        self.assertEqual(sickness, Fraction(1752))
        self.assertEqual(seasonal_jan, Fraction(1752))
        _, _, seasonal_apr = self.app.soka_gains(
            group, rate=3000, tariff=1500, pct=Fraction(114, 10),
            minimum=Fraction(146, 10), amount=0, month=4,
        )
        self.assertEqual(seasonal_apr, Fraction(0))

    def test_vacation_bucket_consumption_is_proportional(self):
        buckets = [
            [2025, Fraction(2), Fraction(20000)],
            [2026, Fraction(1), Fraction(12000)],
        ]
        total = self.app.consume_vacation(buckets, Fraction(5, 2))
        self.assertEqual(total, Fraction(26000))
        self.assertEqual(buckets[0][1], Fraction(0))
        self.assertEqual(buckets[1][1], Fraction(1, 2))
        self.assertEqual(buckets[1][2], Fraction(6000))

    # Net / tax -----------------------------------------------------------
    def test_1000_euro_advance_threshold(self):
        q = {"advance": Decimal("1000")}
        cor = {"advance": ""}
        self.assertEqual(self.app.net_advance(q, cor, 99999), 0)
        self.assertEqual(self.app.net_advance(q, cor, 100000), 100000)
        self.assertEqual(self.app.net_advance(q, cor, 110000), 100000)
        self.assertEqual(self.app.net_advance(q, {"advance": "400"}, 10000), 40000)

    def test_pap_2026_characterization_snapshot(self):
        # Regression snapshot only. This locks current output; it does NOT
        # independently prove legal correctness against the official PAP.
        result = self.app.pap2026(
            LZZ=2, RE4=300000, JRE4=3600000, STKL=1,
            KRV=1, ALV=1, KVZ=2.9, PVZ=1, R=1,
        )
        self.assertEqual(result, {
            "BK": 37091, "BKS": 0, "LSTLZZ": 37091,
            "SOLZLZZ": 0, "SOLZS": 0, "STS": 0,
        })

    # AU regression cases: illness-group LFZ and manual overrides.
    def test_same_illness_after_short_work_return_does_not_restart_lfz(self):
        first_start = date(2026, 1, 1)
        first_end = date(2026, 2, 11)  # 42 calendar days
        second_start = date(2026, 2, 13)  # only one intervening workday
        second_end = date(2026, 2, 20)
        with self.app.db() as con:
            gid = con.execute(
                "INSERT INTO au_groups(user_id,label,icd,block,rate,remind) VALUES(?,?,?,?,?,?)",
                (self.uid, "Testgruppe A", "A12.3", "", None, 0),
            ).lastrowid
            con.executemany(
                "INSERT INTO au_periods(user_id,group_id,start,end) VALUES(?,?,?,?)",
                [
                    (self.uid, gid, first_start.isoformat(), first_end.isoformat()),
                    (self.uid, gid, second_start.isoformat(), second_end.isoformat()),
                ],
            )
            con.executemany(
                "INSERT INTO work_days VALUES(?,?,?,?,?,?)",
                [
                    (self.uid, (first_start + timedelta(days=i)).isoformat(), 0, "K", 0, "")
                    for i in range((first_end - first_start).days + 1)
                ] + [
                    (self.uid, (second_start + timedelta(days=i)).isoformat(), 0, "K", 0, "")
                    for i in range((second_end - second_start).days + 1)
                ],
            )
        rows = {d: v for d, v in self.app.annual_rows(self.uid, 2026, include_financial=False)}
        # Same illness group within six months: no fresh six-week entitlement.
        self.assertEqual(rows[second_start]["sick"], 0)
        self.assertGreater(rows[second_start]["unpaid"], 0)

    def test_different_illness_after_short_work_return_starts_new_lfz(self):
        first_start = date(2026, 1, 1)
        first_end = date(2026, 2, 11)
        second_start = date(2026, 2, 13)
        second_end = date(2026, 2, 20)
        with self.app.db() as con:
            first_gid = con.execute(
                "INSERT INTO au_groups(user_id,label,icd,block,rate,remind) VALUES(?,?,?,?,?,?)",
                (self.uid, "Erkrankung A", "A12.3", "", None, 0),
            ).lastrowid
            second_gid = con.execute(
                "INSERT INTO au_groups(user_id,label,icd,block,rate,remind) VALUES(?,?,?,?,?,?)",
                (self.uid, "Erkrankung B", "C34.5", "", None, 0),
            ).lastrowid
            con.executemany(
                "INSERT INTO au_periods(user_id,group_id,start,end) VALUES(?,?,?,?)",
                [
                    (self.uid, first_gid, first_start.isoformat(), first_end.isoformat()),
                    (self.uid, second_gid, second_start.isoformat(), second_end.isoformat()),
                ],
            )
            con.executemany(
                "INSERT INTO work_days VALUES(?,?,?,?,?,?)",
                [
                    (self.uid, (first_start + timedelta(days=i)).isoformat(), 0, "K", 0, "")
                    for i in range((first_end - first_start).days + 1)
                ] + [
                    (self.uid, (second_start + timedelta(days=i)).isoformat(), 0, "K", 0, "")
                    for i in range((second_end - second_start).days + 1)
                ],
            )
        rows = {d: v for d, v in self.app.annual_rows(self.uid, 2026, include_financial=False)}
        self.assertGreater(rows[second_start]["sick"], 0)
        self.assertEqual(rows[second_start]["unpaid"], 0)

    def test_same_illness_repeated_periods_accumulate_lfz_days(self):
        first_start = date(2026, 1, 1)
        first_end = date(2026, 1, 20)  # 20 days
        second_start = date(2026, 1, 22)  # one workday return
        second_end = date(2026, 1, 30)   # 9 more days; cumulative 29
        with self.app.db() as con:
            gid = con.execute(
                "INSERT INTO au_groups(user_id,label,icd,block,rate,remind) VALUES(?,?,?,?,?,?)",
                (self.uid, "Testgruppe A", "A12.3", "", None, 0),
            ).lastrowid
            con.executemany(
                "INSERT INTO au_periods(user_id,group_id,start,end) VALUES(?,?,?,?)",
                [
                    (self.uid, gid, first_start.isoformat(), first_end.isoformat()),
                    (self.uid, gid, second_start.isoformat(), second_end.isoformat()),
                ],
            )
            con.executemany(
                "INSERT INTO work_days VALUES(?,?,?,?,?,?)",
                [
                    (self.uid, (first_start + timedelta(days=i)).isoformat(), 0, "K", 0, "")
                    for i in range((first_end - first_start).days + 1)
                ] + [
                    (self.uid, (second_start + timedelta(days=i)).isoformat(), 0, "K", 0, "")
                    for i in range((second_end - second_start).days + 1)
                ],
            )
        rows = {d: v for d, v in self.app.annual_rows(self.uid, 2026, include_financial=False)}
        self.assertGreater(rows[second_start]["sick"], 0)
        self.assertEqual(rows[second_end]["unpaid"], 0)

    def test_same_illness_after_six_month_gap_restarts_lfz(self):
        first_start = date(2026, 1, 1)
        first_end = date(2026, 2, 11)
        second_start = date(2026, 8, 12)  # six months after the day following first end
        second_end = date(2026, 8, 20)
        with self.app.db() as con:
            gid = con.execute(
                "INSERT INTO au_groups(user_id,label,icd,block,rate,remind) VALUES(?,?,?,?,?,?)",
                (self.uid, "Testgruppe A", "A12.3", "", None, 0),
            ).lastrowid
            con.executemany(
                "INSERT INTO au_periods(user_id,group_id,start,end) VALUES(?,?,?,?)",
                [
                    (self.uid, gid, first_start.isoformat(), first_end.isoformat()),
                    (self.uid, gid, second_start.isoformat(), second_end.isoformat()),
                ],
            )
            con.executemany(
                "INSERT INTO work_days VALUES(?,?,?,?,?,?)",
                [
                    (self.uid, (first_start + timedelta(days=i)).isoformat(), 0, "K", 0, "")
                    for i in range((first_end - first_start).days + 1)
                ] + [
                    (self.uid, (second_start + timedelta(days=i)).isoformat(), 0, "K", 0, "")
                    for i in range((second_end - second_start).days + 1)
                ],
            )
        rows = {d: v for d, v in self.app.annual_rows(self.uid, 2026, include_financial=False)}
        self.assertGreater(rows[second_start]["sick"], 0)
        self.assertEqual(rows[second_start]["unpaid"], 0)

    def test_same_illness_after_twelve_months_from_first_au_restarts_lfz(self):
        periods = [
            (date(2026, 1, 1), date(2026, 1, 10)),
            (date(2026, 5, 1), date(2026, 5, 10)),
            (date(2026, 9, 1), date(2026, 9, 10)),
            (date(2027, 1, 4), date(2027, 1, 10)),
        ]
        with self.app.db() as con:
            gid = con.execute(
                "INSERT INTO au_groups(user_id,label,icd,block,rate,remind) VALUES(?,?,?,?,?,?)",
                (self.uid, "Testgruppe A", "A12.3", "", None, 0),
            ).lastrowid
            con.executemany(
                "INSERT INTO au_periods(user_id,group_id,start,end) VALUES(?,?,?,?)",
                [(self.uid, gid, a.isoformat(), b.isoformat()) for a,b in periods],
            )
            for a,b in periods:
                con.executemany(
                    "INSERT INTO work_days VALUES(?,?,?,?,?,?)",
                    [
                        (self.uid, (a + timedelta(days=i)).isoformat(), 0, "K", 0, "")
                        for i in range((b-a).days+1)
                    ],
                )
        rows = {d: v for d, v in self.app.annual_rows(self.uid, 2027, include_financial=False)}
        self.assertGreater(rows[date(2027, 1, 4)]["sick"], 0)
        self.assertEqual(rows[date(2027, 1, 4)]["unpaid"], 0)

    def test_overlapping_periods_in_same_illness_group_are_not_double_counted(self):
        start = date(2026, 1, 1)
        first_end = date(2026, 1, 30)
        second_start = date(2026, 1, 20)
        second_end = date(2026, 2, 11)
        with self.app.db() as con:
            gid = con.execute(
                "INSERT INTO au_groups(user_id,label,icd,block,rate,remind) VALUES(?,?,?,?,?,?)",
                (self.uid, "Testgruppe A", "A12.3", "", None, 0),
            ).lastrowid
            con.executemany(
                "INSERT INTO au_periods(user_id,group_id,start,end) VALUES(?,?,?,?)",
                [
                    (self.uid, gid, start.isoformat(), first_end.isoformat()),
                    (self.uid, gid, second_start.isoformat(), second_end.isoformat()),
                ],
            )
            con.executemany(
                "INSERT INTO work_days VALUES(?,?,?,?,?,?)",
                [
                    (self.uid, (start + timedelta(days=i)).isoformat(), 0, "K", 0, "")
                    for i in range((second_end - start).days + 1)
                ],
            )
        rows = {d: v for d, v in self.app.annual_rows(self.uid, 2026, include_financial=False)}
        # Jan 1 through Feb 11 is 42 days, not 30 + 23 days.
        self.assertGreater(rows[date(2026, 2, 11)]["sick"], 0)
        self.assertEqual(rows[date(2026, 2, 12)]["sick"], 0)

    def test_new_illness_during_existing_au_inherits_lfz_after_later_work_return(self):
        a_start, a_end = date(2026, 1, 1), date(2026, 2, 11)
        b_first_start, b_first_end = date(2026, 1, 15), date(2026, 2, 19)
        b_second_start, b_second_end = date(2026, 2, 23), date(2026, 2, 25)
        with self.app.db() as con:
            gid_a = con.execute(
                "INSERT INTO au_groups(user_id,label,icd,block,rate,remind) VALUES(?,?,?,?,?,?)",
                (self.uid, "Erkrankung A", "A12.3", "", None, 0),
            ).lastrowid
            gid_b = con.execute(
                "INSERT INTO au_groups(user_id,label,icd,block,rate,remind) VALUES(?,?,?,?,?,?)",
                (self.uid, "Erkrankung B", "C34.5", "", None, 0),
            ).lastrowid
            con.executemany(
                "INSERT INTO au_periods(user_id,group_id,start,end) VALUES(?,?,?,?)",
                [
                    (self.uid, gid_a, a_start.isoformat(), a_end.isoformat()),
                    (self.uid, gid_b, b_first_start.isoformat(), b_first_end.isoformat()),
                    (self.uid, gid_b, b_second_start.isoformat(), b_second_end.isoformat()),
                ],
            )
            sick_days = set()
            for a,b in ((a_start,a_end),(b_first_start,b_first_end),(b_second_start,b_second_end)):
                sick_days.update(a+timedelta(days=i) for i in range((b-a).days+1))
            con.executemany(
                "INSERT INTO work_days VALUES(?,?,?,?,?,?)",
                [(self.uid, d.isoformat(), 0, "K", 0, "") for d in sorted(sick_days)],
            )
        rows = {d: v for d, v in self.app.annual_rows(self.uid, 2026, include_financial=False)}
        self.assertEqual(rows[b_second_start]["sick"], 0)
        self.assertGreater(rows[b_second_start]["unpaid"], 0)

    def test_manual_paid_lfz_override_wins_after_group_entitlement_exhausted(self):
        start = date(2026, 1, 1)
        end = date(2026, 2, 11)
        second_start = date(2026, 2, 13)
        second_end = date(2026, 2, 13)
        with self.app.db() as con:
            gid = con.execute(
                "INSERT INTO au_groups(user_id,label,icd,block,rate,remind) VALUES(?,?,?,?,?,?)",
                (self.uid, "Testgruppe A", "A12.3", "", None, 0),
            ).lastrowid
            con.executemany(
                "INSERT INTO au_periods(user_id,group_id,start,end) VALUES(?,?,?,?)",
                [
                    (self.uid, gid, start.isoformat(), end.isoformat()),
                    (self.uid, gid, second_start.isoformat(), second_end.isoformat()),
                ],
            )
            con.executemany(
                "INSERT INTO work_days VALUES(?,?,?,?,?,?)",
                [
                    (self.uid, (start + timedelta(days=i)).isoformat(), 0, "K", 0, "")
                    for i in range((end - start).days + 1)
                ] + [(self.uid, second_start.isoformat(), 0, "K", 0, "Bezahlt")],
            )
        rows = {d: v for d, v in self.app.annual_rows(self.uid, 2026, include_financial=False)}
        self.assertGreater(rows[second_start]["sick"], 0)
        self.assertEqual(rows[second_start]["unpaid"], 0)

    def test_initialization_preserves_manual_lfz_for_active_au(self):
        day = date(2026, 4, 1)
        with self.app.db() as con:
            gid = con.execute(
                "INSERT INTO au_groups(user_id,label,icd,block,rate,remind) VALUES(?,?,?,?,?,?)",
                (self.uid, "Testgruppe A", "A12.3", "", None, 0),
            ).lastrowid
            pid = con.execute(
                "INSERT INTO au_periods(user_id,group_id,start,end) VALUES(?,?,?,?)",
                (self.uid, gid, day.isoformat(), day.isoformat()),
            ).lastrowid
            self.app.au_sync_range(con, self.uid, gid, pid, day, day)
            con.execute(
                "UPDATE work_days SET lfz='Unbezahlt' WHERE user_id=? AND day=?",
                (self.uid, day.isoformat()),
            )
        self.app.init()
        with self.app.db() as con:
            row = con.execute(
                "SELECT lfz FROM work_days WHERE user_id=? AND day=?",
                (self.uid, day.isoformat()),
            ).fetchone()
        self.assertEqual(row[0], "Unbezahlt")

    def test_repeated_au_sync_preserves_manual_lfz_choice(self):
        day = date(2026, 4, 1)
        with self.app.db() as con:
            cur = con.execute(
                "INSERT INTO au_groups(user_id,label,icd,block,rate,remind) VALUES(?,?,?,?,?,?)",
                (self.uid, "Testgruppe A", "A12.3", "", None, 0),
            )
            gid = cur.lastrowid
            cur = con.execute(
                "INSERT INTO au_periods(user_id,group_id,start,end) VALUES(?,?,?,?)",
                (self.uid, gid, day.isoformat(), day.isoformat()),
            )
            pid = cur.lastrowid
            self.app.au_sync_range(con, self.uid, gid, pid, day, day)
            con.execute(
                "UPDATE work_days SET lfz='Unbezahlt' WHERE user_id=? AND day=?",
                (self.uid, day.isoformat()),
            )
            self.app.au_sync_range(con, self.uid, gid, pid, day, day)
            row = con.execute(
                "SELECT lfz FROM work_days WHERE user_id=? AND day=?",
                (self.uid, day.isoformat()),
            ).fetchone()
        self.assertEqual(row[0], "Unbezahlt")

    def test_import_with_completely_empty_database(self):
        with tempfile.TemporaryDirectory(prefix="sm-empty-db-") as td:
            db_path = Path(td) / "empty.sqlite3"
            env = dict(os.environ)
            env["SM_DB"] = str(db_path)
            code = (
                "import importlib.util; "
                f"s=importlib.util.spec_from_file_location('fresh_app',{str(self.app_path)!r}); "
                "m=importlib.util.module_from_spec(s); s.loader.exec_module(m)"
            )
            result = subprocess.run(
                [sys.executable, "-c", code], env=env,
                stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            with sqlite3.connect(db_path) as con:
                tables = {r[0] for r in con.execute(
                    "SELECT name FROM sqlite_master WHERE type='table'"
                )}
            self.assertTrue({'au_groups','au_periods','work_days','users'} <= tables)


    # Login and rate limiting (1.1.20) -----------------------------------
    def login_fixture(self):
        from types import SimpleNamespace
        from unittest.mock import patch
        from argon2 import PasswordHasher
        # Low cost ONLY for fixture account; dummy hash is real production-format.
        hasher=PasswordHasher(time_cost=1,memory_cost=1024,parallelism=1)
        stored=hasher.hash('correct-test-password')
        self.execute('INSERT INTO users VALUES(?,?,?)',(self.uid,'test-user',stored))
        calls=[]
        original=self.app.PH
        def verify(encoded,password):
            calls.append(encoded)
            return original.verify(encoded,password)
        patcher=patch.object(self.app,'PH',SimpleNamespace(verify=verify))
        patcher.start(); self.addCleanup(patcher.stop)
        def req(peer='203.0.113.100',forwarded=None):
            return SimpleNamespace(client=SimpleNamespace(host=peer),
                headers={} if forwarded is None else {'cf-connecting-ip':forwarded},
                url=SimpleNamespace(scheme='http',hostname='localhost'))
        return req,calls,stored

    def login_attempts(self,ip='203.0.113.100'):
        with self.app.db() as c:
            row=c.execute('SELECT count FROM login_attempts WHERE ip=?',(ip,)).fetchone()
            return row[0] if row else 0

    def test_login_success_does_not_count_and_clears_failures(self):
        req,calls,stored=self.login_fixture()
        self.assertEqual(self.app.authenticate(req(),'test-user','wrong').status_code,401)
        self.assertEqual(self.login_attempts(),1)
        response=self.app.authenticate(req(),'test-user','correct-test-password')
        self.assertEqual(response.status_code,303)
        self.assertEqual(self.login_attempts(),0)
        self.assertIn('httponly',response.headers['set-cookie'].lower())
        with self.app.db() as c:
            self.assertEqual(c.execute('SELECT count(*) FROM sessions').fetchone()[0],1)

    def test_login_five_failures_across_names_and_other_ip_unaffected(self):
        req,calls,stored=self.login_fixture()
        for i in range(5):
            self.assertEqual(self.app.authenticate(req(),'test-user' if i%2 else 'unknown','wrong').status_code,401)
        self.assertEqual(self.login_attempts(),5)
        before=len(calls)
        self.assertEqual(self.app.authenticate(req(),'test-user','correct-test-password').status_code,429)
        self.assertEqual(len(calls),before)
        self.assertEqual(self.app.authenticate(req('203.0.113.101'),'test-user','correct-test-password').status_code,303)
        self.assertEqual(self.login_attempts(),5)

    def test_login_unknown_user_runs_argon2_and_never_authenticates(self):
        req,calls,stored=self.login_fixture()
        self.assertEqual(self.app.authenticate(req(),'unknown','not-a-real-password').status_code,401)
        self.assertEqual(calls,[self.app.LOGIN_DUMMY_HASH])
        self.assertEqual(self.login_attempts(),1)
        with self.app.db() as c:
            self.assertEqual(c.execute('SELECT count(*) FROM sessions').fetchone()[0],0)

    def test_login_expired_limit_and_invalid_lengths(self):
        import time
        req,calls,stored=self.login_fixture()
        self.execute('INSERT INTO login_attempts VALUES(?,?,?)',('203.0.113.100',5,int(time.time())-1))
        self.assertEqual(self.app.authenticate(req(),'test-user','correct-test-password').status_code,303)
        self.assertEqual(self.login_attempts(),0)
        self.assertEqual(self.app.authenticate(req(),'x'*81,'wrong').status_code,400)
        self.assertEqual(self.login_attempts(),0)

    def test_login_ip_resolution_and_forged_lan_header(self):
        req,calls,stored=self.login_fixture()
        for peer,header,expected in [('198.51.100.22','203.0.113.25','203.0.113.25'),
                ('203.0.113.100','203.0.113.25','203.0.113.100'),
                ('198.51.100.22','invalid','198.51.100.22'),
                ('198.51.100.22','2001:db8::1','2001:db8::1')]:
            self.assertEqual(self.app.request_client_ip(req(peer,header)),expected)

    def test_login_concurrent_failures_are_capped(self):
        from concurrent.futures import ThreadPoolExecutor
        req,calls,stored=self.login_fixture()
        with ThreadPoolExecutor(max_workers=8) as pool:
            results=list(pool.map(lambda i:self.app.authenticate(req(),'test-user','wrong').status_code,range(8)))
        self.assertEqual(sorted(results),[401]*5+[429]*3)
        self.assertEqual(self.login_attempts(),5)


def main():
    parser = argparse.ArgumentParser(description="Isolierte Regressionstests Stunden-Manager 1.1.17")
    parser.add_argument("--app", default="/opt/stunden-manager/app/main.py", help="Pfad zur main.py")
    args = parser.parse_args()
    app_path = Path(args.app).resolve()
    if not app_path.is_file():
        parser.error(f"Programmdatei nicht gefunden: {app_path}")
    app, bootstrap = load_app(app_path)
    StundenManagerTests.app = app
    StundenManagerTests.app_path = app_path
    suite = unittest.defaultTestLoader.loadTestsFromTestCase(StundenManagerTests)
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    print("\nHinweis: 'expected failure' kennzeichnet bekannte Fehler, die die Tests absichtlich sichtbar machen.")
    print("Die PAP-Prüfung ist ein Regressionstest, keine unabhängige amtliche PAP-Validierung.")
    bootstrap.cleanup()
    return 0 if result.wasSuccessful() else 1


if __name__ == "__main__":
    raise SystemExit(main())
