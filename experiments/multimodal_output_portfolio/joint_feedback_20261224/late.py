"""Fine information as a restricted residual with one coarse recurrent pass."""
from demand import (torch, nn, np, time, json, hashlib, SEEDS, DIGEST, PUBLIC_NUMBERS,
                    require, CUTOFF, Finer, STAGES, data, step, fingerprint, attach, Buyer,
                    PRICES, measures, check_paths)

LATE_FITS = [(s, b, l, r) for s in SEEDS for b in ("leak", "paired")
             for l in ("all", "motion") for r in ("constant", "recursive")]


class Late(Buyer):
    def __init__(self, panel, device):
        super().__init__(panel, device)
        panel.tariff.opt.zero_()
        self.effect = nn.Parameter(torch.zeros(self.size, 2, 2, 3, 46, device=device))
        self.num = sum(v[0].numel() for v in self.parameters())
        self.stored = None
        self.passes = 0

    def protect(self):
        return self.pick % 4 >= 2

    def encode(self, x):
        self.passes += 1
        x = x.clone()
        x[:, :, 2, 12:14] = 0.
        return super().encode(x)

    def coarse(self, panel, rounded, control):
        return super().deliver(panel, rounded, control)

    def deliver(self, panel, rounded, control):
        base = self.stored if self.stored is not None else self.coarse(panel, rounded, control)
        if self.blind:
            return base
        qty, z, physical = base
        a, b, m = panel.features[:, 2, 12:15].unbind(1)
        bits = torch.stack((a, b, a*b), -1)
        side = torch.stack(((1.-m)*.5, (1.+m)*.5), -1)
        code = (bits[:, None]*side[:, :, None]).flatten(1).contiguous()
        # The residual is applied to the public readout. The actor cannot see it.
        table = self.effect.transpose(1, 2).flatten(1, 2).reshape(self.size, 2, 6, 46)
        delta = torch.matmul(code, table).transpose(1, 2)
        mask = (~self.protect())[:, None, None, None]
        d = torch.cat((delta[..., :45]*mask, delta[..., 45:]), -1)
        late = (physical[:, :, 2:]+d[..., 43:]*self.scale[1:].sqrt()).clamp(0., 1.)
        return (qty, torch.cat((z[:, :, :2], z[:, :, 2:]+d[..., :43]), 2),
                torch.cat((physical[:, :, :2], late), 2))

    def both(self, panel, rounded):
        require(self.stored is None and not self.blind, "shared pass")
        n = self.passes
        try:
            self.stored = self.coarse(panel, rounded, "on")
            result = super().both(panel, rounded)
        finally:
            self.stored = None
            self.blind = False
        require(self.passes == n+1, "recurrence count")
        return result


@torch.no_grad()
def protected(net, panel, fresh=False):
    results = []
    for q in (False, True):
        net.blind = True
        before = net.deliver(panel, q, "on")
        net.blind = False
        after = net.deliver(panel, q, "on")
        m = net.protect()
        require(torch.equal(before[0], after[0]) and torch.equal(before[1][m], after[1][m])
                and torch.equal(before[2][m, ..., :2], after[2][m, ..., :2]), "protected paths")
        if fresh:
            require(all(torch.equal(x, y) for x, y in zip(before, after)), "zero start")
        for x, y in zip(before, after):
            require(torch.equal(x[:, :, :2], y[:, :, :2]), "prefix")
        results.append([(x != y).flatten(1).sum(1).tolist() for x, y in zip(before, after)])
    require((net.effect[m, ..., :45] == 0.).all(), "inactive entries")
    return results


def study72(device, packed=PUBLIC_NUMBERS, steps=STAGES, limit=None, checkpoint=None):
    begin = time.monotonic()
    gpu = device == "cuda"
    if gpu:
        require(torch.cuda.is_available() and "T4" in torch.cuda.get_device_name(0), "T4")
        torch.backends.cuda.matmul.allow_tf32 = False
    torch.set_num_threads(1)
    source, _ = data(device, packed)
    panel = attach(Finer(source, slice(0, CUTOFF if limit is None else limit), device))
    net = Late(panel, device)
    before = fingerprint(net)
    protected(net, panel, True)
    require(len(set(before)) == 3 and not panel.tariff.opt.any(), "design")
    solver = torch.optim.AdamW([{"params":[x for k, x in net.named_parameters() if k not in ("actor", "plan")],
                                "lr":.005}, {"params":[net.plan, net.actor], "lr":.012}], foreach=False)
    history = []
    start = net.passes
    n = []
    for j in range(1, steps+1):
        v = step(net, solver, panel)
        if j in (1, 8, 32, 96, steps):
            require(torch.isfinite(v).all() and torch.isfinite(net.effect.grad).all(), "optimization")
            require((net.effect.grad[net.protect(), ..., :45] == 0.).all(), "inactive derivative")
            grad = net.effect.grad.flatten(1).norm(dim=1)
            n.append(float(grad.min()))
            history.append(dict(step=j, losses=v.tolist(), seconds=time.monotonic()-begin))
            print(j, history[-1]["seconds"], flush=True)
    require(net.passes == start+steps and max(n) > 0, "single pass and connection")
    final = fingerprint(net)
    out = dict(device=torch.cuda.get_device_name(0) if gpu else "cpu", actual_cuda=net.drive.is_cuda,
               torch=str(torch.__version__), steps=steps, draw=DIGEST, fits=LATE_FITS, trace=history,
               start=before, final=final, params=net.num, fees=PRICES, thresholds=panel.thresholds,
               cuts=panel.cuts, passes=net.passes-start, minimum_gradient=n)
    if checkpoint is not None:
        with open(checkpoint, "xb") as f:
            torch.save({k:v.detach().cpu() for k,v in net.state_dict().items()}, f)
        with open(checkpoint, "rb") as f:
            out["checkpoint"] = hashlib.sha256(f.read()).hexdigest()
    out["train"] = dict(n=len(panel.y), nodes=panel.tree.width, coarse=panel.old.width,
                        changed=protected(net, panel), hard=measures(net, panel, True),
                        soft=measures(net, panel, False), prefix=check_paths(net, panel))
    out.update(seconds=time.monotonic()-begin, peak=torch.cuda.max_memory_allocated() if gpu else None)
    return out


if __name__ == "__main__":
    result = study72("cuda", checkpoint="weights.pt")
    with open("results.json", "x") as f:
        json.dump(result, f, sort_keys=True, allow_nan=False)
