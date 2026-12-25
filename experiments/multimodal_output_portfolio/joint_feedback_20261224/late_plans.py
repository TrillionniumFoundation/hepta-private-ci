"""Freeze late-signal gate policies before cross-recording comparisons."""
from pathlib import Path
import os
import runpy

from late import LATE_FITS as FITS, CUTOFF, PRICES, np, torch, require, fingerprint
from demand_plans import ACTS, both_prices, subset, Compressed, reconstruct
from optional_motion import market, Signals, first, read, digest, dump, check_sources, encode


def prepare():
    root = Path(os.environ["GRID_ROOT"])
    state = read("late-training.json")
    src = read("late-source.json")
    check_sources(src)
    check_sources(state)
    _, train = market()
    program = root/"late_public.py"
    path = root/"late-weights.pt"
    require(digest(program) == src["program"] and digest(path) == state["checkpoint"], "weights")
    code = runpy.run_path(str(program))
    weights = torch.load(path, weights_only=True, map_location="cpu")
    return code, train, weights


def route(net, panel, action, signals):
    out = []
    before = net.passes
    try:
        net.stored = net.coarse(panel, True, action)
        for blind, groups in ((True, signals.g), (False, signals.r)):
            net.blind = blind
            fulfilled = net.deliver(panel, True, action)
            if blind:
                start = fulfilled
            for a, b in zip(fulfilled, start):
                require(torch.equal(a[:, :, :2], b[:, :, :2]), "prior")
                for t in range(4):
                    idx = groups[t][panel.tree.first]
                    require(torch.equal(a[:, :, t], a[:, first(idx)[idx], t]), "public prefix")
            out.append(net.price(panel, True, action))
    finally:
        net.blind = False
        net.stored = None
    y, e, cost, qty = [torch.stack(z).double().numpy() for z in zip(*out)]
    protect = net.protect().numpy()
    require(net.passes == before+1 and np.array_equal(y[0,:,:,:2], y[1,:,:,:2]) and
            np.array_equal(qty[0], qty[1]) and np.array_equal(cost[0], cost[1]) and
            np.array_equal(e[0,protect,...,:3], e[1,protect,...,:3]), "single pass")
    require(abs(y-(1.-e.sum(-1)/8.-e.max(-1)/2.-cost)).max() < 2.e-12, "quality")
    return y, e.mean(3), cost[0].mean(2), qty[0]


@torch.no_grad()
def outcomes(code, train, state, raw):
    space = code["Finer"].__init__.__globals__
    original = space["Tree"]
    try:
        space["Tree"] = Compressed
        panel = code["Finer"](reconstruct(train, raw), slice(CUTOFF,None), "cpu")
    finally:
        space["Tree"] = original
    panel.tariff = code["Tariff"](panel, "cpu")
    sig = Signals(panel)
    ref = read("late-training.json")
    require(ref["cuts"] == panel.cuts and ref["thresholds"] == panel.thresholds, "cuts")
    blocks = []
    for lo in range(0,24,4):
        net = subset(panel,lo,code["Late"])
        net.load_state_dict({k:v[lo:lo+4] for k,v in state.items()})
        require(fingerprint(net) == ref["final"][lo:lo+4], "parameters")
        a = route(net,panel,"on",sig)
        b = route(net,panel,"off",sig)
        require(np.array_equal(a[2], b[2]) and np.array_equal(a[3].sum(2), b[3].sum(2)), "equal spend")
        blocks.append((a[0], b[0], a[1], a[2], (a[3] != b[3]).any((2,3))))
    arrays = [np.concatenate(z,axis=k) for z,k in zip(zip(*blocks),(1,1,1,0,0))]
    return sig, *arrays


def own(a,b):
    rec = np.arange(len(FITS))%2 == 1
    return np.where(rec.reshape((-1,)+(1,)*(a.ndim-1)),b,a)


def learn(s, y, ref=None):
    q = both_prices(s, y)
    gap = 0.
    plans = {}
    for j, price in enumerate(PRICES):
        terms = [p.choices(price/256.) for p in q]
        menus = [p.fit("gate", a) for p,a in zip(q,terms)]
        row = {}
        for k in ACTS:
            pay, send, ce = [own(*a) for a in zip(*(r[k] for r in menus))]
            row[k] = dict(ce=ce.tolist())
            if k in ("buy","optional","static"):
                row[k]["pay"] = encode(pay)
            if k == "optional":
                row[k]["send"] = encode(send)
        lottery = own(*[p.root_value("gate",.5*(p.close+p.pool(t[1]))) for p,t in zip(q,terms)])
        row["lottery"] = lottery.tolist()
        if ref is not None:
            gap = max(gap, float(abs(lottery-np.array(ref["price"][j])).max()))
        plans[str(price)] = row
    require(gap < 2.e-12, "settled objective")
    return plans, gap


def run():
    out = Path("late-plans.json")
    require(not out.exists(), "new")
    names = ("late_plans.py","late.py","late-training.json","late-source.json","LATE.md",
             "demand_plans.py","demand_reduce.py","demand_cpu.py","optional_motion.py","tree_reserve.py")
    hashes = {k:digest(k) for k in names}
    code, train, state = prepare()
    s, on, off, *_ = outcomes(code, train, state, train)
    plans, gap = learn(s,on,read("late-training.json")["train"]["hard"])
    matched = learn(s,off)[0]
    require(all(digest(k)==v for k,v in hashes.items()), "stable")
    dump(out,dict(sources=hashes, codes=s.codes, plans=plans, matched=matched, fits=FITS, gap=gap))
    print("full prices and paired order replay", gap)


if __name__ == "__main__":
    run()
