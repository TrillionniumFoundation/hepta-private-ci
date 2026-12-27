"""Independent batched NumPy replay of codex-rs/hepta-neuron/src/hcsn_qvi.rs.

Valid only for the pinned development fixtures. No network, model mutation or activation.
"""
from __future__ import annotations

from hashlib import sha256
from pathlib import Path
import struct
import numpy as np
from scipy.special import expit


PINS = {
    "development_inputs.bin": "ea7433fb6da645255eabed3b2ef3540fdb44fcc0e01ddad47335bb6cbd8430d6",
    "trained_raw.hcsnq": "143327a76405958b17ccf3ea6f7c3db50b5f4f9efca4c7f339104562a7b39299",
    "trained_anchored_folded.hcsnq": "0ceae27ca0dab28d059612fc88d395475e543f349c71c4122eafb3f1204e3f26",
    "trained_raw.torch_logits.bin": "fd39bbf532769494bf90e38c403e59051c1e5b54415d508e361f314def079505",
    "trained_anchored_folded.torch_logits.bin": "8572e98e2d0d3eb1fa79b4421b91ac9fbd926018ee5b30cc78415d5621c352cc",
}
subpath = Path("codex-rs/hepta-neuron/fixtures/hcsn_qvi")


def locate(root=None):
    if root is not None:
        root = Path(root)
        return root / subpath if (root / subpath).is_dir() else root
    for parent in Path(__file__).resolve().parents:
        if (parent / subpath).is_dir():
            return parent / subpath
    raise FileNotFoundError("Use --fixtures with the repository or hcsn_qvi fixture directory.")


def checked(base, name):
    b = (base / name).read_bytes()
    if sha256(b).hexdigest() != PINS[name]:
        raise ValueError("unpinned file: " + name)
    return b


def load(base, tag):
    data = checked(base, "development_inputs.bin")
    n, t, repeats = struct.unpack_from(">III", data, 8)
    x = np.frombuffer(data, "<f4", n*t*5, 20).reshape(n, t, 5).astype(float)
    y = np.frombuffer(data, "u1", n, len(data)-n).astype(int)
    w = np.frombuffer(checked(base, tag + ".hcsnq"), "<f8", 166, 198)
    reference = np.frombuffer(checked(base, tag + ".torch_logits.bin"), "<f4", n*10, 16)
    return x, y, repeats, w, reference.reshape(n, 10)


def inject(active, boundary, released):
    u = (.2 - boundary) / .05 - .5
    base = np.floor(u).astype(np.intp)
    t = u - base
    coeff = np.stack([(1-t)**3, 3*t**3 - 6*t*t + 4, -3*t**3 + 3*t*t + 3*t + 1, t**3])
    coeff /= coeff.sum(axis=0)
    rows = np.arange(base.size)
    for shift, weight in enumerate(coeff, -1):
        active[rows, base.ravel()+shift] += (released*weight).ravel()


def replay(x, w, repeats):
    """Return all 80 normalized second-layer boundary vectors and original outputs."""
    n = len(x)
    mu, sigma, r, dx, dt = -.5, .25, .5, .05, .0125
    kill = (sigma / dx)**2
    k = (np.sqrt(mu*mu + 2*r*sigma*sigma)+mu)/(sigma*sigma)
    center = np.arange(40)*dx + dx/2
    scale = (2*k + np.expm1(-2*k))/(r*k)
    call = (k*center + np.expm1(-k*center))/(r*k*scale)
    hit = np.exp(-k*center)
    risk = hit*(2-hit)
    waits = np.exp(-r*dt*(np.arange(8)+.5))
    discount = np.exp(-r*.1)
    gains = np.logaddexp(0., w[28:44].reshape(8, 2))
    b = np.broadcast_to(-.45+.4*expit(w[68:76]), (n,8)).copy()
    active = np.zeros((8*n,40))
    age = np.zeros((8*n,8))
    escaped = np.zeros(8*n)
    inject(active, b, 1.)
    max_mass = 0.
    minimum = 0.
    trail = []
    for xt in x.transpose(1,0,2):
        external = xt @ w[:20].reshape(4,5).T
        for _ in range(repeats):
            gap = .2 - b
            h = np.exp(-k*gap)
            psi = h*(2.-h)
            amp = (1-discount)/(1-discount*psi)
            intervention = (b+sigma*sigma*k/(2*r))/r
            reset = intervention + (k*gap+np.expm1(-k*gap))/(r*k)
            waiting = (age @ waits).reshape(n,8)
            a = (active @ call).reshape(n,8)
            a += (waiting*reset-age.sum(axis=1).reshape(n,8)*intervention)/scale
            p = amp*((active @ risk).reshape(n,8)+waiting*psi)
            normalized = 5*(b+.45)-1
            drive = w[20:28] - gains[:,0]*a + gains[:,1]*p + w[44:52]*normalized
            drive[:,:4] += external
            drive[:,4:] += normalized[:,:4] @ w[52:68].reshape(4,4).T
            velocity = 1.5*(-.45 + .4*expit(drive) - b)
            b += dt*velocity
            rel = (mu-velocity.ravel())/(2*dx)
            right, left = .5*kill+rel, .5*kill-rel
            nxt = (1-dt*kill)*active
            nxt[:,0] -= dt*right*active[:,0]
            nxt[:,-1] -= dt*left*active[:,-1]
            nxt[:,1:] += (dt*right)[:,None]*active[:,:-1]
            nxt[:,:-1] += (dt*left)[:,None]*active[:,1:]
            escaped += dt*kill*active[:,-1]
            inject(nxt, b, age[:,0].reshape(n,8))
            age[:,:-1] = age[:,1:]
            age[:,-1] = dt*kill*active[:,0]
            active = nxt
            err = np.max(np.abs(active.sum(1)+age.sum(1)+escaped-1))
            max_mass = max(max_mass, float(err))
            minimum = min(minimum, float(active.min()), float(age.min()), float(escaped.min()))
            trail.append(5*(b[:,4:]+.45)-1)
    trail = np.stack(trail, axis=1)
    head = np.column_stack((trail.mean(axis=1),trail[:,-1,:]))
    logits = head @ w[76:156].reshape(8,10) + w[156:]
    if max_mass>1.e-11 or minimum < -1.e-14 or not np.all(np.isfinite(logits)):
        raise ArithmeticError("QVI replay violated the mass or positivity constraint")
    return trail, head, logits, dict(max_mass_error=max_mass, min_probability=minimum)


def compare(tag, y, logits, ref, metrics):
    delta = logits-ref
    metrics.update(max_logit_error=float(np.abs(delta).max()),
                   rms_logit_error=float(np.sqrt(np.mean(delta**2))),
                   disagreements=int(np.count_nonzero(logits.argmax(1)!=ref.argmax(1))),
                   correct=int(np.count_nonzero(logits.argmax(1)==y)), rows=len(y))
    maximum, rms, correct = ((3e-5,4e-6,1135) if tag=="trained_raw" else (2e-4,3e-5,1357))
    if (metrics["max_logit_error"] > maximum or metrics["rms_logit_error"] > rms
            or metrics["correct"] != correct or metrics["disagreements"]):
        raise ArithmeticError("mismatch with retained development predictions: " + str(metrics))
    return metrics
