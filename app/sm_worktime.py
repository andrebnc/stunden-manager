"""Arbeitszeitberechnung; Abhängigkeiten werden vom Hauptprogramm übergeben."""
from datetime import date, timedelta
from calendar import monthrange
from dateutil.easter import easter
import json
from fractions import Fraction

def nrw_holidays(year):
    e=easter(year)
    return {date(year,1,1):'Neujahr',e-timedelta(days=2):'Karfreitag',e+timedelta(days=1):'Ostermontag',date(year,5,1):'Tag der Arbeit',e+timedelta(days=39):'Christi Himmelfahrt',e+timedelta(days=50):'Pfingstmontag',e+timedelta(days=60):'Fronleichnam',date(year,10,3):'Tag der Deutschen Einheit',date(year,11,1):'Allerheiligen',date(year,12,25):'1. Weihnachtstag',date(year,12,26):'2. Weihnachtstag'}

def rules(uid, year, *, db, RULE_DEFAULTS):
    with db() as c: row=c.execute('SELECT payload FROM rules_config WHERE user_id=? AND year<=? ORDER BY year DESC LIMIT 1',(uid,year)).fetchone()
    return {**RULE_DEFAULTS,**(json.loads(row[0]) if row else {})}

def default_day(d, holidays, rule=None, *, RULE_DEFAULTS):
    rule=RULE_DEFAULTS if rule is None else rule
    a,b=rule['summer_start'],rule['winter_start']
    summer=a<=d.month<b if a<b else (d.month>=a or d.month<b) if a>b else False
    minutes=0 if d.weekday()>=5 or d in holidays else rule[('summer' if summer else 'winter')+('_week' if d.weekday()<4 else '_fri')]
    return {'minutes':minutes,'code':'F' if d in holidays else 'X' if d.weekday()>=5 else '', 'extra':0,'lfz':''}

def validate_entry_status(d, code, holiday):
    if code=='U' and (holiday or d.weekday()>=5):
        raise ValueError('Urlaub nur an regulären Arbeitstagen auswählen.')
    if holiday and code not in ('','F','K','KK'):
        raise ValueError('Feiertag: Arbeit, Feiertag, Krank oder Kinderkrankenschein auswählen.')

def credit_holiday(d):
    return d in nrw_holidays(d.year) or d in (easter(d.year),easter(d.year)+timedelta(days=49))

def holiday_credit(d, minutes, include_pay, rule):
    # All percentages are surcharges on the base: 200% adds twice the worked time.
    # The Sunday surcharge remains applicable to non-special Sunday holidays.
    if not minutes or not credit_holiday(d): return 0
    special=d in (easter(d.year),easter(d.year)+timedelta(days=49),date(d.year,5,1),date(d.year,12,25))
    pct=rule.get('calendar_sunday_pct',75) if d.weekday()==6 and not special else rule.get('calendar_holiday_pct',200)
    # Credit is stored/allocated in whole minutes; round half up once per day.
    return (0 if include_pay else minutes)+(minutes*pct+50)//100

def calendar_premium(d, minutes, rate, rule):
    # Only ordinary non-holiday Sunday work is paid as a cash premium.
    # Holiday work premiums are credited as time, not as payroll premiums.
    if not minutes or d.weekday()!=6 or credit_holiday(d): return (Fraction(0),)*3
    pct=rule.get('calendar_sunday_pct',75)
    value=Fraction(minutes*rate*pct,6000)
    if not rule.get('calendar_sfn_confirm',0): return value,Fraction(0),Fraction(0)
    cap=50
    taxfree=Fraction(minutes*min(rate,5000)*min(pct,cap),6000)
    svfree=Fraction(minutes*min(rate,2500)*min(pct,cap),6000)
    return value,taxfree,svfree

def status_minutes(d, previous, code, override=None, rule=None, *, ZERO_HOUR_CODES, default_day, nrw_holidays):
    if code in ZERO_HOUR_CODES: return 0
    if override is not None: return override
    if previous['code'] != code: return default_day(d,nrw_holidays(d.year),rule)['minutes']
    return previous['minutes']

def day_rows(user_id, year, *, db, nrw_holidays, rules, default_day):
    with db() as c:
        stored={r['day']:dict(r) for r in c.execute('SELECT * FROM work_days WHERE user_id=? AND day>=? AND day<?',(user_id,f'{year}-01-01',f'{year+1}-01-01'))}
        holiday_pay={r[0]:r[1] for r in c.execute('SELECT day,include_pay FROM holiday_work WHERE user_id=? AND day>=? AND day<?',(user_id,f'{year}-01-01',f'{year+1}-01-01'))}
    holidays=nrw_holidays(year)
    rule=rules(user_id,year)
    d=date(year,1,1)
    while d.year==year:
        v=stored.get(d.isoformat(),default_day(d,holidays,rule))
        if d.isoformat() in holiday_pay: v={**v,'holiday_pay':holiday_pay[d.isoformat()]}
        yield d,v,holidays.get(d,''),d.isoformat() in stored
        d+=timedelta(days=1)

def week_dates(beginn):
    d=date.fromisoformat(beginn)
    if not 2000<=d.year<=2100 or (d.day!=1 and d.weekday()!=0):
        raise ValueError('Ungültiger Wochenbeginn')
    count=min(7-d.weekday(),monthrange(d.year,d.month)[1]-d.day+1)
    return d,[d+timedelta(days=i) for i in range(count)]

def week_values(uid, days, *, day_rows):
    return {d:(v,h,saved) for y in {d.year for d in days} for d,v,h,saved in day_rows(uid,y) if d in days}

def overtime_rate(uid, year, *, db):
    with db() as c:
        row=c.execute('SELECT rate_cents FROM overtime_config WHERE user_id=? AND year<=? ORDER BY year DESC LIMIT 1',(uid,year)).fetchone()
    return row[0] if row else None

def winter_config(uid, year, *, db):
    with db() as c:
        row=c.execute('SELECT rate_cents,start_day FROM winter_config WHERE user_id=? AND year<=? ORDER BY year DESC LIMIT 1',(uid,year)).fetchone()
    return dict(row) if row else dict(rate_cents=100,start_day=15)

def winter_minutes(d, work, start_day, end_month=2):
    return work if d.month<=end_month or (d.month==12 and d.day>=start_day) else 0

def scheduled(d, rule=None, *, default_day):
    return default_day(d,{},rule)['minutes']

def calculate_day(d, v, holiday, au, limit, vacation_paid=True, rule=None, *, RULE_DEFAULTS, scheduled):
    rule=RULE_DEFAULTS if rule is None else rule
    code=v['code']; actual=v['minutes']; target=scheduled(d,rule)
    work=doctor=vac=sick=fest=sw=unpaid=0
    if code=='KK':
        pass
    elif code=='K':
        paid=v['lfz']=='Bezahlt' or (v['lfz']!='Unbezahlt' and au<=rule['lfz_days'])
        sick=target if paid else 0; unpaid=target-sick
    elif credit_holiday(d) and code=='' and actual:
        # Legacy days without explicit allocation keep the installed 1.1.35.2 behavior.
        work=actual if v.get('holiday_pay')==1 or (not holiday and 'holiday_pay' not in v) else 0
        fest=max(0,target-work-v['extra']) if holiday and work else target if holiday else 0
    elif holiday or code=='F':
        fest=target if holiday else 0
    elif code=='U': vac=target if vacation_paid else 0
    elif code in ('','SW','A'):
        work=actual
        if code=='A': doctor=min(limit,max(0,target-work))
        if code=='SW': sw=max(0,target-work)
    return dict(work=work,doctor=doctor,vac=vac,vac_unpaid=int(code=='U' and not holiday and d.weekday()<5 and not vacation_paid),sick=sick,fest=fest,sw=sw,unpaid=unpaid,extra=0 if code=='KK' else v['extra'],child=int(code=='KK' and target>0 and not holiday),long=int(work+doctor>=450),paid=work+doctor+vac+sick+fest)

