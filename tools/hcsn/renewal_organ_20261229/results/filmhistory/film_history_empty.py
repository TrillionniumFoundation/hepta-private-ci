"""Check the only-empty no-op with a finite witness, no graph or test access."""
from pathlib import Path
from itertools import permutations
import json,sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from film_history_witness import build,require
from film_history_residual import from_witness

def audit(folder,train,pairs):
    w,cohort,model,hist,snap=build(folder,train,pairs,True)
    import film_adapt as ad
    layer=from_witness(w,cohort)
    programs=set(model.exact.values())
    heads=sorted(set(q[0] for q in programs))
    q=w.path
    domains=[frozenset(h for j,h in enumerate(heads) if mask>>j&1)
             for mask in range(1<<len(heads))]
    empty=trials=0
    for allowed in domains:
        if q[0] not in allowed:continue
        available=[p for p in programs if p[0] in allowed]
        require(len(available)>=1,'program absent')
        for chosen in [None]+sorted(programs):
            for previous in available:
                after=chosen if chosen and chosen[0] in allowed else previous
                empty+=int(after is None)
                trials+=1
    require(empty==0,'nonempty status')
    from film_roles import features,masks
    words=set(permutations(layer.ordered))
    forms=[' '.join(x) for x in sorted(words) if (0,x) not in w.protected]
    require(len(forms)==23,'atom count')
    model.score({masks(features(t),p) for t in forms for p,_ in model.rows})
    checked=0
    for t in forms:
        require(t not in model.exact and not any(k in snap[-1] for k in ad.keys(t)),'training atom')
        rank=model.rank(t)['pulse']
        require(set(rank)==programs and len(rank)==49,'ranking')
        for allowed in domains:
            prior=model.parse(t,allowed)['pulse']
            require(layer.gate(t,allowed,prior,'bag',True)==prior,'empty-only intervention')
            checked+=1
    return dict(heads=len(heads),domains=len(domains),selector_cases=trials,
            selector_nonempty_to_empty=empty,generated_permutations=len(forms),
            synthetic_contexts=checked,synthetic_interventions=0)

if __name__=='__main__':
    print(json.dumps(audit(*sys.argv[1:]),sort_keys=True,indent=2))
