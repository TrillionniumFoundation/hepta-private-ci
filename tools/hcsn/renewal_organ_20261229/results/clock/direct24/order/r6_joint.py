"""Compare the old parent to children with a different prior signal.
Augment only the proof, never the controller. Densities use exact integers.
"""
from pathlib import Path
import sys,json,hashlib
from fractions import Fraction as F
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
import r4_exact as r
import r5_direct as d
import r5_frontier as f
import r5_ewma as ew
import r6_h as h
def status(old,new,width):
    a,u=old.boxes();b,v=new.boxes()
    G=[[],[]]
    unknown=[]
    for j,(x,y) in enumerate(zip(a,b)):
        if x and y:
            if y>0:G[int(x>0)].append(j)
        else:unknown.append(j)
    assert 2*sum(map(len,G))+len(unknown)==65536
    def refine(clock,w,t,bits):
        for j in range(width):w=clock.back(w,(bits>>j)&1)
        return clock.decide(w)
    S=[]
    for bits in range(1<<width):
        good=[[],[]]
        for j in unknown:
            x=a[j] or refine(old,u[j],j,bits)
            y=b[j] or refine(new,v[j],j,bits)
            if x and y>0:good[int(x>0)].append(j)
        S.append(good)
    return G,S
def advance_word(mask,n,p,h,sw):
    a,b=(1,0),(0,1)
    for j in range(16):
        s=(mask>>(15-j))&1
        rate=8 if n-16+j in sw else h
        a=r.advance(a,s,p,rate);b=r.advance(b,s,p,rate)
    return a,b
def mass(law,signal,width):
    name,n,p,hazard,sw=law
    assert n==64 or (not hazard and all(t<48 or t>=n-16 for t in sw) and n>=64+width)
    # Counts for each cell are [old-,true-], [old-,true+], [old+,true-], [old+,true+]
    Y=[[0]*4 for _ in range(f.SIZE)]
    G,S=signal
    cache={}
    def accumulate(P,B,scale):
        for i,items in enumerate(B):
            block={}
            for m in items:
                if m not in cache:cache[m]=advance_word(m,n,p,hazard,sw)
                a,b=cache[m]
                d.add(block,(m.bit_count(),m&15),a,b)
            if not block:continue
            for (c,k),q in P.items():
                j=(c*4+k)*272
                for (cnt,z),v in block.items():
                    x,y=r.contribution(q,v)
                    slot=Y[j+cnt*16+z]
                    slot[2*i]+=x*scale
                    slot[2*i+1]+=y*scale
    full=d.shrink(r.prefix(law))
    den=r.DEN*(1 if n==64 else r.H**width)
    accumulate(full,G,den//r.DEN)
    pre=r.prefix(law,width)if n==64 else None
    for u,B in enumerate(S):
        A={}
        if n==64:
            for (c,q,k),v in pre.items():
                for j in range(width-1,-1,-1):
                    s=(u>>j)&1
                    v=r.advance(v,s,p,hazard)
                    c+=s;q+=int(k!=s);k=s
                key=(c,d.group(c,q))
                x,y=A.get(key,(0,0))
                A[key]=(x+v[0],y+v[1])
        else:
            a=(8*p)**u.bit_count()*(8*(20-p))**(width-u.bit_count())
            b=(8*p)**(width-u.bit_count())*(8*(20-p))**u.bit_count()
            A={k:(x*b,y*a) for k,(x,y)in full.items()}
        accumulate(A,B,1)
    seen=sum(map(sum,Y))
    assert seen<=den
    return Y,den-seen,den
def gate(w,n,i):
    if n==64:return (w[i>>3]>>(i&7))&1
    return i//1088<=20 and (i//16)%17<=8
def stats(data,n,w):
    Y,u,M=data
    low=old=damage=repair=switch=0
    for i,(a,b,c,d)in enumerate(Y):
        old+=a+d
        low+=min(a,d)
        switch+=a+b
        if gate(w,n,i):damage+=d;repair+=c
        else:damage+=a;repair+=b
    both=lambda x:f.out((F(x,M),F(x+u,M)))
    return dict(old=both(old),unknown=both(0)[1],prior_sign_changed=both(switch),
        unavoidable_conditional_damage= f.out((F(low,old+u),F(low,old+u)))[0],
        damage=both(damage),repair=both(repair),absolute=both(old-damage+repair),
        net=f.out((F(repair-damage-u,M),F(repair-damage+u,M))),
        conditional=f.out((F(damage,old+u),F(damage+u,old))))
def pilots(width=5):
    alpha=json.loads((HERE/'r4_affine.json').read_bytes())[0][1][0][0]
    params=[('ewma',ew.Ewma(alpha),ew.Ewma(.664)),('fast',r,h.models()[1/32])]
    for k,old,new in params:
        st=status(old,new,width)
        print(k,'uncertain',len(st[1]),flush=True)
        for law in r.LAWS:
            D=mass(law,st,width)
            print(k,law[0],stats(D,law[1],bytes(6664)),flush=True)
if __name__=='__main__':pilots()
