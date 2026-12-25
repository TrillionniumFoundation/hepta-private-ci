"""Finite improver programs, parent exchange, two separate future cohorts."""
import ctypes
from fractions import Fraction as F
from itertools import product
import json
from pathlib import Path
import sys

from coupled import GRID, STEPS, score, versions
from coupled_inputs import BASE, NAMES, source
from coupled_int import Step, DELAYS, Q, feedback, heads, jacobian, residual, signal, update
import eligibility_sources
from evaluate import MAX, require
from paid import write
from replay import HERE, digest, read, same
from swap import encode

SOURCES={"D":NAMES,"E":("a10","goog200","hyndsight","ldeaths","maxtemp","wmurders"),
         "F":("elecequip","gtemp_both","jcars","livestock","qgas","woolyrnq")}
ANCHORS=(0,2,4,7)
S=1<<32
LIMIT=1<<41
PICK="147e23d7bce82c584d5b5ce1e41c4c4e90be1178fbd9e7b1697dc6ae18b5b01e"


def pins():
    return {**versions(),**{f:digest(HERE/f) for f in
                   ("lineage.py","lineage_pick.hepta","lineage_inputs.json","LINEAGE_PLAN.md")}}


def get(root,group,name):
    require(name in SOURCES[group],"cohort")
    if group=="D":
        return source(root,name)
    seq,meta=eligibility_sources.read(root,name+"_ts")
    same(meta["sha256"],read("lineage_inputs.json")[name],"input")
    return seq,meta


def improves(old,new,mode):
    if mode:
        return new[0]<old[0] and new[1]<old[1]
    return sum(new)<sum(old)


class Choice:
    def __init__(self,path):
        same(digest(path),PICK,"selector")
        self.lib=ctypes.CDLL(str(path.resolve()))
        self.fn=self.lib.lineage_pick
        self.fn.argtypes=[ctypes.c_uint64]*5
        self.fn.restype=ctypes.c_uint64
        self.calls=self.rounding=self.boundaries=0
        for inp in product((0,1,LIMIT-1,LIMIT,LIMIT+1,MAX),repeat=4):
            for mode in (0,1,2,MAX):
                want=MAX if max(inp)>LIMIT or mode>1 else int(improves(inp[:2],inp[2:],mode))
                same(self.fn(*inp,mode),want,"selector boundary")
                self.boundaries+=1

    def choose(self,options,mode):
        selected,old=options[0]
        changes=0
        for code,new in options[1:]:
            a,b=[tuple(int(z*S) for z in values) for values in (old,new)]
            win=self.fn(*a,*b,mode)
            same(win,int(improves(a,b,mode)),"decision")
            self.calls+=1
            self.rounding+=int(win!=improves(old,new,mode))
            if win:
                selected,old=code,new
                changes+=1
        return selected,changes


def partitions(seq,x,w,a):
    costs=[F(0),F(0)]
    for j,d in enumerate(DELAYS):
        n=len(seq)-d-a
        require(n>=2,"insufficient B")
        values=[residual(seq,x,w,j,t)**2 for t in range(a,len(seq)-d)]
        for r,row in enumerate((values[:n//2],values[n//2:])):
            costs[r]+=F(sum(row),4*Q*Q*n)
    same(sum(costs),score(seq,x,w,a),"B partitions")
    return costs


def slots(program):
    k=ANCHORS[program&3]
    start=8 if program&4 else 1
    return [0,*range(start,start+7-k),*range(15,15+k)]


def fit_parent(seq,a,init,api,selector):
    # Only the subset returned by slots is exposed to each decision.
    train=seq[:a]
    models={}
    def register(index,m):
        x=signal(seq,m,api)
        w=heads(train,x)
        b=partitions(seq,x,w,a)
        models[index]=(list(m),w,b,x[:a])
    register(0,init)
    for offset,arm in ((1,"full"),(8,"broadcast")):
        current=0
        for j,radius in enumerate(STEPS):
            m,w,_,x=models[current]
            jx=jacobian(train,m,x,api)
            g=feedback(train,x,jx,w,arm)
            current=offset+j
            register(current,update(m,g,radius))
    for j,(p,q) in enumerate(GRID):
        register(15+j,(p,0,0,q))
    models[-1]=([0]*4,[0,0],partitions(seq,[(0,0)]*len(seq),[0,0],a),[])
    chosen={}
    for rule in range(16):
        shortlist=[(k,models[k][2]) for k in (-1,*slots(rule))]
        pick,_=selector.choose(shortlist,rule>>3)
        chosen[str(rule)]=pick
    return dict(chosen=chosen,candidates={str(k):item[:2] for k,item in models.items()})


def fit(group,root,api,selector):
    rows={}
    for name in SOURCES[group]:
        seq,meta=get(root,group,name)
        known=seq[:meta["b"]]
        rows[name]=[fit_parent(known,meta["a"],parent,api,selector) for parent in BASE]
    return rows


def evaluate(group,root,api,rows):
    result={}
    for name in SOURCES[group]:
        seq,meta=get(root,group,name)
        b=meta["b"]
        scores=[]
        for model in rows[name]:
            active=set(model["chosen"].values())|{-1}
            values={}
            for idx in sorted(active):
                m,w=model["candidates"][str(idx)]
                values[idx]=score(seq,signal(seq,m,api),w,b)
            scores.append([values[model["chosen"][str(k)]] for k in range(16)]+[values[-1]])
        result[name]=scores
    return result


def average(scores,rule):
    return tuple(sum(panel[i][rule] for panel in scores.values())/len(scores) for i in (0,1))


def mutate(tag,start,scores,api):
    codes=[start,*[start^(1<<i) for i in range(4)]]
    candidates=[(rule,average(scores,rule)) for rule in codes]
    child,_=api.choose(candidates,start>>3)
    # Independent fixed straight-line expansion, same data and four comparisons.
    table={k:[x.numerator*S//x.denominator for x in row] for k,row in candidates}
    def match(x,y):
        u,v=table[x],table[y]
        if start>=8:
            return y if max(v[0]-u[0],v[1]-u[1])<0 else x
        return y if v[0]+v[1]<u[0]+u[1] else x
    unrolled=match(match(match(match(start,start^1),start^2),start^4),start^8)
    same(unrolled,child,"fixed expansion")
    return dict(stage=tag,parent=start,choice=child,unrolled=unrolled,
                rows=[[k,*[float(x) for x in row]] for k,row in candidates],
                gradient_steps=sum(7-ANCHORS[k&3] for k in codes),
                evaluated_rules=5, candidate_slots=40)


def compare(scores,child,prior):
    out=[]
    for i in range(2):
        changes={name:panel[i][child]-panel[i][prior] for name,panel in scores.items()}
        avg=sum(changes.values())/len(scores)
        wins=sum(v<0 for v in changes.values())
        worst=max(changes.values())
        out.append(dict(mean=float(avg),wins=wins,ties=sum(v==0 for v in changes.values()),
                        worst=float(worst),passed=avg<0 and wins>=4 and worst<=F(1,100),
                        delta={k:float(v) for k,v in changes.items()}))
    return out


def freeze(group,root,library,picker,dest):
    api,judge=Step(library),Choice(picker)
    if group=="E":
        past=fit("D",root,api,judge)
        scores=evaluate("D",root,api,past)
        programs={"initial":0,"fixed":3,"hold":16,"inherited":mutate("D",0,scores,judge)}
        prior=None
    else:
        require(group=="F","phase")
        past=read("lineage_E_scores.json")
        same(past["lock"],digest(HERE/"lineage_E_lock.json"),"previous outcome")
        same(read("lineage_E_lock.json")["scripts"],pins(),"same protocol")
        programs=past["programs"]
        prior=digest(HERE/"lineage_E_scores.json")
    rows=fit(group,root,api,judge)
    write(dest,encode(rows))
    return dict(source=group,scripts=pins(),programs=programs,earlier=prior,mask=digest(dest),
                library=digest(library),picker=digest(picker),abi=judge.boundaries,
                native=api.calls,comparisons=judge.calls,flips=judge.rounding)


def test(group,root,library,picker,path):
    api,judge=Step(library),Choice(picker)
    lock=HERE/("lineage_"+group+"_lock.json")
    saved=json.loads(lock.read_bytes())
    same(saved["source"],group,"stage")
    same(saved["scripts"],pins(),"protocol")
    same(saved["mask"],digest(path),"no refits")
    rows=json.loads(path.read_bytes())
    scores=evaluate(group,root,api,rows)
    rules=saved["programs"]
    i=rules["inherited"]["choice"]
    if group=="E":
        rules["second"]=mutate(group,i,scores,judge)
        rules["reset"]=mutate(group,0,scores,judge)
        tests={"inherited_vs_parent":compare(scores,i,0),"inherited_vs_fixed":compare(scores,i,3),
               "inherited_vs_hold":compare(scores,i,16)}
    else:
        j=rules["second"]["choice"]
        tests={"second_vs_inherited":compare(scores,j,i),
               "second_vs_reset":compare(scores,j,rules["reset"]["choice"]),
               "second_vs_original":compare(scores,j,0),"second_vs_fixed":compare(scores,j,3),
               "second_vs_hold":compare(scores,j,16)}
    report={key:list(map(float,average(scores,item["choice"] if isinstance(item,dict) else item)))
            for key,item in rules.items() if group=="F" or key not in ("reset","second")}
    return dict(lock=digest(lock),native=api.calls,comparisons=judge.calls,flips=judge.rounding,
                programs=rules,averages=report,tests=tests)


if __name__=="__main__":
    fn={"freeze":freeze,"test":test}[sys.argv[1]]
    print(json.dumps(fn(sys.argv[2],*map(Path,sys.argv[3:])),indent=2,sort_keys=True))
