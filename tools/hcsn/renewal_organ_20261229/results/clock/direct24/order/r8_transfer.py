"""Analytic sensitivity outside the six design laws. No updates are made here."""
from pathlib import Path
import json,sys
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
import r8_receipt as receipt
import r8_adaptive as a
import r8_long as l
import r8_dual as d
import r7_core as c
from r7_core import need
TEST=(
    ('static55',64,11,0,()),('markov75',64,15,1,()),('rapid75',64,15,2,()),
    ('hazard375',64,16,3,()),('late',64,16,0,(60,)),('relapse',64,16,0,(48,60)),
    ('long55',128,11,0,()),('long_hazard',128,16,1,()),('long_reversal',128,16,0,(64,)),
    ('double_shift',96,16,0,(24,86)))
def mat(x,y):
    a,b,g,f=x;p,q,t,u=y
    return (a*p+b*t,a*q+b*u,g*p+f*t,g*q+f*u)
def general(law,blocks):
    name,n,p,h,sw=law
    need(n>=64+len(blocks)-1,'bridge')
    # Integrate every unobserved middle emission. Precompute matrices for
    # 48..n-16-j-1 including time-specific switches.
    bridge=[(1,0,0,1)]
    for k in range(48,n-16):
        u=8 if k in sw else h
        bridge.append(mat(bridge[-1],(20*(8-u),20*u,20*u,20*(8-u))))
    cache={}
    A=[[[0]*4 for _ in range(4)]for _ in range(17)]
    for j,rows in enumerate(blocks):
        for e,w,slot in rows:
            if w not in cache:
                first,second=a.joint.advance_word(w,n,p,h,sw)
                cache[w]=(*first,*second)
            y=cache[w]
            for k in range(j):
                u=8 if n-17-k in sw else h
                b=p if e>>k&1 else 20-p
                y=mat(((8-u)*(20-b),u*b,u*(20-b),(8-u)*b),y)
            x=mat(bridge[n-64-j],y)
            target=A[w.bit_count()][slot//2]
            for i,v in enumerate(x):target[i]+=v
    counts=[[0,0]for _ in range(49)]
    for (cnt,_),(x,y) in c.r.prefix(law).items():
        counts[cnt][0]+=x;counts[cnt][1]+=y
    Y=[];R=[];L=[];U=[];V=[]
    for prev in counts:
        for row in A:
            (b,e),(g,f),(j,k),(u,v)=[c.r.contribution(prev,t)for t in row]
            Y.append((b,e,g,f))
            R.append(b+g+j);L.append(e+f+k);U.append(u);V.append(v)
    N=c.r.H**n
    seen=sum(map(sum,Y))
    need(seen<=sum(R)+sum(L)and 2*(N-sum(R)-sum(L))==sum(U)+sum(V),'mass')
    return Y,N-seen,N,(R,L,U,V)
def bridgecheck(law,blocks):
    x=general(law,blocks);y=l.joint(law,blocks)
    scale,rem=divmod(x[2],y[2])
    need(rem==0,'scale')
    need(x[0]==[tuple(z*scale for z in row)for row in y[0]],'joint')
    need(x[1]==y[1]*scale and x[3]==tuple([v*scale for v in row]for row in y[3]),'new')
    return law[0]
def main():
    W,_,V=receipt.installed(receipt.source())[0]
    _,old,new=c.p.cases()[0]
    blocks=a.parts(old,new,16)
    class Temp:
        previous=c.Case.previous
    agent=Temp()
    checks=[bridgecheck(c.r.LAWS[i],blocks)for i in (3,5)]
    out=[]
    for law in TEST:
        if law[1]==64:
            x,y=a.expand(law,blocks)
            orig=c.j.stats(x,64,V)
            agent.Y=[y]
            current=d.previous(agent,W,V)[0]
        else:
            z=general(law,blocks)
            orig=l.original(z,l.table(V))
            current=l.edge(z,l.table(W),l.table(V))
        out.append(dict(law=law,original=orig['net'],vs_r6=current['net'],
                        conditional_original=orig['conditional'],conditional_r6=current['conditional']))
        print(law[0],orig['net'],current['net'],file=sys.stderr,flush=True)
    return dict(bridge=checks,results=out)
if __name__=='__main__':print(json.dumps(main(),indent=1,sort_keys=True))
