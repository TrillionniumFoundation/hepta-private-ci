"""Revoke additional references. A temporal correction model for original V10 inputs."""
from mixture import (np, sys, Path, V10, json, D, prior, aggregate, scale, project,
                     calibrate, PARAM, residual_bank, LEVELS)
from pose import augment, local_mean

# correction gain, audio spread, visual spread, prefix-motion spread
OPTIONS = (
    (0.,0.,0.,0.), (0.,.9,0.,0.), (0.,.9,.3,0.),
    (1.,0.,0.,0.), (1.,.9,0.,0.), (1.,.9,.3,0.),
    (1.,.8,.2,.7), (.5,.8,.2,1.), (0.,.7,.5,.6),
)
assert len(OPTIONS)==D


def fields(z, head):
    """Per-coordinate prefix statistics shared across speakers."""
    n,t,d = z.shape
    mean = z.mean(1)
    pos = np.linspace(-1.,1.,t)
    cols = [mean,z.std(1),z[:,0]-mean,z[:,-1]-mean,
            np.einsum('t,ntj->nj',pos,z)/t,
            np.einsum('t,ntj->nj',pos**2-pos.dot(pos)/t,z)/t,
            np.abs(np.diff(z,axis=1)).mean(1)]
    if head==1:
        def neighbors(u):
            v = np.pad(u,((0,0),(1,1)),mode="edge")
            return [v[:,2:]-u,v[:,:-2]-u]
    else:
        def neighbors(u):
            v = np.pad(u.reshape(n,10,10),((0,0),(1,1),(1,1)),mode="edge")
            return [v[:,a:a+10,b:b+10].reshape(n,d)-u
                    for a,b in ((0,1),(1,0),(1,2),(2,1))]
    for j in (0,1,3):
        cols.extend(neighbors(cols[j]))
    return np.stack(cols,axis=-1)


def learn(tr):
    _,x,y,(frames,sound) = tr
    base = local_mean(tr,x,PARAM)
    coefficients = []
    for head in (1,2,3):
        z = sound if head==1 else frames
        f = fields(z,head)
        center = f.mean(0)
        sc = np.maximum(.02,f.std((0,1)))
        cov = ((f-center)/sc).reshape(-1,f.shape[-1])
        res = (y[head]-base[head]).reshape(len(x),4,-1,z.shape[-1]).mean(2)
        rhs = res.transpose(0,2,1).reshape(len(cov),4)
        coef = np.linalg.solve(cov.T@cov+len(cov)*np.eye(cov.shape[1]),cov.T@rhs)
        coefficients.append((center,sc,coef))
    return coefficients,residual_bank(tr,PARAM)


def correction(coeff,frames,sound):
    out = []
    for head,(center,scale_,coef) in enumerate(coeff,1):
        z = sound if head==1 else frames
        val = (fields(z,head)-center)/scale_
        delta = (val@coef).transpose(0,2,1)
        out.append(np.tile(delta,(1,1,(24,1,6)[head-1])))
    return out


def generation(tr,model,x,frames,sound):
    """Original prefix only. Targets and complete reference files are absent."""
    if frames.shape!=(len(x),5,100) or sound.shape!=(len(x),20,40):
        raise ValueError("a V10 prefix is required")
    coeff,bank = model
    mu = local_mean(tr,x,PARAM)
    corr = correction(coeff,frames,sound)
    motion = frames-frames.mean(1,keepdims=True)
    # Five trajectories and sign-reversals. Center within each actor.
    walk = np.arange(16)[:,None]+np.arange(6)
    ids = np.minimum(walk%8,8-walk%8)
    path = motion[:,ids]*np.where(np.arange(16)<8,1.,-1.)[None,:,None,None]
    path -= path.mean(1,keepdims=True)
    local = [None,None,path[:,:,0],path.reshape(len(x),16,600)]
    heads = [np.broadcast_to(np.eye(4)[None,:,None,None,:],(len(x),4,D,16,4))]
    for j in (1,2,3):
        choices = []
        for gain,a,v,g in OPTIONS:
            base = mu[j]+gain*corr[j-1]
            noise = (a if j==1 else v)*bank[j].transpose(1,0,2)[None]
            if j>1:
                noise = noise+g*local[j][:,None]
            choices.append(np.rint((base[:,:,None,:]+noise).clip(0.,1.)*255)/255)
        heads.append(np.stack(choices,axis=2))
    return heads


def problem(tr,model,bag,cols):
    actor,x,y,(frames,sound) = bag
    w = scale(tr)
    h,r = [],[]
    for i in range(0,len(x),8):
        s = slice(i,i+8)
        laws = generation(tr,model,x[s],frames[s],sound[s])
        for p,t in zip(zip(*laws),zip(*(a[s] for a in y)),strict=True):
            gram,cost = project(p,t,w,cols)
            h.append(gram)
            r.append(cost)
    return np.stack(h),np.stack(r)


def run(bags,saved):
    tr,dev = bags[:2]
    model = learn(tr)
    cap = json.loads((V10/"cap_lock.json").read_text())["cap"]
    if saved is None:
        h,r = problem(tr,model,dev,np.arange(4*D))
        return dict(limit=calibrate(h,r,dev[0],cap), unconstrained=calibrate(h,r,dev[0],5.))
    base = prior(bags)
    actors = np.concatenate([b[0] for b in bags[2:]])
    report = {}
    for name,lock in saved.items():
        if not lock["feasible"]:
            continue
        counts = np.array(lock["counts"])
        assert counts.dtype.kind=="i" and counts.min()>=0 and np.all(counts.sum(1)==LEVELS)
        u = counts.ravel()/(4*LEVELS)
        cols = np.flatnonzero(u)
        q = u[cols]
        scores = []
        for bag in bags[2:]:
            h,r = problem(tr,model,bag,cols)
            scores.append(np.column_stack([h@q@q,r@q]))
        report[name] = aggregate(np.concatenate(scores),actors,base)
    return report


if __name__ == "__main__":
    import argparse
    cli = argparse.ArgumentParser()
    cli.add_argument("cache",type=Path)
    cli.add_argument("extra",type=Path)
    cli.add_argument("--lock",type=Path)
    args = cli.parse_args()
    lock = json.loads(args.lock.read_text()) if args.lock else None
    print(json.dumps(run(augment(args.cache,args.extra),lock),allow_nan=False))
