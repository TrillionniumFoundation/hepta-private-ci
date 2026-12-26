"""Prequential imitation on visible tau2 assistant prefixes. No external actions."""
import ast
from collections import Counter
import gzip
from hashlib import sha1, sha256
import json
import math
from pathlib import Path
import sys

import numpy as np

from partition_native import CLUSTERS, PARTS, Join
from trace_native import Native, Q, START, add
from writers import ensure

DATA = [
    [
        "25242a9374cc025c219fbd7b8eec94d48acd8ac5",
        41190190,
        "claude-3-7-sonnet-20250219_telecom_default_gpt-4.1-2025-04-14_4trials.json"
    ],
    [
        "bce33ce98057cb58d22815d328396d41bf9ef1ba",
        37463627,
        "gpt-4.1-2025-04-14_telecom_default_gpt-4.1-2025-04-14_4trials.json"
    ],
    [
        "17d091253fb096b00dfa62a1e8858cdbdae1e007",
        36801670,
        "o4-mini-2025-04-16_telecom_default_gpt-4.1-2025-04-14_4trials.json"
    ]
]
PIN = {
    "freeze.py": ("9a9906fb410200d6b08976459f0a54b3aa9f495128a062ef263b7fa5b2d3b41d",
                  ("category", "features", "project", "empty_audit")),
    "visibility.py": ("8b285a2ed9fc49c026c25939204c87eed6578ca6d3e19ac15b170101daf1d1b6",
                      ("check", "keep", "agent_view")),
}
BASE = ("overall", "role", "context", "ridge", "role_ridge", "equal")
EXPERT = BASE + PARTS
ARMS = EXPERT + ("leader15", "uniform15", "soft15", "soft21")


def projection(path):
    # Only the seven specified pure definitions from the pinned implementation.
    # No archive content is evaluated or passed to dynamic source loading.
    scope = {}
    for name, (digest, names) in PIN.items():
        raw = (path/name).read_bytes()
        ensure(sha256(raw).hexdigest() == digest, "projection source")
        tree = ast.parse(raw)
        tree.body = [d for d in tree.body if isinstance(d, ast.FunctionDef) and d.name in names]
        ensure(len(tree.body) == len(names), "definition count")
        exec(compile(tree, name, "exec"), scope)
    return scope["agent_view"], scope["project"], scope["empty_audit"]


def read(folder, record, proj):
    digest, n, path = record
    raw = (folder/path).read_bytes()
    ensure(len(raw) == n and sha1(b"blob %d\0" % n + raw).hexdigest() == digest, "archive")
    view, project, audit = proj
    tally = audit()
    groups, ids = {}, set()
    episodes = json.loads(raw)["simulations"]
    visible = view(episodes)
    dropped = sum(len(a["messages"])-len(b["messages"]) for a, b in zip(episodes, visible, strict=True))
    for ep in visible:
        key = (ep["task_id"], ep["trial"])
        ensure(key not in ids, "duplicate trial")
        ids.add(key)
        rows = list(project(ep, tally))
        tally["empty_episodes"] += int(not rows)
        groups.setdefault(key[0], []).extend(rows)
    ensure(len(groups) == 114 and ids == {(i, j) for i in groups for j in range(4)}, "roster")
    ensure(all(groups.values()) and not tally["user_invocations"], "empty task or visibility")
    return groups, dict(sha256=sha256(raw).hexdigest(), tasks=len(groups), trials=len(episodes),
                        audit=tally, dropped=dropped)


class History:
    def __init__(self):
        self.a = np.repeat((4*np.eye(65, dtype=np.int64))[None], 3, axis=0)
        self.b = np.zeros((3,65), dtype=np.int64)
        self.b[:, -1] = 2
        self.total = np.full(7, 2, dtype=np.int64)
        self.positive = np.ones(7, dtype=np.int64)

    def forecast(self, x, v):
        role = x[:, 0]
        ensure(np.array_equal(role, v//2), "context")
        w = np.stack([np.linalg.solve(a, b) for a, b in zip(self.a, self.b, strict=True)])
        z = np.rint(Q*np.clip(x@w.T, 0, 1)).astype(np.int64)
        p = np.rint(Q*self.positive/self.total).astype(np.int64)
        q, c = p[1+role], z[:, 0]
        return np.column_stack((np.full(len(x), p[0]), q, p[3+v], c, z[np.arange(len(x)), 1+role],
                                np.rint((q+c)/2).astype(np.int64)))

    def update(self, x, v, y):
        for k, mask in enumerate((np.ones(len(x), bool), v < 2, v >= 2, *(v == j for j in range(4)))):
            self.total[k] += int(mask.sum())
            self.positive[k] += int(y[mask].sum())
            if k < 3:
                self.a[k] += x[mask].T@x[mask]
                self.b[k] += x[mask].T@y[mask]
        ensure(self.total[0]-2 == self.a[0, -1, -1]-4 == self.total[3:].sum()-8, "total")


def pool(scores, panel):
    w = np.exp(-.5*(scores-scores.min()))
    ensure(np.all(w > 0), "lost expert")
    return np.rint(panel@w/w.sum()).astype(np.int64)


def forecasts(lib, join, atom, direct, history, cumulative, x):
    v = 2*x[:, 0]+x[:, 11]
    base = history.forecast(x, v)
    cache = {k:join.active(k, atom) for k in set(v.tolist())}
    fixed = []
    for i, k in enumerate(v.tolist()):
        p = {}
        for mask, state in cache[k].items():
            ensure(state == direct[mask], "union check")
            p[mask] = lib.predict(state, int(base[i, 1]), int(base[i, 3]))[0]
        fixed.append([p[CLUSTERS[j][k]] for j in PARTS])
    panel = np.column_stack((base, fixed))
    score = cumulative[len(BASE):]
    leader = int(score.argmin())
    part = panel[:, len(BASE):]
    matrix = np.column_stack((panel, part[:, leader], np.rint(part.mean(axis=1)).astype(np.int64),
                              pool(score, part), pool(cumulative, panel)))
    ensure(matrix.shape == (len(x), len(ARMS)) and matrix.min() >= 0 and matrix.max() <= Q,
           "bounded predictions")
    matrix.setflags(write=False)
    return matrix, leader, v


def run(groups, source, folder):
    lib, join = Native(folder), Join(folder)
    atom, direct = [START]*4, [START]*16
    history = History()
    leaders, rows, expected_join = [], [], 0
    cum = np.zeros(len(EXPERT))
    tp = np.zeros(len(ARMS), dtype=np.int64)
    tn = tp.copy()
    pos = 0
    digest = sha256()
    for key, records in groups.items():
        x = np.array([(*a, 1) for a, _ in records], dtype=np.int64)
        ensure(x.shape == (len(records),65) and x.max() == 1 and x.min() == 0, "features")
        obs, leader, v = forecasts(lib, join, atom, direct, history, cum, x)
        digest.update(obs.astype("<i8").tobytes())
        leaders.append(PARTS[leader])
        expected_join += 21*len(set(v.tolist()))
        # The first label access by the learning and scoring code for this task.
        y = np.array([b for _, b in records], dtype=np.int64)
        ensure(y.min() >= 0 and y.max() <= 1 and len(y)*Q**2 < 2**63, "label / overflow")
        square = ((obs-Q*y[:, None])**2).sum(axis=0)
        cum += square[:len(EXPERT)]/(Q**2*len(y))
        rows.append([sha256(str(key).encode()).hexdigest()[:16], len(y), *square.tolist()])
        pos += int(y.sum())
        tp += ((obs > Q//2) & (y[:, None] == 1)).sum(axis=0)
        tn += ((obs <= Q//2) & (y[:, None] == 0)).sum(axis=0)
        for i, k in enumerate(v.tolist()):
            args = (int(obs[i, 1]), int(obs[i, 3]), int(y[i]))
            atom[k] = lib.step(atom[k], *args)
            for mask in range(1,16):
                if mask & (1 << k):
                    direct[mask] = add(direct[mask], *args)
        history.update(x, v, y)
    t = len(groups)
    count = np.array([r[1] for r in rows], dtype=np.int64)
    n = int(count.sum())
    ensure(0 < pos < n and n*Q**2 < 2**63, "counts")
    costs = np.array([r[2:] for r in rows], dtype=np.int64)
    ts = (costs/(count[:, None]*Q**2)).sum(axis=0)
    ensure(np.allclose(cum, ts[:len(EXPERT)], rtol=0, atol=1e-12), "ledger")
    ensure((lib.updates, lib.predictions, join.calls) == (3*n, 8*n, expected_join), "kernel calls")
    scores = {}
    for i, name in enumerate(ARMS):
        total = int(costs[:,i].sum())
        scores[name] = dict(task_brier=float(ts[i]/t), steps_q44=total, step_brier=total/(n*Q**2),
                            accuracy=float((tp[i]+tn[i])/n), true_positive=int(tp[i]),
                            true_negative=int(tn[i]), balanced=float((tp[i]/pos+tn[i]/(n-pos))/2))
    tests = {}
    for label, names in (("soft15", PARTS), ("soft21", EXPERT)):
        best = min(names, key=lambda k:scores[k]["task_brier"])
        regret = (scores[label]["task_brier"] - scores[best]["task_brier"])*t
        bound = 2*math.log(len(names)) + t/Q
        ensure(regret <= bound, "aggregation bound")
        tests[label] = dict(best=best, regret=regret, bound=bound)
    failed = [name for name in (*BASE,"0000","0123")
              if scores[name]["task_brier"] <= scores["soft21"]["task_brier"]]
    return dict(source=source, predictions_sha256=digest.hexdigest(), steps=n, tools=pos,
                native=dict(updates=lib.updates, predictions=lib.predictions, merges=join.calls),
                leader_visits=dict(Counter(leaders)),
                switches=sum(a!=b for a,b in zip(leaders,leaders[1:])), scores=scores,
                aggregate=tests, primary_failed_against=failed), rows


def main(raw, folder, reference, out):
    proj = projection(reference)
    outputs, ledgers = {}, {}
    for entry in DATA:
        key = entry[2].split("-")[0]
        groups, source = read(raw, entry, proj)
        report, ledger = run(groups, source, folder)
        outputs[key], ledgers[key] = report, ledger
        print(key, report["steps"], report["primary_failed_against"], report["aggregate"], flush=True)
    orders = [[r[0] for r in block] for block in ledgers.values()]
    ensure(len(set(orders[0])) == 114 and all(set(o) == set(orders[0]) for o in orders), "shared roster")
    data = dict(columns=["task_digest","n",*ARMS], teachers=ledgers)
    encoded = gzip.compress(json.dumps(data,separators=(",",":")).encode(), mtime=0)
    total = dict(teachers=outputs, ledger_sha256=sha256(gzip.decompress(encoded)).hexdigest(),
                 primary_pass=all(not d["primary_failed_against"] for d in outputs.values()),
                 same_order=all(o == orders[0] for o in orders))
    out.mkdir()
    (out/"action_statistics.json.gz").write_bytes(encoded)
    (out/"action_score.json").write_text(json.dumps(total, indent=2, sort_keys=True)+"\n")


if __name__ == "__main__":
    main(*map(Path, sys.argv[1:]))
