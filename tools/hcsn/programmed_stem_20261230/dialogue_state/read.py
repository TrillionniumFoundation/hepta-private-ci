"""Only local transcript offsets and the established bilingual context grammar."""
import re
from . import normalize as N
from dialogue_ask import read as A
from dialogue_cell import spans as X,state as S
from context_transfer.model import params

CAL=re.compile(r"\b(?:personal calendar|calendar|agenda|schedule|appointment|meeting|reminder|event)\b",re.I)
OPEN=re.compile(r"\b(?:add|put|create|make|set|record|enter|note|mark|schedule|save|remind|include|write|log|plan|book)\b",re.I)
FOCUS=re.compile(r"\b(?:calendar|remind me|my schedule|my agenda)\b",re.I)
OUT=re.compile(r"\b(?:reserve|book|buy|order|rent|play|find|search|cancel|delete|remove|send|pay|show me|what is|weather|alarm|taxi|how much)\b",re.I)
DECLINE=re.compile(r"\b(?:never ?mind|forget (?:it|that)|cancel (?:it|that|this)|don.t (?:add|put|list|schedule)|do not (?:add|put|schedule|list))\b",re.I)
ACCEPT=re.compile(r"^\s*(?:yes|yeah|yep|sure|certainly|please do|okay|ok|sounds good|that(?:'s| is) (?:fine|right|correct)|all right|go ahead)\b",re.I)
REFER=re.compile(r"\b(?:it|that|this|the (?:appointment|event|reservation|visit|show|trip|flight)|same (?:day|time|place))\b",re.I)
RESET=re.compile(r"\b(?:another|a different|a new|one more|new appointment|new event)\b",re.I)
QUESTION_MARK=re.compile(r"(?:\?|\b(?:when|which|tell me|what|where|specify|need|provide|give me)\b)",re.I)
GENERIC=re.compile(r"^(?:(?:a|an|the|my|this|that) )?(?:calendar|schedule|appointment|event|meeting|reminder|it|myself|day|time|planner|anything|something|yes|no|here|there)$",re.I)
INTRO=re.compile(r"\b(?:named|called|titled|title (?:is|should be)|call (?:it|the event)|name it|label it|put it (?:down )?as|title it)\s+",re.I)
VENUED=re.compile(r"\b(?:location|venue|address|place)(?: is| will be| should be| would be| of the event is)?\s+",re.I)
CUT=re.compile(r"\s+(?:at|by|around|on|in|from|starting|starts|beginning|and|for|located|which|to be held)\b|[,;?!]|\.(?:\s|$)",re.I)
FRAGMENT=re.compile(r"^(?:yes|yeah|ok(?:ay)?|sure|please)[,\s]+",re.I)
FILLER=re.compile(r"^(?:I |my |we |please |add |set |how |when |it |yes |just |will |can |there |what |is |could |would |do |no |thanks|that |this |you |need |the (?:time|date|location|name|event|title) )",re.I)
STREET=re.compile(r"(?<!\w)\d{1,6}\s+(?!(?:[ap]\.?m|o.clock|in|at|on|of|and)\b)(?:[\w.'-]+\s+){0,5}(?:street|st|road|rd|drive|dr|lane|ln|court|ct|boulevard|blvd|avenue|ave|way|parkway|circle|place|terrace)\.?(?!\w)",re.I)
NUMBERED=re.compile(r"\b\d{2,6}\s+(?!(?:[AP]\.?M|AM|PM|[aApP][mM]|Street|Road)\b)(?:[A-Z][\w.'-]*(?: [A-Z][\w.'-]*){0,4})")
ADDRESS=re.compile(r"^\d{1,6}\s+\S+")
MISSING=re.compile(r"\b(?:no (?:particular |specific )?(?:location|place|address|preference)|"
                   r"don.t (?:care|mind|know|have (?:an? )?(?:address|location|place))|anywhere|"
                   r"doesn.t matter|leave (?:it|that|the location) (?:out|blank)|no need for (?:a )?location)\b",re.I)


def question(x):
    if not QUESTION_MARK.search(x):
        return 0
    c=S.cues(x)[0]
    bits=sum(b for n,b in [('date',1),('time',2),('title',4),('location',8)] if n in c)
    if re.search(r'\bwhen\b',x,re.I):
        bits|=3
    if re.search(r'\b(?:called|title|name|subject|what (?:is|will|should) (?:the |this )?event)\b',x,re.I):
        bits|=4
    return bits


def opener(x):
    return bool(CAL.search(x) and OPEN.search(x) and (FOCUS.search(x) or not OUT.search(x)))


def clip(x,a,b):
    while a<b and x[a] in " \"'“”‘’.,:-":
        a+=1
    while a<b and x[b-1] in " \"'“”‘’.,:?!-":
        b-=1
    return a,b


def parts(x,asked,allow_loose):
    # A feature maps to its source span. Do not guess an unobserved date or address.
    hits=[]
    def put(i,a,b,kind):
        a,b=clip(x,a,b)
        if (i in (2,3) and (not X.allowed(x,a,b) or GENERIC.match(x[a:b]) or
                            MISSING.search(x[a:b]) or FILLER.search(x[a:b]))):
            return
        if a<b:
            hits.append((i,a,b,kind))
    quotes=[m.span(1) for m in A.QUOTED.finditer(x)]
    days=[m.span() for m in N.DATE.finditer(x) if not any(a<=m.start()<b for a,b in quotes)]
    streets=[m.span() for m in STREET.finditer(x)]
    fallback=[m.span() for m in NUMBERED.finditer(x) if not any(c<=m.start()<d for c,d in quotes+days+streets)]
    block=quotes+days+streets
    for a,b in quotes:
        put(2,a,b,'quoted')
    for a,b in streets:
        put(3,a,b,'street')
    for a,b in fallback:
        put(3,a,b,'address')
    for a,b in days:
        put(0,a,b,'date')
    for m in N.TIME.finditer(x):
        a,b=m.span()
        if any(c<=a<d for c,d in block):
            continue
        clock=N.time(x[a:b])
        bare=N.PREP.search(x[:a]) or (asked&2 and not x[:a].strip())
        if not clock and not (':' in x[a:b] or bare):
            continue
        put(1,a,b,'clock' if clock else 'bare_time')
        block.append((a,b))
    def piece(i,a,kind):
        m=CUT.search(x,a)
        b=m.start() if m else len(x)
        for u,v in block:
            if u<=a<v:
                return
            if a<u<b:
                b=u
        put(i,a,b,kind)
    for m in INTRO.finditer(x):
        piece(2,m.end(),'named')
    for m in VENUED.finditer(x):
        piece(3,m.end(),'located')
    if allow_loose:
        for f,a,b in X.extract(4,x,asked,params(4,x))[0]:
            if f not in ('title','location'):
                continue
            if f=='location' and not asked&8 and not ADDRESS.search(x[a:b]):
                continue
            if any(c<=a<d for c,d in block):
                continue
            put(2 if f=='title' else 3,a,b,'weak_title' if f=='title' else 'weak_place')
        start=FRAGMENT.match(x)
        if asked&4 and not asked&8:
            piece(2,start.end() if start else 0,'question_title')
        if asked&8 and not asked&4:
            piece(3,start.end() if start else 0,'question_place')
    return tuple(hits)
