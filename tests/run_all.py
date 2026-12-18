#!/usr/bin/env python3
"""Run every Stunden-Manager regression test with paths from this checkout."""
from __future__ import annotations

import argparse
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
APP = ROOT / "app" / "main.py"
MONITOR = ROOT / "tools" / "stunden-manager-monitor"
BACKUP = ROOT / "tools" / "stunden-manager-backup"

NEEDS_MONITOR = {
    "run_annual_reminder_tests-1.1.33.py",
    "run_lfz_tests-1.1.32.py",
}
NEEDS_BACKUP = {"run_schema_tests-1.1.22.py"}
NEEDS_MONITOR_AND_BACKUP = {"run_telegram_tests-1.1.21.py"}


def command_for(test: Path) -> list[str]:
    command = [sys.executable, str(test), "--app", str(APP)]
    if test.name in NEEDS_MONITOR:
        command += ["--monitor", str(MONITOR)]
    if test.name in NEEDS_BACKUP:
        command += ["--backup", str(BACKUP)]
    if test.name in NEEDS_MONITOR_AND_BACKUP:
        command += ["--monitor", str(MONITOR), "--backup", str(BACKUP)]
    return command


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Führt alle Regressionstest-Skripte der aktuellen Projektkopie aus."
    )
    parser.add_argument(
        "--timeout", type=int, default=180,
        help="Maximale Laufzeit je Testskript in Sekunden (Standard: 180).",
    )
    parser.add_argument(
        "--stop-on-failure", action="store_true",
        help="Nach dem ersten fehlgeschlagenen Test abbrechen.",
    )
    parser.add_argument(
        "--list", action="store_true",
        help="Testskripte auflisten, ohne sie auszuführen.",
    )
    args = parser.parse_args()
    if args.timeout < 1:
        parser.error("--timeout muss mindestens 1 Sekunde betragen.")

    for required in (APP, MONITOR, BACKUP):
        if not required.is_file():
            print(f"FEHLT: {required.relative_to(ROOT)}", file=sys.stderr)
            return 2

    tests = sorted(
        p for p in (ROOT / "tests").glob("run_*.py")
        if p.name != Path(__file__).name
    )
    if not tests:
        print("Keine Testskripte gefunden.", file=sys.stderr)
        return 2

    print(f"Stunden-Manager Regressionstests: {len(tests)} Skripte", flush=True)
    if args.list:
        for test in tests:
            print(test.name)
        return 0

    passed: list[str] = []
    failed: list[tuple[str, str]] = []

    for index, test in enumerate(tests, 1):
        print(f"\n[{index}/{len(tests)}] {test.name}", flush=True)
        try:
            result = subprocess.run(
                command_for(test), cwd=ROOT, timeout=args.timeout, check=False
            )
        except subprocess.TimeoutExpired:
            failed.append((test.name, f"Zeitlimit von {args.timeout}s überschritten"))
            print("ERGEBNIS: ZEITÜBERSCHREITUNG", flush=True)
        else:
            if result.returncode == 0:
                passed.append(test.name)
                print("ERGEBNIS: BESTANDEN", flush=True)
            else:
                failed.append((test.name, f"Exit-Code {result.returncode}"))
                print(f"ERGEBNIS: FEHLGESCHLAGEN (Exit-Code {result.returncode})", flush=True)

        if failed and args.stop_on_failure:
            break

    print("\n=== GESAMTERGEBNIS ===")
    print(f"Bestanden: {len(passed)}")
    print(f"Fehlgeschlagen: {len(failed)}")
    print(f"Ausgeführt: {len(passed) + len(failed)} von {len(tests)}")
    if failed:
        for name, reason in failed:
            print(f"- {name}: {reason}")
        return 1
    print("Alle ausgeführten Regressionstests bestanden.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
