"""Pure Stunden-Manager formatting and conversion helpers."""
import re
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from fractions import Fraction

def fmt(minutes):
    return format(Decimal(minutes)/60,'.4f').rstrip('0').rstrip('.').replace('.',',') or '0'

def parse_hours(value):
    try:
        n=Decimal(value.strip().replace(',','.'))
        if not n.is_finite() or not 0<=n<=24: raise ValueError()
        m=n*60
        if abs(m-m.to_integral_value())>Decimal('0.01'): raise ValueError()
        return int(m.to_integral_value())
    except (InvalidOperation,ValueError): raise ValueError('Stunden zwischen 0 und 24 in ganzen Minuten eingeben (z. B. 7,5).')

def money(cents):
    return f'{Decimal(cents)/100:,.2f}'.replace(',','_').replace('.',',').replace('_','.')+' €'

def hour_amount(minutes,rate):
    return round(Decimal(minutes)*rate/60)

def carry_storage(value):
    value=Fraction(value)
    # SQLite INTEGER affinity preserves nonnumeric fraction strings losslessly.
    return f'{value.numerator}/{value.denominator}'

def carry_input(value):
    value=Fraction(value)
    return f'{Decimal(value.numerator)/Decimal(value.denominator):.12f}'.rstrip('0').rstrip('.') or '0'

def parse_carry(raw,previous):
    raw=raw.strip().replace(',','.')
    if raw==carry_input(previous): return previous
    if not re.fullmatch(r'[0-9]{1,6}(?:\.[0-9]{1,12})?',raw): raise ValueError('Ungültiger Übertrag')
    value=Fraction(raw)
    if not 0<=value<=366: raise ValueError('Ungültiger Übertrag')
    return value

def decdays(n):
    n=Fraction(n)
    return f'{Decimal(n.numerator)/Decimal(n.denominator):.2f}'.replace('.',',')

def whole(n): return str(Fraction(n).__floor__())

def cents_round(x): return int(Decimal(x).quantize(Decimal(1),rounding=ROUND_HALF_UP))
