"""Pair loss, probability checks, no-write calibration, sparse interventions and prefix controls."""
from route import Circuit, SCALE, RADIUS, FLAT, Pairs, Reach, Path, np, norm, softmax, log_softmax
from route import minimize_line, require
import sys
import csv
import json
import itertools


def save(path, rows):
    with path.open("w") as f:
        writer = csv.DictWriter(f,list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def pair_range(day,y,z):
    target = y.copy()
    missing = np.flatnonzero(y<0)
    values = []
    for labels in itertools.product(range(7),repeat=len(missing)):
        target[missing] = labels
        values.append(Pairs(day,target).loss(z)-FLAT)
    return min(values),max(values)


def quality(y, z, prior, fit, test):
    center = z[fit].mean(0)
    x = z[fit]-center
    truth = x[np.arange(len(x)),y[fit]]
    def slope(t):
        return ((softmax(np.log(prior)+t*x, axis=1)*x).sum(1)-truth).mean()
    t = minimize_line(slope)
    q = log_softmax(np.log(prior)+t*(z[test]-center),axis=1)
    return t,q


def nll(y,z):
    return -log_softmax(z,axis=1)[np.arange(len(y)),y].mean()


def score(c,z,name,meta):
    a = c.a
    train = c.fit & (a.y>=0)
    test = c.tst & (a.y>=0)
    y = a.y[test]
    k = c.panel
    p = z.argmax(1)
    p0 = a.z0.argmax(1)
    z8 = np.log(a.beta+a.alpha*softmax(z,axis=1))
    pair = k.pairs.loss(z[test])
    val_pairs = Pairs(a.day[c.dev], a.y[c.dev])
    pair_val = val_pairs.loss(z[c.dev])
    static_t, static_q = quality(a.y,z,c.hist,train,test)
    val_t, val_q = quality(a.y,z,c.hist,c.dev,test)
    rows = []
    for idx in range(3,9):
        day = a.days[idx]
        m = a.day==day
        good = m & (a.y>=0)
        d = Pairs(a.day[good],a.y[good])
        lo,hi = pair_range(a.day[m],a.y[m],z[m])
        temp = dict(arm=name,date=str(np.datetime64(int(day),"D")),
                    raw_gap=d.loss(z[good])-FLAT, min_gap=lo, max_gap=hi)
        for width in (1,2,3,9):
            history = (a.day>=a.days[max(0,idx-width)]) & (a.day<day) & (a.y>=0)
            t, q = quality(a.y,z,c.hist,history,good)
            for key, value in dict(t=t,nll=nll(a.y[good],q),pair=d.loss(q)).items():
                temp[f"{key}_{width}"] = value
        rows.append(temp)
    def mean(key):
        return np.mean([r[key] for r in rows])
    rawg = np.array([r["raw_gap"] for r in rows])
    roll = {}
    for width in (1,2,3,9):
        for key in ("nll","pair"):
            roll[f"roll_{key}_{width}"] = mean(f"{key}_{width}")
    named = dict(arm=name,**meta, val_pair=pair_val, test_pair=pair,
                 raw_nll=nll(y,z[test]), v8_nll=nll(y,z8[test]), v8_pair=k.pairs.loss(z8[test]),
                 total_flips=int(sum(p!=p0)), lost_hits=int(((p!=p0)&(p0==a.y)).sum()),
                 hits=int((p[test]==y).sum()), good_days=int((rawg < -1e-12).sum()),
                 worst_drop_day=(rawg.sum()-rawg.min())/5,
                 completed_min=mean("min_gap"),completed_max=mean("max_gap"),
                 fit_t=static_t, val_t=val_t, refit_nll=nll(y,static_q),
                 val_refit_nll=nll(y,val_q),**roll)
    if name == "early177":
        named["v8_nll"] = None
        named["v8_pair"] = None
    return named,rows


def variants(c):
    rng = np.random.default_rng(231820)
    a = c.a
    src = a.z0
    yield "source",src,None
    yield "early177",np.broadcast_to(np.log(c.hist),src.shape),None
    # External temperatures. Do not charge these against the physical row budget.
    yield "external_quarter",.25*src,None
    yield "external_half",.5*src,None
    yield "external_eighth",.125*src,None
    for preserve,n in [(False,5),(False,6),(True,6),(True,7),(True,12),(True,32)]:
        label = ("keep" if preserve else "free")+str(n+1)
        S,v = c.proposal(n,preserve)
        yield label,*c.physical(SCALE,S,v)
        if label not in ("free7","keep8","keep33"):
            continue
        for kind in ["pair","energy","ce"]:
            vs = c.adam(S,preserve,kind)
            yield label+"_adam_"+kind,*c.physical(SCALE,S,vs)
        if label=="free7":
            for r2 in [.044,.045,.046,.047]:
                s2, w2 = c.proposal(n,preserve,radius=r2)
                yield "free7_"+str(r2),*c.physical(SCALE,s2,w2,radius=r2)
        if label=="keep8":
            off,r,h,j = c.region(S)
            for number in range(12):
                rnd = rng.standard_normal(len(S))
                off[S] = c.project(rnd,r,h,j,True)
                yield f"keep8_random{number}",*c.physical(SCALE,S,off)
            b = c.B
            # Remove B, retaining exactly the same proposed A values.
            trial = c.v0.copy()
            trial[S] = b*(v[S]+c.p[S])/SCALE-c.p[S]
            yield "keep8_noB",*c.physical(b,S,trial)
            yield "keep8_onlyB",*c.physical(SCALE,np.array([],dtype=int),c.v0)
            for removed in S:
                remain = S[S!=removed]
                yield "keep8_dropA"+str(removed),*c.physical(SCALE,remain,v)
            for r2 in [.025,.030,.035,.040,.045,.047,.0473,.048]:
                s2, w2 = c.proposal(n,preserve,radius=r2)
                yield "keep8_"+str(r2),*c.physical(SCALE,s2,w2,radius=r2)


def main(root,out):
    c = Circuit(root)
    reach = Reach(c)
    summary = reach.report()
    out.mkdir(parents=True,exist_ok=True)
    scores = []
    daily = []
    keys = {k:None for k in ("words","raw_l2","radius","shift","hash","aggregate")}
    for name,z,meta in variants(c):
        res,rows = score(c,z,name,meta or keys)
        if name=="keep8":
            require(res["total_flips"]==0 and res["test_pair"] < FLAT,"protected witness")
        if name=="free7":
            require(res["words"]==7 and res["test_pair"] < FLAT,"free witness")
        scores.append(res)
        if name in ("source","early177","keep8","free7","keep33","keep8_adam_pair","external_quarter"):
            daily.extend(rows)
    summary["method_roles"] = {
        "radius": "absolute offset from the historical parent effective row",
        "shift": "effective-row displacement from the archived source",
        "external": "no word writes, external inverse temperatures",
        "test": "retrospective, not blind",
    }
    save(out/"comparison.csv",scores)
    save(out/"daily.csv",daily)
    summary.update(num_rows=len(scores), num_rollback=c.nundo,
                   top1_parent_margin=c.delta, known=len(c.panel.y), flat=FLAT,
                   sparse_radius=RADIUS, factor_norm_limit=1, chosen_on_validation=min(
                       (row for row in scores if row["arm"] in ("source","free7","keep8","keep13","keep33")),
                       key=lambda r:r["val_pair"])["arm"])
    (out/"summary.json").write_text(json.dumps(summary, indent=2,allow_nan=False)+"\n")
    print(summary)


if __name__=="__main__":
    main(Path(sys.argv[1]),Path(sys.argv[2]))
