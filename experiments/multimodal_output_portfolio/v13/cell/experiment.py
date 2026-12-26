"""Matched-gate ordered recognition on the UCI Japanese Vowels sequence corpus."""
import argparse
import hashlib
import itertools
import json
import math
import platform
import time
import zipfile
from pathlib import Path

import numpy as np
import sklearn
import torch
from sklearn.svm import SVC
from torch import nn
from torch.nn import functional as F


ARCHIVE = 'aeon-1.7.0-py3-none-any.whl'
HASHES = {
    ARCHIVE: '93a89bc967175fc5eb554435bf32607f5ce2046160c8d0e52f54cad4b6eaa7f1',
    'TRAIN': '68a430eabd919cc77f40b1f5f3bc0dcafacc1486bca9260785aeb7d262cc78cd',
    'TEST': 'b3d41d6a0ca3bcad3afb9ca7d4365382aa51341e2e58bae2a574babdda5b9462',
}
N, BINS, WIDTH, BATCH = 4, 6, 24, 32
BETA = 2.0
SEEDS = [13, 79, 277, 643, 1051]


def data(filename, split):
    """Read the original variable-length series, not the *_eq padded files."""
    with zipfile.ZipFile(filename) as z:
        raw = z.read(f'aeon/datasets/data/JapaneseVowels/JapaneseVowels_{split}.ts')
    if hashlib.sha256(raw).hexdigest() != HASHES[split]:
        raise ValueError(f'unexpected {split} source')
    xs, ys = [], []
    for row in raw.decode().split('@data', 1)[1].splitlines():
        if not row.strip():
            continue
        *columns, label = row.split(':')
        series = np.stack([np.fromstring(s, sep=',') for s in columns], 1)
        assert series.shape[1] == 12 and len(series) >= BINS
        xs.append([a.mean(0) for a in np.array_split(series, BINS)])
        ys.append(int(label) - 1)
    return np.array(xs), np.array(ys)


def indices(y):
    rng = np.random.default_rng(91821)
    ix = np.stack([rng.permutation(np.where(y == k)[0]) for k in range(9)])
    return ix[:, :20].ravel(), ix[:, 20:].ravel()


def prepare(filename, final):
    if hashlib.sha256(Path(filename).read_bytes()).hexdigest() != HASHES[ARCHIVE]:
        raise ValueError(f'expected pinned {ARCHIVE}')
    xs, ys = data(filename, 'TRAIN')
    if final:
        fit = np.arange(len(ys))
        eval_x, eval_y = data(filename, 'TEST')
        held = np.arange(len(eval_y))
    else:
        fit, held = indices(ys)
        eval_x, eval_y = xs, ys
    x, y = xs[fit], ys[fit]
    mu, sd = x.mean((0, 1)), x.std((0, 1))
    # No reuse or padding between evaluation packets. Only the final 2 are dropped.
    order = np.random.default_rng(73013).permutation(held)
    packets = order[:len(order)//N*N].reshape(-1, N)
    values = ((x - mu) / sd, y, (eval_x[packets] - mu) / sd, eval_y[packets])
    return (tuple(torch.from_numpy(a.astype('float32' if a.ndim > 2 else 'int64'))
                  for a in values),
            dict(fit=fit.tolist(), packets=packets.tolist(), dropped=order[packets.size:].tolist()))


# V12 joint/train.py, same frozen-step first-passage kernel and reset.
def passage(d, mu, sig, dt):
    scale = sig * math.sqrt(dt)
    safe = torch.where(d > 0, d, torch.ones_like(d))
    z, rz = (mu*dt-safe)/scale, (-mu*dt-safe)/scale
    mills = -math.log(2.)-.5*z.square()+torch.special.erfcx((-rz/math.sqrt(2.)).clamp_min(0)).log()
    direct = 2*mu*safe/sig.square()+torch.special.log_ndtr(rz)
    image_log = torch.where(rz <= 0, mills, direct)
    logcdf = torch.logaddexp(torch.special.log_ndtr(z), image_log).clamp_max(0)
    hit = torch.where(d > 0, logcdf.exp(), torch.ones_like(d))
    survive = torch.where(d > 0, -torch.expm1(logcdf), torch.zeros_like(d))
    image = torch.where(d > 0, image_log.exp(), torch.zeros_like(d))
    return hit, survive, image


class Core(nn.Module):
    def __init__(self, w, mode):
        super().__init__()
        self.mode = mode
        self.drift = nn.Linear(w, w, bias=False)
        self.gates = nn.Linear(2*w, 2*w)
        self.cin = nn.Linear(w, w)
        self.cs = nn.Linear(w, w, bias=False)
        self.out = nn.Linear(w, w, bias=False)
        self.norm = nn.LayerNorm(w)
        for name, value in [('diffusion', .7), ('recovery', .7), ('regeneration', .7),
                            ('adaptation', .2), ('decay', .3), ('rate', .2), ('boundary', 1.)]:
            setattr(self, name, nn.Parameter(torch.full((w,), math.log(math.expm1(value)))))
        self.bias = nn.Parameter(torch.full((w,), .35))

    def forward(self, x, state):
        c, v, a, e = state
        signal, dt = self.norm(x), .5
        recovery, regeneration = self.gates(torch.cat([signal, c], -1)).sigmoid().chunk(2, -1)
        mu = (self.bias + self.drift(signal).tanh() - F.softplus(self.recovery)*recovery*v
              + F.softplus(self.regeneration)*regeneration*e - a)
        sig, barrier = F.softplus(self.diffusion)+1e-4, F.softplus(self.boundary)+1e-4
        d = barrier - v
        if self.mode in ('hepta', 'hit_only'):
            event, survive, image = passage(d, mu, sig, dt)
            nv = (v+mu*dt)*survive
            if self.mode == 'hepta':
                nv = nv - 2*d.clamp_min(0)*image
        else:
            z = (dt*mu-d)/(sig*math.sqrt(dt))
            if self.mode == 'endpoint':
                event = torch.special.ndtr(z)
            elif self.mode == 'ordinary':
                event = z.sigmoid()
            elif self.mode == 'steep':
                event = (1.7*z).sigmoid()
            else:
                raise ValueError(self.mode)
            nv = (1-event)*(v+dt*mu)
        na = a*torch.exp(-F.softplus(self.decay)*dt)+F.softplus(self.adaptation)*event
        candidate = (self.cin(signal)+self.cs(c)).tanh()
        write = 1-(1-event)*torch.exp(-F.softplus(self.rate)*dt)
        nc = (1-write)*c+write*candidate
        return x+self.out(nc), (nc, nv, na, event)


class Sequence(nn.Module):
    def __init__(self, mode, separate=False, read="last"):
        super().__init__()
        self.separate = separate
        self.read = read
        self.encoder = nn.Linear(13, WIDTH)
        self.core = Core(WIDTH, mode)
        self.head = nn.Linear(WIDTH, 9)

    def forward(self, x):
        b, n, t, _ = x.shape
        marker = x.new_zeros(b, n, t, 1)
        marker[:, :, 0] = 1
        u = self.encoder(torch.cat((x, marker), -1))
        u = u.reshape(b*n, t, WIDTH) if self.separate else u.reshape(b, n*t, WIDTH)
        state = (torch.zeros_like(u[:, 0]),)*4
        outputs = []
        window = []
        for j, signal in enumerate(u.unbind(1)):
            z, state = self.core(signal, state)
            window.append(z)
            if (j+1) % t == 0:
                if self.read == 'mean':
                    outputs.append(torch.stack(window, 1).mean(1))
                elif self.read == 'memory':
                    outputs.append(z-signal)
                else:
                    outputs.append(z)
                window = []
        return self.head(torch.stack(outputs, 1).reshape(b, n, WIDTH))


def risk_factor(p):
    """Exact conditional E exp(-beta R) under independent categorical emissions."""
    base = (1+p*math.expm1(-BETA/(2*N))).prod(-1)
    bonus = math.exp(-BETA/2) * math.expm1(-BETA/2)
    return base + bonus*p.prod(-1)


def objective(logits, y):
    logp = logits.log_softmax(-1).gather(-1, y[..., None])[..., 0]
    return -logp.mean() + risk_factor(logp.exp()).mean().log()/BETA


def metrics(pred, true):
    correct = (pred == true).double()
    reward = .5*correct.mean(1) + .5*correct.prod(1)
    return dict(correct=int(correct.sum()), joint=int(correct.prod(1).sum()),
                by_position=correct.sum(0).int().tolist(),
                certainty_equivalent=float(-torch.exp(-BETA*reward).mean().log()/BETA),
                predictions=pred.tolist())


def reverse_history(u):
    return torch.cat([u[..., :-1, :].flip(-2), u[..., -1:, :]], -2)


def baseline(tensors):
    x, y, u, v = tensors
    result = {}
    for name, encode in [('last', lambda x: x[..., -1, :]),
                         ('mean', lambda x: x.mean(-2)),
                         ('ordered', lambda x: x.flatten(-2))]:
        start = time.perf_counter()
        svc = SVC(C=10., kernel='rbf', gamma='scale')
        svc.fit(encode(x).numpy(), y.numpy())
        pred = svc.predict(encode(u.flatten(0, 1)).numpy())
        reversed_pred = svc.predict(encode(reverse_history(u).flatten(0, 1)).numpy())
        result[name] = dict(metrics(torch.from_numpy(pred).view_as(v), v),
                            support=len(svc.support_), reverse_predictions=reversed_pred.reshape(v.shape).tolist(),
                            elapsed_s=time.perf_counter()-start)
    return result


def fit(tensors, mode, seed, steps, separate=False, read="last"):
    x, y, _, _ = tensors
    torch.manual_seed(seed)
    net = Sequence(mode, separate, read)
    opt = torch.optim.AdamW(net.parameters(), lr=.006)
    g = torch.Generator().manual_seed(seed+513)
    batches = torch.randint(len(x), (steps, BATCH, N), generator=g)
    start = time.perf_counter()
    for ids in batches:
        opt.zero_grad(set_to_none=True)
        loss = objective(net(x[ids]), y[ids])
        loss.backward()
        torch.nn.utils.clip_grad_norm_(net.parameters(), 1., error_if_nonfinite=True)
        opt.step()
    train_s = time.perf_counter()-start
    return net, train_s, loss.detach()


def train(tensors, mode, seed, steps, separate=False, read="last"):
    net, train_s, loss = fit(tensors, mode, seed, steps, separate, read)
    _, _, u, v = tensors
    with torch.no_grad():
        net.eval()
        logits = net(u)
        preds = logits.argmax(-1)
        return dict(metrics(preds, v), reverse_predictions=net(reverse_history(u)).argmax(-1).tolist(),
                    nll=float(F.cross_entropy(logits.flatten(0, 1), v.flatten())),
                    parameters=sum(p.numel() for p in net.parameters()), train_s=train_s,
                    final_loss=float(loss.detach()))


def run(args):
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    torch.set_num_interop_threads(1)
    tensors, split = prepare(args.wheel, args.final)
    settings = dict(seeds=args.seeds, steps=args.steps, modes=args.modes,
                    separate=args.separate, read=args.read, final=args.final, width=WIDTH, bins=BINS, batch=BATCH,
                    torch=torch.__version__, python=platform.python_version(), numpy=np.__version__,
                    sklearn=sklearn.__version__)
    result = dict(settings=settings, split=split, source=HASHES, truth=tensors[-1].tolist(),
                  baseline=baseline(tensors), models={})
    for name, row in result['baseline'].items():
        print(name, row['correct'], row['joint'], flush=True)
    for seed, mode in itertools.product(args.seeds, args.modes):
        stats = train(tensors, mode, seed, args.steps, args.separate, args.read)
        print(seed, mode, stats['by_position'], stats['joint'], round(stats['train_s'], 2), flush=True)
        result['models'].setdefault(mode, {})[str(seed)] = stats
        args.output.write_text(json.dumps(result, separators=(',', ':'), allow_nan=False)+'\n')


if __name__ == '__main__':
    p = argparse.ArgumentParser()
    p.add_argument('wheel', type=Path)
    p.add_argument('output', type=Path)
    p.add_argument('--final', action='store_true')
    p.add_argument('--separate', action='store_true')
    p.add_argument('--read', default='last', choices=['last','mean','memory'])
    p.add_argument('--steps', type=int, default=180)
    p.add_argument('--seeds', type=int, nargs='+', default=SEEDS)
    p.add_argument('--modes', nargs='+', default=['ordinary', 'hepta', 'steep', 'endpoint', 'hit_only'])
    run(p.parse_args())
