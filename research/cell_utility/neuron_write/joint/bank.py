"""One coherent widened GPT-NeoX MLP, installed only in memory."""
from contextlib import contextmanager
from dataclasses import dataclass
import torch
from torch.nn import functional as fn
from ..margin.update import fit
from ..solve import Cache, J, final, index, need, row_update


@dataclass
class Panel:
    x: torch.Tensor
    base: torch.Tensor
    original: torch.Tensor

    def activations(self, matrix):
        return fn.linear(self.x, matrix[:, :128], matrix[:, 128])

    def predict(self, net, matrix):
        h = fn.gelu(self.activations(matrix))
        return final(net, self.base + h @ matrix[:, 129:])


@torch.no_grad()
def observe(net, data):
    pts = index(data)
    seen = []
    def record(mod, inputs):
        seen.append(inputs[0][pts].clone())
    g = net.gpt_neox
    hooks = [m.register_forward_pre_hook(record) for m in (
        g.layers[5].mlp.dense_h_to_4h, g.final_layer_norm)]
    try:
        logits = net(**data).logits[pts]
    finally:
        for hook in hooks:
            hook.remove()
    x, z = seen
    return Panel(x, z, logits)


@contextmanager
def install(net, matrix):
    """Use real enlarged projection layers and restore both original modules on every exit."""
    need(matrix.ndim == 2 and matrix.shape[1] == 257 and torch.isfinite(matrix).all())
    mlp = net.gpt_neox.layers[5].mlp
    a, b = mlp.dense_h_to_4h, mlp.dense_4h_to_h
    count = len(matrix)
    with torch.no_grad(), torch.random.fork_rng(devices=[]):
        first = torch.nn.Linear(128, 512+count).requires_grad_(False).eval()
        second = torch.nn.Linear(512+count, 128).requires_grad_(False).eval()
        first.weight.copy_(torch.cat([a.weight, matrix[:, :128]]))
        first.bias.copy_(torch.cat([a.bias, matrix[:, 128]]))
        second.weight.copy_(torch.cat([b.weight, matrix[:, 129:].T], dim=1))
        second.bias.copy_(b.bias)
        need(torch.equal(first.weight[:512], a.weight) and torch.equal(first.bias[:512], a.bias))
        need(torch.equal(second.weight[:, :512], b.weight) and torch.equal(second.bias, b.bias))
    try:
        mlp.dense_h_to_4h, mlp.dense_4h_to_h = first, second
        yield
    finally:
        mlp.dense_h_to_4h, mlp.dense_4h_to_h = a, b


def initial(bias=-8.):
    v = torch.zeros(257)
    v[128] = bias
    return v


def view(panel, i, independent=False, bias=-8.):
    start = 4*i
    ids = list(range(start, start+4))
    if not independent:
        ids += list(range(start)) + list(range(start+4,24))
    ids += list(range(24,36))
    return Cache(panel.x[ids], panel.base[ids], panel.original[ids], initial(bias))


def solve(net, panel, targets, method):
    if method not in ("shared", "isolated", "zero_prior"):
        raise ValueError("unknown direct method")
    bank, stats = [], []
    for i, target in enumerate(targets):
        cache = view(panel, i, method == 'isolated', 0. if method == 'zero_prior' else -8.)
        v, info = fit(net, cache, target, 'bounded')
        need(info["state"] != "invalid")
        bank.append(v)
        stats.append({k: info[k] for k in ('rank', 'state', 'violations')} |
                     {"n_steps": len(info["steps"])})
    return torch.stack(bank), {"units": stats, "backward": 0}


def bp(net, panel, targets, analytic):
    before = torch.zeros(6, 257)
    if analytic:
        goal = torch.full((36,), -8.)
        goal[:4] = 8.
        for i in range(6):
            before[i, :129] = row_update(view(panel, i).x, initial(), goal)[0]
    else:
        layer = net.gpt_neox.layers[5].mlp.dense_h_to_4h
        before[:, :128] = layer.weight[J:J+6]
        before[:, 128] = layer.bias[J:J+6]
    labels = torch.tensor(targets).repeat_interleave(4)
    ref = panel.original[24:].log_softmax(-1)
    prob = ref.exp()
    update = torch.zeros_like(before, requires_grad=True)
    optimizer = torch.optim.Adam([update], lr=.05)
    losses = []
    for _ in range(32):
        optimizer.zero_grad(set_to_none=True)
        lp = panel.predict(net, before+update).log_softmax(-1)
        loss = -lp[torch.arange(24), labels].mean() + (prob*(ref-lp[24:])).sum(-1).mean()
        need(torch.isfinite(loss))
        loss.backward()
        optimizer.step()
        losses.append(float(loss.detach()))
    return before + update.detach(), {"backward": 32, "start": losses[0], "last": losses[-1]}


def build(net, data, targets, method):
    panel = observe(net, data)
    if method in ("bp", "gate_bp"):
        return bp(net, panel, targets, method == "gate_bp")
    return solve(net, panel, targets, method)
