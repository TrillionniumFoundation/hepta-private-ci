"""Cross-group alignment as a finite error-correcting code. Proof uses group Hamming distance, not iid noise."""
from pathlib import Path
from itertools import product,permutations,combinations
from collections import Counter
import numpy as np
import json,sys
import repair
import blocks
from threadpoolctl import threadpool_limits

root=Path(__file__).resolve().parent
choices=list(permutations(range(4)))
assignments=list(product(range(4),repeat=4))
which={v:i for i,v in enumerate(assignments)}
def ballot(M,p):
    # Direct permutation code, independent of the summed scores in the repair procedure.
    vals=[sum(M[t][r] for t in range(4) for r in range(4) if order[t]==p[r]) for order in choices]
    top=max(vals)
    winner=choices[vals.index(top)] if vals.count(top)==1 else None
    return (which[winner] if winner is not None else -1),top-sorted(vals)[-2]
def main(data):
    A,J,U,D,truth,te,tr,rows=repair.start(data)
    clean=np.array([which[truth[4*i:4*i+4]] for i in range(6)])
    ok=np.zeros((6,6,256),dtype=bool)
    op=np.full((6,6,256),-1,dtype=np.int16)
    margins=[]
    for g in range(6):
        for s in range(6):
            if s==g:continue
            for k,p in enumerate(assignments):
                answer,gap=ballot(A[g][s],p)
                op[g,s,k]=answer
                ok[g,s,k]=answer==clean[g]
                if k==clean[s]:margins.append(gap/J)
    rows_of_votes=np.array([[op[g,s,clean[s]] for s in range(6)] for g in range(6)])
    observed=(rows_of_votes==clean[:,None]).sum(1)
    assert np.all(observed==5)
    # Exhaustive exact one- and two-group label replacements, not counting untouched blocks twice.
    stats={}
    for e in range(3):
        hist=Counter()
        for S in combinations(range(6),e):
            options=[np.flatnonzero(np.arange(256)!=clean[s]) for s in S]
            alternatives=np.asarray(list(product(*options)),dtype=np.int16)
            v=np.ones((len(alternatives),6),dtype=np.int16)*5
            for j,s in enumerate(S):
                ix=np.arange(6)!=s
                v[:,ix]-=1-ok[ix,s][:,alternatives[:,j]].T.astype(np.int16)
            assert np.all(v>=3)
            hist.update(map(int,np.min(v,axis=1)))
        stats[e]=dict(n=sum(hist.values()),minimum_votes=dict(hist))
    assert [s['n'] for s in stats.values()]==[1,1530,975375]
    # Build the code using no labels. One source permutation determines all five others.
    code=[]
    for p in choices:
        w=np.array([which[p]]+[op[g,0,which[p]] for g in range(1,6)])
        if np.any(w<0):continue
        if all(op[g,s,w[s]]==w[g] for g in range(6) for s in range(6) if s!=g):code.append(w)
    C=np.array(code)
    assert len(code)==24 and np.min([int((a!=b).sum()) for a,b in combinations(code,2)])==6
    assert np.all((C==clean).sum(1)%6==0) and sum(np.all(C==clean,axis=1))==1
    # Each retained valid permutation proposes exactly one codeword. Invalid permutations are an erasure.
    inv=np.full((6,256),-1,dtype=np.int16)
    for k,word in enumerate(C):
        for i,v in enumerate(word):
            assert inv[i,v]==-1
            inv[i,v]=k
    expected=np.flatnonzero((C==clean).all(1)).item()
    for i in range(6):assert inv[i,clean[i]]==expected
    alternate=next(j for j in range(len(C)) if j!=expected)
    examples=[]
    for s in range(6):
        n=6-s;e=(n-1)//2;bad=(n+1)//2
        witness=C[expected].copy();witness[:n//2]=C[alternate,:n//2];witness[n:]=-1
        dist=np.sum(C[:,:n]!=witness[:n],axis=1)
        assert int(dist[expected])<=bad and int(dist[alternate])<=bad
        examples.append(dict(erasures=s,remaining=n,errors_correctable=e,first_ambiguity=bad,first_world_distance=int(dist[expected]),second_world_distance=int(dist[alternate])))
    mixed=C[expected].copy();mixed[:3]=C[alternate,:3]
    alt_votes=[sum(op[g,s,mixed[s]]==C[alternate,g] for s in range(6) if s!=g) for g in range(6)]
    rawmajor=np.array([C[alternate,g] if alt_votes[g]>=3 else C[expected,g] for g in range(6)])
    assert min(np.sum(C!=mixed,axis=1))==3
    assert not (C==rawmajor).all(1).any()
    # A consistency check rejects this raw, locally decisive but globally incoherent candidate.
    result=dict(source=blocks.sha(Path(__file__).read_bytes()),input_q24=blocks.sha((data/'q24.bin').read_bytes()),votes=observed.tolist(),
        ordered_donor_transfers=30,min_exact_clean_gap=min(margins),max_exact_clean_gap=max(margins),histogram=stats,
        transport_codewords=len(code),minimum_hamming_distance=6,erasures=examples,clean_index=expected,alternate_index=alternate,
        half_and_half=dict(mixed=mixed.tolist(),raw_local_majority=rawmajor.tolist(),alternate_votes=list(map(int,alt_votes)),valid_codeword=False,nearest_distance=3),
        labels_used_to_build_code=False,no_judge_or_model_calls=True,distinct_instances=1,
        codewords=[[assignments[j] for j in w] for w in code])
    with (data/'CODEBOOK.json').open('x') as f:json.dump(result,f,indent=2)
    print(observed,stats,'min/max gap',min(margins),max(margins),'candidates',len(C),'wrong-local',alt_votes)
if __name__=='__main__':
    with threadpool_limits(limits=1):main(Path(sys.argv[1]) if len(sys.argv)>1 else root)
