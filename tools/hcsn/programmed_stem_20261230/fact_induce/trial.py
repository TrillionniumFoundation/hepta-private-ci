"""Evidence only until each trial is finished. Post-trial target access is confined to scoring."""
from pathlib import Path
from collections import Counter
from itertools import product,combinations
import hashlib,json,sys
import numpy as np
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from induction import Inducer,TOKENS,probes,alphabet,ensure,PAIRS
from environment import World,worlds
import direct


def digest(x):
    return hashlib.sha256(json.dumps(x,separators=(',',':'),sort_keys=True).encode()).hexdigest()


def verify():
    b=(HERE/'LOCK.json').read_bytes()
    for n,h in json.loads(b)['hashes'].items():
        ensure(hashlib.sha256((HERE/n).read_bytes()).hexdigest()==h)
    return hashlib.sha256(b).hexdigest()


def enroll(reader,receipts):
    for i,(probe,reply) in enumerate(receipts):
        reader.observe(reader.version,i,probe,reply)


def select(reader,act,mode,cap=99):
    used=set()
    transcript=[]
    while len(used)<cap:
        q=reader.planner(mode,used)
        if q is None:break
        used.add(q)
        y=act(q)
        reader.observe(reader.version,len(transcript),q,y)
        transcript.append((q,y))
    return transcript


def materialize(learner):
    return dict(terms=learner.W.tolist(),identified=learner.certain.tolist(),
            n=learner.k,first=learner.S.tolist(),second=learner.G.tolist())


def vocabulary():
    # Use all ordered words, not just distinct count vectors.
    seqs=[q for length in (3,4,5) for q in product(range(4),repeat=length)]
    rows=[tuple(q.count(i) for i in range(4)) for q in seqs]
    first={}
    for q,key in zip(seqs,rows):first.setdefault(key,q)
    return seqs,np.array(rows,np.int64),first


WORDS,X,REP=vocabulary()


def trace(learner,records):
    possibilities=direct.fit(records,learner.budget,learner.free)
    compare={tuple(m[i] for i in range(4)) for m in possibilities}
    active={tuple(tuple(int(j) for j in item) for item in h)
            for h in learner.H[learner.live.astype(bool)]}
    ensure(compare==active)
    ok,out,extra=learner.batch(X)
    # Same multiset -> same additive prediction. Check all 111 count vectors
    # against the direct rule. The ordered test scores below retain all 1344 rows.
    direct_ans={k:direct.predict(possibilities,q) for k,q in REP.items()}
    expected=[direct_ans[tuple(k)] for k in X.tolist()]
    target_mask=np.array([v is not None for v in expected])
    target_value=np.array([(0,0) if v is None else v for v in expected],np.int64)
    ensure(np.array_equal(target_mask,ok) and np.array_equal(target_value,out))
    return ok,out,extra


def judged(learner,records,world):
    # Finish predictions and direct comparator before any scoring target is read.
    ok,out,extra=trace(learner,records)
    targets=np.asarray([world.score_target(word) for word in WORDS],np.int64)
    good=ok & (out==targets).all(1)
    bad=ok & ~good
    return dict(n=len(WORDS),accepted=int(ok.sum()),correct=int(good.sum()),
         wrong=int(bad.sum()),refused=int((~ok).sum()),moment_only=int(extra.sum()),
         identified=int(learner.certain.sum()),remaining=learner.k,probes=len(records))


class Report:
    def __init__(self):
        self.stats=Counter()
        self.distributions={k:Counter() for k in ('probes','remaining','identified','correct','wrong')}
        self.audits=[]
        self.worst=len(WORDS)

    def record(self,m,receipts,world):
        data=judged(m,receipts,world)
        self.audits.append(digest([receipts,materialize(m),data]))
        self.stats['runs']+=1
        self.stats['all_terms']+=int(data['identified']==4)
        self.stats['empty']+=int(m.k==0)
        self.stats.update(data)
        for key,freq in self.distributions.items():freq[data[key]]+=1
        self.worst=min(self.worst,data['correct'])

    def export(self):
        # Zero erroneous releases and >=99% correct per run, every sense row
        # identified. Any refusal counts against the threshold.
        gate=(self.stats['wrong']==0 and self.worst*100>=99*len(WORDS)
              and self.stats['runs']==self.stats['all_terms'])
        return dict(summary=self.stats,worst_correct=self.worst,strict=gate,
             histogram=self.distributions,ledger=digest(self.audits),disagreement=0)


def clean():
    results={}
    for name,mode,kind,free in [
        ('prior','position','none',False),('first_two','position','first_two',False),
        ('position_active','position','greedy',False),('hit_active','hit','greedy',False),
        ('position_active_two','position','limited_two',False),('hit_active_six','hit','limited_six',False),
        ('hit_first_six','hit','first_six',False),('radius_active','radius','greedy',False),
        ('free_position','position','greedy',True),('free_hit','hit','greedy',True)]:
        report=Report()
        for senses in worlds(free):
            m=Inducer(free=free)
            env=World(senses)
            if kind in ('greedy','limited_two','limited_six'):
                records=select(m,env.act,mode,{'greedy':99,'limited_two':2,'limited_six':6}[kind])
            else:
                budget={'none':0,'first_two':2,'first_six':6}[kind]
                records=[(q,env.act(q)) for q in probes(mode)[:budget]]
                enroll(m,records)
            ensure(env.calls==len(records))
            report.record(m,records,env)
        results[name]=report.export()
        print(name,results[name]['summary'],flush=True)
    return results


def corruptions(entries):
    yield entries
    for i,(query,answer) in enumerate(entries):
        for alt in alphabet(query):
            if alt!=answer:
                yield entries[:i]+[(query,alt)]+entries[i+1:]


def noisy():
    out={}
    for mode,r,b in [('position',1,0),('position',1,1),('position',2,1),('hit',1,1)]:
        report=Report()
        for senses in worlds():
            env=World(senses)
            truthful=[(q,env.act(q)) for q in probes(mode) for _ in range(r)]
            # Exhaust every single in-alphabet replacement as well as no corruption.
            for observed in corruptions(truthful):
                m=Inducer(b)
                enroll(m,observed)
                report.record(m,observed,env)
        name=f'{mode}_r{r}_b{b}'
        out[name]=report.export()
        print(name,out[name]['summary'],flush=True)
    return out


def design():
    data={}
    for mode in ('position','hit','radius'):
        qs=probes(mode)
        codes=[]
        for w in worlds():
            env=World(w)
            codes.append(tuple(env.act(q) for q in qs))
        hist=Counter(sum(a!=b for a,b in zip(u,v)) for u,v in combinations(codes,2))
        info=dict(actions=len(qs),classes=len(set(codes)),min_separation=min(hist),
                  distances=hist)
        if mode=='position':
            info['subset_classes']={r:Counter(len({tuple(code[i] for i in ss)
                    for code in codes}) for ss in combinations(range(len(qs)),r))
                    for r in range(7)}
        data[mode]=info
    return data


if __name__=='__main__':
    record=dict(lock=verify(),words=len(WORDS),count_classes=len(REP),design=design(),
            clean=clean(),noisy=noisy())
    with Path(sys.argv[1]).open('x') as out:
        out.write(json.dumps(record,sort_keys=True,indent=1)+'\n')
