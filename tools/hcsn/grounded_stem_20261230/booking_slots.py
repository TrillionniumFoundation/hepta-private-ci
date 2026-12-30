"""Bilingual calendar, clock and count roles. No vocabulary from reference labels."""
import re,unicodedata
from functools import lru_cache
from datetime import date

MONTHS="january february march april may june july august september october november december".split()
WEEK="monday tuesday wednesday thursday friday saturday sunday".split()
EN="zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen twenty".split()
NUM=dict(zip(EN,range(21)))
NUM.update({"twenty "+w:20+n for n,w in enumerate(EN[1:10],1)})
NUM.update({"thirty":30,"thirty one":31,"a":1,"an":1,"single":1,"couple":2,"both":2,"dozen":12})
for i,t in enumerate("first second third fourth fifth sixth seventh eighth ninth tenth eleventh twelfth thirteenth fourteenth fifteenth sixteenth seventeenth eighteenth nineteenth twentieth".split(),1):
    NUM[t]=i
    if i<10:
        NUM["twenty "+t]=20+i
NUM.update({"thirtieth":30,"thirty first":31})
CN={k:i for i,k in enumerate("零一二三四五六七八九")}
CN.update({"〇":0,"两":2,"兩":2})
DIG=r"[0-9]{1,2}"
CNUM=r"(?:[零〇一二三四五六七八九十两兩]{1,3}|"+DIG+r")"
ENUM=r"(?:"+DIG+r"(?:st|nd|rd|th)?|"+"|".join(sorted(NUM,key=len,reverse=True))+r")"
MONTH="(?:"+"|".join(MONTHS+[m[:3] for m in MONTHS])+r")\.?"
CNDAY={"明天":"tomorrow","明日":"tomorrow","今天":"today","今日":"today","后天":"day after tomorrow","後天":"day after tomorrow","昨天":"yesterday"}
CNDAY.update({p+d:WEEK[i] for p in ("周","星期","礼拜","禮拜") for i,d in enumerate("一二三四五六日")})
CNDAY.update({p+"天":"sunday" for p in ("周","星期","礼拜","禮拜")})
DAYS=re.compile(r"\b(day after tomorrow|tomorrow|today|yesterday|"+"|".join(WEEK)+r")\b|("+"|".join(CNDAY)+")")
MDF=[
 re.compile("("+CNUM+r")\s*月\s*("+CNUM+r")\s*(?:日|号|號)?"),
 re.compile(r"\b("+MONTH+r")\s+(?:the\s+)?("+ENUM+r")\b"),
 re.compile(r"\b("+ENUM+r")(?:\s+(?:of|in))?\s+("+MONTH+r")\b"),
 re.compile(r"(?<![0-9])("+DIG+r")\s*[/\-]\s*("+DIG+r")(?![0-9])"),
]
CLOCK=re.compile(r"(?<!\d)(?:(凌晨|早晨|早上|上午|中午|下午|晚上|傍晚|晚间|晚間|晚|早)\s*(?:的\s*)?)?("+CNUM+r")\s*(?:(:|点|點|时|時|\.)(?:\s*("+CNUM+r"|半|一刻|三刻)\s*分?)?|\s*(o.clock))?\s*(a\.?m\.?|p\.?m\.?|in the morning|in the afternoon|in the evening|at night|noon|midnight)?(?![0-9])")
EN_CLOCK=re.compile(r"\b("+"|".join(EN[1:13])+r")\s*(o.clock|\s+thirty)?\s*(am|pm|in the morning|in the afternoon|in the evening|at night|noon|midnight)\b")
COUNTS={
"rooms": [r"("+CNUM+r")\s*(?:个|個)?\s*(?:间|間)(?:房|客)?",r"("+CNUM+r")\s*(?:个|個)?房(?:间|間)",r"\b("+ENUM+r")\s+(?:(?:hotel|deluxe|guest|standard|family|double|single|twin|separate|non smoking|adjoining|connecting)\s+){0,3}(?:rooms?|suites?|bedrooms?)\b",r"\b(?:rooms?|suites?)\s*(?:x|for|is|are|of|:)?\s*("+ENUM+r")\b"],
"nights":[r"("+CNUM+r")\s*(?:个|個)?\s*(?:晚|夜|天)",r"\b("+ENUM+r")\s+(?:(?:consecutive|more|additional)\s+)?(?:nights?|days?)\b",r"\b(?:nights?|days?)\s*(?:is|are|of|:)?\s*("+ENUM+r")\b"],
"people":[r"("+CNUM+r")\s*(?:个|個)?\s*(?:人|位|名|个座|席)",r"\b("+ENUM+r")\s+(?:of us|people|persons?|guests?|adults?|diners?|patrons?|customers?|seats?|pax|friends?|folks|participants?)\b",r"\b(?:party of|group of|table for|seats? for|seating for|reservation for|number of people (?:is|will be)|for all|for the)\s+("+ENUM+r")\b(?!\s*(?:am|pm|:|o.clock|[.]\d|[ap]\.m))",r"\bfor\s+("+ENUM+r")\s*(?:at|on|please|people|of us|,|$)"]
}
COUNTS={k:[re.compile(v) for v in vals] for k,vals in COUNTS.items()}


def num(s):
    if not s:
        return None
    if s in NUM:
        return NUM[s]
    if s in CN:
        return CN[s]
    if "十" in s:
        x,_,y=s.partition("十")
        if (not x or x in CN) and (not y or y in CN):
            return 10*CN.get(x,1)+CN.get(y,0)
    if s[0] in CN and all(x in CN for x in s):
        return int("".join(str(CN[x]) for x in s))
    if s[0].isdigit():
        return int(re.match(r"[0-9]+",s)[0])
    return None


def day(mm,dd):
    try:
        d=date(2000,mm,dd)
        return f"{d.month:02d}-{d.day:02d}"
    except (TypeError,ValueError):
        return None


def prior_month(m):
    return next((j for j,x in enumerate(MONTHS,1) if m.rstrip(".")==x or m.rstrip(".")==x[:3]),None)


def clock_value(match,lang):
    if lang=="word":
        h=num(match[1])
        part=match[3]
        minute=30 if match[2] and "thirty" in match[2] else 0
    else:
        h=num(match[2])
        part=match[1] or match[6] or ""
        unit=match[3]
        if not (unit or part or match[5]):
            return None
        if unit=="." and (not match[4] or not part):
            return None
        if unit==":" and not match[4]:
            return None
        minute={"半":30,"一刻":15,"三刻":45}.get(match[4],num(match[4]) if match[4] else 0)
    if h is None or h>=24 or minute is None or minute>=60:
        return None
    if 1<=h<=12 and part:
        if re.search(r"pm|p\.m|afternoon|evening|night$|noon|下午|晚上|中午|晚|傍晚",part) and part!="midnight":
            h=12+h%12
        elif re.search(r"am|a\.m|morning|midnight|早|凌晨|上午",part):
            h=h%12
    return f"{h:02d}:{minute:02d}"

def normal(s):
    s=unicodedata.normalize("NFKC",s).casefold().replace("’","'")
    s=re.sub(r"(?<=\w)-(?=[a-z])"," ",s)
    return " ".join(s.split())


@lru_cache(maxsize=4096)
def spans(text):
    s=normal(text)
    masks=[]
    out=[]
    def take(m,k,value):
        if value is None or value==0:
            return
        l,h=m.span()
        if any(a<h and l<b for a,b in masks):
            return
        masks.append((l,h))
        out.append((l,k,value))
    for i,rx in enumerate(MDF):
        for m in rx.finditer(s):
            if i in (0,3):
                a,b=num(m[1]),num(m[2])
                if i==3 and a and a>12:
                    a,b=b,a
            elif i==1:
                a,b=prior_month(m[1]),num(m[2])
            else:
                a,b=prior_month(m[2]),num(m[1])
            take(m,"date",day(a,b))
    for m in DAYS.finditer(s):
        take(m,"date",m[1] or CNDAY[m[2]])
    for m in CLOCK.finditer(s):
        take(m,"time",clock_value(m,"digit"))
    for m in EN_CLOCK.finditer(s):
        take(m,"time",clock_value(m,"word"))
    for key,patterns in COUNTS.items():
        for rx in patterns:
            for m in rx.finditer(s):
                take(m,key,num(m[1]))
    return tuple(sorted(out))


FIELDS={"restaurant":("date","time","people"),"hotel":("date","nights","rooms")}
PROMPT={
"people":r"how many (?:people|guests?|diners?|persons?|adults?|seats?)|party size|number of (?:people|guests)|几[个位個人名]|幾[个位個人名]|多少[个位個人名]|人数|人數",
"rooms":r"how many (?:hotel )?rooms|number of rooms|多少间|几间|房间数|幾間|房間數",
"nights":r"how long|how many (?:nights|days)|number of (?:nights|days)|几[晚夜天]|幾[晚夜天]|多久|多少[晚夜天]",
"date":r"what (?:date|day)|which (?:day|date)|check in date|几月|哪一?天|日期|幾月|日子",
"time":r"when|what time|which time|what hour|几点|时间|幾點|時間"
}


def extract(s,domain,question=""):
    if domain not in FIELDS:
        return {}
    slots=FIELDS[domain]
    x={k:v for _,k,v in spans(s) if k in slots}
    if question:
        q=normal(question)
        t=normal(s)
        for k in ("people","rooms","nights"):
            if k in slots and k not in x and re.search(PROMPT[k],q):
                m=re.fullmatch(r"(?:just |only |for |共|就|一共|要|订|訂)?("+ENUM+"|"+CNUM+r")(?:[.,!。! ]*|个|位|個|间|間|人|晚| please|就行|就好| of us| will do| is fine)[.,!。! ]*",t)
                if m and num(m[1]):
                    x[k]=num(m[1])
                    break
    return x


def ambiguity(s,domain):
    return any(len({v for _,k,v in spans(s) if k==field})>1 for field in FIELDS.get(domain,()))
