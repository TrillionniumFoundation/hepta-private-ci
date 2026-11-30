"""Standalone sufficient-statistic replay and expanding-gallery stress test for sealed edits."""
import json
from pathlib import Path
import sys
import numpy as np
from scipy.linalg import solve_triangular
from scipy.optimize import nnls
from edit import HERE,POSITIONS,SEEDS,digest


def independent(f):
    n=f['reference'].shape[1]
    w=f['ranked_weight'].astype(float)
    w0=f['parent_weight'].astype(float)
    diff=w-w0
    x,old=f['edit_keys'].astype(float),f['reference'].astype(float)
    txt=f['text'].astype(float)
    targets=f['target_rows'];margin=f['margins']
    H=f['training_second_moment']
    root=np.linalg.cholesky(H)
    a=solve_triangular(root,x.T,lower=True).T
    G=a@a.T
    L=np.linalg.cholesky(G)
    change=x@diff.T
    z=solve_triangular(L,change,lower=True).ravel()
    # Independently recover feasible dual multipliers from near-active deployed rows.
    caps=txt[targets,None,:]-txt[None,:,:]
    slack=np.einsum('ik,ijk->ij',old+change,caps)-margin[:,None]
    slack[np.arange(len(targets)),targets]=np.inf
    i,j=np.where(slack<2e-5)
    rows=(L[i,:,None]*caps[i,j,None,:]).reshape(len(i),-1)
    rhs=margin[i]-np.sum(old[i]*caps[i,j],axis=1)
    lm,_=nnls(rows.T,z,maxiter=2000)
    dual=lm@rhs-.5*np.linalg.norm(lm@rows)**2
    primal_actual=.5*np.sum((diff@root)**2)
    return dict(half_fp32_actual_drift=primal_actual,independent_dual_lower_bound=dual,
        deployed_primal_minus_bound=float(primal_actual-dual),
        min_deployed_raw_slack=float(slack.min()),recovered_nonzero_dual_rows=int(np.sum(lm>0)),
        max_dual_stationarity_residual=float(abs(z-lm@rows).max()),
        possible_near_active_rows=len(i))


def generate(root):
    import torch
    sys.path.insert(0,str(root/'independent/alphaedit'))
    from study import load_inputs,normalize,rank_one
    with torch.inference_mode():
        torch.set_num_threads(1)
        heads=np.load(HERE/'heads.npz'); weak=np.load(HERE/'weak_heads.npz')
        seal=json.loads((HERE/'fit_seal.json').read_text())
        rr={}
        for seed in SEEDS:
            c=load_inputs(seed,False)
            layer=c['model'].img.readout
            w0=c['state']['img.readout.weight']
            train=c['train']
            edit=c['keys'][2048+POSITIONS]
            arrays=dict(training_second_moment=train.T@train/len(train),
                edit_keys=edit.numpy(),reference=c['base_raw'][POSITIONS].numpy(),text=c['text'].numpy(),
                parent_weight=w0.numpy(),parent_bias=layer.bias.numpy(),ranked_weight=heads[f's{seed}_rank'],
                target_rows=c['targets'], margins=np.array(seal['seeds'][str(seed)]['raw_margins']))
            np.savez_compressed(HERE/f'sufficient-{seed}.npz',**arrays)
            stats=independent(arrays)
            texts=[c['text']]
            for name,lo in [('cohort.npz',2304),('external_512.npz',0)]:
                with np.load(root/'working'/name) as d:
                    caps=torch.as_tensor(d['captions'][d['owners']>=lo].astype(np.int64))
                texts.append(torch.cat([c['model'].txt(t) for t in caps.split(64)]))
            cat=torch.cat(texts).numpy()
            output={}
            for m in ('base','equal','rank','weak'):
                weight=w0 if m=='base' else torch.from_numpy((weak if m=='weak' else heads)[f's{seed}_{m}'])
                layer.weight.copy_(weight)
                sims=normalize(layer(edit)).numpy()@cat.T
                ranks=[];hits=[]
                for i,t in enumerate(c['targets']):
                    h,rank=rank_one(sims[i],np.arange(len(cat))==t)
                    ranks.append(rank);hits.append(h)
                output[m]=dict(recall=np.mean(hits,axis=0).tolist(),expected_ranks=ranks,
                    new_gallery_first_choices=int(np.sum(sims.argmax(axis=1)>=len(texts[0]))))
            rr[seed]=dict(captions=[len(t) for t in texts],audit=stats,expanded_gallery=output,
                          sufficient_sha256=digest(HERE/f'sufficient-{seed}.npz'))
        (HERE/'expansion.json').write_text(json.dumps(dict(protocol_sha256=digest(HERE/'EXPANSION_PROTOCOL.md'),
            sha256=digest(Path(__file__)),seeds=rr),indent=2,allow_nan=False)+'\n')
        print(json.dumps({s:r['expanded_gallery']['rank']['recall'] for s,r in rr.items()}))


if __name__=='__main__':
    if len(sys.argv)>1:
        generate(Path(sys.argv[1]).resolve())
    else:
        info=json.loads((HERE/'expansion.json').read_text())
        for s in SEEDS:
            path=HERE/f'sufficient-{s}.npz'
            assert digest(path)==info['seeds'][str(s)]['sufficient_sha256']
            actual=independent(np.load(path))
            for k,v in info['seeds'][str(s)]['audit'].items():
                assert np.isclose(actual[k],v,rtol=1e-7,atol=1e-8),(k,actual[k],v)
            print(s,actual)
