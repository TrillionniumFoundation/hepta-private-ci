"""Nested conditional certainty equivalents on equal-spend portfolios. No speaker feature."""
from pooled import (torch, nn, np, math, itertools, time, hashlib, json, require, Head, data,
                    SET, SEEDS, DIM, DIGEST, PUBLIC_NUMBERS, UNIT, fingerprint, step)

NAMES = ("mean", "constant", "terminal", "recursive")
DESIGN = list(itertools.product(SEEDS, ("leak", "paired"), NAMES))
STAGES = 192
CUTOFF = 7680
LOT = 16./UNIT
CENTER, WIDTH = .6, .35


def transform(x, b):
    return x-b*(((x-CENTER).square()+WIDTH**2).sqrt()-WIDTH)


def inverse(z, b):
    v = z-CENTER-b*WIDTH
    d = 1.-b*b
    return CENTER+(v+b*(v.square()+d*WIDTH**2).sqrt())/d


class Tree:
    def __init__(self, code, observed, device, dtype=torch.float32):
        # Prefix codes include the command, allowed color set and revealed physical bits.
        self.groups, self.bits, self.raw = [], [], []
        n = len(code)
        for t in range(4):
            _, sample, group = np.unique(code[:, :t+1].reshape(n, -1), axis=0,
                                         return_inverse=True, return_index=True)
            self.raw.append(group)
            self.bits.append(torch.as_tensor(observed[sample, t], device=device, dtype=dtype))
            self.groups.append(torch.as_tensor(group, dtype=torch.long, device=device))
        self.count = [np.bincount(row) for row in self.raw]
        self.width = list(map(len, self.count))
        self.first = sample
        self.reduce, self.prob = [], []
        # Each matrix gives one conditional mean per column. Zero count states are absent.
        for t, idx in enumerate(self.raw):
            a = np.zeros((n, self.width[t]))
            a[np.arange(n), idx] = 1./self.count[t][idx]
            self.reduce.append(torch.as_tensor(a, device=device, dtype=dtype))
            if t != 3:
                child = self.raw[t+1]
                p = np.zeros((self.width[t+1], self.width[t]))
                p[child, idx] = self.count[t+1][child]/self.count[t][idx]
                require((p > 0.).sum() == self.width[t+1] and np.max(abs(p.sum(0)-1.)) < 1.e-12, "tree")
                self.prob.append(torch.as_tensor(p, device=device, dtype=dtype))
        self.root = torch.as_tensor(self.count[0]/n, device=device, dtype=dtype)
        self.coeff = [.15+.60*b for b in self.bits]
        self.level = torch.stack([b[g] for b, g in zip(self.coeff, self.groups)], 1)

    def aggregate(self, rewards, moving=True):
        v = None
        for t in (3, 2, 1, 0):
            b = self.coeff[t] if moving else .45
            z = transform(rewards[:, :, t], self.level[:, t] if moving else b) @ self.reduce[t].to(rewards)
            if t != 3:
                # Parent risk parameter prices the child value, not the child's parameter.
                if moving:
                    link = transform(v.unsqueeze(-1), b[None, None, :])
                    active = (link*self.prob[t]).sum(1)
                else:
                    active = transform(v, b) @ self.prob[t].to(rewards)
                z = (z+(3-t)*active)/(4-t)
            v = inverse(z, b)
        return inverse(transform(v, .45) @ self.root.to(rewards), .45)

    def objectives(self, y):
        return torch.stack((y.mean((1, 2)), inverse(transform(y, .45).mean((1, 2)), .45),
                            transform(y, self.level).mean((1, 2)), self.aggregate(y)), 1)


class Panel:
    def __init__(self, tensors, sl, device):
        raw, mask, truth, _, target, base, seen = tensors
        signal = seen[:, torch.arange(4), [0, 1, 2, 1]].cpu().numpy()
        thresholds = np.median(signal[:CUTOFF], 0)
        bit = (signal[sl] > thresholds).astype(np.float32)
        symbols = np.zeros((len(bit), 4, 3), np.float32)
        symbols[:, np.arange(4), [0, 1, 2, 1]] = 2.*bit-1.
        code = np.concatenate((raw[sl, :, :12].cpu().numpy(), symbols), 2)
        self.tree = Tree(code, bit, device)
        ix = self.tree.first
        self.features = torch.as_tensor(code[ix], device=device)
        self.command = mask[sl][torch.as_tensor(ix, device=device)]
        self.labels, self.y, self.base = truth[sl], target[sl], base[sl]
        self.start = target[:CUTOFF].double().mean(0).float()
        self.scale = torch.cat((-base[:CUTOFF].double().log().mean().reshape(1),
                                 (target[:CUTOFF].double()-self.start).square().mean(0))).float()
        self.thresholds = thresholds.tolist()
        require(self.scale.min() > 0 and self.tree.width[-1] <= 256, "scales and capacity")


class Program(Head):
    def __init__(self, panel, device):
        super().__init__(panel.scale.cpu().numpy(), device)
        self.actor = nn.Parameter(torch.zeros(len(DESIGN), 46, 2, device=device))
        self.start = panel.start
        self.num = sum(v[0].numel() for v in self.parameters())
        self.pick = torch.arange(len(DESIGN), device=device)
        self.kind = self.pick%4
        self.permute = [(0, 1, 2, 3), (0, 2, 1, 3), (0, 3, 1, 2)]
        self.reverse = [(0, 1, 2, 3), (0, 2, 1, 3), (0, 2, 3, 1)]
        require([x[1] for x in SET] == [int(k[1] == "paired") for k in DESIGN], "pairing")

    def deliver(self, panel, rounded, control):
        state = self.encode(panel.features[None].expand(self.size, -1, -1, -1))
        k, n, _, _ = state.shape
        o = torch.bmm(state.flatten(1, 2), self.read).reshape(k, n, 4, 46)+self.adjust[:, :, None]
        signal = 2.*torch.bmm(o.flatten(1, 2).tanh(), self.actor).reshape(k, n, 4, 2).tanh()
        z = o[..., :43]
        physical = (self.start+self.scale[1:].sqrt()*o[..., 43:]).clamp(0., 1.)
        terminal = torch.cat((self.plan[..., 4], self.plan.new_zeros(k, 1)), 1).softmax(1)[:, :4]
        capital = (15.*terminal).minimum(self.prices)
        plan = capital[:, None]*self.plan[:, :, :4].softmax(1)
        if rounded:
            plan = (plan.double()/LOT).floor()*LOT
            signal = signal.double()
        if control == "retain":
            plan = 0.*plan
        rows = list(plan[:, None].expand(k, n, 4, 4).unbind(2))
        if control == "on":
            for t in range(3):
                ix, undo = self.permute[t], self.reverse[t]
                x, y = (v[..., ix].reshape(k, n, 2, 2) for v in rows[t:t+2])
                a = torch.minimum(x[..., 0], y[..., 1])
                b = torch.minimum(x[..., 1], y[..., 0])
                ratio = signal[:, :, t].expm1()
                shift = a*b*ratio/(a*(1.+ratio)+b).clamp_min(1.e-24)
                if rounded:
                    shift = torch.trunc(shift/LOT)*LOT
                move = torch.stack((shift, -shift), -1)
                rows[t], rows[t+1] = [(u.flatten(2))[..., undo] for u in (x+move, y-move)]
        actual = torch.stack(rows, 2)
        if rounded:
            require(torch.equal(actual.sum(2), plan.sum(1)[:, None].expand(k, n, 4)) and
                    torch.equal(actual.sum(3), plan.sum(2)[:, None].expand(k, n, 4)) and
                    actual.min() >= 0. and (actual.sum(2) <= self.prices).all() and actual.sum((2, 3)).max() <= 15.,
                    "integer budget")
        return actual/self.prices, z, physical

    def price(self, panel, rounded=False, control="on"):
        buy, z, physical = self.deliver(panel, rounded, control)
        idx = panel.tree.groups[-1]
        label = panel.labels
        color = z[..., :4].unsqueeze(2)
        offer = color.masked_fill(panel.command[None, :, :, None] == 0., -torch.inf).softmax(-1)
        mass = (offer.index_select(1, idx)*label[None, :, None, None, :4]).sum(-1)
        for l, r in ((4, 8), (8, 33), (33, 43)):
            prob = (z[..., l:r].softmax(-1).index_select(1, idx)*label[None, :, None, l:r]).sum(-1)
            mass = mass*prob.unsqueeze(-2)
        init = self.start
        d = init+(buy[..., 1:]*(physical-init)).cumsum(2)
        qty = buy.index_select(1, idx)
        tilt = mass-panel.base[None, :, :, None]
        text = panel.base+(63./64.)*(tilt*qty[..., 0].unsqueeze(2)*self.tri).sum(-1)
        error = torch.cat((-text.log().unsqueeze(-1), (d.index_select(1, idx)-panel.y[None, :, None]).square()), -1)
        err = error/self.scale
        fee = ((qty*self.prices).sum(-1).cumsum(-1)/16.+self.fee)/256.
        y = 1.-err.sum(-1)/8.-err.amax(-1)/2.-fee
        return y, err, fee, qty

    def assess(self, batch):
        y = self.price(batch)[0]
        q = batch.tree.objectives(y)
        return -q[self.pick, self.kind], q


def explicit(y, tree):
    # Scalar recursion uses record counts and sums, with no transition matrices.
    ids = tree.raw
    b = tree.level.detach().cpu().double().numpy()
    def u(v, c):
        return v-c*(np.hypot(v-CENTER, WIDTH)-WIDTH)
    def inv(z, c):
        q = z-CENTER-c*WIDTH
        return CENTER+(q+c*math.sqrt(q*q+(1.-c*c)*WIDTH**2))/(1.-c*c)
    old = None
    for t in reversed(range(4)):
        next_value = np.empty(len(y))
        for k in range(tree.width[t]):
            at = np.flatnonzero(ids[t] == k)
            c = b[at[0], t]
            require(np.all(b[at, t] == c), "predictable price")
            p = u(y[at, t], c)
            if old is not None:
                p = p+(3-t)*u(old[at], c)
            next_value[at] = inv(p.mean()/(4-t), c)
        old = next_value
    return inv(u(old, .45).mean(), .45)


def identities(panel, y):
    a = y[:3].detach().double().requires_grad_(True)
    tree = panel.tree
    r = tree.aggregate(a)
    q = tree.aggregate(a, False)
    f = inverse(transform(a, .45).mean((1, 2)), .45)
    g, = torch.autograd.grad(r.sum(), a)
    rng = np.random.default_rng(6308)
    v = torch.tensor(rng.uniform(-1., 1., size=tuple(a.shape)), dtype=a.dtype, device=a.device)
    d = (g*v).sum((1, 2)).tolist()
    step_size = 1.e-5
    gap = fd = 0.
    for i, z in enumerate(a.detach().cpu().numpy()):
        delta = step_size*v[i].cpu().numpy()
        root = explicit(z, tree)
        p = (explicit(z+delta, tree)-explicit(z-delta, tree))/(2.*step_size)
        gap, fd = max(gap, abs(root-r[i].item())), max(fd, abs(p-d[i]))
    flat = float(abs(q-f).max().detach())
    require(float(g.min()) > 0. and max(gap, flat, fd) < 2.e-4, "recursion")
    return dict(explicit=gap, constant=flat, tangent=fd, minimum=float(g.min()))


@torch.no_grad()
def summarize(net, panel, control):
    y, e, cost, quantity = net.price(panel, True, control)
    scores = panel.tree.objectives(y)
    cash = (quantity*net.prices).sum(-1)
    metrics = torch.cat((scores, cost.mean((1, 2))[:, None], e.mean((1, 2)), quantity.sum(2).mean(1)), 1)
    require(torch.isfinite(metrics).all(), "metric")
    return metrics.cpu().tolist(), quantity, cash


def parity(net, panel):
    # Distinct leaves sharing the same observed prefix cannot be distinguished.
    a = panel.tree
    v = 0.
    with torch.no_grad():
        for rounded in (False, True):
            for x in net.deliver(panel, rounded, "on"):
                for t in range(4):
                    idx = a.raw[t][a.first]
                    _, first, addr = np.unique(idx, return_index=True, return_inverse=True)
                    old = x[:, :, t]
                    twin = old.index_select(1, torch.as_tensor(first[addr], device=x.device))
                    v = max(v, float(abs(twin-old).max()))
    require(v == 0., "causality")
    return v


def study(device, packed=PUBLIC_NUMBERS, steps=STAGES, limit=None):
    start = time.monotonic()
    gpu = device == "cuda"
    if gpu:
        require(torch.cuda.is_available() and "T4" in torch.cuda.get_device_name(0), "T4")
        torch.backends.cuda.matmul.allow_tf32 = False
    torch.set_num_threads(1)
    source, _ = data(device, packed)
    train = Panel(source, slice(0, CUTOFF if limit is None else limit), device)
    dev = Panel(source, slice(CUTOFF, None if limit is None else CUTOFF+limit), device)
    net = Program(train, device)
    before = fingerprint(net)
    require(len(set(before)) == 3 and len(DESIGN) == net.size and torch.equal(train.scale, dev.scale), "starts")
    solver = torch.optim.AdamW([{"params":[v for k, v in net.named_parameters() if k not in ("actor", "plan")],
                                 "lr":.005}, {"params":[net.plan, net.actor], "lr":.012}], foreach=False)
    trace = []
    for j in range(1, steps+1):
        z = step(net, solver, train)
        if j in (1, 8, 32, 96, steps):
            require(torch.isfinite(z).all(), "loss")
            trace.append(dict(step=j, losses=z.cpu().tolist(), seconds=time.monotonic()-start))
            print("trace", j, round(time.monotonic()-start, 3), flush=True)
    final = fingerprint(net)
    require(len(set(final)) == len(DESIGN) and len(set(final+before)) == 27, "distinct updates")
    out = dict(device=torch.cuda.get_device_name(0) if gpu else "cpu", torch=str(torch.__version__),
               actual_cuda=net.drive.is_cuda, labels=list(NAMES)+["cost", "text", "light", "energy", "motion",
                   "buy_text", "buy_light", "buy_energy", "buy_motion"], steps=steps, draw=DIGEST,
               fits=DESIGN, trace=trace, start=before, final=final, params=net.num,
               scale=net.scale.cpu().tolist(), thresholds=train.thresholds)
    for key, d in (("train", train), ("dev", dev)):
        rows, qty, cash = summarize(net, d, "on")
        disabled, old, budget = summarize(net, d, "off")
        keep = summarize(net, d, "retain")[0]
        require(torch.equal(qty.sum(2), old.sum(2)) and torch.equal(cash, budget), "both margins")
        with torch.no_grad():
            y = net.price(d, True)[0]
        out[key] = dict(n=len(d.y), nodes=d.tree.width, checks=identities(d, y), prefix=parity(net, d),
                        on=rows, off=disabled, retain=keep,
                        movement=abs(qty-old).sum((2, 3)).mean(1).cpu().tolist())
    out.update(peak=torch.cuda.max_memory_allocated() if gpu else None, seconds=time.monotonic()-start)
    return out


if __name__ == "__main__":
    result = study("cuda")
    with open("results.json", "x") as f:
        json.dump(result, f, sort_keys=True, allow_nan=False)
