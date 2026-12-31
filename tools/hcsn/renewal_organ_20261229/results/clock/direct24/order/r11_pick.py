"""Classify pointwise-safe terminal words, then propose by expected net improvement."""
from pathlib import Path
from fractions import Fraction as F
import sys,json
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from r11_plan import BOX,need,source,f,c,receipt
def envelope(z,box=BOX):
    (p,q),(h,g)=box
    lo=F(0);hi=F(1)
    for i in range(6,-1,-1):
        vals=[r+(1-2*r)*x for x in (lo,hi)for r in (h,g)]
        a,b=(p,q)if z>>i&1 else (1-q,1-p)
        post=lambda x,y:x*y/(x*y+(1-x)*(1-y))
        lo=post(min(vals),a)
        hi=post(max(vals),b)
    return lo,hi
def guaranteed():
    from r10_grade import next_table
    table=next_table(source()['picks'],receipt()['changed'])
    B=c.bits(f.origin()[-1])
    hot=set(table[0])
    words=[envelope(z)for z in range(128)]
    values=[]
    for i in range(250880):
        b=f.lift(64,B,i)^(i in hot)
        lo,hi=words[i%128]
        values.append(lo if b else 1-hi)
    return values
def pilot():
    from r9_pilot import prefix,tail
    import numpy as np
    from r11_front import table
    lower=np.array(list(map(float,guaranteed())))
    active=np.flatnonzero(lower>.5)
    T=table(64)
    cal=T['markov']
    from r10_grade import next_table
    B=c.bits(f.origin()[-1])
    hot=set(next_table(source()['picks'],receipt()['changed'])[0])
    bits=np.array([f.lift(64,B,i)^(i in hot)for i in active.tolist()])
    print('eligible',len(active),flush=True)
    grid=[]
    for p,h in ((17,.8),(16,.8),(15,.8),(17,1.),(15,2.4),(17,2.4)):
        law=('try',64,p,h,())
        a,b,s,t=(prefix(('try',64,p,F(str(h)),()))@tail(law)).reshape(-1,4)[active].T*1e6
        hit=np.where(bits,a+s,b+t)
        miss=np.where(bits,b+t,a+s)
        grid.append([miss-hit,hit])
    grid=np.array(grid)
    primary=['static','markov','forced','rapid']
    old=np.stack([T[k][2][active]for k in primary])
    target=np.stack([T[k][0][active]for k in primary])
    prior=np.array([receipt()['results'][k]['original']['net_floor']/1000-(50000 if k=='static'else 0)for k in primary])
    step=np.stack([T[k][0][active]+receipt()['results'][k]['predecessor']['net_floor']/1000 for k in T if k in receipt()['results']])
    harm=np.stack([T[k][1][active] for k in T if k in receipt()['results']])
    mask=(grid[:,1].max(0)<38)&(old<np.array([500,25,300,30])[:,None]).all(0)&(target+prior[:,None]>0).all(0)
    base=mask&(step.min(0)>.1)&(harm.max(0)<200)
    for title,valid in [('full',base),('master',mask),('unconditional',grid[:,1].max(0)<38)]:
        idx=np.flatnonzero(valid)
        rank=idx[np.argsort(-grid[0,0,idx])]
        print(title,len(idx),flush=True)
        for j in rank[:8]:
            i=int(active[j])
            print(i,f.key(64,i),round(lower[i],3),np.round(grid[:,0,j],2),np.round(old[:,j],2),round(step[:,j].min(),2),flush=True)
if __name__=='__main__':pilot()
