"""A continuous one-dimensional worst-case check, followed by local output margin corrections."""
import numpy as np


def minimum(u,v,bias,a,b,c,lo=.5,hi=1.5):
    """Broadcast arrays of m(r) = (u+v*r)/sqrt(a+2*b*r+c*r*r)+bias."""
    if not 0<lo<hi:
        raise ValueError("interval")
    def at(r):
        den = a+r*(2*b+c*r)
        if not np.all(den>0):
            raise ValueError("invalid normalization")
        return (u+v*r)/np.sqrt(den)+bias
    left,right = at(lo),at(hi)
    point = np.where(left<=right,lo,hi)
    lower = np.minimum(left,right)
    slope = v*b-u*c
    # An interior minimum needs a negative-to-positive derivative sign change.
    root = np.full_like(lower,lo)
    np.divide(u*b-v*a,slope,out=root,where=slope>0)
    keep = (root>lo)&(root<hi)
    if np.any(keep):
        value = at(np.where(keep,root,lo))
        better = keep&(value<lower)
        point = np.where(better,root,point)
        lower = np.where(better,value,lower)
    if not np.isfinite(lower).all():
        raise ValueError("non-finite margin")
    return lower,point


def robust(net,data,targets):
    import torch
    from torch.nn import functional as fn
    from ..joint.bank import observe, view
    from ..hull.gate import make_row
    from ..margin.update import advance
    from ..solve import center, need, pre
    panel = observe(net,data)
    block = net.gpt_neox.layers[5].post_attention_layernorm
    last = net.gpt_neox.final_layer_norm
    e = net.embed_out.weight.double()
    bias = (e@last.bias.double()).numpy()
    out = e*last.weight.double()
    scale = float(fn.gelu(torch.tensor(8.)))
    units,evidence = [],[]
    for k,target in enumerate(targets):
        frozen = view(panel,k)
        row,cert = make_row(frozen.x.numpy(),block.weight.numpy(),block.bias.numpy(),8)
        row = torch.from_numpy(row).float()
        gate = pre(frozen.x,row).flatten()
        need(float((gate[:4]-8).abs().max())<=1e-3 and float(gate[4:].max())<=-7.999)
        z = center(frozen.remainder[:4].double())
        a = (z.square().mean(-1,keepdim=True)+last.eps).numpy()
        w = (out@z.T).T.contiguous().numpy()
        u = w[:,target:target+1]-w
        diff = bias[target]-bias
        proposal = torch.zeros(128,dtype=torch.float64)
        best = -float("inf")
        updates,stalled = 0,False
        for it in range(65):
            # Check the installed binary32 direction, not a higher precision private copy.
            column = (proposal/scale).float()
            d = center(column.double()*scale)
            b = (z@d/len(d)).numpy()[:,None]
            c = float(d.square().mean())
            words = (out@d).numpy()
            margin,point = minimum(u,words[target]-words,diff,a,b,c)
            margin[:,target] = np.inf
            i,j = np.unravel_index(margin.argmin(),margin.shape)
            low,r = float(margin[i,j]),float(point[i,j])
            if low>best:
                best,selected,where,iteration = low,column.clone(),r,it
            if low>=.5 or it==64:
                break
            rival = center(out[target]-out[int(j)])
            step = advance(z[int(i)]+r*d,rival,float(diff[j]),r,last.eps)
            if step is None:
                stalled = True
                break
            proposal = d+step
            updates += 1
        units.append(torch.cat([row,selected]))
        evidence.append(dict(worst=best,ratio=where,steps=updates,chosen=iteration,
                             stalled=stalled,qualified=best>=.5))
    return torch.stack(units),dict(units=evidence,backward=0)
