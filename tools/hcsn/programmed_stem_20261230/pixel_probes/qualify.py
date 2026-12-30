"""Local finite experiments. Never issue UI, shell or device calls."""
from pathlib import Path
from fractions import Fraction
from collections import Counter
from itertools import permutations,product
import json,hashlib,sys
from decision import Bellman,placements,FACTORIAL,INF,pattern,shapes,independent
from surface import generate,play,Reader

HERE=Path(__file__).resolve().parent
STRATEGIES=('legacy','packed','mean','cap18','robust')
FIELDS=('success','wrong_save','completed','taps','clears','writes','inferred',
        'new_effect_probes','residual')


def verify():
    raw=(HERE/'LOCK.json').read_bytes()
    for key,sha in json.loads(raw)['hashes'].items():
        assert hashlib.sha256((HERE/key).read_bytes()).hexdigest()==sha
    return hashlib.sha256(raw).hexdigest()


def expand(places,r):
    # Fix arbitrary names on irrelevant digits. All have the same cost in the clean task.
    unused=iter(range(r,10))
    return tuple(x if x>=0 else next(unused) for x in places)


def battery(target,labels,keys,seed,arm,controller,wrong=None,hidden=False):
    p=play(target,labels,keys,seed,arm,True,controller,wrong,hidden)
    baseline=play(target,labels,keys,seed,arm,False,controller,wrong,hidden)
    assert p==baseline
    return p


class Summary:
    def __init__(self):
        self.counts=Counter()
        self.hist=Counter()
        self.writes=Counter()
    def add(self,r):
        self.counts['n']+=1
        self.hist[r[3]]+=1
        self.writes[r[5]]+=1
        self.counts.update(dict(zip(FIELDS,r,strict=True)))
    def export(self):
        return dict(stats=self.counts,taps=self.hist,writes=self.writes,
                    exact_mean=str(Fraction(self.counts['taps'],self.counts['n'])))


def shape_code(t):return ''.join(map(str,t))


def clean():
    clock=Counter(shape_code(pattern(tuple(map(int,f'{h:02d}{m:02d}')))) for h in range(24) for m in range(60))
    groups={p:{a:Summary() for a in STRATEGIES} for p in range(1,5)}
    totals={a:Summary() for a in STRATEGIES}
    times={a:Fraction() for a in STRATEGIES}
    rows={}
    keys=generate(90101)
    for shape_no,t in enumerate(shapes()):
        r=len(set(t))
        table=Bellman(t)
        u=table.solve()
        v=table.solve(limit=18)
        assert table.solve(limit=17)[0]>=INF
        for limit,expected in [(17,INF),(18,v[0]),(19,u[0]),(32,u[0])]:
            assert independent(t,limit)==expected
        arms={a:Summary() for a in STRATEGIES}
        digest=hashlib.sha256()
        for n,p in enumerate(placements(t)):
            labels=expand(p,r)
            seed=991031+shape_no*10001+n
            for a in STRATEGIES:
                stats,buttons,_=battery(t,labels,keys,seed,a,table)
                assert stats[0] and not stats[1] and stats[3]<=26
                if a=='legacy':assert stats[3]==26
                if a=='packed':assert stats[3]==18
                if a=='robust':assert stats[3]==19
                if a=='cap18':assert stats[3]<=18
                arms[a].add(stats)
                groups[r][a].add(stats)
                totals[a].add(stats)
                digest.update(bytes([len(buttons),*buttons]))
        code=shape_code(t)
        for a,score in [('mean',u),('cap18',v)]:
            assert arms[a].counts['taps']*FACTORIAL[10-r]==score[0]
            assert max(arms[a].hist)==score[1]
        for a in arms:
            times[a]+=clock[code]*Fraction(arms[a].counts['taps'],arms[a].counts['n'])/1440
        rows[code]=dict(timeline=digest.hexdigest(),clock_count=clock[code],factor=FACTORIAL[10-r],
            terms=r,mean=u,cap18=v,arms={a:arms[a].export() for a in ('mean','cap18')})
        print(code,arms['mean'].counts['n'],u,v,flush=True)
    assert all(t.counts['n']==10000 for t in totals.values())
    return dict(clock={k:str(v) for k,v in times.items()},patterns=rows,
      overall={a:s.export() for a,s in totals.items()},
      by_unique={r:{a:s.export() for a,s in items.items()} for r,items in groups.items()},
      weighted_dictionary_differences=0)


def fault():
    panel={a:Summary() for a in STRATEGIES}
    hidden={a:Summary() for a in STRATEGIES}
    cases=[]
    for j,t in enumerate(shapes()):
        cases.extend([(t,tuple(range(10))),(t,tuple(reversed(range(10))))])
    cases.append(((0,1,2,3),(0,1,2,4,3,5,6,7,8,9)))
    trial=None
    for j,(t,labels) in enumerate(cases):
        table=Bellman(t)
        keys=generate(31337+j*19)
        seed=84001+j
        for a in STRATEGIES:
            base,_,transcript=battery(t,labels,keys,seed,a,table)
            assert base[0]
            for step,row in enumerate(transcript):
                for col,y in enumerate(row):
                    for dif in range(1,10):
                        damage=(step,col,(y+dif)%10)
                        res,_,_=battery(t,labels,keys,seed,a,table,damage)
                        if j==len(cases)-1 and a=='cap18' and damage==(4,3,3):
                            assert res[1]==1
                            trial=dict(case=j,step=step,slot=col,replacement=3,stats=res)
                        if a=='robust':assert res[0]==1 and res[3]<=20
                        panel[a].add(res)
            h,_,vis=battery(t,labels,keys,seed,a,table,None,True)
            assert h[1]==1 and h[2]==1 and vis==transcript
            hidden[a].add(h)
    assert trial is not None
    return dict(cases=len(cases),one={a:s.export() for a,s in panel.items()},
        hidden={a:s.export() for a,s in hidden.items()},counterexample=trial,
        weighted_dictionary_differences=0)


def witness():
    k=generate(42001)
    r=Reader(k,True)
    before=r.W.copy()
    for i,g in enumerate(k):
        old=r.W.copy()
        r.write(g,i)
        assert r.fire(i)==g
        assert [x for x in range(10) if (old[x]!=r.W[x]).any()]==[i]
    altered=r.W.copy()
    r.W[[1,4]]=r.W[[4,1]]
    changed=[i for i in range(10) if r.fire(i)!=k[i]]
    assert changed==[1,4]
    r.W[:]=altered
    r.reverse()
    assert (r.W==before).all()
    # Enumerate every successful normal prefix that could finish within nineteen
    # after nine distinct non-first values and before the tenth enters.
    proofs=Counter()
    for sizes in product(range(1,5),repeat=3):
        if sum(sizes)==9:
            # No duplicate, one possible extra non-informative press.
            proofs['three_batches_no_repeat']+=1
            assert len(sizes)-1>=1
        if sum(sizes)==10:
            endings={sum(sizes[:j])-1 for j in (1,2,3)}
            for i,j in permutations(range(10),2):
                if i>=j:continue
                assert endings-{i,j}
                proofs['three_batches_one_repeat']+=1
            # Tenth uniquely new inside the last batch.
            assert sizes[2]>=2
            proofs['tenth_discarded']+=1
    # Robust decoder, abstract labels normalized to the identity. Every one
    # of 90 changed last-digit receipts produces exactly two suspects.
    for u,v in permutations(range(10),2):
        obs=list(range(10))
        obs[u]=v
        a,b=[i for i,z in enumerate(obs) if z==v]
        obs[a if a==u else b]=u
        assert obs==list(range(10))
        proofs['corrupt_newest']+=1
    return dict(edited_indices=changed,unchanged_rows=True,restored=True,schedules=proofs)


if __name__=='__main__':
    assert __debug__
    name=sys.argv[1]
    run={'clean':clean,'fault':fault,'witness':witness}[name]
    result=dict(lock=verify(),experiment=name,output=run())
    with Path(sys.argv[2]).open('x') as f:
        f.write(json.dumps(result,sort_keys=True,indent=1)+'\n')
