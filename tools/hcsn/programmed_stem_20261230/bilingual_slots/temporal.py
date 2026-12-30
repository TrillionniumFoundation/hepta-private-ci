"""Explicit time inputs only. No device clock, location, locale or network queries."""
from datetime import date, datetime, timedelta, timezone
import re
from zoneinfo import ZoneInfo

UTC = timezone.utc
ALIASES = {
    'UTC':'UTC','GMT':'UTC','协调世界时':'UTC','世界时':'UTC',
    'Asia/Shanghai':'Asia/Shanghai','北京时间':'Asia/Shanghai','中国标准时间':'Asia/Shanghai','上海时间':'Asia/Shanghai',
    'Beijing time':'Asia/Shanghai','China Standard Time':'Asia/Shanghai',
    'Asia/Hong_Kong':'Asia/Hong_Kong','香港时间':'Asia/Hong_Kong','Asia/Taipei':'Asia/Taipei','台北时间':'Asia/Taipei',
    'Asia/Tokyo':'Asia/Tokyo','东京时间':'Asia/Tokyo','Japan time':'Asia/Tokyo',
    'Asia/Singapore':'Asia/Singapore','Asia/Kolkata':'Asia/Kolkata','新加坡时间':'Asia/Singapore',
    'America/New_York':'America/New_York','New York time':'America/New_York','纽约时间':'America/New_York',
    'America/Los_Angeles':'America/Los_Angeles','Los Angeles time':'America/Los_Angeles','洛杉矶时间':'America/Los_Angeles',
    'America/Chicago':'America/Chicago','America/Denver':'America/Denver','America/Toronto':'America/Toronto',
    'Europe/London':'Europe/London','London time':'Europe/London','伦敦时间':'Europe/London',
    'Europe/Paris':'Europe/Paris','Europe/Berlin':'Europe/Berlin','Australia/Sydney':'Australia/Sydney',
}
ALIASES_LOWER = {k.lower():v for k,v in ALIASES.items()}
OFFSET = r"(?:UTC|GMT)\s*[+-]\d{1,2}(?::?\d{2})?"
ZONE = re.compile(r'(?<![A-Za-z])(?:'+OFFSET+'|'+'|'.join(map(re.escape,sorted(ALIASES,key=len,reverse=True)))+
                  r')(?![A-Za-z0-9_/:+-])',re.I)
UNKNOWN_ZONE = re.compile(r'(?<![a-z])(?:[ECMP][SD]T|IST|ET|PT|CT|MT|[A-Za-z]+/[A-Za-z_]+|UTC|GMT|[A-Z]{2,4}T ZONE)(?![a-z])|当地时间|本地时间|当地时区',re.I)


def timezone_name(s):
    if type(s) is not str or not 1<=len(s)<=64:
        return None
    if s.lower() in ALIASES_LOWER:
        return ALIASES_LOWER[s.lower()]
    m = re.fullmatch(r'(?:UTC|GMT)\s*([+-])(\d{1,2})(?::?(\d{2}))?',s,re.I)
    if not m:
        return None
    h,n = int(m[2]),int(m[3] or 0)
    if h>14 or n>59 or (h==14 and n):
        return None
    if h==n==0:
        return 'UTC'
    return f'UTC{m[1]}{h:02}:{n:02}'


def zone(name):
    if name=='UTC':
        return UTC
    if name.startswith('UTC'):
        hours,minutes = int(name[4:6]),int(name[7:])
        return timezone((1 if name[3]=='+' else -1)*timedelta(hours=hours,minutes=minutes))
    return ZoneInfo(name)


def localize(d,t,tz):
    dt = datetime.combine(d,t)
    valid = set()
    for fold in (0,1):
        u = dt.replace(tzinfo=tz,fold=fold).astimezone(UTC)
        if u.astimezone(tz).replace(tzinfo=None)==dt:
            valid.add(u)
    if len(valid)!=1:
        raise ValueError('dst_gap' if not valid else 'dst_fold')
    return valid.pop()


def instant(s):
    if type(s) is not str or not re.fullmatch(r'\d{4}-\d\d-\d\dT\d\d:\d\d(?::\d\d)?(?:Z|[+-]\d\d:\d\d)',s):
        raise ValueError('invalid_reference')
    z = datetime.fromisoformat(s.replace('Z','+00:00'))
    if (s[-1]!='Z' and int(s[-2:])>=60) or not 1900<=z.year<=2099 or abs(z.utcoffset())>timedelta(hours=14):
        raise ValueError('invalid_reference')
    return z.astimezone(UTC)


def iso(u):
    return u.astimezone(UTC).isoformat(timespec='seconds').replace('+00:00','Z')


EN_NUM = ('zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen '
          'sixteen seventeen eighteen nineteen twenty').split()
ZH_NUM = {'零':0,'〇':0,'一':1,'二':2,'两':2,'三':3,'四':4,'五':5,'六':6,'七':7,'八':8,'九':9}
NUM = r'(?:\d{1,4}|[零〇一二两三四五六七八九十]{1,4}|(?<![a-z])(?:'+'|'.join(EN_NUM)+r')(?![a-z]))'
MONTHS = 'january february march april may june july august september october november december'.split()
MONTH = '(?:'+'|'.join(sorted(MONTHS+[m[:3] for m in MONTHS],key=len,reverse=True))+')'
DAYS = 'monday tuesday wednesday thursday friday saturday sunday'.split()


def number(s):
    s = s.lower()
    if s.isdecimal():
        return int(s)
    if s in EN_NUM:
        return EN_NUM.index(s)
    if '十' in s:
        a,b = s.split('十')
        return (ZH_NUM[a] if a else 1)*10+(ZH_NUM[b] if b else 0)
    return int(''.join(str(ZH_NUM[c]) for c in s))


DATE_PATTERNS = (
    ('iso',r'(?<!\d)(\d{4})[-/](\d{1,2})[-/](\d{1,2})(?!\d)'),
    ('word_date',rf'({NUM})年\s*({NUM})月\s*({NUM})[日号]'),
    ('month_first',rf'(?<![a-z])({MONTH})\.?\s+(\d{{1,2}})(?:st|nd|rd|th)?,?\s+(\d{{4}})(?!\d)'),
    ('day_first',rf'(?<!\d)(\d{{1,2}})(?:st|nd|rd|th)?\s+({MONTH})\.?,?\s+(\d{{4}})(?!\d)'),
    ('relative',r'\b(?:day after tomorrow|tomorrow|today|tonight)\b|今天|明天|后天|今晚|今早|明晚|明早'),
    ('weekday',r'\b(this|next)\s+('+'|'.join(DAYS)+r')\b|(本|这|下)(?:周|星期|礼拜)([一二三四五六日天])'),
)
UNPARSED_DATE = re.compile(rf'{NUM}月{NUM}[日号]|\b{MONTH}\s+\d{{1,2}}\b|\d{{1,2}}/\d{{1,2}}|'
                           r'\b(?:'+'|'.join(DAYS)+r')\b|(?:周|星期)[一二三四五六日天]',re.I)


def as_day(channel,m,base):
    if channel=='iso' or channel=='word_date':
        y,mo,d = map(number,m.groups())
        if not 1900<=y<=2099:
            raise ValueError('year_range')
        return date(y,mo,d)
    if channel in ('month_first','day_first'):
        mn,d = (m[1],m[2]) if channel=='month_first' else (m[2],m[1])
        y = int(m[3])
        if not 1900<=y<=2099:
            raise ValueError('year_range')
        return date(y,[s[:3] for s in MONTHS].index(mn[:3].lower())+1,int(d))
    if base is None:
        return None
    if channel=='relative':
        token = m[0].lower()
        n = 2 if token in ('后天','day after tomorrow') else int(token in ('tomorrow','明天','明晚','明早'))
        return base+timedelta(days=n)
    idx = DAYS.index(m[2].lower()) if m[2] else '一二三四五六日'.index(m[4].replace('天','日'))
    shift = 7 if (m[1] or m[3]).lower() in ('next','下') else 0
    return base+timedelta(days=shift+idx-base.weekday())


INTERVAL = re.compile(rf'(?:(?P<prefix>\bin\b|\bfor\b|lasting|duration|持续|时长|长达)\s*)?'
                      rf'(?P<n>{NUM}|半|half an?|an?|one and a half|{NUM}个半)\s*个?\s*'
                      r'(?P<unit>hours?|hrs?|mins?|minutes?|小时|分钟|分(?!钟))'
                      r'(?P<suffix>后|以后|之后|\s+from now)?(?![a-z])',re.I)
PART = r'(?:凌晨|清晨|早上|上午|中午|下午|晚上|傍晚|早晨|晚间)'
CLOCK = re.compile(
    rf"(?P<part>{PART})?\s*(?P<h>{NUM})\s*"
    rf"(?:(?:[:：](?P<m>\d{{2}})(?![\d:：]))|(?P<zh>点钟?|时)(?:(?P<frac>半|一刻|三刻)|(?P<zm>{NUM})分?)?"
    rf"|(?P<oc>o['’]?clock))?\s*(?P<ampm>[ap]\.?m\.?(?![a-z])|in the morning|in the evening|in the afternoon)?",
    re.I)


def minutes(m):
    raw = m['n'].lower()
    hours = m['unit'].lower().startswith(('h','小'))
    if raw in ('half a','half an','半'):
        return 30 if hours else 0
    if raw.endswith('个半') or raw=='one and a half':
        return (number(raw[:-2]) if raw.endswith('个半') else 1)*60+30 if hours else 0
    return (1 if raw in ('a','an') else number(raw))*(60 if hours else 1)


def clock_parts(m,context):
    hour = number(m['h'])
    minute = number(m['m'] or m['zm'] or '0')
    if m['frac']:
        minute = {'半':30,'一刻':15,'三刻':45}[m['frac']]
    if not 0<=hour<=23 or not 0<=minute<=59:
        raise ValueError('invalid_time')
    part = m['part']
    suffix = (m['ampm'] or '').lower()
    midday = part=='中午'
    if suffix and part:
        raise ValueError('conflicting_period')
    explicit = part is not None or bool(suffix)
    if not explicit and context and not m['m']:
        part = context
        explicit = True
    if explicit:
        pm = (part in ('下午','晚上','傍晚','晚间') or suffix.startswith('p') or
              suffix in ('in the evening','in the afternoon') or midday and hour<10)
        if not 1<=hour<=12:
            raise ValueError('invalid_period')
        if midday and hour==12:
            hour = 12
        else:
            hour = hour%12+12*int(pm)
    elif not m['m'] and 1<=hour<=12:
        raise ValueError('meridiem_required')
    return hour,minute
