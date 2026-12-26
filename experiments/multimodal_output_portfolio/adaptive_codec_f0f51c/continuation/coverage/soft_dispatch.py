"""Two paid purchases. Conditional entropy, uniform coverage and exact reverse occupation."""

import itertools
import math

import torch

PRICE = 1 / 16384
STATES = tuple(range(4))
PATHS = ((), (1,), (2,), (1, 2), (2, 1))


def menu():
    options = []
    for path in PATHS:
        for parts in itertools.product(range(len(path) + 1), repeat=4):
            units = 2 * sum(path) + sum(x != 0 for x in parts)
            if units <= 8:
                options.append(
                    (units, path, tuple(PATHS.index(path[:i]) for i in parts))
                )
    return tuple(sorted(options))


MENU = menu()
COUNT = len(MENU)
IDS = {
    path: tuple(i for i, entry in enumerate(MENU) if entry[1] == path) for path in PATHS
}


def transform(x):
    return x - x * x


def check(q, p, temperature, floor, price):
    if (
        q.shape != (len(q), 4, COUNT)
        or p.shape != (len(q), 4)
        or not len(q)
        or q.device != p.device
        or p.dtype != q.dtype
        or q.dtype != torch.float64
        or not 0 <= floor <= 1
        or not 0 <= price <= PRICE
        or not 0 <= temperature <= 1
        or not torch.isfinite(q).all()
        or q.min() < -0.072
        or q.max() > 0.25
        or not torch.isfinite(p).all()
        or not p.min() > 0
        or (p.sum(1) - 1).abs().max() > 1e-12
    ):
        raise ValueError("invalid conditional cell")


class Trees:
    def __init__(self, device):
        self.columns = {
            path: torch.tensor(js, dtype=torch.long, device=device)
            for path, js in IDS.items()
        }
        self.cache = {}
        self.top = self.build((), STATES, device)

    def build(self, path, states, device):
        key = path, states
        if key in self.cache:
            return self.cache[key]
        ids = self.columns[path]
        massref = 1.0 if len(path) == 2 else 0.5
        logw = [math.log(massref / len(ids))] * len(ids)
        descendants = []
        for k in (1, 2):
            if k in path:
                continue
            new = (*path, k)
            descendants.append((self.build(new, states, device),))
            descendants.append(
                tuple(
                    self.build(
                        new,
                        tuple(z for z in states if int(bool(k & z)) == flag),
                        device,
                    )
                    for flag in (0, 1)
                )
            )
            logw.extend([math.log(0.25 / (2 - len(path)))] * 2)
        m = len(self.cache)
        self.cache[key] = m
        if not math.isclose(sum(math.exp(t) for t in logw), 1.0, abs_tol=1e-13):
            raise ArithmeticError("prior mass")
        if m == 0:
            self.rows = []
        self.rows.append(
            (
                path,
                states,
                descendants,
                torch.tensor(logw, dtype=torch.float64, device=device),
            )
        )
        return m

    def fold(self, q, p, temperature, floor, price=PRICE, manual=False):
        # Each node stores its conditional value multiplied by its reach mass.
        x = p[:, :, None] * transform(q)
        packed = {path: x.index_select(2, j) for path, j in self.columns.items()}
        values = []
        probs = []
        for path, states, children, logw in self.rows:
            stop = packed[path][:, states[0], :]
            mass = p[:, states[0]]
            for z in states[1:]:
                stop = stop + packed[path][:, z, :]
                mass = mass + p[:, z]
            columns = [stop]
            for ids in children:
                v = values[ids[0]]
                if len(ids) == 2:
                    v = v + values[ids[1]] - mass * price
                columns.append(v[:, None])
            scores = torch.cat(columns, 1) if len(columns) > 1 else stop
            if temperature > 0:
                scale = mass * temperature
                logits = scores / scale[:, None] + logw
                total = torch.logsumexp(logits, 1) * scale
                if manual:
                    probs.append(torch.softmax(logits, dim=1))
            else:
                total, index = scores.max(1)
                if manual:
                    probs.append(
                        torch.zeros_like(scores).scatter_(1, index[:, None], 1.0)
                    )
            values.append(total)
        h = (1.0 - floor) * values[self.top] + floor * x.mean(2).sum(1)
        if not manual:
            return transform(h)
        # Reach probabilities excluding p(z|b), including the root mixture.
        reach = [None] * len(values)
        reach[self.top] = torch.full_like(h, 1.0 - floor)
        choice = {
            path: torch.full_like(table, floor / COUNT)
            for path, table in packed.items()
        }
        for i in reversed(range(len(values))):
            path, states, children, _ = self.rows[i]
            joint = reach[i][:, None] * probs[i]
            n = len(IDS[path])
            for z in states:
                choice[path][:, z, :].add_(joint[:, :n])
            for k, group in enumerate(children):
                for child in group:
                    v = joint[:, n + k]
                    reach[child] = v if reach[child] is None else reach[child] + v
        prob = torch.empty_like(q)
        for path, ids in self.columns.items():
            prob.index_copy_(2, ids, choice[path])
        jac = (1.0 - 2 * h)[:, None, None] * p[:, :, None] * (1.0 - 2 * q) * prob
        return transform(h), jac, prob

    @torch.no_grad()
    def solve(self, q, p, temperature, floor, price=PRICE):
        check(q, p, temperature, floor, price)
        return self.fold(q, p, temperature, floor, price, True)
