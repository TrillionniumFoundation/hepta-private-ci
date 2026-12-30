"""Visible observations. No service names, frames, or answer keys enter this module."""
from dataclasses import dataclass
from pathlib import Path
import json,re
from dialogue_ground import extract as A,model as B
from dialogue_state import normalize as N

W=json.loads(Path(__file__).with_name('WEIGHTS.json').read_bytes())
Q=W['q']
DINING=re.compile(r"\b(?:restaurant|dining|table|reservations?|dinner|lunch|food|cuisine|eat(?:ing)?|cafe|bistro|dine)\b",re.I)
CONFLICT=re.compile(r"\b(?:not that|rather not|not (?:the )?(?:one|first|last|second)|wrong|decline|reject|instead|"
                    r"do(?:n't| not) (?:like|want)|not (?:interested|acceptable)|no longer|wouldn.t want)\b",re.I)
CHANGE=re.compile(r"\b(?:train|room|hotel|guest ?house|taxi|flight|cab|bus|car|rental|payment|tickets?|calendar|"
                  r"museum|attraction|show|movie|cinema|theat(?:re|er)|ride|concert|appointment|alarm)\b",re.I)
TRANSIT=re.compile(r"\b(?:taxi|ride|cab|train|flight|ticket|hotel|room)\b",re.I)
ACTION=re.compile(r"\b(?:reservations?|book|booking|reserve|table for|seats? for)\b",re.I)
EXPLICIT=re.compile(r"\b(?:yes|yeah|yep|certainly|perfect|correct|absolutely|definitely|okay|sure|go ahead|"
                    r"please do|sounds? (?:good|great|fine|lovely|perfect)|that(?:.s| is| would be) (?:great|fine|good|perfect)|"
                    r"works? for me|i.ll take|let.s go with|i (?:will|would) (?:take|like) (?:that|it))\b",re.I)
SPECIFIC=re.compile(r"\b(?:book|reserve|choose|take|try|go with|pick|prefer|like)\s+(?:me |us )?(?:that|there|this|it|one|them|the (?:first|second|last))\b",re.I)
RECOMMEND=re.compile(r"\b(?:may i suggest|where about|how about|what about|recommend|offer|suggest|try|choice|called|named|"
                     r"restaurant|table|option|found|available|book (?:it|that|a)|would you like)\b",re.I)
END_SESSION=re.compile(r"\b(?:bye|that.s all|nothing else|all i need|i.m done|that is all|that.s everything)\b",re.I)
PRONOUN=re.compile(r"^(?:the )?(?:that|this|it|us|me|you|one|another|what|them|there|some|i|same|a|an|any|no|is|a table|ok|"
                   r"for|yes|can|could|my|we|want|am|have|with|would|at|first|second|good|great|more|around|please|"
                   r"sure|which|new|last|im|yeah|yep|something|near|table|restaurant|lunch|dinner|food|place|time|"
                   r"looking|book|booking|reservation|people|there|not|party|noon|following|night|today|tomorrow)\b",re.I)
LOWER_NAME=re.compile(r"\b(?:restaurant (?:called|named|is)|recommend|suggest|book (?:a |the )?table at|"
                      r"reserve (?:a |the )?table at|book (?:it )?at|reserve (?:it )?at|go with|"
                      r"(?:book|reserve) (?!me |us |a |the (?:table|restaurant|first|second|last)))\s*",re.I)
AREA=re.compile(r"\b(?:north|east|south|west|centre|center|downtown)\b",re.I)
SKIP_NAME=re.compile(r"\b(?:time|serves?|cuisine|dishes|price|cheap|moderate|expensive|booked|food|please|"
                     r"will|there|would|could|must|looking|more|somewhere|some|options?|tables?|monday|tuesday|wednesday|thursday|"
                     r"friday|saturday|sunday|tonight|you|thanks?|tomorrow|booking|reservation|fine|sounds?)\b",re.I)


@dataclass(frozen=True)
class Turn:
    text:str
    prior:object
    own:tuple
    food:bool
    goal:bool
    disposition:str
    offered:bool
    repeated:bool


def from_text(j,x,p):
    values=list(p.items)
    for m in LOWER_NAME.finditer(x):
        a=m.end()
        tail=A.END.search(x,a)
        b=tail.start() if tail else len(x)
        a,b=N.trim(x,a,b)
        name=x[a:b]
        if (2<=len(name)<=60 and not PRONOUN.search(name) and not SKIP_NAME.search(name) and not N.TIME.search(name)
              and not AREA.fullmatch(name) and not A.CUISINE.fullmatch(name) and re.search(r'[A-Za-z]',name)
              and len(name.split())<=6):
            values.append(A.Edge(1,j,a,b,'marker',12))
    for m in AREA.finditer(x):
        if re.search(r"\b(?:in|around|on|near|at|the|prefer|to)\s+(?:the\s+)?$",x[:m.start()],re.I) or (
                re.match(r"\s+(?:area|side|part|of town)\b",x[m.end():],re.I)):
            values.append(A.Edge(2,j,*m.span(),'area',12))
    out=[]
    for i in range(3):
        taken=set()
        keep=[]
        for z in sorted(values,key=lambda t:(-t.coeff,t.a)):
            if z.field!=i:
                continue
            s=x[z.a:z.b]
            if i==1 and (z.witness!='quote' and (
                   PRONOUN.search(s) or SKIP_NAME.search(s) or AREA.fullmatch(s) or
                   z.witness=='capital' and (len(s.split())<2 or z.a==0 and not DINING.search(x)))):
                continue
            if i==2 and (PRONOUN.search(s) or SKIP_NAME.search(s)):
                continue
            if i==0 and not (N.time(s) or re.fullmatch(r'\d{1,2}:\d\d',s)):
                continue
            label=N.norm(s)
            if label in taken or any(z.a<e.b and e.a<z.b for e in keep):
                continue
            taken.add(label)
            keep.append(z)
        out.append(tuple(sorted(keep,key=lambda e:e.a)))
    return tuple(out)


def observe(j,role,x,asked,prior):
    old=A.observe(j,role,x,asked)
    p=A.observe(j,role,x) if role=='USER' and asked else old
    c=p.flags
    food=bool('food' in c or DINING.search(x) and not re.fullmatch('reservations?',x,re.I))
    goal=bool('booking' in c or ACTION.search(x) and re.search(r'\b(?:want|need|like|please|arrange|make|get|can|could)\b',x,re.I))
    if 'withdraw' in c or 'negative' in c or 'different' in c or CONFLICT.search(x) or END_SESSION.search(x):
        tag='negative'
    elif CHANGE.search(x) and ('switch' in c or goal or TRANSIT.search(x)) and (not food or TRANSIT.search(x)):
        tag='switch'
    elif EXPLICIT.search(x):
        tag='affirm'
    elif p.choice or SPECIFIC.search(x):
        tag='choice'
    else:
        tag='other'
    fields=from_text(j,x,p)
    offer=bool(role=='SYSTEM' and 'closed' not in c and tag!='switch' and
               RECOMMEND.search(x) and any(fields))
    return Turn(x,old,fields,food,goal,tag,offer,role=='USER' and N.norm(x)==prior)


def parse(history,text):
    if len(history)>W['max_history']:
        raise ValueError('history')
    asked=0
    prior=''
    trace=[]
    for j,(role,x) in enumerate((*history,('USER',text))):
        v=observe(j,role,x,asked,prior)
        trace.append(v)
        asked=v.prior.asked if role=='SYSTEM' else 0
        if role=='USER':
            prior=N.norm(x)
    return trace
