"""Paired time-specific state scaling and a common, risk-neutral allocation start."""
from itertools import product
import json
from pathlib import Path
import numpy as np
import torch

from av_data import digest
from joint_dates import D, SEEDS, Generator, evaluate
from resource_opt import require


def tasks():
    for scale, start, body, risk, seed in product(("raw", "scaled"), ("flat", "table"),
                                                 ("leak", "hx"), ("fixed", "forward"), SEEDS):
        yield f"{scale}_{start}_{body}_{risk}_{seed}", (scale, start, body, risk, seed)


def intercepts(root):
    old = json.loads(Path("dates-freeze.json").read_bytes())
    anchors = []
    for subset in ("ordinary", "script"):
        name = subset+"_neutral_single"
        path = root/"dates"/(name+".npy")
        require(old["policies"][name]["table"] == digest(path), "neutral policy")
        inc = np.load(path, allow_pickle=False).reshape(4, 4)
        left = 1.-np.vstack([np.zeros(4), inc.cumsum(0)[:-1]])
        prop = np.divide(inc, left, out=np.zeros_like(inc), where=left > 1.e-10)
        require(prop.min() >= 0. and prop.max() <= 1.+1.e-6, "head share")
        anchors.append(torch.logit(torch.tensor(prop.clip(.02, .98), dtype=D)))
    return torch.stack(anchors)


class Date:
    """A pure view of one step. Keep the original commitment and projection code."""
    def __init__(self, net, t, flag):
        self.net, self.t = net, t
        if net.start == "table":
            base = net.offset
            self.schedule = net.schedule[:, None]+base[0, :, None]+flag*(base[1]-base[0])[:, None]
        else:
            self.schedule = net.schedule

    def __getattr__(self, key):
        return getattr(self.net, key)

    def dynamics(self, z, carry):
        h, successor = self.net.dynamics(z, carry)
        if self.net.scale == "scaled":
            h = ((h-self.net.center[self.t])/(2.*self.net.width[self.t])).clamp(-2., 2.)
        return h, successor


class Controlled(Generator):
    def __init__(self, config, scales):
        scale, start, body, risk, seed = config
        super().__init__((body, risk, "ridge", seed), scales)
        self.scale, self.start = scale, start
        self.register_buffer("center", torch.zeros(4, 16, dtype=D))
        self.register_buffer("width", torch.ones(4, 16, dtype=D))
        self.register_buffer("offset", torch.zeros(2, 4, 4, dtype=D))

    @torch.no_grad()
    def calibrate(self, anchors, inputs, weights, config):
        _, _, body, risk, seed = config
        net = Generator((body, risk, "ridge", seed), self.scales.tolist())
        h = evaluate(net, inputs)[-1]
        m = np.einsum("i,ijk->jk", weights, h)
        s = np.sqrt(np.einsum("i,ijk->jk", weights, (h-m)**2))
        require(np.isfinite(s).all(), "readout")
        self.center.copy_(torch.tensor(m))
        self.width.copy_(torch.tensor(s.clip(.001, None)))
        self.offset.copy_(anchors-self.schedule[None])
        return dict(mean=m.mean(1).tolist(), sd=s.mean(1).tolist(), min=float(s.min()),
                    floored=int((s < .001).sum()))

    def update(self, state, chunk, prior, proposal, unseen, t, **kwargs):
        return Generator.update(Date(self, t, unseen), state, chunk, prior, proposal, unseen, t,
                                **kwargs)
