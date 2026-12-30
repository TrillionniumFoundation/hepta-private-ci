"""Proposal-only. No action arrays, step instructions or trajectory lengths reach step()."""
from clock import DIR
from selector import tokens,span,choose,Model,query
from decode import size
from fetch import check
import json,re
from collections import Counter
P=json.loads((DIR/"WRITE.json").read_bytes())
WORDS={k:set(v.split()) for k,v in P.items() if type(v)==str}
ONE=1<<24


def entries(goal,frame,items,old,tap):
    q=tokens(goal)
    qs=set(q)
    quoted=query(goal)[-1]
    names=[[a for s in it.names+it.hints if 1<=len(a:=tokens(s))<=7] for it in items]
    count=Counter(t for z in names for t in set(z))
    negative=bool(qs&WORDS["negative"]) or bool(re.search(r"n['’]t\b",goal.lower()))
    for b,n in zip(items,names,strict=True):
        for t in sorted(set(n)):
            s=set(t)
            if count[t]!=1 or not s-WORDS["generic"] or s&WORDS["danger"]:
                continue
            idx=[j for j in range(len(q)-len(t)+1) if q[j:j+len(t)]==t]
            direct=any((j>0 and q[j-1] in WORDS["action"]) or
                       (j>=2 and q[j-2] in WORDS["action"] and q[j-1] in ("on","the")) for j in idx)
            app=any(q[j+len(t):j+len(t)+1] in (("app",),("application",)) for j in idx)
            app=app or any(j>0 and q[j-1] in ("in","using","via") for j in idx)
            create=bool(qs&WORDS["create"] and s&WORDS["create_names"]) and len(t)<=4
            search=bool(qs&WORDS["search"] and s&WORDS["search_names"]) and len(t)<=3
            settings=bool(qs&WORDS["settings"] and s&WORDS["settings"]) and len(t)<=3
            role=b.role in P["roles"]
            first=(b.rect,t) not in old and bool(old)
            again=(b.rect,t) in old
            f=tuple(map(int,(t in quoted,direct,bool(idx),len(s-WORDS["generic"])>=2,
                create,search,settings,role,12*size(b.rect)<=size(frame),t not in [tokens(z) for z in b.names],
                b.selected,app,first,again,negative,b.role=="field",tap==t)))
            # Direct control uses unique longest contiguous non-application text.
            clear=bool(idx) and not app and not negative and not b.selected
            yield b.rect,t,f,(len(t) if clear else 0),(direct or t in quoted) and clear


def decide(rows,threshold,margin):
    if not rows:
        return -1,()
    score=[s for s,j,t in rows]
    i=choose(score,threshold,margin)
    return rows[i][1:] if i>=0 else (-1,())


def group(items,candidates):
    out={}
    for score,j,t in candidates:
        out[j]=max((score,t),out.get(j,(-1000,())))
    return [(n,j,t) for j,(n,t) in sorted(out.items())]


class Planner:
    def __init__(self,goal):
        self.goal=goal
        self.old=set()
        self.tap=()
        self.trace=0
        self.model=Model()
        self.calls=0

    def step(self,frame,items):
        old=self.old
        self.old=set()
        pos={b.rect:j for j,b in enumerate(items)}
        lists=[[],[],[],[]]
        for box,t,f,length,cmd in entries(self.goal,frame,items,old,self.tap if self.trace>=ONE//4 else ()):
            self.old.add((box,t))
            check(len(P["feature"])==len(f),"axis")
            vals=[]
            for w,x in zip(P["weight"],f,strict=True):
                v=self.model.op(0,abs(w)<<12,x<<12)*(1 if w>0 else -1)
                check(v==w*x,"linear score")
                self.calls+=1
                vals.append(v)
            static=sum(y for k,y in enumerate(vals) if k not in (12,13,16))
            for bank,n in zip(lists,(sum(vals),static,length,int(cmd)),strict=True):
                bank.append((n,pos[box],t))
        a,b,c,d=[group(items,bank) for bank in lists]
        result=[]
        for bank in (a,b):
            j,t=decide(bank,P["threshold"],P["margin"])
            # The receiver is unchanged. It never gets the proposed index or title from the answers.
            target=-1
            if t:
                request="Tap "+" ".join(t)
                target=self.model.predict("",request,frame,items)[0]
            result.extend([target,j])
        long_id=decide(c,1,1)[0]
        anchor=decide(d,1,1)[0]
        # A leaky trace of the last proposed title. Only the model's own emission enters it.
        j,t=decide(a,P["threshold"],P["margin"])
        oldval=self.trace if (not t or self.tap==t) else 0
        drive=ONE if t else 0
        self.trace=self.model.op(oldval,drive,ONE//2)
        check(0<=self.trace<=ONE and abs(2*self.trace-(oldval+drive))<=1,"trace")
        self.calls+=1
        if t:
            self.tap=t
        return tuple(result+[long_id,anchor])
