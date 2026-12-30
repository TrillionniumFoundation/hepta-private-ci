"""Exact finite worst-case query depth for the 24-permutation model, at most one error."""
from pathlib import Path
from functools import lru_cache
from collections import Counter
import hashlib,json,sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from trial import verify,Inducer,World,worlds,Report,ensure,probes,alphabet,digest

ALL=(1<<24)-1


def mask(seq):
    return sum((1<<i) for i,x in enumerate(seq) if x)


def designs(mode):
    m=Inducer()
    out=[]
    patterns=set()
    for q in probes(mode):
        ys=alphabet(q)
        seq=m.projected(q).tolist()
        if mode=='position':seq=list(map(tuple,seq))
        parts=tuple(mask(x==y for x in seq) for y in ys)
        ensure(sum(parts)==ALL)
        key=tuple(sorted(parts))
        if key not in patterns:
            patterns.add(key)
            out.append((q,parts))
    return out


def advance(a,b,p):
    # a has used no false reply. b has exhausted the allowance.
    return (a&p,(b&p)|(a&~p))


def planner(mode):
    actions=designs(mode)
    width=len(actions[0][1])
    def weight(a,b,left):
        return a.bit_count()*(1+(width-1)*left)+b.bit_count()
    @lru_cache(None)
    def winner(a,b,left):
        if (a|b).bit_count()<2:return -1
        if left==0 or weight(a,b,left)>width**left:return None
        controls=[]
        for j,(q,parts) in enumerate(actions):
            # A probe constant on all still possible states admits an unchanged
            # truthful branch. With equal per-probe cost it cannot improve depth.
            if any(((a|b)&~p)==0 for p in parts):continue
            children={advance(a,b,p) for p in parts}
            ranks=sorted(((weight(x,y,left-1),x,y) for x,y in children),reverse=True)
            if ranks[0][0]>width**(left-1):continue
            controls.append((ranks[0][0],sum(w*w for w,_,_ in ranks),j,ranks))
        for _,_,j,ranks in sorted(controls):
            if all(winner(x,y,left-1) is not None for _,x,y in ranks):
                return j
        return None
    return actions,winner


def play(actions,winner,budget,limit,act,fault):
    # No environment attribute access. The error index denotes the externally
    # supplied replacement; the probe policy sees only a numeric mismatch vector.
    m=Inducer(budget)
    records=[]
    possible=[]
    for turn in range(limit):
        if m.k==1:break
        a=mask(m.loss==0) if budget else 0
        b=mask(m.loss==1) if budget else mask(m.loss==0)
        action=winner(a,b,limit-turn)
        ensure(action is not None and action>=0)
        q=actions[action][0]
        y=act(q)
        if fault is None:
            possible.extend((turn,z) for z in alphabet(q) if z!=y)
        elif fault[0]==turn:
            ensure(fault[1]!=y)
            y=fault[1]
        records.append((q,y))
        m.observe(m.version,turn,q,y)
    ensure(m.k==1)
    return m,records,possible


def solve(mode):
    actions,winner=planner(mode)
    result=dict(available=len(probes(mode)),distinct=len(actions))
    for budget in (0,1):
        initial=(ALL,0) if budget else (0,ALL)
        feasible={}
        for d in range(14):
            feasible[d]=winner(*initial,d) is not None
            if feasible[d]:break
        ensure(feasible[d])
        clean=Report()
        total=Report()
        worst=0
        for senses in worlds():
            env=World(senses)
            m,records,alter=play(actions,winner,budget,d,env.act,None)
            clean.record(m,records,env)
            total.record(m,records,env)
            worst=max(worst,len(records))
            if not budget:continue
            for fault in alter:
                e=World(senses)
                m,new,_=play(actions,winner,budget,d,e.act,fault)
                total.record(m,new,e)
                worst=max(worst,len(new))
        ensure(worst==d)
        result[budget]=dict(minimum=d,feasible=feasible,clean=clean.export(),
                           exhaustive=total.export(),cached=winner.cache_info().currsize)
        print(mode,budget,d,worst,result[budget]['exhaustive']['summary'],
              result[budget]['cached'],flush=True)
    winner.cache_clear()
    return result


if __name__=='__main__':
    root=Path(__file__).resolve().parent
    data=(root/'ADAPTIVE_LOCK.json').read_bytes()
    for file,h in json.loads(data)['hashes'].items():
        ensure(hashlib.sha256((root/file).read_bytes()).hexdigest()==h)
    output=dict(primary=verify(),lock=hashlib.sha256(data).hexdigest(),
        position=solve('position'),hit=solve('hit'))
    with Path(sys.argv[1]).open('x') as f:
        f.write(json.dumps(output,sort_keys=True,indent=1)+'\n')
