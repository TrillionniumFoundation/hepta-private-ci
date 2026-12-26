"""Supplement: force candidates to agree on both original and active duration."""
from collections import defaultdict
from unittest.mock import patch
from common import get_data, branch_context, save, pen, np, HERE, retrieve, edits
import write


def groups_for(samples):
    keys = defaultdict(list)
    for i,a in enumerate(samples):
        duration = tuple(int(np.ptp(np.flatnonzero(np.any(x!=0,axis=0)))+1) for x in (a[:2],a[2:]))
        if duration[0] != duration[1]:
            raise ValueError("stream length mismatch")
        keys[(a.shape[1],*duration)].append(i)
    return [np.array(ids) for ids in keys.values() if len(ids)>=3]


def successes(x,y,groups):
    out = []
    for ids in groups:
        scores = x[ids] @ y[ids].T
        best = np.zeros(len(ids))
        for z in (scores,scores.T):
            win = z==z.max(1,keepdims=True)
            best += .5*win.diagonal()/win.sum(1)
        out.append(best.sum())
    return np.array(out)


def intervals(table,counts,draws):
    rate = {k:np.mean(v,axis=0) for k,v in table.items()}
    points = {k:round(float(s.sum()/counts.sum()*100),6) for k,s in rate.items()}
    pairs = {}
    for a in ("A/put","B/put"):
        pairs[a] = {}
        for b,s in rate.items():
            if a==b:
                continue
            change = (rate[a]-s)*100
            samples = draws @ change / (draws @ counts)
            pairs[a][b] = np.round([change.sum()/counts.sum(), *np.quantile(samples,[.025,.975])],6).tolist()
    return dict(r1_pct=points,paired_pp=pairs)


def main():
    args, _ = get_data("pen")
    with patch.object(pen,"HERE",HERE):
        groups = groups_for(pen.read("xtest")["xtest"])
    counts = np.array(list(map(len,groups)))
    rng = np.random.default_rng(8652)
    draws = rng.multinomial(len(groups),np.full(len(groups),1/len(groups)),size=3000)
    n = pen.N
    tokens,x,y,target = write.prepare("pen",args)
    def evaluate(design):
        w = np.linalg.solve(edits.normal(design[:n]), design[:n].T @ y)
        return successes(retrieve.normalized(design[n:] @ w - y.mean(0)),
                         retrieve.normalized(target-y.mean(0)),groups)
    ridge,cca = defaultdict(list),defaultdict(list)
    ridge["base"].append(evaluate(x))
    branches = ("old","leak","A/put","A/two_hits","A/tangent","B/put","B/two_hits","B/tangent")
    for seed in pen.SEEDS:
        for branch in branches:
            with branch_context(branch) as kind:
                nets = pen.towers(kind,seed)
                a,b = [pen.encode(t,z,kind+"_time") for t,z in zip(nets,args[0])]
            maps,_ = pen.maps(a[:n],b[:n])
            f,g = [retrieve.normalized(z[n:]@u+offset) for z,(u,offset) in zip((a,b),maps)]
            cca[branch].append(successes(f,g,groups))
            ridge[branch].append(evaluate(np.column_stack([retrieve.normalized(a),x])))
    out = dict(n=int(counts.sum()),groups=len(counts),chance=round(float(100*len(counts)/counts.sum()),6),
               ridge=intervals(ridge,counts,draws),cca=intervals(cca,counts,draws))
    save(out,"matched.json")
    print(out["n"],out["groups"],out["chance"],out["ridge"]["r1_pct"],out["cca"]["r1_pct"])


if __name__ == "__main__":
    with pen.threadpool_limits(limits=1):
        main()
