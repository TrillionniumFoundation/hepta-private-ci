"""Small, exhaustively indexed source graphs. The assessment never needs peer logits."""
from dataclasses import dataclass
from fractions import Fraction as Q
from hashlib import sha256
from itertools import combinations

import numpy as np
from scipy.linalg import cho_factor, cho_solve

from teachers import NAMES, mean, metric, moments, prefix, require

D = 65
PAIRS = tuple(combinations(range(len(NAMES)), 2))
MU = (1, 4, 16, 64, 256)


def describe(code, active):
    require(type(code) is int and 0 <= code < (1 << len(PAIRS)), "graph index")
    require(isinstance(active, tuple) and active and tuple(sorted(set(active))) == active
            and all(type(i) is int and i in range(len(NAMES)) for i in active), "active owners")
    pairs = tuple((i, j) for k, (i, j) in enumerate(PAIRS) if code & (1 << k))
    require(all(i in active and j in active for i, j in pairs), "inactive endpoint")
    return pairs, tuple(sum(i in e for e in pairs) for i in active)


def allowed(active):
    edges = [k for k, (a, b) in enumerate(PAIRS) if a in active and b in active]
    return [sum(1 << k for k in ids) for d in range(len(edges)+1) for ids in combinations(edges, d)]


def q24(model):
    require(np.isfinite(model).all() and abs(model).max() <= 8, "head bound")
    return np.rint(model*prefix.Q).astype(np.int64)


def key(model):
    return sha256(model.astype("<i8").tobytes()).hexdigest()


def training(study, wave):
    require(type(wave) is int and wave in range(4), "wave")
    groups = sorted(set(study.cluster[k] for k in study.blocks[0]))
    size = (len(groups)*(1 << wave)+7)//8
    visible = set(groups[:size])
    out = {}
    for i, name in enumerate(NAMES):
        rows = [v for v in study.collect(name, 0, True) if study.cluster[v.source] in visible]
        if rows:
            x, y = moments.matrix(rows, study.actions)
            require(np.isin(x, (0, 1)).all() and len(x) < 65536, "data domain")
            out[i] = (x.T@x, x.T@y)
        else:
            out[i] = (np.zeros((D, D), np.int64), np.zeros((D, study.actions), np.int64))
    return out, size


@dataclass
class Local:
    a: np.ndarray
    b: np.ndarray

    @classmethod
    def from_raw(cls, item):
        gram, rhs = item
        require(gram.shape == (D, D) and rhs.shape[0] == D and 1 < rhs.shape[1] <= 16
                and gram.dtype == rhs.dtype == np.int64 and (gram >= 0).all() and (rhs >= 0).all()
                and np.array_equal(gram.T, gram) and np.array_equal(gram[:, -1], gram.diagonal())
                and np.array_equal(rhs.sum(1), gram.diagonal()) and gram[-1, -1] <= 65536,
                "binary moments")
        x = gram.astype(float)
        x.flat[::D+1] += 4
        return cls(x, rhs.astype(float))


def coupled(raw, code, strength):
    order = tuple(sorted(raw))
    pairs, deg = describe(code, order)
    require(type(strength) is int and (strength in MU if pairs else strength == 0), "coupling")
    bank = {i: Local.from_raw(raw[i]) for i in order}
    n = len(order)
    a = np.zeros((n*D, n*D), dtype=float)
    blocks = {i: slice(t*D, (t+1)*D) for t, i in enumerate(order)}
    for i, d in zip(order, deg):
        s = blocks[i]
        a[s, s] = bank[i].a+strength*d*np.eye(D)
    for i, j in pairs:
        a[blocks[i], blocks[j]] = a[blocks[j], blocks[i]] = -strength*np.eye(D)
    b = np.vstack([bank[i].b for i in order])
    z = cho_solve(cho_factor(a, check_finite=False), b, check_finite=False)
    err = float(abs(a@z-b).max())
    require(err <= 1e-7, "coupled residual")
    # At a stationary point, SSE plus both penalties is sum(y'y)-sum(b'w).
    objective = float(sum(raw[i][0][-1, -1] for i in order)-(z*b).sum())
    require(objective >= -1e-7, "negative objective")
    return z.reshape(n, D, -1), objective, err


def pooled(raw):
    gram, rhs = (sum(row[j] for row in raw.values()) for j in range(2))
    require(gram[-1, -1] <= 65536, "pooled size")
    return q24(np.stack([moments.solve(gram, rhs)]*len(raw)))


class Assessment:
    def __init__(self, study, part, active):
        require(part in (1, 2), "held partition")
        self.study = study
        self.examples = []
        for i in active:
            items = study.collect(NAMES[i], part)
            x, y = moments.matrix(items, study.actions)
            self.examples.append((items, x.astype(float), y.argmax(1)))

    def measure(self, quantized, details=False):
        require(len(quantized) == len(self.examples), "owner coverage")
        all_rates, tools, hit, n = [], [], 0, 0
        for w, (rows, x, y) in zip(quantized, self.examples):
            # Integer sums are exact in binary64, 65 * 8 * 2^24 < 2^53.
            out = x@w.astype(float)
            require(abs(out).max() <= 8*prefix.Q, "observed score")
            pred = out.argmax(1)
            all_rates.append(mean(metric(self.study, rows, pred)))
            if details:
                require(np.array_equal(pred, (x.astype(np.int64)@w).argmax(1)), "integer tie")
                tools.append(mean(metric(self.study, rows, pred, tools=True)))
                hit += int((pred == y).sum())
                n += len(y)
        value = sum(all_rates)/len(all_rates)
        if not details:
            return value
        return dict(full=value, tool=sum(tools)/len(tools), owners=all_rates, hits=hit, n=n)


def rank(pair, rates):
    code, strength = pair
    return (rates[pair]-Q(code.bit_count(), 800), -code.bit_count(), -strength, -code)


def search(raw, assessment):
    order = tuple(sorted(raw))
    options = allowed(order)
    rates = {}
    root = sha256()
    residual = 0.
    for code in options:
        for strength in (MU if code else (0,)):
            w, _, err = coupled(raw, code, strength)
            residual = max(residual, err)
            model = q24(w)
            rate = assessment.measure(model)
            rates[code, strength] = rate
            root.update(f"{code},{strength},{rate},{key(model)}\n".encode())
    picks = {}
    for kind, ids in (("separate", [0]), ("complete", [max(options)]), ("uncapped", options),
                      ("sparse", [i for i in options if max(describe(i, order)[1]) <= 2])):
        picks[kind] = max((p for p in rates if p[0] in ids), key=lambda p: rank(p, rates))
    code, strength = picks["sparse"]
    _, pattern = describe(code, order)
    controls = [i for i in options if i != code and i.bit_count() == code.bit_count()]
    degree = [i for i in controls if describe(i, order)[1] == pattern]
    bank = {"pooled": pooled(raw)}
    selected = {}
    for tag, (c, s) in picks.items():
        w, obj, _ = coupled(raw, c, s)
        bank[tag] = q24(w)
        selected[tag] = dict(code=c, strength=s, degree=describe(c, order)[1], objective=obj,
                             calibration=rates[c, s], penalized=rank((c, s), rates)[0])
    for alternative in controls:
        bank[f"alternative{alternative}"] = q24(coupled(raw, alternative, strength)[0])
    return bank, dict(selected=selected, count=len(rates), max_residual=residual,
                      hash=root.hexdigest(), same_edges=controls, same_degree=degree,
                      pooled_rate=assessment.measure(bank["pooled"]),
                      weights={n: key(a) for n, a in bank.items()})
