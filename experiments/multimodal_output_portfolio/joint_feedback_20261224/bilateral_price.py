"""Exact empirical viewer-atom adjoints through the chosen stopping rule and full-clock evaluation."""
import numpy as np
import torch
from audience_network import forecast
from audience_utility import SPANS
from av_opt import ETA
from clock_game import Calendar
from dates_opt import FEES
from exit_tree import CONSTANT, POLICY
from joint_dates import D
from nested_game import BLOCK, coefficients
from resource_opt import C, require


class Objective:
    def __init__(self, law, history, ids, target, scale, adaptive):
        self.law = law
        self.population = torch.tensor(law.parent, dtype=torch.long)
        self.choice = torch.tensor(np.array(np.unravel_index(law.index % 216, (6, 6, 6))), dtype=torch.long)
        self.y = torch.tensor(target, dtype=D)
        self.scale = torch.tensor(scale, dtype=D)
        self.fees = torch.tensor(FEES, dtype=D)
        self.cost = torch.tensor(C, dtype=D)
        self.omega = law.w[law.parent]*law.means
        self.tree = Calendar(law, history, [np.ones((len(law.index), 4))], ids, True, adaptive=adaptive)
        self.base = self.tree.moments(law.means).reshape(5, 30)
        self.rate = [r[h] for r, h in zip(coefficients(adaptive), self.tree.path.T, strict=True)]
        self.location = [slot.start+h for slot, h in zip(BLOCK, self.tree.path.T, strict=True)]

    def scores(self, out, amount):
        error = (out-self.y[:, None]).square()
        text = error[:, :, :216].sum(2)/16.
        parts = [text[self.population]]
        for j, (l, r) in enumerate(SPANS[1:]):
            prob = out[:, :, r-6:r]
            physical = error[:, :, l:r-6].mean(2)/self.scale[j]
            half = .5*(1.+prob.square().sum(2))
            draw = prob[self.population, :, self.choice[j]]
            parts.append(.5*((physical+half)[self.population]-draw))
        loss = torch.stack(parts, -1)
        expense = (self.fees+(amount @ self.cost).cumsum(1)/16.)/256.
        return 1.-loss.sum(-1)/8.-loss.amax(-1)/2.-expense[self.population]

    def price(self, rewards, joint, rule=None):
        # Exposure of an action submitted at s and scored at t, s <= t, under the same response.
        y = self.base.copy()
        record = []
        for t, (r, node) in enumerate(zip(self.rate, self.location, strict=True)):
            values = self.omega[:, None]*np.exp(-r[:, None]*rewards[:, :t+1])
            for s in range(t+1):
                y[s+1, BLOCK[t]] = np.bincount(node, values[:, s], minlength=30)[BLOCK[t]]
            record.append(values)
        v, g = self.tree.policy(y.ravel())
        k = int(v.argmin()) if rule is None else int(rule)
        final = int(CONSTANT[-1])
        prob = .5 if joint else 0.
        moment = (1.-prob)*v[final]+prob*v[k]
        gradient = ((1.-prob)*g[final]+prob*g[k]).reshape(5, 30)
        marginal = np.zeros_like(rewards)
        for t, (r, node) in enumerate(zip(self.rate, self.location, strict=True)):
            exposure = (r/(ETA*moment))[:, None]
            marginal[:, :t+1] += gradient[1:t+2, node].T*record[t]*exposure
        require(marginal.min() >= 0. and abs(marginal.sum()-1.) < 1.e-9, "cash translation")
        return dict(ce=float(-np.log(moment)/ETA), best=float(-np.log(v[k])/ETA),
                    full=float(-np.log(v[final])/ETA), choice=k, unique=int((v == v[k]).sum()),
                    by_time=marginal.sum(0).tolist()), marginal

    def adjoint(self, output, amount, joint):
        x = torch.tensor(output, dtype=D, requires_grad=True)
        a = torch.tensor(amount, dtype=D, requires_grad=True)
        reward = self.scores(x, a)
        row, w = self.price(reward.detach().numpy(), joint)
        dx, da = torch.autograd.grad(reward, (x, a), grad_outputs=-torch.from_numpy(w))
        return row, (dx, da)


def replay(net, data, adjoint, ref, batch=96):
    """Only the empirical output derivative is held fixed when differentiating the generating process."""
    largest = 0.
    for first in range(0, len(data[0]), batch):
        idx = slice(first, first+batch)
        out, amount, *_ = forecast(net, *(x[idx] for x in data[:3]))
        for a, b in zip((out, amount), ref, strict=True):
            largest = max(largest, float(abs(a.detach().numpy()-b[idx]).max()))
        torch.autograd.backward((out, amount), (adjoint[0][idx], adjoint[1][idx]))
    require(largest < 1.e-10, "full batch reproducibility")
    return largest
