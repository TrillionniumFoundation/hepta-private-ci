"""Read auxiliary coefficients from previously unallocated rows only."""
import base64
from hashlib import sha256
import json
from math import isqrt
from pathlib import Path

import numpy as np
from confluence_sense.decode import Reader, SHAPE, SIZES, Q, envelope

HERE = Path(__file__).resolve().parent
TAIL = ((18, 649), (20, 384), (21, 792), (22, 423))
SIZE = sum((1024-first)*28 for _, first in TAIL)
R = 8192
FLAVORS = ('span', 'coordinate', 'halves')
HEADER = 8*28


def check(cond):
    if not cond:
        raise ValueError('invalid supplemental coefficients or field')


def digest(b):
    return sha256(b).hexdigest()


def inspect_stream(t):
    check(isinstance(t, np.ndarray) and t.dtype == np.uint8 and t.shape == SHAPE and t.max() < 2)


def extra(t):
    inspect_stream(t)
    return np.concatenate([t[layer, start:].ravel() for layer, start in TAIL])


def base(t):
    inspect_stream(t)
    b = t.copy()
    for layer, start in TAIL:
        b[layer, start:] = 0
    return b


def place(t, bits):
    check(not extra(t).any() and bits.shape == (SIZE,) and bits.dtype == np.uint8 and bits.max() < 2)
    b = t.copy()
    j = 0
    for layer, start in TAIL:
        n = (1024-start)*28
        b[layer, start:] = bits[j:j+n].reshape(-1,28)
        j += n
    check(j == SIZE and np.array_equal(extra(b), bits) and np.array_equal(base(b), t))
    return b


def frozen():
    return json.loads((HERE/'FROZEN.json').read_bytes())


def append(t):
    """Return a patched copy. All reserved tail rows must be empty."""
    meta = frozen()
    raw = base64.b64decode((HERE/'PATCH.bits.base64').read_bytes().strip(), validate=True)
    check(digest(raw) == meta['span']['packed'])
    Reader(base(t).tobytes())
    return place(t, np.unpackbits(np.frombuffer(raw, 'u1'), bitorder='little'))


def divide(a, b):
    # Fixed nearest-integer rule, ties towards positive infinity.
    return (a+b//2)//b


def root(a):
    return isqrt(int(a)-1)+1 if a else 0


def norms(x):
    return np.array([root(z) for z in np.einsum('ij,ij->i', x, x)], dtype='i8')


def directions(c, flavor):
    n = len(c)
    if flavor == 'coordinate':
        ids = np.argsort(-(c*c).sum(0), kind='stable')[:n]
        return R*np.eye(384, dtype='i8')[ids]
    check(flavor == 'span')
    # Integer pivoted Gram-Schmidt on decoded centers. No original keys.
    v, rows = c.copy(), []
    for _ in range(n):
        sq = np.einsum('ij,ij->i', v, v)
        k = int(sq.argmax())
        size = root(sq[k])
        check(size > R)
        b = divide(v[k]*R, size)
        rows.append(b)
        v -= divide((v @ b)[:,None]*b, b @ b)
        v[k] = 0
    B = np.stack(rows)
    check(np.max(np.abs(B @ B.T).sum(1)) <= 2*R*R)
    return B


def masks(keys):
    # Independent equal-capacity bit-plane baseline. Only entire columns
    # absent in every decoded center may be skipped. Compiler checks them.
    active = [np.broadcast_to((c != 0).any(0), c.shape) for c,r,y in keys]
    priority = np.concatenate([(abs(c)*r)[a] for (c,r,y),a in zip(keys, active, strict=True)])
    count = SIZE - HEADER - len(priority)
    check(0 <= count <= len(priority))
    sel = np.zeros(len(priority), bool)
    sel[np.argsort(-priority,kind='stable')[:count]] = True
    result, start = [], 0
    for a in active:
        z = np.zeros_like(a)
        end = start+int(a.sum())
        z[a] = sel[start:end]
        result.append((a,z))
        start = end
    return result


def profile(flavor):
    return (0x4653431, 1, FLAVORS.index(flavor), R, 6, 22, 19, SIZE)


class Bits:
    def __init__(self, data):
        self.data, self.j = data, 0

    def take(self, n, width):
        j = self.j
        self.j += n*width
        z = self.data[j:self.j].reshape(n,width)
        return z.astype('i8') @ (1 << np.arange(width))


def planes(bits, c, r, groups):
    lo, hi = c-r, c+r
    for active in groups:
        high = bits.take(int(active.sum()),1).astype(bool)
        mid = (lo[active]+hi[active])//2
        lo[active] = np.where(high, mid+1, lo[active])
        hi[active] = np.where(high, hi[active], mid)
    check((lo<=hi).all())
    return (lo+hi)//2, (hi-lo+1)//2


def projection(bits, c, flavor):
    B = directions(c, flavor)
    n = len(B)
    step = 32*bits.take(n,22)
    norms_bound = bits.take(n,19)
    q = bits.take(n*n,6).reshape(n,n)
    q = np.where(q>=32, q-64, q)
    check(step.min()>0 and q.min()>=-31)
    T = q*step[:,None]
    estimate = divide(T @ B, R*R)
    check(abs(estimate).max()<=Q)
    return B, step, T, estimate, norms_bound


def correction(x, params):
    B, step, T, estimate, bound = params
    a = divide(x @ B.T, R*R)
    v = x-a @ B
    mid = a @ T.T + v @ estimate.T
    err = abs(a).sum(1)[:,None]*(step//2) + norms(v)[:,None]*bound
    return mid, err


class Budget(Reader):
    @classmethod
    def load(cls, path):
        return cls(np.fromfile(Path(path),dtype='u1').reshape(SHAPE))

    def __init__(self, stream, *, flavor='span'):
        check(flavor in FLAVORS)
        clean = base(stream)
        super().__init__(clean.tobytes())
        self.parent_digest = self.digest
        self.digest = digest(stream.tobytes())
        self.flavor = flavor
        data = extra(stream)
        check(digest(np.packbits(data,bitorder='little').tobytes()) == frozen()[flavor]['packed'])
        bits = Bits(data)
        check(tuple(bits.take(8,28)) == profile(flavor))
        if flavor == 'halves':
            self.params = [planes(bits,c,r,z) for (c,r,y),z in zip(self.keys,masks(self.keys),strict=True)]
        else:
            self.params = [projection(bits,c,flavor) for c,r,y in self.keys]
        check(bits.j == (SIZE if flavor == 'halves' else SIZE-21))
        check(not data[bits.j:].any())

    def scores(self, mode, x, *, refine=False):
        check(type(refine) is bool and type(mode) is int and 0 <= mode < 3)
        check(isinstance(x,np.ndarray) and x.dtype.kind=='i' and x.ndim==2)
        check(x.shape[1] == 384 and 0 < len(x) <= 8192 and x.min()>=-Q and x.max()<=Q)
        c, r, y = self.keys[mode]
        parts = []
        for j in range(0,len(x),16):
            z = x[j:j+16].astype('i8',copy=False)
            views = envelope(z, c, r, refine)
            if self.flavor == 'halves':
                aux = envelope(z,*self.params[mode],refine)
                mid, lo, hi = aux[0], aux[3], aux[4]
            else:
                offset, err = correction(z,self.params[mode])
                mid = views[0]+offset
                lo,hi = mid-err,mid+err
            views[0] = mid
            views[3] = np.maximum(views[3], lo)
            views[4] = np.minimum(views[4], hi)
            check(np.all(views[3] <= views[4]))
            def classes(n):
                return np.stack([views[:,:,:n][:,:,y[:n]==d].max(2) for d in range(10)],2)
            parts.append(np.stack((classes(40),classes(len(c)))))
        return np.concatenate(parts,axis=2)
