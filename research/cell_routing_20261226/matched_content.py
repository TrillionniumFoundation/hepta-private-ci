"""Post-hoc coordinate attribution, target mismatch and preprocessing controls."""
import json
from pathlib import Path
import sys
import torch

import matched_readout as match
from matched_readout import need, jt, base, package

PLAN = "e8ba84e07ab377615a9e25ea92e7a1f6e350023f"
NAMES = ("zero","length","pair","no_length","edit","composed")


def totals(err,mask):
    hidden = ~mask
    return ((err*hidden).sum(1)/hidden.sum(1)).reshape(-1,14).mean(0)


def compact(x):
    return [float(x[[j for j in range(14) if (j+1).bit_count()==k]].mean()) for k in (1,2,3)]


def model(n,seed):
    return jt.net.JointClockPortfolio(n,width=6,horizon=4,seed=seed).double()


def old_report(z,m,w,controls,reference):
    inputs = jt.expand(z,(1,2,3))
    x,mask = inputs
    # One direction is enough for the control; retain separate weights for
    # the paired comparison in the original experiment.
    pred = match.predict(m,(w,w),*controls,x,mask)
    measures = {}
    gap = 0.
    for key in NAMES:
        diff = (x-pred[key])**2
        length = totals(diff[:,:,-1]/30,mask)
        symbols = totals(diff[:,:,:-1].sum(-1)/30,mask)
        expected = torch.tensor(reference["mse"][key],dtype=torch.double)
        gap = max(gap,float((length+symbols-expected).abs().max()))
        measures[key] = dict(length=compact(length),symbols=compact(symbols))
    need(gap<1e-10,"original decomposition")
    return dict(max_gap=gap,scores=measures)


def constants(a,scheme):
    mean = a.mean(0,keepdim=True)
    axes = (0,2) if scheme=="language" else (0,)
    sd = ((a-mean).square().mean(axes,keepdim=True)).sqrt()
    scale = torch.where(sd==0,1.,sd)
    need(bool((scale>0).all()),"scale")
    return mean,scale


def fit(x,model):
    train = jt.expand(x,(1,))
    design = match.features(model,train)
    target = train[0].transpose(0,1)
    return design,target,jt.ridge(design,target)


def rows_by_id(y):
    return y.repeat_interleave(4,0).transpose(0,1)


def pair_fit(x,y):
    return jt.ridge(jt.extend(x.transpose(0,1)),y.flatten(1).unsqueeze(0).expand(4,-1,-1))


def pool(p,mask):
    # p is indexed by original ID, input source, target and output coordinate.
    weights = mask[:14].double()/mask[:14].sum(1,keepdim=True)
    return torch.einsum("ms,bstk->bmtk",weights,p).flatten(0,1)


def visible(m,z):
    x,mask = jt.expand(z,(1,2,3))
    many = match.features(m,(x,mask))
    mirror = match.features(m,(torch.where(mask[...,None],x,-x),mask))
    need(torch.equal(many,mirror),"hidden")
    return many,mask


def read(feat,w,mask):
    pred = feat.bmm(w).transpose(0,1)
    singles = pred.reshape(-1,14,4,29)[:,[0,1,3,7]]
    return pred,pool(singles,mask)


def linear(x,w,mask):
    v = jt.extend(x.transpose(0,1)).bmm(w)
    return pool(v.transpose(0,1).reshape(-1,4,4,29),mask)


def score(z,means,ls,m,w):
    mu,sd = means
    u = z[:,:,:-1]
    features,mask = visible(m,(u-mu)/sd)
    target = u.repeat_interleave(14,0)
    preds = dict(mean=torch.zeros_like(target))
    for a,params in w.items():
        clock,composed = read(features,params["edit"],mask)
        preds["edit"+a] = clock
        preds["composed"+a] = composed
        preds["pair"+a] = linear((u-mu)/sd,params["pair"],mask)
        preds["length"+a] = linear((z[:,:,-1:]-ls[0])/ls[1],params["length"],mask)
    return {k:compact(totals((v*sd+mu-target).square().mean(-1),mask))
            for k,v in preds.items()}


def withdrawal(m,train,means,x,y,z):
    old_mu,old_sd = means
    keep = torch.arange(len(train))%4!=0
    # The old-coordinate projection with deletion matches the algebra of
    # the summary over the three remaining shards, without refitting moments.
    w = jt.ridge(x[:,keep.repeat_interleave(4)],y[:,keep.repeat_interleave(4)])
    stat = []
    for j in (1,2,3):
        idx = (torch.arange(len(train))%4==j).repeat_interleave(4)
        stat.append(match.reduce_qr(x[:,idx],y[:,idx],0.))
    r,g,_ = match.aggregate(stat)
    n = 4*int(keep.sum())
    gram = r.transpose(1,2).bmm(r)
    gram.diagonal(dim1=1,dim2=2).add_(n*match.LAMBDA)
    ws = torch.linalg.solve(gram,r.transpose(1,2).bmm(g))
    need(float((w-ws).abs().max())<1e-8,"summary removal")
    fresh = train[keep]
    mu,sd = constants(fresh,"language")
    _,_,wf = fit((fresh-mu)/sd,m)
    old_x,mask = visible(m,(z-old_mu)/old_sd)
    new_x,_ = visible(m,(z-mu)/sd)
    a,b = (old_x.bmm(p).transpose(0,1)*old_sd+old_mu for p in (w,ws))
    c = new_x.bmm(wf).transpose(0,1)*sd+mu
    diff = (a-c).abs()[~mask]
    err = float((a-b).abs().max())
    need(err<1e-8,"fixed coordinates")
    return dict(weight_max_gap=float((w-ws).abs().max()),same_scale_max_gap=err,
                refit_max_gap=float(diff.max()),refit_rms_gap=float(diff.square().mean().sqrt()),
                changed_coordinates=int((diff>1e-10).sum()),coordinates=diff.numel())


@torch.no_grad()
def audit(path,original):
    need(jt.digest(match.__file__)=="7151190b9e97dadc5a26655745810012cd01d2a582d04ad33e8061042db9ce66","prior source")
    need(jt.digest(original)=="8ef35fa755d6d378267bd87081967dcce88e081412311b6006c3209dca11e46d","prior result")
    prior = json.loads(original.read_bytes())
    groups,meta = match.inputs(path)
    need(meta==prior["meta"],"same IDs")
    output = []
    for ref in prior["runs"]:
        n,seed = ref["n"],ref["seed"]
        a,s,h = match.standardize(groups,n)
        m = model(30,seed)
        train = jt.expand(a,(1,))
        w = jt.ridge(match.features(m,train),train[0].transpose(0,1))
        base.assign(m,w)
        ctrl = match.controls(a,train)
        parts = {label:old_report(z,m,w,ctrl,ref["dev"][label])
                 for label,z in (("shared",s),("excluded",h))}
        raw = groups[0][:n]
        letters,ln = raw[:,:,:-1],raw[:,:,-1:]
        ls = constants(ln,"language")
        values = {}
        for scheme in ("language","column"):
            mu,sd = constants(letters,scheme)
            a = (letters-mu)/sd
            m = model(29,seed)
            x,y,wt = fit(a,m)
            params = {}
            for key,b in (("",a),("_offset",a.roll(1,0))):
                params[key] = dict(edit=wt if not key else jt.ridge(x,rows_by_id(b)),
                                   pair=pair_fit(a,b),length=pair_fit((ln-ls[0])/ls[1],b))
            values[scheme] = {name:score(g,(mu,sd),ls,m,params)
                              for name,g in zip(("shared","excluded"),groups[1:],strict=True)}
            if scheme=="language":
                removed = withdrawal(m,letters,(mu,sd),x,y,torch.cat(groups[1:],0)[:,:,:-1])
        output.append(dict(n=n,seed=seed,parts=parts,content=values,removal=removed))
        print(n,seed,"complete",flush=True)
    return dict(source=jt.digest(__file__),reference=jt.digest(original),plan=PLAN,
                meta=meta,active=False,settlement=False,rows=output)


if __name__=="__main__":
    torch.set_num_threads(1)
    torch.set_num_interop_threads(1)
    torch.use_deterministic_algorithms(True)
    p,f,d = map(Path,sys.argv[1:])
    report = audit(p,f)
    with d.open("xb") as out:
        out.write(package(report))
