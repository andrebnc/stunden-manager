import os, sqlite3, secrets, hashlib, time, html, re, json, sys, subprocess, ipaddress
from urllib.request import urlopen, Request as URLRequest
from urllib.parse import urljoin, urlparse, quote
from html.parser import HTMLParser
from contextlib import contextmanager
from datetime import datetime, date, timedelta
from decimal import Decimal, InvalidOperation, ROUND_FLOOR
from fractions import Fraction
from calendar import monthrange
from dateutil.easter import easter
from pathlib import Path
from typing import Annotated
from fastapi import FastAPI, Request, Form, UploadFile, File
from fastapi.responses import HTMLResponse, RedirectResponse, PlainTextResponse, Response
from argon2 import PasswordHasher
from argon2.exceptions import VerificationError
from zoneinfo import ZoneInfo
# Shared pure helpers; also support imports from regression test files.
_sm_app_dir = str(Path(__file__).resolve().parent)
if not sys.path or sys.path[0] != _sm_app_dir:
    sys.path.insert(0, _sm_app_dir)
from sm_helpers import (fmt, parse_hours, money, hour_amount, carry_storage, carry_input, parse_carry, decdays, whole, cents_round)
import sys as _sm_sys
_sm_sys.path.insert(0, '/usr/local/lib/stunden-manager')
import telegram_crypto as _tg
DB=Path(os.environ.get('SM_DB','/var/lib/stunden-manager/app.sqlite3'))
# Deployment-specific local hosts and proxy peers belong in the service environment,
# never in the public source repository.
def _configured_local_hosts():
    hosts={'127.0.0.1','::1','localhost'}
    hosts.update(x.strip().lower() for x in os.environ.get('SM_LOCAL_HOSTS','').split(',') if x.strip())
    return hosts

LOCAL_HOSTS=_configured_local_hosts()

def _configured_ip_addresses(name):
    addresses=set()
    for raw in os.environ.get(name,'').split(','):
        value=raw.strip()
        if not value:
            continue
        try:
            addresses.add(ipaddress.ip_address(value))
        except ValueError as exc:
            raise RuntimeError(f'{name} enthält eine ungültige IP-Adresse.') from exc
    return frozenset(addresses)

TRUSTED_CF_PROXY_IPS = _configured_ip_addresses('SM_TRUSTED_CF_PROXY_IPS')
import sm_auth as _sm_auth

def external_https(r):
    return _sm_auth.external_https(r, TRUSTED_CF_PROXY_IPS=TRUSTED_CF_PROXY_IPS)
def secure_session(r):
    return _sm_auth.secure_session(r, external_https=external_https, LOCAL_HOSTS=LOCAL_HOSTS)
def cookie_name(r):
    return _sm_auth.cookie_name(r, secure_session=secure_session)
def token_prefix(r):
    return _sm_auth.token_prefix(r, secure_session=secure_session)
PH=PasswordHasher()
app=FastAPI(docs_url=None,redoc_url=None,openapi_url=None)
import sm_database as _sm_db

def db():
    return _sm_db.db(DB)
from sm_database import SCHEMA_VERSION, _schema_v1, _SCHEMA_V1_COLUMNS, _validate_schema_v1

# Baseline schema: existing installations and older backups begin at version 0.



def migrate_schema():
    return _sm_db.migrate_schema(db, _schema_v1, _validate_schema_v1, SCHEMA_VERSION)

def startup_maintenance():
    # Preserve existing startup behavior (not a schema migration).
    with db() as c:
        c.execute("UPDATE work_days SET minutes=0 WHERE code IN ('U','K','F','X','KK') AND minutes<>0")
        c.execute("UPDATE work_days SET code='X' WHERE code='' AND minutes=0 AND strftime('%w',day) IN ('0','6')")
    au_backfill_work_days()

def init():
    migrate_schema()
    startup_maintenance()
def digest(s):
    return _sm_auth.digest(s)
def session(r):
    return _sm_auth.session(r, cookie_name=cookie_name, token_prefix=token_prefix, db=db, digest=digest)
def redirect(url='/'): return RedirectResponse(url,status_code=303)
import sm_ui as _sm_ui
import sm_logging as _sm_log
from sm_ui import CSS, STATUS_STYLE, SAVE_JS, SETTINGS_JS, MONTH_JS, PDF_SHARE_JS, PWA_ICONS, PWA_MANIFEST, PAGES
VERSION_FOOTER = 'Version 1.1.37-oss-rc1 · <a href="https://github.com/andrebnc/stunden-manager" rel="noreferrer">Quellcode (AGPL-3.0)</a></footer>'
@app.get('/save-ui.js')
def save_ui():
    return PlainTextResponse(SAVE_JS, media_type='application/javascript')

@app.get('/settings-ui.js')
def settings_ui():
    return PlainTextResponse(SETTINGS_JS, media_type='application/javascript')

@app.get('/month-ui.js')
def month_ui():
    return PlainTextResponse(MONTH_JS, media_type='application/javascript')

@app.get('/pdf-share.js')
def pdf_share_js(r:Request):
    if not session(r): return PlainTextResponse('Nicht angemeldet',403)
    return PlainTextResponse(PDF_SHARE_JS, media_type='application/javascript')

# Public PWA assets only; no personal data or offline caching.
import base64
@app.get('/manifest.webmanifest')
def pwa_manifest():
    return Response(PWA_MANIFEST, media_type='application/manifest+json')
@app.get('/pwa/icon-{size}.png')
def pwa_icon(size:int):
    if size not in PWA_ICONS: return PlainTextResponse('Nicht gefunden',404)
    return Response(base64.b64decode(PWA_ICONS[size]), media_type='image/png')
@app.get('/pwa-init.js')
def pwa_init():
    return PlainTextResponse("if (window.isSecureContext && 'serviceWorker' in navigator) { navigator.serviceWorker.register('/sw.js').catch(() => {}); }",media_type='application/javascript')
@app.get('/sw.js')
def pwa_worker():
    # Network only: never store login, work records, or exports in Cache Storage.
    return PlainTextResponse("self.addEventListener('install',()=>self.skipWaiting()); self.addEventListener('activate',e=>e.waitUntil(self.clients.claim())); self.addEventListener('fetch',()=>{});",media_type='application/javascript')

def page(body,s=None,path='/',status=200):
    return _sm_ui.page(body, s, path, status, CSS=CSS, HTMLResponse=HTMLResponse, PAGES=PAGES, VERSION_FOOTER=VERSION_FOOTER)
def login_page(error='',status=200):
    return _sm_ui.login_page(error, status, html=html, page=page)
@app.middleware('http')
async def headers(r,call_next):
    if secure_session(r) and not external_https(r):
        resp=PlainTextResponse('Bitte die HTTPS-Adresse des Stunden-Managers verwenden.',403)
    else:
        error_ref=None
        try:
            resp=await call_next(r)
        except Exception as exc:
            error_ref=_sm_log.request_error(r,500,exc)
            resp=PlainTextResponse('Interner Fehler. Fehler-ID: '+error_ref,500)
        if resp.status_code>=500:
            if error_ref is None:
                error_ref=_sm_log.request_error(r,resp.status_code)
            resp.headers['X-Stunden-Fehler-ID']=error_ref
    resp.headers.update({'Cache-Control':'private, no-store, no-cache, max-age=0, must-revalidate','Pragma':'no-cache','Expires':'0','CDN-Cache-Control':'no-store','Cloudflare-CDN-Cache-Control':'no-store','X-Content-Type-Options':'nosniff','X-Frame-Options':'DENY','Referrer-Policy':'no-referrer','Content-Security-Policy':"default-src 'none'; style-src 'unsafe-inline'; script-src 'self'; connect-src 'self'; img-src 'self'; manifest-src 'self'; worker-src 'self'; form-action 'self'; frame-ancestors 'none'; base-uri 'none'"})
    if external_https(r):
        resp.headers['Strict-Transport-Security']='max-age=31536000'
    return resp
@app.get('/health')
def health():
    with db() as c: c.execute('SELECT 1')
    return PlainTextResponse('OK')
@app.get('/login')
def login(r:Request): return redirect() if session(r) else login_page()

def request_client_ip(r):
    return _sm_auth.request_client_ip(r, TRUSTED_CF_PROXY_IPS=TRUSTED_CF_PROXY_IPS)

# Dummy hash has no associated account. Keep Argon2 work comparable for unknown users.
LOGIN_DUMMY_HASH = '$argon2id$v=19$m=65536,t=3,p=4$4hEBOXgHlCZiTehhgbBo2w$phDJ0elDdtN7q6/oiRwsgzTyoc0yPDUWiinbx6XIGxw'
LOGIN_LIMIT = 5
LOGIN_WINDOW = 900

@app.post('/login')
def authenticate(r:Request,username:str=Form(...),password:str=Form(...)):
    return _sm_auth.authenticate(r, username, password, login_page=login_page, request_client_ip=request_client_ip, db=db, PH=PH, LOGIN_LIMIT=LOGIN_LIMIT, LOGIN_DUMMY_HASH=LOGIN_DUMMY_HASH, LOGIN_WINDOW=LOGIN_WINDOW, token_prefix=token_prefix, digest=digest, redirect=redirect, cookie_name=cookie_name, secure_session=secure_session)
@app.post('/logout')
def logout(r:Request,csrf:str=Form(...)):
    return _sm_auth.logout(r, csrf, session=session, db=db, redirect=redirect, cookie_name=cookie_name, secure_session=secure_session)
MONTHS=['Januar','Februar','März','April','Mai','Juni','Juli','August','September','Oktober','November','Dezember']
WEEKDAYS=['Mo','Di','Mi','Do','Fr','Sa','So']
CODES={'':'Arbeit','X':'Frei','U':'Urlaub','K':'Krank','SW':'Saisonkurzarbeit','F':'Feiertag','A':'Arztbesuch','KK':'Kinderkrankenschein'}
LFZ={'':'Auto','Bezahlt':'Bezahlt','Unbezahlt':'Unbezahlt'}
import sm_worktime as _sm_worktime

def nrw_holidays(year):
    return _sm_worktime.nrw_holidays(year)
RULE_DEFAULTS=dict(summer_start=4,winter_start=11,summer_week=510,summer_fri=420,winter_week=480,winter_fri=360,lfz_days=42,raise_month=4,bonus1_month=4,bonus2_month=11,bonus1_minutes=3690,bonus2_minutes=3690,winter_end=2,rose=1,bridge=1,christmas=1,calendar_sunday_pct=75,calendar_holiday_pct=200,calendar_sfn_confirm=0,ot_default_premium_bp=0,ot_default_night_bp=0,ot_default_saturday_bp=0,ot_default_paid=0)
def rules(uid,year):
    return _sm_worktime.rules(uid, year, db=db, RULE_DEFAULTS=RULE_DEFAULTS)
def default_day(d, holidays, rule=None):
    return _sm_worktime.default_day(d, holidays, rule, RULE_DEFAULTS=RULE_DEFAULTS)
ZERO_HOUR_CODES=frozenset(('U','K','F','X','KK'))
def status_minutes(d, previous, code, override=None, rule=None):
    return _sm_worktime.status_minutes(d, previous, code, override, rule, ZERO_HOUR_CODES=ZERO_HOUR_CODES, default_day=default_day, nrw_holidays=nrw_holidays)
def opts(values,chosen):
    return _sm_ui.opts(values, chosen, html=html)
def yearnav(year,path):
    return _sm_ui.yearnav(year, path)
def day_rows(user_id,year):
    yield from _sm_worktime.day_rows(user_id, year, db=db, nrw_holidays=nrw_holidays, rules=rules, default_day=default_day)
def entry_page(s,year,month,notice='',*,overtime_day='',open_day=''):
    editor=entry_ot_renderers(s,[date(year,month,1)])
    return _sm_ui.entry_page(s, year, month, notice, overtime_day=overtime_day, open_day=open_day, overtime_editor=editor, CODES=CODES, LFZ=LFZ, MONTHS=MONTHS, STATUS_STYLE=STATUS_STYLE, WEEKDAYS=WEEKDAYS, ZoneInfo=ZoneInfo, date=date, datetime=datetime, day_rows=day_rows, default_day=default_day, deficit=deficit, display_status=display_status, fmt=fmt, html=html, monthrange=monthrange, nrw_holidays=nrw_holidays, opts=opts, page=page, rules=rules, timedelta=timedelta, unpaid_vacation_dates=unpaid_vacation_dates, vacation_config=vacation_config, vacation_days=vacation_days, week_dates=week_dates, yearnav=yearnav)
def week_dates(beginn):
    return _sm_worktime.week_dates(beginn)

def week_values(uid,days):
    return _sm_worktime.week_values(uid, days, day_rows=day_rows)

def week_hidden(fields):
    return _sm_ui.week_hidden(fields, html=html)

@app.get('/woche')
def week_page(r:Request,beginn:str):
    s=session(r)
    if not s: return redirect('/login')
    try: origin,days=week_dates(beginn)
    except ValueError: return PlainTextResponse('Ungültiger Wochenbeginn',400)
    values=week_values(s['user_id'],days)
    body=f'<section><h1>Woche bearbeiten</h1><p>KW {days[0].isocalendar().week} · {days[0]:%d.%m.%Y} – {days[-1]:%d.%m.%Y}</p><p>Gleichen Status oder gleiche Arbeitsstunden für mehrere Tage setzen. Einzelne Überstunden und Zuschläge bleiben in der normalen Eingabe bearbeitbar.</p><form method="post" action="/woche">'+week_hidden([('csrf',s['csrf']),('beginn',beginn)])+f'<label for="week-status">Status</label><select id="week-status" name="code" data-no-hours="{",".join(sorted(ZERO_HOUR_CODES))}">{opts(CODES,"")}</select><label>Lohnfortzahlung (nur bei Krank)</label><select name="lfz">{opts(LFZ,"")}</select><label for="week-hours">Gearbeitete Stunden (optional, leer = bei Statuswechsel Sollstunden, sonst bisherige Stunden)</label><input id="week-hours" name="hours" inputmode="decimal" maxlength="12" aria-describedby="week-hint"><p id="week-hint" class="muted" role="status" hidden></p><p>Manuelle Überstunden bleiben unverändert. Feiertagsarbeit: Status Arbeit und tatsächliche Stunden wählen. Zeitgutschrift erfolgt automatisch.</p><label><input type="checkbox" style="width:auto" name="holiday_pay" value="1"> Gearbeitete Feiertagsstunden in die Lohnberechnung einbeziehen</label>'
    for d in days:
        v,h,saved=values[d]; checked=' checked' if d.weekday()<5 and not h else ''
        body+=f'<p><label><input type="checkbox" style="width:auto" name="days" value="{d}"{checked}> {WEEKDAYS[d.weekday()]} {d:%d.%m.} · {html.escape(CODES.get(v["code"],v["code"]))} · {fmt(v["minutes"])} h {html.escape(h)} {"(gespeichert)" if saved else ""} {"· Grundstunden im Lohn" if v.get("holiday_pay")==1 else "· Grundstunden als Überstunden" if v.get("holiday_pay")==0 else ""}</label></p>'
    body+=f'<button>Ausgewählte Tage gemeinsam speichern</button></form><p><a class="button" href="/?year={origin.year}&month={origin.month}#d{origin}">Zur Monatseingabe</a></p>'
    return page(body+'</section>',s,'/')

@app.post('/woche')
def save_week(r:Request,csrf:str=Form(...),beginn:str=Form(...),code:str=Form(''),lfz:str=Form(''),hours:str=Form(''),days:list[str]=Form(default=[]),confirmed:str=Form(''),snapshot:str=Form(''),holiday_pay:Annotated[str,Form()]='0',entry_blocks:Annotated[str,Form()]=''):
    s=session(r)
    if not s or not secrets.compare_digest(csrf,s['csrf']): return PlainTextResponse('Ungültige Anfrage',403)
    try:
        origin,allowed=week_dates(beginn); selected=sorted(set(date.fromisoformat(x) for x in days))
        if not selected or not set(selected)<=set(allowed) or code not in CODES or lfz not in LFZ: raise ValueError('Bitte gültige Tage und Status auswählen.')
        if holiday_pay not in ('0','1'): raise ValueError('Ungültige Feiertagsauswahl.')
        override=parse_hours(hours) if hours.strip() else None
        if code in ZERO_HOUR_CODES and override:
            raise ValueError('Für diesen Status sind keine Arbeitsstunden möglich. Stunden löschen oder den Status ändern.')
        if code!='K': lfz=''
        values=week_values(s['user_id'],selected); changes=[]; warnings=[]; edits={}
        individual=json.loads(entry_blocks) if entry_blocks else None
        if entry_blocks and (not isinstance(individual,dict) or set(individual)!={str(d) for d in selected} or any(not isinstance(x,dict) for x in individual.values())): raise ValueError('Ungültige Wocheneingabe.')
        managed=set()
        for d in selected:
            v,h,saved=values[d]
            item=individual[str(d)] if individual is not None else None
            dc,dl,dp=code,lfz,holiday_pay
            ex=v['extra']; ov=override
            if item is not None:
                if not isinstance(item,dict): raise ValueError('Ungültiger Tag.')
                dc,dl,dp=item['code'],item['lfz'],item['holiday_pay']
                if dc not in CODES or dl not in LFZ or dp not in ('0','1'): raise ValueError('Ungültige Tagesauswahl.')
                ov=0 if dc in ZERO_HOUR_CODES and not item['hours'].strip() else parse_hours(item['hours'])
                if dc in ZERO_HOUR_CODES and ov:
                    raise ValueError('Für diesen Status sind keine Arbeitsstunden möglich. Stunden löschen oder den Status ändern.')
                ex=parse_hours(item['extra'])
            if dc!='K': dl=''
            gids=au_groups_for_day(s['user_id'],d)
            if gids and (dc!='K' or ex!=0 or ov not in (None,0)):
                managed.update(gids); continue
            _sm_worktime.validate_entry_status(d,dc,h)
            if h and dc=='F' and ex: raise ValueError('Feiertagsarbeit als Arbeit erfassen, Überstunden separat. Vorhandene Überstunden bitte zunächst prüfen.')
            minutes=status_minutes(d,v,dc,ov,rules(s["user_id"],d.year))
            if h and dc=='' and minutes==0: raise ValueError('Für Feiertagsarbeit die tatsächlich gearbeiteten Stunden eintragen.')
            if minutes+ex>1440: raise ValueError('Maximal 24 Stunden pro Tag einschließlich Überstunden.')
            allocation=int(dp) if _sm_worktime.credit_holiday(d) and dc=='' and minutes else None
            old_allocation=v.get('holiday_pay')
            if dc=='K' and gids: allocation=old_allocation
            if item is not None:
                edits[d]=parse_entry_blocks(item,s['user_id'],d,minutes,dc,ex,allocation if not gids else None)
            new=(minutes,dc,ex,dl,allocation); old=(v['minutes'],v['code'],v['extra'],v['lfz'],old_allocation)
            if new!=old or item is not None:
                changes.append((d,new,old,saved))
                if saved and new!=old: warnings.append(f'{d:%d.%m.%Y}: vorhandenen Eintrag ändern ({CODES.get(v["code"],v["code"])} → {CODES[dc]}).'+(' Feiertagsarbeit: '+('Grundstunden in Lohn' if allocation else 'Grundstunden als Überstunden')+'.' if allocation is not None else ''))
        if managed: return au_edit_blocked_page(s,managed)
        for y in {d.year for d in selected}:
            existing=vacation_days(s['user_id'],y); planned=set(existing)
            for d,new,old,saved in changes:
                if d.year==y:
                    planned.discard(d)
                    if new[1]=='U' and d.weekday()<5 and d not in nrw_holidays(y): planned.add(d)
            if planned-existing:
                warnings.extend(f'{MONTHS[m-1]} {y}: {n} Urlaubstage fehlen.' for m,n in new_deficits(vacation_config(s['user_id'],y),existing,planned))
    except (ValueError,KeyError,TypeError,AttributeError) as e: return page(f'<section><h1>Nicht gespeichert</h1><p>{html.escape(str(e))}</p><p>Bitte zurückgehen und Eingaben prüfen.</p></section>',s,status=400)
    fingerprint=digest(repr((changes,warnings,edits)))
    if warnings and (confirmed!='yes' or snapshot!=fingerprint):
        fields=[('csrf',csrf),('beginn',beginn),('code',code),('lfz',lfz),('hours',hours),('confirmed','yes'),('snapshot',fingerprint),('holiday_pay',holiday_pay),('entry_blocks',entry_blocks)]+[('days',d) for d in selected]
        body='<section><h1>Wochenänderung bestätigen</h1>'+''.join(f'<p class="warning">{html.escape(w)}</p>' for w in warnings)+'<form method="post" action="/woche">'+week_hidden(fields)+'<button>Trotzdem gemeinsam speichern</button></form><p><a class="button" href="/woche?beginn='+beginn+'">Abbrechen</a></p></section>'
        return page(body,s,'/')
    with db() as c:
        c.execute('BEGIN IMMEDIATE')
        for d,new,old,saved in changes:
            if au_groups_for_day_in_db(c,s['user_id'],d) and (new[1]!='K' or new[0] or new[2]): return PlainTextResponse('AU inzwischen geändert. Bitte erneut öffnen.',409)
            row=c.execute('SELECT minutes,code,extra,lfz FROM work_days WHERE user_id=? AND day=?',(s['user_id'],str(d))).fetchone()
            allocation=c.execute('SELECT include_pay FROM holiday_work WHERE user_id=? AND day=?',(s['user_id'],str(d))).fetchone()
            if (row is not None)!=saved or (row is not None and tuple(row)+(allocation[0] if allocation else None,)!=old): return PlainTextResponse('Einträge wurden zwischenzeitlich geändert. Bitte erneut öffnen.',409)
            if d in edits and edits[d][0]!=entry_snapshot(c,s['user_id'],d): return PlainTextResponse('Überstunden inzwischen geändert. Bitte erneut öffnen.',409)
        c.executemany('INSERT INTO work_days VALUES(?,?,?,?,?,?) ON CONFLICT(user_id,day) DO UPDATE SET minutes=excluded.minutes,code=excluded.code,extra=excluded.extra,lfz=excluded.lfz',[(s['user_id'],str(d),*new[:4]) for d,new,old,saved in changes])
        for d,new,old,saved in changes:
            managed_now=bool(au_groups_for_day_in_db(c,s['user_id'],d))
            if new[2]!=old[2]: c.execute('DELETE FROM overtime_options WHERE user_id=? AND day=?',(s['user_id'],str(d)))
            save_holiday_allocation(c,s['user_id'],d,new[4],new[0],old[0], preserve=managed_now)
            if d in edits and not managed_now: persist_entry_blocks(c,s['user_id'],d,edits[d])
    return redirect(f'/?year={origin.year}&month={origin.month}#d{origin}')


def entry_snapshot(c,uid,d):
    queries=('SELECT minutes,code,extra,lfz FROM work_days WHERE user_id=? AND day=?',
             'SELECT minutes,payload FROM overtime_options WHERE user_id=? AND day=?',
             'SELECT include_pay,credit_minutes,payload FROM holiday_work WHERE user_id=? AND day=?')
    rows=[c.execute(q,(uid,str(d))).fetchone() for q in queries]
    return digest(repr([tuple(r) if r is not None else None for r in rows]))

def parse_entry_blocks(raw,uid,d,minutes,code,additional,allocation):
    try:
        item=json.loads(raw) if isinstance(raw,str) else raw
        if not isinstance(item,dict) or not re.fullmatch(r'[0-9a-f]{64}',item.get('snapshot','')): raise ValueError()
        credit=_sm_worktime.holiday_credit(d,minutes,allocation,rules(uid,d.year)) if allocation is not None else 0
        result=[]
        for kind,n in (('manual',additional if code!='KK' else 0),('holiday',credit)):
            entries=item[kind]
            if not isinstance(entries,list) or len(entries)>n or bool(entries)!=bool(n): raise ValueError()
            if not n: result.append((0,[])); continue
            form={'unified':'1','block_count':str(len(entries))}
            keys={'hours','paid','premium','night','sunday','holiday','night_cap','day_cap','tax_base'}
            for i,b in enumerate(entries):
                if not isinstance(b,dict) or not set(b)<=keys or any(not isinstance(v,str) or len(v)>20 for v in b.values()): raise ValueError()
                for k,v in b.items(): form[f'{k}_{i}']=v
            blocks=_sm_ot.parse_blocks(n,form)
            if kind=='holiday' and any(any(b[3:]) for b in blocks): raise ValueError()
            if overtime_rate(uid,d.year) is None and any(any(b[1:]) for b in blocks): raise ValueError('Bitte Überstunden-Stundensatz festlegen.')
            result.append((n,blocks))
        return (item['snapshot'],*result)
    except (ValueError,TypeError,KeyError,ArithmeticError,AttributeError) as e:
        raise ValueError('Zeitblöcke oder Auszahlungsoptionen ungültig. Bitte Eingaben prüfen.') from e

def persist_entry_blocks(c,uid,d,edits):
    for kind,(n,blocks) in zip(('manual','holiday'),edits[1:]):
        if not n: continue
        if kind=='manual':
            row=c.execute('SELECT minutes,payload FROM overtime_options WHERE user_id=? AND day=?',(uid,str(d))).fetchone()
        else:
            row=c.execute('SELECT credit_minutes,payload FROM holiday_work WHERE user_id=? AND day=? AND payload IS NOT NULL',(uid,str(d))).fetchone()
        if _sm_ot.blocks(n,tuple(row) if row else None)==blocks: continue
        payload=json.dumps({'v':2,'blocks':blocks})
        if kind=='manual':
            c.execute('INSERT INTO overtime_options VALUES(?,?,?,?) ON CONFLICT(user_id,day) DO UPDATE SET minutes=excluded.minutes,payload=excluded.payload',(uid,str(d),n,payload))
        else:
            c.execute('UPDATE holiday_work SET credit_minutes=?,payload=? WHERE user_id=? AND day=?',(n,payload,uid,str(d)))

def au_groups_for_day_in_db(c,uid,day):
    return c.execute('SELECT 1 FROM au_periods WHERE user_id=? AND start<=? AND end>=? LIMIT 1',(uid,str(day),str(day))).fetchone()

def save_holiday_allocation(c,uid,d,allocation,minutes,previous_minutes,preserve=False):
    if preserve: return  # AU temporarily masks the day; restore its allocation with the original day.
    if allocation is None:
        c.execute('DELETE FROM holiday_work WHERE user_id=? AND day=?',(uid,str(d)))
    else:
        c.execute('INSERT INTO holiday_work VALUES(?,?,?,NULL,NULL) ON CONFLICT(user_id,day) DO UPDATE SET include_pay=excluded.include_pay,credit_minutes=CASE WHEN holiday_work.include_pay=excluded.include_pay AND ? THEN holiday_work.credit_minutes ELSE NULL END,payload=CASE WHEN holiday_work.include_pay=excluded.include_pay AND ? THEN holiday_work.payload ELSE NULL END',(uid,str(d),allocation,minutes==previous_minutes,minutes==previous_minutes))

def au_groups_for_day(uid,day):
    with db() as c:
        return [int(x[0]) for x in c.execute(
            "SELECT DISTINCT group_id FROM au_periods "
            "WHERE user_id=? AND start<=? AND end>=? ORDER BY group_id",
            (uid,day.isoformat(),day.isoformat())
        )]

def au_edit_blocked_page(s,group_ids):
    group_ids=sorted(set(group_ids))
    marks=','.join('?' for _ in group_ids)
    with db() as c:
        rows=c.execute(
            f"SELECT id,label,icd FROM au_groups WHERE user_id=? AND id IN ({marks})",
            (s['user_id'],*group_ids)
        ).fetchall()

    body='<section><h1>AU wird in der AU-Verwaltung bearbeitet</h1>'
    body+='<p>Dieser Tag gehört zu einem gespeicherten AU-Zeitraum. '
    body+='Änderungen des AU-Status bitte im Reiter Arbeitsunfähigkeit vornehmen. '
    body+='Die LFZ-Auswahl kann hier weiterhin angepasst werden, solange der Status Krank bleibt.</p>'

    for gid,label,icd in rows:
        name=html.escape(au_display_label({
            'id':gid,'label':label or '', 'icd':icd or ''
        }))
        body+=f'<p><a class="button" href="/au?opened={gid}#au-{gid}">Zur Erkrankung: {name}</a></p>'

    return page(body+'</section>',s,status=409)

@app.post('/tag')
def save_day(r:Request,csrf:str=Form(...),day:str=Form(...),hours:str=Form(...),code:str=Form(''),extra:str=Form(...),lfz:str=Form(''),confirmed:str=Form(''),holiday_pay:Annotated[str,Form()]='0',entry_blocks:Annotated[str,Form()]=''):
    s=session(r)
    if not s or not secrets.compare_digest(csrf,s['csrf']): return PlainTextResponse('Ungültige Anfrage',403)
    try:
        d=date.fromisoformat(day)
        if not 2000<=d.year<=2100 or code not in CODES or lfz not in LFZ: raise ValueError('Ungültige Eingabe.')
        if holiday_pay not in ('0','1'): raise ValueError('Ungültige Feiertagsauswahl.')
        minutes=0 if code in ZERO_HOUR_CODES else parse_hours(hours); additional=parse_hours(extra)
        if minutes+additional>1440: raise ValueError('Maximal 24 Stunden pro Tag.')
        allocation=int(holiday_pay) if _sm_worktime.credit_holiday(d) and code=='' and minutes else None
        edits=parse_entry_blocks(entry_blocks,s['user_id'],d,minutes,code,additional,allocation) if entry_blocks else None
    except ValueError as e: return page(f'<section><h1>Eingabe nicht gespeichert</h1><p>{html.escape(str(e))}</p><p>Bitte im Browser zurückgehen und korrigieren.</p></section>',s,status=400)
    managed=au_groups_for_day(s['user_id'],d)
    if managed and (code!='K' or minutes!=0 or additional!=0):
        return au_edit_blocked_page(s,managed)
    try:
        holiday=nrw_holidays(d.year).get(d,'')
        _sm_worktime.validate_entry_status(d,code,holiday)
        if holiday and code=='' and minutes==0: raise ValueError('Für Feiertagsarbeit die tatsächlich gearbeiteten Stunden eintragen.')
        if holiday and code=='F' and additional: raise ValueError('Feiertagsarbeit als Arbeit erfassen, Überstunden separat.')
    except ValueError as e: return page(f'<section><h1>Eingabe nicht gespeichert</h1><p>{html.escape(str(e))}</p></section>',s,status=400)
    if code=='U' and confirmed!='yes':
        existing=vacation_days(s['user_id'],d.year)
        bad=new_deficits(vacation_config(s['user_id'],d.year),existing,existing|{d})
        if d not in existing and bad:
            body='<section><h1>Urlaubsdefizit</h1><p class="warning">Nicht genügend Urlaub verfügbar.</p>'+''.join(f'<p>{MONTHS[m-1]}: {n} Tage fehlen</p>' for m,n in bad)
            fields={'csrf':csrf,'day':day,'hours':hours,'code':code,'extra':extra,'lfz':lfz,'confirmed':'yes','holiday_pay':holiday_pay,'entry_blocks':entry_blocks}
            body+='<form method="post" action="/tag">'+''.join(f'<input type="hidden" name="{k}" value="{html.escape(v,quote=True)}">' for k,v in fields.items())+'<button>Trotzdem speichern</button></form><p><a class="button" href="/?year='+str(d.year)+'&month='+str(d.month)+'">Abbrechen</a></p></section>'
            return page(body,s)
    if code!='K': lfz='' 
    default=default_day(d,nrw_holidays(d.year))
    with db() as c:
        c.execute('BEGIN IMMEDIATE')
        managed_now=au_groups_for_day_in_db(c,s['user_id'],d)
        if managed_now and (code!='K' or minutes or additional): return PlainTextResponse('AU inzwischen geändert. Bitte erneut öffnen.',409)
        if edits and edits[0]!=entry_snapshot(c,s['user_id'],d): return PlainTextResponse('Eintrag inzwischen geändert. Bitte neu laden.',409)
        previous=c.execute('SELECT extra,minutes FROM work_days WHERE user_id=? AND day=?',(s['user_id'],str(d))).fetchone()
        if previous is None or previous[0]!=additional:
            c.execute('DELETE FROM overtime_options WHERE user_id=? AND day=?',(s['user_id'],str(d)))
        c.execute('INSERT INTO work_days VALUES(?,?,?,?,?,?) ON CONFLICT(user_id,day) DO UPDATE SET minutes=excluded.minutes,code=excluded.code,extra=excluded.extra,lfz=excluded.lfz',(s['user_id'],d.isoformat(),minutes,code,additional,lfz))
        allocation=int(holiday_pay) if _sm_worktime.credit_holiday(d) and code=='' and minutes else None
        save_holiday_allocation(c,s['user_id'],d,allocation,minutes,previous[1] if previous else None,preserve=bool(managed_now))
        if edits and not managed_now: persist_entry_blocks(c,s['user_id'],d,edits)
    return redirect(f'/?year={d.year}&month={d.month}#d{d.isoformat()}')
def config(uid,year):
    with db() as c:
        row=c.execute('SELECT * FROM year_config WHERE user_id=? AND year=?',(uid,year)).fetchone()
    if row: return dict(row)
    if year>2026:
        previous=config(uid,year-1); rate=previous['apr_cents'] if rules(uid,year-1)['raise_month']<=12 else previous['jan_cents']
        return dict(jan_cents=rate,apr_cents=rate,pension_cents=previous['pension_cents'],doctor_minutes=previous['doctor_minutes'])
    return dict(jan_cents=2500,apr_cents=2600,pension_cents=0,doctor_minutes=120)
def decimal_money(value):
    n=Decimal(value.strip().replace(',','.'))*100
    if not n.is_finite() or not 0<=n<=10000000 or n!=n.to_integral_value(): raise ValueError('Ungültiger Geldbetrag')
    return int(n)
def overtime_rate(uid,year):
    return _sm_worktime.overtime_rate(uid, year, db=db)

def winter_config(uid,year):
    return _sm_worktime.winter_config(uid, year, db=db)


def winter_minutes(d,work,start_day,end_month=2):
    return _sm_worktime.winter_minutes(d, work, start_day, end_month)

@app.post('/ueberstunden-satz')
def save_overtime_rate(r:Request,csrf:str=Form(...),year:int=Form(...),rate:str=Form(...),destination:str=Form("")): 
    s=session(r)
    if not s or not secrets.compare_digest(csrf,s['csrf']): return PlainTextResponse('Ungültige Anfrage',403)
    try:
        if not 2000<=year<=2100: raise ValueError()
        cents=decimal_money(rate)
    except (ValueError,InvalidOperation): return PlainTextResponse('Ungültiger Stundensatz',400)
    with db() as c:
        c.execute('INSERT INTO overtime_config VALUES(?,?,?) ON CONFLICT(user_id,year) DO UPDATE SET rate_cents=excluded.rate_cents',(s['user_id'],year,cents))
    return redirect(f'/einstellungen?year={year}&saved=1')

@app.post('/wintergeld-werte')
def save_winter_config(r:Request,csrf:str=Form(...),year:int=Form(...),rate:str=Form(...),start_day:int=Form(...)):
    s=session(r)
    if not s or not secrets.compare_digest(csrf,s['csrf']): return PlainTextResponse('Ungültige Anfrage',403)
    try:
        if not 2000<=year<=2100 or not 1<=start_day<=31: raise ValueError()
        cents=decimal_money(rate)
    except (ValueError,InvalidOperation): return PlainTextResponse('Ungültige Wintergeldwerte',400)
    with db() as c:
        c.execute('INSERT INTO winter_config VALUES(?,?,?,?) ON CONFLICT(user_id,year) DO UPDATE SET rate_cents=excluded.rate_cents,start_day=excluded.start_day',(s['user_id'],year,cents,start_day))
    return redirect(f'/einstellungen?year={year}&saved=1')

def scheduled(d,rule=None):
    return _sm_worktime.scheduled(d, rule, default_day=default_day)
def calculate_day(d,v,holiday,au,limit,vacation_paid=True,rule=None):
    return _sm_worktime.calculate_day(d, v, holiday, au, limit, vacation_paid, rule, RULE_DEFAULTS=RULE_DEFAULTS, scheduled=scheduled)
import sm_au as _sm_au
import sm_overtime as _sm_ot

def au_step(d,v,holiday,au):
    return _sm_au.au_step(d,v,holiday,au)
def au_lfz_day_counts(uid):
    return _sm_au.au_lfz_day_counts(uid, db=db)

def annual_rows(uid,year,include_financial=True):
    cfg=config(uid,year); au=0; rule=rules(uid,year)
    illness_lfz=au_lfz_day_counts(uid)
    paid_dates={d for v in vacation_ledger(vacation_config(uid,year),vacation_days(uid,year)) for d in v['paid']}
    # Recover consecutive prior-year AU from stored days, including intervening free days.
    with db() as c:
        first=c.execute('SELECT MIN(day) FROM work_days WHERE user_id=? AND day<?',(uid,f'{year}-01-01')).fetchone()[0]
    if first:
        for y in range(date.fromisoformat(first).year,year):
            for d,v,h,_ in day_rows(uid,y): au=au_step(d,v,h,au)
    current=list(day_rows(uid,year))
    ot_rate=overtime_rate(uid,year)
    with db() as c:
        ot_options={r[0]:(r[1],r[2]) for r in c.execute('SELECT day,minutes,payload FROM overtime_options WHERE user_id=? AND day>=? AND day<?',(uid,f'{year}-01-01',f'{year+1}-01-01'))}
        credit_rows={r[0]:(r[1],r[2],r[3]) for r in c.execute('SELECT day,include_pay,credit_minutes,payload FROM holiday_work WHERE user_id=?',(uid,))}
        credits={k:v[1:] for k,v in credit_rows.items() if v[2] is not None}
    # Look ahead across the year boundary too. A holiday with F is not by
    # itself proof of ongoing illness; a following K before a normal workday is.
    following=current+(list(day_rows(uid,year+1))[:14] if year<2100 else [])
    calculated=[]
    for i,(d,v,h,_) in enumerate(current):
        prior=au
        au=au_step(d,v,h,au)
        # AU records assigned to the same illness group continue the LFZ
        # entitlement across short returns to work. Manual LFZ choices still win.
        au=max(au,illness_lfz.get(d,0))
        effective=v
        if h and prior and au and v['code'] in ('','F','X'):
            for nd,nv,nh,_ in following[i+1:]:
                if nv['code']=='K':
                    effective={**v,'code':'K','lfz':''}
                    break
                if not ((nh or nd.weekday()>=5) and nv['code'] in ('','F','X') and nv['minutes']==0):
                    break
        val=calculate_day(d,effective,h,au,cfg['doctor_minutes'],d in paid_dates,rule)
        val['ot_total'],val['ot_net'],val['ot_soka'],val['ot_taxfree'],val['ot_svfree']=_sm_ot.breakdown(val['extra'],ot_rate,ot_options.get(str(d)))
        rate=cfg['jan_cents'] if d.month<rule['raise_month'] else cfg['apr_cents']
        val['manual_extra']=val['extra']
        val['ot_weighted']=_sm_ot.weighted_minutes(val['manual_extra'],ot_options.get(str(d)))
        credit=_sm_worktime.holiday_credit(d,effective['minutes'],effective['holiday_pay'],rule) if effective['code']=='' and 'holiday_pay' in effective else 0
        val['holiday_credit']=credit
        if credit:
            val['extra']+=credit
            # Holiday credit already includes the calendar premium: count it once.
            val['ot_weighted']+=credit
            for key,amount in zip(('ot_total','ot_net','ot_soka','ot_taxfree','ot_svfree'),_sm_ot.breakdown(credit,ot_rate,_sm_ot.holiday_allocation(credit,credits.get(str(d))))): val[key]+=amount
        val['calendar_premium'],val['calendar_taxfree'],val['calendar_svfree']=_sm_worktime.calendar_premium(d,val['work'],rate,rule)
        val['actual_work']=effective['minutes'] if effective['code'] in ('','A','SW') else 0
        calculated.append((d,val))
    if include_financial: apply_vacation_pay(uid,year,calculated,cfg,rule)
    yield from calculated
import sm_vacation as _sm_vacation

def vacation_pay_config(uid,year):
    return _sm_vacation.vacation_pay_config(uid, year, db=db, vacation_pay_config=vacation_pay_config)

def soka_config(uid,year):
    return _sm_vacation.soka_config(uid, year, db=db, soka_config=soka_config)

def soka_gains(group,rate,tariff,pct,minimum,amount,month,gross_override=None,*,adjustment=0):
    return _sm_vacation.soka_gains(group, rate, tariff, pct, minimum, amount, month, gross_override, hour_amount=hour_amount, adjustment=adjustment)

def reconcile_vacation_buckets(buckets, target_days, target_money, newest):
    return _sm_vacation.reconcile_vacation_buckets(buckets, target_days, target_money, newest)

def consume_vacation(buckets,n):
    return _sm_vacation.consume_vacation(buckets, n)

def apply_vacation_pay(uid,year,rows,cfg,rule,ignore_snapshots=False):
    return _sm_vacation.apply_vacation_pay(uid, year, rows, cfg, rule, ignore_snapshots, vacation_pay_config=vacation_pay_config, vacation_config=vacation_config, soka_config=soka_config, has_prior_statement=has_prior_statement, soka_ledger=soka_ledger, reconcile_vacation_buckets=reconcile_vacation_buckets, vacation_ledger=vacation_ledger, vacation_days=vacation_days, consume_vacation=consume_vacation, hour_amount=hour_amount, soka_gains=soka_gains, employer_vl=lambda m, paid, seasonal: _sm_payroll.monthly_vl(net_config(uid,year,m), paid, seasonal, cents_round=cents_round)[0], position_adjustment=lambda m: _sm_payroll.position_totals(net_correction(uid,year,m).get('positions', []))['soka'])

def soka_ledger(uid,year):
    return _sm_vacation.soka_ledger(uid, year, annual_rows=annual_rows, apply_vacation_pay=apply_vacation_pay, config=config, rules=rules)

def soka_detail(uid,year):
    ledger=soka_ledger(uid,year)
    out='<section><details><summary>Urlaubsvergütung – monatliche Kontrolle</summary><p>Prognose nach betrieblichem Urlaubstagekonto. Zugang jeweils im Folgemonat; Dezember im Übertrag. MUV ist kein laufender Lohn.</p>'
    snapshots=soka_snapshots(uid,year)
    if snapshots:
        last=max(snapshots);out+=f'<p>Kontostand zum {last:%d.%m.%Y}: {decdays(snapshots[last][0])} Tage, {money(snapshots[last][1])}. Beide Werte sind bereits der verfügbare Anfangsbestand des Folgemonats. Kein erneuter Zugang für den Stichtagsmonat.</p>'
    if snapshots and any(d.day!=monthrange(d.year,d.month)[1] for d in snapshots):out+='<p class="warning">Untermonatiger Stichtag: Restzugänge und gegebenenfalls anteilige Auszahlung im Stichtagsmonat sind Schätzungen.</p>'
    if not ledger[0]['known']:out+='<p class="warning">Finanzieller Anfangsbestand fehlt: Urlaubslohn vor dem ersten erfassten Stichtag ist gegebenenfalls geschätzt.</p>'
    if any(v['outside'] for v in ledger):out+='<p class="warning">Saisonkurzarbeit außerhalb Dezember–März: kein automatischer Saison-KUG-Anspruch. Bitte Monatsmeldung prüfen.</p>'
    out+='<div class="scroll"><table><tr><th>Monat</th><th>Anfangsbestand</th><th>Regulärer Zugang</th><th>MUV Krankheit</th><th>MUV Saison-KUG</th><th>Ausgezahlt</th><th>Rest ohne Monatszugang</th><th>Bestand Folgemonat</th></tr>'
    for v in ledger:
        out+='<tr><td>'+MONTHS[v['month']-1]+'</td>'+''.join('<td>'+money(round(v[k]))+'</td>' for k in ('opening','ordinary','sickness','seasonal'))+'<td>'+money(round(v['payout']))+(' (Abrechnung)' if v['actual'] else ' (Prognose)' if v['payout'] else '')+'</td><td>'+money(round(v['rest']))+'</td><td>'+money(round(v['transfer']))+(' (Kontoauszug)' if v['statement'] else '')+'</td></tr>'
    actual=vacation_pay_config(uid,year)[2]
    out+='</table></div><h3>Tagessätze nach Entstehungsjahr (Prognose)</h3><div class="scroll"><table><tr><th>Monat</th><th>Entstehungsjahr</th><th>Tage zu Monatsbeginn</th><th>Vergütung je Tag</th></tr>'
    for v in ledger:
        for origin,days,rate in v['rates']:
            out+=f'<tr><td>{MONTHS[v["month"]-1]}</td><td>{origin}</td><td>{decdays(days)}</td><td>{money(round(rate))}</td></tr>'
        if v['month']==1 and not any(origin==year for origin,days,rate in v['rates']):
            out+=f'<tr><td>{MONTHS[0]}</td><td>{year}</td><td>0,00</td><td>–</td></tr>'
    out+='</table></div><p>Älteste Ansprüche zuerst. Sammel-Kontoauszüge bestätigen nur den Gesamtbestand; Abweichungen werden möglichst dem jüngsten Anspruch zugeordnet. Die Aufteilung nach Jahr ist daher eine Prognose.</p>'
    for origin,month,days,stage in _sm_vacation.soka_projection_risks(ledger,year):
        out+=f'<p class="warning">{MONTHS[month-1]} {year}: rechnerisch {decdays(days)} Tage aus {origin} trotz erreichter Regelfrist ({stage}). Anspruchsart und tatsächlichen Kontostand prüfen; keine automatische Ausbuchung.</p>'
    for v in ledger:
        m=v['month']
        if m in actual and actual[m] and not v['actual']: out+=f'<p class="warning">{MONTHS[m-1]}: Abrechnungsbetrag {money(actual[m])} gespeichert, aber keine bezahlten Urlaubstage zugeordnet. Nicht in der Lohnprognose enthalten. Bitte Stundenerfassung und Kontoauszüge prüfen.</p>'
    return out+'<p>Voraussichtlicher finanzieller Jahresübertrag: '+money(round(ledger[-1]['transfer']))+'</p><p>Fristen und getrennte Altansprüche anhand des Kontoauszugs unter Einstellungen erfassen. Keine automatische Löschung.</p></details></section>'


@app.post('/urlaubsverguetung')
def save_vacation_pay(r:Request,csrf:str=Form(...),year:int=Form(...),opening:str=Form(''),rate:str=Form('16.63'),month:int=Form(...),actual:str=Form('')):
    s=session(r)
    if not s or not secrets.compare_digest(csrf,s['csrf']):return PlainTextResponse('Ungültige Anfrage',403)
    try:
        if not 2000<=year<=2100 or not 1<=month<=12:raise ValueError()
        pct=Decimal(rate.replace(',','.'))
        if not pct.is_finite() or not 0<=pct<=30:raise ValueError()
        opening_cents=decimal_money(opening) if opening.strip() else None
        actual_cents=decimal_money(actual) if actual.strip() else None
    except (ValueError,InvalidOperation):return PlainTextResponse('Ungültige Urlaubsvergütung',400)
    with db() as c:
        if actual_cents is None:c.execute('DELETE FROM vacation_pay_actual WHERE user_id=? AND year=? AND month=?',(s['user_id'],year,month))
        else:c.execute('INSERT INTO vacation_pay_actual VALUES(?,?,?,?) ON CONFLICT(user_id,year,month) DO UPDATE SET cents=excluded.cents',(s['user_id'],year,month,actual_cents))
    return redirect(f'/nettolohn?year={year}&month={month}')

def vacation_pay_form(s,year,month):
    return _sm_ui.vacation_pay_form(s, year, month, MONTHS=MONTHS, has_prior_statement=has_prior_statement, hidden=hidden, money=money, opening_statement=opening_statement, soka_config=soka_config, soka_ledger=soka_ledger, vacation_pay_config=vacation_pay_config)

def unpaid_vacation_dates(uid,year):
    return _sm_vacation.unpaid_vacation_dates(uid, year, vacation_ledger=vacation_ledger, vacation_config=vacation_config, vacation_days=vacation_days)

def display_status(d,v,holiday,unpaid_dates):
    # Match the existing calculation precedence (sickness before holiday).
    if v['code']=='KK': return 'KK'
    if v['code']=='K': return 'K'
    if holiday or v['code']=='F': return 'F'
    if d in unpaid_dates: return 'unpaid'
    return v['code'] if v['code'] in STATUS_STYLE else 'X'

def calendar_page(s,year,month):
    return _sm_ui.calendar_page(s, year, month, MONTHS=MONTHS, STATUS_STYLE=STATUS_STYLE, WEEKDAYS=WEEKDAYS, ZoneInfo=ZoneInfo, date=date, datetime=datetime, day_rows=day_rows, display_status=display_status, export_links=export_links, html=html, monthrange=monthrange, opts=opts, page=page, school_complete=school_complete, school_holidays=school_holidays, timedelta=timedelta, unpaid_vacation_dates=unpaid_vacation_dates, yearnav=yearnav)

MONTH_KEYS=['work','doctor','vac','vac_unpaid','sick','fest','sw','unpaid','child','extra','long','paid']
import sm_payroll as _sm_payroll

def month_totals(rows,m,cfg,wc,rule=None):
    result=_sm_payroll.month_totals(rows, m, cfg, wc, rule, MONTH_KEYS=MONTH_KEYS, RULE_DEFAULTS=RULE_DEFAULTS, hour_amount=hour_amount, winter_minutes=winter_minutes)
    result[0]['ot_weighted']=sum(v.get('ot_weighted',v['extra']) for d,v in rows if d.month==m)
    return result

def export_links(year,month=None,back='/uebersicht'):
    return _sm_ui.export_links(year, month, back, quote=quote)

def overview(s,year,path):
    if path=='/zusatzstunden': return overtime_page(s,year)
    return _sm_ui.overview(s, year, path, MONTHS=MONTHS, PAGES=PAGES, annual_rows=annual_rows, budget_table=budget_table, config=config, export_links=export_links, fmt=fmt, hour_amount=hour_amount, money=money, month_totals=month_totals, overtime_rate=overtime_rate, page=page, rules=rules, vacation_carry=vacation_carry, vacation_config=vacation_config, vacation_days=vacation_days, whole=whole, winter_config=winter_config, yearnav=yearnav)
def overtime_page(s,year):
    uid=s['user_id']; rate=overtime_rate(uid,year)
    rows=list(annual_rows(uid,year,include_financial=False)); weeks={}
    with db() as c:
        saved={r[0]:(r[1],r[2]) for r in c.execute('SELECT day,minutes,payload FROM overtime_options WHERE user_id=?',(uid,))}
        saved_credit={r[0]:(r[1],r[2]) for r in c.execute('SELECT day,credit_minutes,payload FROM holiday_work WHERE user_id=? AND payload IS NOT NULL',(uid,))}
    body=f'<section><h1>Überstunden</h1>{yearnav(year,"/zusatzstunden")}'
    entries=[]
    manual_minutes=holiday_minutes=payroll_minutes=0
    for d,v in rows:
        if not v['extra']: continue
        key=d.isocalendar()[:2]
        week=weeks.setdefault(key,[0,Fraction(0),Fraction(0),Fraction(0),Decimal(0)])
        for i,k in enumerate(('extra','ot_total','ot_net','ot_soka','ot_weighted')):
            week[i]+=v[k]
        manual_minutes+=v['manual_extra']
        holiday_minutes+=v['holiday_credit']
        for kind,n,selected in [('manual',v['manual_extra'],saved),('holiday',v['holiday_credit'],saved_credit)]:
            if not n: continue
            allocation=selected.get(str(d))
            if kind=='holiday': allocation=_sm_ot.holiday_allocation(n,allocation)
            blocks=_sm_ot.blocks(n,allocation)
            allocated=sum(block[0] for block in blocks if block[2])
            payroll_minutes+=allocated
            entries.append((d,kind,n,blocks,allocated,allocation))
    body+=f"""<div class="grid">
    <div class="tile">Erfasste Überstunden<strong id="ot-erfasst">{fmt(manual_minutes)} h</strong><small>Manuell erfasste Stunden ohne Zuschläge</small></div>
    <div class="tile">Für den Nettolohn vorgesehen<strong id="ot-lohn">{fmt(payroll_minutes)} h</strong><small>Basisstunden aus zugeordneten Zeitblöcken</small></div>
    <div class="tile">Automatische Feiertagsgutschrift<strong id="ot-feiertag">{fmt(holiday_minutes)} h</strong><small>Zeitgutschrift einschließlich Feiertagszuschlag</small></div>
    </div><p class="muted">Für den Nettolohn können sowohl manuelle Stunden als auch Teile der Feiertagsgutschrift vorgesehen sein. Die Anzeige zeigt die hinterlegte Zuordnung, keinen Zahlungseingang oder Zeitkontosaldo.</p>"""
    body+=f'<p>Überstunden-Stundensatz: <strong>{money(rate) if rate is not None else "Nicht festgelegt"}</strong></p><p><a class="button" href="/einstellungen?year={year}&amp;bereich=ueberstunden#ueberstundeneinstellungen">Überstunden und Zuschläge einstellen</a></p>'
    if not entries:
        return page(body+'<p>Für dieses Jahr sind keine Überstunden oder Feiertagsgutschriften erfasst.</p></section>',s,'/zusatzstunden')
    show=lambda x:money(round(x)) if rate is not None else '—'
    body+='<details><summary>Aufschlüsselung nach Kalenderwoche</summary><div class="scroll"><table><tr><th>KW</th><th>Basisstunden (h)</th><th>Überstunden inkl. Zuschläge (h)</th><th>Gesamtwert</th><th>Brutto für Nettolohn</th><th>SOKA-Brutto</th></tr>'
    for (y,w),(n,total,net,soka,weighted) in weeks.items():
        body+=f'<tr><td>KW {w:02d}{f" ({y})" if y!=year else ""}</td><td>{fmt(n)}</td><td>{fmt(weighted)}</td><td>{show(total)}</td><td>{show(net)}</td><td>{show(soka)}</td></tr>'
    body+=f'<tr><th>Gesamt</th><th>{fmt(sum(w[0] for w in weeks.values()))}</th><th>{fmt(sum(w[4] for w in weeks.values()))}</th>'+''.join(f'<th>{money(sum(round(w[i]) for w in weeks.values())) if rate is not None else "—"}</th>' for i in (1,2,3))+'</tr></table></div>'
    body+='<p class="muted">Die Basisstunden enthalten die automatische Feiertagsgutschrift. Der Zeitwert inklusive Zuschlägen zeigt den Gegenwert der Stunden. Gemeldetes SOKA-Brutto hat Vorrang. Wochen- und Monatsrundung können um Cent abweichen.</p></details><details><summary>Einzelne Einträge ansehen</summary>'
    for d,kind,n,blocks,allocated,allocation in entries:
        breakdown=_sm_ot.breakdown(n,rate,allocation)
        label='Feiertagsgutschrift' if kind=='holiday' else 'Manuelle Überstunden'
        weighted=n if kind=='holiday' else _sm_ot.weighted_minutes(n,allocation)
        body+=f'<details><summary>{d:%d.%m.%Y} · {label} · {fmt(n)} h</summary><p>{fmt(weighted)} h Zeitwert · {fmt(allocated)} h für Nettolohn vorgesehen</p><p>Gesamtwert: {show(breakdown[0])} · Brutto für Nettolohn: {show(breakdown[1])} · SOKA-Brutto: {show(breakdown[2])}</p>'
        for i,b in enumerate(blocks,1):
            body+=f'<p>Zeitblock {i}: {fmt(b[0])} h Basis · {fmt(Decimal(b[0])*(10000+sum(b[3:7]))/10000 if kind=="manual" else b[0])} h inkl. Zuschläge · Zuschläge {fmt_premiums(b)} · {"Lohn: ja" if b[2] else "Lohn: nein"} · {"SOKA: ja" if b[1] else "SOKA: nein"}</p>'
        body+=f'<p><a class="button" href="/?year={d.year}&amp;month={d.month}&amp;ueberstunden={d}#d{d}">In Eingabe bearbeiten</a></p></details>'
    return page(body+'</details></section>',s,'/zusatzstunden')

def fmt_premiums(b):
    return ' / '.join(str(Decimal(x)/100)+' %' for x in b[3:7])

def entry_ot_editor(s,d,kind,n,saved,rate,origin='',rule=None):
    rule=RULE_DEFAULTS if rule is None else rule
    presets={'premium':Decimal(rule['ot_default_premium_bp'])/100,'night':Decimal(rule['ot_default_night_bp'])/100,'sunday':rule['calendar_sunday_pct'],'holiday':rule['calendar_holiday_pct'],'saturday':Decimal(rule['ot_default_saturday_bp'])/100}
    default_paid=bool(rule['ot_default_paid']) and kind=='manual'
    show=lambda x:money(round(x)) if rate is not None else '—'
    is_credit=kind=='holiday'
    allocation_changed=is_credit and saved is not None and saved[0]!=n and n>0
    if is_credit: saved=_sm_ot.holiday_allocation(n,saved)
    label='Automatische Feiertagsgutschrift' if is_credit else 'Manuelle Überstunden · Zuschläge je Zeitblock'
    breakdown=_sm_ot.breakdown(n,rate,saved)
    body=f'<div class="ot-entry" data-kind="{kind}" data-rate="{rate if rate is not None else ""}" data-target="{n}" data-default-paid="{int(default_paid)}" data-default-premium="{presets["premium"] if not is_credit else 0}" {"hidden" if not n else ""}><h3>{label} <span class="ot-target">{fmt(n)} h</span></h3>'
    if allocation_changed: body+='<p class="warning">Feiertagsgutschrift neu berechnet. Bisherige Auszahlungsstunden bleiben soweit möglich erhalten; zusätzliche Stunden sind zunächst nicht zur Auszahlung markiert. Bitte Zuordnung prüfen.</p>'
    if breakdown[3] or breakdown[4]:body+=f'<p>Bei Nettolohnzuordnung: steuerfrei {show(breakdown[3])} · SV-frei {show(breakdown[4])}</p>'
    blocks=_sm_ot.blocks(n,saved) or _sm_ot.blocks(60)
    # Apply payout preference only to the empty draft, never to an existing day.
    if not n and not is_credit:
        blocks[0][1:3]=[default_paid,default_paid]
        blocks[0][3]=rule['ot_default_premium_bp']
    body+=f'<input type="hidden" name="block_count" value="{len(blocks)}"><div class="ot-blocks">'
    for i,(minutes,so,ne,z,night,sun,hol,ncap,dcap,base) in enumerate(blocks):
        body+=f'<fieldset class="ot-block"><legend>Zeitblock {i+1}</legend><label for="ot-hours-{d}-{kind}-{i}">Dauer (h)</label><input id="ot-hours-{d}-{kind}-{i}" data-ot="hours" type="text" inputmode="decimal" maxlength="7" name="hours_{i}" value="{fmt(minutes)}" required>'
        if so==ne:
            body+=f'<label><input data-ot="paid" type="checkbox" style="width:auto;min-height:0" name="paid_{i}" value="1" {"checked" if ne else ""}> Überstunden werden als Lohn ausgezahlt</label>'
        else:
            old_value='legacy_soka' if so else 'legacy_net'
            old_label='nur SOKA-BAU' if so else 'nur Nettolohn'
            body+=f'<label>Überstunden werden als Lohn ausgezahlt</label><select data-ot="paid" name="paid_{i}"><option value="{old_value}" selected>Altzuordnung beibehalten ({old_label})</option><option value="1">Ja</option><option value="0">Nein</option></select><p class="muted ot-legacy-note">Bestehende getrennte Zuordnung bleibt bis zur bewussten Änderung erhalten.</p>' 
        if not is_credit:
            body+='<div class="ot-premiums">'
            for key,label,pct in [('premium','Überstundenzuschlag',z),('night','Nachtzuschlag',night),('sunday','Sonntagszuschlag',sun),('holiday','Feiertagszuschlag',hol)]:
                total_note=f' ({100+rule["calendar_holiday_pct"]} % gesamt)' if key=='holiday' else ''
                body+=f'<div><label>{label} (%)<input data-ot="{key}" type="text" inputmode="decimal" maxlength="7" name="{key}_{i}" value="{Decimal(pct)/100}" required></label><button type="button" data-ot-action="preset" data-ot-key="{key}" data-ot-value="{presets[key]}">Vorgabe {presets[key]} % Zuschlag übernehmen{total_note}</button>'
                if key=='premium':body+=f'<button type="button" data-ot-action="preset" data-ot-key="premium" data-ot-value="{presets["saturday"]}">Samstag: {presets["saturday"]} % Zuschlag übernehmen</button>'
                body+='</div>'
            body+='</div><details'+(' open' if ncap or dcap else '')+'><summary>Steuerbegünstigung (optional)</summary><p class="muted">Nur bestätigen, wenn die tatsächlichen Arbeitszeiten und die Abrechnung die Voraussetzungen erfüllen. Keine automatische Zeitprüfung. Nacht: 20–6 Uhr; 40 % nur 0–4 Uhr bei Arbeitsbeginn vor Mitternacht. Sonn-/Feiertag nicht doppelt steuerfrei. Grundlohn maximal 50 €/h steuerlich, 25 €/h für SV.</p>'
            for key,label,selected,choices in [('night_cap','Bestätigte Nacht-Regel',ncap,[(0,'Keine'),(25,'Nacht 25 %'),(40,'Nacht 40 % (Sonderzeit)')]),('day_cap','Bestätigte Sonn-/Feiertagsregel',dcap,[(0,'Keine'),(50,'Sonntag 50 %'),(125,'Feiertag / Silvester ab 14 Uhr 125 %'),(150,'1. Mai, 25./26. Dezember, Heiligabend ab 14 Uhr: 150 %')])]:
                body+=f'<label>{label}</label><select data-ot="{key}" name="{key}_{i}">'+''.join(f'<option value="{value}" {"selected" if value==selected else ""}>{text}</option>' for value,text in choices)+'</select>'
            body+=f'<label>Bestätigter steuerlicher Grundlohn (€/h)</label><input data-ot="tax_base" type="number" min="0" max="10000" step="0.01" name="tax_base_{i}" value="{Decimal(base)/100 if base else ""}"></details>'
        else: body+='<p class="muted">Der Feiertagszuschlag ist bereits als zusätzliche Zeit enthalten. Hier nur Dauer und Auszahlung aufteilen. Frei einstellbare Zuschläge gibt es bei manuellen Überstunden oben.</p>'
        body+='<p><button type="button" data-ot-action="split">Zeitblock teilen</button> <button type="button" data-ot-action="remove">Block entfernen</button></p></fieldset>'
    body+='<p class="muted">Beim Teilen werden alle Optionen übernommen; beim Entfernen wird die Dauer dem Nachbarblock zugeordnet (dessen Optionen gelten).</p></div><button type="button" data-ot-action="add">+ Zeitblock hinzufügen</button><p class="ot-duration" aria-live="polite"></p><p class="ot-weighted" aria-live="polite">Zeitwert inkl. Zuschläge: {WEIGHTED_PLACEHOLDER} h</p><div class="ot-amounts" aria-live="polite"></div></div>' 
    fallback=f'<p>Stundenlohn: {show(rate or 0)} · Gesamtwert: {show(breakdown[0])} · Brutto für Nettolohn: {show(breakdown[1])} · SOKA-Brutto: {show(breakdown[2])}</p>'
    body=body.replace('{WEIGHTED_PLACEHOLDER}',fmt(n if is_credit else _sm_ot.weighted_minutes(n,saved)))
    return body.replace('<div class="ot-amounts" aria-live="polite"></div>','<div class="ot-amounts" aria-live="polite">'+fallback+'</div>')

def entry_ot_renderers(s,days,origin=''):
    uid=s['user_id']; years={d.year for d in days}; rates={y:overtime_rate(uid,y) for y in years}; rr={y:rules(uid,y) for y in years}
    with db() as c:
        manual={r[0]:(r[1],r[2]) for r in c.execute('SELECT day,minutes,payload FROM overtime_options WHERE user_id=?',(uid,))}
        credit_rows={r[0]:(r[1],r[2],r[3]) for r in c.execute('SELECT day,include_pay,credit_minutes,payload FROM holiday_work WHERE user_id=?',(uid,))}
        credits={k:v[1:] for k,v in credit_rows.items() if v[2] is not None}
    def render(d,v):
        n=v['extra'] if v['code']!='KK' else 0
        credit=_sm_worktime.holiday_credit(d,v['minutes'],v['holiday_pay'],rr[d.year]) if v['code']=='' and 'holiday_pay' in v else 0
        content=entry_ot_editor(s,d,'manual',n,manual.get(str(d)),rates[d.year],origin,rr[d.year])
        is_holiday=_sm_worktime.credit_holiday(d)
        if is_holiday: content+=entry_ot_editor(s,d,'holiday',credit,credits.get(str(d)),rates[d.year],origin,rr[d.year])
        # Derive the exact configured premium from 100 minutes, avoiding duplicate calendar rules.
        pct=_sm_worktime.holiday_credit(d,100,1,rr[d.year]) if is_holiday else 0
        # Snapshot exactly the source values used to render the form. Concurrent changes reject a stale form.
        work=tuple(v[k] for k in ('minutes','code','extra','lfz')) if 'user_id' in v else None
        holiday_row=credit_rows.get(str(d))
        if 'holiday_pay' in v:
            holiday_row=(v['holiday_pay'],*(holiday_row[1:] if holiday_row else (None,None)))
        else: holiday_row=None
        snapshot=digest(repr([work,manual.get(str(d)),holiday_row]))
        return f'<div id="ot-{d}" class="ot-entry-wrap" data-holiday="{int(is_holiday)}" data-holiday-pct="{pct}" data-snapshot="{snapshot}">{content}</div>' 
    return render

@app.get('/overtime-ui.js')
def overtime_ui():
    return PlainTextResponse(_sm_ui.ENTRY_OVERTIME_JS,media_type='application/javascript')

@app.post('/ueberstunden-optionen')
async def save_overtime_options(r:Request):
    s=session(r); f=await r.form()
    if not s or not secrets.compare_digest(str(f.get('csrf','')).encode(),s['csrf'].encode()):return PlainTextResponse('Ungültige Anfrage',403)
    try:
        d=date.fromisoformat(str(f['day'])); n=int(f['minutes']);uid=s['user_id']
        kind=str(f.get('kind','manual'))
        if kind not in ('manual','holiday') or not 2000<=d.year<=2100 or not 1<=n<=(15840 if kind=='holiday' else 1440):raise ValueError()
        entry_origin=str(f.get('entry_origin',''))
        if 'entry_origin' in f:
            if entry_origin:
                origin,days=week_dates(entry_origin)
                if d not in days: raise ValueError()
                destination=f'/woche?beginn={origin}#ot-{d}'
            else: destination=f'/?year={d.year}&month={d.month}#ot-{d}'
        else: destination=f'/zusatzstunden?year={d.year}'
        modern='block_count' in f
        if kind=='holiday' and not modern: raise ValueError()
        items=_sm_ot.parse_blocks(n,f) if modern else [_sm_ot.parse_option(f.get(f'soka_{i}','0'),f.get(f'net_{i}','0'),f[f'premium_{i}']) for i in range(len(_sm_ot.chunks(n)))]
        if kind=='holiday' and any(any(x[3:]) for x in items): raise ValueError('Zeitgutschrift enthält bereits Zuschläge.')
        if overtime_rate(uid,d.year) is None and any(any(x[1:] if modern else x) for x in items): return PlainTextResponse('Bitte Überstunden-Stundensatz festlegen.',400)
    except (ValueError,KeyError,TypeError,ArithmeticError):return PlainTextResponse('Ungültige Überstundenoptionen: Zeitblöcke, Stunden und Zuschläge prüfen.',400)
    holiday_rule=rules(uid,d.year) if kind=='holiday' else None
    with db() as c:
        c.execute('BEGIN IMMEDIATE')
        if au_groups_for_day_in_db(c,uid,d): return PlainTextResponse('AU inzwischen geändert. Bitte erneut öffnen.',409)
        if kind=='holiday':
            row=c.execute('SELECT w.minutes,w.code,h.include_pay FROM work_days w JOIN holiday_work h USING(user_id,day) WHERE w.user_id=? AND w.day=?',(uid,str(d))).fetchone()
            if not row or row[1]!='' or _sm_worktime.holiday_credit(d,row[0],row[2],holiday_rule)!=n:
                return PlainTextResponse('Feiertagsgutschrift inzwischen geändert. Bitte neu laden.',409)
            c.execute('UPDATE holiday_work SET credit_minutes=?,payload=? WHERE user_id=? AND day=?',(n,json.dumps({'v':2,'blocks':items}),uid,str(d)))
            return redirect(destination)
        row=c.execute('SELECT extra,code FROM work_days WHERE user_id=? AND day=?',(uid,str(d))).fetchone()
        if not row or row[0]!=n or row[1]=='KK':return PlainTextResponse('Überstunden inzwischen geändert. Bitte neu laden.',409)
        prior=c.execute('SELECT payload FROM overtime_options WHERE user_id=? AND day=?',(uid,str(d))).fetchone()
        if not modern and prior and isinstance(json.loads(prior[0]),dict):return PlainTextResponse('Bitte Seite neu laden: neue Zeitblockoptionen vorhanden.',409)
        if modern or any(any(x) for x in items):c.execute('INSERT INTO overtime_options VALUES(?,?,?,?) ON CONFLICT(user_id,day) DO UPDATE SET minutes=excluded.minutes,payload=excluded.payload',(uid,str(d),n,json.dumps({'v':2,'blocks':items} if modern else items)))
        else:c.execute('DELETE FROM overtime_options WHERE user_id=? AND day=?',(uid,str(d)))
    return redirect(destination)

def export_data(uid,year,months):
    rule=rules(uid,year); rows=list(annual_rows(uid,year)); raw={d:(v,h) for d,v,h,_ in day_rows(uid,year)}
    unpaid=unpaid_vacation_dates(uid,year); cfg=config(uid,year); wc=winter_config(uid,year); ot=overtime_rate(uid,year)
    ledger=vacation_ledger(vacation_config(uid,year),vacation_days(uid,year))
    for m in months:
        t,rate,bonus,pension,gross,winter=month_totals(rows,m,cfg,wc,rule)
        daily=[]; weeks={}
        for d,v in rows:
            if d.month!=m: continue
            rv,h=raw[d]; key=display_status(d,rv,h,unpaid); style,label,color=STATUS_STYLE[key]
            if h: label += ' / '+h if key!='F' else ' - '+h
            if v['unpaid']: label+=' (ohne LFZ)'
            daily.append((d,key,color,label,scheduled(d,rule),v['actual_work'],v['doctor'],v['paid'],v['ot_weighted']))
            week=d.isocalendar()[:2]; weeks[week]=weeks.get(week,0)+v['ot_total']
        summary=[('Gearbeitet (h)',t['work']/60,'h'),('Arztbesuch bezahlt (h)',t['doctor']/60,'h'),('Urlaub bezahlt (h)',t['vac']/60,'h'),('Urlaubsvergütung',t['vac_money']/100,'eur'),('Urlaub unbezahlt (Tage)',t['vac_unpaid'],'n'),('Lohnfortzahlung (h)',t['sick']/60,'h'),('Feiertag bezahlt (h)',t['fest']/60,'h'),('Saisonkurzarbeit (h)',t['sw']/60,'h'),('AU unbezahlt (h)',t['unpaid']/60,'h'),('Tage über 8 h',t['long'],'n'),('Vergütete Stunden',t['paid']/60,'h'),('Stundenlohn',rate/100,'eur'),('Sonderzahlung',bonus/100,'eur'),('Pensionskasse',pension/100,'eur'),('Entgelt*',gross/100,'eur'),('Wintergeld separat',winter/100,'eur'),('Überstunden inkl. Zuschläge (h)',float(t['ot_weighted']/60),'h'),('Überstundenvergütung gesamt',sum(round(n) for n in weeks.values())/100 if ot is not None else None,'eur'),('SOKA-Resturlaub (Tage)',float(ledger[m-1]['rest']/12),'days')]
        yield m,daily,summary

def export_pdf(year,data):
    from io import BytesIO
    from reportlab.pdfgen import canvas
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.colors import HexColor
    out=BytesIO(); c=canvas.Canvas(out,pagesize=A4); c.setTitle(f'Stundenbericht {year}')
    for m,daily,summary in data:
        c.setFillColor(HexColor('#17365D')); c.setFont('Helvetica-Bold',19); c.drawString(34,807,'Stunden-Manager'); c.setFont('Helvetica',12); c.drawString(34,786,f'Monatsbericht | {MONTHS[m-1]} {year}')
        xs=[34,105,327,380,425,470,522]; widths=[71,222,53,45,45,52,39]
        c.rect(34,750,527,20,fill=1,stroke=0); c.setFillColor(HexColor('#FFFFFF')); c.setFont('Helvetica-Bold',9)
        for x,h in zip(xs,['Datum','Status','Soll','Ist','Arzt','Bezahlt','Üstd.']): c.drawString(x+4,757,h)
        y=750
        for d,key,color,label,target,work,doctor,paid,extra in daily:
            y-=13; c.setFillColor(HexColor('#FFFFFF' if color=='transparent' else color)); c.rect(34,y,527,13,fill=1,stroke=0)
            c.setFillColor(HexColor('#FFFFFF' if key=='unpaid' else '#17212B')); c.setFont('Helvetica',8)
            c.drawString(38,y+3,f'{WEEKDAYS[d.weekday()]} {d:%d.%m.}'); c.drawString(109,y+3,label)
            for x,w,n in zip(xs[2:],widths[2:],[target,work,doctor,paid,extra]): c.drawRightString(x+w-5,y+3,fmt(n))
        y-=23; c.setFillColor(HexColor('#17365D')); c.setFont('Helvetica-Bold',12); c.drawString(34,y,'Monatsabrechnung'); y-=15
        for i,(label,n,kind) in enumerate(summary):
            x=34 if i<10 else 302; yy=y-(i%10)*17
            c.setFillColor(HexColor('#EAF0F6' if i%2==0 else '#FFFFFF')); c.rect(x,yy-4,259,16,fill=1,stroke=0)
            c.setFillColor(HexColor('#17212B')); c.setFont('Helvetica-Bold' if label=='Entgelt*' else 'Helvetica',8.5); c.drawString(x+3,yy,label)
            val='Nicht festgelegt' if n is None else str(n) if kind=='n' else f'{n:.2f}'.replace('.',',')+(' €' if kind=='eur' else '')
            c.drawRightString(x+255,yy,val)
        c.setFillColor(HexColor('#475569')); c.setFont('Helvetica',8); c.drawString(34,55,'* Stundenentgelt + Sonderzahlung - Pensionskasse; kein Netto. Einschließlich geplanter Tage.')
        c.drawString(34,43,'Üstd.: Zeitwert inkl. Zuschläge; Überstundenbetrag je KW gerundet; Lohnauszahlung im Entgelt.'); c.drawString(34,31,'Tage über 8 h: ab 7,5 h inkl. bezahltem Arztbesuch.'); c.showPage()
    c.save(); return out.getvalue()

def export_xlsx(year,data):
    from io import BytesIO
    from openpyxl import Workbook
    from openpyxl.styles import Font, PatternFill, Alignment
    from openpyxl.utils import get_column_letter
    wb=Workbook(); wb.remove(wb.active)
    for m,daily,summary in data:
        ws=wb.create_sheet(MONTHS[m-1]); ws.append([f'Stundenbericht {MONTHS[m-1]} {year}']); ws.merge_cells('A1:G1'); ws.append(['Datum','Status','Soll (h)','Ist (h)','Arzt (h)','Bezahlt (h)','Überstunden inkl. Zuschläge (h)'])
        for d,key,color,label,target,work,doctor,paid,extra in daily:
            ws.append([d,label]+[n/60 for n in [target,work,doctor,paid,extra]])
            for cell in ws[ws.max_row]:
                if color!='transparent': cell.fill=PatternFill('solid',fgColor=color.lstrip('#'))
                cell.font=Font(color='FFFFFF' if key=='unpaid' else '17212B')
            ws.cell(ws.max_row,1).number_format='DD.MM.YYYY'
            for cell in ws[ws.max_row][2:]: cell.number_format='0.00'
        ws.append([]); ws.append(['Monatsabrechnung','Wert']); sh=ws.max_row
        for label,n,kind in summary:
            ws.append([label,n if n is not None else 'Nicht festgelegt']); ws.cell(ws.max_row,2).number_format={'eur':'#,##0.00 "€"','n':'0','h':'0.00','days':'0.00'}[kind]
        ws.append(['* Entgelt: kein Netto; einschließlich geplanter Tage.']); ws.append(['Überstundenbetrag: Monatsanteile je KW gerundet.']); ws.append(['Tage über 8 h: ab 7,5 h inkl. bezahltem Arztbesuch.'])
        for rr in (1,2,sh):
            for cell in ws[rr]: cell.fill=PatternFill('solid',fgColor='17365D'); cell.font=Font(bold=True,color='FFFFFF')
        for i,w in enumerate([43,43,13,13,13,14,18],1): ws.column_dimensions[get_column_letter(i)].width=w
        ws.freeze_panes='C3'; ws.sheet_view.showGridLines=False; ws.print_options.horizontalCentered=True
        ws.sheet_properties.pageSetUpPr.fitToPage=True; ws.page_setup.orientation='landscape'; ws.page_setup.paperSize=ws.PAPERSIZE_A4; ws.page_setup.fitToWidth=1; ws.page_setup.fitToHeight=1
    out=BytesIO(); wb.save(out); return out.getvalue()

@app.get('/export/{kind}')
def download_report(r:Request,kind:str,year:int,month:int|None=None,back:str='/uebersicht',download:bool=False):
    s=session(r)
    if not s: return redirect('/login')
    if kind not in ('pdf','xlsx') or not 2000<=year<=2100 or (month is not None and not 1<=month<=12): return PlainTextResponse('Ungültiger Export',400)
    data=list(export_data(s['user_id'],year,[month] if month else range(1,13)))
    name=f'Stundenbericht_{year}'+(f'-{month:02d}' if month else '')+'.'+kind
    if kind=='pdf':
        content=export_pdf(year,data)
        if download:
            return Response(content,media_type='application/pdf',headers={'Content-Disposition':f'attachment; filename="{name}"'})
        download_url=f'/export/pdf?year={year}&amp;download=1'+(f'&amp;month={month}' if month else '')
        encoded=base64.b64encode(content).decode('ascii')
        back=back if back in ('/', '/kalender') else '/uebersicht'
        return_url=back+f'?year={year}'+(f'&amp;month={month}' if month and back in ('/', '/kalender') else '')
        scope=f'{MONTHS[month-1]} {year}' if month else str(year)
        body=f'''<section><h1>PDF ist bereit</h1><p>Der Stundenbericht für <strong>{scope}</strong> wurde erstellt.</p><p class="pdf-actions"><a class="button" id="pdf-download" href="{download_url}" download="{name}">PDF herunterladen</a> <button id="pdf-share" type="button" hidden data-pdf-base64="{encoded}" data-filename="{name}">PDF teilen</button></p><p id="pdf-share-status" class="muted" role="status" aria-live="polite"></p><p><a class="button" href="{return_url}">Zurück zum Stunden-Manager</a></p></section><script src="/pdf-share.js" defer></script>'''
        return page(body,s,back)
    content=export_xlsx(year,data)
    media='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
    return Response(content,media_type=media,headers={'Content-Disposition':f'attachment; filename="{name}"','Cache-Control':'no-store'})

@app.post('/jahreswerte')
def save_config(r:Request,csrf:str=Form(...),year:int=Form(...),jan:str=Form(...),apr:str=Form(...),pension:str=Form(...),doctor:str=Form(...)):
    s=session(r)
    if not s or not secrets.compare_digest(csrf,s['csrf']): return PlainTextResponse('Ungültige Anfrage',403)
    try:
        if not 2000<=year<=2100: raise ValueError()
        values=(decimal_money(jan),decimal_money(apr),decimal_money(pension),parse_hours(doctor))
    except (ValueError,InvalidOperation): return PlainTextResponse('Ungültige Jahreseinstellungen',400)
    with db() as c: c.execute('INSERT INTO year_config VALUES(?,?,?,?,?,?) ON CONFLICT(user_id,year) DO UPDATE SET jan_cents=excluded.jan_cents,apr_cents=excluded.apr_cents,pension_cents=excluded.pension_cents,doctor_minutes=excluded.doctor_minutes',(s['user_id'],year,*values))
    return redirect(f'/einstellungen?year={year}&saved=1')

CHRISTMAS=[('2025-12-22','2026-01-06'),('2026-12-23','2027-01-06'),('2027-12-24','2028-01-08'),('2028-12-21','2029-01-05'),('2029-12-20','2030-01-04')]
def vacation_proposals(year,rule=None):
    rule=RULE_DEFAULTS if rule is None else rule
    h=nrw_holidays(year)
    candidates={easter(year)-timedelta(days=48):'Rosenmontag'} if rule['rose'] else {}
    for d,name in h.items():
        if rule['bridge'] and d.weekday()==3: candidates[d+timedelta(days=1)]='Brückentag nach '+name
    for name,a,b in school_holidays():
        if not rule['christmas'] or name != "Weihnachten": continue
        d=date.fromisoformat(a); end=date.fromisoformat(b)
        while d<=end:
            if d.year==year: candidates.setdefault(d,'Weihnachtsferien')
            d+=timedelta(days=1)
    return {d:n for d,n in sorted(candidates.items()) if d.year==year and d.weekday()<5 and d not in h}
def vacation_config(uid,year):
    return _sm_vacation.vacation_config(uid, year, db=db, soka_snapshots=soka_snapshots, has_prior_statement=has_prior_statement, opening_statement=opening_statement, vacation_config=vacation_config, vacation_carry=vacation_carry, vacation_days=vacation_days)



def hidden(s,year):
    return _sm_ui.hidden(s, year)
def vacation_days(uid,year):
    return _sm_vacation.vacation_days(uid, year, day_rows=day_rows)
def has_prior_statement(uid,year):
    return _sm_vacation.has_prior_statement(uid, year, db=db)

def opening_statement(uid,year):
    return _sm_vacation.opening_statement(uid, year, db=db)

def soka_snapshots(uid,year):
    return _sm_vacation.soka_snapshots(uid, year, db=db)

def vacation_ledger(cfg,days):
    return _sm_vacation.vacation_ledger(cfg, days)

def vacation_carry(cfg,days):
    return _sm_vacation.vacation_carry(cfg, days, vacation_ledger=vacation_ledger)

def balances(cfg,days):
    return _sm_vacation.balances(cfg, days, vacation_ledger=vacation_ledger)
def deficit(cfg,days):
    return _sm_vacation.deficit(cfg, days, vacation_ledger=vacation_ledger)
def new_deficits(cfg,before,after):
    return _sm_vacation.new_deficits(cfg, before, after, deficit=deficit)
def budget_table(cfg,days,detail=False):
    return _sm_ui.budget_table(cfg, days, detail, Fraction=Fraction, MONTHS=MONTHS, decdays=decdays, vacation_ledger=vacation_ledger, whole=whole)

FERIEN=[
('Ostern','2026-03-30','2026-04-11'),('Pfingsten','2026-05-26','2026-05-26'),
('Sommer','2026-07-20','2026-09-01'),('Herbst','2026-10-17','2026-10-31'),
('Ostern','2027-03-22','2027-04-03'),('Pfingsten','2027-05-18','2027-05-18'),('Sommer','2027-07-19','2027-08-31'),('Herbst','2027-10-23','2027-11-06'),
('Ostern','2028-04-10','2028-04-22'),('Sommer','2028-07-10','2028-08-22'),('Herbst','2028-10-23','2028-11-04'),
('Ostern','2029-03-26','2029-04-07'),('Pfingsten','2029-05-22','2029-05-22'),('Sommer','2029-07-02','2029-08-14'),('Herbst','2029-10-15','2029-10-27'),('Ostern','2030-04-15','2030-04-27')]+[('Weihnachten',a,b) for a,b in CHRISTMAS]
KMK_URL='https://www.kmk.org/service/ferienregelung/ferienkalender.html'
class HolidayLinks(HTMLParser):
    def __init__(self): super().__init__(convert_charrefs=True); self.href=None; self.label=[]; self.links=[]
    def handle_starttag(self,tag,attrs):
        if tag=='a': self.href=dict(attrs).get('href'); self.label=[]
    def handle_data(self,data):
        if self.href: self.label.append(data)
    def handle_endtag(self,tag):
        if tag=='a' and self.href:
            label=' '.join(self.label).lower()
            if 'nordrhein-westfalen' in label and ('ics' in label or 'kalender' in label): self.links.append(urljoin(KMK_URL,self.href))
            self.href=None

def check_school_url(url):
    source=urlparse(url)
    if (source.scheme!='https' or source.hostname not in ('www.kmk.org','kmk.org')
            or source.username is not None or source.password is not None
            or source.port not in (None,443)):
        raise ValueError('Unzulässige Ferienquelle')

def fetch_school(url):
    from urllib.request import build_opener, HTTPRedirectHandler

    class SchoolRedirect(HTTPRedirectHandler):
        def redirect_request(self, req, fp, code, msg, headers, newurl):
            check_school_url(newurl)
            return super().redirect_request(req,fp,code,msg,headers,newurl)

    check_school_url(url)
    opener=build_opener(SchoolRedirect())
    with opener.open(URLRequest(url,headers={'User-Agent':'Stunden-Manager/1.0'}),timeout=12) as res:
        check_school_url(res.geturl())
        raw=res.read(2_000_001)
    if len(raw)>2_000_000: raise ValueError('Ferienkalender zu groß')
    return raw.decode('utf-8-sig')
def parse_school_ics(raw):
    if 'BEGIN:VCALENDAR' not in raw: raise ValueError('Kein Kalenderformat')
    raw=re.sub(r'\r?\n[ \t]','',raw); result=[]
    for event in re.findall(r'BEGIN:VEVENT\s*(.*?)END:VEVENT',raw,re.S):
        fields={}
        for line in event.splitlines():
            if ':' in line:
                key,val=line.split(':',1); fields[key.split(';')[0]]=val.strip()
        label=fields.get('SUMMARY','').lower()
        name=next((v for k,v in [('weihnacht','Weihnachten'),('oster','Ostern'),('pfingst','Pfingsten'),('sommer','Sommer'),('herbst','Herbst'),('winter','Winter'),('himmelfahrt','Himmelfahrt'),('frühjahr','Ostern')] if k in label),None)
        if not name: continue
        a=datetime.strptime(fields['DTSTART'][:8],'%Y%m%d').date()
        b=datetime.strptime(fields['DTEND'][:8],'%Y%m%d').date()-timedelta(days=1) if 'DTEND' in fields else a
        if not 0<=(b-a).days<=100: raise ValueError('Unplausibler Ferienzeitraum')
        result.append((name,a.isoformat(),b.isoformat()))
    if not result or len({n for n,_,_ in result})<3: raise ValueError('Keine vollständigen erkennbaren Ferientermine')
    return result

def school_holidays():
    with db() as c: cached=[tuple(r) for r in c.execute('SELECT name,start,end FROM school_holidays')]
    # The official feed supersedes bundled dates for the same holiday and starting year.
    keys={(n,a[:4]) for n,a,b in cached}
    return sorted([r for r in FERIEN if (r[0],r[1][:4]) not in keys]+cached,key=lambda x:x[1])
def school_status():
    with db() as c: row=c.execute('SELECT * FROM school_sync WHERE id=1').fetchone()
    return dict(row) if row else {}
def refresh_school():
    now=datetime.now(ZoneInfo('Europe/Berlin')).strftime('%d.%m.%Y %H:%M')
    try:
        parser=HolidayLinks(); parser.feed(fetch_school(KMK_URL))
        if not parser.links: raise ValueError('NRW-Kalenderlink nicht gefunden')
        dates=[]
        for url in dict.fromkeys(parser.links): dates.extend(parse_school_ics(fetch_school(url)))
        with db() as c:
            for n,a,b in dates:
                c.execute('DELETE FROM school_holidays WHERE name=? AND substr(start,1,4)=?',(n,a[:4]))
                c.execute('INSERT INTO school_holidays VALUES(?,?,?)',(n,a,b))
            c.execute('INSERT INTO school_sync VALUES(1,?,?,NULL) ON CONFLICT(id) DO UPDATE SET success=excluded.success,attempt=excluded.attempt,error=NULL',(now,now))
        return True
    except Exception as exc:
        _sm_log.report('school-refresh',exc)
        with db() as c: c.execute('INSERT INTO school_sync VALUES(1,NULL,?,?) ON CONFLICT(id) DO UPDATE SET attempt=excluded.attempt,error=excluded.error',(now,str(exc)[:300]))
        return False

def school_complete(year):
    entries=school_holidays()
    return all(any(n==name and a[:4]==str(y) for n,a,b in entries) for name,y in [('Weihnachten',year-1),('Weihnachten',year),('Ostern',year),('Sommer',year),('Herbst',year)])
@app.post('/ferien-aktualisieren')
def update_school(r:Request,csrf:str=Form(...),year:int=Form(...)):
    s=session(r)
    if not s or not secrets.compare_digest(csrf,s['csrf']): return PlainTextResponse('Ungültige Anfrage',403)
    if not 2000<=year<=2100:return PlainTextResponse('Ungültiges Jahr',400)
    ok=refresh_school()
    return settings_page(s,"Ferientermine aktualisiert." if ok else "Ferienabruf fehlgeschlagen. Gespeicherte Daten bleiben erhalten.",year=year)



def suggestions(uid,year):
    """Suggest complete workweeks around holidays and special days."""
    all_rows={
        d:(v,h,saved)
        for y in (year-1,year,year+1)
        for d,v,h,saved in day_rows(uid,y)
    }
    rows={d:item for d,item in all_rows.items() if d.year==year}
    existing_vac={
        d for d,(v,h,saved) in all_rows.items()
        if v['code']=='U' and d.weekday()<5 and not h
    }

    rule=rules(uid,year)
    special_days={
        d for d,name in vacation_proposals(year,rule).items()
        if name=='Rosenmontag' or name.startswith('Brückentag nach ')
    }
    holidays={d for d,(v,h,saved) in all_rows.items() if h}
    triggers=holidays|special_days
    candidates={}

    def is_day_off(d):
        if d.weekday()>=5:
            return True
        row=all_rows.get(d)
        if row:
            v,h,saved=row
            return bool(h) or v['code'] in ('F','X','U')
        return False

    for start in sorted(d for d in rows if d.weekday()==0):
        for weeks in range(1,4):
            end=start+timedelta(days=7*(weeks-1)+4)
            if end.year!=year:
                continue

            leave_days=[]
            valid=True

            for wi in range(weeks):
                monday=start+timedelta(days=7*wi)
                week=[monday+timedelta(days=i) for i in range(5)]

                if not any(d in triggers for d in week):
                    valid=False
                    break

                for d in week:
                    if d not in rows:
                        valid=False
                        break
                    v,h,saved=rows[d]
                    code=v['code']

                    if code in ('K','SW','A','KK') or v.get('extra',0) or v.get('lfz',''):
                        valid=False
                        break
                    if code not in ('','F','X','U'):
                        valid=False
                        break

                    # Gespeicherte Arbeitstage niemals als Urlaub vorschlagen.
                    # Nicht gespeicherte Sollstunden bleiben weiterhin erlaubt.
                    if saved and code not in ('F','X','U'):
                        valid=False
                        break

                    if h or code in ('F','X','U'):
                        continue
                    leave_days.append(d)

                if not valid:
                    break

            if not valid or not leave_days:
                continue

            free_start=start
            cursor=start-timedelta(days=1)
            while is_day_off(cursor):
                free_start=cursor
                cursor-=timedelta(days=1)

            free_end=end
            cursor=end+timedelta(days=1)
            while is_day_off(cursor):
                free_end=cursor
                cursor+=timedelta(days=1)

            # Existing leave is allowed only if a legal holiday
            # lies between it and the proposed additional leave.
            separated=True
            for old_day in existing_vac:
                if not free_start<=old_day<=free_end:
                    continue
                nearest=min(leave_days,key=lambda d:abs((d-old_day).days))
                lo,hi=sorted((old_day,nearest))
                if not any(lo<h<hi for h in holidays):
                    separated=False
                    break

            if not separated:
                continue

            free_days=(free_end-free_start).days+1
            key=tuple(leave_days)
            previous=candidates.get(key)
            if previous is None or free_days>previous[3]:
                candidates[key]=(start,end,weeks,free_days)

    return sorted(
        candidates.items(),
        key=lambda x:(-x[1][3]/len(x[0]),-x[1][3],-x[1][2],x[1][0])
    )[:20]







def proposal_calendar(uid,start,weeks,proposed_days):
    return _sm_ui.proposal_calendar(uid, start, weeks, proposed_days, day_rows=day_rows, html=html, timedelta=timedelta)


def planning_page(s,year):
    return _sm_ui.planning_page(s, year, budget_table=budget_table, date=date, decdays=decdays, hidden=hidden, new_deficits=new_deficits, page=page, proposal_calendar=proposal_calendar, school_complete=school_complete, school_holidays=school_holidays, soka_detail=soka_detail, suggestions=suggestions, vacation_config=vacation_config, vacation_days=vacation_days, vacation_ledger=vacation_ledger, vacation_section=vacation_section, yearnav=yearnav)
def confirm_vacation(s,year,days,action):
    return _sm_ui.confirm_vacation(s, year, days, action, MONTHS=MONTHS, hidden=hidden, new_deficits=new_deficits, page=page, vacation_config=vacation_config, vacation_days=vacation_days)
@app.post('/urlaub-vorschlag')
def apply_suggestion(r:Request,csrf:str=Form(...),year:int=Form(...),days:list[str]=Form(default=[]),confirmed:str=Form('')):
    s=session(r)
    if not s or not secrets.compare_digest(csrf,s['csrf']): return PlainTextResponse('Ungültige Anfrage',403)
    if not 2000<=year<=2100:return PlainTextResponse('Ungültiges Jahr',400)
    allowed={tuple(d.isoformat() for d in ds) for ds,_ in suggestions(s['user_id'],year)}
    if tuple(days) not in allowed:return PlainTextResponse('Vorschlag nicht mehr verfügbar',400)
    ds=[date.fromisoformat(d) for d in days]
    if confirmed!='yes':
        warning=confirm_vacation(s,year,ds,'/urlaub-vorschlag')
        if warning:return warning
    with db() as c:
        # Schreibsperre verhindert Änderungen zwischen Prüfung und Eintragung.
        c.execute('BEGIN IMMEDIATE')
        placeholders=','.join('?' for _ in ds)
        occupied=c.execute(
            f'SELECT day FROM work_days WHERE user_id=? AND day IN ({placeholders})',
            (s['user_id'],*[d.isoformat() for d in ds])
        ).fetchall()

        if occupied:
            return PlainTextResponse(
                'Ein vorgeschlagener Tag wurde inzwischen gespeichert. '
                'Bitte Urlaubsplanung neu laden.',409
            )

        for d in ds:
            c.execute(
                'INSERT INTO work_days(user_id,day,minutes,code,extra,lfz) '
                "VALUES(?,?,0,'U',0,'')",
                (s['user_id'],d.isoformat())
            )
    return redirect(f'/urlaub?year={year}')
@app.post('/neues-jahr')
def new_year(r:Request,csrf:str=Form(...),year:int=Form(...)):
    s=session(r)
    if not s or not secrets.compare_digest(csrf,s['csrf']):return PlainTextResponse('Ungültige Anfrage',403)
    if not 2000<=year<2100:return PlainTextResponse('Ungültiges Jahr',400)
    uid=s['user_id']; cfg=config(uid,year); vc=vacation_config(uid,year); wc=winter_config(uid,year); rate=overtime_rate(uid,year)
    carry=vacation_carry(vc,vacation_days(uid,year))
    with db() as c:
        c.execute('INSERT OR IGNORE INTO year_config VALUES(?,?,?,?,?,?)',(uid,year+1,cfg['apr_cents'],cfg['apr_cents'],cfg['pension_cents'],cfg['doctor_minutes']))
        c.execute('INSERT OR IGNORE INTO vacation_config VALUES(?,?,?,?,0)',(uid,year+1,vc['allowance'],carry_storage(carry)))
        c.execute('INSERT OR IGNORE INTO winter_config VALUES(?,?,?,?)',(uid,year+1,wc['rate_cents'],wc['start_day']))
        if rate is not None:c.execute('INSERT OR IGNORE INTO overtime_config VALUES(?,?,?)',(uid,year+1,rate))
    with db() as c: c.execute('INSERT OR IGNORE INTO rules_config VALUES(?,?,?)',(uid,year+1,json.dumps(rules(uid,year))))
    # Preserve pre-existing manual balances; repeated preparation never overwrites them.
    financial=soka_ledger(uid,year)[-1]
    opening,pct,_=vacation_pay_config(uid,year)
    minimum,tjan,tapr,_,_=soka_config(uid,year)
    with db() as c:
        if financial['known']:
            c.execute('INSERT OR IGNORE INTO soka_transfer VALUES(?,?,?)',(uid,year+1,str(financial['transfer'])))
        c.execute('INSERT OR IGNORE INTO vacation_pay_config VALUES(?,?,NULL,?)',(uid,year+1,str(pct)))
        c.execute('INSERT OR IGNORE INTO soka_rates VALUES(?,?,?,?,?)',(uid,year+1,str(minimum),tapr if tapr is not None else tjan,tapr if tapr is not None else tjan))
    refresh_school()
    return redirect(f'/einstellungen?year={year+1}&saved=1')
def employment_section(s,year):
    uid=s['user_id']; vc=vacation_config(uid,year)
    with db() as c: periods=c.execute('SELECT id,start,end FROM vacation_unpaid_periods WHERE user_id=? AND start<=? AND end>=? ORDER BY start',(uid,f'{year}-12-31',f'{year}-01-01')).fetchall()
    extra='<hr><h3>Beschäftigungstage (SOKA-BAU)</h3><p class="muted">30 Tage je vollem Monat. Tariflicher Aufbau: 1 Tag je 10,3 Beschäftigungstage bei 35 Tagen Jahresanspruch, je 12 bei 30 Tagen. Andere eingestellte Jahresansprüche werden weiterhin anteilig geschätzt. Zusammenhängender vereinbarter unbezahlter Urlaub über 14 Kalendertage zählt nicht. Diese Angaben ändern ausschließlich die Urlaubsprognose, nicht die Stundenerfassung oder Lohnabzüge.</p>'
    extra+='<p>'+ ' · '.join(f'{MONTHS[m-1]}: {n}' for m,n in vc['employment_days'].items())+'</p>'
    for pid,start,end in periods:
        extra+=f'<form method="post" action="/soka-unbezahlt">{hidden(s,year)}<input type="hidden" name="delete_id" value="{pid}"><p>{html.escape(start)} bis {html.escape(end)} <button>Löschen</button></p></form>'
    extra+=f'<form method="post" action="/soka-unbezahlt">{hidden(s,year)}<label>Unbezahlter Urlaub von</label><input type="date" name="start" required><label>Bis einschließlich</label><input type="date" name="end" required><p><button>Zeitraum speichern</button></p></form>'
    return extra

@app.post('/soka-unbezahlt')
def save_unpaid_period(r:Request,csrf:str=Form(...),year:int=Form(...),start:str=Form(''),end:str=Form(''),delete_id:int=Form(0)):
    s=session(r)
    if not s or not secrets.compare_digest(csrf.encode(),s['csrf'].encode()):return PlainTextResponse('Ungültige Anfrage',403)
    try:
        if not 2000<=year<=2100:raise ValueError()
        if not delete_id:
            a=date.fromisoformat(start);b=date.fromisoformat(end)
            if not 2000<=a.year<=b.year<=2100 or a>b:raise ValueError()
    except ValueError:return PlainTextResponse('Ungültiger Zeitraum',400)
    with db() as c:
        if delete_id:c.execute('DELETE FROM vacation_unpaid_periods WHERE user_id=? AND id=?',(s['user_id'],delete_id))
        else:c.execute('INSERT OR IGNORE INTO vacation_unpaid_periods(user_id,start,end) VALUES(?,?,?)',(s['user_id'],str(a),str(b)))
    return redirect(f'/einstellungen?year={year}&saved=1')

def vacation_section(s,year):
    return _sm_ui.vacation_section(s, year, carry_input=carry_input, db=db, html=html, rules=rules, school_complete=school_complete, vacation_config=vacation_config, vacation_proposals=vacation_proposals)
@app.post('/urlaubswerte')
def save_vacation_config(r:Request,csrf:str=Form(...),year:int=Form(...),allowance:int=Form(...),carry:str=Form(...)):
    s=session(r)
    if not s or not secrets.compare_digest(csrf,s['csrf']): return PlainTextResponse('Ungültige Anfrage',403)
    if not 2000<=year<=2100 or not 0<=allowance<=366: return PlainTextResponse('Ungültige Urlaubswerte',400)
    try: carry=parse_carry(carry,vacation_config(s['user_id'],year)['carry'])
    except (ValueError,ZeroDivisionError): return PlainTextResponse('Ungültiger Urlaubsübertrag',400)
    with db() as c: c.execute('INSERT INTO vacation_config VALUES(?,?,?,?,0) ON CONFLICT(user_id,year) DO UPDATE SET allowance=excluded.allowance,carry=excluded.carry',(s['user_id'],year,allowance,carry_storage(carry)))
    return redirect(f'/einstellungen?year={year}&bereich=urlaub&saved=1#urlaubseinstellungen')
@app.post('/urlaubsplanung')
def apply_vacation(r:Request,csrf:str=Form(...),year:int=Form(...),days:list[str]=Form(default=[]),confirmed:str=Form('')):
    s=session(r)
    if not s or not secrets.compare_digest(csrf,s['csrf']): return PlainTextResponse('Ungültige Anfrage',403)
    if not 2000<=year<=2100: return PlainTextResponse('Ungültiges Jahr',400)
    allowed={d.isoformat():d for d in vacation_proposals(year,rules(s["user_id"],year))}
    if any(d not in allowed for d in days): return PlainTextResponse('Ungültiger Urlaubstag',400)
    cfg=vacation_config(s['user_id'],year)
    if confirmed!='yes':
        warning=confirm_vacation(s,year,[allowed[d] for d in days],'/urlaubsplanung')
        if warning:return warning
    with db() as c:
        c.execute('BEGIN IMMEDIATE')
        row=c.execute('SELECT applied FROM vacation_config WHERE user_id=? AND year=?',(s['user_id'],year)).fetchone()
        if row and row[0]: return redirect(f'/einstellungen?year={year}&saved=1')
        for iso in set(days): c.execute('INSERT OR IGNORE INTO work_days VALUES(?,?,?,?,?,?)',(s['user_id'],iso,0,'U',0,''))
        c.execute('INSERT INTO vacation_config VALUES(?,?,?,?,1) ON CONFLICT(user_id,year) DO UPDATE SET applied=1',(s['user_id'],year,cfg['allowance'],carry_storage(cfg['carry'])))
    return redirect(f'/urlaub?year={year}')

RULE_FIELDS=[('summer_start','Sommerbeginn (Monat)',1,12),('winter_start','Winterbeginn (Monat)',1,12),('summer_week','Sommer Mo–Do (h)',0,24),('summer_fri','Sommer Freitag (h)',0,24),('winter_week','Winter Mo–Do (h)',0,24),('winter_fri','Winter Freitag (h)',0,24),('raise_month','Lohnwechsel (Monat)',1,12),('bonus1_month','Sonderzahlung 1 (Monat, 0 = aus)',0,12),('bonus1_minutes','Sonderzahlung 1 (Stunden, erster Lohnsatz)',0,1000),('bonus2_month','Sonderzahlung 2 (Monat, 0 = aus)',0,12),('bonus2_minutes','Sonderzahlung 2 (Stunden, zweiter Lohnsatz)',0,1000),('lfz_days','Lohnfortzahlung (Kalendertage)',0,366),('winter_end','Wintergeld bis Monatsende (1–11, 0 = nur Dezember)',0,11),('calendar_sunday_pct','Sonntagszuschlag (%; bei Feiertag am Sonntag als Zeit)',0,1000),('calendar_holiday_pct','Feiertagszuschlag (% zusätzlich zum Grundlohn)',0,1000)]
HOUR_FIELDS={'summer_week','summer_fri','winter_week','winter_fri','bonus1_minutes','bonus2_minutes'}
OT_PRESET_FIELDS=(('ot_default_premium_bp','Überstundenzuschlag'),('ot_default_night_bp','Nachtzuschlag'),('ot_default_saturday_bp','Samstagszuschlag'))
@app.post('/berechnungswerte')
async def save_rules(r:Request):
    session_data=session(r); f=await r.form()
    if not session_data or not secrets.compare_digest(str(f.get('csrf','')),session_data['csrf']): return PlainTextResponse('Ungültige Anfrage',403)
    try:
        year=int(f['year']); assert 2000<=year<=2100
        scope=f.get('scope','legacy'); assert scope in ('worktime','vacation','general','overtime','legacy')
        changes={}
        for k,label,lo,hi in RULE_FIELDS:
            calendar=k.startswith('calendar_')
            if scope=='vacation' or (scope in ('worktime','general') and calendar) or (scope=='overtime' and not calendar): continue
            if scope=='legacy' and calendar and k not in f: continue
            if k in HOUR_FIELDS:
                n=Decimal(str(f[k]).replace(',','.'))*60
                if not n.is_finite() or n!=n.to_integral_value() or not lo*60<=n<=hi*60: raise ValueError(label)
                changes[k]=int(n)
            else:
                n=int(f[k]); assert lo<=n<=hi; changes[k]=n
        if scope in ('vacation','general','legacy'):
            for k in ('rose','bridge','christmas'): changes[k]=int(f.get(k)=='1')
        if scope=='overtime' or scope=='legacy' and 'calendar_sunday_pct' in f:
            changes['calendar_sfn_confirm']=int(f.get('calendar_sfn_confirm')=='1')
        if scope=='overtime':
            for k,label in OT_PRESET_FIELDS:
                changes[k]=_sm_ot.parse_option('0','0',f[k])[2]
            changes['ot_default_paid']=int(f.get('ot_default_paid')=='1')
    except (ValueError,KeyError,InvalidOperation,AssertionError,TypeError): return PlainTextResponse('Ungültige Berechnungswerte',400)
    uid=session_data['user_id']
    with db() as c:
        c.execute('BEGIN IMMEDIATE')
        row=c.execute('SELECT payload FROM rules_config WHERE user_id=? AND year<=? ORDER BY year DESC LIMIT 1',(uid,year)).fetchone()
        values={**RULE_DEFAULTS,**(json.loads(row[0]) if row else {}),**changes}
        c.execute('INSERT INTO rules_config VALUES(?,?,?) ON CONFLICT(user_id,year) DO UPDATE SET payload=excluded.payload',(uid,year,json.dumps(values)))
    if scope=='vacation': return redirect(f'/einstellungen?year={year}&bereich=urlaub&saved=1#urlaubseinstellungen')
    if scope=='overtime': return redirect(f'/einstellungen?year={year}&bereich=ueberstunden&saved=1#ueberstundeneinstellungen')
    return redirect(f'/einstellungen?year={year}&saved=1')
def rule_section(s,year):
    return _sm_ui.rule_section(s, year, HOUR_FIELDS=HOUR_FIELDS, RULE_FIELDS=RULE_FIELDS, fmt=fmt, hidden=hidden, rules=rules, OT_PRESET_FIELDS=OT_PRESET_FIELDS, overtime_rate=overtime_rate, Decimal=Decimal)
def telegram_send(token,chat,text):
    # Fixed API origin; no user-controlled URLs, no secrets in error messages.
    from urllib.request import build_opener, HTTPRedirectHandler, Request
    class NoRedirect(HTTPRedirectHandler):
        def redirect_request(self,*args,**kwargs): return None
    if not re.fullmatch(r'[0-9]{5,20}:[A-Za-z0-9_-]{20,100}',token) or not re.fullmatch(r'-?[0-9]{1,20}',chat): return False
    try:
        req=Request('https://api.telegram.org/bot'+token+'/sendMessage',data=json.dumps({'chat_id':chat,'text':text}).encode(),headers={'Content-Type':'application/json'},method='POST')
        with build_opener(NoRedirect()).open(req,timeout=8) as response:
            return json.loads(response.read(65536)).get('ok') is True
    except Exception as exc:
        _sm_log.report('telegram-send',exc)
        return False
def telegram_section(s,year):
    return _sm_ui.telegram_section(s, year, db=db, hidden=hidden, html=html)
@app.post('/telegram-config')
def telegram_config_save(r:Request,csrf:str=Form(...),year:int=Form(...),enabled:str=Form(''),token:str=Form(''),chat:str=Form(''),reminder:str=Form('19:00')):
    s=session(r)
    if not s or not secrets.compare_digest(csrf,s['csrf']): return PlainTextResponse('Ungültige Anfrage',403)
    if not re.fullmatch(r'(?:[01][0-9]|2[0-3]):[0-5][0-9]',reminder): return PlainTextResponse('Ungültige Erinnerungszeit',400)
    token=token.strip(); chat=chat.strip()
    with db() as c:
        old=c.execute('SELECT * FROM telegram_config WHERE id=1').fetchone()
        try:
            previous_token=_tg.decrypt(old['token']) if old else ''
        except _tg.TokenError:
            return PlainTextResponse('Telegram-Schlüssel oder gespeicherter Token ungültig.',503)
        token=token or previous_token
        if (token and not re.fullmatch(r'[0-9]{5,20}:[A-Za-z0-9_-]{20,100}',token)) or (chat and not re.fullmatch(r'-?[0-9]{1,20}',chat)) or (enabled=='1' and not (token and chat)):
            return PlainTextResponse('Bot-Token oder Chat-ID ungültig. Bitte zurückgehen und korrigieren.',400)
        active=int(enabled=='1'); changed=not old or (active,token,chat)!=(old['enabled'],previous_token,old['chat'])
        if changed:
            try:
                protected_token=_tg.encrypt(token)
            except _tg.TokenError:
                return PlainTextResponse('Telegram-Schlüssel oder Token ungültig.',503)
            c.execute('INSERT OR REPLACE INTO telegram_config VALUES(1,?,?,?,?)',(active,protected_token,chat,secrets.token_hex(16)))
            c.execute('DELETE FROM telegram_alerts')
            c.execute('DELETE FROM telegram_daily')
        c.execute('INSERT OR REPLACE INTO telegram_schedule VALUES(1,?)',(reminder,))
    return settings_page(s,'Telegram-Einstellungen gespeichert.',year=year)
@app.post('/telegram-test')
def telegram_test(r:Request,csrf:str=Form(...),year:int=Form(...)):
    s=session(r)
    if not s or not secrets.compare_digest(csrf,s['csrf']): return PlainTextResponse('Ungültige Anfrage',403)
    with db() as c: cfg=c.execute('SELECT * FROM telegram_config WHERE id=1').fetchone()
    try:
        ok=bool(cfg and telegram_send(_tg.decrypt(cfg['token']),cfg['chat'],'Stunden-Manager: Testnachricht erfolgreich.'))
    except _tg.TokenError as exc:
        _sm_log.report('telegram-test-key',exc)
        ok=False
    return settings_page(s,'Telegram-Testnachricht gesendet.' if ok else 'Telegram-Test fehlgeschlagen. Token, Chat-ID und Bot-Start prüfen.',200 if ok else 400,year=year)
def pap_metadata(raw):
    import xml.etree.ElementTree as ET
    if not raw or len(raw)>1024*1024: raise ValueError('Datei leer oder größer als 1 MB.')
    text=raw.decode('utf-8-sig')
    if re.search(r'<!\s*(DOCTYPE|ENTITY)',text,re.I): raise ValueError('DTD und XML-Entitäten sind nicht erlaubt.')
    root=ET.fromstring(text)
    match=re.fullmatch(r'Lohnsteuer(20[0-9]{2}|2100)',root.get('name',''))
    if root.tag!='PAP' or not match or any(root.find(k) is None for k in ('VARIABLES','CONSTANTS','METHODS')) or root.find('VARIABLES/INPUTS') is None or root.find('METHODS/MAIN') is None:
        raise ValueError('Kein unterstützter PAP-Lohnsteuer-XML-Aufbau.')
    return int(match.group(1)),hashlib.sha256(raw).hexdigest()
def payroll_archive_section(s,year):
    return _sm_ui.payroll_archive_section(s, year, db=db, hidden=hidden, html=html)
@app.post('/pap-upload')
def pap_upload(r:Request,csrf:str=Form(...),year:int=Form(...),pap:UploadFile=File(...)):
    s=session(r)
    if not s or not secrets.compare_digest(csrf,s['csrf']): return PlainTextResponse('Ungültige Anfrage',403)
    try:
        raw=pap.file.read(1024*1024+1)
        py,digest=pap_metadata(raw)
    except (ValueError,UnicodeError): return settings_page(s,'XML-Datei ungültig oder zu groß.',400,year)
    except Exception as exc:
        _sm_log.report('pap-upload',exc)
        return settings_page(s,'XML-Datei konnte nicht gelesen werden.',400,year)
    finally: pap.file.close()
    with db() as c: c.execute('INSERT OR IGNORE INTO payroll_pap_archive VALUES(?,?,?,?)',(py,digest,raw,datetime.now(ZoneInfo('Europe/Berlin')).isoformat()))
    return settings_page(s,f'PAP {py} archiviert; noch nicht für die Berechnung freigegeben.',year=year)
def snapshot_section(s,year):
    return _sm_ui.snapshot_section(s, year, Decimal=Decimal, Fraction=Fraction, ZoneInfo=ZoneInfo, carry_input=carry_input, date=date, datetime=datetime, db=db, decdays=decdays, hidden=hidden, html=html, money=money, monthrange=monthrange, opening_statement=opening_statement, soka_snapshots=soka_snapshots)

@app.post('/soka-stichtag')
def save_snapshot(r:Request,csrf:str=Form(...),year:int=Form(...),day:str=Form(...),days:str=Form(...),amount:str=Form(...)):
    s=session(r)
    if not s or not secrets.compare_digest(csrf,s['csrf']):return PlainTextResponse('Ungültige Anfrage',403)
    try:
        when=date.fromisoformat(day)
        if not 2000<=year<=2100 or not date(year-1,12,31)<=when<=date(year,12,31):raise ValueError()
        if when.day!=monthrange(when.year,when.month)[1]:return PlainTextResponse('Stichtag muss der letzte Kalendertag des Monats sein.',400)
        raw=days.strip().replace(',','.')
        if not re.fullmatch(r'[0-9]{1,3}(?:\.[0-9]{1,12})?',raw):raise ValueError()
        n=Fraction(raw)
        if not 0<=n<=366:raise ValueError()
        cents=decimal_money(amount)
    except (ValueError,InvalidOperation):return PlainTextResponse('Ungültiger Kontoauszug',400)
    with db() as c:c.execute('INSERT INTO soka_snapshots(user_id,day,days,cents,created) VALUES(?,?,?,?,?)',(s['user_id'],when.isoformat(),carry_storage(n),cents,datetime.now(ZoneInfo('Europe/Berlin')).isoformat()))
    return redirect(f'/einstellungen?year={year}&saved=1')

def soka_settings(s,year):
    body=_sm_ui.soka_settings(s, year, Decimal=Decimal, MONTHS=MONTHS, ZoneInfo=ZoneInfo, date=date, datetime=datetime, db=db, has_prior_statement=has_prior_statement, hidden=hidden, money=money, opts=opts, soka_config=soka_config, vacation_pay_config=vacation_pay_config)
    return body.replace('</section>',employment_section(s,year)+'</section>',1)

@app.post('/soka-werte')
def save_soka(r:Request,csrf:str=Form(...),year:int=Form(...),rate:str=Form(...),minimum:str=Form(...),jan:str=Form(''),apr:str=Form(''),opening:str=Form('')):
    s=session(r)
    if not s or not secrets.compare_digest(csrf,s['csrf']):return PlainTextResponse('Ungültige Anfrage',403)
    try:
        if not 2000<=year<=2100:raise ValueError()
        a,b=[Decimal(x.replace(',','.')) for x in (rate,minimum)]
        if not all(x.is_finite() and 0<=x<=30 for x in (a,b)):raise ValueError()
        j,k,o=[decimal_money(x) if x.strip() else None for x in (jan,apr,opening)]
    except (ValueError,InvalidOperation):return PlainTextResponse('Ungültige SOKA-Werte',400)
    with db() as c:
        c.execute('INSERT OR REPLACE INTO soka_rates VALUES(?,?,?,?,?)',(s['user_id'],year,str(b),j,k))
        c.execute('INSERT OR REPLACE INTO vacation_pay_config VALUES(?,?,?,?)',(s['user_id'],year,o,str(a)))
    return redirect(f'/einstellungen?year={year}&saved=1')

@app.post('/soka-monat')
def save_soka_month(r:Request,csrf:str=Form(...),year:int=Form(...),month:int=Form(...),gross:str=Form(''),tariff:str=Form('')):
    s=session(r)
    if not s or not secrets.compare_digest(csrf,s['csrf']):return PlainTextResponse('Ungültige Anfrage',403)
    try:
        if not 2000<=year<=2100 or not 1<=month<=12:raise ValueError()
        g,t=[decimal_money(x) if x.strip() else None for x in (gross,tariff)]
    except (ValueError,InvalidOperation):return PlainTextResponse('Ungültige Monatswerte',400)
    with db() as c:
        c.execute('DELETE FROM soka_month WHERE user_id=? AND year=? AND month=?',(s['user_id'],year,month))
        if g is not None or t is not None:c.execute('INSERT INTO soka_month VALUES(?,?,?,?,?)',(s['user_id'],year,month,g,t))
    return redirect(f'/einstellungen?year={year}&saved=1')

@app.post('/soka-frist')
def save_soka_deadline(r:Request,csrf:str=Form(...),year:int=Form(...),origin:int=Form(...),kind:str=Form(...),amount:str=Form(...)):
    s=session(r)
    if not s or not secrets.compare_digest(csrf,s['csrf']):return PlainTextResponse('Ungültige Anfrage',403)
    try:
        if not 2000<=year<=2100 or not 2000<=origin<=2100 or kind not in ('regular','seasonal','sickness'):raise ValueError()
        cents=decimal_money(amount)
    except (ValueError,InvalidOperation):return PlainTextResponse('Ungültige Frist',400)
    with db() as c:
        if cents:c.execute('INSERT OR REPLACE INTO soka_deadlines VALUES(?,?,?,?)',(s['user_id'],origin,kind,cents))
        else:c.execute('DELETE FROM soka_deadlines WHERE user_id=? AND origin=? AND kind=?',(s['user_id'],origin,kind))
    return redirect(f'/einstellungen?year={year}&saved=1')

PASSWORD_MIN_LENGTH=15

def settings_page(s,message='',status=200,year=None,section=''):
    return _sm_ui.settings_page(s, message, status, year, section=section, password_min_length=PASSWORD_MIN_LENGTH, rules=rules, DB=DB, Decimal=Decimal, KMK_URL=KMK_URL, ZoneInfo=ZoneInfo, carry_input=carry_input, config=config, datetime=datetime, fmt=fmt, hidden=hidden, html=html, json=json, kug_section=kug_section, overtime_rate=overtime_rate, page=page, payroll_archive_section=payroll_archive_section, rule_section=rule_section, school_status=school_status, snapshot_section=snapshot_section, soka_settings=soka_settings, telegram_section=telegram_section, time=time, vacation_config=vacation_config, winter_config=winter_config, yearnav=yearnav)
@app.post('/passwort')
def password_change(r:Request,csrf:str=Form(...),current:str=Form(...),new:str=Form(...),confirm:str=Form(...)):
    s=session(r)
    if not s or not secrets.compare_digest(csrf,s['csrf']): return PlainTextResponse('Ungültige Anfrage',403)
    if not PASSWORD_MIN_LENGTH<=len(new)<=256:
        return settings_page(s,f'Das neue Passwort muss {PASSWORD_MIN_LENGTH} bis 256 Zeichen lang sein.',400)
    if len(current)>256 or new!=confirm:
        return settings_page(s,'Passwörter ungültig oder unterschiedlich.',400)
    with db() as c:
        u=c.execute('SELECT password_hash FROM users WHERE id=?',(s['user_id'],)).fetchone()
        try: valid=bool(u and PH.verify(u[0],current))
        except (VerificationError,ValueError): valid=False
        if not valid: return settings_page(s,'Aktuelles Passwort falsch.',400)
        changed=c.execute('UPDATE users SET password_hash=? WHERE id=? AND password_hash=?',
                          (PH.hash(new),s['user_id'],u[0]))
        if changed.rowcount!=1:
            return settings_page(s,'Das Passwort wurde inzwischen geändert.',409)
        c.execute('DELETE FROM sessions WHERE user_id=? AND token_hash<>?',(s['user_id'],s['token_hash']))
    return settings_page(s,'Passwort geändert.')
from decimal import ROUND_DOWN, ROUND_UP, ROUND_HALF_UP, localcontext
class BigDecimal(Decimal):
    ROUND_DOWN=ROUND_DOWN
    ROUND_UP=ROUND_UP
    @staticmethod
    def valueOf(x): return BigDecimal(str(x))
    def add(self,x): return BigDecimal(self+x)
    def subtract(self,x): return BigDecimal(self-x)
    def multiply(self,x): return BigDecimal(self*x)
    def divide(self,x,scale=None,mode=ROUND_DOWN):
        v=self/x
        return BigDecimal(v if scale is None else v.quantize(Decimal(1).scaleb(-scale),rounding=mode))
    def setScale(self,n,mode): return BigDecimal(self.quantize(Decimal(1).scaleb(-n),rounding=mode))
    def compareTo(self,x): return (self>x)-(self<x)
    def longValue(self): return int(self)
BigDecimal.ZERO=BigDecimal(0)
BigDecimal.ONE=BigDecimal(1)

def pap2026(**inputs):
    af = inputs.get('af', 1)
    AJAHR = inputs.get('AJAHR', 0)
    ALTER1 = inputs.get('ALTER1', 0)
    ALV = inputs.get('ALV', 0)
    f = inputs.get('f', 1.0)
    JFREIB = BigDecimal(inputs.get('JFREIB', BigDecimal.ZERO))
    JHINZU = BigDecimal(inputs.get('JHINZU', BigDecimal.ZERO))
    JRE4 = BigDecimal(inputs.get('JRE4', BigDecimal.ZERO))
    JRE4ENT = BigDecimal(inputs.get('JRE4ENT', BigDecimal.ZERO))
    JVBEZ = BigDecimal(inputs.get('JVBEZ', BigDecimal.ZERO))
    KRV = inputs.get('KRV', 0)
    KVZ = BigDecimal(inputs.get('KVZ', BigDecimal.ZERO))
    LZZ = inputs.get('LZZ', 1)
    LZZFREIB = BigDecimal(inputs.get('LZZFREIB', BigDecimal.ZERO))
    LZZHINZU = BigDecimal(inputs.get('LZZHINZU', BigDecimal.ZERO))
    MBV = BigDecimal(inputs.get('MBV', BigDecimal.ZERO))
    PKPV = BigDecimal(inputs.get('PKPV', BigDecimal.ZERO))
    PKPVAGZ = BigDecimal(inputs.get('PKPVAGZ', BigDecimal.ZERO))
    PKV = inputs.get('PKV', 0)
    PVA = BigDecimal(inputs.get('PVA', BigDecimal.ZERO))
    PVS = inputs.get('PVS', 0)
    PVZ = inputs.get('PVZ', 0)
    R = inputs.get('R', 0)
    RE4 = BigDecimal(inputs.get('RE4', BigDecimal.ZERO))
    SONSTB = BigDecimal(inputs.get('SONSTB', BigDecimal.ZERO))
    SONSTENT = BigDecimal(inputs.get('SONSTENT', BigDecimal.ZERO))
    STERBE = BigDecimal(inputs.get('STERBE', BigDecimal.ZERO))
    STKL = inputs.get('STKL', 1)
    VBEZ = BigDecimal(inputs.get('VBEZ', BigDecimal.ZERO))
    VBEZM = BigDecimal(inputs.get('VBEZM', BigDecimal.ZERO))
    VBEZS = BigDecimal(inputs.get('VBEZS', BigDecimal.ZERO))
    VBS = BigDecimal(inputs.get('VBS', BigDecimal.ZERO))
    VJAHR = inputs.get('VJAHR', 0)
    ZKF = BigDecimal(inputs.get('ZKF', BigDecimal.ZERO))
    ZMVB = inputs.get('ZMVB', 0)
    ALTE = BigDecimal.ZERO
    ANP = BigDecimal.ZERO
    ANTEIL1 = BigDecimal.ZERO
    AVSATZAN = BigDecimal.ZERO
    BBGKVPV = BigDecimal.ZERO
    BBGRVALV = BigDecimal.ZERO
    BMG = BigDecimal.ZERO
    DIFF = BigDecimal.ZERO
    EFA = BigDecimal.ZERO
    FVB = BigDecimal.ZERO
    FVBSO = BigDecimal.ZERO
    FVBZ = BigDecimal.ZERO
    FVBZSO = BigDecimal.ZERO
    GFB = BigDecimal.ZERO
    HBALTE = BigDecimal.ZERO
    HFVB = BigDecimal.ZERO
    HFVBZ = BigDecimal.ZERO
    HFVBZSO = BigDecimal.ZERO
    HOCH = BigDecimal.ZERO
    J = 0
    JBMG = BigDecimal.ZERO
    JLFREIB = BigDecimal.ZERO
    JLHINZU = BigDecimal.ZERO
    JW = BigDecimal.ZERO
    K = 0
    KFB = BigDecimal.ZERO
    KVSATZAN = BigDecimal.ZERO
    KZTAB = 0
    LSTJAHR = BigDecimal.ZERO
    LSTOSO = BigDecimal.ZERO
    LSTSO = BigDecimal.ZERO
    MIST = BigDecimal.ZERO
    PKPVAGZJ = BigDecimal.ZERO
    PVSATZAN = BigDecimal.ZERO
    RVSATZAN = BigDecimal.ZERO
    RW = BigDecimal.ZERO
    SAP = BigDecimal.ZERO
    SOLZFREI = BigDecimal.ZERO
    SOLZJ = BigDecimal.ZERO
    SOLZMIN = BigDecimal.ZERO
    SOLZSBMG = BigDecimal.ZERO
    SOLZSZVE = BigDecimal.ZERO
    ST = BigDecimal.ZERO
    ST1 = BigDecimal.ZERO
    ST2 = BigDecimal.ZERO
    VBEZB = BigDecimal.ZERO
    VBEZBSO = BigDecimal.ZERO
    VERGL = BigDecimal.ZERO
    VSPHB = BigDecimal.ZERO
    VSP = BigDecimal.ZERO
    VSPN = BigDecimal.ZERO
    VSPALV = BigDecimal.ZERO
    VSPKVPV = BigDecimal.ZERO
    VSPR = BigDecimal.ZERO
    W1STKL5 = BigDecimal.ZERO
    W2STKL5 = BigDecimal.ZERO
    W3STKL5 = BigDecimal.ZERO
    X = BigDecimal.ZERO
    Y = BigDecimal.ZERO
    ZRE4 = BigDecimal.ZERO
    ZRE4J = BigDecimal.ZERO
    ZRE4VP = BigDecimal.ZERO
    ZRE4VPR = BigDecimal.ZERO
    ZTABFB = BigDecimal.ZERO
    ZVBEZ = BigDecimal.ZERO
    ZVBEZJ = BigDecimal.ZERO
    ZVE = BigDecimal.ZERO
    ZX = BigDecimal.ZERO
    ZZX = BigDecimal.ZERO
    BK = BigDecimal.ZERO
    BKS = BigDecimal.ZERO
    LSTLZZ = BigDecimal.ZERO
    SOLZLZZ = BigDecimal.ZERO
    SOLZS = BigDecimal.ZERO
    STS = BigDecimal.ZERO
    VFRB = BigDecimal.ZERO
    VFRBS1 = BigDecimal.ZERO
    VFRBS2 = BigDecimal.ZERO
    WVFRB = BigDecimal.ZERO
    WVFRBO = BigDecimal.ZERO
    WVFRBM = BigDecimal.ZERO
    TAB1 = [BigDecimal.ZERO, BigDecimal.valueOf( 0.4), BigDecimal.valueOf( 0.384), BigDecimal.valueOf( 0.368), BigDecimal.valueOf( 0.352), BigDecimal.valueOf( 0.336), BigDecimal.valueOf( 0.32), BigDecimal.valueOf( 0.304), BigDecimal.valueOf( 0.288), BigDecimal.valueOf( 0.272), BigDecimal.valueOf( 0.256), BigDecimal.valueOf( 0.24), BigDecimal.valueOf( 0.224), BigDecimal.valueOf( 0.208), BigDecimal.valueOf( 0.192), BigDecimal.valueOf( 0.176), BigDecimal.valueOf( 0.16), BigDecimal.valueOf( 0.152), BigDecimal.valueOf( 0.144), BigDecimal.valueOf( 0.14), BigDecimal.valueOf( 0.136), BigDecimal.valueOf( 0.132), BigDecimal.valueOf( 0.128), BigDecimal.valueOf( 0.124), BigDecimal.valueOf( 0.12), BigDecimal.valueOf( 0.116), BigDecimal.valueOf( 0.112), BigDecimal.valueOf( 0.108), BigDecimal.valueOf( 0.104), BigDecimal.valueOf( 0.1), BigDecimal.valueOf( 0.096), BigDecimal.valueOf( 0.092), BigDecimal.valueOf( 0.088), BigDecimal.valueOf( 0.084), BigDecimal.valueOf( 0.08), BigDecimal.valueOf( 0.076), BigDecimal.valueOf( 0.072), BigDecimal.valueOf( 0.068), BigDecimal.valueOf( 0.064), BigDecimal.valueOf( 0.06), BigDecimal.valueOf( 0.056), BigDecimal.valueOf( 0.052), BigDecimal.valueOf( 0.048), BigDecimal.valueOf( 0.044), BigDecimal.valueOf( 0.04), BigDecimal.valueOf( 0.036), BigDecimal.valueOf( 0.032), BigDecimal.valueOf( 0.028), BigDecimal.valueOf( 0.024), BigDecimal.valueOf( 0.02), BigDecimal.valueOf( 0.016), BigDecimal.valueOf( 0.012), BigDecimal.valueOf( 0.008), BigDecimal.valueOf( 0.004), BigDecimal.valueOf( 0)]
    TAB2 = [BigDecimal.ZERO, BigDecimal.valueOf( 3000), BigDecimal.valueOf( 2880), BigDecimal.valueOf( 2760), BigDecimal.valueOf( 2640), BigDecimal.valueOf( 2520), BigDecimal.valueOf( 2400), BigDecimal.valueOf( 2280), BigDecimal.valueOf( 2160), BigDecimal.valueOf( 2040), BigDecimal.valueOf( 1920), BigDecimal.valueOf( 1800), BigDecimal.valueOf( 1680), BigDecimal.valueOf( 1560), BigDecimal.valueOf( 1440), BigDecimal.valueOf( 1320), BigDecimal.valueOf( 1200), BigDecimal.valueOf( 1140), BigDecimal.valueOf( 1080), BigDecimal.valueOf( 1050), BigDecimal.valueOf( 1020), BigDecimal.valueOf( 990), BigDecimal.valueOf( 960), BigDecimal.valueOf( 930), BigDecimal.valueOf( 900), BigDecimal.valueOf( 870), BigDecimal.valueOf( 840), BigDecimal.valueOf( 810), BigDecimal.valueOf( 780), BigDecimal.valueOf( 750), BigDecimal.valueOf( 720), BigDecimal.valueOf( 690), BigDecimal.valueOf( 660), BigDecimal.valueOf( 630), BigDecimal.valueOf( 600), BigDecimal.valueOf( 570), BigDecimal.valueOf( 540), BigDecimal.valueOf( 510), BigDecimal.valueOf( 480), BigDecimal.valueOf( 450), BigDecimal.valueOf( 420), BigDecimal.valueOf( 390), BigDecimal.valueOf( 360), BigDecimal.valueOf( 330), BigDecimal.valueOf( 300), BigDecimal.valueOf( 270), BigDecimal.valueOf( 240), BigDecimal.valueOf( 210), BigDecimal.valueOf( 180), BigDecimal.valueOf( 150), BigDecimal.valueOf( 120), BigDecimal.valueOf( 90), BigDecimal.valueOf( 60), BigDecimal.valueOf( 30), BigDecimal.valueOf( 0) ]
    TAB3 = [BigDecimal.ZERO, BigDecimal.valueOf( 900), BigDecimal.valueOf( 864), BigDecimal.valueOf( 828), BigDecimal.valueOf( 792), BigDecimal.valueOf( 756), BigDecimal.valueOf( 720), BigDecimal.valueOf( 684), BigDecimal.valueOf( 648), BigDecimal.valueOf( 612), BigDecimal.valueOf( 576), BigDecimal.valueOf( 540), BigDecimal.valueOf( 504), BigDecimal.valueOf( 468), BigDecimal.valueOf( 432), BigDecimal.valueOf( 396), BigDecimal.valueOf( 360), BigDecimal.valueOf( 342), BigDecimal.valueOf( 324), BigDecimal.valueOf( 315), BigDecimal.valueOf( 306), BigDecimal.valueOf( 297), BigDecimal.valueOf( 288), BigDecimal.valueOf( 279), BigDecimal.valueOf( 270), BigDecimal.valueOf( 261), BigDecimal.valueOf( 252), BigDecimal.valueOf( 243), BigDecimal.valueOf( 234), BigDecimal.valueOf( 225), BigDecimal.valueOf( 216), BigDecimal.valueOf( 207), BigDecimal.valueOf( 198), BigDecimal.valueOf( 189), BigDecimal.valueOf( 180), BigDecimal.valueOf( 171), BigDecimal.valueOf( 162), BigDecimal.valueOf( 153), BigDecimal.valueOf( 144), BigDecimal.valueOf( 135), BigDecimal.valueOf( 126), BigDecimal.valueOf( 117), BigDecimal.valueOf( 108), BigDecimal.valueOf( 99), BigDecimal.valueOf( 90), BigDecimal.valueOf( 81), BigDecimal.valueOf( 72), BigDecimal.valueOf( 63), BigDecimal.valueOf( 54), BigDecimal.valueOf( 45), BigDecimal.valueOf( 36), BigDecimal.valueOf( 27), BigDecimal.valueOf( 18), BigDecimal.valueOf( 9), BigDecimal.valueOf( 0)]
    TAB4 = [BigDecimal.ZERO, BigDecimal.valueOf( 0.4), BigDecimal.valueOf( 0.384), BigDecimal.valueOf( 0.368), BigDecimal.valueOf( 0.352), BigDecimal.valueOf( 0.336), BigDecimal.valueOf( 0.32), BigDecimal.valueOf( 0.304), BigDecimal.valueOf( 0.288), BigDecimal.valueOf( 0.272), BigDecimal.valueOf( 0.256), BigDecimal.valueOf( 0.24), BigDecimal.valueOf( 0.224), BigDecimal.valueOf( 0.208), BigDecimal.valueOf( 0.192), BigDecimal.valueOf( 0.176), BigDecimal.valueOf( 0.16), BigDecimal.valueOf( 0.152), BigDecimal.valueOf( 0.144), BigDecimal.valueOf( 0.14), BigDecimal.valueOf( 0.136), BigDecimal.valueOf( 0.132), BigDecimal.valueOf( 0.128), BigDecimal.valueOf( 0.124), BigDecimal.valueOf( 0.12), BigDecimal.valueOf( 0.116), BigDecimal.valueOf( 0.112), BigDecimal.valueOf( 0.108), BigDecimal.valueOf( 0.104), BigDecimal.valueOf( 0.1), BigDecimal.valueOf( 0.096), BigDecimal.valueOf( 0.092), BigDecimal.valueOf( 0.088), BigDecimal.valueOf( 0.084), BigDecimal.valueOf( 0.08), BigDecimal.valueOf( 0.076), BigDecimal.valueOf( 0.072), BigDecimal.valueOf( 0.068), BigDecimal.valueOf( 0.064), BigDecimal.valueOf( 0.06), BigDecimal.valueOf( 0.056), BigDecimal.valueOf( 0.052), BigDecimal.valueOf( 0.048), BigDecimal.valueOf( 0.044), BigDecimal.valueOf( 0.04), BigDecimal.valueOf( 0.036), BigDecimal.valueOf( 0.032), BigDecimal.valueOf( 0.028), BigDecimal.valueOf( 0.024), BigDecimal.valueOf( 0.02), BigDecimal.valueOf( 0.016), BigDecimal.valueOf( 0.012), BigDecimal.valueOf( 0.008), BigDecimal.valueOf( 0.004), BigDecimal.valueOf( 0)]
    TAB5 = [BigDecimal.ZERO, BigDecimal.valueOf( 1900), BigDecimal.valueOf( 1824), BigDecimal.valueOf( 1748), BigDecimal.valueOf( 1672), BigDecimal.valueOf( 1596), BigDecimal.valueOf( 1520), BigDecimal.valueOf( 1444), BigDecimal.valueOf( 1368), BigDecimal.valueOf( 1292), BigDecimal.valueOf( 1216), BigDecimal.valueOf( 1140), BigDecimal.valueOf( 1064), BigDecimal.valueOf( 988), BigDecimal.valueOf( 912), BigDecimal.valueOf( 836), BigDecimal.valueOf( 760), BigDecimal.valueOf( 722), BigDecimal.valueOf( 684), BigDecimal.valueOf( 665), BigDecimal.valueOf( 646), BigDecimal.valueOf( 627), BigDecimal.valueOf( 608), BigDecimal.valueOf( 589), BigDecimal.valueOf( 570), BigDecimal.valueOf( 551), BigDecimal.valueOf( 532), BigDecimal.valueOf( 513), BigDecimal.valueOf( 494), BigDecimal.valueOf( 475), BigDecimal.valueOf( 456), BigDecimal.valueOf( 437), BigDecimal.valueOf( 418), BigDecimal.valueOf( 399), BigDecimal.valueOf( 380), BigDecimal.valueOf( 361), BigDecimal.valueOf( 342), BigDecimal.valueOf( 323), BigDecimal.valueOf( 304), BigDecimal.valueOf( 285), BigDecimal.valueOf( 266), BigDecimal.valueOf( 247), BigDecimal.valueOf( 228), BigDecimal.valueOf( 209), BigDecimal.valueOf( 190), BigDecimal.valueOf( 171), BigDecimal.valueOf( 152), BigDecimal.valueOf( 133), BigDecimal.valueOf( 114), BigDecimal.valueOf( 95), BigDecimal.valueOf( 76), BigDecimal.valueOf( 57), BigDecimal.valueOf( 38), BigDecimal.valueOf( 19), BigDecimal.valueOf( 0)]
    ZAHL1 = BigDecimal.ONE
    ZAHL2 = BigDecimal.valueOf(2)
    ZAHL5 = BigDecimal.valueOf(5)
    ZAHL7 = BigDecimal.valueOf(7)
    ZAHL12 = BigDecimal.valueOf(12)
    ZAHL100 = BigDecimal.valueOf(100)
    ZAHL360 = BigDecimal.valueOf(360)
    ZAHL500 = BigDecimal.valueOf(500)
    ZAHL700 = BigDecimal.valueOf(700)
    ZAHL1000 = BigDecimal.valueOf(1000)
    ZAHL10000 = BigDecimal.valueOf(10000)
    def MPARA():
        nonlocal af, AJAHR, ALTER1, ALV, f, JFREIB, JHINZU, JRE4, JRE4ENT, JVBEZ, KRV, KVZ, LZZ, LZZFREIB, LZZHINZU, MBV, PKPV, PKPVAGZ, PKV, PVA, PVS, PVZ, R, RE4, SONSTB, SONSTENT, STERBE, STKL, VBEZ, VBEZM, VBEZS, VBS, VJAHR, ZKF, ZMVB, ALTE, ANP, ANTEIL1, AVSATZAN, BBGKVPV, BBGRVALV, BMG, DIFF, EFA, FVB, FVBSO, FVBZ, FVBZSO, GFB, HBALTE, HFVB, HFVBZ, HFVBZSO, HOCH, J, JBMG, JLFREIB, JLHINZU, JW, K, KFB, KVSATZAN, KZTAB, LSTJAHR, LSTOSO, LSTSO, MIST, PKPVAGZJ, PVSATZAN, RVSATZAN, RW, SAP, SOLZFREI, SOLZJ, SOLZMIN, SOLZSBMG, SOLZSZVE, ST, ST1, ST2, VBEZB, VBEZBSO, VERGL, VSPHB, VSP, VSPN, VSPALV, VSPKVPV, VSPR, W1STKL5, W2STKL5, W3STKL5, X, Y, ZRE4, ZRE4J, ZRE4VP, ZRE4VPR, ZTABFB, ZVBEZ, ZVBEZJ, ZVE, ZX, ZZX, BK, BKS, LSTLZZ, SOLZLZZ, SOLZS, STS, VFRB, VFRBS1, VFRBS2, WVFRB, WVFRBO, WVFRBM
        BBGRVALV = BigDecimal.valueOf(101400)
        AVSATZAN = BigDecimal.valueOf(0.013)
        RVSATZAN = BigDecimal.valueOf(0.093)
        BBGKVPV = BigDecimal.valueOf(69750)
        KVSATZAN = (KVZ.divide(ZAHL2).divide(ZAHL100)).add(BigDecimal.valueOf(0.07))
        if PVS == 1:
            PVSATZAN = BigDecimal.valueOf(0.023)
        else:
            PVSATZAN =  BigDecimal.valueOf(0.018)
        if PVZ == 1:
            PVSATZAN = PVSATZAN.add(BigDecimal.valueOf(0.006))
        else:
            PVSATZAN = PVSATZAN.subtract(PVA.multiply(BigDecimal.valueOf(0.0025)))
        W1STKL5 = BigDecimal.valueOf(14071)
        W2STKL5 = BigDecimal.valueOf(34939)
        W3STKL5 = BigDecimal.valueOf(222260)
        GFB = BigDecimal.valueOf(12348)
        SOLZFREI = BigDecimal.valueOf(20350)
    def MRE4JL():
        nonlocal af, AJAHR, ALTER1, ALV, f, JFREIB, JHINZU, JRE4, JRE4ENT, JVBEZ, KRV, KVZ, LZZ, LZZFREIB, LZZHINZU, MBV, PKPV, PKPVAGZ, PKV, PVA, PVS, PVZ, R, RE4, SONSTB, SONSTENT, STERBE, STKL, VBEZ, VBEZM, VBEZS, VBS, VJAHR, ZKF, ZMVB, ALTE, ANP, ANTEIL1, AVSATZAN, BBGKVPV, BBGRVALV, BMG, DIFF, EFA, FVB, FVBSO, FVBZ, FVBZSO, GFB, HBALTE, HFVB, HFVBZ, HFVBZSO, HOCH, J, JBMG, JLFREIB, JLHINZU, JW, K, KFB, KVSATZAN, KZTAB, LSTJAHR, LSTOSO, LSTSO, MIST, PKPVAGZJ, PVSATZAN, RVSATZAN, RW, SAP, SOLZFREI, SOLZJ, SOLZMIN, SOLZSBMG, SOLZSZVE, ST, ST1, ST2, VBEZB, VBEZBSO, VERGL, VSPHB, VSP, VSPN, VSPALV, VSPKVPV, VSPR, W1STKL5, W2STKL5, W3STKL5, X, Y, ZRE4, ZRE4J, ZRE4VP, ZRE4VPR, ZTABFB, ZVBEZ, ZVBEZJ, ZVE, ZX, ZZX, BK, BKS, LSTLZZ, SOLZLZZ, SOLZS, STS, VFRB, VFRBS1, VFRBS2, WVFRB, WVFRBO, WVFRBM
        if LZZ == 1:
            ZRE4J= RE4.divide (ZAHL100, 2, BigDecimal.ROUND_DOWN)
            ZVBEZJ= VBEZ.divide (ZAHL100, 2, BigDecimal.ROUND_DOWN)
            JLFREIB= LZZFREIB.divide (ZAHL100, 2, BigDecimal.ROUND_DOWN)
            JLHINZU= LZZHINZU.divide (ZAHL100, 2, BigDecimal.ROUND_DOWN)
        else:
            if LZZ == 2:
                ZRE4J= (RE4.multiply (ZAHL12)).divide (ZAHL100, 2, BigDecimal.ROUND_DOWN)
                ZVBEZJ= (VBEZ.multiply (ZAHL12)).divide (ZAHL100, 2, BigDecimal.ROUND_DOWN)
                JLFREIB= (LZZFREIB.multiply (ZAHL12)).divide (ZAHL100, 2, BigDecimal.ROUND_DOWN)
                JLHINZU= (LZZHINZU.multiply (ZAHL12)).divide (ZAHL100, 2, BigDecimal.ROUND_DOWN)
            else:
                if LZZ == 3:
                    ZRE4J= (RE4.multiply (ZAHL360)).divide (ZAHL700, 2, BigDecimal.ROUND_DOWN)
                    ZVBEZJ= (VBEZ.multiply (ZAHL360)).divide (ZAHL700, 2, BigDecimal.ROUND_DOWN)
                    JLFREIB= (LZZFREIB.multiply (ZAHL360)).divide (ZAHL700, 2, BigDecimal.ROUND_DOWN)
                    JLHINZU= (LZZHINZU.multiply (ZAHL360)).divide (ZAHL700, 2, BigDecimal.ROUND_DOWN)
                else:
                    ZRE4J= (RE4.multiply (ZAHL360)).divide (ZAHL100, 2, BigDecimal.ROUND_DOWN)
                    ZVBEZJ= (VBEZ.multiply (ZAHL360)).divide (ZAHL100, 2, BigDecimal.ROUND_DOWN)
                    JLFREIB= (LZZFREIB.multiply (ZAHL360)).divide (ZAHL100, 2, BigDecimal.ROUND_DOWN)
                    JLHINZU= (LZZHINZU.multiply (ZAHL360)).divide (ZAHL100, 2, BigDecimal.ROUND_DOWN)
        if af == 0:
            f= 1
    def MRE4():
        nonlocal af, AJAHR, ALTER1, ALV, f, JFREIB, JHINZU, JRE4, JRE4ENT, JVBEZ, KRV, KVZ, LZZ, LZZFREIB, LZZHINZU, MBV, PKPV, PKPVAGZ, PKV, PVA, PVS, PVZ, R, RE4, SONSTB, SONSTENT, STERBE, STKL, VBEZ, VBEZM, VBEZS, VBS, VJAHR, ZKF, ZMVB, ALTE, ANP, ANTEIL1, AVSATZAN, BBGKVPV, BBGRVALV, BMG, DIFF, EFA, FVB, FVBSO, FVBZ, FVBZSO, GFB, HBALTE, HFVB, HFVBZ, HFVBZSO, HOCH, J, JBMG, JLFREIB, JLHINZU, JW, K, KFB, KVSATZAN, KZTAB, LSTJAHR, LSTOSO, LSTSO, MIST, PKPVAGZJ, PVSATZAN, RVSATZAN, RW, SAP, SOLZFREI, SOLZJ, SOLZMIN, SOLZSBMG, SOLZSZVE, ST, ST1, ST2, VBEZB, VBEZBSO, VERGL, VSPHB, VSP, VSPN, VSPALV, VSPKVPV, VSPR, W1STKL5, W2STKL5, W3STKL5, X, Y, ZRE4, ZRE4J, ZRE4VP, ZRE4VPR, ZTABFB, ZVBEZ, ZVBEZJ, ZVE, ZX, ZZX, BK, BKS, LSTLZZ, SOLZLZZ, SOLZS, STS, VFRB, VFRBS1, VFRBS2, WVFRB, WVFRBO, WVFRBM
        if ZVBEZJ.compareTo (BigDecimal.ZERO) == 0:
            FVBZ= BigDecimal.ZERO
            FVB= BigDecimal.ZERO
            FVBZSO= BigDecimal.ZERO
            FVBSO= BigDecimal.ZERO
        else:
            if VJAHR < 2006:
                J= 1
            else:
                if VJAHR < 2058:
                    J= VJAHR - 2004
                else:
                    J= 54
            if LZZ == 1:
                VBEZB= (VBEZM.multiply (BigDecimal.valueOf(ZMVB))).add (VBEZS)
                HFVB= TAB2[J].divide (ZAHL12).multiply (BigDecimal.valueOf(ZMVB)).setScale (0, BigDecimal.ROUND_UP)
                FVBZ= TAB3[J].divide (ZAHL12).multiply (BigDecimal.valueOf(ZMVB)).setScale (0, BigDecimal.ROUND_UP)
            else:
                VBEZB= ((VBEZM.multiply (ZAHL12)).add (VBEZS)).setScale (2, BigDecimal.ROUND_DOWN)
                HFVB= TAB2[J]
                FVBZ= TAB3[J]
            FVB= ((VBEZB.multiply (TAB1[J]))).divide (ZAHL100).setScale (2, BigDecimal.ROUND_UP)
            if FVB.compareTo (HFVB) == 1:
                FVB = HFVB
            if FVB.compareTo (ZVBEZJ) == 1:
                FVB = ZVBEZJ
            FVBSO= (FVB.add((VBEZBSO.multiply (TAB1[J])).divide (ZAHL100))).setScale (2, BigDecimal.ROUND_UP)
            if FVBSO.compareTo (TAB2[J]) == 1:
                FVBSO = TAB2[J]
            HFVBZSO= (((VBEZB.add(VBEZBSO)).divide (ZAHL100)).subtract (FVBSO)).setScale (2, BigDecimal.ROUND_DOWN)
            FVBZSO= (FVBZ.add((VBEZBSO).divide (ZAHL100))).setScale (0, BigDecimal.ROUND_UP)
            if FVBZSO.compareTo (HFVBZSO) == 1:
                FVBZSO = HFVBZSO.setScale(0, BigDecimal.ROUND_UP)
            if FVBZSO.compareTo (TAB3[J]) == 1:
                FVBZSO = TAB3[J]
            HFVBZ= ((VBEZB.divide (ZAHL100)).subtract (FVB)).setScale (2, BigDecimal.ROUND_DOWN)
            if FVBZ.compareTo (HFVBZ) == 1:
                FVBZ = HFVBZ.setScale (0, BigDecimal.ROUND_UP)
        MRE4ALTE()
    def MRE4ALTE():
        nonlocal af, AJAHR, ALTER1, ALV, f, JFREIB, JHINZU, JRE4, JRE4ENT, JVBEZ, KRV, KVZ, LZZ, LZZFREIB, LZZHINZU, MBV, PKPV, PKPVAGZ, PKV, PVA, PVS, PVZ, R, RE4, SONSTB, SONSTENT, STERBE, STKL, VBEZ, VBEZM, VBEZS, VBS, VJAHR, ZKF, ZMVB, ALTE, ANP, ANTEIL1, AVSATZAN, BBGKVPV, BBGRVALV, BMG, DIFF, EFA, FVB, FVBSO, FVBZ, FVBZSO, GFB, HBALTE, HFVB, HFVBZ, HFVBZSO, HOCH, J, JBMG, JLFREIB, JLHINZU, JW, K, KFB, KVSATZAN, KZTAB, LSTJAHR, LSTOSO, LSTSO, MIST, PKPVAGZJ, PVSATZAN, RVSATZAN, RW, SAP, SOLZFREI, SOLZJ, SOLZMIN, SOLZSBMG, SOLZSZVE, ST, ST1, ST2, VBEZB, VBEZBSO, VERGL, VSPHB, VSP, VSPN, VSPALV, VSPKVPV, VSPR, W1STKL5, W2STKL5, W3STKL5, X, Y, ZRE4, ZRE4J, ZRE4VP, ZRE4VPR, ZTABFB, ZVBEZ, ZVBEZJ, ZVE, ZX, ZZX, BK, BKS, LSTLZZ, SOLZLZZ, SOLZS, STS, VFRB, VFRBS1, VFRBS2, WVFRB, WVFRBO, WVFRBM
        if ALTER1 == 0:
            ALTE= BigDecimal.ZERO
        else:
            if AJAHR < 2006:
                K= 1
            else:
                if AJAHR < 2058:
                    K= AJAHR - 2004
                else:
                    K= 54
            BMG= ZRE4J.subtract (ZVBEZJ)
            ALTE = (BMG.multiply(TAB4[K])).setScale(0, BigDecimal.ROUND_UP)
            HBALTE= TAB5[K]
            if ALTE.compareTo (HBALTE) == 1:
                ALTE= HBALTE
    def MRE4ABZ():
        nonlocal af, AJAHR, ALTER1, ALV, f, JFREIB, JHINZU, JRE4, JRE4ENT, JVBEZ, KRV, KVZ, LZZ, LZZFREIB, LZZHINZU, MBV, PKPV, PKPVAGZ, PKV, PVA, PVS, PVZ, R, RE4, SONSTB, SONSTENT, STERBE, STKL, VBEZ, VBEZM, VBEZS, VBS, VJAHR, ZKF, ZMVB, ALTE, ANP, ANTEIL1, AVSATZAN, BBGKVPV, BBGRVALV, BMG, DIFF, EFA, FVB, FVBSO, FVBZ, FVBZSO, GFB, HBALTE, HFVB, HFVBZ, HFVBZSO, HOCH, J, JBMG, JLFREIB, JLHINZU, JW, K, KFB, KVSATZAN, KZTAB, LSTJAHR, LSTOSO, LSTSO, MIST, PKPVAGZJ, PVSATZAN, RVSATZAN, RW, SAP, SOLZFREI, SOLZJ, SOLZMIN, SOLZSBMG, SOLZSZVE, ST, ST1, ST2, VBEZB, VBEZBSO, VERGL, VSPHB, VSP, VSPN, VSPALV, VSPKVPV, VSPR, W1STKL5, W2STKL5, W3STKL5, X, Y, ZRE4, ZRE4J, ZRE4VP, ZRE4VPR, ZTABFB, ZVBEZ, ZVBEZJ, ZVE, ZX, ZZX, BK, BKS, LSTLZZ, SOLZLZZ, SOLZS, STS, VFRB, VFRBS1, VFRBS2, WVFRB, WVFRBO, WVFRBM
        ZRE4= (ZRE4J.subtract (FVB).subtract   (ALTE).subtract (JLFREIB).add (JLHINZU)).setScale (2, BigDecimal.ROUND_DOWN)
        if ZRE4.compareTo (BigDecimal.ZERO) == -1:
            ZRE4= BigDecimal.ZERO
        ZRE4VP= ZRE4J
        ZVBEZ = ZVBEZJ.subtract(FVB).setScale(2, BigDecimal.ROUND_DOWN)
        if ZVBEZ.compareTo(BigDecimal.ZERO) == -1:
            ZVBEZ = BigDecimal.ZERO
    def MBERECH():
        nonlocal af, AJAHR, ALTER1, ALV, f, JFREIB, JHINZU, JRE4, JRE4ENT, JVBEZ, KRV, KVZ, LZZ, LZZFREIB, LZZHINZU, MBV, PKPV, PKPVAGZ, PKV, PVA, PVS, PVZ, R, RE4, SONSTB, SONSTENT, STERBE, STKL, VBEZ, VBEZM, VBEZS, VBS, VJAHR, ZKF, ZMVB, ALTE, ANP, ANTEIL1, AVSATZAN, BBGKVPV, BBGRVALV, BMG, DIFF, EFA, FVB, FVBSO, FVBZ, FVBZSO, GFB, HBALTE, HFVB, HFVBZ, HFVBZSO, HOCH, J, JBMG, JLFREIB, JLHINZU, JW, K, KFB, KVSATZAN, KZTAB, LSTJAHR, LSTOSO, LSTSO, MIST, PKPVAGZJ, PVSATZAN, RVSATZAN, RW, SAP, SOLZFREI, SOLZJ, SOLZMIN, SOLZSBMG, SOLZSZVE, ST, ST1, ST2, VBEZB, VBEZBSO, VERGL, VSPHB, VSP, VSPN, VSPALV, VSPKVPV, VSPR, W1STKL5, W2STKL5, W3STKL5, X, Y, ZRE4, ZRE4J, ZRE4VP, ZRE4VPR, ZTABFB, ZVBEZ, ZVBEZJ, ZVE, ZX, ZZX, BK, BKS, LSTLZZ, SOLZLZZ, SOLZS, STS, VFRB, VFRBS1, VFRBS2, WVFRB, WVFRBO, WVFRBM
        MZTABFB()
        VFRB = ((ANP.add(FVB.add(FVBZ))).multiply(ZAHL100)).setScale(0, BigDecimal.ROUND_DOWN)
        MLSTJAHR()
        WVFRB = ((ZVE.subtract(GFB)).multiply(ZAHL100)).setScale(0, BigDecimal.ROUND_DOWN)
        if WVFRB.compareTo(BigDecimal.ZERO) == -1:
            WVFRB = BigDecimal.ZERO
        LSTJAHR = (ST.multiply(BigDecimal.valueOf(f))).setScale(0,BigDecimal.ROUND_DOWN)
        UPLSTLZZ()
        if ZKF.compareTo(BigDecimal.ZERO) == 1:
            ZTABFB = ZTABFB.add(KFB)
            MRE4ABZ()
            MLSTJAHR()
            JBMG = (ST.multiply(BigDecimal.valueOf(f))).setScale(0,BigDecimal.ROUND_DOWN)
        else:
            JBMG = LSTJAHR
        MSOLZ()
    def MZTABFB():
        nonlocal af, AJAHR, ALTER1, ALV, f, JFREIB, JHINZU, JRE4, JRE4ENT, JVBEZ, KRV, KVZ, LZZ, LZZFREIB, LZZHINZU, MBV, PKPV, PKPVAGZ, PKV, PVA, PVS, PVZ, R, RE4, SONSTB, SONSTENT, STERBE, STKL, VBEZ, VBEZM, VBEZS, VBS, VJAHR, ZKF, ZMVB, ALTE, ANP, ANTEIL1, AVSATZAN, BBGKVPV, BBGRVALV, BMG, DIFF, EFA, FVB, FVBSO, FVBZ, FVBZSO, GFB, HBALTE, HFVB, HFVBZ, HFVBZSO, HOCH, J, JBMG, JLFREIB, JLHINZU, JW, K, KFB, KVSATZAN, KZTAB, LSTJAHR, LSTOSO, LSTSO, MIST, PKPVAGZJ, PVSATZAN, RVSATZAN, RW, SAP, SOLZFREI, SOLZJ, SOLZMIN, SOLZSBMG, SOLZSZVE, ST, ST1, ST2, VBEZB, VBEZBSO, VERGL, VSPHB, VSP, VSPN, VSPALV, VSPKVPV, VSPR, W1STKL5, W2STKL5, W3STKL5, X, Y, ZRE4, ZRE4J, ZRE4VP, ZRE4VPR, ZTABFB, ZVBEZ, ZVBEZJ, ZVE, ZX, ZZX, BK, BKS, LSTLZZ, SOLZLZZ, SOLZS, STS, VFRB, VFRBS1, VFRBS2, WVFRB, WVFRBO, WVFRBM
        ANP= BigDecimal.ZERO
        if ZVBEZ.compareTo (BigDecimal.ZERO) >= 0  and  ZVBEZ.compareTo(FVBZ) == -1:
            FVBZ = BigDecimal.valueOf(ZVBEZ.longValue())
        if STKL < 6:
            if ZVBEZ.compareTo (BigDecimal.ZERO) == 1:
                if (ZVBEZ.subtract (FVBZ)).compareTo (BigDecimal.valueOf(102)) == -1:
                    ANP= (ZVBEZ.subtract (FVBZ)).setScale (0, BigDecimal.ROUND_UP)
                else:
                    ANP= BigDecimal.valueOf(102)
        else:
            FVBZ= BigDecimal.ZERO
            FVBZSO= BigDecimal.ZERO
        if STKL < 6:
            if ZRE4.compareTo(ZVBEZ) == 1:
                if ZRE4.subtract(ZVBEZ).compareTo(BigDecimal.valueOf(1230)) == -1:
                    ANP = ANP.add(ZRE4).subtract(ZVBEZ).setScale(0,BigDecimal.ROUND_UP)
                else:
                    ANP = ANP.add(BigDecimal.valueOf(1230))
        KZTAB= 1
        if STKL == 1:
            SAP= BigDecimal.valueOf(36)
            KFB= (ZKF.multiply (BigDecimal.valueOf(9756))).setScale (0, BigDecimal.ROUND_DOWN)
        else:
            if STKL == 2:
                EFA= BigDecimal.valueOf(4260)
                SAP= BigDecimal.valueOf(36)
                KFB= (ZKF.multiply (BigDecimal.valueOf(9756))).setScale (0, BigDecimal.ROUND_DOWN)
            else:
                if STKL == 3:
                    KZTAB= 2
                    SAP= BigDecimal.valueOf(36)
                    KFB= (ZKF.multiply (BigDecimal.valueOf(9756))).setScale (0, BigDecimal.ROUND_DOWN)
                else:
                    if STKL == 4:
                        SAP= BigDecimal.valueOf(36)
                        KFB= (ZKF.multiply (BigDecimal.valueOf(4878))).setScale (0, BigDecimal.ROUND_DOWN)
                    else:
                        if STKL == 5:
                            SAP= BigDecimal.valueOf(36)
                            KFB= BigDecimal.ZERO
                        else:
                            KFB= BigDecimal.ZERO
        ZTABFB= (EFA.add (ANP).add (SAP).add (FVBZ)).setScale (2, BigDecimal.ROUND_DOWN)
    def MLSTJAHR():
        nonlocal af, AJAHR, ALTER1, ALV, f, JFREIB, JHINZU, JRE4, JRE4ENT, JVBEZ, KRV, KVZ, LZZ, LZZFREIB, LZZHINZU, MBV, PKPV, PKPVAGZ, PKV, PVA, PVS, PVZ, R, RE4, SONSTB, SONSTENT, STERBE, STKL, VBEZ, VBEZM, VBEZS, VBS, VJAHR, ZKF, ZMVB, ALTE, ANP, ANTEIL1, AVSATZAN, BBGKVPV, BBGRVALV, BMG, DIFF, EFA, FVB, FVBSO, FVBZ, FVBZSO, GFB, HBALTE, HFVB, HFVBZ, HFVBZSO, HOCH, J, JBMG, JLFREIB, JLHINZU, JW, K, KFB, KVSATZAN, KZTAB, LSTJAHR, LSTOSO, LSTSO, MIST, PKPVAGZJ, PVSATZAN, RVSATZAN, RW, SAP, SOLZFREI, SOLZJ, SOLZMIN, SOLZSBMG, SOLZSZVE, ST, ST1, ST2, VBEZB, VBEZBSO, VERGL, VSPHB, VSP, VSPN, VSPALV, VSPKVPV, VSPR, W1STKL5, W2STKL5, W3STKL5, X, Y, ZRE4, ZRE4J, ZRE4VP, ZRE4VPR, ZTABFB, ZVBEZ, ZVBEZJ, ZVE, ZX, ZZX, BK, BKS, LSTLZZ, SOLZLZZ, SOLZS, STS, VFRB, VFRBS1, VFRBS2, WVFRB, WVFRBO, WVFRBM
        UPEVP()
        ZVE= ZRE4.subtract (ZTABFB).subtract(VSP)
        UPMLST()
    def UPLSTLZZ():
        nonlocal af, AJAHR, ALTER1, ALV, f, JFREIB, JHINZU, JRE4, JRE4ENT, JVBEZ, KRV, KVZ, LZZ, LZZFREIB, LZZHINZU, MBV, PKPV, PKPVAGZ, PKV, PVA, PVS, PVZ, R, RE4, SONSTB, SONSTENT, STERBE, STKL, VBEZ, VBEZM, VBEZS, VBS, VJAHR, ZKF, ZMVB, ALTE, ANP, ANTEIL1, AVSATZAN, BBGKVPV, BBGRVALV, BMG, DIFF, EFA, FVB, FVBSO, FVBZ, FVBZSO, GFB, HBALTE, HFVB, HFVBZ, HFVBZSO, HOCH, J, JBMG, JLFREIB, JLHINZU, JW, K, KFB, KVSATZAN, KZTAB, LSTJAHR, LSTOSO, LSTSO, MIST, PKPVAGZJ, PVSATZAN, RVSATZAN, RW, SAP, SOLZFREI, SOLZJ, SOLZMIN, SOLZSBMG, SOLZSZVE, ST, ST1, ST2, VBEZB, VBEZBSO, VERGL, VSPHB, VSP, VSPN, VSPALV, VSPKVPV, VSPR, W1STKL5, W2STKL5, W3STKL5, X, Y, ZRE4, ZRE4J, ZRE4VP, ZRE4VPR, ZTABFB, ZVBEZ, ZVBEZJ, ZVE, ZX, ZZX, BK, BKS, LSTLZZ, SOLZLZZ, SOLZS, STS, VFRB, VFRBS1, VFRBS2, WVFRB, WVFRBO, WVFRBM
        JW = LSTJAHR.multiply(ZAHL100)
        UPANTEIL()
        LSTLZZ = ANTEIL1
    def UPMLST():
        nonlocal af, AJAHR, ALTER1, ALV, f, JFREIB, JHINZU, JRE4, JRE4ENT, JVBEZ, KRV, KVZ, LZZ, LZZFREIB, LZZHINZU, MBV, PKPV, PKPVAGZ, PKV, PVA, PVS, PVZ, R, RE4, SONSTB, SONSTENT, STERBE, STKL, VBEZ, VBEZM, VBEZS, VBS, VJAHR, ZKF, ZMVB, ALTE, ANP, ANTEIL1, AVSATZAN, BBGKVPV, BBGRVALV, BMG, DIFF, EFA, FVB, FVBSO, FVBZ, FVBZSO, GFB, HBALTE, HFVB, HFVBZ, HFVBZSO, HOCH, J, JBMG, JLFREIB, JLHINZU, JW, K, KFB, KVSATZAN, KZTAB, LSTJAHR, LSTOSO, LSTSO, MIST, PKPVAGZJ, PVSATZAN, RVSATZAN, RW, SAP, SOLZFREI, SOLZJ, SOLZMIN, SOLZSBMG, SOLZSZVE, ST, ST1, ST2, VBEZB, VBEZBSO, VERGL, VSPHB, VSP, VSPN, VSPALV, VSPKVPV, VSPR, W1STKL5, W2STKL5, W3STKL5, X, Y, ZRE4, ZRE4J, ZRE4VP, ZRE4VPR, ZTABFB, ZVBEZ, ZVBEZJ, ZVE, ZX, ZZX, BK, BKS, LSTLZZ, SOLZLZZ, SOLZS, STS, VFRB, VFRBS1, VFRBS2, WVFRB, WVFRBO, WVFRBM
        if ZVE.compareTo (ZAHL1) == -1:
            ZVE= BigDecimal.ZERO
            X= BigDecimal.ZERO
        else:
            X= (ZVE.divide (BigDecimal.valueOf(KZTAB))).setScale (0, BigDecimal.ROUND_DOWN)
        if STKL < 5:
            UPTAB26()
        else:
            MST5_6()
    def UPEVP():
        nonlocal af, AJAHR, ALTER1, ALV, f, JFREIB, JHINZU, JRE4, JRE4ENT, JVBEZ, KRV, KVZ, LZZ, LZZFREIB, LZZHINZU, MBV, PKPV, PKPVAGZ, PKV, PVA, PVS, PVZ, R, RE4, SONSTB, SONSTENT, STERBE, STKL, VBEZ, VBEZM, VBEZS, VBS, VJAHR, ZKF, ZMVB, ALTE, ANP, ANTEIL1, AVSATZAN, BBGKVPV, BBGRVALV, BMG, DIFF, EFA, FVB, FVBSO, FVBZ, FVBZSO, GFB, HBALTE, HFVB, HFVBZ, HFVBZSO, HOCH, J, JBMG, JLFREIB, JLHINZU, JW, K, KFB, KVSATZAN, KZTAB, LSTJAHR, LSTOSO, LSTSO, MIST, PKPVAGZJ, PVSATZAN, RVSATZAN, RW, SAP, SOLZFREI, SOLZJ, SOLZMIN, SOLZSBMG, SOLZSZVE, ST, ST1, ST2, VBEZB, VBEZBSO, VERGL, VSPHB, VSP, VSPN, VSPALV, VSPKVPV, VSPR, W1STKL5, W2STKL5, W3STKL5, X, Y, ZRE4, ZRE4J, ZRE4VP, ZRE4VPR, ZTABFB, ZVBEZ, ZVBEZJ, ZVE, ZX, ZZX, BK, BKS, LSTLZZ, SOLZLZZ, SOLZS, STS, VFRB, VFRBS1, VFRBS2, WVFRB, WVFRBO, WVFRBM
        if KRV == 1:
            VSPR = BigDecimal.ZERO
        else:
            if ZRE4VP.compareTo(BBGRVALV) == 1:
                ZRE4VPR = BBGRVALV
            else:
                ZRE4VPR = ZRE4VP
            VSPR = (ZRE4VPR.multiply(RVSATZAN)).setScale(2,BigDecimal.ROUND_DOWN)
        MVSPKVPV()
        if ALV == 1:
            pass
        else:
            if STKL == 6:
                pass
            else:
                MVSPHB()
    def MVSPKVPV():
        nonlocal af, AJAHR, ALTER1, ALV, f, JFREIB, JHINZU, JRE4, JRE4ENT, JVBEZ, KRV, KVZ, LZZ, LZZFREIB, LZZHINZU, MBV, PKPV, PKPVAGZ, PKV, PVA, PVS, PVZ, R, RE4, SONSTB, SONSTENT, STERBE, STKL, VBEZ, VBEZM, VBEZS, VBS, VJAHR, ZKF, ZMVB, ALTE, ANP, ANTEIL1, AVSATZAN, BBGKVPV, BBGRVALV, BMG, DIFF, EFA, FVB, FVBSO, FVBZ, FVBZSO, GFB, HBALTE, HFVB, HFVBZ, HFVBZSO, HOCH, J, JBMG, JLFREIB, JLHINZU, JW, K, KFB, KVSATZAN, KZTAB, LSTJAHR, LSTOSO, LSTSO, MIST, PKPVAGZJ, PVSATZAN, RVSATZAN, RW, SAP, SOLZFREI, SOLZJ, SOLZMIN, SOLZSBMG, SOLZSZVE, ST, ST1, ST2, VBEZB, VBEZBSO, VERGL, VSPHB, VSP, VSPN, VSPALV, VSPKVPV, VSPR, W1STKL5, W2STKL5, W3STKL5, X, Y, ZRE4, ZRE4J, ZRE4VP, ZRE4VPR, ZTABFB, ZVBEZ, ZVBEZJ, ZVE, ZX, ZZX, BK, BKS, LSTLZZ, SOLZLZZ, SOLZS, STS, VFRB, VFRBS1, VFRBS2, WVFRB, WVFRBO, WVFRBM
        if ZRE4VP.compareTo(BBGKVPV) == 1:
            ZRE4VPR = BBGKVPV
        else:
            ZRE4VPR = ZRE4VP
        if PKV > 0:
            if STKL == 6:
                VSPKVPV = BigDecimal.ZERO
            else:
                PKPVAGZJ = PKPVAGZ.multiply(ZAHL12).divide(ZAHL100).setScale(2,BigDecimal.ROUND_DOWN)
                VSPKVPV = PKPV.multiply(ZAHL12).divide(ZAHL100).setScale(2, BigDecimal.ROUND_DOWN)
                VSPKVPV = VSPKVPV.subtract(PKPVAGZJ)
                if VSPKVPV.compareTo(BigDecimal.ZERO) == -1:
                    VSPKVPV = BigDecimal.ZERO
        else:
            VSPKVPV = ZRE4VPR.multiply(KVSATZAN.add(PVSATZAN)).setScale(2, BigDecimal.ROUND_DOWN)
        VSP = VSPKVPV.add(VSPR).setScale(0, BigDecimal.ROUND_UP)
    def MVSPHB():
        nonlocal af, AJAHR, ALTER1, ALV, f, JFREIB, JHINZU, JRE4, JRE4ENT, JVBEZ, KRV, KVZ, LZZ, LZZFREIB, LZZHINZU, MBV, PKPV, PKPVAGZ, PKV, PVA, PVS, PVZ, R, RE4, SONSTB, SONSTENT, STERBE, STKL, VBEZ, VBEZM, VBEZS, VBS, VJAHR, ZKF, ZMVB, ALTE, ANP, ANTEIL1, AVSATZAN, BBGKVPV, BBGRVALV, BMG, DIFF, EFA, FVB, FVBSO, FVBZ, FVBZSO, GFB, HBALTE, HFVB, HFVBZ, HFVBZSO, HOCH, J, JBMG, JLFREIB, JLHINZU, JW, K, KFB, KVSATZAN, KZTAB, LSTJAHR, LSTOSO, LSTSO, MIST, PKPVAGZJ, PVSATZAN, RVSATZAN, RW, SAP, SOLZFREI, SOLZJ, SOLZMIN, SOLZSBMG, SOLZSZVE, ST, ST1, ST2, VBEZB, VBEZBSO, VERGL, VSPHB, VSP, VSPN, VSPALV, VSPKVPV, VSPR, W1STKL5, W2STKL5, W3STKL5, X, Y, ZRE4, ZRE4J, ZRE4VP, ZRE4VPR, ZTABFB, ZVBEZ, ZVBEZJ, ZVE, ZX, ZZX, BK, BKS, LSTLZZ, SOLZLZZ, SOLZS, STS, VFRB, VFRBS1, VFRBS2, WVFRB, WVFRBO, WVFRBM
        if ZRE4VP.compareTo(BBGRVALV) == 1:
            ZRE4VPR = BBGRVALV
        else:
            ZRE4VPR = ZRE4VP
        VSPALV = AVSATZAN.multiply(ZRE4VPR).setScale(2, BigDecimal.ROUND_DOWN)
        VSPHB = VSPALV.add(VSPKVPV).setScale(2, BigDecimal.ROUND_DOWN)
        if VSPHB.compareTo(BigDecimal.valueOf(1900)) == 1:
            VSPHB = BigDecimal.valueOf(1900)
        VSPN = VSPR.add(VSPHB).setScale(0, BigDecimal.ROUND_UP)
        if VSPN.compareTo(VSP) == 1:
            VSP = VSPN
    def MST5_6():
        nonlocal af, AJAHR, ALTER1, ALV, f, JFREIB, JHINZU, JRE4, JRE4ENT, JVBEZ, KRV, KVZ, LZZ, LZZFREIB, LZZHINZU, MBV, PKPV, PKPVAGZ, PKV, PVA, PVS, PVZ, R, RE4, SONSTB, SONSTENT, STERBE, STKL, VBEZ, VBEZM, VBEZS, VBS, VJAHR, ZKF, ZMVB, ALTE, ANP, ANTEIL1, AVSATZAN, BBGKVPV, BBGRVALV, BMG, DIFF, EFA, FVB, FVBSO, FVBZ, FVBZSO, GFB, HBALTE, HFVB, HFVBZ, HFVBZSO, HOCH, J, JBMG, JLFREIB, JLHINZU, JW, K, KFB, KVSATZAN, KZTAB, LSTJAHR, LSTOSO, LSTSO, MIST, PKPVAGZJ, PVSATZAN, RVSATZAN, RW, SAP, SOLZFREI, SOLZJ, SOLZMIN, SOLZSBMG, SOLZSZVE, ST, ST1, ST2, VBEZB, VBEZBSO, VERGL, VSPHB, VSP, VSPN, VSPALV, VSPKVPV, VSPR, W1STKL5, W2STKL5, W3STKL5, X, Y, ZRE4, ZRE4J, ZRE4VP, ZRE4VPR, ZTABFB, ZVBEZ, ZVBEZJ, ZVE, ZX, ZZX, BK, BKS, LSTLZZ, SOLZLZZ, SOLZS, STS, VFRB, VFRBS1, VFRBS2, WVFRB, WVFRBO, WVFRBM
        ZZX= X
        if ZZX.compareTo(W2STKL5) == 1:
            ZX= W2STKL5
            UP5_6()
            if ZZX.compareTo (W3STKL5) == 1:
                ST= (ST.add ((W3STKL5.subtract (W2STKL5)).multiply (BigDecimal.valueOf(0.42)))).setScale (0, BigDecimal.ROUND_DOWN)
                ST= (ST.add ((ZZX.subtract (W3STKL5)).multiply (BigDecimal.valueOf(0.45)))).setScale (0, BigDecimal.ROUND_DOWN)
            else:
                ST= (ST.add ((ZZX.subtract (W2STKL5)).multiply (BigDecimal.valueOf(0.42)))).setScale (0, BigDecimal.ROUND_DOWN)
        else:
            ZX= ZZX
            UP5_6()
            if ZZX.compareTo (W1STKL5) == 1:
                VERGL= ST
                ZX= W1STKL5
                UP5_6()
                HOCH= (ST.add ((ZZX.subtract (W1STKL5)).multiply (BigDecimal.valueOf(0.42)))).setScale (0, BigDecimal.ROUND_DOWN)
                if HOCH.compareTo (VERGL) == -1:
                    ST= HOCH
                else:
                    ST= VERGL
    def UP5_6():
        nonlocal af, AJAHR, ALTER1, ALV, f, JFREIB, JHINZU, JRE4, JRE4ENT, JVBEZ, KRV, KVZ, LZZ, LZZFREIB, LZZHINZU, MBV, PKPV, PKPVAGZ, PKV, PVA, PVS, PVZ, R, RE4, SONSTB, SONSTENT, STERBE, STKL, VBEZ, VBEZM, VBEZS, VBS, VJAHR, ZKF, ZMVB, ALTE, ANP, ANTEIL1, AVSATZAN, BBGKVPV, BBGRVALV, BMG, DIFF, EFA, FVB, FVBSO, FVBZ, FVBZSO, GFB, HBALTE, HFVB, HFVBZ, HFVBZSO, HOCH, J, JBMG, JLFREIB, JLHINZU, JW, K, KFB, KVSATZAN, KZTAB, LSTJAHR, LSTOSO, LSTSO, MIST, PKPVAGZJ, PVSATZAN, RVSATZAN, RW, SAP, SOLZFREI, SOLZJ, SOLZMIN, SOLZSBMG, SOLZSZVE, ST, ST1, ST2, VBEZB, VBEZBSO, VERGL, VSPHB, VSP, VSPN, VSPALV, VSPKVPV, VSPR, W1STKL5, W2STKL5, W3STKL5, X, Y, ZRE4, ZRE4J, ZRE4VP, ZRE4VPR, ZTABFB, ZVBEZ, ZVBEZJ, ZVE, ZX, ZZX, BK, BKS, LSTLZZ, SOLZLZZ, SOLZS, STS, VFRB, VFRBS1, VFRBS2, WVFRB, WVFRBO, WVFRBM
        X= (ZX.multiply (BigDecimal.valueOf(1.25))).setScale (0, BigDecimal.ROUND_DOWN)
        UPTAB26()
        ST1= ST
        X= (ZX.multiply (BigDecimal.valueOf(0.75))).setScale (0, BigDecimal.ROUND_DOWN)
        UPTAB26()
        ST2= ST
        DIFF= (ST1.subtract (ST2)).multiply (ZAHL2)
        MIST= (ZX.multiply (BigDecimal.valueOf(0.14))).setScale (0, BigDecimal.ROUND_DOWN)
        if MIST.compareTo (DIFF) == 1:
            ST= MIST
        else:
            ST= DIFF
    def MSOLZ():
        nonlocal af, AJAHR, ALTER1, ALV, f, JFREIB, JHINZU, JRE4, JRE4ENT, JVBEZ, KRV, KVZ, LZZ, LZZFREIB, LZZHINZU, MBV, PKPV, PKPVAGZ, PKV, PVA, PVS, PVZ, R, RE4, SONSTB, SONSTENT, STERBE, STKL, VBEZ, VBEZM, VBEZS, VBS, VJAHR, ZKF, ZMVB, ALTE, ANP, ANTEIL1, AVSATZAN, BBGKVPV, BBGRVALV, BMG, DIFF, EFA, FVB, FVBSO, FVBZ, FVBZSO, GFB, HBALTE, HFVB, HFVBZ, HFVBZSO, HOCH, J, JBMG, JLFREIB, JLHINZU, JW, K, KFB, KVSATZAN, KZTAB, LSTJAHR, LSTOSO, LSTSO, MIST, PKPVAGZJ, PVSATZAN, RVSATZAN, RW, SAP, SOLZFREI, SOLZJ, SOLZMIN, SOLZSBMG, SOLZSZVE, ST, ST1, ST2, VBEZB, VBEZBSO, VERGL, VSPHB, VSP, VSPN, VSPALV, VSPKVPV, VSPR, W1STKL5, W2STKL5, W3STKL5, X, Y, ZRE4, ZRE4J, ZRE4VP, ZRE4VPR, ZTABFB, ZVBEZ, ZVBEZJ, ZVE, ZX, ZZX, BK, BKS, LSTLZZ, SOLZLZZ, SOLZS, STS, VFRB, VFRBS1, VFRBS2, WVFRB, WVFRBO, WVFRBM
        SOLZFREI = (SOLZFREI.multiply(BigDecimal.valueOf(KZTAB)))
        if JBMG.compareTo (SOLZFREI) == 1:
            SOLZJ= (JBMG.multiply (BigDecimal.valueOf(5.5))).divide(ZAHL100).setScale(2, BigDecimal.ROUND_DOWN)
            SOLZMIN= (JBMG.subtract (SOLZFREI)).multiply (BigDecimal.valueOf(11.9)).divide (ZAHL100).setScale (2, BigDecimal.ROUND_DOWN)
            if SOLZMIN.compareTo (SOLZJ) == -1:
                SOLZJ= SOLZMIN
            JW= SOLZJ.multiply (ZAHL100).setScale (0, BigDecimal.ROUND_DOWN)
            UPANTEIL()
            SOLZLZZ= ANTEIL1
        else:
            SOLZLZZ= BigDecimal.ZERO
        if R > 0:
            JW= JBMG.multiply (ZAHL100)
            UPANTEIL()
            BK= ANTEIL1
        else:
            BK= BigDecimal.ZERO
    def UPANTEIL():
        nonlocal af, AJAHR, ALTER1, ALV, f, JFREIB, JHINZU, JRE4, JRE4ENT, JVBEZ, KRV, KVZ, LZZ, LZZFREIB, LZZHINZU, MBV, PKPV, PKPVAGZ, PKV, PVA, PVS, PVZ, R, RE4, SONSTB, SONSTENT, STERBE, STKL, VBEZ, VBEZM, VBEZS, VBS, VJAHR, ZKF, ZMVB, ALTE, ANP, ANTEIL1, AVSATZAN, BBGKVPV, BBGRVALV, BMG, DIFF, EFA, FVB, FVBSO, FVBZ, FVBZSO, GFB, HBALTE, HFVB, HFVBZ, HFVBZSO, HOCH, J, JBMG, JLFREIB, JLHINZU, JW, K, KFB, KVSATZAN, KZTAB, LSTJAHR, LSTOSO, LSTSO, MIST, PKPVAGZJ, PVSATZAN, RVSATZAN, RW, SAP, SOLZFREI, SOLZJ, SOLZMIN, SOLZSBMG, SOLZSZVE, ST, ST1, ST2, VBEZB, VBEZBSO, VERGL, VSPHB, VSP, VSPN, VSPALV, VSPKVPV, VSPR, W1STKL5, W2STKL5, W3STKL5, X, Y, ZRE4, ZRE4J, ZRE4VP, ZRE4VPR, ZTABFB, ZVBEZ, ZVBEZJ, ZVE, ZX, ZZX, BK, BKS, LSTLZZ, SOLZLZZ, SOLZS, STS, VFRB, VFRBS1, VFRBS2, WVFRB, WVFRBO, WVFRBM
        if LZZ == 1:
            ANTEIL1= JW
        else:
            if LZZ == 2:
                ANTEIL1= JW.divide (ZAHL12, 0, BigDecimal.ROUND_DOWN)
            else:
                if LZZ == 3:
                    ANTEIL1= (JW.multiply (ZAHL7)).divide (ZAHL360, 0, BigDecimal.ROUND_DOWN)
                else:
                    ANTEIL1= JW.divide (ZAHL360, 0, BigDecimal.ROUND_DOWN)
    def MSONST():
        nonlocal af, AJAHR, ALTER1, ALV, f, JFREIB, JHINZU, JRE4, JRE4ENT, JVBEZ, KRV, KVZ, LZZ, LZZFREIB, LZZHINZU, MBV, PKPV, PKPVAGZ, PKV, PVA, PVS, PVZ, R, RE4, SONSTB, SONSTENT, STERBE, STKL, VBEZ, VBEZM, VBEZS, VBS, VJAHR, ZKF, ZMVB, ALTE, ANP, ANTEIL1, AVSATZAN, BBGKVPV, BBGRVALV, BMG, DIFF, EFA, FVB, FVBSO, FVBZ, FVBZSO, GFB, HBALTE, HFVB, HFVBZ, HFVBZSO, HOCH, J, JBMG, JLFREIB, JLHINZU, JW, K, KFB, KVSATZAN, KZTAB, LSTJAHR, LSTOSO, LSTSO, MIST, PKPVAGZJ, PVSATZAN, RVSATZAN, RW, SAP, SOLZFREI, SOLZJ, SOLZMIN, SOLZSBMG, SOLZSZVE, ST, ST1, ST2, VBEZB, VBEZBSO, VERGL, VSPHB, VSP, VSPN, VSPALV, VSPKVPV, VSPR, W1STKL5, W2STKL5, W3STKL5, X, Y, ZRE4, ZRE4J, ZRE4VP, ZRE4VPR, ZTABFB, ZVBEZ, ZVBEZJ, ZVE, ZX, ZZX, BK, BKS, LSTLZZ, SOLZLZZ, SOLZS, STS, VFRB, VFRBS1, VFRBS2, WVFRB, WVFRBO, WVFRBM
        LZZ = 1
        if ZMVB == 0:
            ZMVB = 12
        if SONSTB.compareTo (BigDecimal.ZERO) == 0  and  MBV.compareTo (BigDecimal.ZERO) == 0:
            LSTSO= BigDecimal.ZERO
            STS= BigDecimal.ZERO
            SOLZS= BigDecimal.ZERO
            BKS= BigDecimal.ZERO
        else:
            MOSONST()
            ZRE4J= ((JRE4.add (SONSTB)).divide (ZAHL100)).setScale (2, BigDecimal.ROUND_DOWN)
            ZVBEZJ= ((JVBEZ.add (VBS)).divide (ZAHL100)).setScale (2, BigDecimal.ROUND_DOWN)
            VBEZBSO= STERBE
            MRE4SONST()
            MLSTJAHR()
            WVFRBM = (ZVE.subtract(GFB)).multiply(ZAHL100).setScale(2,BigDecimal.ROUND_DOWN)
            if WVFRBM.compareTo(BigDecimal.ZERO) == -1:
                WVFRBM = BigDecimal.ZERO
            LSTSO= ST.multiply (ZAHL100)
            STS = LSTSO.subtract(LSTOSO).multiply(BigDecimal.valueOf(f)).divide(ZAHL100, 0, BigDecimal.ROUND_DOWN).multiply(ZAHL100)
            STSMIN()
    def STSMIN():
        nonlocal af, AJAHR, ALTER1, ALV, f, JFREIB, JHINZU, JRE4, JRE4ENT, JVBEZ, KRV, KVZ, LZZ, LZZFREIB, LZZHINZU, MBV, PKPV, PKPVAGZ, PKV, PVA, PVS, PVZ, R, RE4, SONSTB, SONSTENT, STERBE, STKL, VBEZ, VBEZM, VBEZS, VBS, VJAHR, ZKF, ZMVB, ALTE, ANP, ANTEIL1, AVSATZAN, BBGKVPV, BBGRVALV, BMG, DIFF, EFA, FVB, FVBSO, FVBZ, FVBZSO, GFB, HBALTE, HFVB, HFVBZ, HFVBZSO, HOCH, J, JBMG, JLFREIB, JLHINZU, JW, K, KFB, KVSATZAN, KZTAB, LSTJAHR, LSTOSO, LSTSO, MIST, PKPVAGZJ, PVSATZAN, RVSATZAN, RW, SAP, SOLZFREI, SOLZJ, SOLZMIN, SOLZSBMG, SOLZSZVE, ST, ST1, ST2, VBEZB, VBEZBSO, VERGL, VSPHB, VSP, VSPN, VSPALV, VSPKVPV, VSPR, W1STKL5, W2STKL5, W3STKL5, X, Y, ZRE4, ZRE4J, ZRE4VP, ZRE4VPR, ZTABFB, ZVBEZ, ZVBEZJ, ZVE, ZX, ZZX, BK, BKS, LSTLZZ, SOLZLZZ, SOLZS, STS, VFRB, VFRBS1, VFRBS2, WVFRB, WVFRBO, WVFRBM
        if STS.compareTo(BigDecimal.ZERO) == -1:
            if MBV.compareTo(BigDecimal.ZERO) == 0:
                pass
            else:
                LSTLZZ = LSTLZZ.add(STS)
                if LSTLZZ.compareTo(BigDecimal.ZERO) == -1:
                    LSTLZZ = BigDecimal.ZERO
                SOLZLZZ = SOLZLZZ.add(STS.multiply(BigDecimal.valueOf(5.5).divide(ZAHL100))).setScale(0, BigDecimal.ROUND_DOWN)
                if SOLZLZZ.compareTo(BigDecimal.ZERO) == -1:
                    SOLZLZZ = BigDecimal.ZERO
                BK = BK.add(STS)
                if BK.compareTo(BigDecimal.ZERO) == -1:
                    BK = BigDecimal.ZERO
            STS = BigDecimal.ZERO
            SOLZS = BigDecimal.ZERO
        else:
            MSOLZSTS()
        if R > 0:
            BKS = STS
        else:
            BKS = BigDecimal.ZERO
    def MSOLZSTS():
        nonlocal af, AJAHR, ALTER1, ALV, f, JFREIB, JHINZU, JRE4, JRE4ENT, JVBEZ, KRV, KVZ, LZZ, LZZFREIB, LZZHINZU, MBV, PKPV, PKPVAGZ, PKV, PVA, PVS, PVZ, R, RE4, SONSTB, SONSTENT, STERBE, STKL, VBEZ, VBEZM, VBEZS, VBS, VJAHR, ZKF, ZMVB, ALTE, ANP, ANTEIL1, AVSATZAN, BBGKVPV, BBGRVALV, BMG, DIFF, EFA, FVB, FVBSO, FVBZ, FVBZSO, GFB, HBALTE, HFVB, HFVBZ, HFVBZSO, HOCH, J, JBMG, JLFREIB, JLHINZU, JW, K, KFB, KVSATZAN, KZTAB, LSTJAHR, LSTOSO, LSTSO, MIST, PKPVAGZJ, PVSATZAN, RVSATZAN, RW, SAP, SOLZFREI, SOLZJ, SOLZMIN, SOLZSBMG, SOLZSZVE, ST, ST1, ST2, VBEZB, VBEZBSO, VERGL, VSPHB, VSP, VSPN, VSPALV, VSPKVPV, VSPR, W1STKL5, W2STKL5, W3STKL5, X, Y, ZRE4, ZRE4J, ZRE4VP, ZRE4VPR, ZTABFB, ZVBEZ, ZVBEZJ, ZVE, ZX, ZZX, BK, BKS, LSTLZZ, SOLZLZZ, SOLZS, STS, VFRB, VFRBS1, VFRBS2, WVFRB, WVFRBO, WVFRBM
        if ZKF.compareTo(BigDecimal.ZERO) == 1:
            SOLZSZVE= ZVE.subtract(KFB)
        else:
            SOLZSZVE= ZVE
        if SOLZSZVE.compareTo(BigDecimal.ONE) == -1:
            SOLZSZVE= BigDecimal.ZERO
            X= BigDecimal.ZERO
        else:
            X= SOLZSZVE.divide(BigDecimal.valueOf(KZTAB), 0, BigDecimal.ROUND_DOWN)
        if STKL < 5:
            UPTAB26()
        else:
            MST5_6()
        SOLZSBMG= ST.multiply(BigDecimal.valueOf(f)).setScale(0,BigDecimal.ROUND_DOWN)
        if SOLZSBMG.compareTo(SOLZFREI) == 1:
            SOLZS= STS.multiply(BigDecimal.valueOf(5.5)).divide(ZAHL100, 0, BigDecimal.ROUND_DOWN)
        else:
            SOLZS= BigDecimal.ZERO
    def MOSONST():
        nonlocal af, AJAHR, ALTER1, ALV, f, JFREIB, JHINZU, JRE4, JRE4ENT, JVBEZ, KRV, KVZ, LZZ, LZZFREIB, LZZHINZU, MBV, PKPV, PKPVAGZ, PKV, PVA, PVS, PVZ, R, RE4, SONSTB, SONSTENT, STERBE, STKL, VBEZ, VBEZM, VBEZS, VBS, VJAHR, ZKF, ZMVB, ALTE, ANP, ANTEIL1, AVSATZAN, BBGKVPV, BBGRVALV, BMG, DIFF, EFA, FVB, FVBSO, FVBZ, FVBZSO, GFB, HBALTE, HFVB, HFVBZ, HFVBZSO, HOCH, J, JBMG, JLFREIB, JLHINZU, JW, K, KFB, KVSATZAN, KZTAB, LSTJAHR, LSTOSO, LSTSO, MIST, PKPVAGZJ, PVSATZAN, RVSATZAN, RW, SAP, SOLZFREI, SOLZJ, SOLZMIN, SOLZSBMG, SOLZSZVE, ST, ST1, ST2, VBEZB, VBEZBSO, VERGL, VSPHB, VSP, VSPN, VSPALV, VSPKVPV, VSPR, W1STKL5, W2STKL5, W3STKL5, X, Y, ZRE4, ZRE4J, ZRE4VP, ZRE4VPR, ZTABFB, ZVBEZ, ZVBEZJ, ZVE, ZX, ZZX, BK, BKS, LSTLZZ, SOLZLZZ, SOLZS, STS, VFRB, VFRBS1, VFRBS2, WVFRB, WVFRBO, WVFRBM
        ZRE4J= (JRE4.divide (ZAHL100)).setScale (2, BigDecimal.ROUND_DOWN)
        ZVBEZJ= (JVBEZ.divide (ZAHL100)).setScale (2, BigDecimal.ROUND_DOWN)
        JLFREIB= JFREIB.divide (ZAHL100, 2, BigDecimal.ROUND_DOWN)
        JLHINZU= JHINZU.divide (ZAHL100, 2, BigDecimal.ROUND_DOWN)
        MRE4()
        MRE4ABZ()
        ZRE4VP = ZRE4VP.subtract(JRE4ENT.divide(ZAHL100))
        MZTABFB()
        VFRBS1 = ((ANP.add(FVB.add(FVBZ))).multiply(ZAHL100)).setScale(2,BigDecimal.ROUND_DOWN)
        MLSTJAHR()
        WVFRBO = ((ZVE.subtract(GFB)).multiply(ZAHL100)).setScale(2, BigDecimal.ROUND_DOWN)
        if WVFRBO.compareTo(BigDecimal.ZERO) == -1:
            WVFRBO = BigDecimal.ZERO
        LSTOSO= ST.multiply (ZAHL100)
    def MRE4SONST():
        nonlocal af, AJAHR, ALTER1, ALV, f, JFREIB, JHINZU, JRE4, JRE4ENT, JVBEZ, KRV, KVZ, LZZ, LZZFREIB, LZZHINZU, MBV, PKPV, PKPVAGZ, PKV, PVA, PVS, PVZ, R, RE4, SONSTB, SONSTENT, STERBE, STKL, VBEZ, VBEZM, VBEZS, VBS, VJAHR, ZKF, ZMVB, ALTE, ANP, ANTEIL1, AVSATZAN, BBGKVPV, BBGRVALV, BMG, DIFF, EFA, FVB, FVBSO, FVBZ, FVBZSO, GFB, HBALTE, HFVB, HFVBZ, HFVBZSO, HOCH, J, JBMG, JLFREIB, JLHINZU, JW, K, KFB, KVSATZAN, KZTAB, LSTJAHR, LSTOSO, LSTSO, MIST, PKPVAGZJ, PVSATZAN, RVSATZAN, RW, SAP, SOLZFREI, SOLZJ, SOLZMIN, SOLZSBMG, SOLZSZVE, ST, ST1, ST2, VBEZB, VBEZBSO, VERGL, VSPHB, VSP, VSPN, VSPALV, VSPKVPV, VSPR, W1STKL5, W2STKL5, W3STKL5, X, Y, ZRE4, ZRE4J, ZRE4VP, ZRE4VPR, ZTABFB, ZVBEZ, ZVBEZJ, ZVE, ZX, ZZX, BK, BKS, LSTLZZ, SOLZLZZ, SOLZS, STS, VFRB, VFRBS1, VFRBS2, WVFRB, WVFRBO, WVFRBM
        MRE4()
        FVB= FVBSO
        MRE4ABZ()
        ZRE4VP = ZRE4VP.add(MBV.divide(ZAHL100)).subtract(JRE4ENT.divide(ZAHL100)).subtract(SONSTENT.divide(ZAHL100))
        FVBZ= FVBZSO
        MZTABFB()
        VFRBS2 = ((((ANP.add(FVB).add(FVBZ))).multiply(ZAHL100))).subtract(VFRBS1)
    def UPTAB26():
        nonlocal af, AJAHR, ALTER1, ALV, f, JFREIB, JHINZU, JRE4, JRE4ENT, JVBEZ, KRV, KVZ, LZZ, LZZFREIB, LZZHINZU, MBV, PKPV, PKPVAGZ, PKV, PVA, PVS, PVZ, R, RE4, SONSTB, SONSTENT, STERBE, STKL, VBEZ, VBEZM, VBEZS, VBS, VJAHR, ZKF, ZMVB, ALTE, ANP, ANTEIL1, AVSATZAN, BBGKVPV, BBGRVALV, BMG, DIFF, EFA, FVB, FVBSO, FVBZ, FVBZSO, GFB, HBALTE, HFVB, HFVBZ, HFVBZSO, HOCH, J, JBMG, JLFREIB, JLHINZU, JW, K, KFB, KVSATZAN, KZTAB, LSTJAHR, LSTOSO, LSTSO, MIST, PKPVAGZJ, PVSATZAN, RVSATZAN, RW, SAP, SOLZFREI, SOLZJ, SOLZMIN, SOLZSBMG, SOLZSZVE, ST, ST1, ST2, VBEZB, VBEZBSO, VERGL, VSPHB, VSP, VSPN, VSPALV, VSPKVPV, VSPR, W1STKL5, W2STKL5, W3STKL5, X, Y, ZRE4, ZRE4J, ZRE4VP, ZRE4VPR, ZTABFB, ZVBEZ, ZVBEZJ, ZVE, ZX, ZZX, BK, BKS, LSTLZZ, SOLZLZZ, SOLZS, STS, VFRB, VFRBS1, VFRBS2, WVFRB, WVFRBO, WVFRBM
        if X.compareTo(GFB.add(ZAHL1)) == -1:
            ST= BigDecimal.ZERO
        else:
            if X.compareTo (BigDecimal.valueOf(17800)) == -1:
                Y = (X.subtract(GFB)).divide(ZAHL10000, 6,BigDecimal.ROUND_DOWN)
                RW= Y.multiply (BigDecimal.valueOf(914.51))
                RW= RW.add (BigDecimal.valueOf(1400))
                ST= (RW.multiply (Y)).setScale (0, BigDecimal.ROUND_DOWN)
            else:
                if X.compareTo (BigDecimal.valueOf(69879)) == -1:
                    Y= (X.subtract (BigDecimal.valueOf(17799))).divide (ZAHL10000, 6, BigDecimal.ROUND_DOWN)
                    RW= Y.multiply (BigDecimal.valueOf(173.1))
                    RW= RW.add (BigDecimal.valueOf(2397))
                    RW= RW.multiply (Y)
                    ST= (RW.add (BigDecimal.valueOf(1034.87))).setScale (0, BigDecimal.ROUND_DOWN)
                else:
                    if X.compareTo (BigDecimal.valueOf(277826)) == -1:
                        ST= ((X.multiply (BigDecimal.valueOf(0.42))).subtract (BigDecimal.valueOf(11135.63))).setScale (0, BigDecimal.ROUND_DOWN)
                    else:
                        ST= ((X.multiply (BigDecimal.valueOf(0.45))).subtract (BigDecimal.valueOf(19470.38))).setScale (0, BigDecimal.ROUND_DOWN)
        ST= ST.multiply (BigDecimal.valueOf(KZTAB))
    MPARA()
    MRE4JL()
    VBEZBSO= BigDecimal.ZERO
    MRE4()
    MRE4ABZ()
    MBERECH()
    MSONST()
    return {k:int(v) for k,v in locals().items() if k in ('LSTLZZ','SOLZLZZ','BK','STS','SOLZS','BKS')}

NET_FIELDS=[('klasse','Steuerklasse (1–6)','1',1,6),('zkf','Kinderfreibetrag','0',0,20),('kids','Kinder insgesamt','0',0,30),('young','Kinder unter 25','0',0,30),('church','Kirchensteuer (%) – NRW 9, aus 0','0',0,9),('kvz','KV-Zusatzbeitrag gesamt (%)','2.9',0,20),('rv','Rentenversicherung (1 ja, 0 nein)','1',0,1),('av','Arbeitslosenversicherung (1 ja, 0 nein)','1',0,1),('pkv','Private KV/PV (1 ja, 0 nein)','0',0,1),('private','Private Basisbeiträge KV/PV monatlich (€)','0',0,10000),('subsidy','Arbeitgeberzuschuss private KV/PV (€)','0',0,10000),('freib','Monatlicher Steuerfreibetrag (€)','0',0,10000),('factor','Faktor bei IV (1 ohne Faktor)','1',0.001,1),('pension_tax','Pensionskasse steuerfrei (1 ja, 0 nein)','0',0,1),('pension_sv','Pensionskasse SV-frei (1 ja, 0 nein)','0',0,1)]
NET_FIELDS += [('ska','SKA-Arbeitnehmerbeitrag (%)','0.8',0,10),('advance','Monatlicher Abschlag (€)','0',0,10000)]
NET_FIELDS += [('kug_level','KuG-Leistungssatz (0 automatisch, 1 = 67 %, 2 = 60 %)','0',0,2)]
NET_FIELDS += [('vl_enabled','Arbeitgeber-VL berücksichtigen (ab diesem Monat)','0',0,1),('vl','Monatliche Arbeitgeber-VL zur Pensionskasse (€)','0',0,10000)]
NET_BOOL={'rv','av','pkv','pension_tax','pension_sv','vl_enabled'}
def net_config(uid,year=None,month=None):
    return _sm_payroll.net_config(uid, year, month, db=db, NET_FIELDS=NET_FIELDS)
def net_correction(uid,year,month):
    return _sm_payroll.net_correction(uid, year, month, db=db)
def net_month_inputs(uid,year,month,rows,cfg,wc,rule):
    return _sm_payroll.net_month_inputs(uid, year, month, rows, cfg, wc, rule, month_totals=month_totals, net_correction=net_correction, cents_round=cents_round, MONTHS=MONTHS, scheduled=scheduled)
KUG_URL='https://www.arbeitsagentur.de/api/download/datei/tabelle-zur-berechnung-des-kurzarbeitergeldes_ba055418.pdf'
def parse_kug_pdf(raw,year):
    if not raw.startswith(b'%PDF-') or len(raw)>5*1024*1024: raise ValueError('Ungültige PDF-Datei oder größer als 5 MB.')
    try:
        text=subprocess.run(['pdftotext','-layout','-','-'],input=raw,stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=30,check=True).stdout.decode('utf-8')
    except (OSError,subprocess.SubprocessError,UnicodeError) as e: raise ValueError('PDF-Tabelle konnte nicht gelesen werden (pdftotext erforderlich).') from e
    return parse_kug_text(text,year)
def parse_kug_text(text,year):
    if not re.search(r'ab\s+Januar\s+'+str(year)+r'\b',text,re.I) or 'Kurzarbeitergeld' not in text: raise ValueError('Die Tabelle gehört nicht zum gewählten Jahr.')
    # Layout extraction: the final six currency fields follow the integer Leistungssatz.
    amount=r'\d[\d.]*,\d{2}'
    pattern=re.compile(r'(?<!\S)([12])\s+('+amount+r')\s+('+amount+r')\s+('+amount+r')\s+('+amount+r')\s+('+amount+r')\s+('+amount+r')\s*$')
    data={1:[],2:[]}
    for line in text.splitlines():
        match=pattern.search(line)
        if not match: continue
        level=int(match[1]); values=[int(v.replace('.','').replace(',','')) for v in match.groups()[1:]]
        index=len(data[level])+1
        if values[0]!=index*(1072 if level==1 else 960) or any(v<0 or v>values[0] for v in values): raise ValueError('Tabellenfolge oder Leistungssätze unplausibel.')
        data[level].append(values)
    if len(data[1])!=len(data[2]) or len(data[1])<300 or (year==2026 and len(data[1])!=423): raise ValueError('Amtliche Tabelle nicht vollständig erkannt.')
    return {str(k):v for k,v in data.items()}
def store_kug(raw,year):
    values=parse_kug_pdf(raw,year)
    with db() as c:c.execute('INSERT INTO kug_tables VALUES(?,?,?,?) ON CONFLICT(year) DO UPDATE SET payload=excluded.payload,sha256=excluded.sha256,received=excluded.received',(year,json.dumps(values),hashlib.sha256(raw).hexdigest(),datetime.now(ZoneInfo('Europe/Berlin')).isoformat()))
def refresh_kug(year):
    with urlopen(URLRequest(KUG_URL,headers={'User-Agent':'Stunden-Manager/1.0'}),timeout=25) as res: raw=res.read(5*1024*1024+1)
    store_kug(raw,year)
def kug_index(table,gross,level):
    return _sm_payroll.kug_index(table, gross, level)
def kug_lookup(table,gross,klasse,level):
    return _sm_payroll.kug_lookup(table, gross, klasse, level, kug_index=kug_index)
def kug_auto_entgelte(x,q,svreg):
    return _sm_payroll.kug_auto_entgelte(x, q, svreg, hour_amount=hour_amount)

def kug_estimate(uid,year,month,x,q,svreg):
    return _sm_payroll.kug_estimate(uid, year, month, x, q, svreg, kug_auto_entgelte=kug_auto_entgelte, cents_round=cents_round, db=db, kug_lookup=kug_lookup)
def kug_section(s,year):
    return _sm_ui.kug_section(s, year, KUG_URL=KUG_URL, db=db, hidden=hidden, html=html)
@app.post('/kug-refresh')
def kug_refresh(r:Request,csrf:str=Form(...),year:int=Form(...)):
    s=session(r)
    if not s or not secrets.compare_digest(csrf,s['csrf']):return PlainTextResponse('Ungültige Anfrage',403)
    try: refresh_kug(year)
    except Exception as exc:
        _sm_log.report('kug-refresh',exc)
        return settings_page(s,'Abruf fehlgeschlagen oder Tabelle passt nicht zum Jahr. Bitte PDF manuell hochladen.',400,year)
    return settings_page(s,'KuG-Tabelle erfolgreich gespeichert.',year=year)
@app.post('/kug-upload')
def kug_upload(r:Request,csrf:str=Form(...),year:int=Form(...),pdf:UploadFile=File(...)):
    s=session(r)
    if not s or not secrets.compare_digest(csrf,s['csrf']):return PlainTextResponse('Ungültige Anfrage',403)
    try: store_kug(pdf.file.read(5*1024*1024+1),year)
    except ValueError as e:return settings_page(s,str(e),400,year)
    finally:pdf.file.close()
    return settings_page(s,'KuG-Tabelle erfolgreich gespeichert.',year=year)

def net_advance(q,cor,net):
    return _sm_payroll.net_advance(q, cor, net, cents_round=cents_round)

def net_calculate(uid,year,month,n,rows=None,details=None):
    return _sm_payroll.net_calculate(uid, year, month, n, rows, details, config=config, rules=rules, winter_config=winter_config, annual_rows=annual_rows, net_month_inputs=net_month_inputs, net_config=net_config, scheduled=scheduled, hour_amount=hour_amount, cents_round=cents_round, pap2026=pap2026, net_advance=net_advance, kug_estimate=kug_estimate, money=money, MONTHS=MONTHS, fmt=fmt, kug_auto_entgelte=kug_auto_entgelte, db=db, kug_index=kug_index, kug_lookup=kug_lookup, net_display=net_display)
def net_positions_form(s,year,month):
    correction=net_correction(s['user_id'],year,month)
    positions=_sm_payroll.correction_positions(correction,cents_round=cents_round)
    return _sm_ui.net_positions_form(s,year,month,positions,positions_revision(positions), MONTHS=MONTHS, hidden=hidden, html=html)

def net_correction_form(s,year,month):
    return _sm_ui.net_correction_form(s, year, month, MONTHS=MONTHS, hidden=hidden, html=html, net_correction=net_correction)

@app.post('/nettolohn-positionen')
async def save_net_positions(r:Request):
    s=session(r)
    if not s: return PlainTextResponse('Ungültige Anfrage',403)
    f=await r.form()
    if not secrets.compare_digest(str(f.get('csrf','')),s['csrf']):
        return PlainTextResponse('Ungültige Anfrage',403)
    try:
        year=int(f['year']); month=int(f['month'])
        if not 2000<=year<=2100 or not 1<=month<=12: raise ValueError()
        fields=[f.getlist(key) for key in ('name','amount','tax','sv','soka')]
        count=len(fields[0])
        if not 1<=count<=51 or any(len(values)!=count for values in fields): raise ValueError()
        if not all(isinstance(value,str) for values in fields for value in values): raise ValueError()
        removed={int(i) for i in f.getlist('remove')}
        if not removed<=set(range(count-1)): raise ValueError()
    except (ValueError,TypeError,KeyError):
        return PlainTextResponse('Ungültige Anfrage für Monatspositionen.',400)

    raw_revision=f.get('revision','')
    revision=raw_revision if isinstance(raw_revision,str) and re.fullmatch(r'[0-9a-f]{64}',raw_revision) else ''
    draft=[dict(name=name[:80],amount=amount[:12],tax=tax,sv=sv,soka=soka)
           for name,amount,tax,sv,soka in zip(*fields)]

    def show_error(message,status=400,row=None):
        body=_sm_ui.net_positions_form(
            s,year,month,draft[:-1],revision, MONTHS=MONTHS, hidden=hidden, html=html,
            new_position=draft[-1], removed=removed, error=message, error_row=row,
            conflicted=status==409,
        )
        return page(body,s,'/nettolohn',status)

    key=(s['user_id'],year,month)
    with db() as c:
        c.execute('BEGIN IMMEDIATE')
        row=c.execute('SELECT payload FROM net_corrections WHERE user_id=? AND year=? AND month=?',key).fetchone()
        correction=json.loads(row[0]) if row else {}
        old=_sm_payroll.correction_positions(correction,cents_round=cents_round)
        if count!=len(old)+1 or not secrets.compare_digest(revision,positions_revision(old)):
            return show_error('Die Positionen wurden inzwischen geändert. Deine Eingaben stehen unten zum Abgleich. Öffne den aktuellen Stand, bevor du sie erneut einträgst.',409)
        positions=[]
        for i,(name,amount,tax,sv,soka) in enumerate(zip(*fields)):
            name=name.strip(); amount=amount.strip().replace(',','.')
            if i in removed or (i==count-1 and not name and not amount): continue
            if not 1<=len(name)<=80 or any(ord(char)<32 for char in name):
                return show_error('Bitte eine Bezeichnung mit höchstens 80 Zeichen eingeben.',row=i)
            if not re.fullmatch(r'[+-]?[0-9]{1,7}(?:\.[0-9]{1,2})?',amount):
                return show_error('Bitte einen Betrag mit höchstens zwei Nachkommastellen eingeben.',row=i)
            cents=int(Decimal(amount)*100)
            if not 0<abs(cents)<=100000000:
                return show_error('Der Betrag muss ungleich null sein und darf höchstens 1.000.000 € betragen.',row=i)
            if tax not in ('none','regular','once') or sv not in ('none','regular','once'):
                return show_error('Bitte Lohnsteuer und Sozialversicherung zuordnen.',row=i)
            if soka not in ('yes','no') and not (soka=='legacy' and i<len(old) and old[i]['soka']=='legacy'):
                return show_error('Bitte SOKA-BAU zuordnen.',row=i)
            positions.append(dict(name=name,cents=cents,tax=tax,sv=sv,soka=soka))
        if len(positions)>50:
            return show_error('Pro Monat sind bis zu 50 Positionen möglich.')
        # Keep the original value in the payload. Calculation uses only the list once saved.
        correction['positions']=positions
        c.execute('INSERT INTO net_corrections VALUES(?,?,?,?) ON CONFLICT(user_id,year,month) DO UPDATE SET payload=excluded.payload',(*key,json.dumps(correction)))
    return redirect(f'/nettolohn?year={year}&month={month}#abrechnungspositionen')

def positions_revision(positions):
    return hashlib.sha256(json.dumps(positions,sort_keys=True).encode()).hexdigest()

@app.post('/nettolohn-korrektur')
async def save_net_correction(r:Request):
    s=session(r); f=await r.form()
    if not s or not secrets.compare_digest(str(f.get('csrf','')),s['csrf']):return PlainTextResponse('Ungültige Anfrage',403)
    try:
        year=int(f['year']); month=int(f['month']); cor={}
        if not 2000<=year<=2100 or not 1<=month<=12: raise ValueError()
        keys=('hours','vac','kug','kug_soll','kug_ist','winter','advance','annual','ska_actual','winter_hours','payout_adjust')
        # Older forms may still submit the payout field. The current correction form leaves it alone.
        if 'payout_actual' in f: keys+=('payout_actual',)
        for k in keys:
            text=str(f.get(k,'')).strip().replace(',','.')
            if not text:
                cor[k]='0' if k in ('hours','gross','winter_hours','payout_adjust') else ''; continue
            v=Decimal(text); limit=Decimal(744 if k in ('hours','winter_hours') else 1000000)
            if not v.is_finite() or not (-limit if k in ('hours','gross','winter_hours','payout_adjust') else 0)<=v<=limit:raise ValueError()
            cor[k]=str(v)
        cor['note']=str(f.get('note',''))[:500]
    except (ValueError,KeyError,InvalidOperation):return PlainTextResponse('Ungültige Korrekturwerte.',400)
    with db() as c:
        c.execute('BEGIN IMMEDIATE')
        key=(s['user_id'],year,month)
        row=c.execute('SELECT payload FROM net_corrections WHERE user_id=? AND year=? AND month=?',key).fetchone()
        current=json.loads(row[0]) if row else {}
        current.update(cor)
        c.execute('INSERT INTO net_corrections VALUES(?,?,?,?) ON CONFLICT(user_id,year,month) DO UPDATE SET payload=excluded.payload',(*key,json.dumps(current)))
    return redirect(f'/nettolohn?year={year}&month={month}')

@app.post('/nettolohn-vergleich')
async def save_net_comparison(r:Request):
    s=session(r)
    if not s: return PlainTextResponse('Ungültige Anfrage',403)
    f=await r.form()
    if not secrets.compare_digest(str(f.get('csrf','')),s['csrf']):
        return PlainTextResponse('Ungültige Anfrage',403)
    try:
        year=int(f['year']); month=int(f['month'])
        if not 2000<=year<=2100 or not 1<=month<=12: raise ValueError()
    except (ValueError,TypeError,KeyError):
        return PlainTextResponse('Ungültiger Abrechnungsmonat.',400)
    fields=(('payout_actual','Tatsächliche Auszahlung',()),)+_sm_ui.NET_COMPARISON_FIELDS
    draft={key:str(f.get(key,'')).strip()[:32] for key,_,_ in fields}
    actual={}
    for key,label,_ in fields:
        text=draft[key]
        if not text:
            continue
        if not re.fullmatch(r'[0-9]{1,7}(?:[.,][0-9]{1,2})?',text) or Decimal(text.replace(',','.'))>1000000:
            return net_page(s,year,month,comparison=(draft,key,f'{label}: Bitte einen Betrag von 0 bis 1.000.000 € mit höchstens zwei Nachkommastellen eingeben.'),status=400)
        actual[key]=int(Decimal(text.replace(',','.'))*100)
    payout=actual.pop('payout_actual',None)
    with db() as c:
        c.execute('BEGIN IMMEDIATE')
        key=(s['user_id'],year,month)
        row=c.execute('SELECT payload FROM net_corrections WHERE user_id=? AND year=? AND month=?',key).fetchone()
        current=json.loads(row[0]) if row else {}
        current['payout_actual']='' if payout is None else str(Decimal(payout)/100)
        current['statement_actual']=actual
        c.execute('INSERT INTO net_corrections VALUES(?,?,?,?) ON CONFLICT(user_id,year,month) DO UPDATE SET payload=excluded.payload',(*key,json.dumps(current)))
    return redirect(f'/nettolohn?year={year}&month={month}&vergleich=gespeichert#abrechnungsvergleich')

def net_display(value):
    return _sm_payroll.net_display(value, money=money)
def net_diagnostics(details):
    return _sm_ui.net_diagnostics(details, html=html)
def net_page(s,year,month,message='',*,comparison=None,status=200):
    return _sm_ui.net_page(s, year, month, message, comparison=comparison, status=status, Decimal=Decimal, MONTHS=MONTHS, NET_BOOL=NET_BOOL, NET_FIELDS=NET_FIELDS, PlainTextResponse=PlainTextResponse, annual_rows=annual_rows, cents_round=cents_round, hidden=hidden, html=html, net_calculate=net_calculate, net_config=net_config, net_correction=net_correction, net_correction_form=net_correction_form, net_positions_form=net_positions_form, net_diagnostics=net_diagnostics, net_display=net_display, page=page, vacation_pay_form=vacation_pay_form, yearnav=yearnav)
@app.post('/nettolohn-werte')
async def save_net(r:Request):
    s=session(r); f=await r.form()
    if not s or not secrets.compare_digest(str(f.get('csrf','')),s['csrf']):return PlainTextResponse('Ungültige Anfrage',403)
    try:
        year=int(f['year']); month=int(f['month']); n={}
        if not 2000<=year<=2100 or not 1<=month<=12:raise ValueError()
        for k,label,default,lo,hi in NET_FIELDS:
            v=Decimal(str(f.get(k, default) if k in ('vl_enabled','vl') else f[k]).replace(',','.'))
            if not v.is_finite() or not Decimal(str(lo))<=v<=Decimal(str(hi)) or (k in ('klasse','kids','young','rv','av','pkv','pension_tax','pension_sv','kug_level','vl_enabled') and v!=int(v)):raise ValueError()
            n[k]=str(v)
        if Decimal(n['vl']) != Decimal(n['vl']).quantize(Decimal('.01')):raise ValueError()
        if Decimal(n['young'])>Decimal(n['kids']) or Decimal(n['subsidy'])>Decimal(n['private']) or Decimal(n['church']) not in (0,8,9):raise ValueError()
    except (ValueError,KeyError,InvalidOperation):return PlainTextResponse('Ungültige Berechnungsparameter.',400)
    with db() as c:c.execute('INSERT INTO net_effective VALUES(?,?,?) ON CONFLICT(user_id,period) DO UPDATE SET payload=excluded.payload',(s['user_id'],year*12+month,json.dumps(n)))
    return redirect(f'/nettolohn?year={year}&month={month}')

@app.get('/netto')
def legacy_net(r:Request):
    query=r.url.query
    return redirect('/nettolohn'+('?' + query if query else ''))

def au_metrics(periods, block, today):
    return _sm_au.au_metrics(periods, block, today)

def au_icd_parts(value):
    return _sm_au.au_icd_parts(value)

def au_icd_key(value):
    return _sm_au.au_icd_key(value)

def au_display_label(g):
    return _sm_au.au_display_label(g)

def au_icd_union(*values):
    return _sm_au.au_icd_union(*values, au_icd_parts=au_icd_parts)

def au_match_groups(groups, value, exclude=0):
    return _sm_au.au_match_groups(groups, value, exclude, au_icd_key=au_icd_key, au_icd_parts=au_icd_parts)

def au_groups(uid):
    return _sm_au.au_groups(uid, db=db, au_display_label=au_display_label)


def au_restore_original_day(c, uid, day_text):
    return _sm_au.au_restore_original_day(c, uid, day_text)


def au_sync_range(c, uid, gid, pid, start, end):
    return _sm_au.au_sync_range(c, uid, gid, pid, start, end, au_restore_original_day=au_restore_original_day)


def au_release_period(c, uid, gid, pid):
    return _sm_au.au_release_period(c, uid, gid, pid, au_restore_original_day=au_restore_original_day)


def au_backfill_work_days():
    return _sm_au.au_backfill_work_days(db=db, au_sync_range=au_sync_range)


def au_startup_au_migration():
    """Compatibility entry point; schema creation is centralized."""
    migrate_schema()
    au_backfill_work_days()

init()
with db() as _tg_db:
    _tg.migrate(_tg_db)

def au_parse_date(value):
    return _sm_au.au_parse_date(value)

def au_page(s, opened=0, sync_skipped=0):
    return _sm_ui.au_page(s, opened, sync_skipped, ZoneInfo=ZoneInfo, au_display_label=au_display_label, au_groups=au_groups, au_match_groups=au_match_groups, au_metrics=au_metrics, date=date, datetime=datetime, db=db, html=html, money=money, page=page, timedelta=timedelta)

@app.get('/au')
def au_get(r:Request, opened:int=0, sync_skipped:int=0):
    s=session(r); return au_page(s,opened,sync_skipped) if s else redirect('/login')

@app.post('/au-gruppe')
async def au_group_save(r:Request):
    s=session(r); f=await r.form()
    if not s or not secrets.compare_digest(str(f.get('csrf','')),s['csrf']):return PlainTextResponse('Ungültige Anfrage',403)
    try:
        label=str(f.get('label','')).strip(); icd=au_icd_union(f.get('icd','')); raw_block=str(f.get('block','')).strip(); block=au_parse_date(raw_block) if raw_block else None; gid=int(f.get('gid',0)); rate=str(f.get('rate','')).strip(); rate=decimal_money(rate) if rate else None
        if len(label)>120 or len(icd)>250 or (block is not None and not 1900<=block.year<=2100):raise ValueError()
        if rate is not None and not 0<=rate<=100000:raise ValueError()
    except (ValueError,KeyError,InvalidOperation):return PlainTextResponse('Ungültige Angaben',400)
    uid=s['user_id']; values=(label,icd,block.isoformat() if block else '',rate,int(f.get('remind')=='1'),int(bool(block) and f.get('block_confirmed')=='1'))
    with db() as c:
        if gid:
            if not c.execute('UPDATE au_groups SET label=?,icd=?,block=?,rate=?,remind=?,block_confirmed=? WHERE id=? AND user_id=?',(*values,gid,uid)).rowcount:return PlainTextResponse('Nicht gefunden',404)
        else:gid=c.execute('INSERT INTO au_groups(user_id,label,icd,block,rate,remind,block_confirmed) VALUES(?,?,?,?,?,?,?)',(uid,*values)).lastrowid
    return redirect(f'/au?opened={gid}#au-{gid}')

@app.post('/au-zeitraum')
async def au_period_save(r:Request):
    s=session(r); f=await r.form()
    if not s or not secrets.compare_digest(str(f.get('csrf','')),s['csrf']):return PlainTextResponse('Ungültige Anfrage',403)
    try:
        gid=int(f['gid']); pid=int(f.get('pid',0)); deleting=(pid>0 and f.get('delete')=='1')
        if deleting:
            a=b=None
        else:
            a=au_parse_date(f['start']); b=au_parse_date(f['end'])
            if not 1900<=a.year<=b.year<=2100 or a>b or (b-a).days>1095:raise ValueError()
    except (ValueError,KeyError):return PlainTextResponse('Ungültiger Zeitraum',400)
    uid=s['user_id']; new_icd=au_icd_union(f.get('icd','')); skipped=0
    with db() as c:
        c.execute('BEGIN IMMEDIATE')
        group=c.execute('SELECT * FROM au_groups WHERE id=? AND user_id=?',(gid,uid)).fetchone()
        if not group:return PlainTextResponse('Nicht gefunden',404)
        if deleting:
            period=c.execute('SELECT id FROM au_periods WHERE id=? AND group_id=? AND user_id=?',(pid,gid,uid)).fetchone()
            if not period:return PlainTextResponse('AU-Zeitraum nicht gefunden',404)
            au_release_period(c,uid,gid,pid)
            c.execute('DELETE FROM au_periods WHERE id=? AND group_id=? AND user_id=?',(pid,gid,uid))
        else:
            if new_icd:
                combined=au_icd_union(group['icd'],new_icd)
                if len(combined)>250:return PlainTextResponse('ICD-Liste zu lang (maximal 250 Zeichen).',400)
                others=[dict(x) for x in c.execute('SELECT * FROM au_groups WHERE user_id=?',(uid,))]
                if au_match_groups(others,new_icd,gid) and f.get('icd_confirm')!='1':return PlainTextResponse('ICD-Code bereits in anderer Gruppe. Bitte Zuordnung prüfen und ggf. ausdrücklich bestätigen. Zurück im Browser.',400)
            if c.execute('SELECT 1 FROM au_periods WHERE user_id=? AND group_id<>? AND id<>? AND start<=? AND end>=?',(uid,gid,pid,b.isoformat(),a.isoformat())).fetchone():
                return PlainTextResponse('Überschneidung mit anderer Erkrankung. Hinzugetretene Erkrankung nicht doppelt zählen; bitte gemeinsam zuordnen.',400)
            if pid:
                if not c.execute('UPDATE au_periods SET start=?,end=? WHERE id=? AND group_id=? AND user_id=?',(a.isoformat(),b.isoformat(),pid,gid,uid)).rowcount:
                    return PlainTextResponse('AU-Zeitraum nicht gefunden',404)
            else:
                pid=c.execute('INSERT INTO au_periods(user_id,group_id,start,end) VALUES(?,?,?,?)',(uid,gid,a.isoformat(),b.isoformat())).lastrowid
            skipped=au_sync_range(c,uid,gid,pid,a,b)
            if new_icd:c.execute('UPDATE au_groups SET icd=? WHERE id=? AND user_id=?',(combined,gid,uid))
    suffix=f'&sync_skipped={skipped}' if skipped else ''
    return redirect(f'/au?opened={gid}{suffix}#au-{gid}')

@app.get('/au-icd.js')
def au_icd_script(r:Request):
    if not session(r):return PlainTextResponse('Nicht angemeldet',403)
    return Response(r"""(() => {
      const groups = [...document.querySelectorAll('.au-group[data-au-id]')];
      const split = v => String(v || '').split(/[,;\n]+/).map(x => x.trim()).filter(Boolean);
      const norm = v => String(v || '').trim().toUpperCase().replace(/\s+[GVAZ](?:\s+[LRB])?$/, '').replace(/\s+[LRB]$/, '').replace(/[.\s]/g,'');
      const keys = v => split(v).map(norm).filter(Boolean);
      const knownCodes = [...new Map(groups.flatMap(g => split(g.dataset.auIcd).map(code => [norm(code), code]))).values()];
      function matches(v, exclude) {const k=keys(v); return groups.filter(g=>g.dataset.auId!==exclude && keys(g.dataset.auIcd).some(x=>k.includes(x)));}
      function render(el, found, active) {
        el.replaceChildren();
        if (!active) {el.textContent=''; return;}
        if (!found.length) {el.textContent='Keine exakte Übereinstimmung in den erfassten Gruppen.'; return;}
        el.append('ICD bereits erfasst in: ');
        found.forEach((g,i)=>{if(i)el.append(', '); const a=document.createElement('a');a.href='#au-'+g.dataset.auId;a.textContent=g.dataset.auLabel;a.addEventListener('click',()=>{g.querySelector('details').open=true;});el.append(a);});
        el.append('. Bitte medizinischen Zusammenhang und Blockfrist prüfen.');
      }
      function attachAutocomplete(input) {
        const list=document.createElement('div'); list.className='au-suggestions'; list.setAttribute('role','listbox'); list.hidden=true;
        input.insertAdjacentElement('afterend',list);
        function updateSuggestions() {
          list.replaceChildren();
          const value=input.value || '';
          const cut=Math.max(value.lastIndexOf(','),value.lastIndexOf(';'),value.lastIndexOf('\n'));
          const prefix=cut>=0 ? value.slice(0,cut+1) : '';
          const token=(cut>=0 ? value.slice(cut+1) : value).trim();
          const needle=norm(token);
          if (!needle) {list.hidden=true;return;}
          const already=new Set(split(prefix).map(norm));
          const suggestions=knownCodes.filter(code=>{
            const key=norm(code);
            return key.startsWith(needle) && !already.has(key) && key!==needle;
          }).slice(0,8);
          if (!suggestions.length) {list.hidden=true;return;}
          suggestions.forEach(code=>{
            const button=document.createElement('button'); button.type='button'; button.className='au-suggestion';
            button.textContent=code; button.setAttribute('role','option');
            button.addEventListener('mousedown',e=>e.preventDefault());
            button.addEventListener('click',()=>{
              input.value=(prefix ? prefix.replace(/\s+$/,'')+' ' : '')+code;
              input.dispatchEvent(new Event('input',{bubbles:true}));
              input.focus(); list.hidden=true;
            });
            list.append(button);
          });
          list.hidden=false;
        }
        input.addEventListener('input',updateSuggestions);
        input.addEventListener('focus',updateSuggestions);
        input.addEventListener('keydown',e=>{if(e.key==='Escape')list.hidden=true;});
        document.addEventListener('click',e=>{if(e.target!==input && !list.contains(e.target))list.hidden=true;});
      }
      document.querySelectorAll('form input[name=icd]').forEach(input=>{
        const out=input.form.querySelector('.au-match');
        if(out){const update=()=>render(out,matches(input.value,input.form.elements.gid?.value||''),!!input.value.trim());input.addEventListener('input',update);update();}
        attachAutocomplete(input);
      });
      const search=document.getElementById('au-icd-search'); const out=document.getElementById('au-icd-results');
      if(search&&out){search.addEventListener('input',()=>render(out,matches(search.value,''),!!search.value.trim()));attachAutocomplete(search);}
    })();""",media_type='application/javascript')

@app.post('/au-merge')
async def au_merge(r:Request):
    s=session(r); f=await r.form()
    if not s or not secrets.compare_digest(str(f.get('csrf','')),s['csrf']):return PlainTextResponse('Ungültige Anfrage',403)
    try:
        gid=int(f['gid']); source=int(f['source'])
        if gid==source or f.get('confirm')!='1':raise ValueError()
    except (ValueError,KeyError):return PlainTextResponse('Zusammenführung nicht bestätigt',400)
    uid=s['user_id']
    with db() as c:
        c.execute('BEGIN IMMEDIATE')
        target=c.execute('SELECT * FROM au_groups WHERE id=? AND user_id=?',(gid,uid)).fetchone()
        other=c.execute('SELECT * FROM au_groups WHERE id=? AND user_id=?',(source,uid)).fetchone()
        if not target or not other:return PlainTextResponse('Nicht gefunden',404)
        if target['block'] and other['block'] and target['block']!=other['block']:return PlainTextResponse('Abweichende Blockfristen. Bitte zuerst mit der Krankenkasse klären und korrigieren.',409)
        if target['rate'] is not None and other['rate'] is not None and target['rate']!=other['rate']:return PlainTextResponse('Abweichende Krankengeldbeträge. Bitte zuerst klären und korrigieren.',409)
        icd=au_icd_union(target['icd'],other['icd'])
        if len(icd)>250:return PlainTextResponse('Gemeinsame ICD-Liste überschreitet 250 Zeichen.',409)
        periods=[dict(x) for x in c.execute('SELECT * FROM au_periods WHERE user_id=? AND group_id IN (?,?)',(uid,gid,source))]
        payload=json.dumps(dict(target=dict(target),source=dict(other),periods=periods),ensure_ascii=False)
        c.execute('INSERT INTO au_merge_history(user_id,created,payload) VALUES(?,?,?)',(uid,datetime.now(ZoneInfo('Europe/Berlin')).isoformat(),payload))
        block=target['block'] or other['block']; rate=target['rate'] if target['rate'] is not None else other['rate']
        # A merged group needs renewed verification even if one old group was confirmed.
        c.execute('UPDATE au_groups SET label=?,icd=?,block=?,rate=?,remind=?,block_confirmed=0 WHERE id=? AND user_id=?',(target['label'] or other['label'],icd,block,rate,max(target['remind'],other['remind']),gid,uid))
        c.execute('UPDATE au_periods SET group_id=? WHERE group_id=? AND user_id=?',(gid,source,uid))
        c.execute('INSERT OR IGNORE INTO au_reminders(group_id,due,threshold) SELECT ?,due,threshold FROM au_reminders WHERE group_id=?',(gid,source))
        c.execute('DELETE FROM au_reminders WHERE group_id=?',(source,))
        c.execute('DELETE FROM au_groups WHERE id=? AND user_id=?',(source,uid))
    return redirect(f'/au?opened={gid}#au-{gid}')

@app.get('/')
@app.get('/nettolohn')
@app.get('/uebersicht')
@app.get('/zusatzstunden')
@app.get('/einstellungen')
@app.get('/urlaub')
@app.get('/kalender')
def dashboard(r:Request,year:int|None=None,month:int|None=None):
    s=session(r)
    if not s:return redirect('/login')
    path=r.url.path; year=year if year is not None else datetime.now(ZoneInfo('Europe/Berlin')).year
    if not 2000<=year<=2100: return PlainTextResponse('Ungültiges Jahr',400)
    if path in ('/','/kalender'):
        month=month if month is not None else datetime.now(ZoneInfo('Europe/Berlin')).month
        if not 1<=month<=12: return PlainTextResponse('Ungültiger Monat',400)
        return calendar_page(s,year,month) if path=='/kalender' else entry_page(s,year,month,overtime_day=r.query_params.get('ueberstunden',''),open_day=r.query_params.get('tag',''))
    if path=='/nettolohn':
        month=month if month is not None else datetime.now(ZoneInfo('Europe/Berlin')).month
        if r.query_params.get('vergleich')=='gespeichert': return net_page(s,year,month,'Abrechnungsvergleich gespeichert.')
        return net_page(s,year,month)
    if path=='/einstellungen': return settings_page(s,year=year,section=r.query_params.get('bereich',''))
    if path=='/urlaub': return planning_page(s,year)
    return overview(s,year,path)
if __name__=='__main__':
    import getpass
    if '--refresh-kug' in sys.argv:
        year=int(sys.argv[-1])
        if '--if-missing' in sys.argv:
            with db() as c:
                existing=c.execute('SELECT 1 FROM kug_tables WHERE year=?',(year,)).fetchone()
            if existing: raise SystemExit(0)
        refresh_kug(year); raise SystemExit(0)
    if '--refresh-school' in sys.argv:
        raise SystemExit(0 if refresh_school() else 1)
    with db() as c: exists=c.execute('SELECT 1 FROM users LIMIT 1').fetchone()
    if not exists:
        name=input('App-Benutzername [benutzer]: ').strip() or 'benutzer'
        if len(name)>80: raise SystemExit('Benutzername zu lang')
        p=getpass.getpass('App-Passwort: ')
        if not PASSWORD_MIN_LENGTH<=len(p)<=256:
            raise SystemExit(f'Das Passwort muss {PASSWORD_MIN_LENGTH} bis 256 Zeichen lang sein.')
        if p!=getpass.getpass('Passwort wiederholen: '):
            raise SystemExit('Passwörter unterschiedlich; Skript erneut starten.')
        with db() as c: c.execute('INSERT INTO users(username,password_hash) VALUES (?,?)',(name,PH.hash(p)))
        print('App-Konto erstellt.')
    else: print('Bestehendes App-Konto bleibt erhalten.')
