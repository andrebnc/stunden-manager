"""SQLite connections and schema migrations for Stunden-Manager."""
import sqlite3
from contextlib import contextmanager

@contextmanager
def db(path):
    c=sqlite3.connect(path,timeout=10); c.row_factory=sqlite3.Row
    try:
        with c: yield c
    finally: c.close()

SCHEMA_VERSION = 3

def _schema_v1(c):
    c.execute("CREATE TABLE IF NOT EXISTS au_groups(id INTEGER PRIMARY KEY AUTOINCREMENT,user_id INTEGER NOT NULL,label TEXT NOT NULL,icd TEXT NOT NULL,block TEXT NOT NULL,rate INTEGER,remind INTEGER NOT NULL DEFAULT 0)")
    if "block_confirmed" not in {r[1] for r in c.execute("PRAGMA table_info(au_groups)")}:
        c.execute("ALTER TABLE au_groups ADD COLUMN block_confirmed INTEGER NOT NULL DEFAULT 0")
    c.execute("CREATE TABLE IF NOT EXISTS au_periods(id INTEGER PRIMARY KEY AUTOINCREMENT,user_id INTEGER NOT NULL,group_id INTEGER NOT NULL,start TEXT NOT NULL,end TEXT NOT NULL)")
    c.execute("CREATE TABLE IF NOT EXISTS au_period_work_sync(period_id INTEGER NOT NULL,user_id INTEGER NOT NULL,day TEXT NOT NULL,PRIMARY KEY(period_id,day))")
    c.execute("CREATE INDEX IF NOT EXISTS idx_au_period_work_sync_day ON au_period_work_sync(user_id,day)")
    c.execute("CREATE TABLE IF NOT EXISTS au_period_work_backup(user_id INTEGER NOT NULL,day TEXT NOT NULL,existed INTEGER NOT NULL,minutes INTEGER,code TEXT,extra INTEGER,lfz TEXT,PRIMARY KEY(user_id,day))")
    c.execute("CREATE TABLE IF NOT EXISTS au_merge_history(id INTEGER PRIMARY KEY,user_id INTEGER NOT NULL,created TEXT NOT NULL,payload TEXT NOT NULL)")
    c.execute("CREATE TABLE IF NOT EXISTS au_reminders(group_id INTEGER NOT NULL,due TEXT NOT NULL,threshold INTEGER NOT NULL,PRIMARY KEY(group_id,due,threshold))")
    c.execute("CREATE TABLE IF NOT EXISTS soka_snapshots(id INTEGER PRIMARY KEY,user_id INTEGER NOT NULL,day TEXT NOT NULL,days TEXT NOT NULL,cents INTEGER NOT NULL,created TEXT NOT NULL)")
    c.execute("CREATE TABLE IF NOT EXISTS soka_rates(user_id INTEGER NOT NULL,year INTEGER NOT NULL,minimum TEXT NOT NULL,tariff_jan INTEGER,tariff_apr INTEGER,PRIMARY KEY(user_id,year))")
    c.execute("CREATE TABLE IF NOT EXISTS soka_month(user_id INTEGER NOT NULL,year INTEGER NOT NULL,month INTEGER NOT NULL,gross INTEGER,tariff INTEGER,PRIMARY KEY(user_id,year,month))")
    c.execute("CREATE TABLE IF NOT EXISTS soka_transfer(user_id INTEGER NOT NULL,year INTEGER NOT NULL,amount TEXT NOT NULL,PRIMARY KEY(user_id,year))")
    c.execute("CREATE TABLE IF NOT EXISTS soka_deadlines(user_id INTEGER NOT NULL,origin INTEGER NOT NULL,kind TEXT NOT NULL,cents INTEGER NOT NULL,PRIMARY KEY(user_id,origin,kind))")
    c.execute("CREATE TABLE IF NOT EXISTS soka_reminders(user_id INTEGER NOT NULL,origin INTEGER NOT NULL,kind TEXT NOT NULL,phase TEXT NOT NULL,days INTEGER NOT NULL,PRIMARY KEY(user_id,origin,kind,phase,days))")
    c.execute("CREATE TABLE IF NOT EXISTS net_profile(user_id INTEGER PRIMARY KEY,payload TEXT NOT NULL)")
    c.execute('CREATE TABLE IF NOT EXISTS users(id INTEGER PRIMARY KEY, username TEXT UNIQUE NOT NULL, password_hash TEXT NOT NULL)')
    c.execute('CREATE TABLE IF NOT EXISTS sessions(token_hash TEXT PRIMARY KEY,user_id INTEGER NOT NULL,expires INTEGER NOT NULL,csrf TEXT NOT NULL)')
    c.execute('CREATE TABLE IF NOT EXISTS login_attempts(ip TEXT PRIMARY KEY,count INTEGER NOT NULL,until INTEGER NOT NULL)')
    c.execute("CREATE TABLE IF NOT EXISTS work_days(user_id INTEGER NOT NULL, day TEXT NOT NULL, minutes INTEGER NOT NULL CHECK(minutes BETWEEN 0 AND 1440), code TEXT NOT NULL, extra INTEGER NOT NULL CHECK(extra BETWEEN 0 AND 1440), lfz TEXT NOT NULL, PRIMARY KEY(user_id,day))")
    c.execute("CREATE TABLE IF NOT EXISTS year_config(user_id INTEGER NOT NULL, year INTEGER NOT NULL, jan_cents INTEGER NOT NULL, apr_cents INTEGER NOT NULL, pension_cents INTEGER NOT NULL, doctor_minutes INTEGER NOT NULL, PRIMARY KEY(user_id,year))")
    c.execute("CREATE TABLE IF NOT EXISTS vacation_config(user_id INTEGER NOT NULL, year INTEGER NOT NULL, allowance INTEGER NOT NULL, carry INTEGER NOT NULL, applied INTEGER NOT NULL DEFAULT 0, PRIMARY KEY(user_id,year))")
    c.execute("CREATE TABLE IF NOT EXISTS overtime_config(user_id INTEGER NOT NULL, year INTEGER NOT NULL, rate_cents INTEGER NOT NULL CHECK(rate_cents>=0), PRIMARY KEY(user_id,year))")
    c.execute("CREATE TABLE IF NOT EXISTS winter_config(user_id INTEGER NOT NULL, year INTEGER NOT NULL, rate_cents INTEGER NOT NULL CHECK(rate_cents>=0), start_day INTEGER NOT NULL CHECK(start_day BETWEEN 1 AND 31), PRIMARY KEY(user_id,year))")
    c.execute("CREATE TABLE IF NOT EXISTS school_holidays(name TEXT NOT NULL, start TEXT NOT NULL, end TEXT NOT NULL, PRIMARY KEY(name,start))")
    c.execute("CREATE TABLE IF NOT EXISTS school_sync(id INTEGER PRIMARY KEY CHECK(id=1), success TEXT, attempt TEXT, error TEXT)")
    c.execute("CREATE TABLE IF NOT EXISTS rules_config(user_id INTEGER NOT NULL, year INTEGER NOT NULL, payload TEXT NOT NULL, PRIMARY KEY(user_id,year))")
    c.execute("CREATE TABLE IF NOT EXISTS telegram_config(id INTEGER PRIMARY KEY CHECK(id=1), enabled INTEGER NOT NULL, token TEXT NOT NULL, chat TEXT NOT NULL, revision TEXT NOT NULL)")
    c.execute("CREATE TABLE IF NOT EXISTS telegram_alerts(revision TEXT NOT NULL, name TEXT NOT NULL, level TEXT NOT NULL, sent REAL NOT NULL, PRIMARY KEY(revision,name))")
    c.execute("CREATE TABLE IF NOT EXISTS telegram_schedule(id INTEGER PRIMARY KEY CHECK(id=1), reminder_time TEXT NOT NULL DEFAULT '19:00')")
    c.execute("CREATE TABLE IF NOT EXISTS telegram_daily(revision TEXT PRIMARY KEY, day TEXT NOT NULL)")
    c.execute("CREATE TABLE IF NOT EXISTS payroll_pap_archive(year INTEGER NOT NULL, sha256 TEXT NOT NULL, xml BLOB NOT NULL, received TEXT NOT NULL, PRIMARY KEY(year,sha256))")
    c.execute("CREATE TABLE IF NOT EXISTS payroll_reminder_sent(year INTEGER PRIMARY KEY, sent TEXT NOT NULL)")
    c.execute("CREATE TABLE IF NOT EXISTS kug_tables(year INTEGER PRIMARY KEY, payload TEXT NOT NULL, sha256 TEXT NOT NULL, received TEXT NOT NULL)")
    c.execute("CREATE TABLE IF NOT EXISTS net_config(user_id INTEGER PRIMARY KEY, payload TEXT NOT NULL)")
    c.execute("CREATE TABLE IF NOT EXISTS net_corrections(user_id INTEGER NOT NULL, year INTEGER NOT NULL, month INTEGER NOT NULL, payload TEXT NOT NULL, PRIMARY KEY(user_id,year,month))")
    c.execute("CREATE TABLE IF NOT EXISTS net_effective(user_id INTEGER NOT NULL, period INTEGER NOT NULL, payload TEXT NOT NULL, PRIMARY KEY(user_id,period))")
    c.execute("CREATE TABLE IF NOT EXISTS vacation_pay_config(user_id INTEGER NOT NULL, year INTEGER NOT NULL, opening_cents INTEGER, rate TEXT NOT NULL, PRIMARY KEY(user_id,year))")
    c.execute("CREATE TABLE IF NOT EXISTS vacation_pay_actual(user_id INTEGER NOT NULL, year INTEGER NOT NULL, month INTEGER NOT NULL, cents INTEGER NOT NULL, PRIMARY KEY(user_id,year,month))")

_SCHEMA_V1_COLUMNS = {'au_groups': ('id', 'user_id', 'label', 'icd', 'block', 'rate', 'remind', 'block_confirmed'), 'au_merge_history': ('id', 'user_id', 'created', 'payload'), 'au_period_work_backup': ('user_id', 'day', 'existed', 'minutes', 'code', 'extra', 'lfz'), 'au_period_work_sync': ('period_id', 'user_id', 'day'), 'au_periods': ('id', 'user_id', 'group_id', 'start', 'end'), 'au_reminders': ('group_id', 'due', 'threshold'), 'kug_tables': ('year', 'payload', 'sha256', 'received'), 'login_attempts': ('ip', 'count', 'until'), 'net_config': ('user_id', 'payload'), 'net_corrections': ('user_id', 'year', 'month', 'payload'), 'net_effective': ('user_id', 'period', 'payload'), 'net_profile': ('user_id', 'payload'), 'overtime_config': ('user_id', 'year', 'rate_cents'), 'payroll_pap_archive': ('year', 'sha256', 'xml', 'received'), 'payroll_reminder_sent': ('year', 'sent'), 'rules_config': ('user_id', 'year', 'payload'), 'school_holidays': ('name', 'start', 'end'), 'school_sync': ('id', 'success', 'attempt', 'error'), 'sessions': ('token_hash', 'user_id', 'expires', 'csrf'), 'soka_deadlines': ('user_id', 'origin', 'kind', 'cents'), 'soka_month': ('user_id', 'year', 'month', 'gross', 'tariff'), 'soka_rates': ('user_id', 'year', 'minimum', 'tariff_jan', 'tariff_apr'), 'soka_reminders': ('user_id', 'origin', 'kind', 'phase', 'days'), 'soka_snapshots': ('id', 'user_id', 'day', 'days', 'cents', 'created'), 'soka_transfer': ('user_id', 'year', 'amount'), 'telegram_alerts': ('revision', 'name', 'level', 'sent'), 'telegram_config': ('id', 'enabled', 'token', 'chat', 'revision'), 'telegram_daily': ('revision', 'day'), 'telegram_schedule': ('id', 'reminder_time'), 'users': ('id', 'username', 'password_hash'), 'vacation_config': ('user_id', 'year', 'allowance', 'carry', 'applied'), 'vacation_pay_actual': ('user_id', 'year', 'month', 'cents'), 'vacation_pay_config': ('user_id', 'year', 'opening_cents', 'rate'), 'winter_config': ('user_id', 'year', 'rate_cents', 'start_day'), 'work_days': ('user_id', 'day', 'minutes', 'code', 'extra', 'lfz'), 'year_config': ('user_id', 'year', 'jan_cents', 'apr_cents', 'pension_cents', 'doctor_minutes')}

def _validate_schema_v1(c):
    for table, columns in _SCHEMA_V1_COLUMNS.items():
        actual = {r[1] for r in c.execute('PRAGMA table_info(' + table + ')')}
        if not set(columns).issubset(actual):
            raise RuntimeError('Unvollständiges Datenbankschema: ' + table)
    if not c.execute("SELECT 1 FROM sqlite_master WHERE type='index' AND name='idx_au_period_work_sync_day' AND tbl_name='au_period_work_sync'").fetchone():
        raise RuntimeError('Datenbankindex für AU-Synchronisierung fehlt.')

def _schema_v2(c):
    c.execute("CREATE TABLE overtime_options(user_id INTEGER NOT NULL, day TEXT NOT NULL, minutes INTEGER NOT NULL CHECK(minutes BETWEEN 1 AND 1440), payload TEXT NOT NULL, PRIMARY KEY(user_id,day))")
    c.execute("CREATE TABLE vacation_unpaid_periods(id INTEGER PRIMARY KEY, user_id INTEGER NOT NULL, start TEXT NOT NULL, end TEXT NOT NULL, CHECK(start<=end), UNIQUE(user_id,start,end))")

def _validate_schema_v2(c):
    for table, columns in {'overtime_options':('user_id','day','minutes','payload'), 'vacation_unpaid_periods':('id','user_id','start','end')}.items():
        if not set(columns).issubset({r[1] for r in c.execute('PRAGMA table_info('+table+')')}):
            raise RuntimeError('Unvollständiges Datenbankschema: '+table)

def _schema_v3(c):
    c.execute("CREATE TABLE holiday_work(user_id INTEGER NOT NULL, day TEXT NOT NULL, include_pay INTEGER NOT NULL CHECK(include_pay IN (0,1)), credit_minutes INTEGER, payload TEXT, PRIMARY KEY(user_id,day))")

def _validate_schema_v3(c):
    if not {'user_id','day','include_pay','credit_minutes','payload'}.issubset({r[1] for r in c.execute('PRAGMA table_info(holiday_work)')}):
        raise RuntimeError('Unvollständiges Datenbankschema: holiday_work')

def migrate_schema(connection_factory, apply_v1=_schema_v1, validate_v1=_validate_schema_v1, schema_version=SCHEMA_VERSION):
    """Apply each schema migration once, atomically with its version marker."""
    with connection_factory() as c:
        c.execute('BEGIN IMMEDIATE')
        version = c.execute('PRAGMA user_version').fetchone()[0]
        if not 0 <= version <= schema_version:
            raise RuntimeError('Nicht unterstützte Datenbankversion: ' + str(version))
        if version == 0:
            apply_v1(c)
            validate_v1(c)
            c.execute('PRAGMA user_version = 1')
        else:
            validate_v1(c)
        if version < 2 and schema_version >= 2:
            _schema_v2(c)
            _validate_schema_v2(c)
            c.execute('PRAGMA user_version = 2')
        elif schema_version >= 2:
            _validate_schema_v2(c)
        if version < 3 and schema_version >= 3:
            _schema_v3(c)
            _validate_schema_v3(c)
            c.execute('PRAGMA user_version = 3')
        elif schema_version >= 3:
            _validate_schema_v3(c)
    return version != schema_version
