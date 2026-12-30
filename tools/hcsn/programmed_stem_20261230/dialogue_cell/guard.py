"""Optional guard. The assistant can ask for a slot but cannot grant a new task."""
from dataclasses import dataclass,replace,astuple
from pathlib import Path
import re,sys

ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT.parent))
from dialogue_cell import state as S
from dialogue_cell import spans as X
from context_transfer.model import params

MODES=('full','owner_only','value_only','guard')
NAME=re.compile(r"\b(?:name|label|title|call|mark|save|named|called|titled|labelled|labeled)"
                r"(?:\s+(?:it|this|that|as|is|the|to|be|should|of|event|appointment|alarm)){0,5}"
                r"\s+[a-z][a-z'-]+\b",re.I)
DATE=re.compile(r"\b(?:today|tomorrow|tonight|monday|tuesday|wednesday|thursday|friday|"
                r"saturday|sunday|\d{4}-\d{2}-\d{2})\b",re.I)
NUMERAL=re.compile(r"\b(?:one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve)"
                   r"\s+(?:a\.?m|p\.?m|o.clock)\b|\b(?:noon|midnight)\b",re.I)
NEW=re.compile(r"^(?:no|wait|forget|stop|never|who|what|where|how|why|can|could|please|"
               r"sorry|i|we|my|you|that|hello|hi|do|play|translate|tell|find|change|set|"
               r"buy|show|open|new|cancel|delete|never|it|ok|okay|good|maybe)\b",re.I)
BLOCK=re.compile(r"\b(?:never mind|cancel|stop|do not|don.t|not sure|forget it)\b",re.I)


def features(text,cues):
    _,words,n=cues
    if '?' in text or BLOCK.search(text):
        return 0,False
    evidence=S.DATE if DATE.search(text) else 0
    addresses=[m.span() for m in X.STREET.finditer(text)]
    if addresses:
        evidence|=S.LOCATION
    if NUMERAL.search(text):
        evidence|=S.TIME
    for hit in X.CLOCK.finditer(text):
        a,b=hit.span()
        if any(i<=a<j for i,j in addresses):
            continue
        if (hit['minutes'] or hit['suffix'] or X.PREP.search(text[:a]) or X.DAYPART.match(text,b)
                or X.BEFORE.search(text[:a]) or words.isdigit() and n==1):
            evidence|=S.TIME
    if NAME.search(text):
        evidence|=S.TITLE
    nominal=(2<=n<=6 and not NEW.match(words) and not re.search(r"[!?]",text)
             and any(ch.isalpha() for ch in text))
    return evidence,nominal


@dataclass(frozen=True)
class State:
    task:S.Memory=S.Memory()
    conflict:bool=False


def prompt(state,text,mode):
    old=state.task
    new=S.system(old,text)
    if mode in ('owner_only','guard'):
        if state.conflict:
            return state
        # Only a live user-established goal can be clarified.
        if new.focus>=0 and (old.focus<0 or old.remaining<=0):
            return State(S.Memory(seen=old.seen,last=old.last))
        if old.focus>=0 and new.focus>=0 and old.focus!=new.focus:
            return State(S.Memory(seen=old.seen,last=old.last),True)
    return State(new)


def update(state,text,mode,signal):
    mem=state.task
    d=S.transition(mem,text,'full',signal)
    if mode=='full' or d.phase=='cancel':
        return State(d.memory),d
    old,c,phrase,n,direct,competing,focal,seed,confidence,_=signal
    veto=state.conflict and not direct and not competing and focal<0
    if d.phase=='fill' and mode in ('value_only','guard'):
        evidence,nominal=features(text,(c,phrase,n))
        allowed=mem.asked or (S.TIME|S.TITLE if d.index==1 else S.TIME|S.TITLE|S.LOCATION|S.DATE)
        eligible=(evidence&allowed) or (nominal and mem.asked&(S.TITLE|S.LOCATION))
        veto=veto or not eligible
    if veto:
        fresh=S.Memory(seen=1,last=mem.last)
        if focal>=0 and 'writing' in c and not state.conflict:
            d=S.transition(fresh,text,'full',signal)
        else:
            d=S.Decision(-1,'reject',fresh)
    nxt=d.memory
    if mode in ('owner_only','guard') and d.phase!='fill' and nxt.focus>=0:
        if focal<0 or competing or ('outside' in c and not 'device' in c):
            nxt=replace(nxt,focus=-1,confidence=0,remaining=0,asked=0)
    return State(nxt),d


class Guarded:
    def __init__(self,mode='guard'):
        if mode not in MODES:
            raise ValueError('mode')
        self.mode=mode
        self.state=State()

    def feed(self,speaker,text):
        if type(text) is not str or len(text)>16384 or len(S.tokens(text))>512:
            raise ValueError('expected bounded text')
        if speaker=='SYSTEM':
            self.state=prompt(self.state,text,self.mode)
            return None
        if speaker!='USER':
            raise ValueError('speaker')
        self.state,d=update(self.state,text,self.mode,S.observe(text))
        result=((),'abstain',None)
        if d.index>=0:
            result=params(d.index,text)
            if d.phase=='fill':
                result=X.extract(d.index,text,d.asked,result)
        return dict(index=d.index,phase=d.phase,asked=d.asked,state=astuple(self.state),
                    spans=result[0],prior_parser_status=result[1],minute=result[2],
                    authority='DENY_ALL',executed=False)
