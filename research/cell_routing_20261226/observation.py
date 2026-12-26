"""Information-only oracle. Never exports the observations or an applicable policy."""
from collections import Counter, defaultdict
from hashlib import sha256
import json
from pathlib import Path
import sys

from allocate import feasible
from budget_eval import result
from budget_fit import eligible, pattern
from equivariant import same
from prefix import HERE, file_bytes, require
from retail_pointer import DB, episodes, people, reference
from roster import TEACHERS, start
from switch_fit import signals

VIEWS = ("four","six","all")
FILES = ("INDISTINGUISHABLE_PLAN.md", "observation.py", "allocate.py", "roster.py",
         "retail_pointer.py","switch_fit.py","budget_eval.py","budget_fit.py","equivariant.py")


def represent(c, view):
    if view == "four":
        return signals(c)
    if view == "six":
        return pattern(c)
    require(view == "all", "feature type")
    return tuple(c.x[i,:64].tobytes() for i in c.rule)


def add(book, summary, view, contexts, labels, pos):
    v = [represent(c,view) for c in contexts]
    order = tuple(sorted(range(len(v)), key=lambda i:v[i]))
    words = tuple(v[i] for i in order)
    cells = book[words]
    summary["rows"] += 1
    scores = []
    base = labels[(1,)*len(v)]
    for b,y in labels.items():
        if not same(v,b):
            continue
        answers = tuple(b[i] for i in order)
        cells[answers][pos,0] += y[0]-base[0]
        cells[answers][pos,1] += y[1]-base[1]
        scores.append(y)
    summary["instance"] += max(y[0] for y in scores)
    summary["instance_full"] += max(y[1] for y in scores)


def pack(book, stats):
    # Group by score effect, never by raw observations in the exported file.
    multiplicities = Counter()
    for actions in book.values():
        signature = set()
        for score in actions.values():
            cells = sorted({k for k,j in score.keys() if score[k,j]})
            signature.add(tuple((k,score[k,0],score[k,1]) for k in cells))
        require(() in signature, "equal allocation")
        stats["choices"] += len(actions)
        stats["scores"] += len(signature)
        stats["active"] += len(signature)>1
        multiplicities[tuple(sorted(signature))] += 1
    classes = [[count,signature] for signature,count in sorted(multiplicities.items())]
    return dict(stats=stats, effects=classes)


def main(tau,retail):
    orders, catalog, owners, goals = reference(retail)
    users = json.loads(file_bytes(retail,DB))["users"]
    idx = {u:i for i,u in enumerate(people(owners))}
    stats = {v:Counter() for v in VIEWS}
    books = {v:defaultdict(lambda:defaultdict(Counter)) for v in VIEWS}
    sizes = [[0,0,0,0] for _ in range(144)]
    for i,teacher in enumerate(TEACHERS):
        for e in episodes(tau,i):
            task = e["task_id"]
            if task not in owners:
                continue
            u = owners[task]
            p = 36*i+idx[u]
            row = sizes[p]
            row[0] += 1
            s = start(e,u,users,orders)
            if s is None:
                row[1] += 1
                continue
            ctx = eligible(orders,s)
            labels = {b:result(ctx,b,catalog,goals[task])[:2] for b in feasible(len(ctx))}
            hit, full = labels[(1,)*len(ctx)]
            row[2] += hit
            row[3] += full
            for v in VIEWS:
                add(books[v],stats[v],v,ctx,labels,p)
    require(list(map(sum,zip(*sizes,strict=True))) == [1136,63,850,645], "base")
    for v in VIEWS:
        stats[v]["states"] = len(books[v])
    require(stats["six"]["instance"] == 888 and stats["six"]["instance_full"] == 728, "parity")
    out = dict(sizes=sizes,views={v:pack(books[v],stats[v]) for v in VIEWS},
               code={k:sha256((HERE/k).read_bytes()).hexdigest() for k in FILES})
    print(json.dumps(out,sort_keys=True,separators=(",",":")))


if __name__ == "__main__":
    main(*(Path(x) for x in sys.argv[1:]))
