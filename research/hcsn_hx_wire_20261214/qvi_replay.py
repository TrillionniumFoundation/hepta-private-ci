"""Independent NumPy replay of pinned HCSNQ001 fixtures and inference interventions.

No Rust calls and no training. Frozen Torch predictions are used for comparisons
only after prediction. See PRIOR.md for data provenance and interpretation.
"""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import struct

import numpy as np


BASE = "7f467abbd6d64bf4c939010d2f0863499f3fd09c"
PINS = {
    "trained_raw.hcsnq": "143327a76405958b17ccf3ea6f7c3db50b5f4f9efca4c7f339104562a7b39299",
    "trained_anchored_folded.hcsnq": "0ceae27ca0dab28d059612fc88d395475e543f349c71c4122eafb3f1204e3f26",
    "trained_raw.torch_logits.bin": "fd39bbf532769494bf90e38c403e59051c1e5b54415d508e361f314def079505",
    "trained_anchored_folded.torch_logits.bin": "8572e98e2d0d3eb1fa79b4421b91ac9fbd926018ee5b30cc78415d5621c352cc",
    "development_inputs.bin": "ea7433fb6da645255eabed3b2ef3540fdb44fcc0e01ddad47335bb6cbd8430d6",
}
MU, SIGMA, R, RESET = -.5, .25, .5, .2
SPACING, TAU, DT = .05, .1, .0125
LOW, SPAN, RATE = -.45, .4, 1.5
CELLS, ACTIVE, AGE, COUNT = 8, 40, 8, 1495


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def load(folder, name):
    body = (folder/name).read_bytes()
    require(sha256(body).hexdigest() == PINS[name], "fixture hash " + name)
    return body


def deposit(boundary):
    """Nonnegative cardinal B3 in distances measured from the new wall."""
    center = (RESET-boundary)/SPACING - .5
    base = np.floor(center).astype(int)
    shift = center-base
    weights = np.stack([
        (1-shift)**3, 4-6*shift**2+3*shift**3,
        1+3*shift+3*shift**2-3*shift**3, shift**3
    ], axis=-1)
    return base[..., None]+np.arange(-1, 3), weights/weights.sum(axis=-1, keepdims=True)


def boundary(v):
    return LOW + SPAN*.5*(1+np.tanh(v/2))


def run(p, x, mode):
    """Vectorized finite-volume update, explicit absorption and 8-step delay."""
    b = np.broadcast_to(boundary(p[68:76]), (len(x), CELLS)).copy()
    start = b.copy()
    law = np.zeros((*b.shape, ACTIVE))
    row, col = np.indices(b.shape)
    scatter = (row[..., None], col[..., None])
    indices, weights = deposit(b)
    law[(*scatter, indices)] = weights
    age = np.zeros((*b.shape, AGE))
    outside, events = np.zeros_like(b), np.zeros_like(b)
    k = 2*R / (np.sqrt(MU**2 + 2*R*SIGMA**2) - MU)
    scale = 1/(R*k)
    phi = lambda d: scale * (k*d + np.expm1(-k*d))
    psi = lambda d: 1 - np.expm1(-k*d)**2
    dist = (np.arange(ACTIVE)+.5)*SPACING
    calls = phi(dist)/phi(2.)
    risks = psi(dist)
    decay = np.exp(-R*TAU)
    waiting = np.exp(-R*DT*(np.arange(AGE)+.5))
    gain = np.logaddexp(0., p[28:44]).reshape(8, 2)
    kill = SIGMA**2/SPACING**2
    mass_err = 0.
    trail = []
    for tick in range(80):
        gap = RESET-b
        intervention = (b+SIGMA**2*k/(2*R))/R
        future = age@waiting
        call = (law@calls + (future*(intervention+phi(gap))
                - age.sum(axis=2)*intervention)/phi(2.))
        risk = (law@risks + future*psi(gap))*(1-decay)/(1-decay*psi(gap))
        norm = 2*(b-LOW)/SPAN - 1
        value = p[20:28] + norm*p[44:52]
        if mode != "zero_call":
            value -= call*gain[:, 0]
        if mode != "zero_risk":
            value += risk*gain[:, 1]
        value[:, :4] += x[:, tick//10] @ p[:20].reshape(4, 5).T
        message = (2*(start-LOW)/SPAN-1)[:, :4] if mode == "frozen_wire" else norm[:, :4]
        value[:, 4:] += message @ p[52:68].reshape(4, 4).T
        velocity = RATE*(boundary(value)-b)
        b += DT*velocity
        drift = (MU-velocity)/SPACING
        left, right = (kill-drift)/2, (kill+drift)/2
        old = law
        law = old*(1-DT*kill)
        law[..., 1:] += old[..., :-1]*(DT*right[..., None])
        law[..., :-1] += old[..., 1:]*(DT*left[..., None])
        law[..., 0] -= DT*right*old[..., 0]
        law[..., -1] -= DT*left*old[..., -1]
        hit = DT*kill*old[..., 0]
        events += hit
        outside += DT*kill*old[..., -1]
        if mode == "absorb_release":
            outside += age[..., 0]
        else:
            indices, weights = deposit(b)
            law[(*scatter, indices)] += age[..., :1]*weights
        age = np.concatenate([age[..., 1:], hit[..., None]], axis=-1)
        err = abs(law.sum(axis=-1)+age.sum(axis=-1)+outside-1).max()
        require(err < 1e-11 and law.min() >= -1e-14, "mass conservation")
        mass_err = max(mass_err, err)
        trail.append(2*(b[:, 4:]-LOW)/SPAN-1)
    z = np.concatenate([np.mean(trail, axis=0), trail[-1]], axis=1)
    logits = z @ p[76:156].reshape(8, 10) + p[156:]
    return logits, {"maximum_mass_error": float(mass_err),
                    "mean_integrated_lower_flux_per_cell": float(events.mean()),
                    "mean_outside_mass_per_cell": float(outside.mean())}


def replay(folder):
    packet = load(folder, "development_inputs.bin")
    require(struct.unpack(">8sIII", packet[:20]) == (b"HCSNI01\0", COUNT, 8, 10), "inputs")
    x = np.frombuffer(packet[20:-COUNT], "<f4").astype(float).reshape(COUNT, 8, 5)
    labels = np.frombuffer(packet[-COUNT:], "u1")
    out = {}
    for name, n, max_tol, rms_tol in (("trained_raw", 1135, 3e-5, 4e-6),
                                      ("trained_anchored_folded", 1357, 2e-4, 3e-5)):
        weights = load(folder, name+".hcsnq")
        require(weights[:8] == b"HCSNQ001" and len(weights) == 1526, "model")
        p = np.frombuffer(weights[-166*8:], "<f8")
        variants = {}
        for intervention in ("original", "frozen_wire", "zero_call", "zero_risk", "absorb_release"):
            logits, diag = run(p, x, intervention)
            pred = np.argmax(logits, axis=1)
            diag.update(hits=int((pred == labels).sum()), n=len(x), classes=len(np.unique(pred)))
            if intervention == "original":
                golden = load(folder, name+".torch_logits.bin")
                require(struct.unpack(">8sII", golden[:16]) == (b"HCSNP01\0", COUNT, 10), "reference")
                y = np.frombuffer(golden[16:], "<f4").reshape(COUNT, 10)
                mx = np.max(abs(logits-y))
                rms = np.sqrt(np.mean((logits-y)**2))
                diff = np.count_nonzero(pred != np.argmax(y, axis=1))
                require(mx <= max_tol and rms <= rms_tol and diff == 0 and diag["hits"] == n,
                        "reference comparison")
                diag.update(max_logit_error=float(mx), rms_logit_error=float(rms),
                            argmax_disagreements=int(diff))
            if intervention == "frozen_wire":
                require(diag["classes"] == 1, "unexpected non-boundary cross-layer input")
            variants[intervention] = diag
        out[name] = variants
    return out


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fixtures", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    results = dict(base=BASE, files=PINS, numpy=np.__version__,
                   source_hash=sha256(Path(__file__).read_bytes()).hexdigest(),
                   replay=replay(args.fixtures))
    args.out.write_text(json.dumps(results, indent=2, allow_nan=False)+"\n")
