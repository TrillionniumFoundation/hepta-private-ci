"""Restart at the fixed projection interface. This module never reads the source corpus."""
from hashlib import sha256

import numpy as np

from ..hidden_packed import codec as q
from ..hidden_shares import shares as s
from ..hidden_row import owner


def geometry(row):
    m, sigma2, ridge, raw = row
    centers = np.frombuffer(raw, "<f8").reshape(m, q.k.D)
    cfg = q.Config(m, 12, sigma2, .1)
    return q.Map(cfg, centers), ridge


def compress(row, payload, bits, domain):
    features, _ = geometry(row)
    x = owner.decode(payload, bits)
    raw = q.encode(features.transform(x), domain, features.cfg)
    return s.compact(raw, features.cfg, len(x))


def refit(connection):
    features, ridge = geometry(connection.execute("SELECT * FROM basis").fetchone())
    cfg = features.cfg
    terms = {}
    for task, actor, count, packet in connection.execute("SELECT * FROM packet ORDER BY task,actor"):
        current = s.contribution(packet, cfg, count)
        old, rows, domain = terms.get(task, (0, 0, packet[0]))
        if packet[0] != domain or not 0 <= actor <= 4:
            raise ValueError("incompatible share")
        terms[task] = old+current, rows+count, domain
    if sorted(terms) != list(range(27)):
        raise ValueError("unknown task universe")
    total = np.zeros(cfg.n, np.int64)
    right = np.zeros((cfg.d, 10), np.int64)
    i, j = np.triu_indices(cfg.d)
    for g, n, domain in terms.values():
        weighted = s.weighted(g, n)
        total += weighted
        right[:, domain] += weighted[j == cfg.d-1]
    digest = sha256(total.tobytes()+right.tobytes())
    for task, (g, n, domain) in sorted(terms.items()):
        digest.update(s.PART.pack(task, domain, n))
        digest.update(g.tobytes())
    gram = np.empty((cfg.d, cfg.d))
    gram[i, j] = gram[j, i] = total.astype(float)*2.**-32
    b = np.linalg.solve(gram+ridge*np.eye(cfg.d), right.astype(float)*2.**-32)
    if not np.isfinite(b).all():
        raise ArithmeticError("nonfinite readout")
    return digest.hexdigest(), b.astype("<f8").tobytes()
