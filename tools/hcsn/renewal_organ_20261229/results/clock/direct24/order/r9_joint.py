"""Exact joint contributions of a disjoint sparse refinement of old terminal cells."""
from pathlib import Path
import sys
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
import r9_layout as f
import r8_adaptive as a
import r8_transfer as tr
from r9_layout import c,need
from r8_transfer import mat
r=c.r
def classify(picks,n):
    # Distinct suffix tags (q,z) and requested (C,g) heads.
    labels={}
    for addr in picks:
        cc,g,q,z=f.key(n,addr)
        labels.setdefault((q,z),{}).setdefault((cc,g),addr)
    need(sum(map(len,labels.values()))==len(picks),'alias')
    return labels
def suffix(law,rows,j,wanted,cache):
    name,n,p,h,sw=law
    _,k=f.tile(n)
    short=n==64
    out={}
    for e,w,slot in rows:
        tag=w.bit_count(),w% (1<<k)
        if tag not in wanted:continue
        if w not in cache:
            x,y=a.joint.advance_word(w,n,p,h,sw)
            cache[w]=(*x,*y)
        v=cache[w]
        for i in range(j):
            u=8 if n-17-i in sw else h
            b=p if e>>i&1 else 20-p
            v=mat(((8-u)*(20-b),u*b,u*(20-b),(8-u)*b),v)
        key=a.key(e,j)if short else e.bit_count()
        dst=out.setdefault((key,tag,slot),[0]*4)
        for i,x in enumerate(v):dst[i]+=x
    return out
def bridge(law):
    # Prefix up to n-32 includes all unobserved emissions after the first 48.
    _,n,p,h,sw=law
    pre=[[0,0]for _ in range(49)]
    for (cc,_),(x,y)in r.prefix(law).items():
        pre[cc][0]+=x;pre[cc][1]+=y
    for t in range(48,n-32):
        u=8 if t in sw else h
        pre=[(20*((8-u)*x+u*y),20*((8-u)*y+u*x))for x,y in pre]
    # Transition for a prescribed number of positives in the partial penultimate block.
    stages=[[(1,0,0,1)]]
    for t in range(n-32,n-16):
        nxt=[[0]*4 for _ in range(len(stages[-1])+1)]
        for cnt,T in enumerate(stages[-1]):
            for obs in (0,1):
                u=8 if t in sw else h
                b=p if obs else 20-p
                v=mat(T,((8-u)*(20-b),u*b,u*(20-b),(8-u)*b))
                for i,x in enumerate(v):nxt[cnt+obs][i]+=x
        stages.append(nxt)
    return pre,stages

def compute(law,blocks,picks):
    _,n,p,h,sw=law
    wanted=classify(picks,n)
    need(0<len(blocks)<=17 and all(i>=48 for i in sw)if n==64 else n in (96,128)and len(blocks)<=17,'case')
    if n!=64:pre,stages=bridge(law)
    Y={j:[0]*8 for j in picks}
    cache={}
    for j,rows in enumerate(blocks):
        if not rows:continue
        if n==64:head=r.prefix(law,j)
        portions=suffix(law,rows,j,wanted,cache)
        prefixes={}
        for (k,tag,slot),V in portions.items():
            if n==64 and k not in prefixes:
                prefixes[k]=a.prefix(head,*k)if j else a.d.shrink(head)
            for (cc,g),addr in wanted[tag].items():
                if n==64:
                    x,y=prefixes[k].get((cc,g),(0,0))
                else:
                    if not 0<=g-k<=16-j:continue
                    x,y=r.contribution(pre[cc],stages[16-j][g-k])
                s,t=r.contribution((x,y),V)
                row=Y[addr]
                row[slot]+=s;row[slot+1]+=t
    return Y

def coarse(law,blocks):
    if law[1]==64:
        (Y,u,N),(v,other)=a.expand(law,blocks)
        return Y,u,N,v
    return tr.general(law,blocks)

def decode(data,j):
    Y,u,N,(R,L,U,V)=data
    x,y,z,t=Y[j]
    return [x,y,z,t,R[j]-x-z,L[j]-y-t,U[j],V[j]]

def refine(law,blocks,picks):
    # Refine the coarse cells by subtraction, never count a subset twice.
    data=coarse(law,blocks)
    _,n,_,_,_=law
    _,u,N,_=data
    need(N==r.H**n,'scale')
    seed,first,current=f.origin()
    init=tuple(c.bits(w)if n==64 else f.long.table(w)for w in (seed,first,current))
    terms={}
    for addr,v in compute(law,blocks,picks).items():
        cc,g,q,z=f.key(n,addr)
        i=f.inherited(n,cc,g,q,z)[0]if n==64 else 17*cc+q
        terms.setdefault(i,[]).append((addr,v))
    keys=[];A=[];B=[];C=[];original=[];mass=[[] for _ in range(4)]
    def emit(v,i,k):
        x,y,z,t,e,h,w,g=v
        need(min(v)>=0,'refined contribution')
        original.append((x,y,z,t))
        for row,s in zip(mass,(x+z+e,y+t+h,w,g)):row.append(s)
        A.append(bool(init[0][i]))
        B.append(bool(init[2][i]))
        C.append(bool(init[2][i])^(k is not None))
        keys.append(k)
    for i in range(len(data[0])):
        residual=decode(data,i)
        for addr,v in terms.get(i,()):
            for h,z in enumerate(v):residual[h]-=z
            emit(v,i,addr)
        emit(residual,i,None)
    need(len(keys)==len(data[0])+len(picks),'partition')
    return (original,u,N,mass),A,B,C,keys
