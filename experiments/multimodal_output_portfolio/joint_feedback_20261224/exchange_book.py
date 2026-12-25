"""Prefix-only issue with two HIA calls per exchange and four per payment."""
import numpy as np
import torch
from dates_native import CHARGE
from debit import UNIT, PRICES, reserve
from exchange import LOT, ORDER
from filtered_data import PHYS, DATES, opening
from native_circulate import apply
from resource_opt import require
from syntax_law import grammar, factors
from syntax_model import Net


class Book:
    def __init__(self, model, arm, count, debit, circulate):
        self.model, self.arm = model, arm
        self.debit, self.circulate = debit, circulate
        self.calls = self.moves = self.nonzero = 0
        self.seen = None
        self.left = UNIT
        self.held = np.zeros((count, 4), np.int64)
        self.cash = np.full(count, 15*UNIT, np.int64)
        self.receipts = np.full((count, 4, 5), -1, np.int64)
        self.q = np.full((count, 4, 43), np.nan)
        self.tick = 0
        self.count = count
        plan = model.timetable().detach().numpy()
        self.plan = np.floor(plan/LOT).astype(np.int64)
        self.orders = np.broadcast_to(self.plan, (count, 4, 4)).copy()
        self.proportions = np.column_stack((plan, 15.-plan.sum(1).cumsum())).clip(1.e-30)

    def pay(self, *args):
        self.calls += 1
        return self.debit(*args)

    def move(self, *args):
        self.moves += 1
        return self.circulate(*args)

    def redistribute(self, t, signal):
        x, y = self.orders[:, t], self.orders[:, t+1]
        for j, indices in enumerate(ORDER):
            for pair in range(2):
                i, k = indices[2*pair:2*pair+2]
                table = np.column_stack((x[:, i], x[:, k], y[:, i], y[:, k]))
                a = np.minimum(x[:, i], y[:, k])
                b = np.minimum(x[:, k], y[:, i])
                m = np.expm1(signal[:, 2*j+pair])
                amount = np.trunc(a*b*m/np.maximum(a*(m+1.)+b, 1.e-30)).astype(np.int64)
                self.nonzero += np.count_nonzero(amount)
                fresh = [apply(self.move, *orders, d) for orders, d in zip(table.tolist(), amount.tolist(), strict=True)]
                require(None not in fresh, "joint exchange")
                x[:, i], x[:, k], y[:, i], y[:, k] = np.asarray(fresh).T
        require((self.orders.sum(1) == self.plan.sum(0)).all() and
                (self.orders.sum(2) == self.plan.sum(1)).all(), "preserved capital")

    def decide(self, t, signal):
        if self.arm == "exchange" and t < 3:
            self.redistribute(t, signal)
        elif self.arm == "free":
            weight = self.proportions[t]*np.exp(signal[:, :5])
            frac = weight[:, :4]/weight.sum(1, keepdims=True)
            room = (UNIT-self.held)*PRICES
            self.orders[:, t] = np.floor(np.minimum(room, self.cash[:, None]*frac)/16.).astype(np.int64)
        return self.orders[:, t]*(16//np.asarray(PRICES))

    @torch.inference_mode()
    def issue(self, observations):
        """Return a detached delivery snapshot before any subsequent prefix is exposed."""
        t, n = self.tick, self.count
        width = DATES[t]-(0 if t == 0 else DATES[t-1])
        require(observations.shape == (n, width, 179), "only new ticks")
        self.seen = observations.copy() if not t else np.concatenate((self.seen, observations), 1)
        if not t:
            self.origin = opening(self.seen, self.model.prior.numpy())
            self.draft = self.origin.copy()
        x = torch.from_numpy(self.seen)
        first, mask = grammar().visible(x[..., :27].argmax(2).numpy())
        logits, offers = Net.forward(self.model, x)
        z, v = logits[:, -1], offers[:, -1]
        self.q[:, t] = factors(z.numpy(), mask)
        diff = (v-torch.from_numpy(self.origin))/self.model.amp
        signal = 2.*self.model.feedback(torch.cat((z, diff), 1).tanh()).tanh()
        amount = self.decide(t, signal.numpy())
        bills = [reserve(self.pay, h, a, r) for h, a, r in zip(
                 self.held.tolist(), amount.tolist(), self.cash.tolist(), strict=True)]
        require(None not in bills, "debit")
        self.held, self.cash = (np.asarray(z) for z in zip(*bills))
        self.left -= CHARGE[t]
        self.receipts[:, t] = np.column_stack((amount, self.cash+self.left))
        for j, (a, b) in enumerate(PHYS, 1):
            self.draft[:, a:b] += (amount[:, j:j+1]/UNIT)*(v.numpy()[:, a:b]-self.origin[:, a:b])
        self.tick += 1
        return dict(first=first, color=mask, last=np.full(n, t), q=self.q.copy(),
                    ledger=self.receipts.copy(), draft=self.draft.copy())


def stream(book, get, count=4):
    require(count in range(1, 5), "number of deliveries")
    start = 0
    for stop in DATES[:count]:
        yield book.issue(get(start, stop))
        start = stop
