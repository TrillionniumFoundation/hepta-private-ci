"""Post-hoc constrained quadratic calculation. Do not replace the primary decision."""
import argparse
from tempfile import TemporaryDirectory
from pathlib import Path
import json
import numpy as np

from collect import HERE,OLD,REPOS,read,require
from upstream import TAGS,VERIFY,Native,EDIT,a,f,materialize,upstream
from evaluate import count,serialize,verify_scores
from margins import certificate,restrict


def nonnegative(q,linear):
    # Finite passive-set solves for min .5 v'Qv + linear'v, v>=0.
    q = .5*(q+q.T)+1e-12*np.eye(len(q))
    v = np.zeros(len(q))
    active = np.zeros(len(q),bool)
    for sweep in range(10*len(q)+10):
        reduced = q@v+linear
        reduced[active] = np.inf
        if not len(q) or reduced.min()>-1e-12:
            return v,sweep
        active[np.argmin(reduced)] = True
        for _ in range(2*len(q)+2):
            u = np.zeros(len(q))
            u[active] = np.linalg.solve(q[active][:,active],-linear[active])
            drop = (u<=0)&active
            if not drop.any():
                v = u
                break
            denom = v[drop]-u[drop]
            step = np.divide(v[drop],denom,out=np.zeros_like(denom),where=denom>0).min()
            v = v+step*(u-v)
            active[drop&(v<1e-14)] = False
            v[~active] = 0
        else:
            raise ArithmeticError("passive set stalled")
    raise ArithmeticError("active set limit")


def solve(h,history,k,retain,old,bounded):
    def project(rows):
        rows = rows-(rows@k)@k.T
        rows[:,-1] = 0
        return rows
    x = project(h.astype("d"))
    target = a.center(history)
    u,s,v = np.linalg.svd(x,full_matrices=False)
    response = target.T@u
    prior = project(bounded)
    distinct,indices = np.unique(retain,axis=0,return_index=True)
    t = project(distinct.astype("d"))
    scores = old[indices]
    winner = scores.argmax(1)
    i,j = np.nonzero(winner[:,None]!=np.arange(4))
    gaps = scores[i,winner[i]]-scores[i,j]
    c = np.eye(4)[winner[i]]-np.eye(4)[j]
    g = t[i]
    keep = np.linalg.norm(g,axis=1)>1e-11
    gaps,c,g = gaps[keep],c[keep],g[keep]
    gv = g@v.T
    pv = prior@v.T
    ug = g-gv@v
    up = prior-pv@v
    outside = ug@ug.T
    contrast = c@c.T
    eta = .001
    def stage(beta):
        alpha = eta+beta
        inv = 1/(s*s+alpha)
        # The metric is X'X + alpha I. Its inverse is applied only to needed rows.
        start = ((response*s+eta*pv)*inv)@v+(eta/alpha)*up
        inner = ((gv*inv)@gv.T+outside/alpha)*contrast
        scale = np.sqrt(np.diag(inner))
        require(np.all(scale>0),"constraint scaling")
        q = (inner/scale[:,None])/scale[None,:]
        linear = (np.sum((g@start.T)*c,axis=1)+.5*gaps)/scale
        z,steps = nonnegative(q,linear)
        dual = z/scale
        terms = (dual[:,None]*c).T
        raw = start+((terms@gv)*inv)@v+(terms@ug)/alpha
        move = project(a.center(raw.T).T)
        return move,dual,steps
    lo,hi = 0.,0.
    w,dual,steps = stage(0.)
    if a.norm(w)>1.97:
        hi = .001
        while True:
            w,dual,steps = stage(hi)
            if a.norm(w)<=1.97:
                break
            lo,hi = hi,hi*2
            require(hi<512,"norm bracketing")
        for _ in range(18):
            mid = (lo+hi)/2
            proposal,y,ticks = stage(mid)
            if a.norm(proposal)<=1.97:
                w,dual,steps = proposal,y,ticks
                hi = mid
            else:
                lo = mid
    residual = x@w.T-target
    matrix = residual.T@x-(dual[:,None]*c).T@g
    common = -a.energy(residual)-2*float((target*residual).sum())-4*a.norm(matrix)
    gap_cost = float(dual@gaps)
    slack = np.sum((g@w.T)*c,axis=1)+.5*gaps
    return w,dict(observations=len(x),constraints=len(g),positive_dual=int((dual>0).sum()),
                  final_passive_steps=steps,eta=eta,beta=hi,ideal_loss=a.energy(residual),
                  ideal_weight_norm=a.norm(w),min_half_slack=float(slack.min()),
                  half_gap_lower=common-gap_cost,winner_lower=common-2*gap_cost,
                  gradient_residual_norm=a.norm(matrix),dual_gap_cost=gap_cost)

def coincident_cost(train,old_train,target,retained,scores):
    # Conditional statement for tied output functions evaluated on shared hidden keys.
    by_key = {}
    for x,row in zip(retained,scores):
        j = int(row.argmax())
        require(by_key.setdefault(x.tobytes(),j)==j,"identical key has different protected winners")
    count_shared = conflict = 0
    total = 0.
    for x,values in zip(train,old_train+target):
        top = by_key.get(x.tobytes())
        if top is None:
            continue
        count_shared += 1
        pooled = [values[top]]
        for j in np.argsort(-values):
            if j!=top and values[j]>sum(pooled)/len(pooled):
                pooled.append(values[j])
        conflict += int(len(pooled)>1)
        total += a.energy(np.array(pooled)-np.mean(pooled))
    return dict(shared=count_shared,conflicts=conflict,lower=total)


def diagnostic(tag,folder,api,data,primary):
    m,base,k,p,h,train,history,bounded,_ = upstream(tag,folder,api)
    w0 = base[VERIFY]
    wh = w0.astype("d")
    full,stim,meta = data
    require(meta==primary["source"],"same activation trace")
    rows = json.loads((HERE/"EVENTS.json").read_bytes())["rows"]
    repo = np.array([r["repo"]==REPOS[0] for r in rows])
    last = np.array([len(r["events"])-1 for r in rows])
    ticks = np.arange(full.shape[1])[None]
    end = ticks==last[:,None]
    mask = repo[:,None]&end
    early = repo[:,None]&(ticks<last[:,None])
    cross = (~repo)[:,None]&end
    prior_sequences = {str(r["events"]) for r in json.loads(read("commits.json",OLD))}
    novel = np.array([str(r["events"]) not in prior_sequences for r in rows])[:,None]
    x = full[mask]
    old = m.predict(full)
    old4 = old[:,:,4].astype("d")
    anchors = old4[mask]
    old_k = verify_scores(m,k.astype("f"))
    old_s = verify_scores(m,stim).reshape(-1,4)
    old_h = verify_scores(m,h)[train]
    aim = history[train]
    alias = coincident_cost(h[train],old_h,aim,x,anchors)
    shift,optimization = solve(h[train],aim,p,x,anchors,bounded-wh)
    trials = []
    other = np.arange(7)!=4
    exponent = None
    for j in range(17):
        q = (wh+2.**-j*shift).astype("f")
        m.head[VERIFY] = q
        pred = m.predict(full)
        flips = int((pred[:,:,4][mask].argmax(1)!=anchors.argmax(1)).sum())
        drift = a.peak(verify_scores(m,k.astype("f"))-old_k)
        changed = a.norm(q.astype("d")-wh)
        trials.append(dict(exponent=j,flips=flips,drift=drift,norm=changed))
        if not flips and drift<=1e-5 and changed<=2 and np.array_equal(q[:,-1],w0[:,-1]) and np.array_equal(pred[:,:,other],old[:,:,other]):
            exponent = j
            break
    if exponent is None:
        q = w0.copy()
    # Frozen methods are reconstructed only for the extra disjointness breakdown.
    published = primary["cases"]
    previous,stats = restrict(x,anchors,bounded-wh,p)
    require(stats==primary["active"],"primary constraints")
    previous = (wh+2.**-primary["selection"]["exponent"]*previous).astype("f")
    require(f.digest(previous)==published["guard"]["weight"],"primary weight")
    analysis = {}
    for name,w in (("bounded",bounded.astype("f")),("primary",previous),("posthoc",q)):
        m.head[VERIFY] = w
        actual = verify_scores(m,full)
        next_h = verify_scores(m,h)[train]
        next_s = verify_scores(m,stim).reshape(-1,4)
        loss = a.energy(a.center(next_h-old_h-aim))
        base_loss = published["parent"]["loss"]
        gain = (base_loss-loss)/(base_loss-published["bounded"]["loss"])
        out = dict(weight=f.digest(w),loss=loss,retention=gain,
                   earlier=count(old4[early],actual[early]),controls=count(old_s,next_s))
        for key,subset in (("retained",mask),("cross",cross)):
            out[key] = count(old4[subset],actual[subset])
            out[key+"_novel"] = count(old4[subset&novel],actual[subset&novel])
            out[key+"_repeated"] = count(old4[subset&~novel],actual[subset&~novel])
        analysis[name] = out
    proof = certificate(x,anchors,w0,q)
    log = dict(tag=tag,post_hoc=True,calculation=optimization,alias=alias,selection=trials,
               exponent=exponent,comparison=analysis,certificate=proof)
    patch = None
    if exponent is not None and trials[-1]["norm"]>1e-5:
        patch = serialize(q)
        log["patch"] = dict(sha256=f.sha(patch),bytes=len(patch))
    return log,patch


def run(folder,api_dir,save=False,cached=False):
    api = a.api(api_dir)
    primary = json.loads((HERE/"EVIDENCE.json").read_bytes())
    assets = {}
    with TemporaryDirectory(dir=folder) as tmp:
        op = Native(tmp)
        records = []
        for tag,ref in zip(TAGS,primary["sizes"],strict=True):
            if cached:
                with np.load(folder/(tag+"_new.npz")) as src:
                    data = src["h"],src["t"],json.loads(str(src["meta"]))
            else:
                data = materialize(tag,op)
            row,patch = diagnostic(tag,folder,api,data,ref)
            records.append(row)
            if patch is not None:
                assets[tag+"_DIAGNOSTIC.npy"] = patch
            print(tag,row["exponent"],row["comparison"]["posthoc"]["retention"],
                  row["calculation"],row["alias"],flush=True)
    assets["POSTHOC.json"] = (json.dumps(records,allow_nan=False,sort_keys=True,indent=2)+"\n").encode()
    for name,buf in assets.items():
        if save:
            with (HERE/name).open("xb") as stream:
                stream.write(buf)
        else:
            require((HERE/name).read_bytes()==buf,"different "+name)
    print("recorded" if save else "identical",list(assets),flush=True)


if __name__=="__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("mode",choices=("record","verify"))
    cli.add_argument("--api-dir",type=Path,default=HERE.parents[1]/"parameter_field")
    opts = cli.parse_args()
    with TemporaryDirectory(dir=HERE) as tmp:
        folder = Path(tmp)/"fresh"
        f.extract(folder)
        run(folder,opts.api_dir,save=opts.mode=="record")
