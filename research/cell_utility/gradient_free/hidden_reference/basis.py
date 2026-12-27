"""Immutable assignment and fit-only recalibration, with no access to test inputs."""
from dataclasses import dataclass
import json
from time import perf_counter_ns

import numpy as np
from sklearn.preprocessing import normalize

import hybrid as h
from .. import clinc as c
from ..hidden_federated import study as history
from ..hidden_transfer import corpus
from ..hidden_kernel import calibrate as cal, kernel as k
from ..hidden_packed import codec as q
from ..hidden_shares import shares as s

PUBLIC = 4
WIDTHS = (48, 96, 144)
FACTORS = (.25, 1.)
RIDGES = (.1, 1., 10.)


class Data:
    """Use the previous fixed task universe. No full-data feature fitting here."""
    def __init__(self, repo):
        identity = json.loads((history.HISTORY/"freeze.json").read_bytes())["identity"]
        raw = corpus.read(repo, "train")
        rows, _ = corpus.parse(raw)
        self.labels, self.held, split = corpus.partition(rows)
        if c.digest(raw) != identity["raw_sha256"] or split != identity["split"]:
            raise ValueError("different assignment data")
        selected = corpus.select(rows, self.labels, self.held, False)
        self.text = [sentence for sentence, _ in selected]
        by_key = {}
        for sentence, task in selected:
            by_key.setdefault(task, []).append(sentence)
        first = [min((t for t in by_key if self.labels[t] == i),
                     key=lambda t: (-len(by_key[t]), t)) for i in range(10)]
        self.order = first+sorted(set(by_key)-set(first), key=c.key)
        self.x = {i: by_key[t] for i, t in enumerate(self.order)}
        self.domains = {i: self.labels[t] for i, t in enumerate(self.order)}
        if len(self.x) != 27 or len(selected) != 6076:
            raise ValueError("wrong task universe")

    def texts(self, task, rows):
        return [self.x[task][i] for i in rows]


def split(sizes, seed):
    by_source = {}
    for t, n in sizes.items():
        candidates = np.arange(n)
        if t < 10:
            first = sorted(range(n), key=lambda i: c.digest(f"public-reference/v1/{t}/{i}".encode()))
            by_source[t, PUBLIC] = tuple(sorted(first[:n//2]))
            candidates = np.array(sorted(first[n//2:]))
        shuffled = np.random.default_rng([seed, t, 24001]).permutation(candidates)
        for m, ids in enumerate(np.array_split(shuffled, 4)):
            if len(ids) < 8:
                raise ValueError("under-supported share")
            by_source[t, m] = tuple(sorted(map(int, ids)))
    return by_source


def phases(sizes, seed):
    manifest = split(sizes, seed)
    target = min(range(10), key=lambda i: (-sizes[i], i))
    yield manifest
    manifest = manifest.copy()
    manifest[target, 0] = manifest[target, 0][1:]
    if len(manifest[target, 0]) < 8:
        raise ValueError("partial removal below the support threshold")
    yield manifest
    for participant in (0, 2):
        manifest = {key: v for key, v in manifest.items() if key[1] != participant}
        yield manifest


def reference(manifest, public):
    return {t: tuple(sorted(i for (task, m), rows in manifest.items()
                            if task == t and (not public or m == PUBLIC) for i in rows))
            for t in range(10)}


def geometry(state):
    vectors, _, svd, mu, sd = state
    names = tuple(vectors.get_feature_names_out())
    idf = np.concatenate([v.idf_ for _, v in vectors.transformer_list])
    arrays = idf, svd.components_, mu, sd
    payload = c.canonical(names)+b"".join(v.tobytes() for v in arrays)
    return c.digest(payload), len(payload), names


def select(x, t, sizes, held, u, sigma):
    candidates, cache = [], {}
    for m in WIDTHS:
        packet = q.center_packet(k.dictionary(u, m))
        for factor in FACTORS:
            # The codec's default ridge does not participate in feature construction.
            cfg = q.Config(m, 12, sigma*factor, .1)
            mapping = q.Map.restore(cfg, packet)
            z = mapping.transform(x)
            total = np.zeros(cfg.n, np.int64)
            right = np.zeros((cfg.d, 10), np.int64)
            i, j = np.triu_indices(cfg.d)
            for task in range(10):
                part = z[(t == task) & ~held]
                raw = s.compact(q.encode(part, task, cfg), cfg, len(part))
                g = s.contribution(raw, cfg, len(part))
                weighted = s.weighted(g, sizes[task])
                total += weighted
                right[:, task] = weighted[j == cfg.d-1]
            gram = np.zeros((cfg.d, cfg.d))
            gram[i, j] = gram[j, i] = total.astype(float)*2.**-32
            for ridge in RIDGES:
                b = np.linalg.solve(gram+ridge*np.eye(cfg.d), right.astype(float)*2.**-32)
                pred = (z[held] @ b).argmax(axis=1)
                macro = np.mean([(pred[t[held] == cls] == cls).mean() for cls in range(10)])
                candidates.append(dict(m=m, factor=factor, ridge=ridge, macro=float(macro)))
            cache[m, factor] = mapping, packet
    winner = max(range(len(candidates)), key=lambda i: candidates[i]["macro"])
    best = candidates[winner]
    mapping, packed = cache[best["m"], best["factor"]]
    return candidates, winner, mapping, packed


@dataclass
class Basis:
    state: tuple
    mapping: q.Map
    ridge: float
    identity: str
    manifest_key: str
    names: tuple
    report: dict

    def project(self, texts):
        vectors, _, svd, mu, sd = self.state
        x = normalize(vectors.transform(texts))
        return h.augment((svd.transform(x)-mu)/sd)


def fit(data, rows):
    start = perf_counter_ns()
    sizes = [len(rows[i]) for i in range(10)]
    texts = [sentence for i in range(10) for sentence in data.texts(i, rows[i])]
    t = np.repeat(np.arange(10), sizes)
    state, x = c.fit_features(texts, np.eye(10)[t])
    checksum, projected, names = geometry(state)
    fit_ms = cal.duration(start)
    mark = perf_counter_ns()
    u = k.unit(x[:, :-1])
    sigma = k.median_sq(u)
    held = np.array([cal.validation(sentence) for sentence in texts])
    held_count = np.bincount(t[held], minlength=10)
    if (held_count == 0).any() or (np.array(sizes)-held_count < 8).any():
        raise ValueError("insufficient calibration support")
    candidates, winner, mapping, packet = select(x, t, sizes, held, u, sigma)
    best = candidates[winner]
    identity = c.digest(c.canonical([checksum, best["ridge"], mapping.cfg.sigma2])+packet)
    metadata = dict(rows=len(texts), held=int(held.sum()), width=best["m"], ridge=best["ridge"],
                    factor=best["factor"], sigma2=mapping.cfg.sigma2, candidates=candidates,
                    winner=winner, vocabulary=len(names), representation_bytes=projected,
                    kernel_bytes=len(packet)+q.CONFIG.size, head_bytes=mapping.cfg.d*10*8,
                    reference_utf8=sum(len(a.encode()) for a in texts),
                    fit_ms=fit_ms, calibrate_ms=cal.duration(mark), total_ms=cal.duration(start))
    return Basis(state, mapping, best["ridge"], identity, c.digest(c.canonical(rows)), names, metadata)
