"""Direct reversible heads for a bounded, trusted local replay."""
import ctypes as ct
import os
from pathlib import Path
import struct
import subprocess
import sys
import tempfile

BASE = Path(__file__).resolve().parent
R13 = Path(os.getenv('R13', BASE.parents[1] / 'decentralized-cell-learning-r13-20261212'))
sys.path.insert(0, str(R13 / 'wsp'))
import dynamic as d
import compare
from dynamic import X, y, Y, np

if not __debug__:
    raise RuntimeError('Run with assertions enabled')


def build():
    with tempfile.TemporaryDirectory() as tmp:
        lib = Path(tmp) / 'q.so'
        subprocess.run(['g++', '-O3', '-std=c++17', '-ffp-contract=off', '-fPIC', '-shared',
                        '-I', str(R13 / 'wsp'), str(BASE / 'quotient.cpp'), '-o', str(lib)], check=True)
        h = ct.CDLL(str(lib))
    assert h.width() == d.T
    p, i = ct.c_void_p, ct.c_int
    h.apply.argtypes = [p, p, p, i, i]
    h.gram.argtypes = [p, p, i, p]
    h.quotient.argtypes = [p, i, i, p, p, p]
    h.apply.restype = h.gram.restype = None
    return h


def gates(mode):
    if mode in ('split', 'split_bp'):
        return 2*X[:, 0] + X[:, 47]
    if mode == 'domain_bp':
        return X[:, 0]
    if mode in ('anchor', 'quick_bp'):
        return np.zeros(len(y), 'u1')
    assert mode in ('mix', 'same', 'r13')
    return X[:, 47]


class Direct:
    """A changed row can touch only one (domain, confirmation) branch."""
    def __init__(self, mode, lib):
        self.h = lib
        self.mode = mode
        self.k = {'split': 64, 'mix': 192, 'same': 192, 'r13': 256}[mode]
        self.lam = 8 if mode == 'split' else 16
        self.z = np.zeros((4 if mode == 'split' else 2, d.T), 'i4')
        self.active = np.zeros(len(y), bool)

    def update(self, rows, sign):
        if (sign not in (-1, 1) or rows.ndim != 1 or rows.dtype.kind not in 'iu' or
                not len(rows) or rows.min() < 0 or rows.max() >= len(y) or
                len(np.unique(rows)) != len(rows) or np.any(self.active[rows] != (sign == -1))):
            raise ValueError('invalid membership transition')
        for j in range(len(self.z)//2):
            r = rows[X[rows, 0] == j] if len(self.z) == 4 else rows
            if len(r):
                x, t = X[r], y[r]
                self.h.apply(self.z[2*j].ctypes.data, x.ctypes.data, t.ctypes.data, len(r), sign)
        self.active[rows] = sign == 1

    def fit(self, branch):
        z = self.z[branch]
        ids, mapping, rep = np.empty((3, 62+self.k), 'i4')
        n = self.h.quotient(z.ctypes.data, self.mode == 'mix', self.k, ids.ctypes.data,
                            mapping.ctypes.data, rep.ctypes.data)
        if n <= 0:
            raise ValueError('empty branch')
        rep = rep[:n]
        size = np.bincount(mapping+1, minlength=n+1)[1:]
        c = z[d.S:].reshape(d.P, 27)
        classes = np.flatnonzero(c[61])
        H = np.empty((n, n))
        self.h.gram(z.ctypes.data, rep.ctypes.data, n, H.ctypes.data)
        H.flat[::n+1] += self.lam/size
        W = d.solve(H, c[rep][:, classes].astype(float), assume_a='pos', check_finite=False)
        W /= size[:, None]
        return (struct.pack('<HHB', self.k, n, len(classes)) + ids[62:].astype('<u2').tobytes()
                + (mapping+1).astype('<u2').tobytes() + classes.astype('u1').tobytes()
                + W.astype('<f8', copy=False).tobytes())


def unpack(wire):
    k, n, nc = struct.unpack_from('<HHB', wire)
    ids = np.r_[np.arange(62), np.frombuffer(wire, '<u2', k, 5)]
    m = 5+2*k
    idx = np.frombuffer(wire, '<u2', len(ids), m)
    off = m + 2*len(ids)
    classes = np.frombuffer(wire, 'u1', nc, off)
    v = np.frombuffer(wire, '<f8', offset=off+nc).reshape(n, nc)
    w = np.zeros((n+1, 27))
    w[1:, classes] = v
    return ids, w[idx]


def reference(rows, mode, k, lam):
    """Independent full-column fit with integer incidence from raw active rows."""
    x, t = X[rows].astype(float), Y[rows]
    c = np.zeros((d.P, 27))
    c[:61] = x.T @ t
    c[61] = t.sum(0)
    for j in range(27):
        a = x[y[rows] == j]
        c[62:, j] = (a.T @ a)[d.A, d.B]
    if mode == 'mix':
        a = c[62:]
        p = c[61]/len(rows)
        groups = [a, c[d.A]-a, c[d.B]-a, c[61]-c[d.A]-c[d.B]+a]
        masses = [g.sum(1, keepdims=True) for g in groups]
        r, s, u, v = [(g+2*p)/(b+2) for g, b in zip(groups, masses)]
        score = ((r-s-u+v)**2).sum(1)/sum(1/(b.ravel()+2) for b in masses)
        score[np.min(masses, axis=0).ravel() == 0] = 0
        score += .05*((a-masses[0]*p)**2).sum(1)/(masses[0].ravel()+8)
        ids = np.r_[np.arange(62), 62+np.argsort(-score, kind='stable')[:k]]
    else:
        ids = d.choose(c, k)
    x = d.feat(x, ids)
    H = x.T @ x + lam*np.eye(len(ids))
    return ids, d.solve(H, x.T @ t, assume_a='pos', check_finite=False)


def train_bp(rows, seed, width, epochs, warm=None):
    """Generalize R13 compare.bp to named seeds, widths and replay subsets."""
    x, t = compare.bpx(rows), Y[rows]
    rng = np.random.default_rng(seed)
    if warm is None:
        w = [rng.normal(size=(62, width))*np.sqrt(2/62),
             rng.normal(size=(width, 27))/np.sqrt(width)]
    else:
        w = [a.copy() for a in warm]
    A, B = w
    m, v = [[np.zeros_like(a) for a in w] for _ in range(2)]
    step = 0
    for epoch in range(epochs):
        index = rng.permutation(len(x))
        rate = (.018 if warm is None else .003)*(.15+.85*(1-epoch/epochs))
        for start in range(0, len(x), 512):
            ids = index[start:start+512]
            u = x[ids]
            h = np.tanh(u @ A)
            z = h @ B
            p = np.exp(z-z.max(1)[:, None])
            p /= p.sum(1)[:, None]
            dz = (p-t[ids])/len(ids)
            gradients = [u.T @ ((dz @ B.T)*(1-h*h)), h.T @ dz]
            step += 1
            eta = rate*np.sqrt(1-.999**step)/(1-.9**step)
            for j, a in enumerate(w):
                g = gradients[j]+a/len(x)
                m[j] = .9*m[j]+.1*g
                v[j] = .999*v[j]+.001*g*g
                a -= eta*m[j]/(np.sqrt(v[j])+1e-8)
    return w


class Replay:
    def __init__(self, mode, seed):
        self.seed = seed
        self.width = {'anchor': 48, 'quick_bp': 48, 'split_bp': 12, 'domain_bp': 24}[mode]
        self.epochs = 4 if mode == 'quick_bp' else 8
        self.base = {}

    def fit(self, branch, resident, added):
        if branch not in self.base or not np.array_equal(self.base[branch][0], resident):
            self.base[branch] = resident.copy(), train_bp(resident, self.seed, self.width, self.epochs)
        _, model = self.base[branch]
        if len(added):
            selected = np.random.default_rng(731).choice(resident, min(len(added), len(resident)),
                                                         replace=False)
            rows = np.sort(np.r_[added, selected])
            model = train_bp(rows, self.seed, self.width, 1, model)
        return compare.serialize(model, False)
