"""Seal a label-free, development-only selection before generating new worlds."""
from base import *

NAMES=('grown','trade1','ports','escape','chains')
def plan():
    table={}
    for name in NAMES:
        obj=read3(name+'.json')
        assert obj['hit']==sum(m>0 for m in obj['masks'])
        table[name]=dict(hit=obj['hit'],max_l2=max(r['archive']['l2'] for r in obj['parts']),
                         digest=tag(obj))
    winner=min(table,key=lambda k:(-table[k]['hit'],table[k]['max_l2'],k))
    original=read3('catalog3.json')
    prior=[original['order'][j] for j in original['table'][-1]['example']]
    return dict(table=table,winner=winner,prior=prior,catalog=tag(original),seed=SEED,n=N_HOLD,
              four=digest(CORES/'four.json'),protocol=digest(HERE_3/'PROTOCOL.md'),
              source={n:digest(HERE_3/n) for n in ('base.py','freeze3.py','fresh.py')})

if __name__=='__main__':
    tasks,_=data()
    for name in NAMES:
        actual=evidence(tasks,vectors(name))
        assert actual==read3(name+'.json')
    study=plan()
    print(study,flush=True)
    write3('frozen.json',study,sys.argv[1])
