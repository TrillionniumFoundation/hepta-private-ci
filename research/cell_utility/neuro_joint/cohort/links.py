"""Peer selection sees only anonymized addresses and endpoint-level summaries."""
from dataclasses import dataclass

import numpy as np
from scipy.linalg import solve

from .samples import SEED, SOURCES, check

ARMS = ("joint", "profile", "covariance", "random", "permuted", "fixed",
        "identity", "all", "local", "copies", "dedup")
PENALTY = .5


@dataclass
class Moments:
    gram: np.ndarray
    rhs: np.ndarray
    profile: np.ndarray


def summaries(ids, data):
    gram = np.empty((len(ids), 321, 321))
    rhs = np.empty((len(ids), 321))
    for idx, endpoint in enumerate(ids):
        rows = [data[i] for i in endpoint]
        x = np.vstack([u for u, _ in rows])
        y = np.concatenate([v for _, v in rows])
        w = np.concatenate([np.full(len(v), 1 / len(v)) for _, v in rows])
        z = x * w[:, None]
        gram[idx] = z.T @ x
        rhs[idx] = z.T @ y
    count = gram[:, -1, -1:]
    check(np.allclose(count, ids.shape[1], rtol=0, atol=1e-10), "dialogue weights")
    mu = gram[:, :-1, -1] / count
    cov = (rhs[:, :-1] - mu * rhs[:, -1:]) / count
    return Moments(gram, rhs, np.column_stack([mu, cov]))


def similarities(receivers, peers):
    # Four equally sized votes, regardless of vector dimension.
    center = peers.mean(axis=0)
    def unit(block):
        norm = np.linalg.norm(block, axis=1, keepdims=True)
        return block / np.where(norm == 0, 1., norm)
    def cosine(lo, hi):
        lhs = unit(receivers[:, lo:hi] - center[lo:hi])
        rhs = unit(peers[:, lo:hi] - center[lo:hi])
        return lhs @ rhs.T
    x = (cosine(0, 64) + cosine(64, 320)) / 2
    z = (cosine(320, 384) + cosine(384, 640)) / 2
    return dict(joint=(x+z)/2, profile=x, covariance=z)


def top_two(score):
    check(np.isfinite(score).all() and score.shape[1] >= 2, "similarity table")
    return np.argsort(-score, axis=1, kind="stable")[:, :2]


def connect(receivers, peers, repeat):
    n, k = len(receivers), len(peers)
    choices = {key: top_two(v) for key, v in similarities(receivers, peers).items()}
    rng = np.random.default_rng([SEED, 4, repeat, k])
    choices["random"] = np.array([rng.choice(k, 2, replace=False) for _ in range(n)])
    choices["permuted"] = rng.permutation(k)[choices["joint"]]
    choices["fixed"] = (np.arange(n)[:, None] + [1, 2]) % SOURCES
    # Deduplicating exact copies before computing the center recovers the first layer.
    base = similarities(receivers, peers[:SOURCES])["joint"]
    choices["dedup"] = top_two(base)
    # Exact replication leaves the center unchanged; use it once to avoid roundoff.
    choices["copies"] = top_two(np.tile(base, (1, k//SOURCES)))
    return choices


def known_identity(targets, providers, repeat):
    # Isolated identity-aware reference. No labels are passed to connect().
    rng = np.random.default_rng([SEED, 5, repeat, len(providers)])
    pairs = []
    for label in targets:
        same = np.flatnonzero(providers == label)
        if len(same) < 2:
            same = np.r_[same, rng.choice(np.flatnonzero(providers != label))]
        pairs.append(same[:2])
    return np.stack(pairs)


def coefficients(own, donors, n, pair=None, all_peers=False):
    if pair is None:
        group = slice(0, n if all_peers else 0)
        dg, db = donors.gram[group].sum(axis=0), donors.rhs[group].sum(axis=0)
    out = []
    for i, (gram, rhs) in enumerate(zip(own.gram, own.rhs, strict=True)):
        if pair is not None:
            j, k = pair[i]
            dg, db = donors.gram[j] + donors.gram[k], donors.rhs[j] + donors.rhs[k]
        a = gram + dg
        a.flat[::322] += PENALTY
        beta = solve(a, rhs + db, assume_a="pos", check_finite=False, overwrite_a=True)
        out.append(beta)
    return np.stack(out)


def traffic(n, arm, users=SOURCES):
    """Logical one-shot byte accounting. No indexing service or network is run."""
    dim = 321
    packet = 8 * (dim*(dim+1)//2 + dim)
    if arm == "local":
        return dict(profile_bytes=0, delivery_bytes=0, direct=0, directory=0)
    summaries = 640 if arm in ("joint", "permuted", "copies", "dedup") else (
        320 if arm in ("profile", "covariance") else 0)
    if arm == "dedup":
        n = SOURCES
    width = 8*summaries + 1 if summaries else 0
    edges = users * (n if arm == "all" else 2)
    delivery = (2 + 1 + packet)*edges
    discovery = width*users*n
    directory = delivery + (width*(users+n) + edges if width else 0)
    return dict(profile_bytes=discovery, delivery_bytes=delivery, direct=delivery+discovery,
                directory=directory)
