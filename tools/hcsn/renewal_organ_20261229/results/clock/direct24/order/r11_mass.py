"""Bivariate event counts over all 64 observation and 63 hazard error bits."""
from pathlib import Path
import sys,json,math
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from r11_plan import N,a,c,f,need,source,receipt,DATA
P=128
K=(N+1)*P
WIDTH=8
def transit(x,y,obs,initial=False):
    if not initial:x,y=x+(y<<K),y+(x<<K)
    if obs:return x<<P,y
    return x,y<<P
def suffix(x,y,z,length):
    for i in range(length-1,-1,-1):x,y=transit(x,y,(z>>i)&1)
    return x,y
def support(width=WIDTH,ids=None,before=None):
    _,_,clock=c.p.cases()[0]
    a.numerical(width)
    signs,tails=clock.boxes()
    if ids is None:ids=receipt()['changed'][0]
    prior=set(source()['picks'][0]if before is None else before)
    B=c.bits(f.origin()[-1])
    groups=[[]for _ in range(width+1)]
    def extend(i,cc,g,b,w,v,j,e):
        if type(v)is int:
            if v>0:groups[j].append((i,cc,g,b,w,e,False))
        elif j==width:groups[j].append((i,cc,g,b,w,e,True))
        else:
            for bit in (0,1):extend(i,cc,g,b,w,a.extend(clock,v,bit),j+1,e+(bit<<j))
    for i in ids:
        cc,g,q,z=f.key(N,i)
        b=int(f.lift(N,B,i)^(i in prior))
        for w in range(z,65536,128):
            if w.bit_count()==q:extend(i,cc,g,b,w,tails.get(w,signs[w]),0,0)
    return groups
def take(A,T,j):
    # At depth j the last j symbols of the prefix are fixed by extension.
    out=[0]*4
    common={}
    for i,u,g,b,w,e,unknown in T:
        label=(u,g,e)
        if label not in common:
            c,turns,first=a.key(e,j)
            x=y=0
            for (k,t,last),(s,r)in A.items():
                if k+c==u and a.d.group(u,t+turns+int(bool(j)and first!=last))==g:
                    x+=s;y+=r
            common[label]=suffix(x,y,e,j)
        last=suffix(*common[label],w,16)
        hit=last[1-b]
        miss=last[b]
        out[2*unknown]+=miss
        out[2*unknown+1]+=hit
    return out
def unpack(v):
    buf=v.to_bytes(P//8*N*(N+1),'little')
    return [[int.from_bytes(buf[(j*(N+1)+i)*16:(j*(N+1)+i+1)*16],'little')for j in range(N)]for i in range(N+1)]
def compute(width=WIDTH,ids=None,before=None):
    groups=support(width,ids,before)
    counts=[[len(T),sum(x[-1]for x in T)]for T in groups]
    print('tree',counts,file=sys.stderr,flush=True)
    wanted={v[1]for T in groups for v in T}
    buckets={j:{q for q in range(j+1)if any(q<=h<=q+48-j for h in wanted)}for j in range(49)}
    A={(0,0,0):(1,1)}
    out=[0]*4
    for j in range(48):
        B={}
        keep=buckets[j+1]
        for (q,t,last),(x,y)in A.items():
            for obs in (0,1):
                if q+obs not in keep:continue
                u,v=transit(x,y,obs,j==0)
                key=(q+obs,min(27,t+int(bool(j)and last!=obs)),obs)
                s,r=B.get(key,(0,0));B[key]=s+u,r+v
        A=B
        k=47-j
        if k<=width and groups[k]:
            for i,v in enumerate(take(A,groups[k],k)):out[i]+=v
    return counts,list(map(unpack,out))
def main():
    counts,t=compute()
    success,harm,gift,risk=t
    ceiling=0
    for i in range(N+1):
        for j in range(N):
            den=math.comb(N,i)*math.comb(N-1,j)
            ceiling=max(ceiling,den)
            need(success[i][j]+harm[i][j]<=den,'known mass')
            need(sum(x[i][j]for x in t)<=2*den,'unresolved overlap')
    return dict(lock=DATA,depth=WIDTH,counts=counts,bits=P,max_coefficient=ceiling,
               repair=success,damage=harm,extra_repair=gift,extra_damage=risk)
if __name__=='__main__':print(json.dumps(main(),separators=(',',':'),sort_keys=True))
