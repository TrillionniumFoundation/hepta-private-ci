"""Decompose assignment value and fit a nonanticipative mixture of two virtual books."""
from pooled import bounded
from pooled_feedback import (torch, np, math, json, time, hashlib, Constrained, require, data, step,
                             sample, fingerprint, check, draws, PUBLIC_NUMBERS, DIGEST, DIM, UNIT,
                             SET, SEEDS, STEPS, BATCH)


@torch.no_grad()
def quotes(model, panel, begin, end, width=128):
    blocks = []
    discrepancy = 0.
    model.watch = False
    for j in range(begin, end, width):
        batch = [v[j:min(j+width, end)].unsqueeze(0).expand(model.size, -1, *v.shape[1:]) for v in panel]
        x, visible, target, init, y, base, seen = batch
        model.disable = False
        buy, z, physical = model.forward(x, init, seen, True)
        model.disable = True
        off, other, v = model.forward(x, init, seen, True)
        require(torch.equal(other, z) and torch.equal(v, physical), "fixed offers")
        model.disable = False
        # Contract the realized grammar block once for every date and vintage.
        color = z[..., :4].unsqueeze(2).expand(-1, -1, 4, -1, -1)
        mass = (torch.softmax(color.masked_fill(visible.unsqueeze(3) == 0., -torch.inf), -1)*
                   target[:, :, None, None, :4]).sum(-1)
        for l, r in ((4, 8), (8, 33), (33, 43)):
            mass *= (torch.softmax(z[..., l:r], -1)*target[:, :, None, l:r]).sum(-1).unsqueeze(-2)
        tilt = (63./64.)*(mass.double()-base.double().unsqueeze(-1))*model.tri
        table = [buy, off, base.double(), tilt, (physical-init.unsqueeze(2)).double(),
                 init.double()-y.double()]
        if j == begin:
            direct = model.assess(batch, True)[1]
            y0, m0, cost, errors = price(model, table, buy)
            discrepancy = max(float((v-z).abs().max()) for v, z in
                      ((y0, direct[0]), (m0, direct[1]), (cost, direct[3]), (errors, direct[2])))
            require(discrepancy < 2.e-5, "delivery replay")
        blocks.append(table)
    return tuple(torch.cat(group, 1) for group in zip(*blocks)), discrepancy


def price(model, table, buy):
    _, _, base, tilt, move, offset = table
    text = base+(tilt*buy[..., 0].unsqueeze(-2)).sum(-1)
    delta = offset.unsqueeze(2)+(buy[..., 1:]*move).cumsum(2)
    errors = torch.cat((-torch.log(text).unsqueeze(-1), delta.square()), -1)/model.scale
    cost = ((buy*model.prices).sum(-1).cumsum(-1)/16.+model.fee)/256.
    y = 1.-errors.sum(-1)/8.-errors.amax(-1)/2.-cost
    return y, bounded(y), cost, errors


def penalized(model, table, point):
    buy = point.expand_as(table[0]).clone().requires_grad_(True)
    terms = price(model, table, buy)[1].mean(2)
    g, = torch.autograd.grad(terms.sum(), buy)
    return terms.detach(), g.detach()


def calibrated(model, table, base, count=24):
    target = table[0]
    initial = base.expand_as(target)
    d = target-initial
    left = torch.zeros_like(target[:, :1, :1, :1])
    right = left+1.
    def slope(v):
        _, g = penalized(model, table, initial+v*d)
        return (g*d).sum((2, 3), keepdim=True).mean(1, keepdim=True)
    a, b = slope(left), slope(right)
    inside = (a < 0.) & (b > 0.)
    for _ in range(count):
        mid = (left+right)/2.
        val = slope(mid)
        left = torch.where(val < 0., mid, left)
        right = torch.where(val < 0., right, mid)
    use = torch.where(a >= 0., 0., torch.where(b <= 0., 1., left))
    high = torch.where(inside, right, use)
    bottom, top = slope(use), slope(high)
    require((a-b).max() < 1.e-10 and (high-use).max() <= 2.**(-count) and
            torch.where(use > 0., bottom, -1.).max() < 1.e-9 and
            torch.where(high < 1., top, 1.).min() > -1.e-9, "derivative bracket")
    return use, torch.cat([v.flatten(1) for v in (a, b, use, high, bottom, top)], 1).cpu().tolist()


def floor(x):
    return torch.floor(x*UNIT)/UNIT


def mix(primary, backup, q):
    # With Q24 endpoints and Q24 q the pre-rounding product is exact in binary64.
    return floor(backup+q*(primary-backup))


def report(model, table, order, transductive=False):
    buy = order.expand_as(table[0])
    require(buy.min() >= 0. and buy.sum(2).max() <= 1.+1.e-12 and
            (buy.sum(2)*model.prices).sum(-1).max() <= 15.+1.e-11, "capacity")
    require(transductive or torch.equal(buy, floor(buy)), "deployment units")
    y, m, c, e = price(model, table, buy)
    risk = torch.logaddexp(math.log(.5/.4)-.4*y, math.log(.5/2.)-2.*y)
    log = torch.logsumexp(risk.flatten(1), 1)-math.log(y.shape[1]*4.)
    scores = torch.cat((torch.stack((y.mean((1, 2)), m.mean((1, 2)), log, c.mean((1, 2)),
                             (e[..., 0]*model.scale[0]).mean((1, 2))), 1),
                        e.mean((1, 2)), buy.sum(2).mean(1)), 1)
    keys = ("return", "bounded", "exp_log", "cost", "nll", "text", "light", "energy",
            "motion", "buy_text", "buy_light", "buy_energy", "buy_motion")
    return [dict(zip(keys, row)) for row in scores.cpu().tolist()]


def compare(model, panel):
    train, a = quotes(model, panel, 0, 7680)
    reference = floor(train[0].mean(1, keepdim=True))
    fractions, brackets = {}, {}
    for name, base in (("mean", reference), ("off", train[1])):
        fractions[name], brackets[name] = calibrated(model, train, base)
    del train, base
    tab, b = quotes(model, panel, 7680, len(panel[0]))
    paid, off = tab[:2]
    mean = paid.mean(1, keepdim=True)
    marks, g = penalized(model, tab, mean)
    actual = price(model, tab, paid)[1].mean(2)
    per = g*(mean-paid)
    alignment = per.mean(1)
    penalty = actual-marks+per.sum((2, 3))
    require(penalty.min() > -1.e-9 and torch.isfinite(alignment).all(), "convex support")
    amount = {"dynamic": paid, "off": off, "same": mean, "historical": reference,
              "mean_mix": mix(paid, reference, fractions["mean"]), "off_mix": mix(paid, off, fractions["off"])}
    table = {key: report(model, tab, v, key == "same") for key, v in amount.items()}
    rows = []
    for i in range(model.size):
        score = {k: values[i] for k, values in table.items()}
        require(abs(score["same"]["cost"]-score["dynamic"]["cost"]) < 1.e-12, "same charge")
        rows.append(dict(scores=score, contribution=alignment[i].cpu().tolist(),
                    penalty=float(penalty[i].mean()), minimum=float(penalty[i].min()),
                    fit={k: v[i] for k, v in brackets.items()}))
    return rows, max(a, b)


def study_timing(device, steps=STEPS, batch=BATCH, packed=PUBLIC_NUMBERS):
    start = time.perf_counter()
    torch.set_num_threads(1)
    torch.backends.cuda.matmul.allow_tf32 = False
    name = "cpu"
    if device == "cuda":
        require(torch.cuda.is_available(), "accelerator")
        name = torch.cuda.get_device_name(0)
        p = torch.arange(64, device=device, dtype=torch.float32).view(8, 8)
        require("T4" in name and (p @ p.T).sum().item() == 510720., "actual T4 computation")
    panel, scale = data(device, packed)
    order = draws(steps, batch)
    indices = torch.tensor(order, device=device).repeat_interleave(8, dim=0)
    schedule = [hashlib.sha256(a.tobytes()).hexdigest() for a in order]
    groups = {}
    for family in ("anchor", "limit"):
        model = Constrained(scale, device, family)
        init = fingerprint(model)
        optimizer = torch.optim.AdamW(model.parameters(), lr=.003)
        for k in range(steps):
            stat = step(model, optimizer, sample(panel, indices[:, k]))
        require(torch.isfinite(stat).all(), "training")
        final = fingerprint(model)
        gap = check(model, sample(panel, indices[:, 0]))
        records, discrepancy = compare(model, panel)
        groups[family] = dict(records=records, final=final, initial=init, replay=discrepancy, gap=gap)
        print(family, discrepancy, flush=True)
    return dict(source=DIGEST, items=[7680, 3072], device=name, cuda=torch.version.cuda,
                torch=str(torch.__version__), numpy=np.__version__, n=model.num, groups=groups,
                scales=scale.tolist(), steps=steps, batch=batch, draws=schedule,
                peak=torch.cuda.max_memory_allocated() if device == "cuda" else None,
                seconds=time.perf_counter()-start, gap=max(v["gap"] for v in groups.values()))


if __name__ == "__main__":
    result = study_timing("cuda")
    with open("results.json", "x") as f:
        print(json.dumps(result, sort_keys=True, allow_nan=False, separators=(",", ":")), file=f)
    print(result["device"], result["seconds"])
