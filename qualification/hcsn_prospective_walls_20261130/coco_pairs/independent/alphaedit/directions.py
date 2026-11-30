"""Old normalized output direction constraints with positive anchor scales."""
import json
from time import perf_counter
import numpy as np
from scipy.optimize import lsq_linear
import torch
from study import HERE, SEEDS, POSITIONS, OTHER, digest, load_inputs, normalize, rank_one, target_metrics


def freedom(train,anchors,Y,W,b,B):
    remaining=np.setdiff1d(np.arange(len(train)),anchors)
    out={}
    for n in (1,2,8,len(remaining)):
        x=train[remaining[:n]]
        raw=x@W.T+b
        unit=raw/np.linalg.norm(raw,axis=1,keepdims=True)
        coeff=(x@B.T)[:,None,:]*Y[None,:,:]
        eq=coeff-unit[:,:,None]*np.einsum('ni,nij->nj',unit,coeff)[:,None,:]
        sv=np.linalg.svd(eq.reshape(-1,32),compute_uv=False)
        out[str(n)]=dict(null_1e10=32-int((sv>sv[0]*1e-10).sum()),null_1e7=32-int((sv>sv[0]*1e-7).sum()),smallest_relative=float(sv[-1]/sv[0]))
    return out


@torch.inference_mode()
def run():
    results={};weights={}
    for seed in SEEDS:
        ctx=load_inputs(seed,False);layer=ctx['model'].img.readout
        W=ctx['state']['img.readout.weight'].double().numpy();b=layer.bias.double().numpy()
        anchors=ctx['piv'];train=ctx['train'];K=train[anchors].T;Y=W@K+b[:,None]
        B=np.linalg.inv(K);allkeys=ctx['keys'];edit=allkeys[2048+POSITIONS]
        orig_anchor=normalize(layer(allkeys[anchors]));orig=normalize(ctx['base_raw']).numpy()
        text=ctx['text'].numpy();osim=orig@text.T
        target=torch.linalg.vector_norm(ctx['base_raw'][POSITIONS],dim=1,keepdim=True)*ctx['text'][ctx['targets']]
        x=edit.double().numpy();coords=x@B.T;As=Y[None,:,:]*coords[:,None,:]
        residual=target.double().numpy()-(x@W.T+b)
        records=[]
        tasks=[(mode,[j]) for mode in ('one_unconstrained','one_positive') for j in range(8)]+[('eight_positive',list(range(8)))]
        for mode,indices in tasks:
            A=As[indices].reshape(-1,32);r=residual[indices].ravel()
            tic=perf_counter()
            if mode=='one_unconstrained':
                c=np.linalg.lstsq(A,r,rcond=1e-10)[0]
            else:
                fit=lsq_linear(A,r,bounds=(-.99,np.inf),tol=1e-12,lsq_solver='exact',method='bvls',max_iter=500)
                assert fit.success,fit.message
                c=fit.x
            delta=(Y*c)@B;layer.weight.copy_(torch.from_numpy(W+delta))
            actual=layer(edit);elapsed=perf_counter()-tic
            anchor_l2=(normalize(layer(allkeys[anchors]))-orig_anchor).norm(dim=1).max().item()
            em=normalize(layer(allkeys[2048:])).numpy()
            replay=torch.cat([ctx['model'].img(block) for block in ctx['images'][2048:].split(64)]).numpy()
            replay_err=float(np.abs(replay-em).max());assert replay_err<1e-5
            sim=replay@text.T;addr=[];sem_i=[];sem_t=[]
            for j in indices:
                i=POSITIONS[j];cap=ctx['targets'][j]
                single=np.arange(len(ctx['own']))==cap
                addr.append(rank_one(sim[i],single)[0])
                rem=~single;sem_i.append(rank_one(sim[i,rem],ctx['own'][rem]==i)[0])
                rr=[rank_one(sim[:,a],np.arange(256)==i)[0] for a in np.flatnonzero((ctx['own']==i)&rem)]
                sem_t.append(np.mean(rr,0))
            records.append(dict(mode=mode,indices=indices,solve_s=elapsed,exact_writes=target_metrics(actual[indices],target[indices]),
                                orientation_reversals=int((1.+c<=0).sum()),anchor_native_norm_l2_max=anchor_l2,
                                all_anchor_dirs_preserved=anchor_l2<=1e-4,radial_change_min=float(c.min()),radial_change_max=float(c.max()),
                                weight_relative_fro=float(np.linalg.norm(layer.weight.double().numpy()-W)/np.linalg.norm(W)),
                                unedited_changed_top1=int(np.count_nonzero(np.argmax(sim[OTHER],1)!=np.argmax(osim[OTHER],1))),
                                unedited_embedding_l2_mean=float(np.linalg.norm(replay[OTHER]-orig[OTHER],axis=1).mean()),
                                target_recall=np.mean(addr,0).tolist(),other_captions_i2t=np.mean(sem_i,0).tolist(),
                                other_captions_t2i=np.mean(sem_t,0).tolist(),native_replay_max_error=replay_err))
            weights[f's{seed}_{mode}_{indices[0]}']=layer.weight.numpy().copy()
        results[str(seed)]=dict(direction_constraints=freedom(train,anchors,Y,W,b,B),rows=records)
    np.savez_compressed(HERE/'direction-heads.npz',**weights)
    (HERE/'direction.json').write_text(json.dumps({'rows':results,'heads_sha256':digest(HERE/'direction-heads.npz')},indent=2,allow_nan=False)+'\n')
    print('all three seeds complete')
if __name__=='__main__':
    torch.set_num_threads(1)
    run()
