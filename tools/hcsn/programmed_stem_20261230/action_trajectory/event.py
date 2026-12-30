"""Causal, closed-vocabulary screen events. No action strings, step numbers, labels or device APIs."""
import json,re,sys
from pathlib import Path
from collections import Counter
from dataclasses import dataclass
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"action_history"))
from partition import pack,digest,check,field
from reader import tokens,observe
sys.path.insert(0,str(HERE.parent))
from hia_theta import _native_lerp

W=json.loads((HERE/"WEIGHTS.json").read_bytes())
ZH=json.loads((HERE/"LANGUAGE.json").read_bytes())
EN={v:k for k,v in ZH.items()}
check(len(EN)==len(ZH),"ambiguous conversion")
Q=W["scale"]
ALPHAS=W["alphas"]
RISK,NAV,VERB,CUT,REJECT,FILL=[frozenset(W[x].split()) for x in
    ("risk","navigation","direct_verbs","boundaries","reject_names","fill")]
RISK=RISK|set("pin login banking payment password pin secret passcode bank location address phone security verify credential social personal emergency contacts credentials security password sms".split())
VISIBLE=NAV|set("clock edit time timers alarms show view my all the more notifications news general user information data new recent language".split())
SENSITIVE=re.compile(r"@|https?://|www[.]|\d[\d ()+.-]{5,}\d",re.I)
MODES=("en","mixed","concept","unmapped")
ARMS=("hia","integer","static","open_only","tap_only","broad","literal","stop")


def key(t):
    return digest(pack(t)) if t else ""


def named(words):
    names=set()
    for i,w in enumerate(words):
        if w not in ("app","application") or i==0:continue
        j=i
        while j>0 and words[j-1] not in CUT and i-j<5:j-=1
        t=words[j:i]
        if not t or set(t)&REJECT or sum(len(a) for a in t)>48:continue
        names.add(t)
    return next(iter(names)) if len(names)==1 else ()


@dataclass(frozen=True,slots=True)
class Goal:
    app:str
    width:int
    wordset:frozenset
    seq:tuple
    risk:bool
    launch:bool


def goal(words,blocked):
    name=named(words)
    s=frozenset(words)
    return Goal(key(name),len(name),s,tuple(words),blocked or bool(RISK&s),
                bool(s&{"launch","open","access","start","visit","navigate"}))


def languages(text):
    original=tokens(text)
    denied=bool(SENSITIVE.search(text) or set(original)&RISK or re.search("n['’]t",text,re.I))
    if denied:return {k:goal((),True) for k in MODES},(0,0,0,0,0)
    mixed=tuple(ZH.get(t,t) for t in original)
    # A scope-limited source translation. Preserve app-name entity, discard all nonlexical detail.
    # The English entity parser belongs to this translation baseline, not to the receiving reader.
    name=named(original)
    fragment=(("在",*name,"应用","内") if name else ())
    concept=fragment+tuple(ZH[t] for t in original if t in ZH and t not in ("app","application") and t not in name)
    invert=lambda items:tuple(EN.get(t,t) for t in items)
    n=sum(t in EN for t in mixed)
    modes={"en":goal(original,False),"mixed":goal(invert(mixed),False),
           "concept":goal(invert(concept),False),"unmapped":goal(mixed,False)}
    return modes,(len(original),n,int(n>0),int(n>0 and n==len(original)),int(bool(name)))


@dataclass(frozen=True,slots=True)
class Screen:
    home:bool
    current:str
    visible:frozenset
    items:tuple
    has_clock:bool


def screen(row):
    active=tokens(field(row,"active_application"))
    home=active in (("home",),("home","screen"),("launcher",),("pixel","launcher"))
    controls=observe(row)
    visible=set()
    items=[]
    for n in controls.nodes:
        if not n.hit:continue
        distinct=set()
        for label in n.titles:
            if SENSITIVE.search(label):continue
            t=tokens(label)
            if not 1<=len(t)<=5 or set(t)&RISK:continue
            visible.add(key(t))
            if set(t)<=VISIBLE and set(t)&NAV:distinct.add(t)
        for t in sorted(distinct):items.append((t,n.box,n.role))
    clock={key((x,)) for x in ("clock","stopwatch","timer")}
    return Screen(home,key(active),frozenset(visible),tuple(items),clock<=visible)


class Arithmetic:
    def __init__(self):
        self.native=_native_lerp()
        self.scores={}
        self.calls=0
        self.transitions=0
        self.products=0

    def vote(self,which,features,live):
        mask=tuple(map(int,features))
        weights=W[which]
        check(len(weights)==len(mask),"width")
        raw=sum(w*v for w,v in zip(weights,mask))
        if not live:return raw
        self.calls+=1
        k=which,mask
        if k not in self.scores:
            value=0
            for v,w in zip(mask,weights):
                check(v in (0,1) and abs(w)<=4096,"Q24 domain")
                z=self.native(0,abs(w)<<12,v<<12)
                value+=int(z)*(1 if w>0 else -1)
                self.products+=1
            self.scores[k]=value
        check(self.scores[k]==raw,"vote mismatch")
        return self.scores[k]

    def update(self,before,fired,live):
        result=[]
        for prev,a in zip(before,ALPHAS):
            impulse=Q*int(fired)
            ref=(prev*(Q-a)+impulse*a)//Q
            if live:
                self.transitions+=1
                x=int(self.native(prev,impulse,a))
                check(x==ref,"event mismatch")
            else:x=ref
            result.append(x)
        return tuple(result)


class State:
    def __init__(self):
        self.last=set()
        self.channels={}
        self.has_frame=False

    def recent(self,k):
        fast,slow=self.channels.get(k,(0,0))
        return fast>=W["recent_fast"] or slow>=W["recent_slow"]

    def after_launch(self):
        fast,slow=self.channels.get("launch",(0,0))
        return fast>=W["previous_fast"] and slow>=W["previous_slow"]

    def advance(self,app,titles,pulse,live):
        new={}
        for k in sorted(set(self.channels)|({pulse} if pulse else set())):
            out=app.update(self.channels.get(k,(0,0)),k==pulse,live)
            if max(out):new[k]=out
        self.channels=new
        self.last=titles
        self.has_frame=True


def offered(words,t):
    any_match=False
    explicit=False
    for j in range(1+len(words)-len(t)):
        if words[j:j+len(t)]!=t:continue
        any_match=True
        p=j-1
        while p>=0 and words[p] in FILL:p-=1
        explicit|=p>=0 and words[p] in VERB
    return any_match,explicit


def rank(d):
    xs=sorted(((v,k) for k,v in d.items()),reverse=True)
    if not xs or xs[0][0]<W["tap_threshold"]:return None
    if len(xs)>1 and xs[0][0]-xs[1][0]<W["margin"]:return None
    return ("click",xs[0][1])


def decide(model,request,frame,state,live):
    # No reference action, episode number, previous action labels, or future state.
    if request.risk:return dict.fromkeys(ARMS)
    name=request.app
    current=bool(name and frame.current==name)
    usable=bool(frame.current and name)
    launch=("open_app",name) if usable and not current else None
    launch_bits=(bool(name),0<request.width<=3,frame.home,request.launch,bool(name and not current),
                 name in frame.visible,usable,request.risk,state.recent("launch"),not usable)
    opening=launch if model.vote("launch",launch_bits,live)>=W["launch_threshold"] else None
    static_launch=launch if model.vote("launch",launch_bits[:8]+(0,)+launch_bits[9:],False)>=W["launch_threshold"] else None
    titles={key(t) for t,_,_ in frame.items}
    counts=Counter(t for t,_,_ in frame.items)
    selected={}
    frozen={}
    direct=set()
    signatures={}
    for t,box,role in frame.items:
        tag=key(t)
        hit,explicit=offered(request.seq,t)
        is_nav=bool(set(t)&NAV)
        clock=frame.has_clock and t in (("timer",),("stopwatch",)) and hit and bool(request.wordset&{"open","set","start","create","run"})
        recent=state.recent(tag)
        features=(hit,hit and len(t)>1,explicit,is_nav and hit,current,state.after_launch(),
                  state.has_frame and tag not in state.last,clock,counts[t]!=1,recent,
                  role=="field",request.risk,frame.home)
        val=model.vote("tap",features,live)
        base=model.vote("tap",features[:5]+(0,0)+features[7:9]+(0,)+features[10:],False)
        if val>selected.get(box,-1000):selected[box]=val;signatures[box]=tag
        frozen[box]=max(base,frozen.get(box,-1000))
        if hit and explicit and counts[t]==1:direct.add(box)
    tap=rank(selected)
    proposal=opening or tap
    pulse="launch" if opening else signatures[tap[1]] if tap else None
    state.advance(model,titles,pulse,live)
    literal=("click",next(iter(direct))) if len(direct)==1 else None
    return dict(hia=proposal,integer=proposal,static=static_launch or rank(frozen),
                open_only=static_launch,tap_only=rank(frozen),broad=launch or literal,
                literal=literal,stop=None)
