"""Consume only the sensor region read out of the common HCSN image."""
from hashlib import sha256
from pathlib import Path
import numpy as np

Q = 1 << 24
DOMAIN = 384*Q*Q
SHAPE = (24, 1024, 28)
SIZES = (58, 51, 40)
SENSORS = ('pen', 'optical', 'voice')
RATIOS = ((1, 1), (2, 1), (3, 1), (3, 2), (4, 3), (2, 3), (1, 2), (1, 3), (1, 4), (1, 5))
SENSOR_SHA = '6dd962963523185dff7df265f5bd8010b5bdcfa0f280f92f393b49bc9e6ab18b'


def require(condition):
    if not condition:
        raise ValueError('invalid confluence sensor input')


def words(bits):
    return bits.astype('i8') @ (1 << np.arange(bits.shape[-1]))


def other_top(scores):
    first = np.max(scores, axis=1, keepdims=True)
    second = np.partition(scores, -2, axis=1)[:, -2, None]
    return np.where(scores == first, second, first)


def definite(lo, hi, t=0):
    # A strict sign is needed even for a tie at the boundary.
    return lo > other_top(hi) + t


def possible(lo, hi, t=0):
    return hi > other_top(lo) + t


def choose(mask):
    require((mask.sum(1) <= 1).all())
    return np.where(mask.any(1), mask.argmax(1), -1)


def fuse(parent, child, tau, inverse=False):
    win = possible if inverse else definite
    old = np.logical_and.reduce([win(a, b) for a, b in parent])
    new = np.logical_and.reduce([win(a, b, t) for (a, b), t in zip(child, tau, strict=True)])
    block = np.logical_or.reduce([
        (b if inverse else a).max(1, keepdims=True) - (a if inverse else b) > t
        for (a, b), t in zip(parent, tau, strict=True)])
    # All contenders other than d need a blocking witness.
    rivals = np.sum(~block, axis=1, keepdims=True) - (~block).astype('i8')
    return old | (new & (rivals == 0))


def envelope(x, c, radius, refine=False):
    # Exact integer interval from the eight-bit nearest-even rounding cell.
    x = x.astype('i8', copy=False)
    err = abs(x) @ radius.T
    mid = x @ c.T
    left, right = mid-err, mid+err
    # Intersect with the verified old key norm constraint. No norm table.
    lo, hi = left, right
    sq = np.einsum('ij,ij->i', x, x)[:, None]
    for a, b in RATIOS if refine else RATIOS[:1]:
        delta = np.abs(a*x[:, None, :] - b*c[None, :, :])
        near = np.maximum(delta-b*radius, 0)
        far = delta+b*radius
        dmin = np.einsum('ijk,ijk->ij', near, near)
        dmax = np.einsum('ijk,ijk->ij', far, far)
        div = 2*a*b
        lo = np.maximum(lo, (a*a*sq+(b*(Q-2))**2-dmax+div-1)//div)
        hi = np.minimum(hi, (a*a*sq+(b*(Q+2))**2-dmin)//div)
    require((lo <= hi).all())
    return np.stack((mid, left, right, lo, hi))


class Reader:
    def __init__(self, payload):
        require(type(payload) is bytes and len(payload) == np.prod(SHAPE))
        t = np.frombuffer(payload, 'u1').reshape(SHAPE)
        require(t.max() <= 1)
        self.digest = sha256(payload).hexdigest()
        self.sensor_digest = sha256(t[:19].tobytes()).hexdigest()
        require(self.sensor_digest == SENSOR_SHA)
        rows = t[:19].reshape(-1, 128, 28)[:sum(SIZES)]
        meta = words(t[18, 640:649])
        self.steps = tuple(map(int, meta[:3]))
        self.tau = tuple(int(x) for x in meta[3:6] + (meta[6:] << 28))
        require(all(0 < s <= (Q+126)//127 for s in self.steps))
        require(all(0 < x <= DOMAIN for x in self.tau))
        require(not t[18, 649:].any())
        self.keys = []
        start = 0
        for n, step in zip(SIZES, self.steps, strict=True):
            part = rows[start:start+n]
            ids = words(part[:, :, 24:])
            require((ids == ids[:, :1]).all() and np.all(ids < 10))
            require((ids[:40, 0] == np.arange(40) % 10).all())
            q = words(part[:, :, :24].reshape(n, 384, 8))
            q = np.where(q < 128, q, q-256)
            require(np.max(abs(q)) <= 127)
            c = q*step
            r = step//2 - ((step % 2 == 0) & (q % 2 != 0)).astype('i8')
            require((abs(c)+r <= Q).all())
            y = ids[:, 0].copy()
            for a in (c, r, y):
                a.flags.writeable = False
            self.keys.append((c, r, y))
            start += n
        self.keys = tuple(self.keys)

    @classmethod
    def load(cls, path):
        return cls(Path(path).read_bytes())

    def scores(self, mode, x, *, refine=False):
        require(type(refine) is bool)
        require(type(mode) is int and 0 <= mode <= 2)
        require(isinstance(x, np.ndarray) and x.dtype.kind == 'i' and x.ndim == 2)
        require(x.shape[1] == 384 and 0 < len(x) <= 8192 and x.min() >= -Q and x.max() <= Q)
        c, r, y = self.keys[mode]
        parts = []
        for i in range(0, len(x), 16):
            z = envelope(x[i:i+16], c, r, refine)
            def classes(n):
                return np.stack([z[:, :, :n][:, :, y[:n] == d].max(2) for d in range(10)], 2)
            parts.append(np.stack((classes(40), classes(len(c)))))
        # axes: parent or augmented, point/box-low/box-high/shell-low/shell-high, case, digit
        return np.concatenate(parts, axis=2)

    def fuse_scores(self, scores):
        require(len(scores) == 3)
        result = {}
        for name, low, high in (('point', 0, 0), ('box', 1, 2), ('shell', 3, 4)):
            p = [(s[0, low], s[0, high]) for s in scores]
            q = [(s[1, low], s[1, high]) for s in scores]
            yes = fuse(p, q, self.tau)
            maybe = fuse(p, q, self.tau, inverse=True)
            require(not np.any(yes & ~maybe))
            result[name] = choose(yes)
            result[name+'_no'] = ~maybe.any(1)
        return result

    def predict(self, x, *, refine=False):
        if isinstance(x, np.ndarray) and x.shape == (3, 1, 384):
            x = x[:, 0]
        require(isinstance(x, np.ndarray) and x.shape == (3, 384))
        r = self.fuse_scores([self.scores(i, v[None], refine=refine) for i, v in enumerate(x)])
        d = int(r['shell'][0])
        return dict(status='hypothesis' if d >= 0 else 'unknown',
                    digit=d if d >= 0 else None,
                    verdict='candidate' if d >= 0 else 'refusal' if r['shell_no'][0] else 'uncertain',
                    authority='DENY_ALL', external_actions=0)
