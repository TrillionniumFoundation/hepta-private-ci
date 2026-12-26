"""Differentiable two-layer boundary network vs matched small sequence encoders.

NumPy models, with SciPy for HX table construction. All matrix derivatives are explicit.
Inputs (batch, steps, input_size). The benchmark uses 8 pixel rows, length 8.
"""
import numpy as np


def softmax(x):
    y = np.exp(x - x.max(axis=-1, keepdims=True))
    return y / y.sum(axis=-1, keepdims=True)


def boundary(m, mode='hcsn'):
    """Normalized perpetual equity A, majority-hit channel B, and signed flow.

    Modes hx_* use a finite-maturity rollover table. Other modes are perpetual.
    """
    if mode.startswith('hx_'):
        if __package__:
            from .hx_table import lookup
        else:
            from hx_table import lookup
        risk = 'shortfall' if mode == 'hx_loss' else 'first_passage'
        a, b, da, db = lookup(m, risk)
        if mode == 'hx_no_run':
            b = db = 0.
        s = np.tanh(m)
        return a, b, a-b+.25*s, da, db, da-db+.25*(1-s*s)
    q = np.exp(-np.maximum(m, 0))
    a = (1 - q) ** 2
    b = q * q * (3 - 2 * q)
    da = 2 * q * (1 - q)
    db = -3 * q * da
    if mode == 'no_run':
        b = db = 0.
    bypass = 0. if mode == 'no_margin' else .25
    s = np.tanh(m)
    h = a - b + bypass * s
    dh = da - db + bypass * (1 - s * s)
    return a, b, h, da, db, dh


class Encoder:
    def __init__(self, mode, seed, n_in=8, steps=8, n_out=10, dtype=np.float32):
        if mode not in ('delay_hx','delay_fixed','delay_no_run','delay_tanh','hx_contract','hx_raw','hx_loss','hx_safe','hx_fixed','hx_no_run','hcsn','fixed','no_run','no_margin','lif','tanh','transformer'):
            raise ValueError(mode)
        self.delay = mode.startswith('delay_')
        self.mode = {'delay_hx':'hx_safe','delay_fixed':'hx_fixed',
                     'delay_no_run':'hx_no_run','delay_tanh':'tanh'}.get(mode,mode)
        self.p = {}
        rng = np.random.default_rng(seed)

        def linear(k, i, j, scale=1., bias=True):
            self.p[k] = (rng.standard_normal((i, j)) * (scale / np.sqrt(i))).astype(dtype)
            if bias:
                self.p[k + '_bias'] = np.zeros(j, dtype)

        def norm(k, n):
            self.p[k + '_g'] = np.ones(n, dtype)
            self.p[k + '_b'] = np.zeros(n, dtype)

        if mode == 'transformer':
            d = 20
            linear('embed', n_in, d)
            self.p['position'] = (.30 * rng.standard_normal((steps, d))).astype(dtype)
            norm('ln1', d)
            linear('qkv', d, 3 * d)
            linear('proj', d, d)
            norm('ln2', d)
            linear('up', d, 35)
            linear('down', 35, d)
        else:
            d = 32
            for i in ['0', '1']:
                linear('drive'+i, n_in if i == '0' else d, d)
                linear('recur'+i, d, d, .50, False)
        norm('pool', d)
        linear('head', d, n_out)

    def linear(self, x, k):
        return x @ self.p[k] + self.p[k + '_bias']

    def dlinear(self, g, x, k):
        y = g.reshape(-1, g.shape[-1])
        self.g[k] = x.reshape(-1, x.shape[-1]).T @ y
        self.g[k + '_bias'] = y.sum(axis=0)
        return g @ self.p[k].T

    def norm(self, x, k):
        c = x - x.mean(-1, keepdims=True)
        inv = 1. / np.sqrt(np.mean(c * c, axis=-1, keepdims=True) + 1e-5)
        n = c * inv
        return n * self.p[k + '_g'] + self.p[k + '_b'], (n, inv)

    def dnorm(self, g, cache, k):
        n, inv = cache
        axes = tuple(range(g.ndim - 1))
        self.g[k + '_g'] = np.sum(g * n, axis=axes)
        self.g[k + '_b'] = np.sum(g, axis=axes)
        z = g * self.p[k + '_g']
        return (z - z.mean(-1, keepdims=True) - n * (n * z).mean(-1, keepdims=True)) * inv

    def rnn(self, x, i, training):
        w = self.p['recur'+i]
        drive = self.linear(x, 'drive'+i)
        y = np.empty_like(drive)
        hp = np.zeros_like(drive[:, 0])
        c = b = 0.
        cache = []
        for t in range(x.shape[1]):
            v = drive[:, t] + hp @ w + c
            if self.mode == 'lif':
                h = (v >= .65).astype(x.dtype)
                c = .80 * (v - .65 * h)
                if training:
                    dh = 1. / (1 + np.abs(v - .65))**2
                    cache.append((hp, dh, .80, -.52 * dh, 0.))
            elif self.mode == 'tanh':
                h = np.tanh(v)
                c = .45 * v
                if training:
                    cache.append((hp, 1 - h * h, .45, 0., 0.))
            else:
                m = .90 + v - b
                ca, cb, h, da, db, dh = boundary(m, self.mode)
                if self.mode in ('fixed', 'hx_fixed'):
                    k = 0.
                elif self.mode in ('hx_safe', 'hx_loss', 'hx_contract'):
                    k = .04
                else:
                    k = .24
                c = .45 * v + .12 * ca
                b = .80 * b + k * cb
                if training:
                    cache.append((hp, dh, .45, .12 * da, k * db))
            y[:, t] = h
            hp = drive[:, t] if self.delay else h
        return y, (x, cache)

    def drnn(self, g, cache, i):
        x, timesteps = cache
        w = self.p['recur'+i]
        dw = np.zeros_like(w)
        dz = np.empty_like(g)
        gh = gc = gb = 0.
        for t in reversed(range(len(timesteps))):
            hp, dh, leak, dca, dcb = timesteps[t]
            gh_total = g[:, t] if self.delay else g[:, t] + gh
            gm = gh_total * dh + gc * dca + gb * dcb
            gv = gm + leak * gc
            gb = .80 * gb - gm
            gc = gv
            dz[:, t] = gv + gh if self.delay else gv
            gh = gv @ w.T
            dw += hp.T @ gv
        self.g['recur'+i] = dw
        return self.dlinear(dz, x, 'drive'+i)

    def attention(self, x):
        n, t, _ = x.shape
        z = self.linear(x, 'embed') + self.p['position']
        u, c1 = self.norm(z, 'ln1')
        q, k, v = self.linear(u, 'qkv').reshape(n, t, 3, 2, 10).transpose(2, 0, 3, 1, 4)
        att = softmax((q @ k.swapaxes(-1, -2)) * (10 ** -.5))
        o = (att @ v).transpose(0, 2, 1, 3).reshape(n, t, 20)
        residual = z + self.linear(o, 'proj')
        h, c2 = self.norm(residual, 'ln2')
        ff = np.maximum(0, self.linear(h, 'up'))
        return residual + self.linear(ff, 'down'), (x, u, c1, q, k, v, att, o, h, c2, ff)

    def dattention(self, g, cache):
        x, u, c1, q, k, v, att, o, h, c2, ff = cache
        n, t, _ = g.shape
        dff = self.dlinear(g, ff, 'down') * (ff > 0)
        dr = g + self.dnorm(self.dlinear(dff, h, 'up'), c2, 'ln2')
        do = self.dlinear(dr, o, 'proj').reshape(n, t, 2, 10).transpose(0, 2, 1, 3)
        dv = att.swapaxes(-1, -2) @ do
        da = do @ v.swapaxes(-1, -2)
        ds = att * (da - (att * da).sum(axis=-1, keepdims=True)) * (10 ** -.5)
        dq = ds @ k
        dk = ds.swapaxes(-1, -2) @ q
        dqkv = np.stack([dq, dk, dv], axis=2).transpose(0, 3, 2, 1, 4).reshape(n, t, 60)
        dz = dr + self.dnorm(self.dlinear(dqkv, u, 'qkv'), c1, 'ln1')
        self.g['position'] = dz.sum(axis=0)
        return self.dlinear(dz, x, 'embed')

    def forward(self, x, training=False):
        if self.mode == 'transformer':
            z, cache = self.attention(x)
        else:
            h, c0 = self.rnn(x, '0', training)
            z, c1 = self.rnn(h, '1', training)
            cache = (c0, c1)
        f, norm = self.norm(z.mean(axis=1), 'pool')
        return self.linear(f, 'head'), (cache, norm, f, z.shape)

    def loss(self, x, y, training=False):
        logits, (cache, norm, f, shape) = self.forward(x, training)
        p = softmax(logits)
        idx = np.arange(len(y))
        ce = -np.log(np.maximum(p[idx, y], 1e-30)).mean()
        if training:
            self.g = {}
            p[idx, y] -= 1
            gp = self.dnorm(self.dlinear(p / len(y), f, 'head'), norm, 'pool')
            dz = np.broadcast_to(gp[:, None] / shape[1], shape)
            if self.mode == 'transformer':
                self.dx = self.dattention(dz, cache)
            else:
                self.dx = self.drnn(self.drnn(dz, cache[1], '1'), cache[0], '0')
        return float(ce), logits


def checks(modes=('hcsn', 'no_run', 'no_margin', 'fixed', 'transformer', 'tanh')):
    rng = np.random.default_rng(718)
    x = rng.normal(size=(4, 8, 8))
    y = np.arange(4)
    report = {}
    eps = 1e-6
    for mode in modes:
        model = Encoder(mode, 201, dtype=np.float64)
        model.loss(x, y, training=True)
        errs = {}
        for k, p in list(model.p.items()) + [('inputs', x)]:
            g = model.dx if k == 'inputs' else model.g[k]
            d = rng.normal(size=p.shape)
            d /= np.linalg.norm(d)
            old = p.copy()
            p[...] = old + eps*d
            plus = model.loss(x,y)[0]
            p[...] = old - eps*d
            minus = model.loss(x,y)[0]
            p[...] = old
            errs[k] = float(abs((plus - minus)/(2*eps) - (d*g).sum()))
        report[mode] = max(errs.values())
        assert report[mode] < 1e-6, (mode,errs)
    a,b,h,da,db,dh = boundary(np.array([0.]))
    assert (a,b,da,db,dh) == (0,1,0,0,.25)
    return report


if __name__ == '__main__':
    print(checks())
