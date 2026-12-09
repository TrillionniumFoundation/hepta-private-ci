"""Exact finite-support value of information, with a second independent enumeration of all oracle identities."""
import collections,itertools,json,sys
from pathlib import Path
from game import digest,open_value,probe,save
from functions import run
w=Path(sys.argv[1]);basis=open_value(w/'FROZEN-ELITES.json')['initial_task_policy']
panels={};operations=0
for stage in ('dev1','dev2','heldout'):
    records=[];sums={}
    for ident,case in open_value(w/stage/'public/WORLDS.json').items():
        u=[];fam=case['family'];hh=case['named']
        for arg in case['probes']:
            actual=[run(fam,h,arg) for h in hh];query=[run(fam,h,case['query']) for h in hh];operations+=2*len(hh)
            right=0
            for i in range(len(hh)):
                survivors=[j for j,x in enumerate(actual) if x==actual[i]]
                best=max(survivors,key=lambda j:sum(query[z]==query[j] for z in survivors))
                right+=query[best]==query[i]
            u.append(right)
        assert u==[r[-1] for r in case['features']]
        j=probe(basis,case);delta=max(u)-u[j];subset='eval' if '-eval-' in ident else 'calibration'
        for label in [fam+'/'+subset,fam+'/all']:
            counter=sums.setdefault(label,collections.Counter());counter.update(worlds=1,base=u[j],upper=max(u),potential=int(delta>0),regret_fifths=delta)
        records.append(dict(id=ident,probe_values_of_five=u,initial=j))
    panels[stage]=dict(aggregates=sums,per_world=records)
print('CERTIFICATE',save(w/'EXACT-OPPORTUNITY.json',dict(actual_independent_function_calls=operations,stages=panels)),operations)
