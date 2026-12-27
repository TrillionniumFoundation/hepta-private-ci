"""A continuous position and residual head plus an exact finite joint text law."""
import numpy as np
import torch
from torch import nn
from bilateral import Bilateral
from joint_dates import D
from resource_opt import require
from roll_bank import Reissue, cell
from syntax_data import PHYS, BODIES, mask, vision
from syntax_law import nll

DIM = 32
WIDTH = 96
TIMES = (4, 5, 6, 8)


class Net(nn.Module):
    signal_pair = Bilateral.signal_pair

    def __init__(self, body, kind, seed, stats):
        super().__init__()
        require(body in BODIES, "encoder")
        torch.manual_seed(seed)
        self.body, self.kind = body, kind
        self.centered, self.mixture = body == "centered", 0.
        tab = cell.table("roll")
        self.q, self.rest = cell.equilibrium(tab)
        self.register_buffer("knots", torch.tensor(tab[:, :2], dtype=D))
        self.register_buffer("visible", torch.tensor(mask(kind)))
        self.register_buffer("time", torch.eye(4, dtype=D))
        for k in ("center", "std", "prior"):
            self.register_buffer(k, torch.tensor(stats[k], dtype=D))
        self.has_vision = vision(kind)
        scale = stats["scales"]["visible" if self.has_vision else "absent"]
        self.register_buffer("scale", torch.tensor(scale, dtype=D))
        self.register_buffer("amp", torch.tensor(np.repeat(np.sqrt(scale), [64, 16, 64]), dtype=D))
        self.encoder = nn.Linear(179, DIM, dtype=D)
        if body == "gru":
            self.gru = nn.GRU(DIM, DIM, batch_first=True, dtype=D)
        else:
            self.mix = nn.Linear(DIM, DIM, bias=False, dtype=D)
            self.contract = nn.Parameter(torch.zeros(DIM, 2, dtype=D))
        self.readout = nn.Linear(DIM+4, WIDTH, dtype=D)
        self.words = nn.Linear(WIDTH, 43, dtype=D)
        self.content = nn.Linear(WIDTH, 144, dtype=D)
        with torch.no_grad():
            self.words.weight.mul_(.1)
            self.words.bias.zero_()
            self.content.weight.mul_(.1)
            self.content.bias.zero_()

    def forward(self, x):
        last = x.shape[1]
        require(last in TIMES, "cut")
        dates = [j for j in TIMES if j <= last]
        x = x.to(D)
        feature = torch.where(self.visible, ((x-self.center)/self.std).clamp(-8., 8.), 0.)
        drive = self.encoder(feature)
        if self.body == "gru":
            sequence, _ = self.gru(drive)
            h = sequence[:, [k-1 for k in dates]]
        else:
            unit = Bilateral if self.centered else Reissue
            state = unit.blank(self, drive[:, 0])
            carry = []
            for t, value in enumerate(drive.unbind(1), 1):
                state = unit.frame(self, value+self.mix(state[0]), state)
                if t in dates:
                    carry.append(state[0])
            h = torch.stack(carry, 1)
        stamp = self.time[None, :len(dates)].expand(len(x), -1, -1)
        value = self.readout(torch.cat((h, stamp), 2)).tanh()
        base = self.prior.expand(len(x), len(dates), -1).clone()
        if self.has_vision:
            for i, t in enumerate(dates):
                base[:, i, :64] = x[:, t-1, 27:91]
                base[:, i, 80:] = x[:, :t, 95:111].mean(1).repeat(1, 4)
        z = self.words(value)
        physical = (base+self.amp*self.content(value)).clamp(0., 1.)
        return z, physical


def objective(net, batch):
    logits, physical = net(batch["x"])
    joint = nll(logits, batch["colors"], batch["target"])
    delta = (physical-batch["y"][:, None])**2
    mse = torch.stack([delta[..., a:b].mean(2) for a, b in PHYS], -1)
    risk = mse/net.scale
    return (joint+risk.mean(2)).mean(), joint.mean(), risk.mean((0, 1))
