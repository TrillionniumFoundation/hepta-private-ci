"""Settle a single output using a learned finite posterior and learned outcome model."""
import hashlib
import json
import sys
import numpy as np
import torch



def threshold(cost):
    # cost[action,true state]. Compare MAP candidate d against any challenger j.
    gain = (cost[:, None, :] - cost[None, :, :]).max(-1)
    advantage = cost.T - cost.diagonal()[:, None]
    floor = np.divide(gain, gain + advantage, out=np.zeros_like(gain), where=gain+advantage>0)
    return np.where(advantage < 0, 1., floor).max(1)


class Table:
    """Compile once for one loss definition and checkpoint."""
    def __init__(self, cost):
        self.cost = np.array(cost, dtype=float, copy=True)
        if self.cost.shape != (64,64) or not np.isfinite(self.cost).all():
            raise ValueError("expected a finite 64 x 64 cost table")
        self.bound = threshold(self.cost)
        self.low, self.high = self.cost.min(1), self.cost.max(1)
        self.uniform = self.cost.mean(1).argmin()
        for a in (self.low, self.high, self.bound, self.cost):
            a.setflags(write=False)


def solve(p, table, verify=False):
    p = np.asarray(p, dtype=float)
    if (p.ndim != 2 or p.shape[1] != 64 or not len(p) or not np.isfinite(p).all()
            or p.min() < 0 or np.max(abs(p.sum(1)-1)) > 1e-12):
        raise ValueError("invalid posterior")
    d = p.argmax(1)
    cost, bound = table.cost, table.bound
    prune = p.max(1) > bound[d] + 1e-11
    j = d.copy()
    # Cumulative unnormalized quadrature. Stop only after the best upper
    # bound beats every other lower bound, else integrate another block.
    reads = np.zeros(len(p), int)
    # A fully missing input has exactly uniform posterior. Use a table entry
    # computed once at model load. MAP keeps its normal lowest-index tie break.
    uniform = (p == 1/64).all(1)
    j[uniform] = table.uniform
    ids = np.flatnonzero(~prune & ~uniform)
    order = np.empty_like(p, dtype=int)
    order[ids] = np.argsort(-p[ids], axis=1, kind="stable")
    partial = np.zeros_like(p)
    mass = np.ones(len(p))
    low, high = table.low, table.high
    for begin, end in zip((0,4,8,16,32), (4,8,16,32,64)):
        if not len(ids):
            break
        nodes = order[ids, begin:end]
        prob = p[ids[:,None], nodes]
        partial[ids] += np.einsum("ik,ikj->ij",prob,cost.T[nodes])
        reads[ids] = end
        mass[ids] = (mass[ids]-prob.sum(1)).clip(min=0)
        lo = partial[ids] + mass[ids,None]*low
        hi = partial[ids] + mass[ids,None]*high
        pick = hi.argmin(1)
        lo[np.arange(len(ids)),pick] = np.inf
        done = (hi.min(1)+1.e-11 < lo.min(1)) | (end == 64)
        j[ids[done]] = pick[done]
        ids = ids[~done]
    gap = None
    if verify:
        full = p @ cost.T
        gap = float((full[np.arange(len(p)), j] - full.min(1)).max())
        assert gap < 1e-11
    return j, dict(min_threshold=float(bound.min()), max_threshold=float(bound.max()),
                   screened=int(prune.sum()), uniform=int(uniform.sum()), mean_extra_mac=float(reads.mean()*64),
                   node_counts={str(k):int((reads==k).sum()) for k in (0,4,8,16,32,64)},
                   max_replayed_gap=gap), reads


def delta(x, y, rng):
    moves = []
    for _ in range(30):
        picks = rng.integers(0,len(x), size=(200,len(x)))
        moves.append(-.5*np.log(x[picks].mean(1)/y[picks].mean(1)))
    return np.quantile(np.concatenate(moves), [.025,.975]).tolist()


@torch.no_grad()
def run(checkpoint):
    from serve import Portfolio, train
    torch.set_num_threads(1)
    rng = np.random.default_rng(6281)
    net = Portfolio(checkpoint)
    raw = [a.double() for a in net.tables]
    probs = raw[0].reshape(64,4,8).clamp_min(0)+1.e-6
    decoded = [(probs/probs.sum(-1,keepdim=True)).flatten(1)]
    decoded.extend(z.clamp(-1 if i==1 else 0,1) for i,z in enumerate(raw[1:], 1))
    value = train.payoff(decoded, raw).T.numpy()
    tokens, reference, _ = train.dictionary("cpu")
    decoded_logits = [decoded[0].log()] + decoded[1:]
    decode = train.semantic_scores(decoded_logits, tokens, [z.double() for z in reference]).argmin(2)
    assert (decode == torch.arange(64)[:, None]).all()
    result = {"hash": train.checksum(net.net.state_dict().values()), "cohorts": {}}
    for prior in (False, True):
        x, y = train.dataset(4096, 14073431 + int(prior), prior, "cpu")
        truth = y[0].reshape(-1,4,8).argmax(2)[:,:3] @ torch.tensor([16,4,1])
        actual = train.payoff([z.double() for z in y], raw).numpy()
        for cap in (4, 1):
            # With cap one, each request receives one designated channel, even if absent.
            # With cap four, all available channels can be seen.
            xs = x if cap == 4 else [z*((torch.arange(len(z))%4)==i)[:,None] for i,z in enumerate(x)]
            logits = net.net(xs, net.tables)
            p = logits.double().softmax(1).numpy()
            d = p.argmax(1)
            r = dict(n=len(d), inputs=train.checksum(xs), methods={})
            result["cohorts"][("ood" if prior else "iid")+str(cap)] = r
            terms = {}
            priced = {}
            for mode,cost in (("map",None),("map_cached",None),("neutral",-value),("entropic",np.exp(-2*value))):
                j, info, paid = (d, {}, np.zeros(len(d),bool)) if cost is None else solve(p,Table(cost),verify=True)
                if mode == "map_cached":
                    j = d.copy()
                    j[(p==1/64).all(1)] = np.exp(-2*value).mean(1).argmin()
                moment = np.exp(-2*actual[np.arange(len(p)),j])
                terms[mode] = moment
                priced[mode] = moment * np.exp(2*.005*64/2048*paid)
                r["methods"][mode] = dict(**info,changed=int((j!=d).sum()),
                    joint=int((j==truth.numpy()).sum()),ce=-.5*float(np.log(moment.mean())),
                    incrementally_charged_ce=-.5*float(np.log(priced[mode].mean())),
                    predicted_ce=-.5*float(np.log(np.sum(p*np.exp(-2*value[j]),axis=1).mean())),
                    sha256=hashlib.sha256(j.astype("<u1").tobytes()).hexdigest())
            for comp in ("neutral","map","map_cached"):
                r["entropic_minus_"+comp] = delta(terms["entropic"],terms[comp],rng)
            for comp in ("neutral","map","map_cached"):
                r["charged_minus_"+comp] = delta(priced["entropic"],priced[comp],rng)
            assert r["methods"]["entropic"]["predicted_ce"] >= max(
                a["predicted_ce"] for a in r["methods"].values()) - 1e-12
    return result


if __name__ == "__main__":
    print(json.dumps(run(sys.argv[1]), indent=2,allow_nan=False))
