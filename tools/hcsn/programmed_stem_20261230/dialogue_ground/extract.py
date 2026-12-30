"""Bounded English surface witnesses, no frames or hidden ontology values."""
from dataclasses import dataclass
from pathlib import Path
import json,re
from dialogue_state import normalize as N
from dialogue_ask.read import validate

WEIGHTS=json.loads(Path(__file__).with_name('WEIGHTS.json').read_bytes())
NOUN=re.compile(r"\b(?:restaurants?|food|dining|lunch|dinner|breakfast|table|cuisine|eat|eating|meal|bistro|cafe|pizza|dine|diner|steakhouse|eateries|eatery|sushi|burgers?|foodie|brunch|seats?)\b",re.I)
REQUEST=re.compile(r"\b(?:reserve|reserving|book|booking|make (?:me |us )?(?:a )?reservations?|get (?:me |us )?(?:a )?reservations?|please (?:make|arrange) it|arrange a reservation|"
                   r"need (?:a |the )?(?:table|reservation)|get (?:me )?a table|reservation (?:for|at)|table for|make it for)\b",re.I)
OTHER=re.compile(r"\b(?:hotel|train|taxi|uber|cab|bus|flight|ticket|movie|concert|calendar|alarm|weather|rental|car|room|lodging|airport|station|theater|theatre|apartment|payment|transfer)\b",re.I)
SHIFT=re.compile(r"\b(?:now|also|book|search|find|reserve|need|want|show|tell|how|what|look|looking|call|get|like)\b",re.I)
DENY=re.compile(r"\b(?:cancel|nevermind|never mind|forget (?:it|that|this)|do not book|don.t (?:want (?:a )?reservation|book)|stop|withdraw|no thank you|no thanks)\b",re.I)
ALT=re.compile(r"\b(?:another|different|else|other (?:place|option|choice)|neither|not (?:this|that|those)|none of)\b",re.I)
NO=re.compile(r"^(?:no|nope|nah)\b",re.I)
YES=re.compile(r"^(?:yes|yep|ok(?:ay)?|sure|please do|sounds? good|that(?:'s| is| sounds)? (?:great|good|fine|nice|perfect|works)|certainly|right|perfect|correct|great|absolutely|go ahead)\b",re.I)
REF=re.compile(r"\b(?:it|there|this|that|them|one|the same|go with|would work|works for me|sounds good|let.s do)\b",re.I)
CHOICE=re.compile(r"\b(?:first|second|third|fourth|last|former|latter|1st|2nd|3rd|4th)\b",re.I)
ORD={'first':1,'former':1,'1st':1,'second':2,'2nd':2,'third':3,'3rd':3,'fourth':4,'4th':4,'last':-1,'latter':-1}
FINISHED=re.compile(r"\b(?:booked|reserved|reservation is|booking is|completed|confirmation|confirmed|taken care of|arranged|reference (?:code|number)|successfully)\b",re.I)
ASK=re.compile(r"[?]|\b(?:which|when|where|what|can you give|please (?:provide|tell)|would you|let me know)\b",re.I)
NAME_REQ=re.compile(r"\b(?:name|which (?:restaurant|one|place)|what restaurant)\b",re.I)
CITY_REQ=re.compile(r"\b(?:city|location|which (?:town|area)|where|what (?:part|area))\b",re.I)
TIME_REQ=re.compile(r"\b(?:time|when|hour)\b",re.I)
PLAIN_AREA=re.compile(r"\b(?:north|south|east|west|centre|center|downtown)\b",re.I)
CITY_BEFORE=re.compile(r"\b(?:in|near|around|within|towards?|city of|located in|town of|location is|area is)\s+(?:the )?$",re.I)
CITY_AFTER=re.compile(r"^\s+(?:area|region|city|neighbou?rhood|county|side(?: of town)?)\b",re.I)
NAME_BEFORE=re.compile(r"\b(?:called|named|at|try|recommend|try out|suggest|book|reserve|found|about|name is|"
                       r"restaurant is|go with|go to|recommendation is)\s+(?:the )?$",re.I)
CAP=re.compile(r"(?<![\w’'])(([A-Z][\w’'-]*)(?:\s+(?:(?:of|the|de|la|&)\s+)?[A-Z][\w’'-]*){0,6})")
PREFIX=re.compile(r"^(?:(?:I|I'm|I've|My|Yes|No|That|This|Here|There|Well|Hey|Can|Could|Please|Would|"
                  r"Do|Should|Shall|Might|May|Just|Since|Sure|Of course|For|It|Ok|Okay|How|Could|All|Is|Let|That|With|Are|Any|What|Why|Try|About|Perhaps|"
                  r"Hello|Hi|Thanks|Great|In|At|Let|We|You|Go|Is|So|Then|And|But|Also|Name|"
                  r"Recommend|Reserve|Make|Give|Get|Nope|Thanks|Actually|Fine|Anything|Some|Looking|Book|Find|Maybe|Alright|Good|Sounds|Thank|Great|Welcome|Unfortunately|Regarding|Wonderful|Excellent|Sorry|Don|Located|First|Next|Lastly|Finally)\s+)+")
BAD=re.compile(r"^(?:i|me|one|a|an|or|and|the|it|that|this|we|you|there|somewhere|place|restaurant|places|"
               r"table|food|dinner|lunch|am|pm|a\.m|p\.m|o.clock|us|please|thanks|yes|no|ok|okay|fine|"
               r"first|second|third|sunday|monday|tuesday|wednesday|thursday|friday|saturday|"
               r"today|tomorrow|tonight|morning|evening|hello|hey|hi|nice|wow|great|sounds good|awesome)$",re.I)
CUISINE=re.compile(r"^(?:thai|greek|mexican|chinese|italian|european|international|american|vegan|vegetarian|seafood|"
                   r"indian|vietnamese|japanese|korean|french|british|german|mediterranean|spanish|"
                   r"asian|pizza|sushi|noodles|burgers?|barbecue|breakfast|fast|any)(?: (?:restaurant|food|cuisine|places?))?$",re.I)
INTRO=re.compile(r"\b(?:called|named|recommend|suggest|try|how about|what about|go with|name is|"
                 r"restaurant is|restaurant called|book (?:it )?at|reserve (?:it )?at|table at)\s+",re.I)
END=re.compile(r"[,;?!]|[.](?:\s|$)|\s+(?:and|or|in|is|are|as|can|for|has|on|at|serves?|"
               r"with|near|by|since|will|that|would|looks|offers?|please|which|because|located)\b",re.I)
SKIP=re.compile(r"^(?:any|this|that|a |an |the (?:first|second|last|other|one|same)|what|where|why|when|"
                r"if|can|could|some|my|me|it|restaurant|food|us|this|another|you|yes|no|there|do|how|"
                r"looking|please|ok|at|somewhere|one|anything|something|more|other|your|of)\b",re.I)
QUOTED=re.compile(r'["“]([^"”\r\n]{2,75})["”]')
STRICT_TIME=re.compile(r"(?:\d:\d\d|[ap]\.?m\b|noon|midnight|\bo.clock|morning|afternoon|evening|night)",re.I)


@dataclass(frozen=True)
class Edge:
    field:int
    turn:int
    a:int
    b:int
    witness:str
    coeff:int


@dataclass(frozen=True)
class Turn:
    user:bool
    flags:frozenset
    asked:int
    choice:int
    items:tuple


def observe(j,r,x,asked=0):
    raw=x.strip()
    flags={k for k,reg in [('food',NOUN),('booking',REQUEST),('other',OTHER),('switch',SHIFT),
           ('withdraw',DENY),('different',ALT),('negative',NO),('positive',YES),('reference',REF),
           ('closed',FINISHED),('ask',ASK)] if reg.search(raw)}
    if re.search(r'\b(?:thai|greek|mexican|chinese|italian|european|vegan|vegetarian|seafood|indian|vietnamese|japanese|korean|french|asian)\b',raw,re.I) and re.search(r'\b(?:serves?|places?|something|craving|somewhere)\b',raw,re.I):
        flags.add('food')
    if 'positive' not in flags and re.search(r'\b(?:sounds (?:good|great)|go ahead|please do|will work)\b',raw,re.I):
        flags.add('positive')
    user=r=='USER'
    question=0
    if 'ask' in flags:
        question=sum(i for i,g in [(1,TIME_REQ),(2,NAME_REQ),(4,CITY_REQ)] if g.search(raw))
    indexes={ORD[m[0].lower()] for m in CHOICE.finditer(raw)}
    pick=next(iter(indexes)) if len(indexes)==1 else -2 if indexes else 0
    items={}
    blocks=[]
    def put(i,a,b,kind):
        a,b=N.trim(x,a,b)
        s=x[a:b]
        if i!=0 and (not 1<len(s)<=75 or len(s.split())>7 or BAD.fullmatch(s)
                or (kind!='quote' and (CUISINE.fullmatch(s) or PREFIX.fullmatch(s+' ') or N.DATE.search(s)))
                or not any(t.isalpha() for t in s)):
            return
        if a>=b:
            return
        weight=WEIGHTS['witness'][kind]+(WEIGHTS['requested'] if user and asked&(1<<i) else 0)
        e=Edge(i,j,a,b,kind,weight)
        key=(i,a,b)
        if key not in items or items[key].coeff<weight:
            items[key]=e
    for m in N.TIME.finditer(x):
        if STRICT_TIME.search(m[0]) or (N.PREP.search(x[:m.start()]) and re.search(r'\bat\s*$',x[:m.start()],re.I)) or (
             user and asked&1 and not x[:m.start()].strip()):
            put(0,*m.span(),'clock')
            blocks.append(m.span())
    for m in QUOTED.finditer(x):
        put(1,*m.span(1),'quote')
        blocks.append(m.span(1))
    for m in CAP.finditer(x):
        a,b=N.trim(x,*m.span(1))
        z=PREFIX.match(x[a:b])
        if z:
            a+=z.end()
        if any(c<b and a<d for c,d in blocks) or a>=b:
            continue
        if CITY_BEFORE.search(x[:a]) or CITY_AFTER.search(x[b:]) or (user and asked==4):
            put(2,a,b,'city')
        elif NAME_BEFORE.search(x[:a]) or user and asked==2:
            put(1,a,b,'name')
        else:
            put(1,a,b,'capital')
    for m in PLAIN_AREA.finditer(x):
        if (CITY_BEFORE.search(x[:m.start()]) or CITY_AFTER.search(x[m.end():]) or
              re.search(r'\b(?:in|towards|prefer|the|on)\s+(?:the )?$',x[:m.start()],re.I) or user and asked&4):
            put(2,*m.span(),'area')
    for m in INTRO.finditer(x):
        a=m.end()
        boundary=END.search(x,a)
        b=boundary.start() if boundary else len(x)
        if not SKIP.search(x[a:b]) and not any(a<d and c<b for c,d in blocks):
            put(1,a,b,'marker')
    if user and asked in (2,4) and not ('booking' in flags or 'ask'in flags) and not SKIP.search(raw) and len(raw.split())<=4:
        put(1 if asked==2 else 2,0,len(x),'bare')
    result=[]
    for e in sorted(items.values(),key=lambda t:(-t.coeff,t.a,t.b)):
        if e.field not in (0,1,2):
            raise ValueError('field')
        if any(u.a<e.b and e.a<u.b for u in result):
            continue
        result.append(e)
    return Turn(user,frozenset(flags),question,pick,tuple(sorted(result,key=lambda e:e.a)[:12]))
