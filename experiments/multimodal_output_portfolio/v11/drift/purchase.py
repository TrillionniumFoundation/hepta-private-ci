"""Buy additional reference recordings when predicted continuation improves a CE.

Evaluation constructs counterfactual outcomes for all plans. The sequential
controller below requests each new observation only after making its decision.
"""
from review import (c, m, np, Path, json, sys, scores, observed, fit, PARAM,
                    residual_bank, LIMIT, weights, profile)
from residual import restrict


def view(reference):
    # Only the purchased reference. No ID, query target or as-yet unseen recording.
    audio, video = reference
    feats = []
    for a in (audio, video.reshape(*video.shape[:3],-1)):
        feats.extend([a.mean(), a.std(), a.mean(-1).std(), a.std(2).mean(),
                      a.std(1).mean(), np.mean(np.diff(a,axis=2)**2)**.5,
                      np.mean((a[:,:,0]-a[:,:,-1])**2)**.5])
    return np.array(feats)


def subset(data, mask):
    return [d for d, keep in zip(data,mask,strict=True) if keep]


def by_law(tr, seen, context, y, spec):
    return scores(tr, fit(tr,seen,spec), residual_bank(tr,PARAM), spec, context, y)


def matrices(bags, both, lock):
    tr = bags[0]
    actor = tr[0]
    full_y = [np.concatenate(vals) for vals in zip(bags[2][2],bags[3][2],strict=True)]
    contexts, training, measured = [], [], []
    for mode in ("neutral","original","archive"):
        if mode not in lock["rules"]:
            continue
        spec = lock["rules"][mode]["spec"]
        seen = both[mode][0]
        out = np.empty((len(actor),2))
        for fold in range(4):
            test = (actor//4)%4 == fold
            fit_rows = restrict(tr,~test)
            assert set(fit_rows[0]).isdisjoint(actor[test])
            out[test] = by_law(fit_rows,subset(seen,~test),subset(seen,test),
                               restrict(tr,test)[2],spec)
        context = both[mode][2]+both[mode][3]
        train_features = c.average(np.stack([view(g) for g in seen]),actor)
        training.append((train_features, c.average(moment(out),actor)))
        contexts.append(context)
        measured.append(by_law(tr,seen,context,full_y,spec))
    return training, contexts, np.stack(measured)


def moment(out):
    h = out[:,0]
    return np.exp(m.ETA*(h+np.maximum(0.,h-LIMIT)))*out[:,1]


def ridge(x,y):
    mean = x.mean(0)
    std = np.maximum(.001,x.std(0))
    z = (x-mean)/std
    offset = y.mean()
    coef = np.linalg.solve(z.T@z+len(z)*np.eye(z.shape[1]),z.T@(y-offset))
    return np.r_[coef/std,offset-(coef/std)@mean]


def train(training, fee):
    """Backward regression with group-held-out stop/continue decisions."""
    visits = (1,4,16)
    future = training[-1][1].copy()
    models = []
    for stage in range(len(training)-2,-1,-1):
        price = fee*(visits[stage+1]-visits[stage])
        x, stop = training[stage]
        go = np.exp(m.ETA*price)*future
        y = stop-go
        models.insert(0,ridge(x,y))
        # Construct out-of-fold continuation values for the previous regression.
        for k in range(4):
            mask = np.arange(len(x))%4 == k
            w = ridge(x[~mask],y[~mask])
            accept = x[mask]@w[:-1]+w[-1]>0
            future[mask] = np.where(accept,go[mask],stop[mask])
    return models


def decide(models, fetch):
    for i, w in enumerate(models):
        z = view(fetch(i))
        if not np.isfinite(z).all():
            raise ValueError("invalid visible reference")
        if z@w[:-1]+w[-1] <= 0.:
            return i
    return len(models)


def evaluate(training, contexts, outcomes, actor):
    report = []
    for fee in (0., .001, .004):
        models = train(training,fee)
        picked = np.array([decide(models, lambda k:contexts[k][i]) for i in range(len(actor))])
        record = {}
        for name, level in [(k,np.full(len(actor),k)) for k in range(len(contexts))]+[("adaptive",picked)]:
            rows = outcomes[level,np.arange(len(level))]
            obs = np.array([1,4,16])[level]
            groups = c.average(moment(rows)*np.exp(m.ETA*fee*(obs-1)),actor)
            val = profile(rows,actor)
            record[str(name)] = dict(composite_ce=float(np.log(groups.mean())/m.ETA),
                                     observations=float(weights(actor)@obs),
                                     requests=np.bincount(level,minlength=len(contexts)).tolist(),
                                     H=val["H"],R=val["R"],above=val["above"])
        report.append(dict(fee=fee, plans=record))
    return report


if __name__ == "__main__":
    lock = json.loads(Path(sys.argv[3]).read_text())
    args = list(map(Path,sys.argv[1:3]))
    history = Path(sys.argv[4]) if len(sys.argv) == 5 else None
    bags, both, _, digest = observed(*args,history,lock["history"])
    assert lock["history"] == digest
    records = evaluate(*matrices(bags,both,lock),np.concatenate([b[0] for b in bags[2:]]))
    print(json.dumps(records, allow_nan=False))
