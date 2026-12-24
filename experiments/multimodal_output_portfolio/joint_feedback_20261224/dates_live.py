"""Incremental numerical inference. One source call at each paid and authorized prefix."""
import json
from pathlib import Path
import numpy as np
from scipy.linalg import solve

from av_data import CUTS, axis, digest, load, simplex, standardize, weights
from dates_data import SIG, SUBSETS, TIMES
from dates_native import CHARGE
from debit import reserve, UNIT
from novel_train import prefix
from resource_opt import require


class Encoder:
    """Training-only calibration, callable on one chunk of any width."""
    def __init__(self, x, w):
        raw = x.reshape(-1, 111)
        mass = np.repeat(w/8., 8)
        self.apply = standardize(raw, mass)
        a = self.apply(raw)
        self.center = mass @ a
        self.v = axis(a, mass, 16)
        self.scale = np.sqrt(mass @ ((a-self.center) @ self.v)**2)

    def __call__(self, x):
        n, k, _ = x.shape
        z = self.apply(x.reshape(-1, 111))
        return np.tanh(((z-self.center) @ self.v)/self.scale).reshape(n, k, 16)


class Content:
    def __init__(self, x, w, y):
        self.project = standardize(x, w)
        a = self.project(x)
        self.mu = w @ a
        self.base = w @ y
        a = a-self.mu
        cross = a.T*(len(x)*w)
        self.coef = solve(cross @ a+np.eye(a.shape[1]), cross @ (y-self.base), assume_a="pos")

    def __call__(self, raw):
        z = self.project(raw.reshape(len(raw), -1))
        y = self.base + (z-self.mu) @ self.coef
        return np.column_stack([simplex(y[:, :27]), y[:, 27:].clip(0., 1.)])


def signal(current, last, scale):
    e = (current-last)**2
    return sum(e[:, a:b].sum(1)/scale[i]/(b-a if i else 2.)
               for i, (a, b) in enumerate(zip(CUTS, CUTS[1:])))


def output(accum, delta, amounts):
    for m, (a, b) in enumerate(zip(CUTS, CUTS[1:])):
        accum[:, a:b] += delta[:, a:b]*amounts[:, m:m+1]


class Engine:
    """Frozen forward-downside feedback tables. No targets, file names or actor IDs at run time."""
    def __init__(self, root, debit):
        import torch
        from hepta_flow import BoundaryFlow
        torch.set_num_threads(1)
        frozen = json.loads(Path("dates-freeze.json").read_bytes())
        data = json.loads(Path("dates-data.json").read_bytes())
        require(frozen["inputs"] == digest("dates-data.json") and
                all(digest(k) == v for k, v in frozen["source"].items()), "frozen sources")
        require(data["panel"] == digest("av-training.json"), "training panel")
        self.scale = np.array(json.loads(Path("av-training.json").read_bytes())["scale"])
        actors, train, y = load(root, 0)
        mass = weights(actors)
        self.support = np.unique(prefix(train))
        self.base = mass @ y
        self.encoder = Encoder(train, mass)
        self.expert = [Content(train[:, :k].reshape(len(train), -1), mass, y) for k in TIMES]
        self.flow = BoundaryFlow(dtype=torch.float64, whiten=False)
        self.rules, self.units = [], {}
        self.debit = debit
        for label in SUBSETS:
            file = root/"dates"/(label+".json")
            require(digest(file) == data["sets"][label]["rule"], "rule")
            self.rules.append(json.loads(file.read_bytes()))
        for kind in SIG:
            plans = []
            for label in SUBSETS:
                name = f"{label}_forward_{kind}_feedback"
                file = root/"dates"/(name+".npy")
                require(frozen["policies"][name]["table"] == digest(file), "actions")
                x = np.load(file, allow_pickle=False).reshape(-1, 4)
                require(x.shape == (30, 4) and (x >= 0.).all() and (x <= 1.).all(), "amount")
                plans.append(np.floor(x*UNIT).astype(np.int64))
            self.units[kind] = np.stack(plans)

    def run(self, kind, receive, stop):
        """receive(start, end) is invoked only for the next visible chunk."""
        import torch
        require(kind in SIG, "policy")
        state, last, chunks, observed = None, 0, [], []
        prior, balance, record = [], [], []
        remaining = UNIT
        for t, k in enumerate(TIMES):
            remaining -= CHARGE[t]
            require(remaining >= 0, "observation fund")
            z = np.array(receive(last, k), copy=True)
            require(z.ndim == 3 and z.shape[1:] == (k-last, 111) and
                    len(z) > 0 and np.isfinite(z).all(), "input chunk")
            if t == 0:
                n = len(z)
                group = (~np.isin(prefix(z), self.support)).astype(int)
                previous = np.broadcast_to(self.base, (n, 171))
                current = previous.copy()
                prior = [(0, 0, 0, 0)]*n
                balance = [15*UNIT]*n
                history = np.zeros(n, int)
            require(len(z) == n, "batch order")
            chunks.append(z)
            proposal = self.expert[t](np.concatenate(chunks, 1))
            if kind != "dist":
                raw = self.encoder(z)
                if kind != "raw":
                    with torch.inference_mode():
                        trace = self.flow(torch.tensor(raw), state=state)
                        state = trace.state
                        raw = trace.boundary.numpy()
                observed.append(raw)
            if kind == "dist" or (kind == "mixed" and t in (0, 2)):
                value = signal(proposal, previous, self.scale)
            else:
                key = "raw" if kind == "raw" else "hx"
                axes = np.stack([r["axes"][key][t] for r in self.rules])
                path = np.concatenate(observed, 1).reshape(n, -1)
                value = np.einsum("ij,ij->i", axes[group], path)
            cut = np.stack([r["cuts"][kind][t] for r in self.rules])[group, history]
            history = 2*history+(value > cut)
            a = self.units[kind][group, 2**(t+1)-2+history]
            updated = [reserve(self.debit, p, u, cash)
                       for p, u, cash in zip(prior, a.tolist(), balance, strict=True)]
            require(None not in updated, "reservation")
            prior, balance = zip(*updated)
            output(current, proposal-self.base, a/UNIT)
            record.append(np.column_stack((a, np.asarray(balance)+remaining)))
            previous, last = proposal, k
            if stop(t):
                return current, np.stack(record, 1).astype("<u4")
        raise ValueError("terminal receipt missing")
