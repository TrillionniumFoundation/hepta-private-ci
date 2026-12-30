"""Select one proposed rectangle from only a current observation and utterance."""
import sys,re,json
from collections import Counter
from dataclasses import dataclass
from fetch import HERE,check
from mask import words
from decode import center,size
sys.path.insert(0,str(HERE.parent))
from hia_theta import _native_lerp

W=json.loads((HERE/"WEIGHTS.json").read_bytes())
WORDS=lambda x:frozenset(W[x].split())
VERB,SKIP,OBJECT,NOISE,NEG,STOP=(WORDS(s) for s in ("verbs","skip","objects","noise","negative","stop"))
BIND={t:group[0] for group in W["bindings"] for t in group}
TARGET={0,1,2,3,5,10,12,13,15,16,18}
TYPE={4,11,14,17}
ROLE={6}
ARMS=("main","integer","high","no_type","no_target","no_role","direct_exact","direct_span","direct_object","soft","first","stop")


def tokens(s):
    return words(s.replace("+"," plus ").replace("⋮"," overflow "))


def span(q,t):
    return bool(t) and any(q[j:j+len(t)]==t for j in range(len(q)-len(t)+1))


def query(s):
    q=tokens(s)
    j=next((i for i,x in enumerate(q[:5]) if x in VERB),-1)
    # Exclude a different initial action, including a two-step request.
    k=next((i for i,x in enumerate(q[:5]) if x in SKIP),-1)
    block=bool(STOP.intersection(q)) or (k>=0 and (j<0 or k<j))
    v=q[j+1:] if j>=0 else q
    if len(v)>=2 and v[0]=="on" and v[1]=="the":
        v=v[2:]
    elif v and v[0] in ("on","the","a"):
        v=v[1:]
    obj=tuple(t for t in v if t not in OBJECT and t not in NOISE)
    quoted={tokens(t) for t in re.findall(r'["“‘\x27]([^”"’\x27]{1,80})[”"’\x27]',s)}
    return q,j,block,v,obj,quoted


def extract(s,frame,items):
    q,idx,block,v,obj,quoted=query(s)
    explicit=idx>=0
    veto=bool(NEG.intersection(q))
    width,height=frame[2]-frame[0],frame[3]-frame[1]
    raw=[]
    counts=Counter()
    for box in items:
        names=[t for name in box.names+box.hints if (t:=tokens(name))]
        counts.update(set(names))
        raw.append(names)
    out=[]
    for box,names in zip(items,raw,strict=True):
        x,y=center(box.rect)
        left=4*(x-frame[0])<width
        right=4*(x-frame[0])>=3*width
        top=4*(y-frame[1])<height
        bottom=4*(y-frame[1])>=3*height
        side={"left":left,"right":right,"top":top,"upper":top,"bottom":bottom,"lower":bottom}
        matches=[value for name,value in side.items() if name in v]
        position=len(matches)>=1 and all(matches)
        contrary=bool(matches) and not all(matches)
        typ=box.role
        compatible=(typ=="field" and bool({"field","box"}&set(v))) or (
                    typ in ("button","image") and bool({"icon","button"}&set(v))) or (
                    typ=="toggle" and bool({"switch","check","uncheck","checkbox"}&set(q))) or (
                    typ=="tab" and "tab" in v)
        compact=12*size(box.rect)<=size(frame)
        # Highest title evidence, never the sum across repeated aliases.
        best=(-1,-1,-1,-1,-1,-1,-1,-1,-1)
        exact_rule=object_rule=span_rule=0
        for t in names+[()]:
            substantive=tuple(k for k in t if k not in OBJECT and k not in NOISE)
            literal=bool(t and (t==v or t==obj or t in quoted))
            overlap=bool(substantive and span(v,t))
            equal=bool(obj and obj==substantive)
            alias=bool(obj and tuple(BIND.get(x,x) for x in obj)==tuple(BIND.get(x,x) for x in substantive))
            part=bool(obj and len(obj)>=2 and span(t,obj))
            bound=literal or equal or overlap or alias
            unique=counts[t]==1
            named=bool(names and bound)
            key=(int(literal),int(equal),int(overlap),int(alias),int(part),
                 int(quoted and t in quoted) if quoted else 0,int(unique),int(len(substantive)>=2),int(named))
            if key>best:
                best=key
            if explicit and not block and not veto:
                exact_rule=max(exact_rule,int(literal))
                object_rule=max(object_rule,int(literal or equal or alias))
                span_rule=max(span_rule,len(t) if overlap else 0)
        literal,equal,overlap,alias,part,quote,unique,multi,named=best
        bound=bool(literal or equal or overlap or alias)
        whole=bool(literal or equal or alias)
        fs=tuple(map(int,(bound,equal,overlap,multi,explicit,alias and not equal,compatible,
                      compact,position,contrary,bound and not unique,not explicit,
                      box.selected,named,veto,part,quote,block,whole)))
        out.append((fs,exact_rule,span_rule,object_rule))
    return out


def choose(a,t,m):
    if not a or max(a)<t:
        return -1
    i=a.index(max(a))
    return -1 if any(a[i]-b<m for j,b in enumerate(a) if j!=i) else i


class Model:
    def __init__(self):
        self.op=_native_lerp()
        self.calls=0

    def score(self,f,native):
        check(len(f)==len(W["features"]),"shape")
        raw=tuple(w*x for w,x in zip(W["weights"],f,strict=True))
        if native:
            h=[]
            for w,x in zip(W["weights"],f,strict=True):
                check(0<abs(w)<=4096 and x in (0,1),"weights")
                h.append(self.op(0,abs(w)<<12,x<<12)*(1 if w>0 else -1))
                self.calls+=1
            check(tuple(h)==raw,"exact integer reproduction")
            return sum(h),raw
        return sum(raw),raw

    def predict(self,goal,cmd,frame,items):
        choices={k:[] for k in ARMS}
        for (f,a,b,c),(g,*_) in zip(extract(cmd,frame,items),extract(goal,frame,items),strict=True):
            z,raw=self.score(f,True)
            high,_=self.score(g,False)
            def cut(indices):
                return sum(y for j,y in enumerate(raw) if j not in indices)
            for k,v in zip(ARMS,(z,sum(raw),high,cut(TYPE),cut(TARGET),cut(ROLE),
                                 a,b,c,z,1,0),strict=True):
                choices[k].append(v)
        ans={k:choose(s,W["threshold"],W["margin"]) for k,s in choices.items()}
        for k in ("direct_exact","direct_object","direct_span"):
            ans[k]=choose(choices[k],1,1)
        ans["first"]=choose(choices["first"],1,0)
        ans["soft"]=choose(choices["soft"],20,2)
        check(ans["main"]==ans["integer"],"same function")
        return tuple(ans[k] for k in ARMS)
