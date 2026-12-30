"""English surface witnesses. Only an exact caller-bound field may accept a bare answer."""
import re
from .policy import F,R
from dialogue_cell import state as S,spans as X
from context_transfer.model import params

DATE=re.compile(r"\b(?:today|tomorrow|(?:next )?(?:monday|tuesday|wednesday|thursday|friday|saturday|sunday)|\d{4}-\d{2}-\d{2}|(?:jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|jun(?:e)?|jul(?:y)?|aug(?:ust)?|sep(?:tember)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?)\s+(?:[1-9]|[12]\d|3[01])(?:st|nd|rd|th)?)\b",re.I)
TIME=re.compile(r"\b(?:noon|midnight|(?:0?[1-9]|1[0-2])(?::[0-5]\d)?\s*[ap]\.?m\.?|(?:00|1[3-9]|2[0-3]):[0-5]\d)\b",re.I)
QUOTED=re.compile(r'["“]([^"”\r\n]{1,80})["”]')
WHERE=re.compile(r"\b(?:location|venue|address)(?: is| will be)?\s+(.{1,80}?)(?=[,.!?;]|$)",re.I)
NAME=re.compile(r"\b(?:called|named|titled|name it|call it|title(?: is)?)\s+",re.I)
OUT=re.compile(r"\b(?:book|reserve|buy|purchase|hotel|restaurant|flight|ticket|pay|weather|search|send|email|delete|remove|cancel|stop|instead|rather|skip|nevermind|never mind|wait|not sure|don.t know|prefer not|no idea|later|unavailable|change|forget)\b",re.I)
NOUN=re.compile(r"[a-zA-Z][a-zA-Z .’'&-]{1,65}")
NO=re.compile(r"^(?:i|we|please|when|that|it|yes|no|ok|okay|this|not|now|what|how|why|you|hi|thanks|thank|tell|which|can|could|do|need|where|some|any|maybe|there|next|add|set|new|help|find|play|give|show)\b",re.I)
TRANSFER=re.compile(r"\b(?:calendar|event|alarm|wake me|schedule|meeting)\b",re.I)
ACTION=re.compile(r"\b(?:add|set|schedule|create|put|plan|make|wake me|remind|record|save)\b",re.I)


def validate(text):
    if type(text) is not str or not 0<len(text)<=16384 or not 1<=len(S.tokens(text))<=512:
        raise ValueError('one short English utterance')


def rule(text):
    c,p,n=S.cues(text)
    if OUT.search(text) or not ACTION.search(text) or ('device' in c and 'personal' in c):
        return -1
    return 1 if 'device' in c else 4 if 'personal' in c else -1


def stop(text):
    return S.cues(text)[1] in S.W['cancel']


def collision(text):
    return bool(OUT.search(text) or '?' in text or (ACTION.search(text) and TRANSFER.search(text)))


def witnesses(t,x,mask=0,local=False,direct=False):
    # One field index -> one candidate and its confidence source.
    # Multiple strong candidates are omitted. A weak candidate only affects question order.
    candidates={}
    out={}
    def add(i,pair,weight):
        if i not in R[t]:
            return
        a,b=X.trim(x,*pair)
        if not a<b or b-a>128:
            return
        prev=candidates.setdefault(i,{})
        prev[(a,b)]=weight
    streets=[m.span() for m in X.STREET.finditer(x)] if t==4 else []
    days=[m.span() for m in DATE.finditer(x)]
    titles=[m.span(1) for m in QUOTED.finditer(x)]
    clocks=[m.span() for m in TIME.finditer(x) if not any(a<=m.start()<b for a,b in streets+days+titles)]
    for i,items in enumerate((days,clocks,titles,streets)):
        for pair in items:
            if not any(a<=pair[0]<b for a,b in titles if pair!=(a,b)):
                add(i,pair,'literal')
    for m in WHERE.finditer(x):
        add(3,m.span(1),'marked')
    if not direct:
        raw=X.extract(t,x,mask,params(t,x))[0]
        for f,a,b in raw:
            if f not in F:
                continue
            i=F.index(f)
            if i in candidates:
                continue
            marked=(f=='title' and NAME.search(x[:a+1])) or (f=='location' and WHERE.search(x))
            add(i,(a,b),'marked' if marked else 'prior')
    if mask in (S.TITLE,S.LOCATION) and t==4 and not (streets or days or clocks or titles):
        a,b=X.trim(x,0,len(x))
        if (b>a and NOUN.fullmatch(x[a:b]) and not (NO.search(x[a:b]) or collision(x))
                and len(x[a:b].split())<=6):
            i=2 if mask==S.TITLE else 3
            if not any(v=='marked' for v in candidates.get(i,{}).values()):
                candidates[i]={(a,b):'bound' if local else 'marked'}
    for i,pairs in candidates.items():
        strong=[k for k,v in pairs.items() if v!='prior']
        if len(strong)==1 or not strong and len(pairs)==1:
            a,b=strong[0] if strong else next(iter(pairs))
            out[i]=(pairs[a,b],a,b)
    return out
