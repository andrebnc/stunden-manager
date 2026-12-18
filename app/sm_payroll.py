"""Lohnberechnung; Abhängigkeiten explizit übergeben."""
from datetime import date
from decimal import Decimal
import json

# SV-Grenzen in Cent pro Monat; Steuer-PAP separat (BMF 04.12.2026).
SV_CAPS = {2026: (581250, 845000), 2027: (637500, 885000)}

def month_totals(rows, m, cfg, wc, rule=None, *, MONTH_KEYS, RULE_DEFAULTS, hour_amount, winter_minutes):
    rule=RULE_DEFAULTS if rule is None else rule
    t={k:sum(v[k] for d,v in rows if d.month==m) for k in MONTH_KEYS}
    rate=cfg['jan_cents'] if m<rule['raise_month'] else cfg['apr_cents']
    bonus=sum(hour_amount(rule[f'bonus{i}_minutes'],cfg['jan_cents'] if i==1 else cfg['apr_cents']) for i in (1,2) if m==rule[f'bonus{i}_month'])
    pension=cfg['pension_cents'] if t['paid'] else 0
    t['vac_money']=sum(v.get('vac_money',hour_amount(v['vac'],rate)) for d,v in rows if d.month==m)
    t['ot_net']=round(sum(v.get('ot_net',0) for d,v in rows if d.month==m))
    t['ot_taxfree']=round(sum(v.get('ot_taxfree',0) for d,v in rows if d.month==m))
    t['ot_svfree']=round(sum(v.get('ot_svfree',0) for d,v in rows if d.month==m))
    for k in ('calendar_premium','calendar_taxfree','calendar_svfree'):
        t[k]=round(sum(v.get(k,0) for d,v in rows if d.month==m))
    gross=round(Decimal(t['paid']-t['vac'])*rate/60)+t['vac_money']+bonus-pension+t['ot_net']+t['calendar_premium']
    winter=hour_amount(sum(winter_minutes(d,v['work'],wc['start_day'],rule['winter_end']) for d,v in rows if d.month==m),wc['rate_cents'])
    return t,rate,bonus,pension,gross,winter

def net_config(uid, year=None, month=None, *, db, NET_FIELDS):
    with db() as c:
        row=c.execute('SELECT payload FROM net_config WHERE user_id=?',(uid,)).fetchone()
        effective=c.execute('SELECT payload FROM net_effective WHERE user_id=? AND period<=? ORDER BY period DESC LIMIT 1',(uid,year*12+month)).fetchone() if year is not None else None
    return {**{k:v for k,l,v,lo,hi in NET_FIELDS},**(json.loads(row[0]) if row else {}),**(json.loads(effective[0]) if effective else {})}

def net_correction(uid, year, month, *, db):
    with db() as c: row=c.execute('SELECT payload FROM net_corrections WHERE user_id=? AND year=? AND month=?',(uid,year,month)).fetchone()
    return {**dict(hours='0',gross='0',vac='',kug='',kug_soll='',kug_ist='',winter='',advance='',annual='',ska_actual='',winter_hours='0',payout_adjust='0',payout_actual='',note=''),**(json.loads(row[0]) if row else {})}

def correction_positions(correction, *, cents_round):
    if 'positions' in correction:
        return correction['positions']
    amount = cents_round(Decimal(correction.get('gross', '0')) * 100)
    if not amount:
        return []
    return [dict(name='Bisherige Bruttokorrektur', cents=amount, tax='regular',
                 sv='regular', soka='legacy')]

def position_totals(positions):
    totals = dict(cash=0, tax_regular=0, tax_once=0, sv_regular=0, sv_once=0, soka=0, ska=0)
    for position in positions:
        amount = position['cents']
        totals['cash'] += amount
        for area in ('tax', 'sv'):
            category = position[area]
            if category != 'none':
                totals[f'{area}_{category}'] += amount
        if position['soka'] == 'yes':
            totals['soka'] += amount
        if position['soka'] in ('yes', 'legacy'):
            totals['ska'] += amount
    return totals

def monthly_vl(profile, paid, seasonal, *, cents_round):
    configured = cents_round(Decimal(profile.get('vl', '0')) * 100) if Decimal(profile.get('vl_enabled', '0')) else 0
    return (configured if paid or seasonal else 0), configured

def net_month_inputs(uid, year, month, rows, cfg, wc, rule, *, month_totals, net_correction, cents_round, MONTHS, scheduled):
    t,rate,bonus,pension,gross,winter=month_totals(rows,month,cfg,wc,rule)
    cor=net_correction(uid,year,month)
    hours=cents_round(Decimal(cor['hours'])*rate)
    cash=cents_round(Decimal(cor['gross'])*100) if 'positions' not in cor else 0
    vacation=t['vac_money'] if cor['vac']=='' else cents_round(Decimal(cor['vac'])*100)
    # The additional holiday allowance is 25% of holiday remuneration, i.e. 20% of the combined amount.
    holiday_bonus=cents_round(Decimal(vacation)/5)
    regular=gross+pension-bonus-t['vac_money']+vacation-holiday_bonus+hours+cash
    if regular<0: raise ValueError(f'{MONTHS[month-1]}: Korrekturen führen zu negativem laufendem Brutto.')
    # Contractual hours on days with pay or seasonal loss; unrelated unpaid days do not create KuG.
    kug_minutes=sum(scheduled(d,rule) for d,v in rows if d.month==month and (v['paid'] or v['sw']))
    return dict(kug_minutes=kug_minutes,t=t,rate=rate,bonus=bonus,holiday_bonus=holiday_bonus,pension=pension,regular=regular,vacation=vacation,winter=max(0,winter+cents_round(Decimal(cor['winter_hours'])*wc['rate_cents'])) if cor['winter']=='' else cents_round(Decimal(cor['winter'])*100),hours=hours,cash=cash,cor=cor)

def kug_index(table, gross, level):
    return min(len(table[str(level)]),max(0,(gross+1000)//2000))

def kug_lookup(table, gross, klasse, level, *, kug_index):
    index=kug_index(table,gross,level)
    return 0 if index==0 else table[str(level)][index-1][{1:1,2:2,3:3,4:1,5:4,6:5}[klasse]]

def kug_auto_entgelte(x, q, svreg, *, hour_amount):
    ist=max(0,svreg)
    if not x['t']['sw']: return ist,ist
    soll=max(0,hour_amount(x['kug_minutes'],x['rate'])-x['pension']*int(q['pension_sv'])+x.get('vl_soll',0))
    return soll,ist

def kug_estimate(uid, year, month, x, q, svreg, *, kug_auto_entgelte, cents_round, db, kug_lookup):
    cor=x['cor']; t=x['t']; level=int(q['kug_level']) or (1 if q['zkf']>=Decimal('.5') else 2)
    # Only recorded seasonal lost hours are compensated; other unpaid time is not.
    soll,ist=kug_auto_entgelte(x,q,svreg)
    if cor['kug_ist']!='': ist=cents_round(Decimal(cor['kug_ist'])*100)
    if cor['kug_soll']!='': soll=cents_round(Decimal(cor['kug_soll'])*100)
    if cor['kug']!='': return cents_round(Decimal(cor['kug'])*100),'manuell',soll,ist,level
    if not t['sw'] or month not in (12,1,2,3): return 0,'kein Saison-Ausfall',soll,ist,level
    if q['klasse']==4 and q['factor']!=1: return None,'Faktorverfahren: manuelle Eingabe erforderlich',soll,ist,level
    with db() as c: row=c.execute('SELECT payload FROM kug_tables WHERE year=?',(year,)).fetchone()
    if not row:return None,'amtliche Tabelle fehlt – unter Einstellungen hochladen',soll,ist,level
    table=json.loads(row[0]); value=max(0,kug_lookup(table,soll,int(q['klasse']),level)-kug_lookup(table,ist,int(q['klasse']),level))
    return value,'Prognose',soll,ist,level

def net_advance(q, cor, net, *, cents_round):
    # Monthly manual correction takes precedence. Compare net employer wages
    # before the advance, excluding separate replacement benefits.
    if cor['advance']!='': return cents_round(Decimal(cor['advance'])*100)
    amount=cents_round(q['advance']*100)
    return amount if net>=amount else 0

def net_calculate(uid, year, month, n, rows=None, details=None, *, config, rules, winter_config, annual_rows, net_month_inputs, net_config, scheduled, hour_amount, cents_round, pap2026, net_advance, kug_estimate, money, MONTHS, fmt, kug_auto_entgelte, db, kug_index, kug_lookup, net_display):
    if year not in SV_CAPS: raise ValueError('Für dieses Jahr ist noch kein geprüfter PAP freigegeben.')
    # 2027: vorläufige Prognose mit PAP 2026 nach BMF-Übergangsregelung.
    # Keine Anpassung der PAP-internen Grenzwerte; SV-Abzüge getrennt berechnen.
    cfg=config(uid,year); rule=rules(uid,year); wc=winter_config(uid,year); rows=list(annual_rows(uid,year)) if rows is None else rows
    months=[net_month_inputs(uid,year,m,rows,cfg,wc,rule) for m in range(1,13)]
    profiles=[{k:Decimal(v) for k,v in net_config(uid,year,m).items()} for m in range(1,13)]
    q={k:Decimal(v) for k,v in n.items()}; profiles[month-1]=q
    # Employer VL increase payroll bases but the same amount is remitted to the pension institution.
    for inputs, profile in zip(months, profiles):
        vl, vl_soll = monthly_vl(profile, inputs['t'].get('paid', 0), inputs['t'].get('sw', 0), cents_round=cents_round)
        inputs.update(vl=vl, vl_soll=vl_soll, regular=inputs['regular']+vl)
        named = position_totals(inputs['cor'].get('positions', []))
        inputs['named'] = named
        inputs['tax_once'] = inputs['bonus'] + inputs['holiday_bonus'] + named['tax_once']
        inputs['sv_once'] = inputs['bonus'] + inputs['holiday_bonus'] + named['sv_once']
        inputs['tax_regular'] = (inputs['regular'] - inputs['t'].get('ot_taxfree', 0)
                                 - inputs['t'].get('calendar_taxfree', 0)
                                 - inputs['pension'] * int(profile['pension_tax']) + named['tax_regular'])
        inputs['sv_regular'] = (inputs['regular'] - inputs['t'].get('ot_svfree', 0)
                                - inputs['t'].get('calendar_svfree', 0)
                                - inputs['pension'] * int(profile['pension_sv']) + named['sv_regular'])
    for number, inputs in enumerate(months[:month], 1):
        if inputs['cor'].get('positions') and any(inputs[key] < 0 and inputs['named'][key] < 0 for key in
                                                ('tax_regular', 'sv_regular', 'tax_once', 'sv_once')):
            raise ValueError(f'{MONTHS[number-1]}: Eine Korrektur übersteigt die zugehörige Steuer- oder SV-Grundlage. '
                             'Die Position bleibt gespeichert. Bitte den ursprünglichen Abrechnungsmonat prüfen.')
    x=months[month-1]; regular=x['regular']; pension=x['pension']; bonus=x['bonus']+x['holiday_bonus']; winter=x['winter']; cor=x['cor']
    named=x['named']; gross=regular+bonus-pension-x['vl']+named['cash']
    taxreg=max(0,x['tax_regular']); svreg=max(0,x['sv_regular'])
    annual_regular=[max(0,v['tax_regular']) for v in months]
    # Forecast from the selected payroll month, not from later actual absences.
    # Use contractual calendar hours including paid holidays, with known rates.
    for i in range(month,12):
        m=i+1
        minutes=sum(scheduled(date(year,m,d),rule) for d in range(1,((date(year+1,1,1) if m==12 else date(year,m+1,1))-date(year,m,1)).days+1))
        annual_regular[i]=max(0,hour_amount(minutes,months[i]['rate'])-cfg['pension_cents']*int(profiles[i]['pension_tax'])+months[i]['vl_soll'])
    past_bonus=sum(v['tax_once'] for v in months[:month-1])
    yearly=sum(annual_regular)+past_bonus
    if cor['annual']!='': yearly=cents_round(Decimal(cor['annual'])*100)
    extra=min(4,max(0,int(q['young'])-1))
    args=dict(LZZ=2,RE4=taxreg,SONSTB=x['tax_once'],JRE4=max(0,yearly),STKL=int(q['klasse']),ZKF=q['zkf'],R=int(q['church']>0),KVZ=q['kvz'],PVZ=int(q['kids']==0),PVA=extra,KRV=1-int(q['rv']),ALV=1-int(q['av']),PKV=int(q['pkv']),PKPV=q['private']*100,PKPVAGZ=q['subsidy']*100,LZZFREIB=q['freib']*100,JFREIB=q['freib']*1200,af=int(q['klasse']==4 and q['factor']!=1),f=q['factor'])
    tax=pap2026(**args) if taxreg or x['tax_once'] else dict(LSTLZZ=0,STS=0,SOLZLZZ=0,SOLZS=0,BK=0,BKS=0)
    def bases(cap, for_private):
        used=0
        for i,v in enumerate(months[:month],1):
            running=min(cap,max(0,v['sv_regular']))
            once=min(max(0,cap*i-used-running),v['sv_once'])
            if bool(profiles[i-1]['pkv'])==for_private and i<=3 and v['named']['sv_once']>0 and once<v['sv_once']:
                raise ValueError(f'{MONTHS[i-1]}: Die Einmalzahlung übersteigt den verfügbaren SV-Rahmen. '
                                 'Für Januar bis März kann die Zuordnung zum Vorjahr erforderlich sein. '
                                 'Die Position bleibt gespeichert. Bitte die Arbeitgeberabrechnung prüfen.')
            used+=running+once
        return running,once
    kv_cap,rv_cap=SV_CAPS[year]
    b1=bases(kv_cap,False); b2=bases(rv_cap,True)
    contribution=lambda b,r:sum(cents_round(Decimal(v)*r) for v in b)
    kv=contribution(b1,Decimal('.073')+q['kvz']/200) if not q['pkv'] else cents_round((q['private']-q['subsidy'])*100) if regular or bonus else 0
    pv=contribution(b1,Decimal('.018')+Decimal('.006')*(q['kids']==0)-Decimal('.0025')*extra) if not q['pkv'] else 0
    rv=contribution(b2,Decimal('.093')*q['rv']); av=contribution(b2,Decimal('.013')*q['av']); lst=tax['LSTLZZ']+tax['STS']; soli=tax['SOLZLZZ']+tax['SOLZS']; church=sum(cents_round(tax[k]*q['church']/100) for k in ('BK','BKS')); net=gross-lst-soli-church-kv-pv-rv-av
    ska=cents_round(max(0,gross+x['vl']-named['cash']+named['ska'])*q['ska']/100) if cor['ska_actual']=='' else cents_round(Decimal(cor['ska_actual'])*100); advance=net_advance(q,cor,net); kug,ks,soll,ist,level=kug_estimate(uid,year,month,x,q,svreg)
    if details is not None:
        euros=money
        details['tax']=[('Laufendes Steuerbrutto Vormonate',euros(sum(annual_regular[:month-1]))),('Laufendes Steuerbrutto aktueller Monat',euros(taxreg)),('Laufendes Steuerbrutto Folgemonate (Prognose)',euros(sum(annual_regular[month:]))),('Einmalzahlungen Vormonate',euros(past_bonus)),('Jahresarbeitslohn automatisch (ohne aktuelle Einmalzahlung)',euros(sum(annual_regular)+past_bonus)),('Manuelle Jahreslohnkorrektur',euros(yearly) if cor['annual']!='' else 'Keine'),('Jahresarbeitslohn an PAP (JRE4)',euros(max(0,yearly))),('Einmalzahlung aktuell (SONSTB)',euros(x['tax_once'])),('Jahresarbeitslohn inkl. aktueller Einmalzahlung',euros(max(0,yearly)+x['tax_once'])),('Lohnsteuer Einmalzahlung',euros(tax['STS'])),('Steuerklasse / Faktor',f"{q['klasse']} / {q['factor']}"),('Kinderfreibetrag',str(q['zkf'])),('PV-Abschlag: berücksichtigte weitere Kinder',str(extra)),('KV-Zusatzbeitrag',str(q['kvz'])+' %')]
        details['months']=[(MONTHS[i]+(' (Sollprognose)' if i>=month else ''),euros(v),euros(months[i]['tax_once']), 'Berücksichtigt' if i<month-1 else 'Aktuell' if i==month-1 else 'Nicht in JRE4') for i,v in enumerate(annual_regular)]
        lost=hour_amount(x['t']['sw'],x['rate'])
        details['kug']=[('Schlechtwetterstunden',str(Decimal(x['t']['sw'])/60).replace('.',',')+' h'),('Stundenlohn',euros(x['rate'])),('Laufendes Brutto vor Pensionskasse',euros(regular)),('Darin Urlaubsentgelt (ohne Zusatzurlaubsgeld)',euros(x['vacation']-x['holiday_bonus'])),('Nicht enthaltene Einmalzahlungen',euros(bonus)),('Abzug Pensionskasse für SV',euros(pension*int(q['pension_sv']))),('Automatisches Istentgelt',euros(svreg)),('Entgeltausfall Schlechtwetter',euros(lost)),('KuG-Sollstunden (bezahlt oder Saison-Ausfall)',fmt(x['kug_minutes'])+' h'),('Automatisches Sollentgelt',euros(kug_auto_entgelte(x,q,svreg)[0])),('Manuelles Istentgelt',euros(ist) if cor['kug_ist']!='' else 'Keines'),('Manuelles Sollentgelt',euros(soll) if cor['kug_soll']!='' else 'Keines'),('Verwendetes Sollentgelt',euros(soll)),('Verwendetes Istentgelt',euros(ist)),('Leistungssatz', '1 (67 %)' if level==1 else '2 (60 %)'),('Berechnungsart',ks)]
        if ks=='Prognose':
            with db() as c: table_row=c.execute('SELECT payload,received FROM kug_tables WHERE year=?',(year,)).fetchone()
            if table_row:
                table=json.loads(table_row[0]); klasse=int(q['klasse'])
                details['kug'] += [('Tabellenstand (Import)',table_row[1][:10]),('Tabellenbrutto Soll',euros(kug_index(table,soll,level)*2000)),('Tabellenbrutto Ist',euros(kug_index(table,ist,level)*2000)),('Rechnerischer Leistungssatz Soll',euros(kug_lookup(table,soll,klasse,level))),('Rechnerischer Leistungssatz Ist',euros(kug_lookup(table,ist,klasse,level)))]
        details['kug'].append(('Saison-KuG',net_display(kug)))
        if year==2027:
            details['tax'] += [('Lohnsteuer-Grundlage','PAP 2026 – BMF-Übergangsregelung vom 04.12.2026'),('SV-Beitragsbemessungsgrenze KV/PV monatlich',euros(kv_cap)),('SV-Beitragsbemessungsgrenze RV/AV monatlich',euros(rv_cap))]
    payout_adjust=cents_round(Decimal(cor['payout_adjust'])*100)
    payout=None if kug is None else net-ska+kug+winter-advance+payout_adjust
    return [('Brutto vor Pensionskasse',regular+bonus+named['cash']),('Davon Urlaubsvergütung gesamt',x['vacation']),('Davon zusätzliches Urlaubsgeld (Einmalzahlung)',x['holiday_bonus']),('Davon sonstige Sonderzahlung',x['bonus']),*([('Davon Überstundenvergütung',x['t']['ot_net'])] if x['t'].get('ot_net') else []),*([('Davon steuerfreie SFN-Zuschläge',x['t']['ot_taxfree']),('Davon SV-freie SFN-Zuschläge',x['t']['ot_svfree'])] if x['t'].get('ot_taxfree') else []),*([('Davon Sonn-/Feiertagszuschläge reguläre Arbeit',x['t']['calendar_premium']),('Davon steuerfrei (reguläre Arbeit)',x['t']['calendar_taxfree']),('Davon SV-frei (reguläre Arbeit)',x['t']['calendar_svfree'])] if x['t'].get('calendar_premium') else []),('Stundenkorrektur (Betrag)',x['hours']),('Bruttokorrektur',x['cash']+named['cash']),*([('Davon laufend lohnsteuerpflichtig',named['tax_regular']),('Davon lohnsteuerpflichtige Einmalzahlungen',named['tax_once']),('Davon laufend SV-pflichtig',named['sv_regular']),('Davon einmalig SV-pflichtig',named['sv_once']),('Davon für die SOKA-Bruttoprognose',named['soka'])] if cor.get('positions') else []),('Pensionskasse',pension),*([('Arbeitgeber-VL zur Pensionskasse',x['vl']),('Pensionskasse gesamt',pension+x['vl'])] if x['vl_soll'] else []),('Steuerbrutto',taxreg+x['tax_once']),('Lohnsteuer laufend',tax['LSTLZZ']),('Lohnsteuer Einmalzahlungen',tax['STS']),('Lohnsteuer gesamt',lst),('Solidaritätszuschlag',soli),('Kirchensteuer',church),('Krankenversicherung / private KV+PV',kv),('Pflegeversicherung',pv),('Rentenversicherung',rv),('Arbeitslosenversicherung',av),('Voraussichtlicher Nettolohn',net),('SKA-Abzug',-ska),('KuG-Sollentgelt',soll),('KuG-Istentgelt',ist),('Saison-KuG ('+ks+')',kug),('Wintergeld separat',winter),('Abschlag',-advance),('Nachträgliche Auszahlungsdifferenzen',payout_adjust),('Voraussichtliche Auszahlung',payout)]

def net_display(value, *, money):return money(value) if value is not None else "Nicht berechenbar"

