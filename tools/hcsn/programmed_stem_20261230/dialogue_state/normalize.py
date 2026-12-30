"""Surface forms only. Relative dates never acquire a hidden reference day."""
from datetime import date
import re

DOW=r"(?:mon|tues|wednes|thurs|fri|satur|sun)day"
MONTH=r"(?:jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|jun(?:e)?|jul(?:y)?|aug(?:ust)?|sep(?:tember)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?)"
ORD=r"(?:[1-9]|[12]\d|3[01])(?:st|nd|rd|th)?"
DATE=re.compile(r"\b(?:the day after tomorrow|day after tomorrow|today|tomorrow|tonight|"
                r"(?:this |next |coming |this coming )?"+DOW+r"|\d{4}[-/]\d{1,2}[-/]\d{1,2}|"
                r"(?:the )?"+ORD+r" (?:of )?"+MONTH+r"(?:,? \d{4})?|"
                +MONTH+r" (?:the )?"+ORD+r"(?:,? \d{4})?|"
                r"\d{1,2}/\d{1,2}(?:/\d{4})?|(?:the )?(?:[1-9]|[12]\d|3[01])(?:st|nd|rd|th))\b",re.I)
NUMS='zero one two three four five six seven eight nine ten eleven twelve'.split()
HOUR=r'(?:[01]?\d|2[0-3]|'+'|'.join(NUMS[1:])+')'
MER=r'(?:[ap]\.?m\.?|o[’\' ]?clock)'
DAY=r'(?:morning|afternoon|evening|night)'
TIME=re.compile(r"\b(?:midnight|noon|(?:"+DAY+r"\s+)?"+HOUR+r"(?::[0-5]\d)?(?:\s*"+MER+r")?"
                r"(?: (?:in )?(?:the |this )?"+DAY+r")?)(?![\w:])",re.I)
PREP=re.compile(r"(?:\b(?:at|by|around|for|from|starting|about|time is|start at))\s*$",re.I)
NUMERALS=re.compile(r"(?<!\w)("+'|'.join(NUMS)+r")(?!\w)",re.I)
WORDS=re.compile(r"[\w]+(?:['’][\w]+)*")


def norm(x):
    return ' '.join(x.casefold().split())


def trim(x,a,b):
    while a<b and x[a] in ' \t\"“”‘’.,:-':
        a+=1
    while a<b and x[b-1] in ' \t\"“”‘’.,:?!-':
        b-=1
    return a,b


def time(x):
    y=NUMERALS.sub(lambda m:str(NUMS.index(m.group(1).lower())),norm(x).replace('.',''))
    if y in ('midnight','noon'):
        return '00:00' if y=='midnight' else '12:00'
    match=re.fullmatch(r"(?:(morning|afternoon|evening|night) )?([01]?\d|2[0-3])(?::([0-5]\d))?"
                       r"(?:\s*(a ?m|p ?m|o[’' ]?clock))?(?: (?:in )?(?:the |this )?"
                       r"(morning|afternoon|evening|night))?",y)
    if not match:
        return None
    before,h,m,ampm,after=match.groups()
    h=int(h)
    if ampm and ampm[:1]=='o':
        ampm=None
    mark=before or after
    if mark and after and before:
        return None
    if mark or ampm:
        if not 1<=h<=12:
            return None
        if mark=='night' and (h==12 or h<5):
            return None
        pm=mark!='morning' if mark else ampm.startswith('p')
        if ampm and ampm.startswith('p')!=pm:
            return None
        h=h%12+12*pm
    elif m is None or 1<=h<=12:
        return None
    return '%02d:%s'%(h,m or '00')


def absolute_date(x):
    y=norm(x)
    m=re.fullmatch(r'(\d{4})[-/](\d{1,2})[-/](\d{1,2})',y)
    if m:
        y,m,d=map(int,m.groups())
    else:
        hit=re.fullmatch('('+MONTH+r') (?:the )?(\d{1,2})(?:st|nd|rd|th)?,? (\d{4})',y)
        if not hit:
            return None
        m='jan feb mar apr may jun jul aug sep oct nov dec'.split().index(hit[1][:3])+1
        d,y=int(hit[2]),int(hit[3])
    try:
        return date(y,m,d).isoformat()
    except ValueError:
        return None


def equiv(i,x,refs):
    if x is None or not refs:
        return 'absent'
    if x in refs:
        return 'raw'
    if norm(x) in {norm(v) for v in refs}:
        return 'case'
    if i in (0,1):
        adapter=absolute_date if i==0 else time
        v=adapter(x)
        for y in refs:
            if v and v==adapter(y):
                return 'date_iso' if i==0 else 'clock'
    return 'mismatch'
