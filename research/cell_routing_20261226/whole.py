"""Exact complete-trial feasibility for a fixed set of binary routing experts."""
from collections import Counter
from fractions import Fraction
from hashlib import sha256
import json
from math import lcm
from pathlib import Path
import sys

import numpy as np

from compact import batch, development
from prefix import DOMAINS, HERE, load, require
from split_device import verify
from split_fit import assemble, cohort, digest, options, path_leaves, rate, routed
from split_lock import lock


def compact(value):
    return json.dumps(value,sort_keys=True,separators=(",",":")).encode()


def cover(bad, branches):
    """Return minimal internal nodes and (if infeasible) one compulsory terminal."""
    expanded = []
    queue = [1]
    while queue:
        i = queue.pop()
        if bad >> i & 1:
            if i not in branches:
                return None, i
            expanded.append(i)
            queue.extend([2*i+1, 2*i])
    return tuple(sorted(expanded)), None


def block_masks(data, positions, predictions):
    blocks = list(data.blocks())
    assignments = np.full(len(data.y),-1,dtype=int)
    for i,b in enumerate(blocks):
        assignments[b] = i
    require(np.all(assignments >= 0), "partition")
    masks = [0]*len(blocks)
    for node, indices in positions.items():
        for j in np.unique(assignments[indices[predictions[node] != data.y[indices]]]):
            masks[j] |= 1<<node
    return blocks, masks


def summarize(data, positions, predictions, blocks, masks):
    output = []
    for source,groups in enumerate(cohort(data)):
        freq = Counter(m for m,b in zip(masks,blocks,strict=True) if data.teacher[b.start]==source)
        # Counts of correct decisions at each potential stopping node, reweighted
        # by original task denominators. Inactive subtrees contribute zero.
        denom = lcm(*map(len,groups))
        weights = np.zeros(len(data.y),dtype=object)
        for g in groups:
            weights[g] = denom//len(g)
        counts = {}
        for i,idx in positions.items():
            inside = data.teacher[idx]==source
            hit = data.y[idx]==predictions[i]
            counts[i] = [int(inside.sum()),int((inside&hit).sum()),int(weights[idx[hit]].sum())]
        require(sum(freq.values())==4*len(groups),"four trials per task")
        output.append(dict(groups=len(groups),items=sorted(freq.items()),nodes=counts,
                           divisor=denom*len(groups)))
    return output


def inspect(code, stats):
    stop = list(path_leaves(code))
    forbidden = sum(1<<i for i in stop)
    rows = []
    for s in stats:
        correct = sum(n for m,n in s["items"] if not m&forbidden)
        mean = Fraction(sum(s["nodes"][j][2] for j in stop),s["divisor"])
        queries = sum(s["nodes"][j][0] for j in code)
        rows.append([correct,str(mean),queries])
    return rows


def trial_optimum(board, bound, protect):
    def order(code):
        levels = board[code]
        return (-sum(x for x,_,_ in levels),-sum(Fraction(s) for _,s,_ in levels),len(code),code)
    allowed = [c for c,v in board.items() if len(c)<bound and
               (not protect or all(row[0]>=base[0] for row,base in zip(v,board[()],strict=True)))]
    return min(allowed,key=order),len(allowed)


def compute(data, nodes, params, fixed, expected, dev, reverse=False):
    positions, labels, hashes = routed(data, nodes, params)
    require(hashes == {int(k):v for k,v in expected.items()},"fixed logits")
    blocks, masks = block_masks(data,positions,labels)
    stats = summarize(data, positions, labels, blocks, masks)
    full = tuple(fixed["picked"]["full"])
    candidates = list(options(nodes))
    if reverse:
        candidates.reverse()
    board = {}
    groups = cohort(data)
    source = np.array([data.teacher[b.start] for b in blocks])
    margins = {m:[] for m in set(masks)}
    certificate = []
    for code in candidates:
        pred, effort = assemble(len(data.y),code,positions,labels)
        matches = pred==data.y
        bad = np.r_[0,np.cumsum(~matches)]
        complete = np.array([bad[b.stop]==bad[b.start] for b in blocks],dtype=bool)
        policy = inspect(code,stats)
        stopped = sum(1<<i for i in path_leaves(code))
        require(np.array_equal(complete, [not (x&stopped) for x in masks]), "pointwise")
        for m,available in margins.items():
            if not (m&stopped):
                available.append(code)
        require(effort==sum(r[2] for r in policy), "effort")
        require([r[1] for r in policy]==[str(z) for z in rate(matches,groups)],"position")
        require([r[0] for r in policy]==[int(sum(complete[source==j])) for j in range(len(stats))],
                "simultaneous")
        board[code] = policy
        if dev:
            certificate.append([list(code),effort,digest(pred),*[r[1] for r in policy]])
    if dev:
        proof = sorted(certificate,key=lambda r:r[0])
        require(proof==sorted(fixed["evidence"],key=lambda r:r[0]),"all prior development grades")
    for m,choices in margins.items():
        least,_ = cover(m, full)
        if choices:
            require(least in choices and all(set(least)<=set(t) for t in choices),"minimal")
        else:
            require(least is None,"not feasible")
    return stats, board

def policy_record(board, fixed):
    cap = 1+len(fixed["picked"]["full"])
    choices,counts = {},{}
    for k in range(1,cap+1):
        best,n = trial_optimum(board,k,True)
        free,m = trial_optimum(board,k,False)
        choices[k] = {"main":list(best),"free":list(free)}
        counts[k] = [n,m]
    compare = dict(choices[cap],step=fixed["picked"]["main"],root=[],full=fixed["picked"]["full"])
    return dict(by_limit=choices,feasible=counts,selection=compare)


def study(data, nodes, params, fixed, expected, dev, selection=None, reverse=False):
    stats, board = compute(data,nodes,params,fixed,expected,dev,reverse)
    if dev:
        selection = policy_record(board,fixed)
    named = {label:board[tuple(code)] for label,code in selection["selection"].items()}
    available = []
    for entry in stats:
        sizes = Counter()
        for mask, n in entry["items"]:
            min_code, _ = cover(mask,fixed["picked"]["full"])
            sizes[0 if min_code is None else len(min_code)+1] += n
        available.append(sorted(sizes.items()))
    keys = sorted(board)
    return dict(summary=stats,choices=selection,named=named,individual=available,
                compared=len(keys),all_grades=sha256(compact([[k,board[k]] for k in keys])).hexdigest())


def main(root, private, dest, phase):
    require(phase in ("dev","test"),"phase")
    dev = phase=="dev"
    dest.mkdir(mode=0o700)
    fixed = json.loads((HERE/"split_device.json").read_bytes())
    table = lock(private)
    for d in DOMAINS:
        info = table[d]
        spec = info["pruning"]
        spec["evidence"] = [r for p in spec["pages"] for r in json.loads((private/p).read_bytes())]
        verify(info, fixed["policy"][d], spec["evidence"])
        if dev:
            _,_,data = development(root,d)
            expected = spec["readouts"]
            rule = None
        else:
            data = batch(load(root,d,("score",)),info["columns"])
            scores = json.loads((HERE/f"split_{d}.json").read_bytes())
            expected = {k:v["test"][1] for k,v in scores["expected"].items()}
            rule = json.loads((HERE/f"whole_dev_{d}.json").read_bytes())["choices"]
        with np.load(private/"fit0"/(d+".npz"),allow_pickle=False) as trained:
            params = {int(k):trained[k] for k in trained.files}
        nodes = {int(i):n for i,n in info["nodes"].items()}
        result = study(data, nodes, params, spec, expected, dev, rule)
        (dest/f"whole_{phase}_{d}.json").write_bytes(compact(result)+b"\n")


if __name__=="__main__":
    main(*(Path(v) for v in sys.argv[1:4]),sys.argv[4])
