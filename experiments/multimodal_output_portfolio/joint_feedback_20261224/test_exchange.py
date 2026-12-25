"""Check prefix invariance, a constrained dynamic gradient and both cash margins."""
from itertools import product
import numpy as np
import torch
from bounded_risk import curve
from debit import UNIT
from exchange import ARMS, RISKS, D, LOT, Program, distribute, exchange, value, prepare
from filtered_data import DATES, opening
from filtered_market import Market
from resource_opt import require
from syntax_data import BODIES, prepare as statistics
from syntax_law import factors
from test_filtered import fixture


def check_capital():
    torch.manual_seed(239)
    cap = torch.tensor([4., 8., 8., 16.], dtype=D)
    for _ in range(100):
        z = torch.randn(5, dtype=D)*5.
        b = distribute(z, cap)
        left = 15.-b.sum()
        require((b >= 0.).all() and (b <= cap+1.e-12).all() and left >= -1.e-12, "water level")
        p = z.softmax(0)
        lam = max([float(b[i]/p[i]) for i in range(4) if b[i] < cap[i]]+[0.])
        require(abs(torch.minimum(p[:4]*lam, cap)-b).max() < 1.e-10, "proportional")
    x, y = [torch.randint(0, 8, (4096, 4)).to(D)*LOT for _ in range(2)]
    v = torch.randn(4096, 6, dtype=D).tanh()*2.
    now, nxt = exchange(x, y, v, True)
    require(torch.equal(now+nxt, x+y) and torch.equal(now.sum(1), x.sum(1)) and
            torch.equal(nxt.sum(1), y.sum(1)) and min(now.min(), nxt.min()) >= 0., "zero-slack")
    require(torch.equal(now/LOT, torch.round(now/LOT)) and (now-x).abs().max() > LOT, "actual movement")


def check_model():
    data, _, _, design, _ = fixture()
    batch, stats = prepare(data, design), statistics(data)
    x = batch["x"]
    worst = gradient = magnitude = 0.
    for body in BODIES:
        model = Program(body, 184, stats, design)
        with torch.no_grad():
            ref = model(x, "schedule")[0]
            for arm in ARMS:
                require(abs(ref-model(x, arm)[0]).max() < 1.e-12, "zero-deviation policy")
            model.calendar.normal_(0., .7)
            model.terminal.normal_(0., 1.)
            model.feedback.weight.normal_(0., .15)
            base = model(x, "schedule", True)[0]
        for arm, risk in product(ARMS, RISKS):
            with torch.no_grad():
                q, z, physical, start = model(x, arm, True)
                require(abs(start.numpy()-opening(data["x"], stats["prior"])).max() < 1.e-12, "inventory")
                for j, end in enumerate(DATES, 1):
                    trade, logits, offer, _ = model(x[:, :end], arm, True)
                    require(torch.equal(q[:, :j], trade) and abs(z[:, :j]-logits).max() < 1.e-12 and
                            abs(physical[:, :j]-offer).max() < 1.e-12, "prefix")
                require(q.min() >= 0. and q.sum(1).max() <= 1. and (q.sum(1) @ model.prices).max() <= 15.
                        and torch.equal(q*UNIT, torch.floor(q*UNIT)), "feasibility")
                if arm == "exchange":
                    require(torch.equal(base.sum(1), q.sum(1)) and
                            torch.equal(base @ model.prices, q @ model.prices) and
                            not torch.equal(base, q), "same two margins")
                p = factors(z.numpy(), data["colors"])
                market = Market(data, p[:, None], physical.numpy()[:, None], design, stats["prior"])
                truth, _, y, _ = market.losses(q.numpy())
                gold = -y[:, 0] if risk == "mean" else curve(y[:, 0], market.p, 4)[0]
                loss, reward, errors, _ = value(model, batch, arm, risk, True)
                worst = max(worst, abs(gold-loss.numpy()).max(), abs(y[:, 0]-reward.numpy()).max(),
                            abs(truth[:, 0]-errors.numpy()).max())
            params = list(model.parameters())
            direction = [torch.randn_like(v)*.02 for v in params]
            model.zero_grad(set_to_none=True)
            value(model, batch, arm, risk)[0].mean().backward()
            exact = sum(float((p.grad*d).sum()) for p, d in zip(params, direction) if p.grad is not None)
            h = 1.e-6
            def shift(step):
                with torch.no_grad():
                    for p, d in zip(params, direction):
                        p.add_(step*d)
                    return value(model, batch, arm, risk)[0].mean().item()
            high, low = shift(h), shift(-2.*h)
            shift(h)
            gradient = max(gradient, abs(exact-(high-low)/(2.*h)))
            magnitude = max(magnitude, abs(exact))
    print("max error, joint derivative gap, largest derivative", worst, gradient, magnitude)
    require(worst < 1.e-10 and gradient < 1.e-6 and magnitude > 1.e-5, "joint test")


if __name__ == "__main__":
    torch.set_num_threads(1)
    check_capital()
    check_model()
