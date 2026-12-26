"""Aggregate losses, not predictions, over the paired draws and trial partitions."""
import numpy as np

from prefix import DOMAINS, Q
from stream_owner import require
from .transfer import MODELS, SOURCES, SEEDS


def losses(models, rows):
    grouped = []
    for k in SOURCES:
        q, covered, strict = models[k].predict(rows)
        if k == "same":
            control = q
        if k == "replace":
            other = [i for i,m in enumerate(MODELS) if m != "host"]
            require(np.array_equal(q[rows.parallel][:,other],control[rows.parallel][:,other]),
                    "irrelevant rows changed prior")
        if k == "other_teachers":
            require(not covered[rows.parallel].any(), "foreign parallel support")
        delta = (q/Q-rows.y[:,None])**2
        wrong = (q > Q//2) != rows.y[:,None]
        gated = delta[:,MODELS.index("structure")]
        grouped.append(np.column_stack([delta,wrong,covered,strict,gated*covered,gated*strict]))
    return np.stack(grouped,axis=1)


def task_losses(fits, domain, groups):
    n = int(max(rows.task.max() for rows in groups.values()))+1
    fields = 2*len(MODELS)+4
    shape = (len(SEEDS),n,len(SOURCES),fields)
    totals = {key:np.zeros(shape) for key in ("all","parallel")}
    counts = {key:np.zeros(n, dtype=np.int64) for key in totals}
    for e, rows in groups.items():
        indicator = np.eye(n)[rows.task].T
        matrices = {"all":indicator, "parallel":indicator*rows.parallel}
        for key,m in matrices.items():
            counts[key] += m.sum(axis=1).astype(np.int64)
        for i,seed in enumerate(SEEDS):
            for h in (0,1):
                out = losses(fits[seed,domain,h,e],rows).reshape(len(rows.y),-1)
                for key,m in matrices.items():
                    totals[key][i] += (m@out).reshape(n,len(SOURCES),fields)/2
    blocks = {}
    for key in totals:
        valid = counts[key] > 0
        blocks[key] = totals[key][:,valid]/counts[key][None,valid,None,None]
    return blocks, counts


def summary(matrix, seeds, tasks, rng):
    out = {}
    for k,v in zip(SOURCES,matrix,strict=True):
        brier = dict(zip(MODELS,v[:len(MODELS)].tolist()))
        actions = dict(zip(MODELS,v[len(MODELS):2*len(MODELS)].tolist()))
        coverage = {}
        for name,accept,part in zip(("abstain","strict"),v[-4:-2],v[-2:],strict=True):
            coverage[name] = dict(rate=float(accept), accepted=float(part/accept) if accept else None)
        out[k] = dict(brier=brier,error=actions,coverage=coverage)
    require(np.ptp(matrix[:,MODELS.index("local")]) < 1e-12, "inconsistent local")
    draws = np.zeros(10000)
    for vals in tasks:
        n = len(vals)
        draws += rng.multinomial(n,[1/n]*n,size=len(draws))@vals/(n*len(tasks))
    delta = out["same"]["brier"]["structure"]-out["mixed"]["brier"]["structure"]
    require(abs(seeds.mean()-delta) < 1e-12, "seed aggregation")
    return dict(models=out, same_minus_mixed=delta, paired_95=np.quantile(draws,[.025,.975]).tolist(),
                seed_improved=int((seeds>0).sum()), seed_range=[float(seeds.min()),float(seeds.max())])


def difference(block):
    j = MODELS.index("structure")
    return block[:,:,SOURCES.index("same"),j]-block[:,:,SOURCES.index("mixed"),j]


def analyze(fits, tests):
    raw = {d:task_losses(fits,d,tests[d]) for d in DOMAINS}
    rng = np.random.default_rng(321709)
    panels = {}
    for key in ("parallel","all"):
        domain = {}
        means, by_seed, by_task = [],[],[]
        for d in DOMAINS:
            blocks, counts = raw[d]
            block = blocks[key]
            delta = difference(block)
            means.append(block.mean(axis=(0,1)))
            by_seed.append(delta.mean(axis=1))
            by_task.append(delta.mean(axis=0))
        overall = summary(np.mean(means,axis=0),np.mean(by_seed,axis=0),by_task,rng)
        for i,d in enumerate(DOMAINS):
            n = raw[d][1][key]
            domain[d] = dict(tasks=int((n>0).sum()), missing=int((n==0).sum()), decisions=int(n.sum()),
                             **summary(means[i],by_seed[i],[by_task[i]],rng))
        panels[key] = dict(domains=domain,overall=overall)
    return panels
