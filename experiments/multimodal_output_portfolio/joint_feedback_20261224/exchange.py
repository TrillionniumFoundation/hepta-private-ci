"""Causal two-date capital exchanges in the full GRID output model."""
import math
import torch
from torch import nn
from debit import PRICES, UNIT
from filtered_data import PHYS, history, at_target, uniform
from filtered_market import mix
from joint_dates import D
from resource_opt import require
from syntax_data import tensors
from syntax_law import SPANS
from syntax_model import Net

ARMS = ("schedule", "exchange", "free")
RISKS = ("mean", "risk")
LOT = 16./UNIT
# Reorder columns into (a,b,c,d) for two disjoint pairs at each stage.
ORDER = ((0, 1, 2, 3), (0, 2, 1, 3), (0, 3, 1, 2))
INVERSE = tuple(tuple(o.index(i) for i in range(4)) for o in ORDER)


def distribute(logits, caps):
    """Normalize clipped exponentials. The fifth share always has room."""
    weight = logits.softmax(0)
    free = torch.ones_like(weight, dtype=torch.bool)
    maximum = torch.cat((caps, caps.new_tensor([16.])))
    # At most four distinct binding components. A bound met at equality may stay free.
    for _ in range(4):
        room = 15.-maximum[~free].sum()
        ratio = room/weight[free].sum()
        free = free & (ratio*weight <= maximum)
    amount = weight*(15.-maximum[~free].sum())/weight[free].sum()
    return torch.where(free, amount, maximum)[:4]


def lot(value):
    return torch.floor(value/LOT)*LOT


def exchange(now, later, signal, integer):
    """Each pair shifts capital between two dates. Both row and column sums are exact on lots."""
    for j, (indices, restore) in enumerate(zip(ORDER, INVERSE)):
        x = now[:, indices].reshape(-1, 2, 2)
        y = later[:, indices].reshape(-1, 2, 2)
        a = torch.minimum(x[:, :, 0], y[:, :, 1])
        b = torch.minimum(x[:, :, 1], y[:, :, 0])
        m = signal[:, 2*j:2*j+2].expm1()
        shift = a*b*m/(a*(m+1.)+b).clamp_min(1.e-30)
        if integer:
            shift = torch.trunc(shift/LOT)*LOT
        move = torch.stack((shift, -shift), 2)
        now = (x+move).reshape(-1, 4)[:, restore]
        later = (y-move).reshape(-1, 4)[:, restore]
    return now, later


class Program(Net):
    def __init__(self, body, seed, stats, design):
        super().__init__(body, "all", seed, stats)
        self.terminal = nn.Parameter(torch.zeros(5, dtype=D))
        self.calendar = nn.Parameter(torch.zeros((4, 4), dtype=D))
        self.feedback = nn.Linear(187, 6, bias=False, dtype=D)
        nn.init.zeros_(self.feedback.weight)
        self.register_buffer("prices", torch.tensor(PRICES, dtype=D))
        self.register_buffer("fees", torch.tensor([0., .25, .5, 1.], dtype=D))
        self.register_buffer("units", torch.tensor(design["scales"], dtype=D))

    def timetable(self, integer=False):
        q = distribute(self.terminal, self.prices)
        book = self.calendar.softmax(0)*q
        return lot(book) if integer else book

    def opening(self, x):
        light = x[:, 3, 27:91].to(D)
        energy = self.prior[64:80].expand(len(x), -1)
        motion = x[:, :4, 95:111].to(D).mean(1).repeat(1, 4)
        return torch.cat((light, energy, motion), 1)

    def orders(self, signals, arm, integer=False):
        count, cuts, width = signals.shape
        require(width == 6 and cuts in range(1, 5) and arm in ARMS, "policy")
        plan = self.timetable(integer and arm != "free")
        order = plan.unsqueeze(0).expand(count, -1, -1)
        if arm == "schedule":
            return order[:, :cuts]/self.prices
        rows = list(order.unbind(1))
        if arm == "exchange":
            for t in range(min(3, cuts)):
                rows[t], rows[t+1] = exchange(rows[t], rows[t+1], signals[:, t], integer)
        else:
            cash = plan.new_full((count, 1), 15.)
            room = self.prices.unsqueeze(0)
            keep = 15.-plan.sum(1, keepdim=True).cumsum(0)
            intercept = torch.cat((plan, keep), -1).clamp_min(1.e-30).log()
            for t in range(cuts):
                raw = (intercept[t]+signals[:, t, :5]).softmax(-1)
                paid = torch.minimum(room, cash*raw[:, :4])
                if integer:
                    paid = lot(paid)
                rows[t] = paid
                cash, room = cash-paid.sum(1, keepdim=True), room-paid
        return torch.stack(rows[:cuts], 1)/self.prices

    def forward(self, x, arm, integer=False):
        # x is the only input. Deviation and order paths use no target or future observation.
        z, physical = super().forward(x)
        start = self.opening(x)
        advances = (physical-start[:, None])/self.amp
        features = torch.cat((z, advances), 2).tanh()
        signals = 2.*self.feedback(features).tanh()
        return self.orders(signals, arm, integer), z, physical, start


def bounded(y, p):
    result = 0.
    for w, eta in ((1.-p, .4), (p, 2.)):
        speed = 4.*eta/1.2
        z = speed*(.6-y)
        smooth = (torch.logaddexp(z, torch.zeros_like(z))-math.log(2.))/speed
        result = result+w*math.exp(-eta*.6)*(1./eta+.4*(.6-y)+1.2*smooth)
    return result


def delivery(batch, z, physical, start, actions):
    allowed, target, base = batch["colors"], batch["target"], batch["base"]
    color = z[:, None, :, :4].masked_fill(~allowed[:, :, None], -torch.inf)
    mass = (color.softmax(-1)*target[:, None, None, :4]).sum(-1)
    for a, b in SPANS[1:]:
        mass = mass*(z[..., a:b].softmax(-1)*target[:, None, a:b]).sum(-1)[:, None]
    offset = ((mass-base[:, :, None])*actions[:, None, :, 0]).tril().sum(2)
    prob = base+offset*(63./64.)
    issued = []
    for j, (a, b) in enumerate(PHYS, 1):
        origin = start[:, None, a:b]
        issued.append(origin+((physical[..., a:b]-origin)*actions[..., j:j+1]).cumsum(1))
    return prob, torch.cat(issued, 2)


def value(model, batch, arm, risk, integer=False):
    order, z, physical, start = model(batch["x"], arm, integer)
    prob, draft = delivery(batch, z, physical, start, order)
    difference = (draft-batch["y"][:, None]).square()
    loss = torch.stack([-prob.log(), *(difference[..., a:b].mean(-1) for a, b in PHYS)], -1)/model.units
    cost = ((order @ model.prices).cumsum(1)/16.+model.fees)/256.
    y = 1.-loss.sum(2)/8.-loss.amax(2)/2.-cost
    obj = bounded(y, batch["risk"]) if risk == "risk" else -y
    return obj, y, loss, order


def prepare(d, design):
    a = tensors(d)
    a["risk"] = torch.from_numpy(mix(history(d["x"], design["cuts"])))
    a["base"] = torch.from_numpy(at_target(uniform(d["colors"]), d["target"][:, None]))
    return a
