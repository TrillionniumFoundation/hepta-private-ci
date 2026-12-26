"""Cold-start factorial replay. No source enters until after its score."""
import json
from pathlib import Path
import sys

import numpy as np
from threadpoolctl import threadpool_limits

from .source import get, need
from .fit import digest, bp, pack, analytic, SEEDS
from .score import HERE, summarize
from .stream import fresh, init, insert, history, rows, measured

REFRESH = {2, 4, 8, 16}
PAIRS = (("increment", "frozen"), ("hybrid", "periodic"))


def pools(out):
    for split, doc in [("train", "train"), ("test", "holdout")]:
        need(json.loads((out/split/"manifest.json").read_bytes()) ==
             json.loads((HERE/(doc+".json")).read_bytes()))
    seen = set(get(out, 0)["keys"])
    panels = {}
    for j in range(1, 16):
        source = get(out, j)
        panels[j] = history([source], seen)
        seen.update(source["keys"])
    test = history([get(out, j) for j in range(16, 20)], seen)
    need(test[1].sum() == 4700)
    return panels, test


def delta(left, right):
    need(len(left) == len(right) > 0)
    need(np.array_equal(left[:, [2,4,6]], right[:, [2,4,6]]))
    d = left - right
    return dict(gained=int(sum(d[:,0] > 0)), lost=int(sum(d[:,0] < 0)),
                complete=int(sum(d[:,0])), api=int(sum(d[:,3])),
                step=int(sum(d[:,1])), extra_false=int(sum(d[:,5])))


def report(series):
    sizes = {len(v) for v in series.values()}
    need(len(sizes) == 1)
    arrays = {k:np.vstack(v) for k,v in series.items()}
    contrasts = {}
    for a,b in PAIRS + (("frozen", "initial"),):
        diff = delta(arrays[a], arrays[b])
        files = [delta(x,y)["complete"] for x,y in zip(series[a], series[b], strict=True)]
        need(sum(files) == diff["complete"])
        diff["files"] = files
        diff["worst_without_one"] = diff["complete"] - max(files)
        contrasts[a] = diff
    return dict(scores={k:summarize(v) for k,v in arrays.items()}, change=contrasts)


def run(blocks, panels, test, seed):
    cost = {}
    paths = {}
    def run_once(key, f):
        need(key not in cost)
        value, cost[key] = measured(f)
        return value

    start = run_once("initial", lambda:bp(blocks[:1], seed))
    stream, head = run_once("scan", lambda:init(start[0], blocks, range(1)))
    partial, _ = init(start[0], blocks, range(1))
    m = dict(initial=start, frozen=head, increment=head, once=start, eight=start,
             periodic=head, hybrid=head, full=start,
             direct=run_once("direct_1", lambda:analytic(blocks[:1], "direct", seed)))
    for k in ("initial", "once", "eight", "full", "frozen", "increment", "periodic", "hybrid"):
        paths[k] = ["initial"]
    for k in ("frozen", "increment", "periodic", "hybrid"):
        paths[k].append("scan")
    paths["direct"] = ["direct_1"]
    logs = {}
    series = {k:[] for k in m}
    for i in range(1, 17):
        rec = {}
        for k,v in m.items():
            a = rows(v, panels[i] if i<16 else test)[1]
            rec[k] = dict(digest=digest(v), **summarize(a))
            if i<16:
                series[k].append(a)
        logs[i] = rec
        if i == 16:
            break
        n = i+1
        def update(k, f):
            key = f"{k}_{n}"
            m[k] = run_once(key,f)
            paths[k].append(key)
        jobs = dict(increment=lambda:insert(stream,i,blocks[i]),
                    once=lambda:fresh(m["once"], blocks[i], seed, i, epochs=1),
                    eight=lambda:fresh(m["eight"], blocks[i], seed, i),
                    full=lambda:bp(blocks[:n],seed),
                    direct=lambda:analytic(blocks[:n],"direct",seed))
        if n not in REFRESH:
            jobs["hybrid"] = lambda:insert(partial,i,blocks[i])
        order = list(jobs)
        j = (seed+i) % len(order)
        for k in order[j:] + order[:j]:
            update(k,jobs[k])
        if n in REFRESH:
            previous, _ = init(partial.b, blocks, range(i))
            partial.check(previous)
            key = f"scan_{n}"
            partial, new = run_once(key, lambda:init(m["full"][0],blocks,range(n)))
            for k in ("periodic", "hybrid"):
                m[k] = new
                paths[k].extend([f"full_{n}",key])

    total = {k:np.sum([cost[p] for p in path],axis=0).tolist() for k,path in paths.items()}
    check, _ = init(start[0],blocks,range(16))
    check.check(stream)
    need(digest(m["periodic"]) == digest(m["hybrid"]))
    pins = json.loads((HERE/"fixed.json").read_bytes())
    for k, name in [("full","bp"), ("direct","direct")]:
        need(digest(m[k]) == pins[f"all_16_{seed}_{name}"])
    return dict(prequential=report(series), prefixes=logs, charges=paths), dict(raw=cost,total=total)


def evaluate(out):
    panels, test = pools(out)
    blocks = pack(out, 0)
    scores, cost = {}, {}
    for seed in SEEDS:
        scores[seed], cost[seed] = run(blocks, panels, test, seed)
        print("checked", seed, file=sys.stderr, flush=True)
    return scores, cost


if __name__ == "__main__":
    with threadpool_limits(limits=1):
        s,c = evaluate(Path(sys.argv[1]))
    Path(sys.argv[2]).write_text(json.dumps(c,indent=2,sort_keys=True)+"\n")
    print(json.dumps(s,indent=2,sort_keys=True))
