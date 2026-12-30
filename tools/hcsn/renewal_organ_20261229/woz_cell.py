"""Offline typed state only. No external tools or reference labels.

A shared argument field for three service cells. Python supplies local evidence,
performs text matching and materializes typed indices. All active state and
field projections are checked integer HIA steps.
"""
from dataclasses import dataclass
from datetime import time
import re
import argument_field as fmt
import hia_q38 as h

DOM=("restaurant","hotel","train")
KEYS=("restaurant-bookday","restaurant-bookpeople","restaurant-booktime",
      "hotel-bookday","hotel-bookpeople","hotel-bookstay","train-day","train-bookpeople")
DAYS=fmt.DAYS
NUM="zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen".split()
NUM_RE=r"(?:"+"|".join(NUM)+r"|1[0-5]|[1-9])"
DAY_RE=r"\b("+"|".join(DAYS)+r")s?\b"
TIME_RE=r"\b(?:[0-1]?[0-9]|2[0-3])(?::[0-5][0-9]\s*(?:am|pm)?|\s*(?:am|pm))\b"
PARTY=(
 r"\b(?:party|group|table|booking|reservation) (?:of|for) ("+NUM_RE+r")\b",
 r"\b("+NUM_RE+r") (?:of us|people|ppl|persons?|guests?|tickets?|passengers?|adults?|travell?ers?|diners?|seats?)\b",
 r"\b(?:for|there (?:will be|are)|we (?:are|will be)) (?:the )?("+NUM_RE+r")(?!\w|:|\s*(?:am|pm|nights?|days?|stars?|weeks?|minutes?|hours?|rooms?|pounds?|pence)\b)",
 r"\b(?:we are|there are) ("+NUM_RE+r")\b")
NIGHTS=r"\b("+NUM_RE+r")[- ]+nights?\b"
SAME_DAY=r"\b(?:same day|same date|day (?:that )?(?:i|we) (?:arrive|get there))\b"
SAME_PEOPLE=r"\b(?:same (?:number of (?:people|persons|guests)|group|party)|(?:all|both) of us)\b"
DOMAIN_WORDS=(
 r"restaurants?|places? to eat|foods?|dinner|dining|lunch|cuisine|tables?|to eat|to dine|eater(?:y|ies)|meals?|breakfast place|bistro|pizzeria",
 r"hotels?|lodgings?|somewhere to stay|place to stay|guest ?houses?|bed and breakfast|b ?& ?b|rooms?|nights?|accommodations?|staying|internet|wifi|stars?|parking",
 r"trains?|rail(?:way)?|tickets?|train station|railroad|rail tickets?|depart(?:s|ure|ing)?|arrival time|one way|return fare")
OTHER=r"\b(?:taxi|taxis|bus|buses|cab|police|hospital|museum|attractions?|gallery|park|cinema|college)\b"
ASK_COUNT=r"\b(?:how many (?:people|persons|guests|tickets|passengers|seats|will|are)|size of (?:the|your) (?:group|party)|number of (?:people|guests))\b"
ASK_STAY=r"\b(?:how (?:long|many nights)|number of nights)\b"
BOOK=r"\b(?:book|booking|reserve|reservation|table|party|for us|for me|tickets?|reference|people|seats?)\b"
NEG=r"\b(?:cancel|forget (?:the|that|it)|never ?mind|no longer|do not (?:book|reserve)|don't (?:book|reserve))\b"
HALF=h.S//2
ZERO=(0,)*5
Z=(0,)*20
def need(ok,reason):
    if not ok:
        raise ValueError(reason)

def number(s):
    return NUM.index(s) if s in NUM else int(s)

def compact(s):
    return " ".join(s.lower().replace("’","'").split())

def mentions(s):
    hits=[]
    for j,pattern in enumerate(DOMAIN_WORDS):
        for m in re.finditer(r"\b(?:"+pattern+r")\b",s):
            hits.append((m.start(),j))
    return [i for _,i in sorted(hits)]

def one(values):
    return next(iter(values)) if len(values)==1 else 0

def fields(s,previous):
    # Slot 0 represents absence in a temporary typed reading.
    days=set(DAYS.index(x)+1 for x in re.findall(DAY_RE,s))
    nights={number(x) for x in re.findall(NIGHTS,s)}
    parties=set()
    for pattern in PARTY:
        for m in re.finditer(pattern,s):
            if not re.match(r":|\s*(?:am|pm|nights?|days?|stars?|rooms?)\b",s[m.end():]):
                parties.add(number(m[1]))
    short=re.fullmatch(r"(?:(?:yes|no)[, ]+)?("+NUM_RE+r")(?:[, ]+please)?[.!]?",s)
    if short:
        if re.search(ASK_STAY,previous):
            nights.add(number(short[1]))
        elif re.search(ASK_COUNT,previous):
            parties.add(number(short[1]))
    if re.search(r"\b(?:just (?:me|myself)|myself only|only me)\b",s):
        parties.add(1)
    if re.search(r"\b(?:the two of us|both of us|my (?:wife|friend|husband|partner) and i)\b",s):
        parties.add(2)
    readings=set()
    for m in re.finditer(TIME_RE,s):
        k=fmt.clock(m[0].strip())
        if k is not None:
            t=time.fromisoformat(k)
            readings.add(1+t.hour*60+t.minute)
    return (one(days),one(parties),one(readings),one(nights))


# A neural-time increment has two retentions 1/2 and 3/4, with nonnegative
# excitation. The competing services are never supplied by the benchmark.
def clock_rows(coupled):
    rows=[]
    for j in range(3):
        rows.append((j,6+j,HALF,HALF,0))
    for j in range(3):
        rows.append((3+j,j if coupled else 6+j,3*h.S//4,h.S//4,0))
    return tuple(rows)+(ZERO,)*14

def read_rows():
    return tuple((j,3+j,3*h.S//4,h.S//4,0) for j in range(3))+(ZERO,)*17

@dataclass
class Bus:
    engine:object
    coupled:bool
    value:tuple=(0,)*6
    residual:tuple=Z
    def tick(self,signal):
        x=self.value+signal+(0,)*23
        u,c=self.engine.step(x,clock_rows(self.coupled),self.residual)
        self.value=u[:6]
        self.residual=c
        y,_=self.engine.step(self.value+(0,)*26,read_rows(),Z)
        # Decline a tie or a score below one eighth of a new direct event.
        return y[:3].index(max(y)) if max(y)>=h.Q//8 and y[:3].count(max(y))==1 else None

ARMS=("reset","latch","echo","system","uncoupled","coupled")
TABLE={0:tuple(DAYS),1:tuple(map(str,range(1,9))),
       2:tuple(f"{n//60:02d}:{n%60:02d}" for n in range(1440)),
       3:tuple(DAYS),4:tuple(map(str,range(1,9))),5:tuple(map(str,range(1,9))),
       6:tuple(DAYS),7:tuple(map(str,range(1,16)))}

def bind(engine,state,owner,signal,same_day,same_count,allow):
    # Do not set fields solely by interpreting a SYSTEM utterance.
    # Addresses 0..7 hold earlier state, 8..11 hold fresh measurements.
    rows=[(k,k,h.S,0,0) for k in range(8)]
    if owner is not None and allow:
        keys=((0,1,2),(3,4,5),(6,7))[owner]
        features=((0,1,2),(0,1,3),(0,1))[owner]
        for k,r in zip(keys,features):
            v=signal[r]
            if v and v<=len(TABLE[k]) and not (k==7 and v in range(11,15)):
                rows[k]=(8+r,8+r,h.S,0,0)
            elif not v and ((r==0 and same_day) or (r==1 and same_count)):
                # Read another service only on explicit reference and agreement.
                options=[i for i in (r,r+3,r+6) if i!=k and state[i]]
                if len({state[i] for i in options})==1 and state[options[0]]<=len(TABLE[k]):
                    source=options[0]
                    rows[k]=(source,source,h.S,0,0)
    y,c=engine.step(state+signal+(0,)*20,tuple(rows)+(ZERO,)*12,Z)
    need(not any(c) and not any(y[8:]),"copy remainder")
    return y[:8]


def visible(payload):
    return {KEYS[i]:TABLE[i][k-1] for i,k in enumerate(payload) if k}


class Circuit:
    def __init__(self,engine):
        self.e=engine
        self.owner=None
        self.context=None
        self.fields={k:(0,)*8 for k in ARMS}
        self.clock={k:Bus(engine,k=="coupled") for k in ("uncoupled","coupled")}

    def turn(self,text,previous):
        s=compact(text)
        p=compact(previous)
        main,old=mentions(s),mentions(p)
        value=fields(s,p)
        same=bool(re.search(SAME_DAY,s)),bool(re.search(SAME_PEOPLE,s))
        if value[3] and not main:
            main=[1]
        if main:
            self.owner=main[-1]
        if main or old:
            self.context=(main or old)[-1]
        owners=dict(reset=main[-1] if main else None,latch=self.owner,echo=self.owner,system=self.context)
        signal=tuple(h.Q if main and main[-1]==i else h.Q//2 if i in main else
                     h.Q//2 if not main and old and old[-1]==i else 0 for i in range(3))
        for name,clock in self.clock.items():
            owners[name]=clock.tick(signal)
        # A short answer lacks an explicit service. Block leakage from a
        # competing non-target service and avoid writing into cancelled turns.
        allow=not re.search(NEG,s) and not (re.search(OTHER,s) and not re.search(
            r"\b(?:hotel|restaurant|train|ticket|table|dinner|room|night)s?\b",s))
        replies={}
        for name,owner in owners.items():
            x=fields(s,"") if name in ("latch","echo","reset") else value
            if name=="reset":
                self.fields[name]=(0,)*8
            sd,sc=same if name not in ("reset","latch") else (False,False)
            valid=bool(allow)
            if owner in (0,1):
                prompts=p if name not in ("latch","echo","reset") else ""
                if not (re.search(BOOK,s) or x[1] or x[3] or owner==0 and x[2] or
                        re.search(r"\b(?:which|what) day\b",prompts) or sd or sc or
                        any(self.fields[name][owner*3:owner*3+3])):
                    valid=False
            self.fields[name]=bind(self.e,self.fields[name],owner,x,sd,sc,valid)
            replies[name]=visible(self.fields[name])
        return replies
