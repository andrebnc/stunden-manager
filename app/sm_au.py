"""AU und LFZ; Datenbank- und Funktionsabhängigkeiten explizit übergeben."""
from datetime import datetime, date, timedelta
from calendar import monthrange
import re

def au_step(d,v,holiday,au):
    if v['code']=='K': return au+1
    if au and (holiday or d.weekday()>=5) and v['code'] in ('','F','X') and v['minutes']==0: return au+1
    return 0

def au_lfz_day_counts(uid, *, db):
    """Return LFZ counters per AU day, including illnesses that start during an ongoing AU."""
    with db() as c:
        groups=[dict(r) for r in c.execute(
            'SELECT id FROM au_groups WHERE user_id=?',(uid,)
        )]
        periods_by_group={g['id']:[] for g in groups}
        for r in c.execute(
            'SELECT group_id,start,end FROM au_periods WHERE user_id=? ORDER BY start',(uid,)
        ):
            if r['group_id'] in periods_by_group:
                periods_by_group[r['group_id']].append((
                    date.fromisoformat(r['start']),date.fromisoformat(r['end'])
                ))

    def add_months(d,n):
        y,m=divmod(d.year*12+d.month-1+n,12)
        m+=1
        return date(y,m,min(d.day,monthrange(y,m)[1]))

    intervals=[]
    for group in groups:
        periods=sorted(periods_by_group[group['id']])
        if not periods:
            continue
        # EFZG: use all recorded periods, independent of the Krankengeld block.
        merged=[]
        for a,b in periods:
            if a>b:
                continue
            if merged and a<=merged[-1][1]+timedelta(days=1):
                merged[-1]=(merged[-1][0],max(b,merged[-1][1]))
            else:
                merged.append((a,b))

        origin=last=None
        used=0
        for a,b in merged:
            reset=origin is None or (
                last is not None and (
                    a>=add_months(last+timedelta(days=1),6)
                    or a>=add_months(origin,12)
                )
            )
            if reset:
                origin=a
                used=0
            before=used
            own={}
            day=a
            while day<=b:
                used+=1
                own[day]=used
                day+=timedelta(days=1)
            intervals.append({
                'group':group['id'],'start':a,'end':b,
                'reset':reset,'before':before,'own':own
            })
            last=b

    # Process interval starts chronologically. If another illness is already
    # causing incapacity on the preceding day, the new illness inherits that
    # ongoing LFZ counter; it must not create a second six-week entitlement.
    effective_by_group={g['id']:{} for g in groups}
    offsets={g['id']:0 for g in groups}
    result={}
    for interval in sorted(intervals,key=lambda x:(x['start'],x['group'])):
        gid=interval['group']; start=interval['start']
        previous=start-timedelta(days=1)
        inherited=max((
            values.get(previous,0)
            for other,values in effective_by_group.items() if other!=gid
        ),default=0)
        offset=0 if interval['reset'] else offsets[gid]
        offset=max(offset,inherited-interval['before'])
        offsets[gid]=offset
        for day,own_count in interval['own'].items():
            count=own_count+offset
            effective_by_group[gid][day]=count
            result[day]=max(result.get(day,0),count)
    return result

def au_metrics(periods, block, today):
    from datetime import date, timedelta
    from calendar import monthrange
    def add_months(d,n):
        y,m=divmod(d.year*12+d.month-1+n,12); m+=1
        return date(y,m,min(d.day,monthrange(y,m)[1]))
    end=add_months(block,36)-timedelta(days=1)
    merged=[]
    for a,b in sorted(periods):
        a=max(a,block); b=min(b,today,end)
        if a>b: continue
        if merged and a<=merged[-1][1]+timedelta(days=1): merged[-1]=(merged[-1][0],max(b,merged[-1][1]))
        else: merged.append((a,b))
    used=sum((b-a).days+1 for a,b in merged)
    remaining=max(0,546-used)
    active=bool(merged and merged[-1][1]==today and today<=end)
    due=None
    if active and remaining and today+timedelta(days=remaining)<=end: due=today+timedelta(days=remaining)
    elif used>=546:
        left=546
        for a,b in merged:
            count=(b-a).days+1
            if left<=count: due=a+timedelta(days=left-1); break
            left-=count
    # EFZG history is independent of the Krankengeld block, but never
    # includes future days. Keep the existing per-illness estimate.
    lfz_periods=[]
    for a,b in sorted(periods):
        b=min(b,today)
        if a>b: continue
        if lfz_periods and a<=lfz_periods[-1][1]+timedelta(days=1):
            lfz_periods[-1]=(lfz_periods[-1][0],max(b,lfz_periods[-1][1]))
        else: lfz_periods.append((a,b))
    lfz=0; origin=None; last=None
    for a,b in lfz_periods:
        if origin is None or (last is not None and (a>=add_months(last+timedelta(days=1),6) or a>=add_months(origin,12))):
            origin=a; lfz=0
        lfz+= (b-a).days+1; last=b
    return dict(end=end,used=used,remaining=remaining,active=active,due=due,lfz=max(0,42-lfz),merged=merged)

def au_icd_parts(value):
    return list(dict.fromkeys(x.strip().upper() for x in re.split(r'[,;\n]+',str(value)) if x.strip()))

def au_icd_key(value):
    # Match exact code, ignoring punctuation and optional diagnostic certainty suffix.
    raw=value.strip().upper()
    m=re.fullmatch(r'([A-Z][0-9]{2}(?:\.?[0-9A-Z]{1,5})?)(?:\s+[GVAZ])?(?:\s+[LRB])?',raw)
    if m: return m.group(1).replace('.','')
    return re.sub(r'\s+','',raw).replace('.','')

def au_display_label(g):
    return g['label'].strip() or g['icd'].strip() or f'Erkrankung {g["id"]}'

def au_icd_union(*values, au_icd_parts):
    return ', '.join(dict.fromkeys(x for value in values for x in au_icd_parts(value)))

def au_match_groups(groups, value, exclude=0, *, au_icd_key, au_icd_parts):
    keys={au_icd_key(x) for x in au_icd_parts(value)}
    return [g for g in groups if g['id']!=exclude and keys.intersection(au_icd_key(x) for x in au_icd_parts(g['icd']))]

def au_groups(uid, *, db, au_display_label):
    with db() as c:
        groups=[dict(x) for x in c.execute('SELECT * FROM au_groups WHERE user_id=? ORDER BY id',(uid,))]
        for g in groups:
            g['periods']=[(date.fromisoformat(x[0]),date.fromisoformat(x[1]),x[2]) for x in c.execute('SELECT start,end,id FROM au_periods WHERE user_id=? AND group_id=? ORDER BY start',(uid,g['id']))]
    return sorted(groups, key=lambda g: (au_display_label(g).casefold().translate(str.maketrans({'ä':'a','ö':'o','ü':'u'})), g['id']))

def au_restore_original_day(c, uid, day_text):
    """Restore the exact state saved before an AU took ownership."""
    saved = c.execute(
        'SELECT existed,minutes,code,extra,lfz FROM au_period_work_backup WHERE user_id=? AND day=?',
        (uid,day_text)
    ).fetchone()

    if saved is None:
        return

    existed, minutes, code, extra, lfz = saved

    if existed:
        c.execute("""
            INSERT INTO work_days(user_id,day,minutes,code,extra,lfz)
            VALUES(?,?,?,?,?,?)
            ON CONFLICT(user_id,day) DO UPDATE SET
                minutes=excluded.minutes,
                code=excluded.code,
                extra=excluded.extra,
                lfz=excluded.lfz
        """, (uid,day_text,minutes,code,extra,lfz))
    else:
        c.execute(
            'DELETE FROM work_days WHERE user_id=? AND day=?',
            (uid,day_text)
        )

    c.execute(
        'DELETE FROM au_period_work_backup WHERE user_id=? AND day=?',
        (uid,day_text)
    )

def au_sync_range(c, uid, gid, pid, start, end, *, au_restore_original_day):
    """Make every covered day K while preserving its original state."""
    old_days = [x[0] for x in c.execute(
        'SELECT day FROM au_period_work_sync WHERE period_id=? AND user_id=?',
        (pid,uid)
    )]

    # Release days no longer covered by this period.
    for day_text in old_days:
        day = date.fromisoformat(day_text)

        if start <= day <= end:
            continue

        c.execute(
            'DELETE FROM au_period_work_sync WHERE period_id=? AND day=?',
            (pid,day_text)
        )

        other = c.execute("""
            SELECT id FROM au_periods
            WHERE user_id=? AND id<>? AND start<=? AND end>=?
            ORDER BY id LIMIT 1
        """, (uid,pid,day_text,day_text)).fetchone()

        if other:
            c.execute(
                'INSERT OR IGNORE INTO au_period_work_sync(period_id,user_id,day) VALUES(?,?,?)',
                (other[0],uid,day_text)
            )
        else:
            au_restore_original_day(c,uid,day_text)

    # Secure original values once and enforce K for every covered day.
    day = start
    while day <= end:
        day_text = day.isoformat()

        saved = c.execute(
            'SELECT 1 FROM au_period_work_backup WHERE user_id=? AND day=?',
            (uid,day_text)
        ).fetchone()
        already_synced = c.execute(
            'SELECT 1 FROM au_period_work_sync WHERE user_id=? AND day=? LIMIT 1',
            (uid,day_text)
        ).fetchone() is not None

        if not saved:
            row = c.execute(
                'SELECT minutes,code,extra,lfz FROM work_days WHERE user_id=? AND day=?',
                (uid,day_text)
            ).fetchone()

            # A legacy sync mark plus unchanged K values proves an automatic entry.
            if already_synced and row is not None and tuple(row) == (0,'K',0,''):
                existed = 0
                values = (None,None,None,None)
            elif row is not None:
                existed = 1
                values = tuple(row)
            else:
                existed = 0
                values = (None,None,None,None)

            c.execute("""
                INSERT OR IGNORE INTO au_period_work_backup
                (user_id,day,existed,minutes,code,extra,lfz)
                VALUES(?,?,?,?,?,?,?)
            """, (uid,day_text,existed,*values))

        c.execute(
            'INSERT OR IGNORE INTO au_period_work_sync(period_id,user_id,day) VALUES(?,?,?)',
            (pid,uid,day_text)
        )

        if already_synced:
            # Keep an explicit LFZ correction made while this AU was active.
            c.execute("""
                INSERT INTO work_days(user_id,day,minutes,code,extra,lfz)
                VALUES(?,?,0,'K',0,'')
                ON CONFLICT(user_id,day) DO UPDATE SET
                    minutes=0,code='K',extra=0
            """, (uid,day_text))
        else:
            c.execute("""
                INSERT INTO work_days(user_id,day,minutes,code,extra,lfz)
                VALUES(?,?,0,'K',0,'')
                ON CONFLICT(user_id,day) DO UPDATE SET
                    minutes=0,code='K',extra=0,lfz=''
            """, (uid,day_text))

        day += timedelta(days=1)

    return 0

def au_release_period(c, uid, gid, pid, *, au_restore_original_day):
    """Release one AU period and restore days no longer covered by any AU."""
    days = [x[0] for x in c.execute(
        'SELECT day FROM au_period_work_sync WHERE period_id=? AND user_id=?',
        (pid,uid)
    )]

    c.execute(
        'DELETE FROM au_period_work_sync WHERE period_id=? AND user_id=?',
        (pid,uid)
    )

    for day_text in days:
        other = c.execute("""
            SELECT id FROM au_periods
            WHERE user_id=? AND id<>? AND start<=? AND end>=?
            ORDER BY id LIMIT 1
        """, (uid,pid,day_text,day_text)).fetchone()

        if other:
            c.execute(
                'INSERT OR IGNORE INTO au_period_work_sync(period_id,user_id,day) VALUES(?,?,?)',
                (other[0],uid,day_text)
            )
        else:
            au_restore_original_day(c,uid,day_text)

def au_backfill_work_days(*, db, au_sync_range):
    """Safely migrate existing AU days and synchronize all active periods."""
    with db() as c:
        periods = [dict(x) for x in c.execute(
            'SELECT id,user_id,group_id,start,end FROM au_periods ORDER BY id'
        )]

        for period in periods:
            try:
                start = date.fromisoformat(period['start'])
                end = date.fromisoformat(period['end'])

                if start > end or (end-start).days > 1095:
                    continue

                au_sync_range(
                    c,period['user_id'],period['group_id'],
                    period['id'],start,end
                )
            except (ValueError,TypeError):
                continue

def au_parse_date(value):
    raw=str(value).strip()
    if re.fullmatch(r'\d{1,2}\.\d{1,2}\.\d{4}',raw):
        return datetime.strptime(raw,'%d.%m.%Y').date()
    if re.fullmatch(r'\d{8}',raw):
        return datetime.strptime(raw,'%d%m%Y').date()
    return date.fromisoformat(raw)

