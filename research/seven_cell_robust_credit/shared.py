"""HIA-and-integer selection for a *shared* budget of changed A labels."""
import csv
import ctypes
from hashlib import sha1
from itertools import product
import json
from pathlib import Path
import sys

import numpy as np

from circuit import Circuit, HERE, digest, encode
from evaluate import MAX, gain, require
from factorial import stats
from labels import NAMES, fit, relabel
from paid import write

SOURCES = (
    ("DAAG/leafshape", "e0fecc75040476f4da753f5779af3a5962027e3f", "location", 1, 4),
    ("Stat2Data/Hawks", "7f98898aaad92340aafb321d7235e4adcc947125", "Species", 10, 15),
    ("openintro/cars04", "1f4609d0bbc2b5916697c22431c050f3729c34dc", "suv", 11, 20),
    ("modeldata/bivariate_train", "de355f89283eef69715a625e570739652564b301", "Class", 1, 3),
)
FIELDS = (*NAMES, "shared")
PRICES = (0, 16, 32)
FIELD = 1 << 17


def source(folder, i):
    name, oid, target, lo, hi = SOURCES[i]
    raw = (folder/(name+".csv")).read_bytes()
    require(sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest() == oid, "source")
    header, *rows = csv.reader(raw.decode().splitlines())
    j = header.index(target)
    keep = [row for row in rows if all(v not in ("", "NA") for v in row[lo:hi]+[row[j]])]
    x = np.array([row[lo:hi] for row in keep], dtype=float)
    y = np.unique([row[j] for row in keep], return_inverse=True)[1]
    require(np.isfinite(x).all() and not lo <= j < hi, "input")
    return x, y, dict(target=target, n=len(y), removed=len(rows)-len(y), columns=header[lo:hi],
                      levels=int(1+max(y)), sha256=digest(folder/(name+".csv")))


def split(x, y, i, seed, future):
    r, a, b = (len(y)*f//100 for f in (40, 65, 80))
    rng = np.random.default_rng(858450+100*i+seed)
    rows = rng.permutation(len(y))
    if not future:
        rows = rows[:b]
    col = rng.permutation(x.shape[1])
    values = x[rows][:, col]
    v = values-values[:r].min(0)
    span = v[:r].max(0)
    scaled = np.divide(v, span, out=np.zeros_like(v), where=span>0)
    z = np.floor(0.5+255*np.clip(scaled, 0, 1)).astype(np.uint8)
    return z, y[rows], r, a, b


def load(lib):
    api = ctypes.CDLL(str(lib.resolve())).shared_credit
    api.argtypes = [ctypes.c_uint64]*5
    api.restype = ctypes.c_uint64
    return api


def evidence(n, w, l, d, old):
    p, q = (l, w) if old else (w, l)
    return 16*(p-q)+(2*old-1)*n, p, d-p-q


def terms(row):
    u, p, z = row
    return [max(0, u-32*p-16*z), max(0, u-16*p), max(0, u)]


def validate(op):
    tested = 0
    for n in [*range(20), 64, 127, 4095, 4096]:
        vals = list(range(n+1)) if n < 20 else [0, 1, n//2, n-1, n]
        for w, l, d, b in product(vals, vals, vals, [0, 1]):
            if w+l > d:
                continue
            inputs = n, w, l, d, b
            expected = sum(v*(FIELD**j) for j, v in enumerate(terms(evidence(*inputs))))
            require(expected == op(*inputs), "edge")
            tested += 1
    invalid = [(4097, 0, 0, 0, 0), (1, 1, 1, 1, 0), (1, 1, 0, 0, 0),
               (1, 0, 0, 2, 1), (0, 0, 0, 0, 2)]
    invalid += [tuple(MAX if j == k else 0 for j in range(5)) for k in range(5)]
    for args in invalid:
        require(op(*args) == MAX, "refusal")
    return [tested, len(invalid)]


def robust(rows, flip, k):
    score = 0
    damages = []
    for g, (u, p, z) in enumerate(rows):
        if flip>>g & 1:
            score += u
            damages.extend([32]*p+[16]*z)
    return score-sum(sorted(damages, reverse=True)[:k])


def optimal(packed, k):
    totals = [-k*price for price in PRICES]
    offers = [0, 0, 0]
    for g, val in enumerate(packed):
        require(0 <= val < FIELD**3, "invalid return")
        for j in range(3):
            inc = val>>(17*j) & (FIELD-1)
            totals[j] += inc
            if inc:
                offers[j] |= 1<<g
    best = max(range(3), key=totals.__getitem__)
    return (offers[best] if totals[best] > 0 else 0), totals[best], PRICES[best]


def choose(api, op, ab, tables):
    a, b = ab
    selected, proposed = fit(a, b, relabel)
    original = api.select(*tables)
    require(original == [selected[0], proposed[-1], selected[-1]], "old policy")
    parent = selected[0]
    parts, packed = [], []
    for i, (n, w, l, _, d) in enumerate(a.tolist()):
        inputs = n, w, l, d, parent>>i & 1
        row = evidence(*inputs)
        val = op(*inputs)
        require(val == sum(v*(FIELD**j) for j, v in enumerate(terms(row))), "HIA")
        parts.append(row)
        packed.append(val)
    flips, guaranteed, price = optimal(packed, 1)
    require(guaranteed == robust(parts, flips, 1) >= robust(parts, parent ^ proposed[-1], 1)
            and guaranteed >= 0, "guaranteed value")
    require(not flips & ~parent or price == 32, "unavailable action")
    proposal = parent ^ flips
    adopted = api.call("verify", parent, api.score(tables[1], parent),
                       proposal, api.score(tables[1], proposal))
    btab = b[:, :4].tolist()
    require(adopted == (proposal if gain(btab, proposal)>gain(btab, parent) else parent), "B")
    # Nonpositive groups can be dropped without decreasing the worst-case score.
    audit = [row for row in parts if row[0] > 0]
    return dict(masks=selected+[adopted], shadow=[proposed[-1], proposal], value=guaranteed,
                label_value=robust(parts, parent ^ proposed[-1], 1), price=price), audit


def freeze(folder, libs, lib, lock, inputs):
    api, op = Circuit(libs), load(lib)
    meta, rows, audit = {}, [], []
    for i, (name, *_) in enumerate(SOURCES):
        x, y, meta[name] = source(folder, i)
        for seed in range(32):
            data = split(x, y, i, seed, False)
            for metric in range(2):
                packed, counts, _ = stats(api, data, metric)
                require(not np.any(counts[2]), "C leak")
                row, active = choose(api, op, counts[:2], packed[:2])
                rows.append(row)
                audit.append(active)
    write(inputs, encode(audit))
    write(lock, encode(dict(rows=rows, native=api.libs, kernel=digest(lib))))
    return dict(files=meta, selection=digest(lock), audit=digest(inputs), tasks=len(rows),
                max_active=max(map(len, audit)), subsets=sum(2**len(a) for a in audit),
                price_counts=[sum(r["price"] == p for r in rows) for p in PRICES],
                source=digest(Path(__file__)), program=digest(HERE/"shared_credit.hepta"),
                checks=validate(op), kernel=digest(lib), native=api.libs,
                shared_strict=sum(r["value"] > r["label_value"] for r in rows),
                total_guarantees=[sum(r[name] for r in rows) for name in ("label_value","value")])


def compare(parent, candidate, count, prefix):
    add, drop = candidate & ~parent, parent & ~candidate
    return {prefix+key: v for key, v in dict(
        changed=int(parent != candidate), raised=add.bit_count(), lowered=drop.bit_count(),
        added=sum(n for g, n in enumerate(count) if add>>g & 1),
        cancelled=sum(n for g, n in enumerate(count) if drop>>g & 1)).items()}


def score(folder, libs, lib, lock, record):
    pin = json.loads(record.read_bytes())
    require(digest(lock) == pin["selection"] and digest(lib) == pin["kernel"]
            and digest(Path(__file__)) == pin["source"], "lock")
    frozen = json.loads(lock.read_bytes())
    api, op = Circuit(libs), load(lib)
    require(api.libs == frozen["native"] == pin["native"] and pin["kernel"] == frozen["kernel"],
            "kernels")
    panels, changes = {}, {}
    overall = np.zeros((len(FIELDS), 4), dtype=np.int64)
    for i, (name, *_) in enumerate(SOURCES):
        x, y, meta = source(folder, i)
        require(meta == pin["files"][name], "data")
        for metric in range(2):
            totals, nrows = np.zeros_like(overall), 0
            for seed in range(32):
                packed, counts, width = stats(api, split(x, y, i, seed, True), metric)
                row = frozen["rows"][64*i+2*seed+metric]
                require(choose(api, op, counts[:2], packed[:2])[0] == row, "frozen")
                n, w, l, h, _ = counts[2].T
                nrows += int(sum(n))
                masks = row["masks"]
                for idx, mask in enumerate(masks):
                    decisions = (mask>>np.arange(32)) & 1
                    reads = decisions@n
                    correct = h.sum()+decisions@(w-l)
                    totals[idx] += [correct, reads, 16*correct-reads, width*reads]
                for key, p, q in (("label_offer", masks[0], row["shadow"][0]),
                                  ("shared_offer", masks[0], row["shadow"][1]),
                                  ("label", masks[0], masks[-2]), ("shared", masks[0], masks[-1]),
                                  ("shared_vs_label", masks[-2], masks[-1])):
                    for k, val in compare(p, q, n.tolist(), key+"_").items():
                        changes[k] = changes.get(k, 0)+val
            overall += totals
            panels[name+("_l1", "_l2")[metric]] = dict(
                rows=nrows, values=dict(zip(FIELDS, totals.tolist(), strict=True)),
                margin=int(totals[-1, 2]-max(totals[:-1, 2])))
    return dict(selection=pin["selection"], fields=["correct","reads","net","estimated_bytes"],
                overall=dict(zip(FIELDS, overall.tolist(), strict=True)), changes=changes, panels=panels,
                passed=sum(r["margin"] > 0 for r in panels.values()),
                rows=sum(r["rows"] for r in panels.values()))


if __name__ == "__main__":
    fn = {"freeze": freeze, "score": score}[sys.argv[1]]
    print(json.dumps(fn(*map(Path, sys.argv[2:])), sort_keys=True, indent=2))
