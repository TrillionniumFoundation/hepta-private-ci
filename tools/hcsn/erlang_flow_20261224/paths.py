"""Controlled substitution of continuous interlayer messages, frozen label codes."""

import json
import sys
import torch
from torch.nn import functional as F
from physical import Physical
from shd import data, rank_scores
from live_write import drive
from study import ridge


MODES = ("boundary", "margin", "corrected")


def channels_out(b, x):
    return torch.stack((6 * (b - 0.375), 0.36 - x, (0.36 - x) + (b - 0.5)), dim=-1)


class Paths(Physical):
    def __init__(self, source=None):
        super().__init__([70, 24] if source is None else [70, 24, 24])
        self.choice = source

    def send(self, i, b, margin):
        if i == 0 and self.choice is not None:
            return channels_out(b, margin)[..., self.choice]

    def observe(self, input_frame, state):
        u = input_frame
        for i, (layer, z) in enumerate(zip(self.layers, state, strict=True)):
            b, a, h = z.unbind()
            x = 0.36 - layer(u) - 3 * (b - h)
            if i + 1 == len(state):
                return channels_out(b, x)
            u = self.send(i, b, x)


def trace(net, x, steps=1):
    dt = x.new_full((16,), 0.2)
    return torch.cat(
        [net(b.transpose(0, 1), dt, steps=steps)[0] for b in x.split(512)], dim=1
    )


def pool(z):
    return z.unflatten(0, (8, 2)).mean(1).transpose(0, 1).flatten(1, 2)


@torch.no_grad()
def run(path):
    torch.manual_seed(701)
    torch.set_num_threads(1)
    ((x, y), (v, label), (q, gold)), people, _ = data(path)
    new = (people == 4) | (people == 5)
    target = F.one_hot(y, 20).to(x)
    t = (torch.arange(16, dtype=x.dtype) + 0.5) * (torch.pi / 16)
    basis = torch.cos(t[:, None] * torch.arange(3))
    code = (
        basis[:, None, :, None] * (target - target.mean(0))[None, :, None, :]
    ).reshape(-1, 60)
    prefix = Paths()
    drive(prefix.layers[0], x.transpose(0, 1), code)
    signals = trace(prefix, x)
    candidates = {}
    models = {}
    for choice in (None, 0, 1, 2):
        name = "one" if choice is None else MODES[choice]
        if choice is None:
            net, features = prefix, signals
        else:
            net = Paths(choice)
            net.layers[0].load_state_dict(prefix.layers[0].state_dict())
            drive(net.layers[1], signals[..., choice], code)
            features = trace(net, x)
        train, valid = pool(features), pool(trace(net, v))
        models[name] = net
        for j, read in enumerate(MODES):
            z = train[..., j].contiguous()
            sd = z.std(0, correction=0).clamp_min(0.05)
            w, b = ridge(z / sd, target, 0.1)
            weight = (w / sd[:, None]).T.contiguous()
            rank = rank_scores(F.linear(valid[..., j], weight, b), label)
            candidates[name, read] = (rank, weight, b)
            print(name, read, rank, file=sys.stderr, flush=True)
    selected = max(
        (k for k in candidates if k[0] != "one"), key=lambda k: candidates[k][0]
    )
    results = []
    cache = {}
    for name in ("boundary", "margin", "corrected", "one"):
        cache[name] = [pool(trace(models[name], q, s)) for s in (1, 2)]
        for j, read in enumerate(MODES):
            rank, weight, b = candidates[name, read]
            a, f = [F.linear(h[..., j], weight, b).argmax(1) for h in cache[name]]
            hit = a == gold
            if (name, read) == ("boundary", "boundary"):
                ref = hit
                assert int(hit.sum()) == 1232 and int(hit[new].sum()) == 949
            results.append(
                dict(
                    source=name,
                    output=read,
                    valid=rank[0],
                    mse=-rank[1],
                    official=int(hit.sum()),
                    unseen=int(hit[new].sum()),
                    by_speaker=[int(hit[people == k].sum()) for k in (4, 5)],
                    gain=int((hit & ~ref).sum()),
                    loss=int((~hit & ref).sum()),
                    flips=int((a != f).sum()),
                    refined=int((f == gold).sum()),
                )
            )
    return dict(selected=selected, rows=results)


if __name__ == "__main__":
    print(json.dumps(run(sys.argv[1]), indent=2, allow_nan=False))
