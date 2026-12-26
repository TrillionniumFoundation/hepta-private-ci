"""Routed ridge experts. Split by nested training objective, prune by exact held-out task utility."""
from dataclasses import dataclass
from fractions import Fraction
from hashlib import sha256
import json
from pathlib import Path
import sys
from time import process_time_ns as cpu

import numpy as np
from threadpoolctl import threadpool_info

from compact import D, Q, RIDGE, WIDTH, development, moments, q24
from prefix import DOMAINS, HERE, require


def digest(a):
    return sha256(np.ascontiguousarray(a).tobytes()).hexdigest()


@dataclass
class Expert:
    sums: np.ndarray
    a: np.ndarray
    w: np.ndarray
    utility: float


def solve(sums, total):
    n = int(sums[D-1, D-1])
    require(0 < n <= total and np.all(sums >= 0), "invalid subgroup")
    a = sums[:D] + np.eye(D)*(RIDGE*n/total)
    b = sums[D:].T.astype(float)
    w = np.linalg.solve(a, b)
    return Expert(sums, a, w, float((w*b).sum()))


def improvement(parent, pair):
    require(len(pair) == 2 and np.array_equal(parent.sums, pair[0].sums+pair[1].sums),
            "inconsistent statistics")
    direct = sum(k.utility for k in pair) - parent.utility
    by_distance = 0.
    for part in pair:
        delta = part.w - parent.w
        by_distance += float((delta*(part.a @ delta)).sum())
    require(abs(direct-by_distance) < 1e-7 and by_distance >= -1e-10, "split identity")
    return direct, abs(direct-by_distance)


def legal(data, idx):
    return len(idx) >= 64 and len(np.unique(data.group[idx])) >= 4 and len(np.unique(data.teacher[idx])) >= 2


def fit(train, reverse):
    total = len(train.y)
    nodes, params = {}, {}
    mismatches = []
    leaves = []

    def make(idx):
        return moments(train.x[idx], train.y[idx], train.actions)

    def visit(i, rows, expert):
        require(np.array_equal(expert.sums, make(rows)), "complement")
        w = q24(expert.w)
        params[i] = w
        obj = dict(n=len(rows), key=digest(train.sample_keys()[rows].astype("<i8")),
                   weight=digest(w), stats=digest(expert.sums), gain=0., bit=-1, proposals=0)
        nodes[i] = obj
        best, proposal = (0, 0), None
        if i < 16:
            for j in (reversed(range(WIDTH)) if reverse else range(WIDTH)):
                mask = train.x[rows,j].astype(bool)
                outer, inner = rows[~mask], rows[mask]
                if not (legal(train, outer) and legal(train, inner)):
                    continue
                right = make(inner)
                pair = solve(expert.sums-right,total), solve(right,total)
                gain, gap = improvement(expert, pair)
                mismatches.append(gap)
                obj["proposals"] += 1
                score = (round(gain,9), -j)
                if gain >= 1e-8 and score > best:
                    best, proposal = score, (j, gain, outer, inner, pair)
        if proposal is None:
            leaves.append(expert.utility)
            return
        j, gain, outer, inner, pair = proposal
        obj.update(bit=j, gain=gain)
        visit(2*i, outer, pair[0])
        visit(2*i+1, inner, pair[1])

    all_rows = np.arange(total)
    root = solve(make(all_rows), total)
    visit(1, all_rows, root)
    reduction = sum(v["gain"] for v in nodes.values())
    require(abs(sum(leaves)-root.utility-reduction) < 1e-7, "whole tree gain")
    diagnostic = dict(max_gap=max(mismatches,default=0.), compared=len(mismatches),
                      root_loss=total-root.utility, full_loss=total-sum(leaves))
    return nodes, params, diagnostic


def options(nodes, i=1):
    yield ()
    if nodes[i]["bit"] >= 0:
        for left in options(nodes, 2*i):
            for right in options(nodes, 2*i+1):
                yield tuple(sorted((i, *left, *right)))


def path_leaves(code, i=1):
    if i in code:
        yield from path_leaves(code, 2*i)
        yield from path_leaves(code, 2*i+1)
    else:
        yield i


def routed(data, nodes, params):
    assignment, labels, values = {}, {}, {}
    for i in sorted(nodes):
        if i == 1:
            idx = np.arange(len(data.y))
        else:
            j = nodes[i//2]["bit"]
            base = assignment[i//2]
            require(0 <= j < WIDTH, "bad split")
            idx = base[data.x[base,j] == i%2]
        assignment[i] = idx
        w = params[i]
        require(w.dtype == np.dtype("<i8") and digest(w) == nodes[i]["weight"],"weight")
        logits = data.x[idx].astype(np.int64) @ w
        require(np.all(np.abs(logits) <= 8*Q), "readout range")
        labels[i] = logits.argmax(axis=1).astype(np.uint8)
        values[i] = digest(logits.astype("<i8"))
    return assignment, labels, values


def assemble(n, code, positions, label):
    result = np.full(n, 255, dtype=np.uint8)
    effort = 0
    for leaf in path_leaves(code):
        idx = positions[leaf]
        require(np.all(result[idx] == 255), "overlapping")
        result[idx] = label[leaf]
        effort += (leaf.bit_length()-1)*len(idx)
    require(np.all(result != 255), "unassigned")
    return result, effort

def cohort(data):
    out = []
    for teacher in sorted(set(data.teacher)):
        keep = data.teacher == teacher
        out.append([np.flatnonzero(keep & (data.group == g)) for g in sorted(set(data.group[keep]))])
    return out


def rate(hits, groups):
    return tuple(sum(Fraction(int(hits[ix].sum()), len(ix)) for ix in group)/len(group)
                 for group in groups)


def selection(board, reverse=False):
    choices = list(board)
    if reverse:
        choices.reverse()
    base = board[()]
    legal_codes = [c for c in choices if all(a>=b for a,b in zip(board[c],base,strict=True))]
    def best(items):
        return min(items,key=lambda c:(-sum(board[c]),len(c),c))
    return {"main":best(legal_codes), "mean":best(choices), "root":(),
            "full":max(choices,key=len)}, len(legal_codes)


def development_prune(dev, nodes, params, reverse):
    positions, labels, numerical = routed(dev,nodes,params)
    board, proof = {}, []
    groups = cohort(dev)
    require(len(groups)==3, "development teachers")
    for code in options(nodes):
        result, effort = assemble(len(dev.y), code, positions, labels)
        r = rate(dev.y==result,groups)
        board[code] = r
        proof.append([list(code),effort,digest(result),*[str(v) for v in r]])
    require(len(board)==len(proof)<=677, "pruning count")
    picked, safe = selection(board,reverse)
    leaf_counts = sorted(set(len(c)+1 for c in board))
    budget = {}
    for k in leaf_counts:
        sub = {c:r for c,r in board.items() if len(c) < k}
        winners, _ = selection(sub,reverse)
        budget[k] = {key:winners[key] for key in ("main","mean")}
    return dict(picked=picked, safe=safe, plans=len(proof), budget=budget,
                evidence=proof, readouts=numerical)


def train_one(folder, d, dest, reverse):
    t0 = cpu()
    columns, train, dev = development(folder, d)
    t1 = cpu()
    nodes, params, diag = fit(train, reverse)
    t2 = cpu()
    pruning = development_prune(dev,nodes,params,reverse)
    t3 = cpu()
    np.savez(dest/(d+".npz"), **{str(i):w for i,w in params.items()})
    return dict(columns=columns, nodes=nodes, diagnostic=diag, pruning=pruning,
                train=len(train.y), development=len(dev.y), actions=train.actions,
                ns=[t1-t0,t2-t1,t3-t2])


def main(folder, dest, reverse):
    dest.mkdir(mode=0o700)
    require(all(l["num_threads"]==1 for l in threadpool_info()),"threads")
    files = ("SPLIT_PLAN.md","split_fit.py","compact.py","prefix.py","sources.json",
             "compact_results/test.json","optimizers_lock.json")
    info = dict(sources={k:sha256((HERE/k).read_bytes()).hexdigest() for k in files})
    for d in (reversed(DOMAINS) if reverse else DOMAINS):
        info[d] = train_one(folder,d,dest,reverse)
    print(json.dumps(info,sort_keys=True,separators=(",",":")))


if __name__ == "__main__":
    main(Path(sys.argv[1]),Path(sys.argv[2]),bool(int(sys.argv[3])))
