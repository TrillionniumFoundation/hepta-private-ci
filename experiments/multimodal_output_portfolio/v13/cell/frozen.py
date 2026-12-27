"""Post-hoc diagnostic, keeping all fitted network parameters fixed at inference."""
import argparse
import json
import math
import time
from pathlib import Path

import numpy as np
from scipy.special import ndtr, log_ndtr
import torch
from torch.nn import functional as F

import experiment as e
import report


def transition(v, w, drive, recovery, sig, barrier, cells, dt=.5):
    """Vectorized version of projection.project, with drift allowed to depend on v."""
    d = barrier[..., None]-v
    mu = drive[..., None]-recovery[..., None]*v
    m = v+mu*dt
    s = sig[..., None]*math.sqrt(dt)
    edges = barrier[..., None]-np.linspace(8 if cells > 1 else 0, 0, max(1, cells))*sig[..., None]
    z = (edges[..., None, :]-m[..., None])/s[..., None]
    r = z-2*(d/s)[..., None]
    logmult = (2*mu*d/sig[..., None]**2)[..., None]
    if np.any(d < -1e-10):
        raise ArithmeticError('point outside support')
    image = np.exp(logmult+log_ndtr(r))
    diff = ndtr(z)-image
    phidiff = (np.exp(-.5*z*z)-np.exp(logmult-.5*r*r))/math.sqrt(2*math.pi)
    first = m[..., None]*diff-2*d[..., None]*image-s[..., None]*phidiff
    H = (w[..., None]*diff).sum(-2)
    J = (w[..., None]*first).sum(-2)
    event = np.clip(1-H[..., -1], 0., 1.)
    if cells == 0:
        return J, np.ones_like(J), event
    masses = np.diff(H, axis=-1, prepend=0.)
    moments = np.diff(J, axis=-1, prepend=0.)
    masses[masses < 1e-12] = 0.
    nodes = np.divide(moments, masses, out=np.zeros_like(moments), where=masses > 0.)
    v = np.concatenate([nodes, np.zeros_like(nodes[..., :1])], -1)
    w = np.concatenate([masses, event[..., None]], -1)
    if (np.max(np.abs(w.sum(-1)-1)) > 1e-9 or
            np.max(np.abs((w*v).sum(-1)-J[..., -1])) > 1e-8):
        raise ArithmeticError('compression failed to preserve mass and first moment')
    return v, w, event


@torch.no_grad()
def projected(net, x, cells):
    """Separate marginal laws for v. Other states use the same deterministic mean event."""
    assert net.read == 'mean' and not net.separate and net.core.mode == 'hepta'
    b, n, t, _ = x.shape
    marker = x.new_zeros(b, n, t, 1)
    marker[:, :, 0] = 1
    u = net.encoder(torch.cat((x, marker), -1)).reshape(b, n*t, e.WIDTH)
    core = net.core
    sig = (F.softplus(core.diffusion)+1e-4).numpy().astype(float)
    barrier = (F.softplus(core.boundary)+1e-4).numpy().astype(float)
    c = a = e0 = torch.zeros_like(u[:, 0])
    v = np.zeros((b, e.WIDTH, 1))
    w = np.ones_like(v)
    span = []
    for j, inp in enumerate(u.unbind(1)):
        signal = core.norm(inp)
        recover, regen = core.gates(torch.cat((signal, c), -1)).sigmoid().chunk(2, -1)
        drive = core.bias+core.drift(signal).tanh()+F.softplus(core.regeneration)*regen*e0-a
        rate = F.softplus(core.recovery)*recover
        v, w, event = transition(v, w, drive.numpy(), rate.numpy(), sig, barrier, cells)
        e0 = torch.from_numpy(event).to(c.dtype)
        a = a*torch.exp(-F.softplus(core.decay)*.5)+F.softplus(core.adaptation)*e0
        candidate = (core.cin(signal)+core.cs(c)).tanh()
        write = 1-(1-e0)*torch.exp(-F.softplus(core.rate)*.5)
        c = (1-write)*c+write*candidate
        span.append(inp+core.out(c))
    return net.head(torch.stack(span, 1).reshape(b, n, t, e.WIDTH).mean(2))


def evaluate(net, tensors, recorded):
    _, _, x, y = tensors
    net.eval()
    result = {}
    with torch.no_grad():
        logits = net(x)
        standard = logits.argmax(-1)
        assert standard.tolist() == recorded['predictions']
        for k in (0, 1, 8, 16):
            start = time.perf_counter()
            z = projected(net, x, k)
            elapsed = time.perf_counter()-start
            pred = z.argmax(-1)
            if k == 0:
                torch.testing.assert_close(z, logits, rtol=1e-4, atol=1e-4)
                assert torch.equal(pred, standard)
            result[str(k)] = dict(e.metrics(pred, y), changed=int((pred != standard).sum()),
                                  max_logit_delta=float((z-logits).abs().max()),
                                  nll=float(F.cross_entropy(z.flatten(0, 1), y.flatten())),
                                  inference_s=elapsed)
        net.core.mode = 'ordinary'
        z = net(x)
        pred = z.argmax(-1)
        result['swap'] = dict(e.metrics(pred, y), changed=int((pred != standard).sum()),
                              nll=float(F.cross_entropy(z.flatten(0, 1), y.flatten())))
        net.core.mode = 'hepta'
    return result


def run(wheel):
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    torch.set_num_interop_threads(1)
    tensors, split = e.prepare(wheel, True)
    primary = report.read('primary')
    assert split == primary['split']
    output = Path(__file__).with_name('frozen.json')
    rows = {}
    for seed in e.SEEDS:
        net, _, _ = e.fit(tensors, 'hepta', seed, 180, read='mean')
        row = evaluate(net, tensors, primary['models']['hepta'][str(seed)])
        print(seed, [(k, s['joint'], s['changed']) for k, s in row.items()], flush=True)
        rows[str(seed)] = row
        output.write_text(json.dumps(rows, separators=(',', ':'), allow_nan=False)+'\n')


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('wheel', type=Path)
    run(parser.parse_args().wheel)
