"""Matched Hepta reissue with the same 16-coordinate readout, gain and leakage as the control."""
from itertools import product
from pathlib import Path
import numpy as np
import torch

import killed
import strip
import roll_cell as cell
from av_data import digest
from condition import Controlled
from joint_dates import D, SEEDS, evaluate
from resource_opt import require

COMMIT = "5a91afbe305821231e6d6733a0f595845a07d772"
BODIES = ("leak", "roll", "half", "linearized", "noqueue")


def pinned():
    sources = {k+".py": digest(Path(v.__file__)) for k, v in (("killed", killed), ("roll_cell", cell), ("strip", strip))}
    require(sources == {
        "strip.py": "0ed79aebb2d04bc16e4107d6814f11cba863d9eeb92c4404ce6ec08e8e1d0d66",
        "killed.py": "e970fa191bfd790d53197ef08f151d8f885963a2d37857051517a1ca7b799b39",
        "roll_cell.py": "5222461bb533c786b6c86f3b922b2967c3c14d9c0ec82a00616490638241363c"
    }, "HCSN reissue sources")
    return dict(commit=COMMIT, files=sources)


def tasks():
    for spec in product(BODIES, ("fixed", "forward"), SEEDS):
        yield "_".join(map(str, spec)), spec


class Reissue(Controlled):
    def __init__(self, spec, scales):
        body, risk, seed = spec
        require(body in BODIES, "mode")
        super().__init__(("scaled", "table", body, risk, seed), scales)
        self.mixture = {"leak": 0., "half": .5}.get(body, 1.)
        self.queue = body != "noqueue"
        mode = "roll" if body in ("leak", "half") else body
        tab = cell.table(mode)
        self.q, self.rest = cell.equilibrium(tab, self.queue)
        slope = cell.evaluate(tab, np.array(.2), True)[1]
        self.slope = float(-.085*.65*(1.-2.*self.q)*slope)
        require(self.slope > 0. and np.diff(tab[:, 1]).max() < 0. and
                tab[:, 0].min() >= 0. and tab[:, 0].max() < .295, "monotone physical law")
        self.register_buffer("knots", torch.tensor(tab[:, :2], dtype=D), persistent=False)

    def blank(self, like):
        h = torch.zeros_like(like)
        return h, h, h+self.q, h+self.q

    def signal(self, m, b, u, v):
        x = .2-.085*m-.015*b
        f, moment = cell.evaluate(self.knots, x).unbind(-1)
        live = 1.-u-v
        next_b = .35*b+.65*(live*moment-self.rest).tanh()
        feature = (1.-self.mixture)*m+self.mixture*next_b/self.slope
        return feature, next_b, v, live*f if self.queue else u

    def frame(self, x, state):
        h, b, u, v = state
        gain, speed = self.contract.unbind(-1)
        m = torch.tanh(x+torch.tanh(gain)*h)
        if self.mixture:
            signal, b, u, v = self.signal(m, b, u, v)
        else:
            signal = m
        return h+torch.sigmoid(speed)*(signal-h), b, u, v

    def dynamics(self, z, carry):
        if self.body == "leak":
            return super().dynamics(z, carry)
        state = self.blank(z[:, 0]) if carry is None else carry
        for x in z.unbind(1):
            state = self.frame(x, state)
        return state[0], state

    @torch.no_grad()
    def calibrate(self, anchors, inputs, weights):
        self.start, self.scale = "flat", "raw"
        try:
            h = evaluate(self, inputs)[-1]
        finally:
            self.start, self.scale = "table", "scaled"
        m = np.einsum("i,ijk->jk", weights, h)
        s = np.sqrt(np.einsum("i,ijk->jk", weights, (h-m)**2))
        require(np.isfinite(s).all(), "readout")
        self.center.copy_(torch.tensor(m))
        self.width.copy_(torch.tensor(s.clip(.001, None)))
        self.offset.copy_(anchors-self.schedule[None])
        return dict(mean=m.mean(1).tolist(), sd=s.mean(1).tolist(), min=float(s.min()),
                    floored=int((s < .001).sum()), slope=self.slope)

    @torch.no_grad()
    def recover(self, path, initial=None):
        """Invert strictly monotone signals. The full unscaled readout is required."""
        require(path.ndim == 3 and path.shape[-1] == 16 and min(path.shape) > 0
                and torch.isfinite(path).all(), "path")
        gain, speed = self.contract.unbind(-1)
        h, b, u, v = self.blank(path[:, 0]) if initial is None else initial
        values = []
        for now in path.unbind(1):
            target = h+(now-h)/torch.sigmoid(speed)
            if self.mixture:
                lo, hi = -torch.ones_like(h), torch.ones_like(h)
                require((self.signal(lo, b, u, v)[0] < target).all()
                        and (self.signal(hi, b, u, v)[0] > target).all(), "conditional range")
                for _ in range(56):
                    mid = (lo+hi)*.5
                    left = self.signal(mid, b, u, v)[0] < target
                    lo, hi = torch.where(left, mid, lo), torch.where(left, hi, mid)
                m = (lo+hi)*.5
                _, b, u, v = self.signal(m, b, u, v)
            else:
                m = target
            require((m.abs() < 1.).all(), "saturated")
            values.append(torch.atanh(m)-torch.tanh(gain)*h)
            h = now
        return torch.stack(values, 1), (h, b, u, v)
