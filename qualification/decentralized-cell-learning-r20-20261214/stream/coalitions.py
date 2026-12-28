"""Post-hoc source accounting for the checked Q24 model. Offline, no payment or authorization."""
from distill import Reduced
from evaluate import read,offline,summarize
from source_data import *
from live import Mirror
from node import fit
from itertools import permutations
from fractions import Fraction
import argparse

def weights(tables,name):
    marginals=[[] for _ in range(4)]
    for order in permutations(range(4)):
        mask=0
        for j in order:
            before=tables[str(mask)][name]
            mask|=1<<j
            marginals[j].append(tables[str(mask)][name]-before)
    q=[Fraction(sum(v),24) for v in marginals]
    assert sum(q)==tables['15'][name]-tables['0'][name]
    return [dict(average=str(v),lo=min(ds),hi=max(ds),
                 remove=tables['15'][name]-tables[str(15^(1<<i))][name])
            for i,(v,ds) in enumerate(zip(q,marginals))]

def experiment(repo):
    s,x,xt,groups,shards=dataset(repo)
    panel={}
    for mode in ('all','won','distilled'):
        raw=read(mode)
        source=Reduced(s,shards) if mode=='distilled' else shards
        moments=[]
        for j in range(4):
            m=Mirror()
            for i,z in enumerate(x):
                rows=[r for r in source[j,i] if mode=='all' or r['ok']]
                if rows:m.add((j,i),events(z,rows)[0])
            moments.append(m.stats)
        full=sum(moments)
        stats={str(k):sum((a for j,a in enumerate(moments) if k&(1<<j)),np.zeros_like(full)) for k in range(16)}
        stats.update({f'duplicate_{j}':full+a for j,a in enumerate(moments)})
        stats['duplicate_all']=full*2
        models={}
        for name,a in stats.items():
            if not a[61,61]:
                models[name]=['0'*14]*len(xt)
                continue
            w=fit(a)
            models[name]=[vector(((matrix(z)@w.T).argmax(1)==1).astype(int)) for z in xt]
            if name=='15' or name in ('14','13','11','7'):
                ref=raw['full'] if name=='15' else raw['audit']['sources'][(15-int(name)).bit_length()-1]['cut']
                assert bound(r14_digest(w))==ref['model'] and models[name]==ref['pred']
        outcomes=[]
        for i,z in enumerate(xt):
            plans={k:v[i] for k,v in models.items()}
            result,_=offline(s,s.groups['test'][i],z,plans)
            outcomes.append(result)
        table=summarize(outcomes)['policies']
        for k in ('none','manual','fixed'):table.pop(k)
        for k,v in table.items():
            v['plan_changes_vs_full']=sum(a!=b for a,b in zip(models[k],models['15']))
            v['episodes']=int(stats[k][61,61]//14)
        panel[mode]=dict(table=table,order_average={k:weights(table,k) for k in ('success','exact_success','extra')})
    return panel

if __name__=='__main__':
    if not __debug__:raise RuntimeError('enable assertions')
    p=argparse.ArgumentParser()
    p.add_argument('--repo',required=True,type=Path)
    p.add_argument('--verify',action='store_true')
    args=p.parse_args()
    data=experiment(args.repo)
    if args.verify:
        assert data==json.loads((HERE/'coalitions.json').read_text())
        print('verified source coalitions, duplicate controls and all 24 order averages')
    else:print(json.dumps(data,sort_keys=True,separators=(',',':')))
