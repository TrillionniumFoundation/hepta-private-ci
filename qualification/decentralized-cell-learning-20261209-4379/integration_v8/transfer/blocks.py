"""Exact source-group label sensitivity of the frozen Q24 affine student, with leave-out retraining."""
from pathlib import Path
from itertools import product,permutations,combinations
from hashlib import sha256
from math import lcm
from collections import Counter
import json,sys, numpy as np
from threadpoolctl import threadpool_limits

root=Path(__file__).resolve().parent
read=lambda x:json.loads((root/x).read_bytes())
sha=lambda b:sha256(b).hexdigest()
def solve(A,B):
    # Fraction-free elimination on a bordered SPD Gram system; leading minors are nonzero.
    n=len(A);R=[a+b for a,b in zip(A,B,strict=True)];last=1;k=len(B[0])
    for j in range(n-1):
        pivot=R[j][j]
        assert pivot>0
        for i in range(j+1,n):
            factors=R[i][j]
            for v in range(j+1,n+k):
                R[i][v],rem=divmod(pivot*R[i][v]-factors*R[j][v],last)
                assert rem==0
            R[i][j]=0
        last=pivot
    D=abs(R[-1][n-1]);assert D>0
    X=[[0]*k for _ in range(n)]
    for i in reversed(range(n)):
        for a in range(k):
            X[i][a],rem=divmod(D*R[i][a+n]-sum(R[i][v]*X[v][a] for v in range(i+1,n)),R[i][i])
            assert rem==0
    XT=list(zip(*X,strict=True))
    for i,a in enumerate(A):
        for c,v in enumerate(XT):
            assert sum(b*d for b,d in zip(a,v,strict=True))==B[i][c]*D
    assert all(sum(t[:-1])==D for t in XT)
    return [list(t[:-1]) for t in XT],D

def trace(G):
    n=len(G)
    return n*sum(int(G[i,i]) for i in range(n))-sum(map(sum,G.tolist())),n*n
def influence(G,L,idx,reg=None):
    K=G[np.ix_(idx,idx)];H=L[idx]
    p,q=trace(K) if reg is None else reg
    A=[[int(v)*q+p*(j==i) for j,v in enumerate(row)]+[1] for i,row in enumerate(K)]
    A.append([1]*len(idx)+[0]);B=[[int(v)*q for v in row] for row in H]+[[1]*H.shape[1]]
    return solve(A,B)

def sum_experts(sources):
    den=lcm(*(d for rows,d in sources))
    weights=[]
    for i in range(len(sources[0][0])):
        weights.append([v*(den//d) for mat,d in sources for v in mat[i]])
    return weights,den*len(sources)

def choose(vals):
    top=max(vals)
    return vals.index(top) if vals.count(top)==1 else -1

def margin(a,D,truth,regime):
    v=[sum(a[j::4]) for j in range(4)]
    assert sum(v)==D
    gaps=[]
    for c in range(4):
        if c==truth:continue
        loss=[]
        for k in range(0,len(a),4):
            row=a[k:k+4]
            best=sum(map(abs,row)) if regime=='free' else max(row)-min(row)
            loss.append(row[truth]-row[c]+best)
        assert min(loss)>=0
        gap=v[truth]-v[c]
        gaps.append([gap-sum(sorted(loss,reverse=True)[:j]) for j in range(len(loss)+1)])
    val=[min(q) for q in zip(*gaps,strict=True)]
    return val,choose(v)

def reduced(gaps,D,labels):
    report=[]
    for j,row in enumerate(zip(*gaps,strict=True)):
        safe=[i for i,d in enumerate(row) if d>0]
        report.append(dict(budget=j,strict_correct_for_all=len(safe),familiar=sum(i<12 for i in safe),
            shifted=sum(i>=12 for i in safe),complete_groups=sum(all(i+t in safe for t in range(4)) for i in range(0,24,4)),
            first_failure=next((labels[i] for i in range(len(row)) if row[i]<=0),None),
            min_gap=min(row)/D,max_gap=max(row)/D,signs=''.join('+' if d>0 else '-' if d<0 else '0' for d in row)))
    return report

def fp_influence(X,Z,reg):
    # Independent centered solve using a different sample-coordinate representation.
    U=X-X.mean(0)
    J=U@U.T+reg*np.eye(len(U))
    return (Z-X.mean(0))@U.T@np.linalg.solve(J,np.eye(len(U))-1/len(U))+1/len(U)

def direct_bad(U,truth):
    n=len(U); worst={'free':np.full(n,np.inf),'perm':np.full(n,np.inf)}
    labels=np.tile(np.arange(4),6)
    for g in range(6):
        for mood,ops in [('free',product(range(4),repeat=4)),('perm',permutations(range(4)))]:
            Y=np.tile(labels,(256 if mood=='free' else 24,1))
            Y[:,4*g:4*g+4]=list(ops)
            preds=(U@np.eye(4)[Y]).transpose(1,0,2)
            target=preds[np.arange(n),:,truth].copy()
            preds[np.arange(n),:,truth]=-np.inf
            min_gap=(target-np.max(preds,axis=2)).min(1)
            worst[mood]=np.minimum(worst[mood],min_gap)
    return worst

def main():
    panel=read('PANEL.json');raw=(root/'q24.bin').read_bytes()
    assert sha(raw)==read('BLOCK_PROTOCOL.json')['identity']==read('VERIFIED.json')['q24_sha256']
    assert read('VERIFIED.json')['keys']==[r['key'] for r in panel]
    actions=read('SCORES.json')['actions']
    indices=sorted(range(48),key=lambda i:(panel[i]['group'],actions.index(panel[i]['action'])))
    assert [panel[i]['group'] for i in indices]==np.repeat(np.arange(12),4).tolist()
    Q=np.frombuffer(raw,dtype='<i4').reshape(48,1024)[indices].astype(np.int64)
    assert 1024*int(np.max(np.abs(Q)))**2<2**63
    G=Q[:24]@Q[:24].T;L=Q[:24]@Q[24:].T
    X=Q[:24].astype(float)/2**24;Z=Q[24:].astype(float)/2**24
    reg=trace(G);gamma=reg[0]/reg[1]/2**48
    assert abs(gamma-read('SCORES.json')['results']['qwen_primary']['lambda_sum'])<1e-15
    all_idx=list(range(24))
    truth=np.tile(np.arange(4),6)
    keys=[panel[i]['key'] for i in indices[24:]]
    pooled=influence(G,L,all_idx)
    chunks=[list(range(i,i+4)) for i in range(0,24,4)]
    sources=[influence(G,L,j) for j in chunks]
    U=fp_influence(X,Z,gamma)
    cols=[]
    for j in chunks:
        p,q=trace(G[np.ix_(j,j)])
        cols.append(fp_influence(X[j],Z,p/q/2**48))
    fp_avg=np.concatenate(cols,axis=1)/6
    desc=dict(source=sha(Path(__file__).read_bytes()),protocol=sha((root/'BLOCK_PROTOCOL.json').read_bytes()),
        q24_sha256=sha(raw),lambda_Q48_num=reg[0],lambda_Q48_den=reg[1],lambda_fp64=gamma,
        artificial_groups=6,n_test=24,keys=keys,model_calls=0,methods={})
    for name,(A,D),mat in [('pooled',pooled,U),('mean',sum_experts(sources),fp_avg)]:
        assert all(sum(a)==D for a in A)
        fp_exact=np.array([[a/D for a in r] for r in A])
        diff=float(np.max(abs(fp_exact-mat)));assert diff<1e-12
        result=dict(max_float_delta=diff,denominator_bits=D.bit_length())
        brute=direct_bad(mat,truth)
        for mode in ['free','perm']:
            gaps,picks=zip(*(margin(a,D,int(t),mode) for a,t in zip(A,truth,strict=True)),strict=True)
            if name=='pooled':
                expected=read('SCORES.json')['results']['qwen_primary']['choices']
                assert list(picks)==[expected[i] for i in indices[24:]]
            err=float(max(abs(a[1]/D-b) for a,b in zip(gaps,brute[mode],strict=True)))
            assert err<1.e-12
            result[mode]=dict(budget=reduced(gaps,D,keys),brute_error=err)
        desc['methods'][name]=result
    votes=[]
    for i,t in enumerate(truth):
        labels=[choose(a[i]) for a,d in sources]
        counts=Counter(labels)
        assert counts[-1]==0
        gap=counts[int(t)]-max(counts[c] for c in range(4) if c!=t)
        votes.append([gap-2*min(k,counts[int(t)]) if k<=counts[int(t)] else min(0,gap-2*counts[int(t)]) for k in range(7)])
    # Below only the signs of vote margins are claimed, not the exact value past exhaustion.
    desc['votes_sign_only']=[{a:b for a,b in d.items() if a not in ('min_gap','max_gap')} for d in reduced(votes,1,keys)]
    removed={}
    for mode in ['fixed','recalibrated']:
        budget_rows=[]
        for b in range(6):
            gaps=[];per_subset=[];err=0.0
            for bad in combinations(range(6),b):
                keep=[v for v in range(24) if v//4 not in bad]
                signed=reg if mode=='fixed' else trace(G[np.ix_(keep,keep)])
                mat=fp_influence(X[keep],Z,signed[0]/signed[1]/2**48)
                A,D=influence(G,L,keep,signed)
                delta=max(abs(v/D-mat[i,j]) for i,row in enumerate(A) for j,v in enumerate(row))
                err=max(float(delta),err)
                assert delta<1e-12
                scores=[[sum(a[c::4]) for c in range(4)] for a in A]
                correct=[choose(s)==y for s,y in zip(scores,truth,strict=True)]
                gaps.append(correct)
                per_subset.append([list(bad),int(sum(correct))])
            safe=[all(q) for q in zip(*gaps,strict=True)]
            budget_rows.append(dict(removed=b,n_subsets=len(gaps),jointly_safe=int(sum(safe)),safe_familiar=int(sum(safe[:12])),
                safe_shift=int(sum(safe[12:])),worst_hits=min(v for _,v in per_subset),best_hits=max(v for _,v in per_subset),max_float_error=err,individual=per_subset))
        removed[mode]=budget_rows
    desc['deletions']=removed
    for name,row in desc['methods'].items():
        for t in ('free','perm'):
            print(name,t,[q['strict_correct_for_all'] for q in row[t]['budget']],row[t]['brute_error'])
    print('votes',[r['strict_correct_for_all'] for r in desc['votes_sign_only']])
    for t,res in removed.items():print(t,[(q['removed'],q['jointly_safe'],q['worst_hits']) for q in res])
    name=sys.argv[1] if len(sys.argv)>1 else 'BLOCKS.json'
    assert Path(name).name==name
    with (root/name).open('x') as f:json.dump(desc,f,indent=2)
if __name__=='__main__':
    with threadpool_limits(limits=1):main()
