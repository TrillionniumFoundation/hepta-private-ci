"""Paired feedback ablations on identical public numerical inputs."""
from pooled import (torch, np, nn, math, json, time, hashlib, Head, data, require, fingerprint,
                    SET, SEEDS, STEPS, BATCH, DIM, UNIT, draws, evaluate, check, sample, step,
                    PUBLIC_NUMBERS, DIGEST)


class Constrained(Head):
    def __init__(self, scale, device, family):
        super().__init__(scale, device)
        self.family = family
        self.disable = False
        self.warm = False
        self.watch = False
        self.maxima = []
        self.radius = .25+.5*self.feedback

    def forward(self, x, initial, seen, rounding=False):
        state = self.encode(x)
        k, n, dates, _ = state.shape
        out = torch.bmm(state.reshape(k, -1, DIM), self.read).reshape(k, n, dates, 46)+self.adjust[:, :, None]
        anchors = seen.clone()
        anchors[..., 1] = initial[:, :, 1:2]
        physical = torch.clamp(anchors+self.scale[1:].sqrt()*out[..., 43:], 0., 1.)
        held = torch.zeros_like(x[:, :, 0, :4])
        if rounding:
            held = held.double()
        cash = torch.full_like(held[..., :1], 15.)
        actions = []
        watch = self.watch and self.family != "anchor"
        if watch:
            base_held, base_cash = held.clone(), cash.clone()
            bound = torch.zeros_like(cash)
            cap = (self.radius/2.).tanh()
        for t in range(dates):
            info = torch.cat((state[:, :, t], held, cash/15.), -1).float()
            raw = torch.bmm(info, self.actor)
            if self.disable or self.warm:
                delta = 0.*raw
            elif self.family == "anchor":
                delta = self.feedback*raw
            else:
                delta = self.radius*raw.tanh()
            schedule = self.plan[:, t:t+1]
            share = torch.softmax(schedule+delta, -1)
            buy = torch.minimum(share[..., :4]*cash/self.prices, 1.-held)
            if rounding:
                buy = torch.floor(buy*UNIT)/UNIT
            held = held+buy
            cash = cash-(buy*self.prices).sum(-1, keepdim=True)
            actions.append(buy)
            if watch:
                other = torch.softmax(schedule, -1).double()
                tv = .5*(share.double()-other).abs().sum(-1, keepdim=True)
                bound = bound+tv*base_cash+72./UNIT
                ref = torch.minimum(other[..., :4]*base_cash/self.prices, 1.-base_held)
                ref = torch.floor(ref*UNIT)/UNIT
                base_held = base_held+ref
                base_cash = base_cash-(ref*self.prices).sum(-1, keepdim=True)
                gap = .5*((self.prices*(held-base_held)).abs().sum(-1, keepdim=True)+(cash-base_cash).abs())
                self.maxima.append(torch.cat((tv, tv-cap, gap, gap-bound), 2).amax(1))
        return torch.stack(actions, 2), out[..., :43], physical


def study(device, steps=STEPS, batch=BATCH, packed=PUBLIC_NUMBERS):
    begin = time.perf_counter()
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
    baseline = None
    inits = common = None
    for family in ("anchor", "limit", "delayed"):
        started = time.perf_counter()
        model = Constrained(scale, device, family)
        init = fingerprint(model)
        if inits is None:
            inits = init
        require(inits == init and len(set(init)) == 3, "matched states")
        optimizer = torch.optim.AdamW(model.parameters(), lr=.003)
        log = []
        for k in range(steps):
            model.warm = family == "delayed" and k < steps//2
            stat = step(model, optimizer, sample(panel, indices[:, k]))
            if k+1 in (1, steps//2, steps):
                require(torch.isfinite(stat).all(), "fit")
                log.append((k+1, stat.cpu().tolist()))
            if k+1 == steps//2:
                half = fingerprint(model)
                if family == "anchor":
                    common = half[::2]
                if family == "delayed":
                    require(common == half[::2] == half[1::2], "matched warmup")
        final = fingerprint(model)
        require(len(set(final)) == 24 and all(a != b for a, b in zip(init, final)), "distinct fits")
        gap = check(model, sample(panel, indices[:, 0]))
        model.watch = True
        closed = evaluate(model, panel, False)
        model.watch, model.disable = False, True
        opened = evaluate(model, panel, False)
        maximum = [None]*len(SET)
        if family != "anchor":
            a = torch.stack(model.maxima).amax(0).cpu().numpy()
            require(a[:, 1].max() < 1.e-6 and a[:, 3].max() < 2.e-5, "variation bounds")
            maximum = a.tolist()
        else:
            require(closed[::2] == opened[::2], "unchanged date-only decisions")
            baseline = evaluate(model, panel, True)
            require(all(item == baseline[0] for item in baseline), "initial holdings")
        records = [dict(seed=s, memory=bool(h), risk=bool(r), arm=j, initial=init[i], boundary=half[i],
                        final=final[i], score=closed[i], disabled=opened[i], variation=maximum[i],
                        trace=[[k, *row[i]] for k, row in log])
                   for i, (s, h, r, j) in enumerate(SET)]
        groups[family] = dict(records=records, seconds=time.perf_counter()-started, gap=gap)
        print(family, groups[family]["seconds"], flush=True)
    return dict(source=DIGEST, items=[7680, 3072], device=name, cuda=torch.version.cuda,
                torch=str(torch.__version__), numpy=np.__version__, n=model.num, groups=groups,
                scales=scale.tolist(), retain=baseline[0], steps=steps, batch=batch, draws=schedule,
                peak=torch.cuda.max_memory_allocated() if device == "cuda" else None,
                seconds=time.perf_counter()-begin, gap=max(v["gap"] for v in groups.values()))


if __name__ == "__main__":
    result = study("cuda")
    with open("results.json", "x") as f:
        print(json.dumps(result, sort_keys=True, allow_nan=False, separators=(",", ":")), file=f)
    print(result["device"], result["seconds"])
