"""Frozen transfer test. Recompute votes by direct permutation enumeration."""
from pathlib import Path
import json,hashlib,itertools
import numpy as np
from threadpoolctl import threadpool_limits
import blocks,repair,codebook

root=Path(__file__).resolve().parent
read=lambda f:json.loads((root/f).read_bytes())
action=codebook.assignments
index=codebook.which
groups=range(6)
def main():
    protocol=read('PROTOCOL.json')
    for name,h in protocol['dependencies'].items():
        assert blocks.sha((root/name).read_bytes())==h
    prior=read('PRIOR_KEYS.json')
    assert blocks.sha(''.join(sorted(prior)).encode())==protocol['prior_keyset_sha256']
    assert len(set(prior))==protocol['prior_distinct']==96
    assert len(set(prior)&set(r['key'] for r in read('PANEL.json')))==0
    A,J,U,D,truth,te,tr,rows=repair.start(root)
    clean=np.array([index[truth[g*4:g*4+4]] for g in groups])
    op=np.full((6,6,256),-1,dtype=np.int16)
    maps={}
    table=[]
    for s,g in itertools.permutations(groups,2):
        for c,labels in enumerate(action):
            b,gap=codebook.ballot(A[g][s],labels)
            op[g,s,c]=b
        ref,d=codebook.ballot(A[g][s],(0,1,2,3))
        rel=None if ref<0 else action[ref]
        maps[s,g]=rel
        for order in codebook.choices:
            assert op[g,s,index[order]]==(-1 if rel is None else index[tuple(order[i] for i in rel)])
        _,d0=codebook.ballot(A[g][s],action[clean[s]])
        assert d0==d
        table.append(dict(donor=s,target=g,unique=rel is not None,assignment=rel,margin=d/J,
                          correct=int(op[g,s,clean[s]])==int(clean[g]),within_language=s%2==g%2))
    def apply(s,g,p):
        return None if p is None or maps[s,g] is None else tuple(p[j] for j in maps[s,g])
    ref=(0,1,2,3)
    inverses=[(s,g) for s,g in itertools.combinations(groups,2) if apply(g,s,apply(s,g,ref))!=ref]
    nodes=[ref]+[maps[0,g] for g in range(1,6)]
    inconsistent=[(s,g) for s,g in itertools.permutations(groups,2) if nodes[s] is None or nodes[g] is None or apply(s,g,nodes[s])!=nodes[g]]
    supplied=np.tile(clean,(1531,1))
    for s in groups:
        supplied[1+s*255:1+(s+1)*255,s]=[z for z in range(256) if z!=clean[s]]
    reconstructed=np.full_like(supplied,-1)
    support=np.zeros((1531,6),dtype=int)
    for g in groups:
        ballots=np.array([op[g,s,supplied[:,s]] for s in groups if s!=g]).T
        support[:,g]=(ballots==clean[g]).sum(1)
        for pos in range(5):
            z=ballots[:,pos]
            enough=(z>=0)&((ballots==z[:,None]).sum(1)>=3)
            reconstructed[enough,g]=z[enough]
    flags=(support[0]>=4)
    assert np.array_equal(flags,(reconstructed==clean).all(0))
    assert np.array_equal(support.min(0),np.maximum(0,support[0]-1))
    corrected=(reconstructed==clean).all(1)
    denied=(reconstructed==-1).any(1)
    wrong=~(corrected|denied)
    score=read('REPAIR.json')['cases']['vote']
    assert int(corrected[1:].sum())==score['unique_errors_restored']
    assert int(denied.sum())+5*int(denied[0])==score['rejected']
    assert int(wrong.sum())+5*int(wrong[0])==score['changed']
    assert bool(corrected[0])==score['nominal']['labels_recovered']
    def stats(within):
        q=[r for r in table if r['within_language']==within]
        return dict(n=len(q),correct=sum(z['correct'] for z in q),unique=sum(z['unique'] for z in q))
    out=dict(source=blocks.sha(Path(__file__).read_bytes()),protocol=blocks.sha((root/'PROTOCOL.json').read_bytes()),
       original_anchor_keys=[rows[i]['key'] for i in tr],clean_nominal=score['nominal'],
       min_clean_gap=min(x['margin'] for x in table),clean_support=support[0].tolist(),minimum_after_one=support.min(0).tolist(),
       same_language=stats(True),different_languages=stats(False),
       restored=int(corrected[1:].sum()),denied=int(denied[1:].sum()),wrong_accept=int(wrong[1:].sum()),
       all_single_recovered=bool(corrected.all()),all_double_guaranteed=bool((support[0]==5).all()),
       inverse_failure_pairs=inverses,reference_inconsistent_edges=inconsistent,
       label_free_full_alignment=not inverses and not inconsistent,ordered_transfers=table)
    with (root/'ALIGNMENT.json').open('x') as f:json.dump(out,f,indent=2)
    print({k:v for k,v in out.items() if k not in ['original_anchor_keys','ordered_transfers']})
if __name__=='__main__':
    with threadpool_limits(limits=1):main()
