"""Recompute terminal dominance and exercise arbitrary action and settlement order."""
from collections import Counter
import csv
import itertools
import random
from shadow import Pair
import replay as q


def cases():
    rng = random.Random(540061)
    total = released = 0
    for k in (1,3,10):
        pair = Pair(k)
        # A synthetic sequence makes arbitrarily many paired opportunities
        # available at high scale. Exchange order of outstanding maturities.
        for i in range(220):
            pair.resolve(pair.reserve(None,4000),4000,0)
        pending = []
        for i in range(5000):
            if pending and (len(pending)>5 or rng.randrange(5)==1):
                slip,scale,e = pending.pop(rng.randrange(len(pending)))
                pair.resolve(slip,scale,e)
            s = rng.choice([2003,4000,6117])
            r = rng.choice([0,0,0,1,3,s,s+1])
            e = rng.choice([None,0,0,0,0,1,2,3])
            if i%20==0:
                s,r,e = 4000,0,1
            slip = pair.reserve(r,s)
            released += int(slip[0][0] is None and slip[2][0] is not None)
            total += 1
            pending.append((slip,s,e))
        for slip,s,e in reversed(pending):
            pair.resolve(slip,s,e)
        assert pair.extra==pair.cost==pair.pending==0
    assert released>0
    return total,released


def check():
    q.verify_files(q.ROOT,'phase1.sha256')
    q.verify_files(q.SOURCE,'inputs.sha256')
    with (q.ROOT/'shadow.csv').open() as f:
        header,*raw = list(csv.reader(f))
    with (q.SOURCE/'selective.csv').open() as f:
        base = list(csv.reader(f))[1:]
    assert header==q.HEAD and len(raw)==5040
    assert [r[:5]+r[6:] for r in raw if r[5]=='max96']==base
    data = {}
    for i in range(0,len(raw),3):
        orig,wide,bank = raw[i:i+3]
        assert orig[:5]==wide[:5]==bank[:5] and orig[13:15]==wide[13:15]==bank[13:15]
        assert [x[5] for x in [orig,wide,bank]]==['max96','shadow','bank']
        assert orig[9:12]==wide[9:12]
        for r in [orig,wide,bank]:
            n,m,peak,review,_,w,c,b,a,ex,dead = map(int,r[6:])
            assert n==int(orig[6]) and 0<=m<=int(orig[7]) and 0<=review<=int(orig[9])
            assert 10*m<=n and 10*m-(n-review)<=ex<=10*int(r[4])
            assert c==1000*review+10000*m+w and c<=int(orig[12])<=1050*n
            assert 100*a<=102*b and peak==0 and dead==int(n-review+10*int(r[4])-10*m<9)
            data.setdefault((r[4],r[5]),[]).append((r[0],r[1],n,m,review,w,c,int(orig[12])-c,
                                                 int(orig[9])-review,dead))
    results = []
    for (k,name),items in data.items():
        assert len(items)==420
        for group in ['all']+q.TAGS:
            g = [r for r in items if group=='all' or r[0]==group]
            _,_,n,m,r,w,c,s,d,st = list(zip(*g))
            changes = {(t,i) for t,i,_,_,_,_,_,saving,_,_ in g if saving}
            out = dict(allow=k,method=name,group=group,n=sum(n),direct=sum(n)-sum(r),
                       misses=sum(m),reviews=sum(r),width_milli=sum(w),cost_milli=sum(c),
                       saving_milli=sum(s),extra_direct=sum(d),cheaper=sum(v>0 for v in s),
                       cheaper_series=len(changes),over_review=sum(v>1000*u for u,v in zip(n,c)),
                       stopped=sum(st),silent=sum(u==v for u,v in zip(n,r)),
                       above_tenth=sum(10*z>u-v for u,v,z in zip(n,r,m)))
            results.append(out)
            if group=='all':
                print(*out.values())
    with (q.ROOT/'dominance.csv').open('w') as f:
        w = csv.DictWriter(f,fieldnames=results[0],lineterminator='\n')
        w.writeheader()
        w.writerows(results)


if __name__=='__main__':
    check()
    print('stress',cases())
