"""Small, fixed candidate grammar for public simulated requests. No lookup in annotated frames."""
from dataclasses import dataclass
from datetime import date,timedelta
from functools import lru_cache
import re

from prefix import require

SIM_DATE = date(2019,3,1)
DAYS = "monday tuesday wednesday thursday friday saturday sunday".split()
DATES = {d:(i-SIM_DATE.weekday())%7 for i,d in enumerate(DAYS)}
ORDINAL = {w:i for i,w in enumerate(
    "zero first second third fourth fifth sixth seventh eighth ninth tenth eleventh twelfth "
    "thirteenth fourteenth fifteenth sixteenth seventeenth eighteenth nineteenth twentieth".split())}
NUMBER = {w:i for i,w in enumerate(
    "zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen "
    "sixteen seventeen eighteen nineteen twenty".split())}
NUMBER.update(pair=2,couple=2,single=1)
RX = re.compile(r"\d+(?::\d\d)?(?:st|nd|rd|th)?|[^\W\d_]+(?:['’-][^\W\d_]+)*|[$&]",re.I)
DIGIT = re.compile(r"(\d+)(st|nd|rd|th)?")
CLOCK = re.compile(r"(\d{1,2}):(\d\d)")
FROM = frozenset("from origin depart departing leave leaving pickup start starting outbound checkin".split())
TO = frozenset("to into arriving destination returning return back until through checkout ending dropoff".split())
PLACE = frozenset("near in around located at nearby area within city town visiting towards toward".split())
WHEN = frozenset("by on for at around before after until between from to about past till".split())
HINT = frozenset("named called titled name book reserve play song event restaurant movie theater hotel album appointment doctor".split())
BRIDGE = frozenset("of and the & in at by for on de".split())
GENERIC = frozenset(("a an i i'm i'd i'll i’m you your we it it's yes no is that's that sounds can could will would "
                     "when which where what's what and how there please help find look tell let show book make "
                     "get do does then just great good sure okay ok want thanks thank well hi hello sorry "
                     "perfect alright correct not nice need now also please check here are go my have for "
                     "that then so fine yeah any something oh why all").split())
SHORT = frozenset(("on in from to for a an the it i at this that is my and by are has with would like of or "
                   "any go be as your no so yes how they you $ &").split())
TAG = frozenset("want for some like serves serving type play category food like prefer genre listen a an the".split())
CLUES = TAG|HINT
OMIT = SHORT|GENERIC
TIMES = frozenset("am pm noon midnight o'clock o’clock morning evening afternoon tonight night".split())


def keys(s):
    return tuple(m[0].casefold() for m in RX.finditer(s))


@dataclass(frozen=True)
class Span:
    value: str
    lo: int
    hi: int
    kind: str
    source: str


def number(w):
    if w in NUMBER:
        return NUMBER[w]
    m = DIGIT.fullmatch(w)
    if m and len(m[1])<=5 and not m[2]:
        return int(m[1])
    return None


def times(ws,i):
    t = ws[i]
    if t in ("midnight","noon"):
        yield Span("00:00" if t=="midnight" else "12:00",i,i+1,"clock","literal")
        return
    m = CLOCK.fullmatch(t)
    h,minute = (int(m[1]),int(m[2])) if m else (number(t),0)
    if h is None or h>=24 or minute>=60:
        return
    pre = ws[i-1] if i else ""
    tail = ws[i+1:i+6]
    now = tail[:1]
    mark = ""
    if tail[:2] in (("a","m"),("p","m")):
        mark = tail[0]+"m"
    elif now and now[0] in ("am","pm"):
        mark = now[0]
    elif set(tail)&{"night","evening","afternoon","tonight"}:
        mark = "pm"
    elif "morning" in tail:
        mark = "am"
    if not m and not mark and pre not in WHEN and not (set(now)&TIMES):
        return
    if mark and 0<h<=12:
        yield Span(f"{h%12+12*(mark=='pm'):02}:{minute:02}",i,i+1,"clock","marked")
    else:
        yield Span(f"{h:02}:{minute:02}",i,i+1,"clock","ambiguous")
        if 0<h<=12:
            yield Span(f"{(h+12)%24:02}:{minute:02}",i,i+1,"clock","ambiguous_alt")


def dates(ws,i):
    t = ws[i]
    pre = ws[i-1] if i else ""
    before = ws[max(i-3,0):i]
    after = ws[i+1:i+3]
    def fmt(days,kind):
        return Span((SIM_DATE+timedelta(days=days)).isoformat(),i,i+1,"date",kind)
    if t in ("today","tonight","tomorrow","yesterday"):
        n = 1 if t=="tomorrow" else -1 if t=="yesterday" else 0
        yield fmt(n+int(n==1 and pre=="after"),"relative")
    elif t in DATES:
        n = DATES[t]
        yield fmt(n,"weekday")
        yield fmt(n+7,"following")
    elif t in ORDINAL or (m:=DIGIT.fullmatch(t)):
        if t in ORDINAL:
            n = ORDINAL[t]
        elif len(m[1])<=2 and (m[2] or pre=="march" or ("march" in before and pre=="the") or "march" in after):
            n = int(m[1])
        else:
            return
        if 1<=n<=31:
            yield fmt(n-1,"absolute")
    elif t=="week" and pre in ("a","one","next"):
        yield fmt(7,"relative")
    if after and after[0] in ("days","day"):
        n = number(t)
        if n is not None and n<=31:
            yield fmt(n,"relative")


def surfaces(s,matches,ws):
    def title(i):
        return matches[i][0][0].isupper() and ws[i] not in GENERIC and ws[i] not in DATES
    def emit(i,j,source):
        return Span(s[matches[i].start():matches[j-1].end()],i,j,"open",source)
    for i,w in enumerate(ws):
        if title(i) and w not in ("march","pm","am"):
            j = i+1
            while j<len(ws) and j-i<7:
                if title(j) or (ws[j].isdigit() and len(ws[j])<=4):
                    j += 1
                elif j+1<len(ws) and j-i<6 and ws[j] in BRIDGE and title(j+1):
                    j += 2
                else:
                    break
            yield emit(i,j,"title")
            if j>i+1:
                yield emit(i,i+1,"piece")
            if j>i+2 and ws[j-2] in BRIDGE:
                yield emit(i,j-2,"piece")
        if i and ws[i-1] in CLUES and w not in OMIT and w.isalpha():
            yield emit(i,i+1,"tag")
            if i+1<len(ws) and ws[i+1].isalpha() and ws[i+1] not in OMIT:
                yield emit(i,i+2,"tag")


@dataclass
class Line:
    words: tuple
    spans: dict
    starts: dict
    question: bool


def parse(s):
    matches = list(RX.finditer(s))
    ws = tuple(q[0].casefold() for q in matches)
    by = dict(date=[],clock=[],count=[],open=list(surfaces(s,matches,ws)))
    starts = {}
    for i,t in enumerate(ws):
        starts.setdefault(t,[]).append(i)
        n = number(t)
        if n is not None:
            by["count"].append(Span(str(n),i,i+1,"count","numeric"))
        by["date"].extend(dates(ws,i))
        by["clock"].extend(times(ws,i))
    return Line(ws,by,starts,"?" in s)


@dataclass(frozen=True)
class Field:
    name: str
    kind: str
    default: str
    values: tuple
    side: int
    cues: frozenset
    categorical: bool

    @property
    def optional(self):
        return self.default is not None


def field(s,default):
    name = s["name"]
    terms = set(keys(name))
    cue = (terms|set(keys(s["description"]))) - SHORT - GENERIC - {"number","of","the","whether"}
    if "date" in terms:
        kind = "date"
    elif "time" in terms:
        kind = "clock"
    elif s["is_categorical"]:
        kind = "enum"
    elif terms & {"number","passengers","travelers","amount","rating","rooms","count","size","guests","year"}:
        kind = "count"
    else:
        kind = "open"
    back = TO|{"dropoff","inbound","out","arrival","end"}
    front = FROM|{"departure","pickup","outbound","in"}
    direction = -1 if terms&front else 1 if terms&back else 0
    return Field(name,kind,default,tuple(s["possible_values"]),direction,frozenset(cue),s["is_categorical"])


def catalog(schema):
    out = {}
    for service in schema:
        slots = {v["name"]:v for v in service["slots"]}
        for x in service["intents"]:
            opt = x["optional_slots"]
            full = list(x["required_slots"])+list(opt)
            require(len(full)==len(set(full)) and all(isinstance(t,str) for t in opt.values()),"slot definitions")
            k = (service["service_name"],x["name"])
            require(k not in out,"action name")
            out[k] = tuple(field(slots[t],opt.get(t)) for t in sorted(full))
    return tuple(sorted(out)),tuple(out[k] for k in sorted(out))


@lru_cache(1024)
def forms(t):
    base = keys(t)
    if len(base)==1 and base[0].isdigit():
        return (base,)+tuple((k,) for k,n in NUMBER.items() if str(n)==base[0])
    return (base,)


def named(line,t):
    for f in forms(t):
        if not f:
            continue
        for i in line.starts.get(f[0],()):
            if line.words[i:i+len(f)]==f:
                yield Span(t,i,i+len(f),"enum","literal" if f==keys_cached(t) else "numeric")


keys_cached = lru_cache(1024)(keys)
