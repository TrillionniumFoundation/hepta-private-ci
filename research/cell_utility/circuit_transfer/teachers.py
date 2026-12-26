"""Public replay, typed-entity split and unit-weight Cell statistics."""
from collections import defaultdict
from dataclasses import dataclass
from fractions import Fraction
from hashlib import sha1
import json
from pathlib import Path
import sys

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import moments
import overlap
import prefix

NAMES = ("claude", "gpt", "mini", "o4")
PREFIX = ("claude-3-", "gpt-4.1-2025", "gpt-4.1-mini-", "o4-mini-")
SOURCES = json.loads((HERE/"sources.json").read_bytes())["objects"]


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def load(folder, domain, teacher):
    name = PREFIX[NAMES.index(teacher)]
    entry, = [e for e in SOURCES if e["name"].startswith(name) and f"_{domain}_" in e["name"]]
    raw = (Path(folder)/entry["name"]).read_bytes()
    require(len(raw) == entry["bytes"] and sha1(b"blob %d\0" % len(raw)+raw).hexdigest()
            == entry["git_blob"], "archive identity")
    episodes = json.loads(raw)["simulations"]
    tasks = sorted({prefix.task_root(domain, e["task_id"]) for e in episodes})
    overlap.check_trials(domain, tasks, episodes)
    return tasks, episodes


@dataclass
class Study:
    domain: str
    blocks: tuple
    cluster: dict
    data: dict
    counts: dict

    @property
    def actions(self):
        return len(prefix.ACTIONS[self.domain])

    def collect(self, name, split, successful=False):
        return [s for k in self.blocks[split] for s in self.data[name][k]
                if not successful or s.success]


def prepare(folder, domain):
    entities, data, counts = defaultdict(set), {}, {}
    reference = None
    for name in NAMES:
        tasks, episodes = load(folder, domain, name)
        if reference is None:
            reference = tasks
        require(tasks == reference, "different tasks")
        data[name] = defaultdict(list)
        samples = set()
        successes = 0
        for ep in episodes:
            task = prefix.task_root(domain, ep["task_id"])
            entities[task].update(overlap.identifiers(domain, ep))
            successes += int(ep["reward_info"]["reward"] == 1)
            for step in prefix.project(domain, name, ep):
                require(step.sample not in samples and len(step.x) == 64, "projection")
                samples.add(step.sample)
                data[name][task].append(step)
        require(all(data[name][k] for k in tasks), "unscorable task")
        counts[name] = {"episodes": len(episodes), "successes": successes, "positions": len(samples)}
    root = overlap.components(entities, reference)
    names = sorted(set(root.values()), key=lambda c: min(k for k in reference if root[k] == c))
    n = len(names)
    cluster = {k: names.index(root[k]) for k in reference}
    chunks = (range(0, 3*n//5), range(3*n//5, 4*n//5), range(4*n//5, n))
    blocks = tuple([k for k in reference if cluster[k] in r] for r in chunks)
    require(all(blocks), "insufficient independent components")
    cuts = [set().union(*(entities[k] for k in block)) for block in blocks]
    require(all(not a & b for i, a in enumerate(cuts) for b in cuts[i+1:]), "entity crossing")
    counts.update(tasks=list(map(len, blocks)), components=list(map(len, chunks)),
                  largest_component=max(list(cluster.values()).count(k) for k in range(n)))
    return Study(domain, blocks, cluster, data, counts)


def matching(banks):
    """Same task, role and position budget across teachers. No resampling."""
    names = list(banks)
    require(len(names) == 3, "must hold out one teacher")
    pools = {name: defaultdict(list) for name in names}
    for name, rows in banks.items():
        for row in rows:
            require(row.teacher == name and row.success, "invalid source")
            pools[name][row.source, row.x[0]].append(row)
    common = set.intersection(*(set(p) for p in pools.values()))
    out = {k: [] for k in (*names, "mix")}
    for key in sorted(common):
        n = min(len(p[key]) for p in pools.values())//3
        for name in names:
            group = sorted(pools[name][key], key=lambda s: s.sample)
            out[name].extend(group[:3*n])
            out["mix"].extend(group[:n])
    require(len({len(v) for v in out.values()}) == 1, "quota")
    return out


@dataclass
class Sums:
    samples: frozenset
    g: np.ndarray
    h: np.ndarray

    def plus(self, other):
        require(not self.samples.intersection(other.samples), "duplicate samples")
        require(self.h.shape == other.h.shape, "action shape")
        require(len(self.samples) + len(other.samples) <= 65536, "row capacity")
        return Sums(self.samples | other.samples, self.g+other.g, self.h+other.h)


def summarize(rows, actions):
    ids = frozenset(s.sample for s in rows)
    require(len(ids) == len(rows) <= 65536, "duplicate or excess rows")
    require(1 <= actions <= 16 and all(s.success and 0 <= s.y < actions and len(s.x) == 64
                                     for s in rows), "invalid readout row")
    if not rows:
        return Sums(ids, np.zeros((65, 65), np.int64), np.zeros((65, actions), np.int64))
    x, y = moments.matrix(rows, actions)
    require(x.shape[1] == 65 and np.all((x == 0) | (x == 1)), "feature contract")
    return Sums(ids, x.T@x, x.T@y)


def block(rows, actions):
    require(all(len(s.x) == 64 and s.x[0] in (0, 1) for s in rows), "role")
    return tuple(summarize([s for s in rows if s.x[0] == role], actions) for role in (0, 1))


def combine(banks, names, actions):
    pair = block([], actions)
    for name in names:
        pair = tuple(old.plus(new) for old, new in zip(pair, banks[name], strict=True))
    require(not pair[0].samples.intersection(pair[1].samples), "cross-role duplicate")
    return pair


def weights(stats):
    require(len(stats.samples) <= 65536, "row capacity")
    w = np.rint(moments.solve(stats.g, stats.h)*prefix.Q).astype(np.int64)
    require(np.max(abs(w)) <= 8*prefix.Q, "parameter range")
    return w


def train(pair, separate=False):
    if separate:
        return tuple(weights(v) for v in pair)
    w = weights(pair[0].plus(pair[1]))
    return (w, w)


def predict(steps, heads):
    x, _ = moments.matrix(steps, heads[0].shape[1])
    y = np.array([s.y for s in steps])
    result = np.empty(len(y), dtype=np.int64)
    for r in (0, 1):
        mask = x[:, 0] == r
        scores = x[mask]@heads[r]
        require(not scores.size or np.max(abs(scores)) <= 8*prefix.Q, "logit range")
        result[mask] = scores.argmax(axis=1)
    return result, y, x[:, 0]


def metric(study, steps, predictions, *, role=None, tools=False):
    require(len(steps) == len(predictions), "coverage")
    tasks = defaultdict(list)
    for s, p in zip(steps, predictions, strict=True):
        if tools and s.y == 0:
            continue
        tasks[s.source].append(int(s.y == p and (role is None or s.x[0] == role)))
    require(bool(tasks), "no observed positions")
    grouped = defaultdict(list)
    for k, seq in tasks.items():
        grouped[study.cluster[k]].append(Fraction(sum(seq), len(seq)))
    return {g: sum(values)/len(values) for g, values in sorted(grouped.items())}


def mean(values):
    return sum(values.values(), Fraction(0))/len(values)
