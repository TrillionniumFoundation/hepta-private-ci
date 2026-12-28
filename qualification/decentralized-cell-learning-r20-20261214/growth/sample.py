"""Feasible coverage from training inputs only."""
from pathlib import Path
import sys
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D.parent/'views'))
from sweeps import d,alias,isolate,Corpus,endpoints,np,ALL,Counter,json
SEEDS=(19,37,53,71,83)
def eligible(corpus,tr,fold,seed):
    now=corpus.masks[2][0]
    seen,bags=set(),{}
    rng=np.random.default_rng([seed,fold])
    for v in rng.permutation(tr):
        keys=(('p',d.prefix[v]),('a',alias[v]),('b',now[v]))
        if any(k in seen for k in keys):continue
        seen.update(keys)
        bags.setdefault(d.owner[v],{}).setdefault(d.source[v],[]).append(int(v))
    order=rng.permutation(sorted(bags))
    ids=[i for i in order if len(bags[i])==3]
    return [(i,bags[i],min(map(len,bags[i].values()))) for i in ids]
def splits(tau):
    starts=endpoints(tau)
    c=Corpus(tau)
    for mode,f,tr,te in c.splits():
        if mode!='purge':continue
        a=isolate(c,starts,tr,te)
        for seed in SEEDS:yield c,f,te,seed,eligible(c,a,f,seed)
if __name__=='__main__':
    sizes=np.array([[sum(n>=k for _,_,n in bags) for k in (2,4,8)] for *_,bags in splits(Path(sys.argv[1]))])
    print(sizes.min(0),sizes.max(0))
