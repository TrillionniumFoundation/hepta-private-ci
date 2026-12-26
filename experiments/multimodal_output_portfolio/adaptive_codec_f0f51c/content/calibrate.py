"""Causal fitted continuation decisions, evaluated on paired realized packages."""

import argparse
import json
import math
from dataclasses import dataclass
from pathlib import Path

import numpy as np

ARMS = ("supervised", "direct", "qvi")
SEEDS = (17, 71, 131)
FAMILY = ("never", "original", "binary", "commit", "feedback")
PENALTIES = (4.0, 1.0, 0.25, 0.0625)
FLOORS = (0.012, 0.006, 0.002, 0.0)
FEES = np.array([0.0] + [(2 * g + (k != 0)) / 128 for g in (1, 2) for k in range(5)])
ROUNDING = 64 * np.finfo(float).eps
ACTORS = {
    "train": range(1, 13),
    "validation": range(13, 17),
    "diagnostic": range(17, 25),
}


@dataclass(frozen=True)
class Bank:
    history: np.ndarray
    moment: np.ndarray
    group: np.ndarray
    route: np.ndarray
    digest: str


def read(root, stage, key, ref):
    with np.load(root / (stage + "-" + key + ".npz"), allow_pickle=False) as t:
        p = Bank(t["z"], t["moment"], t["group"], t["route"], str(t["digest"]))
    n = 120 * len(ACTORS[stage])
    if (
        p.history.shape != (n, 3, 26)
        or p.moment.shape != (n, 11)
        or p.group.shape != (n,)
        or p.route.shape != (n,)
        or not np.isin(p.route, np.arange(11)).all()
        or not np.isfinite(p.history).all()
        or not np.isfinite(p.moment).all()
        or p.moment.min() < np.exp(-4) - 1e-12
        or p.moment.max() > np.exp(4 * FEES.max()) + 1e-12
        or not np.array_equal(p.group, np.tile(np.repeat(ACTORS[stage], 60), 2))
        or p.digest != ref["fits"][key]["weight"]
    ):
        raise ValueError("invalid frozen bank")
    if stage != "train":
        ce = value(pick(p.moment, p.route))
        if abs(ce - ref[stage][key]["chosen"]["ce"]) > 1e-13:
            raise ValueError("unexpected policy")
    return p


def value(moment):
    return -math.log(float(np.mean(moment))) / 4


def pick(table, index):
    return table[np.arange(len(table)), index]


@dataclass(frozen=True)
class Model:
    center: np.ndarray
    sd: np.ndarray
    weights: np.ndarray
    bias: np.ndarray

    def __call__(self, x):
        return (
            np.clip((x - self.center) / self.sd, -5.0, 5.0) @ self.weights + self.bias
        )


def fit(x, y, penalty):
    center = x.mean(0)
    sd = np.maximum(x.std(0), 1e-7)
    z = np.clip((x - center) / sd, -5.0, 5.0)
    mean = z.mean(0)
    z = z - mean
    gram = z.T @ z / len(x)
    weights = np.linalg.solve(
        gram + penalty * np.eye(z.shape[1]), z.T @ (y - y.mean(0)) / len(x)
    )
    return Model(center, sd, weights, y.mean(0) - mean @ weights)


def admitted(z, g):
    if type(g) is not int or g not in (1, 2):
        raise ValueError("grant")
    return np.concatenate((z[:, 0], z[:, g]), 1)


@dataclass(frozen=True)
class Strategy:
    root: Model
    children: tuple

    def proposal(self, x, kind):
        # Only initial information is admitted here. No grant means no child call.
        v = self.root(x)
        if kind == "binary":
            return np.full(len(x), 10, dtype=int), v[:, 9]
        if kind == "commit":
            j = np.argmax(v[:, :10], 1)
            return j + 1, pick(v, j)
        if kind == "feedback":
            j = np.argmax(v[:, 10:], 1)
            return j + 1, pick(v[:, 10:], j)
        raise ValueError("unknown kind")

    def execute(self, z, kind, floor, tolerance=0.0):
        j, expected = self.proposal(z[:, 0], kind)
        moves = np.where(expected > floor + tolerance, j, 0)
        if kind != "feedback":
            return moves
        routes = np.zeros(len(z), dtype=int)
        for g in (1, 2):
            selected = moves == g
            if selected.any():
                # Transform only the requested rows and the purchased column.
                features = np.concatenate([z[selected, 0], z[selected, g]], axis=1)
                k = self.children[g - 1](features).argmax(1)
                routes[selected] = 1 + 5 * (g - 1) + k
        return routes


def train(data, penalty):
    d = data.moment[:, [0]] - data.moment
    fold = (data.group - 1) // 2
    realized = np.full((len(d), 2), np.nan)
    tails = []
    for g in (1, 2):
        start = 1 + 5 * (g - 1)
        payoff = d[:, start : start + 5]
        x = admitted(data.history, g)
        for j in range(6):
            hold = fold == j
            if not np.any(hold) or len(
                np.intersect1d(data.group[hold], data.group[~hold])
            ):
                raise ValueError("invalid cross fit")
            worker = fit(x[~hold], payoff[~hold], penalty)
            select = worker(x[hold]).argmax(1)
            realized[hold, g - 1] = pick(payoff[hold], select)
        tails.append(fit(x, payoff, penalty))
    if not np.isfinite(realized).all():
        raise ValueError("incomplete fit")
    root = fit(data.history[:, 0], np.hstack([d[:, 1:], realized]), penalty)
    return Strategy(root, tuple(tails))


def menu(kind):
    yield None
    if kind in ("original", "never"):
        return
    for fee in FLOORS:
        for scale in PENALTIES:
            yield (fee, scale)


def routes(data, models, kind, choice, tolerance):
    if kind == "original":
        return data.route
    if choice is None:
        return np.zeros(len(data.route), dtype=int)
    floor, scale = choice
    return models[scale].execute(data.history, kind, floor, tolerance)


def aggregate(rows):
    mom = np.concatenate([pick(x.moment, r) for x, r in rows])
    groups = np.concatenate([x.group for x, r in rows])
    base = np.concatenate([x.moment[:, 0] for x, r in rows])
    route = np.concatenate([r for x, r in rows])
    fees = FEES[route]
    gross = mom * np.exp(-4 * fees)
    paid = route != 0
    wins = ties = loss = 0
    gain = []
    for actor in np.unique(groups):
        at = groups == actor
        a = value(mom[at]) - value(base[at])
        gain.append(a)
        wins += int(a > 0)
        ties += int(a == 0)
        loss += int(a < 0)
    selected = base - mom
    check = math.expm1(4 * (value(mom) - value(base))) * mom.mean()
    if abs(check - selected.mean()) > 1e-14:
        raise ValueError("moment identity")
    same = paid.any() and len(np.unique(fees[paid])) == 1
    price = math.log(base[paid].mean() / gross[paid].mean()) / 4 if same else None
    if (
        same
        and abs(float(fees[paid][0]) - price) > 1e-12
        and (price > fees[paid][0]) != (selected.mean() > 0)
    ):
        raise ValueError("threshold")
    return {
        "ce": value(mom),
        "improvement": value(mom) - value(base),
        "moment_reduction": float(selected.mean()),
        "no_charge_ce": value(gross),
        "fee_mean": float(fees.mean()),
        "constant_price_limit": price,
        "purchase_counts": np.bincount(route, minlength=11).tolist(),
        "paid_better_equal_worse": [
            int((selected[paid] > 0).sum()),
            int((selected[paid] == 0).sum()),
            int((selected[paid] < 0).sum()),
        ],
        "actor_win_tie_loss": [wins, ties, loss],
        "actor_gain_range": [min(gain), max(gain)],
    }


def group(records, models, arm, kind, choice, tolerance):
    return [
        (records[k], routes(records[k], models[k], kind, choice, tolerance))
        for k in [f"{arm}-{n}" for n in SEEDS]
    ]


def fit_select(bank, ref, tolerance=0.0):
    keys = [f"{a}-{s}" for a in ARMS for s in SEEDS]
    training = {k: read(bank, "train", k, ref) for k in keys}
    models = {k: {p: train(training[k], p) for p in PENALTIES} for k in keys}
    validation = {k: read(bank, "validation", k, ref) for k in keys}
    selections = {}
    scores = {}
    for arm in ARMS:
        for kind in FAMILY:
            key = arm + "_" + kind
            candidates = []
            for choice in menu(kind):
                s = aggregate(group(validation, models, arm, kind, choice, tolerance))
                candidates.append((choice, s["ce"]))
            winner = max(candidates, key=lambda x: x[1])
            scores[key] = candidates
            selections[key] = winner[0]
    simplicity = [a + "_" + k for k in FAMILY for a in ARMS]
    best = max(simplicity, key=lambda key: max(c[1] for c in scores[key]))
    return (
        models,
        selections,
        {"winner": best, "selected": selections, "validation_menu": scores},
    )


def evaluate(bank, ref, models, selected, tolerance=0.0):
    result = {}
    for stage in ACTORS:
        data = {key: read(bank, stage, key, ref) for key in models}
        scores = {}
        for key, choice in selected.items():
            arm, kind = key.split("_")
            scores[key] = aggregate(group(data, models, arm, kind, choice, tolerance))
        result[stage] = scores
    return result


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("bank", type=Path)
    p.add_argument("seal", type=Path)
    p.add_argument("report", type=Path)
    p.add_argument("--guard", action="store_true")
    a = p.parse_args()
    tolerance = ROUNDING if a.guard else 0.0
    ref = json.loads(Path(__file__).with_name("score_v1.json").read_bytes())
    models, selected, choices = fit_select(a.bank, ref, tolerance)
    with a.seal.open("x") as f:
        print(json.dumps(choices, indent=2, allow_nan=False), file=f)
    print("locked", choices["winner"], flush=True)
    stats = evaluate(a.bank, ref, models, selected, tolerance)
    with a.report.open("x") as f:
        print(json.dumps(stats, indent=2, allow_nan=False), file=f)
    for key, d in stats["diagnostic"].items():
        print(
            key,
            selected[key],
            round(d["ce"], 8),
            round(d["improvement"], 8),
            d["actor_win_tie_loss"],
        )
