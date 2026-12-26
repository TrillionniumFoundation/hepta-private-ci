"""Matched end-to-end control on anonymous public GRID feature statistics.

CC BY 4.0, Cooke, Barker, Cunningham and Shao, https://doi.org/10.5281/zenodo.3625687
Numerical input is prepared by pooled_data.py. Format [22,10752], unsigned bytes,
LZMA then base64. Two bytes for a public grammar equivalence class, ten for five
luminance averages, five each for energy and movement averages. No media or IDs.
"""
import base64
import hashlib
import itertools
import json
import lzma
import math
import time
import numpy as np
import torch
from torch import nn

PUBLIC_NUMBERS = b''
DIGEST = "97eec9d2cac862685af7d1c2d70a7da828f7fcabd281a263c1539660c5e3d244"
SEEDS = (6101, 6102, 6103)
VOCAB = [v.split() for v in ("bin lay place set", "blue green red white", "at by in with",
         "a b c d e f g h i j k l m n o p q r s t u v x y z", "zero one two three four five six seven eight nine")]
ORDERS = (4, 8, 8, 16)
TICKS = (4, 5, 6, 8)
STEPS, BATCH, DIM, UNIT = 512, 256, 24, 2**24
SET = list(itertools.product(SEEDS, (0, 1), (0, 1), (0, 1)))


def require(c, message):
    if not c:
        raise ValueError(message)


def grammar():
    records = list(itertools.product(*(range(len(v)) for v in VOCAB)))
    strings = [" ".join(a[k] for a, k in zip(VOCAB, z)) for z in records]
    flags, groups = {}, {}
    for row, message in zip(records, strings):
        for t in TICKS:
            key = message[:t]
            group, allowed = flags.setdefault(key, (row[0], set()))
            require(group == row[0], "first")
            allowed.add(row[1])
        groups.setdefault((row[0], message[8:16]), []).append(row)
    block = {}
    for key, rows in groups.items():
        keep = [set(level) for level in list(zip(*rows))[1:]]
        require(math.prod(map(len, keep)) == len(rows), "rectangles")
        block[key] = [i in levels for levels, words in zip(keep, VOCAB[1:]) for i in range(len(words))]
    visible = np.array([[[j in flags[item[:t]][1] for j in range(4)] for t in TICKS] for item in strings])
    labels = np.array([block[row[0], item[8:16]] for row, item in zip(records, strings)])
    return visible, labels


def data(device, packed):
    raw = lzma.decompress(base64.b64decode(packed, validate=True))
    require(hashlib.sha256(raw).hexdigest() == DIGEST, "public numbers")
    z = np.frombuffer(raw, np.uint8).reshape(22, 10752).T.copy()
    index = z[:, :2].copy().view("<u2").reshape(-1).astype(int)
    light = z[:, 2:12].copy().view("<u2")/65535.
    energy = z[:, 12:17]/255.
    motion = np.expm1(z[:, 17:22]/255.*np.log(1001.))/1000.
    h = np.stack((light, energy, motion), 2)
    allowed, truth = grammar()
    mask, g = allowed[index], truth[index]
    first = np.eye(4)[index//4000]
    command = np.broadcast_to(first[:, None], mask.shape)
    date = np.broadcast_to(np.eye(4), mask.shape)
    # The encoder never receives the grammar index, unobserved symbols or the teacher rectangle.
    seen, future = h[:, :4], h[:, 4]
    sample = seen[:7680]
    norm = (seen-sample.mean((0, 1)))/sample.std((0, 1))
    features = np.concatenate((command, mask, date, norm.clip(-6., 6.)), -1)
    init = seen[:, 0].copy()
    init[:, 1] = future[:7680, 1].mean()
    base = (g[:, None, :4]*mask).sum(2)/mask.sum(2)
    for left, right in ((4, 8), (8, 33), (33, 43)):
        base *= g[:, None, left:right].mean(2)
    scale = np.r_[-np.log(base[:7680]).mean(), ((init-future)[:7680]**2).mean(0)]
    require(base.min() > 0. and scale.min() > 1.e-12, "normalization")
    arrays = (features, mask, g, init, future, base, seen)
    return [torch.tensor(v, device=device, dtype=torch.float32) for v in arrays], scale


def draws(steps, batch):
    return np.stack([np.random.default_rng(i).integers(7680, size=(steps, batch)) for i in SEEDS])


class Head(nn.Module):
    """The first dimension always indexes separate, independently clipped models."""
    def __init__(self, scale, device):
        super().__init__()
        self.size = len(SET)
        self.rng = [np.random.default_rng(seed+993) for seed in SEEDS]
        def param(*shape, sd=0.):
            a = np.array([r.normal(0., sd, size=shape) for r in self.rng]).repeat(8, 0)
            return nn.Parameter(torch.tensor(a, device=device, dtype=torch.float32))
        def fixed(a):
            return torch.tensor(a, device=device, dtype=torch.float32)
        self.drive = param(15, DIM, sd=.21)
        self.mix = param(DIM, DIM, sd=.13)
        self.bias = param(1, DIM)
        self.rate = param(1, DIM)
        self.read = param(DIM, 46, sd=.025)
        self.adjust = param(1, 46)
        self.actor = param(DIM+5, 5, sd=.03)
        self.plan = param(4, 5)
        self.hcsn, self.risk, self.feedback = [fixed([v[i] for v in SET])[:, None, None] for i in (1, 2, 3)]
        self.prices, self.scale = fixed(ORDERS), fixed(scale)
        self.tri = fixed(np.tri(4))
        self.fee = fixed([0., .25, .5, 1.])
        self.sign = fixed([1., -1.]).reshape(2, 1, 1, 1)
        self.sd = .115
        f0 = math.erfc(.2/(self.sd*math.sqrt(2.)))
        self.q = f0/(1.+2.*f0)
        self.num = sum(w[0].numel() for w in self.parameters())

    def encode(self, x):
        k, n, dates, _ = x.shape
        force = torch.bmm(x.reshape(k, -1, 15), self.drive).reshape(k, n, dates, DIM)
        h = torch.zeros_like(force[:, :, 0])
        b = torch.stack((h, h))
        u = v = b+self.q
        state = []
        for t in range(dates):
            m = torch.tanh(force[:, :, t]+self.bias+torch.bmm(h, self.mix))
            # P(first passage before a fixed time) in a driftless scalar diffusion.
            # Separate cohorts for the two signs, recombined by the conditional derivative.
            live = 1.-u-v
            ref = .2-.015*b
            arg = ref-.085*self.sign*m
            hit = torch.erfc(arg/(self.sd*math.sqrt(2.)))
            base = torch.erfc(ref/(self.sd*math.sqrt(2.)))
            delta = live*(hit-base)
            derivative = live*(.085*math.sqrt(2./math.pi)/self.sd)*torch.exp(-.5*(ref/self.sd)**2)
            signal = (delta[0]-delta[1])/(derivative[0]+derivative[1])
            b, u, v = .35*b+.65*torch.tanh(live*hit-self.q), v, live*hit
            h = h+self.rate.sigmoid()*(m+self.hcsn*(signal-m)-h)
            state.append(h)
        return torch.stack(state, 2)

    def forward(self, x, initial, seen, rounding=False):
        # Pure action path. No class index or label, no knowledge of the future expiry.
        state = self.encode(x)
        k, n, dates, _ = state.shape
        out = torch.bmm(state.reshape(k, -1, DIM), self.read).reshape(k, n, dates, 46)+self.adjust[:, :, None]
        physical = torch.clamp(seen+self.scale[1:].sqrt()*out[..., 43:], 0., 1.)
        held = torch.zeros_like(x[:, :, 0, :4])
        if rounding:
            held = held.double()
        cash = torch.full_like(held[..., :1], 15.)
        actions = []
        for t in range(dates):
            info = torch.cat((state[:, :, t], held, cash/15.), -1).float()
            logits = self.plan[:, t:t+1]+self.feedback*torch.bmm(info, self.actor)
            share = torch.softmax(logits, -1)[..., :4]
            buy = torch.minimum(share*cash/self.prices, 1.-held)
            if rounding:
                buy = torch.floor(buy*UNIT)/UNIT
            held = held+buy
            cash = cash-(buy*self.prices).sum(-1, keepdim=True)
            actions.append(buy)
        return torch.stack(actions, 2), out[..., :43], physical

    def assess(self, batch, rounding=False, retain=False):
        x, visible, target, init, y, base, seen = batch
        buy, z, physical = self.forward(x, init, seen, rounding)
        if retain:
            buy = torch.zeros_like(buy)
        # Conditional mass of the realized rectangle at each possible expiry and order time.
        a = z[..., :4].unsqueeze(2).expand(-1, -1, 4, -1, -1)
        masked = a.masked_fill(visible.unsqueeze(3) == 0., -torch.inf)
        mass = (torch.softmax(masked, -1)*target[:, :, None, None, :4]).sum(-1)
        for l, r in ((4, 8), (8, 33), (33, 43)):
            prob = (torch.softmax(z[..., l:r], -1)*target[:, :, None, l:r]).sum(-1)
            mass = mass*prob[:, :, None]
        text = base+(63./64.)*((mass-base.unsqueeze(-1))*buy[..., 0].unsqueeze(-2)*self.tri).sum(-1)
        delivered = init.unsqueeze(2)+(buy[..., 1:]*(physical-init.unsqueeze(2))).cumsum(2)
        err = torch.cat((-torch.log(text).unsqueeze(-1), (delivered-y.unsqueeze(2)).square()), -1)/self.scale
        cost = ((buy*self.prices).sum(-1).cumsum(-1)/16.+self.fee)/256.
        returns = 1.-err.sum(-1)/8.-err.amax(-1)/2.-cost
        m = bounded(returns)
        value = ((self.risk*m-(1.-self.risk)*returns).mean((1, 2)))
        return value, (returns, m, err, cost, buy, text)


def bounded(y):
    total = 0.
    for eta in (.4, 2.):
        rate = 4.*eta/1.2
        z = rate*(.6-y)
        total = total+.5*math.exp(-eta*.6)*(1./eta+.4*(.6-y)+1.2*
                                  (torch.logaddexp(z, torch.zeros_like(z))-math.log(2.))/rate)
    return total


def fingerprint(net):
    p = torch.cat([v.detach().flatten(1) for v in net.parameters()], 1).cpu().numpy()
    return [hashlib.sha256(x.tobytes()).hexdigest() for x in p]


def step(net, optimizer, batch):
    optimizer.zero_grad(set_to_none=True)
    value, _ = net.assess(batch)
    value.sum().backward()
    norm = torch.stack([p.grad.flatten(1).square().sum(1) for p in net.parameters()]).sum(0).sqrt()
    for p in net.parameters():
        p.grad.mul_((1./norm.clamp(min=1.)).reshape(-1, *([1]*(p.ndim-1))))
    optimizer.step()
    return torch.stack((value.detach(), norm), 1)


def sample(data, ix):
    return [v[ix] for v in data]


@torch.no_grad()
def check(net, batch):
    x, _, _, init, _, _, seen = batch
    first = net.forward(x, init, seen, True)
    gap = 0.
    for j in (1, 2, 3):
        partial = net.forward(x[:, :, :j], init, seen[:, :, :j], True)
        gap = max(gap, *(float((a[:, :, :j]-b).abs().max()) for a, b in zip(first, partial)))
    require(gap < 3.e-5, "prefix")
    return gap


@torch.no_grad()
def evaluate(net, panel, retain, width=128):
    n = len(panel[0])
    batches = []
    for j in range(7680, n, width):
        batch = [x[j:j+width].unsqueeze(0).expand(net.size, *x[j:j+width].shape) for x in panel]
        out = net.assess(batch, True, retain)[1]
        batches.append([z.double().cpu().numpy() for z in out])
    returns, m, err, cost, buy, text = (np.concatenate(items, axis=1) for items in zip(*batches))
    tokens = (buy*UNIT).astype(np.int64)
    require((tokens == buy*UNIT).all() and tokens.min() >= 0 and tokens.sum(2).max() <= UNIT and
            (tokens.sum(2) @ ORDERS).max() <= 15*UNIT, "Q24 physical feasibility")
    y = 1.-err.sum(3)/8.-err.max(3)/2.-cost
    require(np.isfinite(y).all() and abs(y-returns).max() < 1.e-10 and text.min() > 0., "net value")
    risk = np.logaddexp(math.log(.5/.4)-.4*y, math.log(.5/2.)-2.*y)
    def mean(v):
        return v.mean((1, 2))
    peak = risk.max((1, 2))
    log = peak+np.log(mean(np.exp(risk-peak[:, None, None])))
    scores = np.column_stack((mean(y), mean(m), log, mean(cost), mean(-np.log(text)), mean(err),
                              buy.sum(2).mean(1)))
    labels = ("return", "bounded", "exp_log", "cost", "nll", "text", "light", "energy", "motion",
              "buy_text", "buy_light", "buy_energy", "buy_motion")
    return [dict(zip(labels, a.tolist())) for a in scores]


def run(device, steps=STEPS, batch=BATCH, packed=PUBLIC_NUMBERS):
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
    model = Head(scale, device)
    init = fingerprint(model)
    require(len(set(init)) == 3 and all(len(set(init[i:i+8])) == 1 for i in range(0, 24, 8)), "matched weights")
    order = draws(steps, batch)
    indices = torch.tensor(order, device=device).repeat_interleave(8, dim=0)
    schedule = [hashlib.sha256(a.tobytes()).hexdigest() for a in order]
    optimizer = torch.optim.AdamW(model.parameters(), lr=.003)
    log = []
    for k in range(steps):
        stat = step(model, optimizer, sample(panel, indices[:, k]))
        if k+1 in (1, 16, 64, 128, 256, steps):
            require(torch.isfinite(stat).all(), "finite fit")
            log.append((k+1, stat.cpu().tolist()))
    final = fingerprint(model)
    require(len(set(final)) == 24 and all(a != b for a, b in zip(init, final)), "distinct learning")
    gap = check(model, sample(panel, indices[:, 0]))
    values = evaluate(model, panel, False)
    baseline = evaluate(model, panel, True)
    require(all(r == baseline[0] for r in baseline), "common endowment")
    rows = [dict(seed=seed, memory=bool(mem), risk=bool(risk), feedback=bool(feedback),
             initial=init[i], final=final[i], score=values[i],
             trace=[[n, *entry[i]] for n, entry in log])
            for i, (seed, mem, risk, feedback) in enumerate(SET)]
    return dict(source=DIGEST, steps=steps, batch=batch, items=[7680, 3072], n=model.num, scales=scale.tolist(),
                draws=schedule, records=rows, retain=baseline[0], gap=gap, seconds=time.perf_counter()-start,
                device=name, cuda=torch.version.cuda, torch=str(torch.__version__), numpy=np.__version__,
                peak=torch.cuda.max_memory_allocated() if device == "cuda" else None)


if __name__ == "__main__":
    result = run("cuda")
    with open("results.json", "x") as f:
        print(json.dumps(result, sort_keys=True, allow_nan=False, separators=(",", ":")), file=f)
    print(result["device"], result["seconds"], len(result["records"]))
