"""Signed word readout and a causal HIA trace of control presses."""
import json
import re
import sys
from partition import HERE, check
from reader import tokens,within
sys.path.insert(0,str(HERE.parent))
from hia_theta import _native_lerp

W=json.loads((HERE/"WEIGHTS.json").read_bytes())
Q=W["scale"]
HALF=W["clock"]
assert HALF*2==Q==1<<24
VERBS=set(W["verbs"].split())
FILL=set(W["fill"].split())
IGNORE=set(W["stop"].split())|FILL|VERBS
GENERIC=set(W["generic"].split())
CONTRAST=[s.split() for s in W["opposites"]]
QUOTE=re.compile(r'''["“'‘]([^"”'’]{1,90})["”'’]''')
ARMS=("clock","direct_same","static_strict","static_rank","dictionary","new_only",
      "repeat_only","relaxed","no_trace","adjacent_only","stop")


def bits(query,quoted,title,role):
    current=tokens(title)
    if not current:
        return (0,)*5+(0,0)
    width=len(current)
    matches=[i for i in range(len(query)-width+1) if query[i:i+width]==current]
    requested=False
    for i in matches:
        j=i-1
        while j>=0 and query[j] in FILL:
            j-=1
        requested|=j>=0 and query[j] in VERBS
    specific=bool(set(current)-IGNORE-GENERIC)
    clash=any((a in query and b not in query and b in current and a not in current) or
              (b in query and a not in query and a in current and b not in current) for a,b in CONTRAST)
    core=(current in quoted,bool(matches),bool(matches) and width>=2,specific,requested,
          clash,role=="field")
    return tuple(map(int,core))


def base_score(f):
    return sum(v*w for v,w in zip(f,W["weights"]))


def winner(scores,threshold,margin):
    order=sorted(range(len(scores)),key=lambda i:-scores[i])
    if not order or scores[order[0]]<threshold:
        return -1
    if len(order)>1 and scores[order[0]]-scores[order[1]]<margin:
        return -1
    return order[0]


def only(indices):
    return next(iter(indices)) if len(indices)==1 else -1


class Clock:
    def __init__(self):
        self.lerp=_native_lerp()
        self.updates=self.products=0
        self.reset()

    def reset(self):
        self.state={}
        self.recent=set()
        self.visible=set()
        self.last="none"

    def signature(self):
        return (self.last,sorted(self.recent),sorted(self.visible),sorted(self.state.items()))

    def feedback(self,x,kind,point):
        # Applied only after a sealed decision for the current frame.
        self.last=kind
        self.visible={tokens(s) for node in x.nodes if node.hit for s in node.titles if tokens(s)}
        self.recent=set()
        if kind=="click":
            self.recent={tokens(s) for node in x.nodes if node.hit and within(node.box,point)
                         for s in node.titles if tokens(s)}
        updated={}
        for key in sorted(set(self.state)|self.recent):
            old=self.state.get(key,0)
            impulse=Q*int(key in self.recent)
            y=self.lerp(old,impulse,HALF)
            check(y==(old+impulse)//2,"clock interpolation")
            self.updates+=1
            if y:
                updated[key]=y
        self.state=updated

    def neural(self,f):
        total=0
        for v,w in zip(f,W["weights"]):
            check(v in (0,1) and 0<abs(w)<=4096,"HIA range")
            z=self.lerp(0,abs(w)<<12,v<<12)
            total+=z if w>0 else -z
        self.products+=len(f)
        return total

    def decide(self,x,adjacent):
        q=tokens(x.request)
        quoted={tokens(m) for m in QUOTE.findall(x.request)}
        many=any(v.isdigit() for v in q) or bool(set(q)&{"times","twice","again","repeat","increase"})
        eligible=adjacent and self.last in ("click","open_app","navigate_back","back")
        values={arm:[-10000]*len(x.nodes) for arm in ARMS}
        direct=set()
        novel=set()
        repeated=set()
        for i,n in enumerate(x.nodes):
            if not n.hit:
                continue
            for title in n.titles:
                key=tokens(title)
                if not key:
                    continue
                a,b,c,d,e,clash,edit=bits(q,quoted,title,n.role)
                fresh=int(eligible and key not in self.visible)
                pressed=int(key in self.recent)
                repeat=int(many and self.state.get(key,0)>=3*Q//4 and pressed)
                recent=int(self.state.get(key,0)>=Q//4)
                f=(a,b,c,d,e,fresh,int(eligible),pressed,repeat,recent,clash,edit)
                live=self.neural(f)
                raw=base_score(f)
                check(live==raw,"signed HIA")
                static=base_score((*f[:5],0,0,0,0,0,*f[10:]))
                exact=bool(a or (b and c and d and e))
                strong=bool(a or (b and d and e and (c or sum(map(len,key))>=7)))
                if exact and not clash:
                    direct.add(i)
                    if fresh and not pressed:
                        novel.add(i)
                if repeat:
                    repeated.add(i)
                def offer(arm,value):
                    values[arm][i]=max(values[arm][i],value)
                if strong:
                    offer("static_strict",static)
                    if adjacent:
                        offer("adjacent_only",static)
                    if eligible and fresh:
                        offer("no_trace",static+4)
                if eligible and fresh and strong or repeat:
                    offer("clock",live)
                    offer("direct_same",raw)
                if b or a:
                    offer("static_rank",static)
                    if adjacent:
                        offer("relaxed",raw)
        out={}
        for key in ARMS:
            threshold=W["threshold"]
            if key in ("static_rank","static_strict","adjacent_only"):
                threshold=W["static"]
            if key=="relaxed":
                threshold=W["relaxed"]
            out[key]=winner(values[key],threshold,W["margin"])
        out.update(dictionary=only(direct),new_only=only(novel),repeat_only=only(repeated))
        check(out["clock"]==out["direct_same"],"direct identity")
        return out
