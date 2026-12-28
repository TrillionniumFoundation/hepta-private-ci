"""Rank-pair accounting using stored floating coefficients as a capacity ceiling."""
import csv
import train as m
from data import *


def run():
    cases=list(csv.DictReader((HERE/'folds.csv').open()))
    prior=json.loads((HERE/'scores.json').read_bytes())
    output={}
    for t,label in enumerate(DOMAIN):
        output[label]={}
        for budget in m.BUDGETS:
            v=np.zeros((15,len(m.SEEDS),N,4))
            for f,tr,te in folds():
                for j,seed in enumerate(m.SEEDS):
                    rng=np.random.default_rng(seed+9973*f+53*t)
                    ids=np.unique(owner[tr[t]])
                    rng.shuffle(ids)
                    local=tr[t][np.isin(owner[tr[t]],ids if budget=='full' else ids[:budget])]
                    assert len(local)==int(next(x for x in cases if x['target']==label and
                        int(x['fold'])==f and int(x['seed'])==seed and x['budget']==str(budget))['rows'])
                    for i,train in [(t,local),(1-t,tr[1-t])]:
                        h=m.Local(train)
                        for r in range(1,15):
                            v[r,j,te[i]]=m.scores(X[te[i]]@h.rank(r),te[i])
            values={r:[m.measure(z[domain==d]) for d in (t,1-t)]
                    for r,z in enumerate(v.mean(1)) if r}
            tested=prior[label][str(budget)]['metrics']
            for r in m.RANKS:
                assert values[r]==[tested['split'+str(r)][field] for field in ('target','donor')]
            checks={}
            for r in m.RANKS:
                ceiling=116*r//89
                shared=tested['shared'+str(r)]
                pairs=[]
                for a in range(1,ceiling):
                    for b in range(1,ceiling-a+1):
                        if all(values[k][i][metric]>=shared[key][metric]
                               for i,(k,key) in enumerate([(a,'target'),(b,'donor')])
                               for metric in (0,3)):
                            pairs.append([a,b])
                checks[r]=dict(max_total_rank=ceiling,feasible_both=pairs)
            output[label][str(budget)]=dict(independent=values,checks=checks)
    output['storage_sha256']=m.sha((HERE/'storage.md').read_bytes())
    return json.dumps(output,sort_keys=True,separators=(',',':'))+'\n'


if __name__=='__main__':
    if not __debug__:raise RuntimeError('enable assertions')
    result=run()
    path=HERE/'storage.json'
    if '--write' in sys.argv:path.write_text(result)
    else:assert path.read_text()==result
    print('verified independent storage envelopes at ranks 4, 8, 12')
