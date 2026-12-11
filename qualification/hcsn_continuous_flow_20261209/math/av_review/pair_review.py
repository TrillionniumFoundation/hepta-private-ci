"""Rebuild all pairwise score learners with augmented QR, direct tensor scoring."""
from pathlib import Path
import independent as r
import argparse
import json
import numpy as np
from scipy.linalg import lstsq, svd

ARMS = r.ARMS[:-1]


def raw_features(part,table):
    banks=[]
    for k in [0,1]:
        blocks=[r.window(c[k]) for c in part]
        merged=np.concatenate(blocks)
        all_feats=r.features(merged,table)[:-1]
        banks.append(np.split(all_feats,np.cumsum([len(x) for x in blocks])[:-1],axis=1))
    return banks


def normalize(data,k,center):
    out=[]
    for side in data:
        blocks=[]
        for cell in side:
            w=cell[k]
            if center:
                w=w-w.sum(1,keepdims=True)/len(w[0])
            scale=np.maximum(np.linalg.norm(w.reshape(len(w),-1),axis=1),1.e-10)
            blocks.append(w/scale[:,None,None])
        out.append(blocks)
    return out


def design(train):
    # Recompute physical left/right tensor products before differencing.
    out=[]
    for a,b in zip(*train):
        for start in range(6,len(a)-6):
            q=a[start].T@b[start]
            for j in (-6,-3,3,6):
                out.append((q-a[start].T@b[start+j]).ravel())
                out.append((q-a[start+j].T@b[start]).ravel())
    D=np.asarray(out)
    assert D.shape==(4608,1024)
    return D


def refit(train,wref):
    D=design(train)
    penalty=float(np.sum(D*D)/D.shape[1])
    lhs=np.asfortranarray(np.vstack([D,np.sqrt(penalty)*np.eye(1024)]))
    rhs=np.r_[np.ones(len(D)),np.zeros(1024)]
    w,_,rank,_=lstsq(lhs,rhs,lapack_driver='gelsy',overwrite_a=True,overwrite_b=True)
    assert rank==1024
    normalizer=np.max(abs(D.sum(0)))
    residual=r.peak(D.T@(D@w-1.)+penalty*w)/normalizer
    residual_ref=r.peak(D.T@(D@wref.ravel()-1.)+penalty*wref.ravel())/normalizer
    assert max(residual,residual_ref)<1.e-10
    W=w.reshape(32,32)
    u,s,vt=svd(W,lapack_driver='gesvd')
    assert s[11]-s[12]>1.e-10
    W12=u[:,:12]@np.diag(s[:12])@vt[:12]
    def cost(x):
        t=D@x.ravel()-1.
        return float(t@t+penalty*np.sum(x*x))
    values=dict(penalty=penalty,rank=int(rank),qr_kkt_relative=residual,stored_kkt_relative=residual_ref,
                rank12_gap=float(s[11]-s[12]),full_loss=cost(W),rank12_loss=cost(W12))
    assert values['rank12_loss']>=values['full_loss']
    return {12:W12,32:W},values


def eval_scores(held,W,idx):
    # Dimension order is condition (matched/alternate), direction, anchor, lag.
    value=np.empty((2,2,len(idx),5))
    max_gap=0.
    for c in range(24):
        take=idx[:,1]==c+24
        s=idx[take,2]-7
        for alternate in range(2):
            candidate=2*(c//2)+(c%2+alternate)%2
            for d in range(2):
                first=held[d][c][s]
                second=held[1-d][candidate]
                weights=W if d==0 else W.T
                projected=first@weights
                all_scores=[]
                for k in r.OFFSETS:
                    all_scores.append((projected*second[s+k]).sum((1,2)))
                all_scores=np.stack(all_scores,1)
                value[alternate,d,take]=all_scores
                for j,k in enumerate(r.OFFSETS):
                    if k:
                        difference=second[s]-second[s+k]
                        actual=(first*(difference@weights.T)).sum((1,2))
                        max_gap=max(max_gap,r.peak(actual-all_scores[:,2]+all_scores[:,j]))
    assert max_gap<1e-10
    return value,max_gap


def stability(scores,idx):
    # Same-take labels are evaluation-only. At most one actor can have all
    # positive offset labels changed. Bound contrasts over ALL per-query edits.
    logits=scores[:,0]
    every=[]
    for j in range(5):
        delta=logits-logits[...,j:j+1]
        every.append((np.max(delta,axis=-1)<=r.TOL)/np.sum(abs(delta)<=r.TOL,axis=-1))
    winners=np.stack(every,axis=-1)
    out={}
    for opponent in [0,3,4]:
        contrast=winners[5]-winners[opponent]
        block=[contrast[:,idx[:,0]==i] for i in range(13,25)]
        old=np.array([v[...,2].mean() for v in block])
        lower=np.array([v.min(-1).mean() for v in block])
        upper=np.array([v.max(-1).mean() for v in block])
        out[ARMS[opponent]]=dict(observed=float(old.mean()),
             lower_one_actor=float(old.mean()+np.min(lower-old)/12),
             upper_one_actor=float(old.mean()+np.max(upper-old)/12))
    return out


def summarize(block):
    same=block[:,:,0].mean(-1)
    alt=block[:,:,1].mean(-1)
    return dict(top1=same.mean(1),by_direction=block[:,:,0].mean(1),alternate=alt.mean(1),
                matched_minus_alternate=[r.paired(a-b) for a,b in zip(same,alt)],
                exact_minus={ARMS[k]:r.paired(same[5]-same[k]) for k in [0,3,4]})


def run(archive,folder,bank_file):
    meta=json.loads((folder/'RESULT.json').read_text())
    source=r.ROOT/'av_boundary'
    assert meta['source']==r.digest(source/'pair.py')
    assert r.digest(folder/'PAIR.npz')==meta['weights']
    checks=json.loads((source/'RESULT.json').read_text())
    assert checks['source']==r.digest(source/'sync.py')
    raw,_,_=r.read_archive(archive,checks['pins'])
    table=np.load(bank_file,allow_pickle=False)['table']
    assert r.dbytes(table.tobytes())==checks['table']
    stored=dict(np.load(folder/'PAIR.npz',allow_pickle=False))
    data,delta=r.normalize(raw,dict(mean=stored['mu'],std=stored['sd']))
    assert meta['arms']==ARMS
    train=raw_features(data[0][:24],table)
    held=[raw_features(z[24:],table) for z in data]
    anchors=[r.slots(z[24:])[0] for z in data]
    for i,x in enumerate(anchors):
        assert np.array_equal(x,stored[f'anchor_{1+i}'])
    out=dict(historical_zip_sha=r.digest(archive),table=checks['table'],
             new_scores_sha=meta['weights'],source_sha=meta['source'],sync_source=checks['source'],
             new_result_sha=r.digest(folder/'RESULT.json'),normalization_absmax=delta,
             scores_compared=0,ranking_rows_checked=0,fits={},records={},aggregates={})
    for center in [0,1]:
        grouped={}
        for k,arm in enumerate(ARMS):
            tag=f'{center}_{arm}'
            U,V=stored['U_'+tag],stored['V_'+tag]
            W,fit=refit(normalize(train,k,center),U@V.T)
            for rank in [12,32]:
                error=r.peak(U[:,:rank]@V[:,:rank].T-W[rank])
                fit[f'matrix_absmax_{rank}']=error
                assert error<1.e-9
            out['fits'][tag]=fit
            print(tag,'passed QR',flush=True)
            for i,part in enumerate(held):
                std=normalize(part,k,center)
                idx=anchors[i]
                for rank in [12,32]:
                    root=f'center{center}_rank{rank}_statement{1+i}'
                    key=root+'_'+arm
                    scores,gap=eval_scores(std,W[rank],idx)
                    grouped.setdefault(root,[]).append(scores)
                    prior=stored[key]
                    max_diff=r.peak(scores-prior)
                    assert max_diff<1.e-9
                    stats=r.ranking(scores)
                    assert r.peak(stats-r.ranking(prior))<1.e-12
                    assert np.all(r.ranking(0.*scores)[...,0]==.2)
                    out['scores_compared']+=scores.size
                    out['ranking_rows_checked']+=int(scores.size/5)
                    out['records'][key]=dict(score_absmax=max_diff,margin_difference_absmax=gap,
                        tied_with_positive=int(np.sum(np.sum(abs(scores-scores[...,2:3])<=r.TOL,axis=-1)>1)))
        for key,records in grouped.items():
            all_scores=np.stack(records)
            top=r.ranking(all_scores)[...,0]
            idx=anchors[int(key[-1])-1]
            block=np.stack([top[:,:,:,idx[:,0]==i].mean(-1) for i in range(13,25)],axis=1)
            actor_err=r.peak(block-stored[key+'_top'])
            obs=summarize(block)
            prior=meta['study'][key]
            agg_err=r.compare(obs,{k:prior[k] for k in obs})
            lam=r.peak(np.array(prior['penalties'])-[out['fits'][f'{center}_{arm}']['penalty'] for arm in ARMS])
            assert max(agg_err,lam,actor_err)<1.e-9
            out['aggregates'][key]=dict(actors_absmax=actor_err,summary_absmax=agg_err,
                        penalty_absmax=lam,exact_minus_label_stability=stability(all_scores,idx))
    out['rank_rows_changed']=0
    return out


if __name__=='__main__':
    ap=argparse.ArgumentParser()
    for name in ['archive','folder','bank','output']:
        ap.add_argument(name,type=Path)
    a=ap.parse_args()
    d=run(a.archive,a.folder,a.bank)
    with a.output.open('x') as f:
        json.dump(d,f,indent=2,allow_nan=False)

