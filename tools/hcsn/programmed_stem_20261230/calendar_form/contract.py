"""Strict JSON wire contract. No host clock, application or network lookup."""
from datetime import datetime,date,time,timezone,timedelta
from hashlib import sha256
import json
import re
from zoneinfo import ZoneInfo

SCHEMA = 'hepta.calendar.form.v1'
UTC = timezone.utc
ZONES = {'Asia/Shanghai','Asia/Hong_Kong','Asia/Taipei','Asia/Tokyo','Asia/Singapore','Asia/Kolkata',
         'America/New_York','America/Los_Angeles','America/Chicago','America/Denver','America/Toronto',
         'Europe/London','Europe/Paris','Europe/Berlin','Australia/Sydney'}
ITEM_KEYS = {'object','action','timezone','date','time','start_utc','end_utc','duration_minutes',
             'delay_minutes','end_time','title','id'}


def require(condition):
    if not condition:
        raise ValueError('restricted form contract mismatch')


def canonical(obj):
    return json.dumps(obj,ensure_ascii=False,separators=(',',':'),sort_keys=True,allow_nan=False).encode('utf8')


def digest(obj):
    return sha256(canonical(obj)).hexdigest()


def envelope(**fields):
    return dict(authority='DENY_ALL',executed=False,**fields)


def unique(pairs):
    obj = dict(pairs)
    require(len(obj)==len(pairs))
    return obj


def reject(_):
    raise ValueError('nonfinite number')


def decode(raw):
    require(type(raw) is bytes and 1<=len(raw)<=65536)
    return json.loads(raw.decode('utf8'),object_pairs_hook=unique,parse_constant=reject)


def zone(name):
    require(type(name) is str)
    if name in ZONES:
        return ZoneInfo(name)
    if name=='UTC':
        return UTC
    m = re.fullmatch(r'UTC([+-])(\d\d):(\d\d)',name,re.ASCII)
    require(m is not None)
    h,n = int(m[2]),int(m[3])
    require(h<=14 and n<60 and (h!=14 or not n))
    return timezone((1 if m[1]=='+' else -1)*timedelta(hours=h,minutes=n))


def instant(s):
    require(type(s) is str and re.fullmatch(r'\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ',s,re.ASCII))
    value = datetime.fromisoformat(s[:-1]+'+00:00')
    require(1900<=value.year<=2100)
    return value


def validate(item):
    require(type(item) is dict and set(item)=={'task','draft','status','authority','executed'})
    require(item['authority']=='DENY_ALL' and item['executed'] is False and item['status']=='draft')
    s = item['draft']
    require(type(s) is dict and {'object','action'}<=set(s)<=ITEM_KEYS)
    kind,op = s['object'],s['action']
    require(kind in ('calendar','alarm') and op in ('set','query','remove') and item['task']==kind+'_'+op)
    if 'title' in s:
        v = s['title']
        require(type(v) is str and v==v.strip() and v.isprintable() and 1<=len(v.encode('utf8'))<=96)
    if 'id' in s:
        require(op!='set' and type(s['id']) is str and
                re.fullmatch(kind[0].upper()+r'[1-9][0-9]{0,6}',s['id']))
    tz = zone(s['timezone']) if 'timezone' in s else None
    if 'date' in s:
        d = s['date']
        require(tz and type(d) is str and re.fullmatch(r'\d{4}-\d\d-\d\d',d,re.ASCII))
        require(1900<=date.fromisoformat(d).year<=2099)
    for k in ('time','end_time'):
        if k in s:
            require(tz and type(s[k]) is str and re.fullmatch(r'\d\d:\d\d(?::\d\d)?',s[k],re.ASCII))
            time.fromisoformat(s[k])
    require(('start_utc' in s)==('date' in s and 'time' in s))
    if 'start_utc' in s:
        start = instant(s['start_utc'])
        local = start.astimezone(tz)
        require(local.date().isoformat()==s['date'] and local.time()==time.fromisoformat(s['time']))
        # No implicit fold selection for wall-clock inputs.
        if 'delay_minutes' not in s:
            require(local.replace(fold=0).utcoffset()==local.replace(fold=1).utcoffset())
    if op=='set':
        require('start_utc' in s)
    if 'delay_minutes' in s:
        require(op=='set' and type(s['delay_minutes']) is int and 1<=s['delay_minutes']<=10080)
    if kind=='calendar' and op=='set':
        require({'title','duration_minutes','end_utc'}<=set(s))
        n = s['duration_minutes']
        require(type(n) is int and 1<=n<=1440)
        end = instant(s['end_utc'])
        require(end-start==timedelta(minutes=n))
        if 'end_time' in s:
            local_end = end.astimezone(tz)
            require(local_end.time()==time.fromisoformat(s['end_time']) and local_end.date()==local.date())
            require(local_end.replace(fold=0).utcoffset()==local_end.replace(fold=1).utcoffset())
    else:
        require(not {'end_time','duration_minutes','end_utc'}.intersection(s))
    if op=='remove':
        require({'id','title','start_utc'}.intersection(s))
    return item


def load(raw):
    doc = decode(raw)
    require(type(doc) is dict and set(doc)=={'schema','requests','authority','executed'})
    require(doc['schema']==SCHEMA and doc['authority']=='DENY_ALL' and doc['executed'] is False)
    items = doc['requests']
    require(type(items) is list and 1<=len(items)<=24)
    for item in items:
        validate(item)
    require(items[0]['draft']['action']=='set')
    return items
