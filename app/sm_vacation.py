"""Urlaub und SOKA-BAU; Abhängigkeiten explizit übergeben."""
from datetime import date, timedelta
from calendar import monthrange
from decimal import Decimal
from fractions import Fraction

def vacation_pay_config(uid, year, *, db, vacation_pay_config):
    with db() as c:
        row=c.execute('SELECT opening_cents,rate FROM vacation_pay_config WHERE user_id=? AND year=?',(uid,year)).fetchone()
        actual=dict(c.execute('SELECT month,cents FROM vacation_pay_actual WHERE user_id=? AND year=?',(uid,year)).fetchall())
    if row: return row[0],Decimal(row[1]),actual
    if year>2026: return None,vacation_pay_config(uid,year-1)[1],actual
    return None,Decimal('16.63'),actual

def soka_config(uid, year, *, db, soka_config):
    with db() as c:
        r=c.execute('SELECT minimum,tariff_jan,tariff_apr FROM soka_rates WHERE user_id=? AND year=?',(uid,year)).fetchone()
        months={x[0]:(x[1],x[2]) for x in c.execute('SELECT month,gross,tariff FROM soka_month WHERE user_id=? AND year=?',(uid,year))}
        transfer=c.execute('SELECT amount FROM soka_transfer WHERE user_id=? AND year=?',(uid,year)).fetchone()
    if r: return Decimal(r[0]),r[1],r[2],months,Fraction(transfer[0]) if transfer else None
    if year>2026:
        minimum,j,a,_,_=soka_config(uid,year-1); tariff=a if a is not None else j
        return minimum,tariff,tariff,months,Fraction(transfer[0]) if transfer else None
    return Decimal('14.6'),None,None,months,Fraction(transfer[0]) if transfer else None

def soka_gains(group, rate, tariff, pct, minimum, amount, month, gross_override=None, *, hour_amount, adjustment=0):
    gross=hour_amount(sum(v['paid']-v['vac'] for v in group),rate)+amount+round(sum(v.get('ot_soka',0)+v.get('calendar_premium',0)-v.get('calendar_taxfree',0) for v in group)) if gross_override is None else gross_override
    if gross_override is None and adjustment:
        gross = max(0, gross + adjustment)
    ordinary=Fraction(gross)*Fraction(pct)/100
    sickness=Fraction(sum(v['unpaid'] for v in group)*tariff,60)*Fraction(minimum)/100
    # SW means actual receipt of seasonal KUG per the user's convention.
    seasonal=Fraction(sum(v['sw'] for v in group)*tariff,60)*Fraction(minimum)/100 if month in (12,1,2,3) else Fraction(0)
    return ordinary,sickness,seasonal

def reconcile_vacation_buckets(buckets, target_days, target_money, newest):
    """Keep older rates where compatible with the aggregate statement.
    Attribution of differences is an estimate, never a new earned entitlement."""
    target_days=Fraction(target_days); target_money=Fraction(target_money)
    buckets=[list(x) for x in buckets if x[1]>0]
    # Preserve oldest entitlement and its rate; allocate remainder to newest.
    result=[]; days=target_days; cash=target_money
    for origin,n,amount in buckets:
        if origin>=newest: break
        take=min(n,days); value=amount*take/n
        if value>cash and amount>0: take=min(take,cash*n/amount); value=amount*take/n
        if take>0: result.append([origin,take,value]); days-=take; cash-=value
    if days>0: result.append([newest,days,cash])
    elif result and cash: result[-1][2]+=cash
    elif cash: result.append([newest,Fraction(0),cash])
    return result

def consume_vacation(buckets, n):
    remaining=Fraction(n); total=Fraction(0)
    for bucket in buckets:
        origin,days,cash=bucket
        if days<=0 or not remaining: continue
        take=min(days,remaining); value=cash*take/days
        bucket[1]-=take; bucket[2]-=value; total+=value; remaining-=take
    return total

def apply_vacation_pay(uid, year, rows, cfg, rule, ignore_snapshots=False, *, vacation_pay_config, vacation_config, soka_config, has_prior_statement, soka_ledger, reconcile_vacation_buckets, vacation_ledger, vacation_days, consume_vacation, hour_amount, soka_gains, employer_vl, position_adjustment):
    opening,pct,actual=vacation_pay_config(uid,year); vc=vacation_config(uid,year)
    minimum,tjan,tapr,overrides,transfer=soka_config(uid,year)
    snapshots={} if ignore_snapshots else vc['snapshots']
    statement=vc.get('opening_statement'); days=Fraction(vc['carry'])
    opening_cash=Fraction(opening if opening is not None else transfer or 0)
    known=opening is not None or transfer is not None or not days
    buckets=[[year-1,days,opening_cash]] if days or opening_cash else []
    # Reconstruct previous-year composition only where a prior statement exists
    # before that year ended; otherwise the first opening statement is the seed.
    if year>2026 and (has_prior_statement(uid,year-1) or transfer is None and opening is None):
        previous=soka_ledger(uid,year-1)[-1]
        if previous['known']:
            buckets=[list(x) for x in previous['buckets']]
            opening_cash=Fraction(previous['transfer']); known=True
    if opening is not None and statement is None and not has_prior_statement(uid,year):
        opening_cash=Fraction(opening); known=True
    if statement is not None:
        opening_cash=Fraction(statement[1]); known=True
    if known:
        buckets=reconcile_vacation_buckets(buckets,days,opening_cash,year-1 if not any(x[0]<year-1 for x in buckets) else year-1)
    day_ledger=vacation_ledger({**vc,"snapshots":snapshots},vacation_days(uid,year)); ledger=[]
    for m in range(1,13):
        group=[v for d,v in rows if d.month==m]; paid=[v for v in group if v['vac']>0]
        rate=cfg['jan_cents'] if m<rule['raise_month'] else cfg['apr_cents']
        opening_balance=sum((x[2] for x in buckets),Fraction(0))
        rates=[(origin,n,amount/n) for origin,n,amount in buckets if n>0]
        calculated=consume_vacation(buckets,len(paid))
        forecast=round(calculated) if known else hour_amount(sum(v['vac'] for v in paid),rate)
        amount=actual.get(m,forecast) if paid else 0
        if known and m in actual and paid:
            # Reconcile a confirmed payout against remaining financial balances,
            # preferring the newest bucket; never create negative balances.
            delta=calculated-Fraction(amount)
            if delta>=0:
                live=[x for x in buckets if x[1]>0]
                if live: live[-1][2]+=delta
            else:
                for x in reversed(buckets):
                    take=min(x[2],-delta); x[2]-=take; delta+=take
                    if delta>=0: break
        for v in group: v['vac_money']=0; v['vac_estimate_missing']=int(bool(paid) and not known and m not in actual)
        if paid: paid[0]['vac_money']=amount
        override_gross,override_tariff=overrides.get(m,(None,None))
        tariff=override_tariff if override_tariff is not None else ((tjan if m<rule['raise_month'] else tapr) or rate)
        vl = employer_vl(m, sum(v['paid'] for v in group), sum(v['sw'] for v in group)) if override_gross is None else 0
        adjustment=position_adjustment(m) if override_gross is None else 0
        ordinary,sickness,seasonal=soka_gains(group,rate,tariff,pct,minimum,amount+vl,m,override_gross,adjustment=adjustment)
        rest=sum((x[2] for x in buckets),Fraction(0))
        gain=ordinary+sickness+seasonal
        current=next((x for x in buckets if x[0]==year),None)
        if current is None: current=[year,Fraction(0),Fraction(0)]; buckets.append(current)
        current[1]+=day_ledger[m-1]['pending']/12; current[2]+=gain
        if m==12 and not any(d.month==m for d in snapshots):
            # Day ledger and financial ledger must share the same end-of-year total.
            target=day_ledger[m-1]['next_balance']/12
            older=sum((x[1] for x in buckets if x is not current),Fraction(0))
            current[1]=max(Fraction(0),target-older)
        anchor=max((d for d in snapshots if d.month==m),default=None)
        if anchor is not None:
            target_days,target_cash=snapshots[anchor]
            buckets=reconcile_vacation_buckets(buckets,target_days,target_cash,year)
            known=True
        next_cash=sum((x[2] for x in buckets),Fraction(0))
        ledger.append(dict(month=m,opening=opening_balance,ordinary=ordinary,sickness=sickness,seasonal=seasonal,payout=amount,rest=rest,transfer=next_cash,known=known,actual=m in actual and bool(paid),statement=anchor is not None,outside=sum(v['sw'] for v in group) if m not in (12,1,2,3) else 0,rates=rates,buckets=[tuple(x) for x in buckets]))
    return ledger

def soka_ledger(uid, year, *, annual_rows, apply_vacation_pay, config, rules):
    # annual_rows supplies already classified LFZ / unpaid / vacation minutes.
    rows=list(annual_rows(uid,year,include_financial=False))
    return apply_vacation_pay(uid,year,rows,config(uid,year),rules(uid,year))

def unpaid_vacation_dates(uid, year, *, vacation_ledger, vacation_config, vacation_days):
    return {d for row in vacation_ledger(vacation_config(uid,year),vacation_days(uid,year)) for d in row['unpaid']}

def vacation_config(uid, year, *, db, soka_snapshots, has_prior_statement, opening_statement, vacation_config, vacation_carry, vacation_days):
    with db() as c: row=c.execute('SELECT * FROM vacation_config WHERE user_id=? AND year=?',(uid,year)).fetchone()
    cfg=dict(row) if row else dict(allowance=35,carry=0,applied=0)
    cfg['carry']=Fraction(str(cfg['carry']))
    with db() as c:
        periods=[(date.fromisoformat(r[0]),date.fromisoformat(r[1])) for r in c.execute('SELECT start,end FROM vacation_unpaid_periods WHERE user_id=?',(uid,))]
    cfg['employment_days']=employment_days(year,periods)
    cfg['snapshots']=soka_snapshots(uid,year)
    cfg['prior_statement']=has_prior_statement(uid,year)
    cfg['opening_statement']=opening_statement(uid,year)
    if cfg['opening_statement'] is not None:
        cfg['carry']=cfg['opening_statement'][0]
    elif cfg['prior_statement'] or (year>2026 and row is None):
        previous=vacation_config(uid,year-1)
        if row is None: cfg['allowance']=previous['allowance']
        cfg['carry']=vacation_carry(previous,vacation_days(uid,year-1))
    return cfg

def vacation_days(uid, year, *, day_rows):
    return {d for d,v,h,_ in day_rows(uid,year) if v['code']=='U' and d.weekday()<5 and not h}

def has_prior_statement(uid, year, *, db):
    with db() as c:
        return c.execute('SELECT 1 FROM soka_snapshots WHERE user_id=? AND day<? LIMIT 1',(uid,f'{year}-01-01')).fetchone() is not None

def opening_statement(uid, year, *, db):
    with db() as c:
        row=c.execute('SELECT days,cents FROM soka_snapshots WHERE user_id=? AND day=? ORDER BY id DESC LIMIT 1',(uid,f'{year-1}-12-31')).fetchone()
    return (Fraction(row[0]),row[1]) if row else None

def soka_snapshots(uid, year, *, db):
    with db() as c:
        rows=c.execute('SELECT day,days,cents FROM soka_snapshots WHERE user_id=? AND day>=? AND day<=? ORDER BY id',(uid,f'{year}-01-01',f'{year}-12-31')).fetchall()
    return {date.fromisoformat(r[0]):(Fraction(r[1]),r[2]) for r in rows}

def employment_days(year, periods):
    # Merge overlapping/adjacent unpaid intervals before applying the 14-day test.
    merged=[]
    for start,end in sorted(periods):
        if merged and start<=merged[-1][1]+timedelta(days=1):
            merged[-1]=(merged[-1][0],max(end,merged[-1][1]))
        else: merged.append((start,end))
    result={}
    for m in range(1,13):
        first=date(year,m,1); length=monthrange(year,m)[1]; last=date(year,m,length)
        excluded=sum(max(0,(min(last,b)-max(first,a)).days+1) for a,b in merged if (b-a).days+1>14)
        result[m]=30 if not excluded else max(0,min(30,length-excluded))
    return result

def monthly_gain(cfg,m):
    count=cfg.get('employment_days',{}).get(m,30)
    allowance=cfg['allowance']
    # Preserve explicitly configured nonstandard annual entitlements as a proportional estimate.
    divisor=Fraction(103,10) if allowance==35 else Fraction(12) if allowance==30 else None
    return Fraction(count,1)/divisor if divisor else Fraction(allowance*count,360)

def vacation_ledger(cfg, days):
    # A month-end statement is the available opening balance of NEXT month.
    # Work in exact twelfths of a day. Do not erase the current month's activity.
    balance=Fraction(cfg['carry'])*12
    snapshots=cfg.get('snapshots',{})
    result=[]; gain=Fraction(0); from_statement=bool(cfg.get('prior_statement')); old_balance=balance
    for m in range(1,13):
        opening=balance
        selected=sorted(d for d in days if d.month==m)
        paid=selected[:balance//12]; unpaid=selected[len(paid):]
        company=balance-12*len(selected)
        balance-=12*len(paid)
        old_balance=max(Fraction(0),old_balance-12*len(paid))
        pending=12*monthly_gain(cfg,m)
        anchors=sorted(d for d in snapshots if d.month==m)
        next_balance=balance+pending
        if anchors:
            next_balance=12*snapshots[anchors[-1]][0]
            old_balance=min(old_balance,next_balance)
        elif m==12:
            # Round only this year's remaining entitlement, not an older confirmed fraction.
            current=max(Fraction(0),next_balance-old_balance)/12
            next_balance=old_balance+12*((current+Fraction(1,2))//1)
        result.append(dict(month=m,gain=gain,opening=opening,paid=paid,unpaid=unpaid,rest=balance,company=company,pending=pending,anchors=anchors,next_balance=next_balance,from_statement=from_statement))
        balance=next_balance
        from_statement=bool(anchors)
        gain=Fraction(0) if anchors else pending
    return result

def vacation_carry(cfg, days, *, vacation_ledger):
    last=vacation_ledger(cfg,days)[-1]
    return last['next_balance']/12

def balances(cfg, days, *, vacation_ledger):
    return [(v['month'],Fraction(v['company'],12)) for v in vacation_ledger(cfg,days)]

def deficit(cfg, days, *, vacation_ledger):
    return [(v['month'],len(v['unpaid'])) for v in vacation_ledger(cfg,days) if v['unpaid']]

def new_deficits(cfg, before, after, *, deficit):
    previous=dict(deficit(cfg,before))
    return [(m,n) for m,n in deficit(cfg,after) if n>previous.get(m,0)]


def soka_deadline_status(origin, kind, as_of):
    """Regelfristen, keine Feststellung eines tatsächlichen Verfalls."""
    if kind not in ('regular','seasonal','sickness'):
        raise ValueError('Unbekannte Anspruchsart')
    expiry=date(origin+2,3,31) if kind=='sickness' else date(origin+1,12,31)
    compensation=expiry.replace(year=expiry.year+1)
    if as_of<=expiry:
        status='Reguläre Urlaubsfrist läuft'
    elif as_of<=compensation:
        status='Entschädigung prüfen (Regelfrist)'
    else:
        status='Regelfristen abgelaufen – Anspruch prüfen'
    return expiry,compensation,status


def soka_projection_risks(ledger, year):
    """First projected month per origin/stage; does not mutate balances."""
    seen=set(); result=[]
    for row in ledger:
        m=row['month']; start=date(year,m,1)
        for origin,days,rate in row['rates']:
            if days<=0 or start<=date(origin+1,12,31): continue
            stage='auch Krankheit' if start>date(origin+2,3,31) else 'Regulär/Kurzarbeit, Krankheit ggf. länger'
            key=origin,stage
            if key not in seen:
                seen.add(key); result.append((origin,m,days,stage))
    return result
