"""Relax exact real inequalities by four Q16 output ticks for a finite-readout upper bound."""
from collections import Counter
from fractions import Fraction as F
from pathlib import Path
import sys,json,tempfile,hashlib
from run_scope import LOCK,HERE,hashes,Frame,generations,generate
from editor import Q


def band(p,i,offset):
    x=p.strength[i] if p.channel[i]==0 else 0
    assert all(z<=x for z,c in zip(p.strength,p.channel) if c==0)
    distinct={c for c,z in zip(p.channel,p.strength) if c and z}
    assert len(distinct)<=1
    k=next(iter(distinct),1)
    lo,hi=0,Q
    for j in range(len(p.base)):
        if i==j:continue
        a,b=p.channel[i],p.channel[j]
        z,t=F(p.strength[i]),F(p.strength[j])
        c=z*int(a==k)-t*int(b==k)
        h=(F(p.base[j])-F(p.base[i])-z*int(a==0)+t*int(b==0))*Q+offset
        if c>0:
            r=h/c
            lo=max(lo,-((-r.numerator)//r.denominator))
        elif c<0:
            r=h/c
            hi=min(hi,r.numerator//r.denominator)
        elif h>0:return k,None
    return k,(lo,hi) if lo<=hi else None


def main():
    tempfile.tempdir=str(HERE)
    assert hashes()==json.loads(LOCK.read_bytes())
    seed=int.from_bytes(hashlib.sha256(LOCK.read_bytes()).digest()[:7],'big')
    data=json.loads((HERE/'ORACLE.json').read_bytes())
    weights=data['oracles']['paired']['example']
    events={c:Counter({0:0,Q+1:0}) for c in (1,2,3)}
    views={}
    interior={c:Counter({0:0,Q+1:0}) for c in (1,2,3)}
    records=[]
    achieved=Counter()
    aggregate=Counter()
    for r in generate(seed):
        if r['panel']!='paired':continue
        key=r['key']
        if key not in views:views[key]=generations(key)[-1]
        f=Frame(r['text'],r['q'],views[key])
        i=f.target(r['target'])
        records.append((f.profile,i))
        c,v=band(f.profile,i,4)
        if v is not None:
            interior[c][v[0]]+=1
            interior[c][v[1]+1]-=1
        c,v=band(f.profile,i,-4)
        if v is not None:
            events[c][v[0]]+=1
            events[c][v[1]+1]-=1
        for m in ('real','float','q32','q16'):
            achieved[m]+=int(f.profile.winner(weights,m)==i)
    bound=0
    for k,row in events.items():
        peak=x=0
        for t in sorted(row):
            x+=row[t]
            peak=max(peak,x)
        aggregate[k]=peak
        bound+=peak
    assert all(n<=bound for n in achieved.values())
    buffered=[Q]
    for row in interior.values():
        x=0;peak=-1
        for t in sorted(row):
            x+=row[t]
            if x>peak:peak=x;choice=t
        buffered.append(choice)
    actual={mode:sum(p.winner(buffered,mode)==i for p,i in records) for mode in achieved}
    assert all(v<=bound for v in actual.values())
    out=dict(interior=buffered,buffered=actual,weight=weights,observed=achieved,relaxed_by_channel=aggregate,ceiling=bound,
             relaxation_ticks=4,lock=data['lock'])
    with Path(sys.argv[1]).open('x') as f:f.write(json.dumps(out,sort_keys=True,indent=1)+'\n')
    print(out)


if __name__=='__main__':
    assert __debug__
    main()
