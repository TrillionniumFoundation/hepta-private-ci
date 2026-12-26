"""Correct the most violated target-vs-rival inequality with one output column."""
import math
import torch
from torch.nn import functional as fn
from ..solve import N, center, final, pre, row_update


def advance(z, a, bias, ratio, eps, bounded=True):
    """One step in d. Inputs are centered, z changes by ratio times the result."""
    dim = len(z)
    radius = (z.square().mean()+eps).sqrt()
    gap = (1-bias)*radius - a@z
    norm = a.norm()
    rate = ratio*norm
    if bounded:
        rate = rate - abs(ratio)*abs(1-bias)/math.sqrt(dim)
    if not (rate > 0 and gap > 0 and norm > 0):
        return None
    step = a*((gap/rate)/norm)
    return step if torch.isfinite(step).all() else None


@torch.no_grad()
def fit(net, cache, target, method):
    if method not in ("bounded", "flat", "negative16"):
        raise ValueError("method")
    t = torch.full((len(cache.x),), -16. if method == "negative16" else -8.)
    t[:N] = 8.
    incoming, rank = row_update(cache.x, cache.before, t)
    g = fn.gelu(pre(cache.x[:N], incoming))
    unit = fn.gelu(t[0])
    ratio = g.flatten()/unit
    norm = net.gpt_neox.final_layer_norm
    e = net.embed_out.weight
    d = torch.zeros_like(cache.before[129:])
    best = -math.inf
    steps = []
    state = "limit"
    for iteration in range(65):
        v = torch.cat([incoming, d/unit])
        if not torch.isfinite(v).all():
            state = "invalid"
            break
        z = cache.remainder[:N] + g*v[129:]
        raw = final(net, z)
        targets = raw[:, target].clone()
        raw[:, target] = -torch.inf
        scores, opponents = raw.max(dim=-1)
        diff = targets-scores
        i = int(diff.argmin())
        j = int(opponents[i])
        worst = float(diff[i])
        if not math.isfinite(worst):
            state = "invalid"
            break
        if worst > best:
            best, chosen = worst, v
        if worst >= .5:
            state = "passed"
            break
        if iteration == 64:
            break
        delta = e[target]-e[j]
        a = center(delta*norm.weight)
        bias = delta@norm.bias
        step = advance(center(z[i]), a, bias, ratio[i], norm.eps, method != "flat")
        if step is None:
            state = "invalid"
            break
        d = d+step
        if not torch.isfinite(d).all():
            state = "invalid"
            break
        after = final(net, cache.remainder[i:i+1] + g[i:i+1]*(d/unit))
        new = float(after[0,target]-after[0,j])
        if not math.isfinite(new):
            state = "invalid"
            break
        steps.append([i, j, worst, new])
    if state == "invalid":
        chosen = cache.before
    return chosen, dict(state=state, rank=rank, steps=steps, backward=0,
                        violations=sum(r[-1] < .9999 for r in steps))
