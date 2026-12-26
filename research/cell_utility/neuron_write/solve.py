"""One last-layer neuron. No other slots of the model are trainable."""
from contextlib import contextmanager
from dataclasses import dataclass

import torch
from torch.nn import functional as fn

J = 55
N = 4
BASE = "gpt_neox.layers.5.mlp."
PARAMS = tuple(BASE + s for s in
               ("dense_h_to_4h.weight", "dense_h_to_4h.bias", "dense_4h_to_h.weight"))


def need(ok):
    if not ok:
        raise ValueError("neuron write invariant failed")


def hidden_parts(net):
    layer = net.gpt_neox.layers[5].mlp
    return layer.dense_h_to_4h.weight, layer.dense_h_to_4h.bias, layer.dense_4h_to_h.weight


def view(net):
    a, b, c = hidden_parts(net)
    return a[J, :], b[J:J+1], c[:, J]


def original(net):
    return torch.cat(view(net)).detach()


@contextmanager
def write(net, v):
    need(v.shape == (257,) and torch.isfinite(v).all())
    old = original(net)
    def put(values):
        with torch.no_grad():
            for dst, src in zip(view(net), values.split([128, 1, 128]), strict=True):
                dst.copy_(src)
    try:
        put(v)
        yield
    finally:
        put(old)
        need(torch.equal(original(net), old))


def batch(tok, texts):
    rows = [tok(t, add_special_tokens=False)["input_ids"] for t in texts]
    w = max(map(len, rows))
    ids = torch.tensor([s + [0]*(w-len(s)) for s in rows])
    mask = torch.tensor([[1]*len(s) + [0]*(w-len(s)) for s in rows])
    return {"input_ids": ids, "attention_mask": mask}


def index(data):
    return torch.arange(len(data["input_ids"])), data["attention_mask"].sum(1)-1


def final(net, residual):
    return net.embed_out(net.gpt_neox.final_layer_norm(residual))


def pre(x, v):
    return fn.linear(x, v[:128][None, :], v[128:129])


@dataclass
class Cache:
    x: torch.Tensor
    remainder: torch.Tensor
    baseline: torch.Tensor
    before: torch.Tensor

    def logits(self, net, v):
        y = fn.gelu(pre(self.x, v))
        return final(net, self.remainder + y*v[129:])


@torch.no_grad()
def capture(net, data):
    points = index(data)
    tensors = []
    def save(module, args):
        tensors.append(args[0][points].clone())
    g = net.gpt_neox
    hooks = [m.register_forward_pre_hook(save) for m in (
        g.layers[5].mlp.dense_h_to_4h, g.final_layer_norm)]
    try:
        raw = net(**data).logits[points]
    finally:
        for hook in hooks:
            hook.remove()
    x, residual = tensors
    v = original(net)
    y = fn.gelu(pre(x, v))
    return Cache(x, residual-y*v[129:], raw, v)


def margins(logits, target):
    others = logits.clone()
    others[..., target] = -torch.inf
    return logits[..., target] - others.amax(dim=-1)


def center(a):
    return a - a.mean(dim=-1, keepdim=True)


def row_update(x, before, goal):
    """Minimum norm in the augmented input space. Verify attainability externally."""
    x = x.double()
    features = torch.cat([x, torch.ones_like(x[:, :1])], dim=1)
    old = before[:129].double()
    solved = torch.linalg.lstsq(features, goal.double() - features @ old, driver="gelsd")
    return (old + solved.solution).float(), int(solved.rank)


@torch.no_grad()
def direct(net, cache, target, random_seed=None):
    goal = torch.full((len(cache.x),), -8.)
    goal[:N] = 8.
    incoming, rank = row_update(cache.x, cache.before, goal)
    e = net.embed_out.weight
    gain = net.gpt_neox.final_layer_norm.weight
    w = (e[target]-e.mean(dim=0))*gain
    if random_seed is not None:
        w = torch.randn(w.shape, generator=torch.Generator().manual_seed(random_seed))
    unit = fn.normalize(center(w), dim=0)
    base = center(cache.remainder[:N])
    scale = base.norm(dim=1).mean()
    shifts = (.5, 1., 2., 4., 8.)
    scores, options = [], []
    for mult in shifts:
        out = (mult*scale*unit - base.mean(dim=0)) / fn.gelu(goal[0])
        v = torch.cat([incoming, out])
        score = margins(cache.logits(net, v)[:N], target).min()
        need(torch.isfinite(score))
        scores.append(float(score))
        options.append(v)
    idx = next((i for i, m in enumerate(scores) if m >= .5),
               max(range(len(scores)), key=scores.__getitem__))
    return options[idx], dict(scale=shifts[idx], scores=scores, rank=rank, backward=0,
                              errors=(pre(cache.x, incoming).flatten()-goal).abs().tolist())


def optimize(initial, target, baseline, logits_fn):
    reference = baseline[N:].log_softmax(-1)
    prob = reference.exp()
    delta = torch.zeros_like(initial, requires_grad=True)
    optimizer = torch.optim.Adam([delta], lr=.05)
    losses = []
    for _ in range(32):
        optimizer.zero_grad(set_to_none=True)
        lp = logits_fn(initial+delta).log_softmax(-1)
        loss = -lp[:N, target].mean() + (prob*(reference-lp[N:])).sum(-1).mean()
        need(torch.isfinite(loss))
        loss.backward()
        optimizer.step()
        losses.append(float(loss.detach()))
    return initial+delta.detach(), dict(backward=32, initial=losses[0], last=losses[-1])


def cached_bp(net, cache, target):
    return optimize(cache.before, target, cache.baseline, lambda v: cache.logits(net, v))


def full_bp(net, data, target):
    """Rebuild each parameter tensor at each step, as in the source comparison."""
    ix = torch.tensor([J])
    points = index(data)
    before = original(net)
    wi, bi, wo = [t.detach().clone() for t in hidden_parts(net)]
    with torch.no_grad():
        baseline = net(**data).logits[points]
    def logits(v):
        replacement = {
            PARAMS[0]: wi.index_copy(0, ix, v[:128].reshape(1, 128)),
            PARAMS[1]: bi.index_copy(0, ix, v[128:129]),
            PARAMS[2]: wo.index_copy(1, ix, v[129:].reshape(128, 1)),
        }
        return torch.func.functional_call(net, replacement, (), data).logits[points]
    return optimize(before, target, baseline, logits)
