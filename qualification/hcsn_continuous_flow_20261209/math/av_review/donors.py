"""Crossed speaker-emotion negative controls using frozen released pair projections."""
from pathlib import Path
from itertools import combinations, permutations
from math import factorial,lcm
import argparse
import json
import independent as r
import pair_review as p
import numpy as np

HERE=Path(__file__).resolve().parent
PROTOCOL='ec32d264537da42e080e8201a4cf5fa4312afde3592e3b1ace4a309c7e5eddc4'
BANK='001678f78612aa1762a4ad3620f67c0e736766f91f2acb1918b980a53f8b90f4'
ARCHIVE='025179c826033337ebcef7deb4c219cfde9bddf4d50b640726f11ad09231c453'
ORDER=p.ARMS


class Assignments:
    """Exact two-sided assignment counts via disjoint column subsets."""
    def __init__(self,n):
        assert n%2==0
        h=n//2
        sets=np.asarray(list(combinations(range(n),h)),dtype=np.int8)
        order=np.asarray(list(permutations(range(h))),dtype=np.int8)
        assert np.array_equal(np.sort(np.hstack([sets,sets[::-1]]),axis=1),np.tile(np.arange(n),(len(sets),1)))
        self.block=sets[:,order]
        self.n=n
        self.count=len(sets)*len(order)**2
        assert self.count==factorial(n)

    def evaluate(self,mat):
        n=self.n
        assert mat.shape==(n,n) and np.issubdtype(mat.dtype,np.integer)
        assert np.max(abs(mat))<2**55//n**2
        total=int(mat.sum())
        observed=abs(n*int(np.trace(mat))-total)
        half=n//2
        left=np.zeros(self.block.shape[:2],dtype=np.int64)
        right=np.zeros_like(left)
        for row in range(half):
            left+=mat[row,self.block[:,:,row]]
            right+=mat[row+half,self.block[::-1,:,row]]
        # For each partial sum L, count strict central assignments in R.
        # T = n*(L+R)-total, central when -observed < T < observed.
        left=n*left-total
        right*=n
        right.sort(axis=1)
        inside=0
        if observed>0:
            for a,b in zip(left,right):
                first=np.searchsorted(b,-observed-a,side='right')
                stop=np.searchsorted(b,observed-a,side='left')
                inside+=int((stop-first).sum())
        tail=self.count-inside
        assert 1<=tail<=self.count
        return dict(tail=tail,total=self.count,p_two_sided=tail/self.count)


def small_test():
    rng=np.random.default_rng(134795)
    n=6
    engine=Assignments(n)
    for _ in range(8):
        M=rng.integers(-4,4,(n,n))
        target=abs(n*np.trace(M)-M.sum())
        hits=sum(abs(n*sum(M[i,j] for i,j in enumerate(perm))-M.sum())>=target
                 for perm in permutations(range(n)))
        assert hits==engine.evaluate(M)['tail']
    assert engine.evaluate(np.ones((n,n),np.int64))['tail']==factorial(n)
    return '8 signed n=6 instances + all ties verified by enumeration'


def score(views,U,V,starts):
    # Axis order of each query-key grid is query recording, key recording,
    # common start and offset. The V->A direction is later transposed.
    embedding=[]
    for cells,projection in zip(views,[U,V]):
        stops=int(starts[-1])+7
        e=np.stack([m[:stops]@projection for m in cells])
        embedding.append(e.reshape(24,stops,-1))
    output=[]
    for q,k in [embedding,embedding[::-1]]:
        queries=q[:,starts].transpose(1,0,2)
        offsets=[]
        for j in r.OFFSETS:
            keys=k[:,starts+j].transpose(1,2,0)
            offsets.append((queries@keys).transpose(1,2,0))
        output.append(np.stack(offsets,axis=-1))
    return np.stack(output)


def compare_stored(s,old,anchors,starts):
    gaps=[]
    for j in range(24):
        ids=(anchors[:,1]==24+j)&np.isin(anchors[:,2],starts+7)
        assert np.array_equal(anchors[ids,2],starts+7)
        for other in [0,1]:
            prior=old[other][:,ids,:]
            gaps.append(r.peak(prior-s[:,j,j^other]))
    assert max(gaps)<1.e-10
    return max(gaps)


def matrices(scores):
    deltas=scores-scores[...,2:3]
    ties=np.count_nonzero(abs(deltas)<=r.TOL,axis=-1)
    wins=(deltas.max(-1)<=r.TOL)*(60//ties)
    # Audio speaker is always the row, video speaker the column.
    joint=wins[0].sum(-1)+wins[1].sum(-1).T
    P=joint[::2,::2]+joint[1::2,1::2]
    Q=joint[::2,1::2]+joint[1::2,::2]
    den=60*4*scores.shape[-2]
    assert P.shape==Q.shape==(12,12) and min(P.min(),Q.min())>=0 and max(P.max(),Q.max())<=den
    return P,Q,den,int(np.sum(ties>1))


def cells(P,Q,den):
    A=np.trace(P)/(len(P)*den)
    B=np.trace(Q)/(len(Q)*den)
    C=(P.sum()-np.trace(P))/(len(P)*(len(P)-1)*den)
    D=(Q.sum()-np.trace(Q))/(len(Q)*(len(Q)-1)*den)
    return dict(A=A,B=B,C=C,D=D,within_actor=A-B,within_emotion=A-C,interaction=A-B-C+D)


def influence(M,den):
    n=len(M)
    def effect(X):
        m=len(X)
        return float((m*np.trace(X)-X.sum())/(den*m*(m-1)))
    theta=effect(M)
    leave=np.asarray([effect(np.delete(np.delete(M,i,axis=0),i,axis=1)) for i in range(n)])
    se=float(np.sqrt((n-1)/n*np.sum((leave-leave.mean())**2)))
    half=r.student.ppf(.975,n-1)*se
    return dict(estimate=theta,delete_both_min=float(min(leave)),delete_both_max=float(max(leave)),
                jackknife_se=se,jackknife_ci=[theta-half,theta+half],delete_both=leave.tolist())


def examine(P,Q,den,engine):
    d=cells(P,Q,den)
    interaction=influence(P-Q,den)
    assert abs(interaction['estimate']-d['interaction'])<1e-14
    return dict(means=d,interaction=dict(**interaction,**engine.evaluate(P-Q)),
                within_emotion=dict(**influence(P,den),**engine.evaluate(P)))


def run(archive,folder,bank):
    assert r.digest(HERE/'DONOR_PROTOCOL.zh-CN.md')==PROTOCOL
    assert r.digest(folder/'PAIR.npz')==BANK and r.digest(archive)==ARCHIVE
    control=json.loads((r.ROOT/'av_boundary/RESULT.json').read_text())
    obs,_,_=r.read_archive(archive,control['pins'])
    weights=dict(np.load(folder/'PAIR.npz',allow_pickle=False))
    raw,err=r.normalize(obs,dict(mean=weights['mu'],std=weights['sd']))
    assert err<1e-12
    tbl=np.load(bank,allow_pickle=False)['table']
    assert r.dbytes(tbl.tobytes())==control['table']
    out=dict(protocol=PROTOCOL,pair= BANK,archive=ARCHIVE,table=control['table'],
             small_test=small_test(),support={},results={},tied_to_positive=0,
             max_same_actor_replay_abs=0.,candidate_scores=0)
    engine=Assignments(12)
    encoded={}
    for number,st in enumerate(raw,1):
        held=st[24:]
        n=min(len(row[0]) for row in held)
        starts=np.arange(6,n-13)
        prior=weights[f'anchor_{number}']
        anchors=len(starts)*24
        out['support'][str(number)]=dict(minimum_length=n,starts_per_take=len(starts),
                     anchors_per_direction=anchors,previous_anchors=len(prior),excluded=len(prior)-anchors)
        view=p.raw_features(held,tbl)
        for center in [0,1]:
            for k,arm in enumerate(ORDER):
                normalized=p.normalize(view,k,center)
                U,V=[weights[f'{side}_{center}_{arm}'] for side in ['U','V']]
                for rank in [12,32]:
                    key=f'center{center}_rank{rank}_statement{number}'
                    s=score(normalized,U[:,:rank],V[:,:rank],starts)
                    out['candidate_scores']+=s.size
                    gap=compare_stored(s,weights[key+'_'+arm],prior,starts)
                    out['max_same_actor_replay_abs']=max(gap,out['max_same_actor_replay_abs'])
                    P,Q,den,ties=matrices(s)
                    out['tied_to_positive']+=ties
                    encoded.setdefault(key,{})[arm]=(P,Q,den)
                    out['results'].setdefault(key,{})[arm]=cells(P,Q,den)
        print('all queries and donors scored, statement',number,flush=True)
    assert len(encoded)==8
    common=lcm(*(d[ORDER[0]][2] for d in encoded.values()))
    pool={a:[np.zeros((12,12),dtype=np.int64) for _ in [0,1]] for a in ORDER}
    for key,entry in encoded.items():
        for a,(P,Q,den) in entry.items():
            pool[a][0]+=P*(common//den)
            pool[a][1]+=Q*(common//den)
        (X,Y,d),(x,y,k)=entry['Exact'],entry['Linear']
        assert d==k
        out['results'][key]['Exact_minus_Linear']=examine(X-x,Y-y,d,engine)
    scale=common*len(encoded)
    out['pooled']={a:examine(X,Y,scale,engine) for a,(X,Y) in pool.items()}
    X,Y=pool['Exact']
    x,y=pool['Linear']
    out['primary']=examine(X-x,Y-y,scale,engine)
    total=out['primary']['interaction']['estimate']
    per=np.mean([v['Exact_minus_Linear']['means']['interaction'] for v in out['results'].values()])
    assert abs(total-per)<1e-14
    return out


if __name__=='__main__':
    ap=argparse.ArgumentParser()
    for k in ['archive','folder','bank','output']:
        ap.add_argument(k,type=Path)
    a=ap.parse_args()
    report=run(a.archive,a.folder,a.bank)
    with a.output.open('x') as f:
        json.dump(report,f,indent=2,allow_nan=False)

