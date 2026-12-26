"""Fitted four-head control and live HIA dispatch for the trained 64-code model."""
import json
import sys
import math
from pathlib import Path

from learn import base, factors, fit, np, torch, HERE

sys.path.insert(0, str(HERE.parent / "runtime"))
from guard import bounds, checked
from native import build

ETA, FEE = 2., .005/2048
WIDTH = [32,32,36,108]
DENSE = 16*12+2*8*12*12+12*4
CUTS = np.array([.3,.55,.75,.9,.97,.99,.995,.999,.9999])
LEVELS = len(CUTS)+1
MODES = range(4)
SUBSETS = range(16)
BITS = np.array([1,2,4,8])


def state(x):
    valid = np.stack([v.any(1).numpy() for v in x], axis=1)
    return valid.astype(int) @ BITS


def scores(net, tables, x, fixed):
    logits = net(x, tables, fixed)
    p, code = logits.softmax(-1).max(1)
    return np.searchsorted(CUTS, p.numpy(), side="right"), code.numpy()


def counterfactuals(net, ds, fixed, templates):
    x, y, labels = ds
    tables = net.heads()
    text = tables[0].clamp_min(0)+1e-6
    media = [text.log()]+[v.clamp(-1 if m == 1 else 0, 1) for m, v in enumerate(tables[1:],1)]
    recover = base.semantic_scores(media, templates[0], templates[1]).argmin(-1)
    if not torch.all(recover == torch.arange(64)[:, None]):
        raise ValueError("incompatible codebook")
    miss = [torch.zeros_like(v) for v in x]
    confidence, codes = [], []
    for mask in SUBSETS:
        b, c = scores(net, tables, [v if (mask>>m)&1 else miss[m] for m,v in enumerate(x)], fixed)
        confidence.append(b)
        codes.append(c)
    code = np.array(codes)
    ok = (recover[code] == labels[None,:,None]).all(-1).numpy()
    return state(x), np.array(confidence), code, ok


def tariff(fixed):
    return [int(64*w+(0 if fixed else DENSE)) for w in WIDTH]


def packed(q, have, used, costs):
    remaining = int(np.dot(costs, ((have ^ used) & BITS) != 0))
    return (remaining, 0, 0, have^used, *costs, *bounds(q.tolist(), [0.]*5))


def compile_policy(cal, costs, call, *, recurrent):
    """Recursively compare stopping and fitted conditional successor moments."""
    available, conf, _, success = cal
    weights = np.exp(-ETA*success.astype(float))
    policy = np.zeros((16,16,LEVELS), dtype=int)
    values = np.zeros((16,16,LEVELS,5))
    fixed = []
    for have in SUBSETS:
        allowed = [s for s in SUBSETS if (s&have) == s]
        def preset_price(mask):
            return sum(64*w for j,w in enumerate(WIDTH) if mask & (1<<j)) + DENSE*bool(mask and recurrent)
        # Missingness independent of latent code and observations in this environment.
        # A row covering a subset is also usable for that subset's emission value.
        baseline = [weights[s, (available & s)==s].mean()*math.exp(ETA*FEE*preset_price(s)) for s in allowed]
        fixed.append(allowed[int(np.argmin(baseline))])
        cost_to_go = {}
        for s in reversed(allowed):
            rows = available&s == s
            def cond(use, moment):
                idx = conf[s, use]
                count = np.bincount(idx, minlength=LEVELS)
                total = np.bincount(idx, weights=moment, minlength=LEVELS)
                return (total + 4*moment.mean())/(count+4)
            moments = np.full((LEVELS,5), math.exp(2))
            moments[:,0] = cond(rows, weights[s, rows])
            for m in MODES:
                bit = 1<<m
                if not (have^s)&bit:
                    continue
                target = s|bit
                use = available&target == target
                child = cost_to_go[target][conf[target, use]]
                moments[:,1+m] = math.exp(ETA*FEE*costs[m])*cond(use, child)
            q = -np.log(moments)/ETA
            values[have,s] = q
            for z in range(LEVELS):
                _, decision = checked(call, packed(q[z],have,s,costs))
                if moments[z,decision] > moments[z].min()+2e-9:
                    raise ArithmeticError("quantization loss")
                policy[have,s,z] = decision
            cost_to_go[s] = moments[np.arange(LEVELS),policy[have,s]]
    return policy, values, np.array(fixed)


def assess(panel, controller, costs, fixed):
    available, confidence, code, ok = panel
    policy, values, baseline = controller
    n = len(available)
    used = np.zeros(n, dtype=int)
    idx = np.arange(n)
    for _ in range(4):
        act = policy[available, used, confidence[used, idx]]
        used |= np.where(act>0, 1 << np.maximum(0, act-1), 0)
    assert np.all((used & available) == used)
    outcomes, stats = {}, {}
    for key, s in [("feedback",used), ("preset",baseline[available]), ("full",available)]:
        good = ok[s, idx]
        bought = (s[:,None]&BITS)!=0
        # A fixed plan can evaluate all evidence, then invoke its cell only once.
        macs = bought @ (64*np.array(WIDTH))
        if not fixed:
            macs += DENSE * (bought.sum(1) if key=="feedback" else bought.any(1))
        loss = FEE*macs-good.astype(float)
        moment = np.exp(ETA*loss)
        stats[key] = dict(correct=int(good.sum()), mean_mac=float(macs.mean()),
                          ce=float(-np.log(moment.mean())/ETA), masks=np.bincount(s,minlength=16).tolist())
        outcomes[key] = moment
    return used, code[used, idx], stats, outcomes


def observe(x, table):
    # Profile evidence and four sufficient inputs for this particular core.
    d = base.match(x, table)
    best = d.topk(2, largest=False, sorted=True).values
    is_seen = (x.abs().sum(1) > 0).float()
    features = torch.stack([is_seen, best[:,0].sqrt(), best[:,1].sqrt(),
                            x.square().mean(1).sqrt()], 1)
    ll = -(.5*x.shape[1])*torch.log(d+.002)
    return (ll-ll.max(1,keepdim=True).values)*is_seen[:,None], features


def prepare(tables):
    return tuple(observe(torch.zeros(1,w), tab) for w,tab in zip(WIDTH, tables, strict=True))


def combine(net, cache, fixed):
    e = torch.stack([x[0] for x in cache], 1)
    if fixed:
        return e.sum(1)
    h = net.embed(torch.cat([x[1] for x in cache], 1)).tanh()
    z = torch.zeros_like(h)
    h, mem = net.core(h, (h,z,z,z))
    h, _ = net.core(h, mem)
    return ((.1+1.8*net.scale(h).sigmoid())[:,:,None]*e).sum(1)


@torch.no_grad()
def live(net, fixed, tables, readers, values, call, empty):
    """Exactly one read if purchased, no access to a future packet or label."""
    have = sum(1<<m for m in MODES if readers[m] is not None)
    used = z = code = 0
    ports = list(empty)
    visits = []
    while True:
        row = packed(values[have, used, z], have, used, tariff(fixed))
        _, action = checked(call, row)
        if not action:
            break
        m = action-1
        if used & (1<<m) or readers[m] is None:
            raise ArithmeticError("unpaid channel")
        v = readers[m]()
        if v.shape != (WIDTH[m],) or not v.isfinite().all() or not v.any():
            raise ValueError("malformed observation")
        visits.append(m)
        ports[m] = observe(v[None], tables[m])
        used |= 1<<m
        p, c = combine(net, ports, fixed).softmax(-1).max(1)
        z, code = int(np.searchsorted(CUTS, float(p[0]), side="right")), int(c[0])
    t = tables[0][code].reshape(4, 8).clamp_min(0)+1e-6
    output = [(t/t.sum(-1,keepdim=True)).log().reshape(1,32)]
    output.extend(v[code,None].clamp(-1 if j == 1 else 0, 1) for j,v in enumerate(tables[1:],1))
    return used, code, visits, output


def experiment(backend):
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    batch = base.make("train")
    fitted = factors(batch)
    base.SPLITS.update(cal=(8192,172835120,False), seen=(4096,172835121,False),
                       unseen=(4096,172835122,True))
    data = {k:base.make(k) for k in ("cal","seen","unseen")}
    templates = base.dictionary("cpu")
    with build(backend) as (call, _, report):
        out = dict(backend=report, eta=ETA, fee=FEE, cuts=CUTS.tolist(), runs={})
        all_values = {}
        for mode in ("hepta", "ordinary"):
            net, warm, _, _ = fit(11, mode, "profile", batch, fitted)
            digest = base.checksum(net.state_dict().values())
            learned = json.loads((HERE/"results.json").read_text())
            assert any(r["state"]==digest and r["mode"]==mode for r in learned["rows"])
            with torch.no_grad():
                cases = [mode,"heads_only","initial"] if mode=="hepta" else [mode]
                for name in cases:
                    if name=="initial":
                        net.load_state_dict(warm)
                    fixed = name in ("heads_only","initial")
                    cost = tariff(fixed)
                    calibration = counterfactuals(net, data["cal"], fixed, templates)
                    ctl = compile_policy(calibration, cost, call, recurrent=not fixed)
                    summary = dict(state=base.checksum(net.state_dict().values()), tariff=cost,
                                   initial_actions=ctl[0][:,0,0].tolist(), presets=ctl[2].tolist())
                    tables = net.heads()
                    empty = prepare(tables)
                    for split in ("seen","unseen"):
                        ds = data[split]
                        panel = counterfactuals(net, ds, fixed, templates)
                        chosen, codes, stats, risks = assess(panel, ctl, cost, fixed)
                        all_values[name,split] = risks
                        count = 0
                        for i in range(128):
                            readers = [(lambda m=m: ds[0][m][i]) if panel[0][i]&(1<<m) else None
                                       for m in MODES]
                            s, c, visits, outputs = live(net, fixed, tables, readers, ctl[1], call, empty)
                            assert s == chosen[i] and c == codes[i]
                            assert torch.all(base.semantic_scores(outputs, *templates[:2]).argmin(-1)==c)
                            count += len(visits)
                        summary[split] = dict(**stats, checked=128, checked_visits=count)
                    out["runs"][name] = summary
        diffs = {}
        for sp in ("seen","unseen"):
            ids = np.random.default_rng(96382).integers(4096,size=(3999,4096),dtype=np.int32)
            x = all_values["hepta",sp]["feedback"]
            for model_name, arm in [("hepta","full"), ("hepta","preset"), ("ordinary","feedback"),
                                    ("initial","feedback"), ("heads_only","feedback")]:
                y = all_values[model_name,sp][arm]
                diff = -np.log(x[ids].mean(1)/y[ids].mean(1))/ETA
                diffs[sp+"-"+model_name+"-"+arm] = [-float(np.log(x.mean()/y.mean())/ETA),
                                                   *np.quantile(diff,[.025,.975]).tolist()]
        out["hepta_feedback_minus"] = diffs
        return out


if __name__ == "__main__":
    print(json.dumps(experiment(Path(sys.argv[1])), indent=2, allow_nan=False))
