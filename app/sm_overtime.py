"""Minute-accurate overtime blocks; legacy hourly allocations remain readable."""
from fractions import Fraction
from decimal import Decimal, InvalidOperation
import json
import re
from sm_helpers import parse_hours

def chunks(minutes):
    return [60]*(minutes//60)+([minutes%60] if minutes%60 else [])

def options(minutes, saved=None):
    default=[(False,False,0) for _ in chunks(minutes)]
    if not saved or saved[0]!=minutes: return default
    data=json.loads(saved[1])
    if len(data)!=len(default): raise ValueError('Überstundenoptionen unvollständig')
    return [tuple(x) for x in data]

def parse_option(soka, net, premium):
    try:
        p=Decimal(str(premium).replace(',','.'))*100
        if not p.is_finite() or not 0<=p<=100000 or p!=p.to_integral_value(): raise ValueError()
    except (InvalidOperation,ValueError): raise ValueError('Ungültiger Zuschlag (0 bis 1000 Prozent, max. zwei Nachkommastellen)') from None
    if soka not in ('0','1') or net not in ('0','1'): raise ValueError('Ungültige Auswahl')
    return (soka=='1',net=='1',int(p))

def _integer(value, low, high):
    if type(value) is not int or not low<=value<=high: raise ValueError('Ungültiger Zeitblock')
    return value

# [minutes, soka, net, overtime_bp, night_bp, sunday_bp, holiday_bp,
#  night_cap_percent, day_cap_percent, confirmed_basic_rate_cents]
def validate_blocks(minutes, blocks):
    if not isinstance(blocks,list) or not 1<=len(blocks)<=minutes: raise ValueError('Ungültige Zeitblockanzahl')
    out=[]
    for b in blocks:
        if not isinstance(b,(list,tuple)) or len(b)!=10: raise ValueError('Ungültiger Zeitblock')
        n,so,ne,ot,night,sun,hol,ncap,dcap,base=b
        _integer(n,1,1440)
        if type(so) is not bool or type(ne) is not bool: raise ValueError('Ungültige Auswahl')
        for x in (ot,night,sun,hol): _integer(x,0,100000)
        if type(ncap) is not int or ncap not in (0,25,40) or type(dcap) is not int or dcap not in (0,50,125,150): raise ValueError('Ungültige Steuerbegünstigung')
        _integer(base,0,1000000)
        if (ncap or dcap) and not base: raise ValueError('Grundlohn für Steuerbegünstigung erforderlich')
        if ncap and not night or dcap==50 and not sun or dcap in (125,150) and not hol: raise ValueError('Zuschlag fehlt')
        out.append(list(b))
    if sum(b[0] for b in out)!=minutes: raise ValueError('Summe der Zeitblöcke muss den Überstunden entsprechen.')
    return out

def blocks(minutes,saved=None):
    if not minutes:return []
    if not saved or saved[0]!=minutes:return [[min(1440,minutes-i),False,False,0,0,0,0,0,0,0] for i in range(0,minutes,1440)]
    if saved and saved[0]==minutes:
        data=json.loads(saved[1])
        if isinstance(data,dict):
            if data.get('v')!=2:raise ValueError('Unbekanntes Überstundenformat')
            return validate_blocks(minutes,data.get('blocks'))
    return [[n,so,ne,z,0,0,0,0,0,0] for n,(so,ne,z) in zip(chunks(minutes),options(minutes,saved))]

def parse_block_hours(value):
    # Same minute precision as normal work-time input; comma or point accepted.
    raw=str(value).strip()
    if not re.fullmatch(r'(?:[0-9]{1,2}(?:[.,][0-9]{1,4})?|[.,][0-9]{1,4})',raw):
        raise ValueError('Stunden mit bis zu vier Nachkommastellen eingeben.')
    n=parse_hours(raw)
    if not 1<=n<=1440: raise ValueError('Zeitblock muss mindestens eine Minute dauern.')
    return n

def block_duration(f,i):
    # A cached form from 1.1.35.1 can still submit integer minutes.
    h,m=f'hours_{i}',f'duration_{i}'
    if (h in f)==(m in f): raise ValueError('Zeitblockdauer fehlt oder ist mehrdeutig.')
    return parse_block_hours(f[h]) if h in f else int(f[m])

def parse_blocks(minutes,f):
    count=int(f['block_count'])
    if not 1<=count<=minutes: raise ValueError('Ungültige Zeitblockanzahl')
    out=[]
    for i in range(count):
        get=lambda k,default='0':f.get(f'{k}_{i}',default)
        if f.get('unified')=='1':
            paid=get('paid')
            choices={'0':('0','0'),'1':('1','1'),'legacy_soka':('1','0'),'legacy_net':('0','1')}
            if paid not in choices: raise ValueError('Ungültige Auszahlungsoption')
            so,ne,ot=parse_option(*choices[paid],get('premium'))
        else:
            so,ne,ot=parse_option(get('soka'),get('net'),get('premium'))
        premiums=[parse_option('0','0',get(k))[2] for k in ('night','sunday','holiday')]
        raw=str(get('tax_base','')).strip().replace(',','.')
        base=Decimal(raw or '0')*100
        if not base.is_finite() or not 0<=base<=1000000 or base!=base.to_integral_value():raise ValueError('Ungültiger Grundlohn')
        out.append([block_duration(f,i),so,ne,ot,*premiums,int(get('night_cap')),int(get('day_cap')),int(base)])
    return validate_blocks(minutes,out)

def _exempt_hourly(paid,base,cap):
    # Actual paid premium, limited to statutory percentage of basic pay.
    # The SV-free portion has a lower hourly basic-pay ceiling than tax.
    if not cap or not base:return Fraction(0),Fraction(0)
    percent=min(Fraction(paid,base),Fraction(cap,100))
    return min(base,5000)*percent,min(base,2500)*percent

def breakdown(minutes,rate,saved=None):
    if rate is None:return (Fraction(0),)*5
    total=net=soka=taxfree=svfree=Fraction(0)
    for n,so,ne,ot,night,sun,hol,ncap,dcap,base in blocks(minutes,saved):
        hourly=lambda bp:Fraction(rate*bp,10000)
        value=Fraction(n,60)*(rate+sum(hourly(z) for z in (ot,night,sun,hol)))
        nt,ns=_exempt_hourly(hourly(night),base,ncap)
        # Sunday and holiday exemptions are not additive. A confirmed holiday
        # limit applies to the combined qualifying day premiums, once only.
        day_paid=hourly(sun+hol) if dcap in (125,150) else hourly(sun)
        dt,ds=_exempt_hourly(day_paid,base,dcap)
        tf=Fraction(n,60)*(nt+dt); sf=Fraction(n,60)*(ns+ds)
        total+=value
        if so:soka+=value-tf
        if ne:net+=value;taxfree+=tf;svfree+=sf
    return total,net,soka,taxfree,svfree

def amounts(minutes,rate,saved=None):
    return breakdown(minutes,rate,saved)[:3]


def weighted_minutes(minutes,saved=None):
    """Value-equivalent minutes, not elapsed work time or a payable-hours balance."""
    return sum((Decimal(b[0])*(10000+sum(b[3:7]))/10000 for b in blocks(minutes,saved)),Decimal(0))


def holiday_allocation(minutes,saved):
    """Keep explicitly allocated minutes when the calendar rate changes.

    Extra credit is unpaid until explicitly selected. A reduction can only
    retain as many original allocated minutes as the new credit allows.
    Stored data remains untouched until the user saves the day.
    """
    if not saved or not minutes or saved[0]==minutes: return saved
    remaining=minutes; out=[]
    for block in blocks(saved[0],saved):
        if not remaining: break
        n=min(remaining,block[0]);out.append([n,*block[1:]]);remaining-=n
    out.extend(blocks(remaining))
    return (minutes,json.dumps({'v':2,'blocks':out}))
