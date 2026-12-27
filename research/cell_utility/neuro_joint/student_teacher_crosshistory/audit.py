"""Independent state table and dense 405 by 405 by 405 verification."""
from collections import Counter
from hashlib import sha256
from itertools import product
from pathlib import Path
from time import process_time_ns, perf_counter_ns
import sys
import json
import numpy as np

HERE = Path(__file__).parent
OPTIONS = ("push", "pull", "have", "empty", "hint")
M = 405
# Cache status (0 absent, 1 initial allow, 2 initial veto before parity),
# target status, extra requests if no hint and if a modulo-7 hint.
STATES = ((0, 0, 0, 0), (0, 2, 0, 0), (1, 1, 0, 0),
          (1, 0, 0, 0), (1, 2, 1, 0), (1, 2, 1, 0), (0, 1, 0, 0),
          (1, 2, 1, 1), (2, 0, 0, 0))


def check(ok):
    if not ok:
        raise ValueError("joint state mismatch")


def signature(x):
    return sha256(json.dumps(x, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def side(values, s):
    return [sum(v>0 for v in values), sum((v-1+s+i)%2 for i, v in enumerate(values) if v)]


def invoice(mode, cells, fault, reboot, second):
    directory = second or fault is not None
    attach = 0
    get = 0
    loss = 0 if directory else 10
    for i, (held, goal, changed, alias) in enumerate(cells):
        if not goal:
            continue
        if second:
            if reboot:
                held = changed = alias = 0
            elif fault is not None:
                held = goal if held == goal or not (fault & (1 << i)) else 0
                changed = alias = 0
        if mode == "push":
            send = True
        elif mode == "pull":
            send = False
        elif mode == "empty":
            send = held == 0
        elif mode == "have":
            send = held != goal
        else:
            send = held != goal and not alias
        if send:
            attach += 1
        elif directory and held != goal:
            get += 1
        if (not second and (send or (directory and held != goal))
                and (fault is None or fault & (1 << i))):
            loss += 35
    return [15+5*(mode == "have")+35*attach+42*get, attach+get, get, loss]


def local(mode, s, reboot):
    records = []
    for x, y, fault in product(STATES, STATES, (0, None, 1, 2, 3)):
        cells = x, y
        seen = []
        desired = []
        for i, (a, b, changed, alias) in enumerate(cells):
            desired.append(b)
            if fault is None:
                seen.append(a)
            elif a != b and fault & (1 << i):
                seen.append(0)
            else:
                seen.append(b)
        ready = fault is not None and seen == desired
        status = [ready, side(seen, s), side(desired, s)]
        first = invoice(mode, cells, fault, reboot, False)
        retry = invoice(mode, cells, fault, reboot, True)
        records.append([status, first, retry])
    return records


def aggregate(states):
    # Iterate one source at a time. The other two axes stay dense, never
    # grouped by outcome. At most one 405 by 405 slice per temporary.
    columns = np.array([[[x[0][0], *x[0][1], *x[0][2]] for x in block] for block in states],
                       dtype=np.int16)
    rest = columns[1, :, None, :]+columns[2, None, :, :]
    total = Counter()
    for row in columns[0]:
        done, n, veto, real, denied = np.moveaxis(rest+row, -1, 0)
        open_ = done == 3
        yes = (n>0) & (veto == 0)
        target = (real>0) & (denied == 0)
        altered = (n != real) | (veto != denied)
        check(not np.any(open_ & altered))
        for label, mask in (("ready", open_), ("stopped", ~open_), ("target", target),
                            ("yes", target & open_), ("changed_counts", altered),
                            ("would_enable", yes & ~target), ("would_suppress", ~yes & target)):
            total[label] += int(np.count_nonzero(mask))
    return total


def dense(amounts):
    check(np.array_equal(amounts[0], amounts[1]) and np.array_equal(amounts[1], amounts[2]))
    left = int(sum(x.min() for x in amounts))
    span = int(sum(x.max() for x in amounts))-left+1
    rest = amounts[1, :, None]+amounts[2, None, :]-left
    counts = np.zeros(span, dtype=np.int64)
    for x in amounts[0]:
        counts += np.bincount((x+rest).ravel(), minlength=span)
    values = {i+left: int(c) for i, c in enumerate(counts) if c}
    return dict(low=min(values), high=max(values), support=len(values), digest=signature(values),
                total=sum(i*c for i, c in values.items()), same=values.get(0, 0),
                fewer=sum(c for i, c in values.items() if i<0),
                more=sum(c for i, c in values.items() if i>0))

def compare(path):
    expected = json.loads(path.read_bytes())
    check(expected["assignments"] == M**3)
    for name, val in expected["files"].items():
        location = (HERE.parent if "/" in name else HERE)/name
        check(sha256(location.read_bytes()).hexdigest() == val)
    evidence = {}
    for restart in (False, True):
        which = "cold" if restart else "warm"
        summary = expected["results"][which]
        matrices = {}
        for mode in OPTIONS:
            raw = [local(mode, s, restart) for s in range(3)]
            check(signature(raw) == summary["local"][mode])
            amounts = np.array([[item[1:] for item in block] for block in raw], dtype=np.int32)
            totals = amounts.sum(axis=(0, 1))*M**2
            info = summary["summary"][mode]
            check(totals.tolist() == [info["first"], info["retry"]])
            matrices[mode] = amounts[:, :, :, 0].sum(axis=2)
            check(dense(matrices[mode]) == info["both"])
        for mode in OPTIONS[:-1]:
            check(dense(matrices["hint"]-matrices[mode]) ==
                  summary["summary"][mode]["hint_minus_method"])
        wasted = 0
        saved = 0
        for i, (x, y, fault) in enumerate(product(STATES, STATES, (0, None, 1, 2, 3))):
            usable = sum(p[2]-p[3] for p in (x, y))
            extra = (35 if restart else 28) if fault is None else -7
            delta = matrices["hint"][0, i]-matrices["empty"][0, i]
            check(int(delta) == extra*usable)
            wasted += int(fault is None)*usable
            saved += int(fault is not None)*usable
        check(wasted*4 == saved)
        evidence[which] = dict(replacement_lost=wasted, replacement_seen=saved,
                               equality_ratio="1/6" if restart else "1/5",
                               difference_joint=int((matrices["hint"]-matrices["empty"]).sum())*M*M)
    check(aggregate(raw) == expected["occupancy"]["combined"])
    return dict(dense=M**3, signed_distributions=18, conditions=evidence,
                files={k: sha256((HERE/k).read_bytes()).hexdigest() for k in ("results.json", "audit.py")})


if __name__ == "__main__":
    check(len(sys.argv) == 2)
    t = process_time_ns(), perf_counter_ns()
    result = compare(HERE/"results.json")
    stamp = process_time_ns()-t[0], perf_counter_ns()-t[1]
    with Path(sys.argv[1]).open("x") as stream:
        print(json.dumps(dict(total=stamp)), file=stream)
    print(json.dumps(result, sort_keys=True, indent=2))
