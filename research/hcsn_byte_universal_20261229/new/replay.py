"""Post-scoring sensitivity from raw paired arrays, without changing any gate."""
from pathlib import Path
from hashlib import sha256
from statistics import fmean
from collections import defaultdict
import math,json,sys

FROZEN='1f1531b4cf28afd88a5dad06461a0653c281137ab88f7210157e94d31dbaf5bd'
D=Path(__file__).resolve().parent


def require(value):
    if not value:raise ValueError('inconsistent result')


def run():
    require(sha256((D.parent/'SHA256SUMS').read_bytes()).hexdigest()==FROZEN)
    expected=json.loads((D/'JUDGED.json').read_bytes())
    paths=json.loads((D/'INDEX.json').read_bytes())
    labels=expected['arms']
    require(labels[-2:]==['pair','native'] and len(paths['files'])==40)
    groups=[]
    table=defaultdict(list)
    for i,r in enumerate(paths['files']):
        b=(D/f'{i:02d}.json').read_bytes()
        require(sha256(b).hexdigest()==r['sha256'])
        v=json.loads(b)
        require(r['source']==v['source'] and labels==v['arms'])
        groups.append(v['source']['group'])
        table['whole'].append([v['whole']])
        for k,x in v['lags'].items():
            require(len(x)==16)
            table[k].append([[fmean(z[j][a] for z in x) for a in range(len(labels))] for j in range(3)])
    nset=set(groups)
    changes=[]
    terms={}
    decisions={}
    for view in ('language','script'):
        gains={}
        for k,t in table.items():
            by_doc=t
            if view=='script':
                by_doc=[]
                for s in sorted(nset):
                    part=[row for row,x in zip(t,groups) if x==s]
                    by_doc.append([[fmean(r[j][a] for r in part) for a in range(len(labels))]
                                   for j in range(len(t[0]))])
            mean=[fmean(r[0][j] for r in by_doc) for j in range(len(labels))]
            require(max(abs(mean[j]-expected[view]['loss'][k][a]) for j,a in enumerate(labels))<2.e-13)
            ids=[0,1,2,5,8,9,10]
            chain={labels[l]+'_'+labels[h]:mean[l]-mean[h] for l,h in zip(ids,ids[1:])}
            require(abs(sum(chain.values())-(mean[0]-mean[-2]))<1.e-13)
            terms[view+'_'+k]=chain
            gains[k]={}
            for name,ref in expected[view]['gain'][k].items():
                def difference(row,arm):
                    if name in ('wrong','absent'):
                        return row[1 if name=='wrong' else 2][arm]-row[0][arm]
                    return row[0][labels.index(name)]-row[0][arm]
                d=[difference(x,-2) for x in by_doc]
                q=[difference(x,-1) for x in by_doc]
                avg=fmean(d)
                wins=sum(z>0 for z in d)
                require(abs(avg-ref['mean'])<2.e-13 and wins==ref['positive'])
                if (fmean(q)>0 and 2*sum(z>0 for z in q)>len(q))!=ref['passed']:
                    changes.append([view,k,name])
                leave=[fmean(d[:i]+d[i+1:]) for i in range(len(d))]
                gains[k][name]=dict(min_leave_one=min(leave),max_leave_one=max(leave),
                    n_flip=sum((u>0)!=(v>0) for u,v in zip(d,q)),quantized=fmean(q))
        decisions[view]=gains
    return dict(frozen=FROZEN,groups=len(nset),terms=terms,posthoc=decisions,changed_decisions=changes)


if __name__=='__main__':
    print(json.dumps(run(),indent=2,allow_nan=False))
