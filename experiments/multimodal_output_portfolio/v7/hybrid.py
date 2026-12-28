"""Three-time inference with hard, shared late readout budgets."""
if 'sparse_decode' not in globals():
    from tile_policy import (sparse_decode, estimate, event_features, restrict, optimize, COST,
                             QUOTA, train_tiles, np, torch, json)
    from joint import digest


def continue_sparse(pair,params,root,sub,rows,x,idx,jdx,m,l):
    early,late,_=pair
    f,im,e=x
    state,_=early.init(f,e)
    out=early.emit(state,im,e,0)
    # The four requests that stop at 1.25 seconds receive a text-only readout.
    done=~torch.isin(idx,jdx)
    ids=idx[done]
    latest=m[done]
    assert len(ids)==len(jdx)
    c=early.step(*restrict(state,ids),latest)[0]
    tau=(np.log(2)*early.temp[1].tanh()).exp()
    logits=latest.clamp_min(1e-9).log()/tau+.6*early.heads[0](c)
    out[0][ids]=logits.softmax(1)
    # Only purchased rows enter the 1.5 second encoder.
    obs=[]
    for j in jdx.tolist():
        r=rows[j]
        file=root/sub/'PACKETS'/r['packet']
        assert digest(file)==r['sha256']
        with np.load(file,allow_pickle=False) as z:
            image=z['public_image']/255
            feat=np.concatenate((f[j,:4].numpy(),z['public_audio'].flatten(),
                                 image.flatten(),(z['public_video']/255).flatten()))
            obs.append((feat,image))
    y,u=(torch.from_numpy(np.stack(a)) for a in zip(*obs))
    z=(y,u,e[jdx],l)
    h=event_features(restrict(x,jdx),z)
    scores=estimate(params,h).numpy()
    scores[:,::2]=-(1+32*np.abs(scores).max())
    masks=np.concatenate([optimize(part,4*QUOTA) for part in scores.reshape(-1,4,16)])
    costs=512*COST[masks].reshape(-1,4).sum(1)
    assert np.all(masks&1) and max(costs)<=512*4*QUOTA
    updated=sparse_decode(late,z,restrict(out,jdx),masks)
    for target,value in zip(out,updated,strict=True):
        target[jdx]=value
    return out,dict(masks=np.bincount(masks,minlength=16).tolist(),
                    extra_head_macs=(costs+4*512).tolist(),cap=4*512*(QUOTA+1))
