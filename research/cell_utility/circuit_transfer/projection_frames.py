"""Form public low-rank inputs, verify all leaf moments, route two deterministic copies."""
from base64 import b64encode
from pathlib import Path
from types import SimpleNamespace
import json
import sys

import numpy as np
import projection_device as w
from projection_select import Network, Tokens, p, tr, PROTECT, HERE
from tiny_story import PINS

SCALE = 1 << 14


def quantize(a):
    b = np.rint(a*SCALE)
    w.check(np.isfinite(b).all() and np.max(np.abs(b)) < 2**24, "Q14 overflow")
    return b.astype(np.int64)


def moments(x, y):
    g = x.T@x
    b = x.T@y
    return [int(v) for i in range(len(g)) for v in [*g[i, :i+1], *b[i]]]


def setup(m, t, raw, domain):
    study = tr.prepare(raw, domain)
    enc = p.ActionEncoder(m, t, domain, study.actions)
    pilot = [SimpleNamespace(x=tuple(int(i == j) for i in range(64)), y=0) for j in range(-1, 64)]
    _, singular, vectors = np.linalg.svd(enc.batch(pilot).x, full_matrices=False)
    basis = vectors[:w.R].T.copy()
    basis *= np.sign(basis[np.abs(basis).argmax(0), np.arange(w.R)])
    np.testing.assert_allclose(basis.T @ basis, np.eye(w.R), atol=1.e-12)
    z = quantize(p.language(m, t, PROTECT).x @ basis)
    w.check(z.shape == (345, 16), "anchors")
    c = enc.u[:-1]-enc.u[-1]
    protect = w.encode(moments(z, np.empty((len(z), 0), dtype=np.int64)), "q")
    banks = []
    for name in tr.NAMES:
        rows = sorted(study.collect(name, 0, True), key=lambda r: r.sample)[:64]
        a = enc.batch(rows)
        y = 2*np.eye(study.actions)[a.y]
        x = quantize(a.x @ basis)
        f = quantize(y[:, :-1]-y[:, -1:]-a.h @ c.T)
        banks.append((rows, x, f))
    tag = w.digest(dict(version=w.VERSION, pins=PINS, domain=domain, labels=enc.labels.tolist(),
                        basis=p.digest(basis), contrast=p.digest(c), alphabet=p.ALPHABET,
                        scale=SCALE, output=w.Q, protect=protect, ridge=1, retention=1))
    return SimpleNamespace(study=study, enc=enc, c=c, basis=basis, z=z, protect=protect,
                           banks=banks, contract=tag, singular=singular)


def plan(root, raw):
    m, t = Network(root), Tokens(root)
    return {d: setup(m, t, raw, d) for d in w.WIDTH}


def proposals(scenes):
    out = []
    for i in range(4):
        domains = {}
        for d, s in scenes.items():
            _, x, f = s.banks[i]
            rows = w.encode(np.c_[x, f].ravel().tolist(), "i")
            domains[d] = dict(contract=s.contract, rows=rows)
        out.append(dict(version=w.VERSION, mode="source", role=i, domains=domains))
    return out


def route(scenes, entries):
    w.check(len(entries) == 4, "responses")
    for i, item in enumerate(entries):
        w.check(set(item) == set(w.WIDTH), "response domains")
        for d, scene in scenes.items():
            _, x, f = scene.banks[i]
            expected = dict(role=i, n=64, contract=scene.contract, moments=w.encode(moments(x, f), "q"))
            w.check(item[d] == expected, "moment recomputation")
    out = []
    for i in range(4):
        domains = {}
        for d, s in scenes.items():
            tasks = [dict(held=h, parts=[v[d] for k, v in enumerate(entries) if k != h])
                     for h in range(4) if i in ((h+1) % 4, (h+2) % 4)]
            domains[d] = dict(contract=s.contract, protect=s.protect, jobs=tasks)
        out.append(dict(version=w.VERSION, mode="merge", role=i, domains=domains))
    return out


def source(job):
    b = (HERE/"projection_device.py").read_bytes()
    return b+b"\nprint(execute('"+b64encode(w.canonical(job))+b"'))\n"


def responses(folder, jobs):
    results = []
    for job in jobs:
        path = folder/(job["mode"]+str(job["role"])+".json")
        msg = json.loads(path.read_bytes())
        w.check(set(msg) == {"role", "request", "cpu_ns", "result"} and msg["cpu_ns"] > 0
                and msg["role"] == job["role"] and msg["request"] == w.digest(job), "request link")
        results.append(msg["result"])
    return results


def write(root, raw, folder, stage):
    folder = Path(folder)
    folder.mkdir(exist_ok=True)
    scenes = plan(root, raw)
    jobs = proposals(scenes)
    if stage == "merge":
        jobs = route(scenes, responses(folder, jobs))
    for item in jobs:
        w.check(item["mode"] == stage, "stage")
        job = source(item)
        w.check(len(job) < 1024*1024, "input")
        (folder/(stage+str(item["role"])+".py")).write_bytes(job)


if __name__ == "__main__":
    write(*sys.argv[1:])
