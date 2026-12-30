"""Fixed PRICE / v8 replay. Historical data only, no optimizer or trading interface."""
import os
for v in ('OMP_NUM_THREADS', 'MKL_NUM_THREADS', 'OPENBLAS_NUM_THREADS'):
    os.environ[v] = '1'
import csv, json, hashlib
from dataclasses import dataclass
from pathlib import Path
import numpy as np

HERE = Path(__file__).resolve().parent
OUT = Path(os.environ.get('BIAS_OUT', HERE.parent / 'results')).resolve()
SAMPLE = Path(os.environ.get('SAMPLE', HERE.parents[2] / 'evidence' / 'sample.npz')).resolve()
PIN = 'd48d8d4ebb8eb3ef9a4af42a21b100d02a4b030c57580d836215d797ecea935a'
LAGS = (1, 250, 1000)
FEES = (0., .10, .25, .50)
GA = 15. / 16.
TOL = 1.e-10
DAY = 86400000
REGIMES = ('v8', 'sym10', 'sym25')
HISTORY = 'NDYWXZ'
SIGNS = np.array([0, 1, -1], dtype=np.int8)
RADIX = np.array([1, 3, 9, 27], dtype=np.int16)
ACTIONS = SIGNS[(np.arange(81)[:, None] // RADIX) % 3]


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def save_json(p, obj):
    Path(p).write_text(json.dumps(obj, allow_nan=False, sort_keys=True, indent=1) + '\n')


def save_csv(p, rows):
    rows = list(rows)
    with Path(p).open('w', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def calibration(base, regime):
    """R15 mirror average of the original normalized intercept."""
    a = float(base['alpha'])
    beta = base['beta'].astype(float)
    assert abs(a + beta.sum() - 1.) < 1.e-13
    if regime != 'v8':
        a = {'sym10': .10, 'sym25': .25}[regime]
        beta = (1. - a) * (beta + beta[::-1]) / (2. * beta.sum())
    assert np.min(beta) > 0. and a > 0.
    return a, beta


@dataclass
class Panel:
    label: str
    t: np.ndarray
    ix: np.ndarray
    z: np.ndarray
    cost: np.ndarray
    pay: np.ndarray
    V: np.ndarray
    M: np.ndarray

    def __post_init__(self):
        self.n = len(self.ix)
        self.slots = len(self.t)
        self.hours = self.slots // 4
        assert self.slots % 4 == 0 and self.slots > 0
        assert np.all(self.ix >= 0) and np.all(self.ix < self.slots) and np.all(np.diff(self.ix) > 0)
        assert len(np.unique(self.t)) == self.slots
        assert self.z.shape == (self.n, 7) and np.isfinite(self.z).all()
        assert self.cost.shape == (self.n,) and np.isfinite(self.cost).all() and np.min(self.cost) >= 0.
        assert self.pay.shape == (self.slots, 3, 2)
        assert np.array_equal(np.isfinite(self.pay[:, :, 0]), np.isfinite(self.pay[:, :, 1]))
        assert self.V.shape == (4, 3) and np.array_equal(self.M, [-13, -6, -2, 0, 2, 6, 13])
        episodes = self.t.reshape(-1, 4)
        assert np.all(np.diff(episodes, axis=1) == 900000)
        self.days = episodes[:, 0] // DAY
        assert np.all(episodes // DAY == self.days[:, None])
        # T contains two disjoint intraday grids. Group like days before
        # omission, even where equal dates are noncontiguous in source order.
        self.order = np.argsort(self.days, kind='stable')
        self.starts = np.flatnonzero(np.r_[True, np.diff(self.days[self.order]) != 0])
        self.lookup = np.full(self.slots, self.n, dtype=np.int64)
        self.lookup[self.ix] = np.arange(self.n)
        self.lookup = self.lookup.reshape(-1, 4)
        gammaV = GA * self.V[self.ix % 4]
        self.H = (np.clip(np.array([1., -1.])[None, None, :, None] * self.M
                         - (self.cost[:, None, None, None] + .10)
                         + gammaV[:, :-1, None, None], -4., 4.)
                  - gammaV[:, 1:, None, None])
        assert np.max(self.H.sum(axis=2)) <= 1.e-12
        self.table = {}

    def coefficients(self, a, beta):
        # Sum against unnormalized exp(z). The softmax denominator is positive.
        H = self.H.astype(np.longdouble)
        coeff = np.longdouble(a) * H + (H @ np.asarray(beta, dtype=np.longdouble))[..., None]
        assert np.max(coeff.sum(axis=2)) < 0.
        z = self.z.astype(np.longdouble)
        return coeff * np.exp(z - z.max(1, keepdims=True))[:, None, None, :]

    def paths(self, decision):
        """Input [batch,n,2 rights] in 0=wait, 1=call, 2=put; output base-3 paths."""
        assert decision.shape[1:] == (self.n, 2)
        padded = np.pad(decision, ((0, 0), (0, 1), (0, 0)))
        batch = np.arange(len(decision))[:, None]
        rights = np.full((len(decision), self.hours), 2, dtype=np.int8)
        path = np.zeros_like(rights, dtype=np.int16)
        for j in range(4):
            act = padded[batch, self.lookup[:, j], rights - 1]
            act = np.where(rights > 0, act, 0)
            path += RADIX[j] * act
            rights -= (act > 0)
        return path

    def direct(self, alpha, beta, delta):
        z = self.z + delta
        probs = np.exp(z - z.max(1, keepdims=True))
        probs /= probs.sum(1, keepdims=True)
        edge = np.sum(self.H * (alpha * probs + beta)[:, None, None, :], axis=-1)
        assert np.max(edge.sum(axis=-1)) < 0.
        decision = np.concatenate((np.zeros((*edge.shape[:2], 1)), edge), axis=-1).argmax(axis=-1)
        return self.paths(decision[None])[0]

    def payouts(self, fee):
        if fee in self.table:
            return self.table[fee]
        # Enumerate every four-slot path once. Missing executed marks are
        # unknown: record the observed cash only and propagate [-4,4] in NDU.
        y = self.pay.reshape(self.hours, 4, 3, 2)
        a = ACTIONS[None, :, :, None]
        v = np.where(a != 0, a * y[:, None, :, :, 0] - y[:, None, :, :, 1] - fee, 0.)
        missing = ~np.isfinite(v)
        cash = np.where(missing, 0., v).sum(2)
        low = high = 0.
        for j in range(3, -1, -1):
            low = np.where(missing[:, :, j], -4., np.clip(v[:, :, j] + GA * low, -4., 4.))
            high = np.where(missing[:, :, j], 4., np.clip(v[:, :, j] + GA * high, -4., 4.))
        self.table[fee] = (cash, low, high, missing.sum(2))
        return self.table[fee]

    def worst(self, values):
        """Each row is an independent path. Minimize after deleting up to 2 days."""
        day = np.add.reduceat(values[:, self.order], self.starts, axis=1)
        # Dropping a negative-sum day would help the strategy. The adversary may
        # choose to delete none or one, so only positive day totals can be removed.
        k = min(day.shape[1], 2)
        largest = np.partition(day, -k, axis=1)[:, -k:]
        return day.sum(1) - np.maximum(0., largest).sum(1)

    def metrics(self, paths, fee, reference=None):
        cash, lo, hi, mis = self.payouts(fee)
        key = (np.arange(self.hours), paths)
        c, lower = self.worst(cash[key]), self.worst(lo[key])
        m = mis[key].sum(axis=1)
        r = None if reference is None else self.worst(lo[key] - hi[np.arange(self.hours), reference])
        counts = np.stack([(ACTIONS == side).sum(1)[paths].sum(1) for side in (1, -1)], axis=1)
        return c, lower, m, counts, r


def read(data, key, base):
    src = 'A' if key in ('N', 'D') else key
    t = data[src + '_t'].astype(np.int64)
    idx = data[src + '_ix'].astype(np.int64)
    keep = np.ones(len(t), dtype=bool)
    if key in ('N', 'D'):
        keep = t // DAY < 20788 if key == 'N' else t // DAY >= 20788
    select = keep[idx]
    return Panel(key, t[keep], (keep.cumsum() - 1)[idx[select]], data[src + '_z'][select].astype(float),
                 data[src + '_cost'][select].astype(float), data[src + '_pay'][keep].astype(float),
                 base['V'].astype(float), base['M'].astype(float))


def scenarios(panel, base, records):
    reference = panel.direct(*calibration(base, 'v8'), np.zeros(7))
    paths = np.stack([panel.direct(*calibration(base, p['regime']), np.asarray(p['delta'])) for p in records])
    for fee in FEES:
        c, low, mis, act, rel = panel.metrics(paths, fee, reference)
        for i, p in enumerate(records):
            for lag, lag_ms in enumerate(LAGS):
                passed = bool(mis[i, lag] == 0 and min(c[i, lag], low[i, lag]) > TOL)
                both = bool(min(act[i]) > 0)
                yield dict(panel=panel.label, regime=p['regime'], family=p['family'], lag=lag_ms, fee=fee,
                           calls=int(act[i, 0]), puts=int(act[i, 1]), missing=int(mis[i, lag]),
                           cash_worst=float(c[i, lag]), ndu_worst=float(low[i, lag]),
                           relative_worst=float(rel[i, lag]), absolute=int(passed), both=int(both),
                           strict=int(passed and both and rel[i, lag] > TOL))
