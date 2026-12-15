"""Fitted and personal innovation laws share a label, a draw and a regime."""
from mixture import (np, sys, Path, V10, json, D, observed, prior, aggregate, scale, project,
                     calibrate, fit, PARAM, residual_bank, LEVELS)
from history import observation, features

# Shrinkage, transfer, amplitude of population and personal innovations.
EXPERTS = (
    (.50,.70, .00,.00, .00,.00),
    (1.0,.70, .00,.00, .00,.00),
    (1.0,.70, .90,.25, .00,.00),
    (.50,.70, .90,.00, .00,.45),
    (.50,.70, .60,.00, .00,.90),
    (.50,.70, .00,.00, .65,.40),
    (.50,.70, .00,.00, .85,.90),
    (1.0,.70, .00,.00, .90,.00),
    (1.0,.70, .00,.00, 1.1,1.1),
)
assert len(EXPERTS) == D


def innovation(seen):
    """Contrasts within the same condition and speaker, using only supplied recordings."""
    rows = []
    for a,v in seen:
        n = len(a)
        if n != len(v) or not (1<=n<=5):
            raise ValueError("expected one to five visible references")
        parts = []
        for h in (a[:,:,24:],v[:,:,12],v[:,:,6:12]):
            t = h.reshape(n,4,-1)
            if n>1:
                r = (t-t.mean(0))*np.sqrt(n/(n-1))
            else:
                r = (t-t.mean(1,keepdims=True))*np.sqrt(4/3)
            # Rotate whole recorded groups, never individual modalities.
            if n==5:
                # Integrate five equally weighted observations over four bins.
                # All five recordings enter. The four output bins have equal mass.
                grid = np.arange(4)[:,None]
                units = np.arange(5)[None,:]
                end = np.minimum(5*(grid+1),4*(units+1))
                start = np.maximum(5*grid,4*units)
                blend = np.maximum(0,end-start)/5
                assert np.allclose(blend.sum(0),.8) and np.allclose(blend.sum(1),1.)
                rr = np.einsum("ij,jkl->ikl",blend,r).reshape(16,-1)
            else:
                rr = r[np.arange(4)%n].reshape(16,-1)
            parts.append(rr-rr.mean(0))
        rows.append(parts)
    return [np.stack(v) for v in zip(*rows,strict=True)]


def models(tr,orig):
    bank = residual_bank(tr,PARAM)
    centers = {a:fit(tr,orig,((a,0.),.7,0.,0.)) for a in (.5,1.)}
    return centers,bank


def output(model,seen):
    centers,bank = model
    obs = observation(seen)
    err = innovation(seen)
    shape = (len(seen),4,D,16,4)
    heads = [np.broadcast_to(np.eye(4)[None,:,None,None,:],shape)]
    for h in range(1,4):
        cols = []
        for a,b,pa,pv,ha,hv in EXPERTS:
            mean = (b if h==1 else 1.) * features(obs,(a,0.),h) + centers[a][h-1]
            shared = (pa if h==1 else pv)*bank[h].transpose(1,0,2)[None]
            personal = (ha if h==1 else hv)*err[h-1][:,None]
            z = mean[:,:,None,:] + shared + personal
            cols.append(np.rint(z.clip(0.,1.)*255)/255)
        heads.append(np.stack(cols,axis=2))
    return heads


def evaluate(tr,model,seen,a,y,cols):
    # Group once as a computational optimization. Identity is not a feature.
    w = scale(tr)
    _,first,ix = np.unique(a,return_index=True,return_inverse=True)
    vals = output(model,[seen[i] for i in first])
    grams, risks = [], []
    for i,j in enumerate(ix):
        gram,risk = project([x[j] for x in vals],[t[i] for t in y],w,cols)
        grams.append(gram)
        risks.append(risk)
    return np.stack(grams),np.stack(risks)


def run(bags,both,digest,saved):
    tr,dev = bags[:2]
    caps = (("limited",json.loads((V10/"cap_lock.json").read_text())["cap"]),
            ("free",5.))
    records = {}
    if saved is not None:
        assert digest==saved["history"]
        base = prior(bags)
        actors = np.concatenate([b[0] for b in bags[2:]])
        truth = [np.concatenate(z) for z in zip(bags[2][2],bags[3][2],strict=True)]
    for name in ("original","archive"):
        if name not in both:
            continue
        seen = both[name]
        model = models(tr,seen[0])
        if saved is None:
            gram,risk = evaluate(tr,model,seen[1],dev[0],dev[2],np.arange(4*D))
            for key,cap in caps:
                records[name+"_"+key] = calibrate(gram,risk,dev[0],cap)
        else:
            for key,cap in caps:
                item = name+"_"+key
                locked = saved["rules"][item]
                if not locked["feasible"]:
                    continue
                counts = np.asarray(locked["counts"])
                assert counts.shape==(4,D) and counts.dtype.kind=="i" and counts.min()>=0
                assert np.all(counts.sum(1)==LEVELS) and locked["moment"]<=cap
                u = counts.ravel()/(4*LEVELS)
                keep = np.flatnonzero(u)
                gram,risk = evaluate(tr,model,seen[2]+seen[3],actors,truth,keep)
                p = u[keep]
                rows = np.column_stack([gram@p@p,risk@p])
                records[item] = aggregate(rows,actors,base)
    if saved is None:
        return dict(history=digest,rules=records)
    return records


if __name__ == "__main__":
    import argparse
    cli = argparse.ArgumentParser()
    cli.add_argument("cache",type=Path)
    cli.add_argument("extra",type=Path)
    cli.add_argument("--history",type=Path)
    cli.add_argument("--lock",type=Path)
    args = cli.parse_args()
    lock = json.loads(args.lock.read_text()) if args.lock else None
    bags,both,_,digest = observed(args.cache,args.extra,args.history,lock and lock["history"])
    print(json.dumps(run(bags,both,digest,lock),allow_nan=False))
