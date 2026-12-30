"""Finite active learner. No source values enter synthesis or teacher.posterior."""
from functools import lru_cache
from fractions import Fraction
from collections import Counter
from world import threshold
ALL=(1<<16)-1
G=[2,3,4,6,9,14,21,32,21,14,9,6,4,3,2,1]
def known(g):
    p=[4 if abs(i-7)>=4 else 1 for i in range(16)]
    return [[6*a*(8-b) for a,b in zip(g,p)],[a*b for a,b in zip(g,p)]]
def flat(g):return [[18*a for a in g],g]
def fixed():
    return {'uniform':flat([1]*16),'shape':flat(G),'informed':known(G),'never_repeat':flat([1]*16)}
@lru_cache(None)
def children(c,d,t):
    m=(1<<(t+1))-1
    return ((c&(ALL^m),(d&(ALL^m))|(c&m)),(c&m,(d&m)|(c&(ALL^m))))
def solve(weights,never=False):
    """Compute integer-mass Bellman policy and compile 16 bit commands."""
    a,b=weights
    @lru_cache(None)
    def add(k):
        if not k:return 0,0
        u,v=add(k&(k-1))
        j=(k&-k).bit_length()-1
        return u+a[j],v+b[j]
    def mass(c,d,r):
        u,v=add(c)
        return u+r*v+add(d)[1]
    def rank(c,d,r,t):
        l,h=children(c,d,t)
        s,m=best(*l,r-1)
        u,v=best(*h,r-1)
        return -s-u,m+v,abs(mass(*l,r-1)-mass(*h,r-1)),t
    @lru_cache(None)
    def best(c,d,r):
        k=c|d
        if k.bit_count()==1:return mass(c,d,r),0
        if not k or r==0:return 0,0
        s,m,_,_=min(rank(c,d,r,t) for t in range(15))
        return -s,m+mass(c,d,r)
    words=[0]*128
    def emit(i,c,d,r,used):
        k=c|d
        if k.bit_count()<=1 or r==0:
            ok=(k.bit_count()==1)
            words[i]=255|(1<<14)|(int(ok)<<13)|(((k.bit_length()-1) if ok else 0)<<9)|(int(ok and d!=0)<<15)
            return
        if never:
            def delta(t):
                l,h=children(c,d,t)
                return abs(mass(*l,r-1)-mass(*h,r-1)),t
            q=min((delta(t) for t in range(15) if t not in used))[1]
            words[i]=q|(15<<4)
        else:
            opts=sorted(rank(c,d,r,t) for t in range(15))
            q=opts[0][-1]
            new=next(t for *_,t in opts if t not in used)
            old=next((t for *_,t in opts if t in used),15)
            words[i]=new|(old<<4)|(int(q in used)<<8)
        for y,state in enumerate(children(c,d,q)):
            emit(2*i+y,*state,r-1,used|{q})
    emit(1,ALL,0,6,set())
    value=None if never else list(best(ALL,0,6))
    info={'value':value,'states':best.cache_info().currsize}
    best.cache_clear()
    add.cache_clear()
    return words,info
def inspect(w,c,d,r,used):
    """Guardrails validate certificate and admissibility, never select a query."""
    k=c|d
    ok=(k.bit_count()==1)
    done=(ok or not k or not r)
    if (not 0<=w<65536 or bool(w&16384)!=done or bool(w&8192)!=ok or
            bool(w&32768)!=(ok and d!=0) or (w>>9)&15!=((k.bit_length()-1) if ok else 0)):
        raise ValueError('inconsistent release')
    if done:
        if w&511!=255:raise ValueError('bad terminal')
        return None
    new=w&15
    old=(w>>4)&15
    if new==15 or new in used or (old!=15 and old not in used) or (old==15 and w&256):
        raise ValueError('illegal threshold')
    return old if w&256 else new
def run(words,ask):
    i,c,d,r,used=1,ALL,0,6,set()
    path=[]
    while True:
        w=words[i]
        q=inspect(w,c,d,r,used)
        if q is None:
            pred=(w>>9)&15 if w&8192 else None
            return dict(node=i,c=c,d=d,left=r,pred=pred,calls=6-r,repeats=6-r-len(used),
                        corrected=int(bool(w&32768)),path=path)
        y=ask(q)
        assert type(y)==int and y in (0,1)
        used.add(q)
        path.append([q,y])
        c,d=children(c,d,q)[y]
        i=2*i+y
        r-=1
def replay(words):
    out={}
    for x in range(16):
        for err in range(7):
            rec=run(words,threshold(x,err))
            assert rec['pred'] in (None,x)
            assert rec['pred'] is None or rec['corrected']==int(0<err<=rec['calls'])
            out[x,err]=rec
    return out
def compiled(weights,never=False):
    words,info=solve(weights,never)
    runs=replay(words)
    if not never:
        total=[sum(weights[int(err>0)][x]*v(r) for (x,err),r in runs.items()) for v in
              (lambda r:int(r['pred'] is not None),lambda r:r['calls'])]
        assert total==info['value']
    return dict(weights=weights,words=words,certificate=info)
def logdata(words,callbacks):
    hist=Counter()
    for f in callbacks:
        z=run(words,f)
        hist[z['node']]+=1
    return [[i,hist[i]] for i in sorted(hist)]
def leaf(words,i):
    bits=[int(x) for x in bin(i)[3:]]
    it=iter(bits)
    z=run(words,lambda t:next(it))
    assert z['node']==i
    return z
def posterior(words,weights,hist):
    """Use the current transcript only. No labels or inverse-propensity oracle."""
    a,b=weights
    out={}
    for successes in (False,True):
        pi0=[Fraction(0)]*16
        pi1=pi0.copy()
        n=0
        for i,count in hist:
            z=leaf(words,i)
            if successes and z['pred'] is None:continue
            clean=[v if z['c']>>j&1 else 0 for j,v in enumerate(a)]
            dirty=[v*(z['left'] if z['c']>>j&1 else int(z['d']>>j&1)) for j,v in enumerate(b)]
            h=sum(clean)+sum(dirty)
            assert h>0
            n+=count
            for j in range(16):
                pi0[j]+=Fraction(count*clean[j],h)
                pi1[j]+=Fraction(count*dirty[j],h)
        assert sum(pi0)+sum(pi1)==n
        u=[192+round(64*p) for p in pi0]
        v=[64+round(64*p) for p in pi1]
        if successes:
            out['certified_only']=[[6*h for h in u],v]
        else:
            out['adaptive']=[[6*h for h in u],v]
            out['class_only']=flat([p+q for p,q in zip(u,v)])
            rate=[round(Fraction(4096*q,p+q)) for p,q in zip(u,v)]
            out['fault_only']=[[6*(4096-t) for t in rate],rate]
    return out
def diff(u,v):
    old,new=replay(u),replay(v)
    lose=gain=slower=faster=0
    for key,t in old.items():
        s=new[key]
        lose+=int(t['pred'] is not None and s['pred'] is None)
        gain+=int(t['pred'] is None and s['pred'] is not None)
        slower+=int(s['calls']>t['calls'])
        faster+=int(s['calls']<t['calls'])
    return dict(lose=lose,gain=gain,slower=slower,faster=faster,dominates=(lose==slower==0))
