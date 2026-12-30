"""Counterexample-guided local edit over an exactly enumerated causal readout.
The editing engine sees only its own earlier answers and constructed equivalences.
"""
import sys,json,math,base64
from pathlib import Path
from itertools import permutations
sys.path.insert(0,str(Path(__file__).resolve().parent))
from process_search import start
from process_readout import *
def feature(k):
    return tuple((k>>j)&1 for j in range(12))
def score(v,k):return sum(a*b for a,b in zip(v,feature(k)))
def necessary(k):
    b=feature(k)
    # Relaxation including all addresses on which the causal memories can disagree.
    return bool(b[11] and not(b[4]or b[7]or b[10])and not(b[0]and (b[1]or b[6])))
def certificate():
    domain=[k for k in range(4096)if necessary(k)]
    maxima=[max(score(COEFS,k)for k in domain if k%2==a)for a in [0,1]]
    require(maxima==[-1,-1])
    return dict(cover=len(domain),maxima=maxima,old_positive=sum(score(COEFS,k)>0 for k in domain))
def probe_rows():
    for n in ('copper','parcel','ticket','marble'):
        x=n.capitalize()
        for a,b in permutations(('pad','drawer','box','shelf','cart'),2):
            start=f'{x} is in the {a}.'
            move=f'{x} moved into the {b}.'
            other='A bell rings.'
            yield 'delay1',n,[start],[start,other]
            yield 'delay2',n,[start],[start,other,other]
            yield 'refer',n,[move],[start,f'It moved into the {b}.']
            yield 'restate',n,[start],[start,f'{x} stays.']
            yield 'inactive',n,[other],[other,other]
            yield 'expired',n,[f'{x} disappears.'],[start,f'{x} disappears.',other]
def constraints(parent,p,e):
    from collections import Counter
    base=Tracker(p,e,variant(parent,24),False)
    memory=Tracker(p,e,variant(parent,63),False)
    need={}
    stats=Counter()
    def add(k,s):
        require(s in (1,-1) and need.get(k,s)==s)
        need[k]=s
    def both(x,n):
        a=base.track(x,n);b=memory.track(x,n)
        addr=list(bits(p.extract(tuple(x),n),b,False))[-1]
        return a[-1],b[-1],addr
    for kind,n,x,y in probe_rows():
        a,b,i=both(x,n)
        require(a==b)
        c,d,j=both(y,n)
        stats[kind]+=1
        require(a==c or a==d)
        if c!=d:
            require(necessary(j))
            add(j,1 if d==a else -1)
        else:
            add(j,1 if score(COEFS,j)>0 else -1)
    # Don't force a report without evidence, beyond the short window, or after explicit consumption.
    # These constraints preserve policy, and are not examples of inferred truth.
    for k in (2048,2124,2088,2668):
        require(score(COEFS,k)<0)
        add(k,-1)
    return need,dict(stats)
def solve(need):
    masks=np.arange(4096,dtype='int32')
    phi=(masks[:,None]>>np.arange(12))&1
    candidates=np.asarray(COEFS)+6*phi
    rows=sorted(need)
    feasible=(candidates@phi[rows].T*np.array([need[k]for k in rows])>=1).all(axis=1)
    price=phi@np.arange(1,13)
    valid=masks[feasible]
    if not len(valid):return COEFS,dict(accepted=False,feasible=0)
    cost=int(price[valid].min())
    winners=valid[price[valid]==cost]
    pick=int(winners.min())
    return tuple(int(v)for v in candidates[pick]),dict(accepted=True,feasible=len(valid),ties=len(winners),cost=cost,
        mask=pick,trace=digest(np.packbits(feasible,bitorder='little').tobytes()))
def freeze(coefs):
    rows={}
    for depth in (24,30,38):
        raw=head(coefs,depth).tobytes()
        rows[depth]=dict(f32=base64.b64encode(raw).decode(),sha=digest(raw))
    return encode(dict(names=FEATURES,coefficients=coefs,readout=rows))
def local(parent,p,e):
    cert=certificate()
    need,by=constraints(parent,p,e)
    v,rec=solve(need)
    require(rec['accepted'] and rec['ties']==1)
    rejected,why=solve({**need,2048:1,2088:-1})
    require(not why['accepted'] and rejected==COEFS)
    full=[k for k in range(4096)if necessary(k)]
    return v,dict(certificate=cert,probes=by,need=need,optimum=rec,impossible=why,
       coefficients=v,labels=0,gate=digest(freeze(v)),prior=digest(freeze(COEFS)),positive=sum(score(v,k)>0 for k in full),
       all_flips=sum((score(v,k)>0)!=(score(COEFS,k)>0)for k in range(2048,4096)))
if __name__=='__main__':
    parent,p,e=start(ROOT/'story_admitted.json',ROOT/'lexical_head.json',ROOT/'eventfield.b64')
    v,rec=local(parent,p,e)
    with Path(sys.argv[1]).open('xb')as f:f.write(freeze(v))
    print(json.dumps(rec,sort_keys=True,indent=1))
