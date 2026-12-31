"""Forward intervals and prefix recovery, independent of any teacher predictions."""
from reset_scope import np,check,S,START,H,ceil,replay,arrays_sha

LOG100 = np.log(100.)
PAD = 128
FPTOL = 2.**-40
HAZARD = 1/128


def step(f,g,total,x,m):
    persistent,uniform = x*f/S,x/16
    p,u = persistent.sum(1),uniform.sum(1)
    a = (persistent*m).sum(1)/p
    b = (uniform*m).sum(1)/u
    z = g*p
    post = z/(z+(1-g)*u)
    joint = post*a+(1-post)*b
    ratio = np.log(p/u)
    total = total+np.logaddexp(np.log1p(-g),np.log(g)+ratio)
    use = (total>=LOG100)&(post>=.5)
    value = np.where(use,joint,b)
    nxt = HAZARD+(1-2*HAZARD)*post
    return dict(series=a,cold=b,ratio=ratio,post=post,joint=joint,score=total,use=use,
                value=value,next_prior=nxt,prior=g)


def vote(z,h):
    return np.where(abs(z)<.125,h,z)>0


def areas(old,gate,acc,y,h):
    """Distances in integer units H. Read no weights from a reference run."""
    check(((old>=0)&(old<=256*2048*H)).all())
    evidence = old+PAD
    odds = gate+evidence
    radius = np.minimum(1.,odds/(4*H)+FPTOL)
    newgate = odds-odds//64+PAD
    newacc = acc+evidence+PAD
    sum_rad = newacc/H+FPTOL
    mean_rad = old/(2*H)+FPTOL
    joint_rad = (np.minimum(1.,y["post"]+radius)*mean_rad+
                 radius*np.abs(y["series"]-y["cold"])+4*FPTOL)
    lo = y["score"]-sum_rad
    hi = y["score"]+sum_rad
    plow = y["post"]-radius
    phigh = y["post"]+radius
    # Include the exact equality in the accepted branch.
    certain = (lo>=LOG100)&(plow>=.5)
    possible = (hi>=LOG100)&(phigh>=.5)
    # The final positive-vote predicate is monotone in the chosen score.
    a = vote(y["joint"]-joint_rad,h)
    b = vote(y["joint"]+joint_rad,h)
    cold = vote(y["cold"],h)
    pos = (possible&b)|(~certain&cold)
    neg = (possible&~a)|(~certain&~cold)
    check((pos|neg).all())
    areas = dict(series_rad=mean_rad,post_rad=radius,score_rad=sum_rad,
                 ratio_rad=evidence/H,joint_rad=joint_rad,
                 score_uncertain=(lo<LOG100)&(hi>=LOG100),
                 post_uncertain=(plow<.5)&(phigh>=.5),
                 use_uncertain=possible&~certain,uncertain=pos&neg)
    return newgate,newacc,areas


def recover(lm,m,h,unstable,raw):
    """Batch the exact prefixes needed at each uncertain final vote."""
    t,n = unstable.shape
    active = np.logical_or.accumulate(unstable[::-1],axis=0)[::-1]
    output = raw.copy()
    weights = np.tile(np.array(START,"<u4"),(n,1))
    g = np.full(n,.1)
    total = np.zeros(n)
    for j in range(t):
        idx = np.flatnonzero(active[j])
        if not len(idx):
            break
        scale = lm[idx,j]
        x = np.exp(scale-scale.max(1,keepdims=True))
        q = step(weights[idx],g[idx],total[idx],x,m[idx,j])
        chosen = unstable[j,idx]
        output[j,idx[chosen]] = vote(q["value"][chosen],h[idx[chosen],j])
        if j+1<t:
            keep = active[j+1,idx]
            nxt = idx[keep]
            if len(nxt):
                weights[nxt] = replay(weights[nxt],x[keep])
                g[nxt] = q["next_prior"][keep]
                total[nxt] = q["score"][keep]
    return output,int(active[1:].sum())


def forward(lm,m,h,base):
    """HIA history is strictly pre-update for the current vote."""
    n,t,_ = lm.shape
    gate = np.zeros(n,"<i8")
    acc = np.zeros(n,"<i8")
    prior = np.full(n,.1)
    total = np.zeros(n)
    result = {}
    for j in range(t):
        x = np.exp(lm[:,j]-lm[:,j].max(1,keepdims=True))
        y = step(base["history"][j],prior,total,x,m[:,j])
        check(np.array_equal(y["series"],base["means"][j]))
        gate,acc,area = areas(base["cert"][j],gate,acc,y,h[:,j])
        y.update(area)
        prior,total = y.pop("next_prior"),y["score"]
        y["raw"] = vote(y["value"],h[:,j])
        for name,v in y.items():
            if name not in result:
                result[name] = np.empty((t,n),v.dtype)
            result[name][j] = v
    result["safe"],cost = recover(lm,m,h,result["uncertain"],result["raw"])
    seal = dict(persistent=base["sealed"],recursive=base["trace"],replayed=cost,
                selected=arrays_sha(result["safe"]),raw=arrays_sha(result["raw"]),
                gates=arrays_sha(result["score"],result["post"],result["use"]),
                intervals=arrays_sha(result["score_rad"],result["post_rad"],
                                     result["joint_rad"],result["uncertain"]))
    return result,seal
