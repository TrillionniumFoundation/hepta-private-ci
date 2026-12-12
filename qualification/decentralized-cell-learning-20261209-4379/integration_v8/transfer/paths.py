"""Post-hoc constructive recovery. No class labels in graph decoding."""
from pathlib import Path
import json,math,itertools,hashlib
from collections import Counter
import numpy as np
import repair,codebook
from threadpoolctl import threadpool_limits

root=Path(__file__).resolve().parent
read=lambda f:json.loads((root/f).read_bytes())
sha=lambda f:hashlib.sha256((root/f).read_bytes()).hexdigest()
groups=range(6)
pair=lambda a,b:tuple(sorted((a,b)))
edges=list(itertools.combinations(groups,2))
orders=list(itertools.permutations(range(4)))
identity=orders[0]
def step(a,b):return tuple(a[j] for j in b)
def inv(a):return tuple(a.index(j) for j in range(4))
def graph(maps):
    assert all(step(maps[i,j],maps[j,i])==identity for i,j in edges)
    reports=[]
    chosen=[]
    for start in groups:
        rel=[]
        for target in groups:
            if start==target:rel.append(identity);continue
            paths=[(start,target)]+[(start,via,target) for via in groups if via not in (start,target)]
            opinions=[]
            spans=[]
            for path in paths:
                op=identity
                span=[]
                for s,t in zip(path,path[1:]):
                    op=step(op,maps[s,t])
                    span.append(pair(s,t))
                assert not set(span).intersection(e for part in spans for e in part)
                spans.append(set(span));opinions.append(op)
            assert len(opinions)==5
            majority,count=Counter(opinions).most_common(1)[0]
            assert count>=3
            checks=0
            for b in range(3):
                for changed in itertools.combinations(edges,b):
                    assert sum(not span.intersection(changed) for span in spans)>=3
                    checks+=1
            assert checks==121
            rel.append(majority)
            reports.append(dict(root=start,target=target,path_opinions=[orders.index(w) for w in opinions],
                                strict_majority=orders.index(majority),support=count,edge_sets=checks))
        chosen.append(rel)
    assert all(step(chosen[0][a],chosen[a][b])==chosen[0][b] for a,b in itertools.permutations(groups,2))
    differences=[(i,j) for i,j in edges if maps[i,j]!=chosen[i][j]]
    assert len(differences)==2
    return dict(relative_to_zero=[orders.index(w) for w in chosen[0]],transport_edges=15,paths_used_for_one_reference=25,
                distinct_compositions_for_one_reference=20,ordered_pairs_tested=30,
                reports=reports,discrepant_undirected_edges=differences,
                worst_observed_support=min(x['support'] for x in reports),
                all_reference_orders_agree=True,fault_sets_per_ordered_pair=121)
def local_double():
    # Direct hard 3/5 voting over other training groups, unchanged labels and features.
    A,J,U,D,truth,te,tr,rows=repair.start(root)
    gclean=np.array([codebook.which[truth[i*4:i*4+4]] for i in groups])
    op=np.full((6,6,256),-1,dtype=np.int16)
    for g,s in itertools.permutations(groups,2):
        for j,a in enumerate(codebook.assignments):
            op[g,s,j]=codebook.ballot(A[g][s],a)[0]
    per=[]
    for a,b in edges:
        d=255**2
        labels=np.tile(gclean,(d,1))
        labels[:,a]=np.repeat(np.flatnonzero(np.arange(256)!=gclean[a]),255)
        labels[:,b]=np.tile(np.flatnonzero(np.arange(256)!=gclean[b]),255)
        rec=np.full_like(labels,-1)
        for g in groups:
            votes=np.array([op[g,s,labels[:,s]] for s in groups if g!=s])
            for j in range(5):
                enough=(votes[j]>=0)&((votes==votes[j]).sum(0)>=3)
                rec[enough,g]=votes[j,enough]
        ok=int((rec==gclean).all(1).sum())
        denied=int((rec==-1).any(1).sum())
        per.append(dict(donors=[a,b],n=d,restored=ok,rejected=denied,wrong_accept=d-ok-denied))
    sums={k:sum(x[k] for x in per) for k in ('n','restored','rejected','wrong_accept')}
    assert sums['n']==975375
    print('3/5 local double',sums)
    return dict(all=sums,by_pair=per)
def main():
    maps={(x['donor'],x['target']):tuple(x['assignment']) for x in read('ALIGNMENT.json')['ordered_transfers']}
    result=graph(maps)
    assert result['relative_to_zero']==read('SYNC.json')['quotient']['canonical_candidate']
    print({k:v for k,v in result.items() if k!='reports'})
    out=dict(source=sha('paths.py'),status='post hoc development',label_free_recovery=result,
             same_global_codeword_as_exhaustive=True,uncorrected_three_of_five=local_double())
    with (root/'PATHS.json').open('x') as f:json.dump(out,f,indent=2)
if __name__=='__main__':
    with threadpool_limits(limits=1):main()
