"""Integer online prediction. No external packages; update only on matured labels."""
import sys,collections,statistics,json,math,itertools,hashlib,base64,zlib
from pathlib import Path
def med(x):return int(statistics.median(x))
def value(v,w,median=False):
    if median:
        a=0
        for i in sorted(range(len(v)),key=v.__getitem__):
            a+=w[i]
            if a>=sum(w)/2:return v[i]
    return int(round(sum(x*y for x,y in zip(v,w))/sum(w)))
def weights(score,eta,share):
    m=min(score);p=[math.exp(-eta*(x-m)) for x in score];s=sum(p)
    return [(1-share)*x/s+share/len(p) for x in p]
names=['last','recent','long','same','day','fast','equal','leader','exp','median','blend','relative_med','relative_mean','raw_med','window']
def simulate(data,h,d,ids=False):
    k=6;F=[0.]*k;N=[0.]*k;W=[0.]*k;acc=[0]*k
    last=None;past={};waiting={};history=collections.deque()
    report=[0]*len(names);trace=[];n=0
    for t in range(max(data)+d+1):
        u=t-d
        if u in data:
            y=data[u];past[u]=y
            if last is None:fast=y
            else:fast=(fast*2+(u-last)*y)//(2+u-last)
            last=u
            if u in waiting:
                v=waiting.pop(u);loss=[abs(q-y) for q in v]
                n+=1;report=[a+b for a,b in zip(report,loss)]
                if ids:trace.append([t-h-d,u,y,*v])
                base=loss[:k];a=min(base);r=max(base)-a
                normal=[(e-a)/r if r else 0. for e in base]
                raw=[(e-a)/20000 for e in base]
                history.append((normal,raw))
                minus,old=history.popleft() if len(history)>96 else ([0.]*k,[0.]*k)
                for i in range(k):
                    acc[i]+=base[i]
                    N[i]+=normal[i]-minus[i];W[i]+=raw[i]-old[i]
                    F[i]=.98*F[i]+raw[i]
        if t<72 or t+h>max(data):continue
        target=t+h;slot=target-24*math.ceil((h+d)/24);assert slot<=u
        v=past[last];recent=med([past[i] for i in range(u-5,u+1) if i in past] or [v])
        slow=med([past[i] for i in range(u-71,u+1) if i in past] or [v])
        same=med([past[i] for i in range(slot,slot-168,-24) if i in past] or [slow])
        a=[v,recent,slow,same,past.get(slot,v),fast]
        z=weights(F,32,1/128);q=weights(N,.5,1/64);w=weights(W,32,1/64)
        leader=a[acc.index(min(acc))];pool=value(a,z)
        waiting[target]=a+[value(a,[1]*k),leader,pool,value(a,z,True),(4*pool+leader+2)//5,
                           value(a,q,True),value(a,q),value(a,w,True),a[W.index(min(W))]]
    assert n==sum(u>=72+h for u in data)
    return [n,*report],trace
def run(src,emit=None):
    result={}
    for key,rows in sorted(src.items()):
        a={}
        for h,d in itertools.product([1,6,24],[0,6]):
            r,tr=simulate(dict(rows),h,d,emit is not None)
            if emit:emit(key,h,d,tr)
            a[f'{h}-{d}']=r
        result[key]=a
    return json.dumps(result,sort_keys=True,separators=(',',':')).encode()
