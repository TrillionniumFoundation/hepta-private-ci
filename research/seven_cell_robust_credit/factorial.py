"""Seven binary interventions. One immutable A/B policy file, then offline C scoring."""
import csv
from hashlib import sha1, sha256
import json
from math import comb
from pathlib import Path
import sys

import numpy as np

from circuit import Circuit, HERE, OFFSET, digest, encode
from evaluate import THRESHOLDS, require
from labels import NAMES, fit, relabel
from paid import neighbors, vote, write

DATA = (
    ("MASS/crabs", "f4bc07474de1ce8dcb35dc40be3b9a996420ae06", "sp", 4, 9),
    ("MASS/fgl", "a3cd9b5a2173377631362c727963ec67aa1fc8dd", "type", 1, 10),
    ("dslabs/olive", "b16903463d2445c686d61254a628013268d34458", "region", 3, 11),
    ("palmerpenguins/penguins", "6defd3e3a49c539c434c057f1b14346fbfccb7af", "species", 3, 7),
)
ROLES = ("PERC", "MEM", "PRED", "CTRL", "ACT", "VERIFY", "LEARN")
PERC, MEM, PRED, CTRL, ACT, VERIFY, LEARN = (1 << i for i in range(7))
ALL = 127
CONTROLS = NAMES[:-1]


def read(folder, i):
    name, oid, target, left, right = DATA[i]
    raw = (folder/(name+".csv")).read_bytes()
    require(sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest() == oid, "source")
    head, *rows = csv.reader(raw.decode().splitlines())
    j = head.index(target)
    keep = [r for r in rows if all(v not in ("", "NA") for v in [r[j], *r[left:right]])]
    x = np.array([r[left:right] for r in keep], dtype=float)
    y = np.unique([r[j] for r in keep], return_inverse=True)[1]
    require(np.isfinite(x).all() and left <= right and not left <= j < right, "input")
    return x, y, dict(sha256=sha256(raw).hexdigest(), n=len(y), dropped=len(rows)-len(y),
                      columns=head[left:right], target=target, classes=int(max(y)+1))


def split(x, y, i, seed, score):
    ref, a, b = (len(x)*p//100 for p in [40, 65, 80])
    rng = np.random.default_rng(758450+100*i+seed)
    rows = rng.permutation(len(x))
    if not score:
        rows = rows[:b]
    z = x[rows][:, rng.permutation(x.shape[1])]
    z = z-z[:ref].min(0)
    span = z[:ref].max(0)
    z = np.divide(z, span, out=np.zeros_like(z), where=span > 0)
    z = np.floor(np.clip(z, 0, 1)*255+0.5).astype(np.uint8)
    return z, y[rows], ref, a, b


def stats(api, data, metric):
    z, y, ref, a, b = data
    cut = z.shape[1]//2
    light, radius = neighbors(z[ref:, :cut], z[:ref, :cut], metric)
    full, _ = neighbors(z[ref:], z[:ref], metric)
    low, votes = vote(y[:ref], light)
    high, _ = vote(y[:ref], full)
    median = int(np.sort(radius[:a-ref])[(a-ref-1)//2])
    packed = [[0]*32 for _ in range(3)]
    aux = np.zeros((3, 32, 5), np.int64)
    for j, (p, q, truth) in enumerate(zip(low, high, y[ref:], strict=True)):
        t = int(j >= a-ref)+int(j >= b-ref)
        same = int(y[light[j, 0]] == p)
        g = api.call("perceive", int(votes[j]), same, int(radius[j]), median)
        require(g == 4*votes[j]+2*same+int(radius[j] > median), "perception")
        packed[t][g] = api.call("remember", packed[t][g], int(p), int(q), int(truth))
        aux[t, g] += [1, int(q == truth and p != truth), int(p == truth and q != truth),
                      int(p == truth), int(p != q)]
    for tab, rows in zip(packed, aux.tolist(), strict=True):
        for v, (n, w, l, _, d) in zip(tab, rows, strict=True):
            require(v == n+(w<<16)+(l<<32)+(d<<48), "memory")
    return packed, aux, z.shape[1]-cut


def policies(api, packed, ab):
    # This function receives A and B only. Comparing to the previous independent
    # Python rule protects the meaning of all-on, coarse and unprotected controls.
    at, bt = ab
    selected, _ = fit(at, bt, relabel)
    require(api.select(*packed)[2] == selected[-1], "joint circuit")
    gross = [OFFSET+sum(16*(w-l) for i, (_, w, l, _, _) in enumerate(at.tolist()) if m>>i & 1)
             for m in THRESHOLDS]
    net = [api.score(packed[0], m) for m in THRESHOLDS]
    table = [None]*128
    for p in range(16):
        values = net if p & PRED else gross
        best = 0
        for t in (range(1, 8) if p & CTRL else [7]):
            best = api.call("control", best, values[best], t, values[t])
        parent = THRESHOLDS[best]
        width = 1 if p & PERC else 4
        proposal = 0
        for i in range(0, 32, width):
            n, w, l, _, d = map(int, at[i:i+width].sum(0))
            if not p & MEM:
                d = n
            old = parent>>i & 1
            k = min(1, d-(w if old else l))
            v = api.call("local_credit", n, w, l, old, k)
            require(v == relabel(n, w, l, d, old, 1), "proposal")
            proposal |= v*((1 << width)-1) << i
        chosen = api.call("verify", parent, api.score(packed[1], parent),
                          proposal, api.score(packed[1], proposal))
        for higher in range(0, 128, 16):
            s = p | higher
            table[s] = parent if not s & LEARN else chosen if s & VERIFY else proposal
    for cut, name in ((0, "label"), (MEM, "blind"), (LEARN, "parent"), (PERC, "coarse")):
        require(table[ALL ^ cut] == selected[NAMES.index(name)], "control "+name)
    return table+selected[:-1]


def train(folder, libs):
    api = Circuit(libs)
    sources, masks = {}, []
    for i, (name, *_) in enumerate(DATA):
        x, y, sources[name] = read(folder, i)
        for seed in range(32):
            data = split(x, y, i, seed, False)
            for metric in (0, 1):
                packed, counts, _ = stats(api, data, metric)
                require(not counts[2].any(), "future in training")
                masks.append(policies(api, packed[:2], counts[:2]))
    return dict(sources=sources, masks=masks, calls=dict(api.calls), libraries=api.libs)


def freeze(folder, libs, target):
    payload = train(folder, libs)
    raw = encode(payload)
    write(target, raw)
    paths = ["factorial.py", "evaluate.py", "labels.py", "paid.py", "panels.py", "circuit.py"]
    return dict(software={f: digest(HERE/f) for f in paths}, sha256=digest(target),
                tasks=len(payload.pop("masks")), **payload)


def decompose(v, fixed=0):
    free = [1<<i for i in range(7) if not fixed>>i & 1]
    n = len(free)
    full = [s for s in range(128) if s & fixed == fixed]
    # n*binom(n-1,k) divides 420 for n=7, and 60 for n=6.
    unit = 420 if n == 7 else 60
    allocation, pairs = {}, {}
    for bit in free:
        name = ROLES[bit.bit_length()-1]
        total = 0
        for s in full:
            if not s & bit:
                denom = n*comb(n-1, (s ^ fixed).bit_count())
                require(unit % denom == 0, "weight")
                total += (v[s|bit]-v[s])*(unit//denom)
        allocation[name] = total
        for other in free:
            if other > bit:
                delta = [v[s|bit|other]-v[s|bit]-v[s|other]+v[s] for s in full if not s & (bit|other)]
                require(len(delta) == 2**(n-2), "interaction")
                pairs[name+"."+ROLES[other.bit_length()-1]] = sum(delta)
    require(sum(allocation.values()) == unit*(v[ALL]-v[fixed]), "efficiency")
    return dict(denominator=unit, allocation=allocation, pair_denominator=2**(n-2), pairs=pairs)


def summary(matrix):
    v = matrix[:, 2].tolist()
    base = matrix[ALL].tolist()
    controls = dict(zip(CONTROLS, v[128:], strict=True))
    for s in range(128):
        if not s & ACT:
            require(matrix[s, 0] == matrix[s|ACT, 0] and
                    v[s|ACT]-v[s] == matrix[s, 1]-matrix[s|ACT, 1], "delivery contrast")
        if not s & LEARN:
            require(v[s] == v[s ^ MEM] == v[s ^ VERIFY], "inactive branch")
    return dict(full=base, empty=matrix[0].tolist(), lazy_only=matrix[ACT].tolist(),
                controls=controls, margin=v[ALL]-max(controls.values()),
                drop={name: v[ALL]-v[ALL ^ (1<<i)] for i, name in enumerate(ROLES)},
                all_roles=decompose(v), lazy_fixed=decompose(v, ACT))


def outcome(table, policies, width):
    weights = np.array(policies, dtype=np.int64)
    used = weights[:, None] >> np.arange(32) & 1
    n, w, l, hit, _ = table.T
    eager = np.array([s < 128 and not s & ACT for s in range(len(weights))])
    correct = int(hit.sum())+used@(w-l)
    reads = np.where(eager, n.sum(), used@n)
    return np.stack([correct, reads, 16*correct-reads, width*reads], axis=1)


def score(folder, libs, target, lock):
    pins = json.loads(lock.read_bytes())
    require(all(digest(HERE/k) == v for k, v in pins["software"].items()), "program")
    require(digest(target) == pins["sha256"], "policies")
    data = json.loads(target.read_bytes())
    api = Circuit(libs)
    require(api.libs == data["libraries"] == pins["libraries"], "machine code")
    panels, sources, totals, tasks, opportunities, effects = {}, {}, [], 0, 0, 0
    for i, (name, *_) in enumerate(DATA):
        x, y, meta = read(folder, i)
        require(meta == data["sources"][name], "metadata")
        both = []
        for metric in (0, 1):
            tab = np.zeros((128+len(CONTROLS), 4), dtype=np.int64)
            rows = 0
            for seed in range(32):
                p = data["masks"][i*64+seed*2+metric]
                packed, counts, width = stats(api, split(x, y, i, seed, True), metric)
                require(p == policies(api, packed[:2], counts[:2]), "A/B drift")
                tab += outcome(counts[2], p, width)
                rows += int(counts[2, :, 0].sum())
                opportunities += int(p[ALL] != p[ALL ^ LEARN])
                effects += sum(int(n) for g, n in enumerate(counts[2, :, 0])
                               if (p[ALL] ^ p[ALL ^ LEARN]) >> g & 1)
                tasks += 1
            label = name+("_l1", "_l2")[metric]
            panels[label] = dict(rows=rows, scores=tab[:128, 2].tolist(), **summary(tab))
            both.append(tab)
        sources[name] = summary(sum(both))
        totals.append(sum(both))
    require(tasks == len(data["masks"]) == pins["tasks"] == 256, "tasks")
    return dict(sha256=digest(target), order=ROLES, fields=["hits", "reads", "net", "estimated_bytes"],
                panels=panels, sources=sources, total=summary(sum(totals)), calls=dict(api.calls),
                passed=sum(row["margin"]>0 for row in panels.values()), tasks=tasks,
                changed_policies=opportunities, changed_rows=effects,
                rows=sum(p["rows"] for p in panels.values()))


if __name__ == "__main__":
    job = {"freeze": freeze, "score": score}[sys.argv[1]]
    print(json.dumps(job(*map(Path, sys.argv[2:])), indent=2, sort_keys=True))
