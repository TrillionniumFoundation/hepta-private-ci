"""Re-estimate all empirical controls on six-person subsets with an original frozen body."""
import numpy as np
import torch
from forward_data import Context,records,encode,initial,response,signal,gates,proposals,make
from guard_data import divide
from guard_study import weights,require,write,digest

VIEWS=('phase','phase_direct','plain','shock4')


def subset(data,mask):
    return tuple(v[mask] if isinstance(v,np.ndarray) else tuple(x[mask] for x in v) for v in data)


def folds(train):
    return [np.ones(len(train[0]),bool)]+[train[0]!=i for i in np.unique(train[0])]


@torch.no_grad()
def hidden(args,ctx,data,fit):
    _,_,_,events,_,activations,joined,original=args
    _,idx,_,s,cue,_,_=data
    nets=make(ctx,joined,original,encode(activations,events,fit,idx))
    shock=signal(s,cue)
    out=dict(shock=shock)
    for k in ('phase','plain'):
        (net,body,_),x=nets[k]
        early=[initial(net,body,v,k) for v in x]
        h=np.stack([v for v,_ in early])
        r=np.stack([response(net,body,state,a,k) for (_,state),a in zip(early,shock,strict=True)])
        out[k]=h
        out[k+'_r']=r
    return out


def regroup(h,ix,rules=None):
    split={}
    new={}
    for k in ('plain','phase'):
        c=None if rules is None else rules[k]
        f,g,new[k]=gates(h[k][ix],h[k+'_r'][ix],c)
        split[k]=g
    shock=h['shock'][ix]
    direct=None if rules is None else rules['direct']
    split['phase_direct'],new['direct']=divide(shock,split['phase']//2,direct)
    cut=np.quantile(shock,[.25,.5,.75]).tolist() if rules is None else rules['cut']
    new['cut']=cut
    split['shock4']=np.searchsorted(cut,shock,side='left')
    return split,new


def prepare(args,src,receipt,base,dest,out):
    import json
    meta=json.loads(receipt.read_bytes())
    require(digest(args[3])==meta['events'] and digest(args[7])==meta['frozen'],'pinned data')
    ctx=Context(*args[:3],src)
    train=records(args[3],args[4],True)
    states=hidden(args,ctx,train,True)
    ctx.check()
    dest.mkdir(mode=0o700)
    hashes=[]
    with np.load(base/'training.npz',allow_pickle=False) as z:
        for j,ix in enumerate(folds(train)):
            data=subset(train,ix)
            p=data[0]
            w=weights(p)
            q=proposals(data,data,True)
            g,rules=regroup(states,ix)
            require(all(np.min(np.bincount(x,minlength=4))>0 for x in g.values()),'support')
            if not j:
                require(abs(z['q']-q).max()==0 and all(np.array_equal(z[k],g[k]) for k in VIEWS),
                        'all-person check')
            path=dest/f'{j}.npz'
            with path.open('xb') as f:
                np.savez(f,person=p,w=w,q=q,**g)
            spec=dest/f'{j}.json'
            write(spec,rules)
            hashes.append([digest(path),digest(spec)])
    write(out,dict(files=hashes,source=digest(receipt),baseline=digest(base/'training.npz'),
                   rows=len(train[0]),encoder_error=ctx.encoder_difference))
