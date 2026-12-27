"""Daily fixed-quota ranking on the complete Fremont hourly pairs. No network."""
from bisect import bisect_left
from collections import defaultdict
import contextlib
from hashlib import sha256
import io
from itertools import accumulate
import json
from pathlib import Path
import sys

from deferred_check import wire
from fremont_reference import YEARS, direct
from retention_search import IMAGE, engine
from scale_audit import check

NAMES = ("cache", "relative", "absolute", "level", "gap", "mix")
STARTS = ("cache", "relative")
SCALE = 4096
LIMIT = 1 << 30


def fingerprint(x):
    return sha256(wire(x)).hexdigest()


def days(folder, year, part):
    groups = direct(folder, year, part)[0]
    table = defaultdict(list)
    for g, rows in enumerate(groups):
        for stamp, x, y in rows:
            h = int(stamp[-2:])
            check(h // 6 == g % 4)
            table[stamp[:10]].append((h, 24 * (g // 4) + h, x, y))
    result = []
    for d in sorted(table):
        rows = sorted(table[d])
        check(0 < len(rows) == len({r[0] for r in rows}) <= 24)
        result.append((d, [(h, j, x) for h, j, x, _ in rows], [y for _, _, _, y in rows]))
    return result


def fit(batch):
    groups = defaultdict(list)
    for _, visible, labels in batch:
        for (_, j, x), y in zip(visible, labels, strict=True):
            groups[j].append((x, y))
    check(set(groups) == set(range(48)))
    result = []
    for j in range(48):
        seen = groups[j]
        denom = sum(x + 20 for x, y in seen)
        loss = sum(abs(x - y) for x, y in seen)
        ordered = sorted(y for x, y in seen)
        result.append((denom, loss, ordered, list(accumulate(ordered, initial=0))))
    return result


def score(name, j, x, model):
    if name == "cache":
        return SCALE * x
    denom, loss, ordered, prefix = model[j]
    n = len(ordered)
    if name == "gap":
        return SCALE * loss // n
    if name == "level":
        return SCALE * abs(prefix[n] - x * n) // n
    weighted = SCALE * (x + 20) * loss
    if name == "relative":
        return weighted // denom
    i = bisect_left(ordered, x)
    raw = SCALE * (prefix[n] - 2 * prefix[i] + x * (2 * i - n))
    if name == "absolute":
        return raw // n
    check(name == "mix")
    return (weighted * n + raw * denom) // (2 * n * denom)


def pick(name, visible, model):
    ranks = [(-score(name, j, x, model), h) for h, j, x in visible]
    return sorted(h for _, h in sorted(ranks)[:len(ranks) // 4])


def evaluate(batch, name, model):
    loss = hits = observations = fees = 0
    actions = []
    for d, visible, labels in batch:
        take = pick(name, visible, model)
        actions.append((d, take))
        for (h, j, x), y in zip(visible, labels, strict=True):
            refreshed = h in take
            hits += int(refreshed == (abs(x - y) > 20))
            loss += 20 if refreshed else abs(x - y)
            observations += 1
            fees += 20 * int(refreshed)
    return dict(loss=loss, hits=hits, labels=observations, fees=fees, actions=fingerprint(actions))


def tasks(batch):
    # Fixed chronological blocks, no splitting across days.
    n = len(batch)
    check(10 <= n <= 123)
    return [batch[n * t // 10:n * (t + 1) // 10] for t in range(10)]


def ab_inputs(folder, year):
    a, b = (days(folder, year, p) for p in "AB")
    return fit(a), fit(a + b), tasks(b), dict(
        A=sum(len(t[1]) for t in a), B=sum(len(t[1]) for t in b),
        A_hash=fingerprint(a), B_hash=fingerprint(b))


def budget(blocks, log):
    n = [sum(len(t[1]) for t in block) for block in blocks]
    q = [sum(len(t[1]) // 4 for t in block) for block in blocks]
    visits = [i for _, batch, losses in log for i in batch]
    return dict(calls=len(visits), repeated_labels=sum(n[i] for i in visits),
                unique_labels=sum(n), fees=20 * sum(q[i] for i in visits),
                per_block=[visits.count(i) for i in range(10)])


class Adapter:
    def __init__(self,module,start,measure):
        self.module = module
        self.measure = measure
        self.tried = {start}
        self.moves = []
        self.trace = []
        self.seen = {}

    def evaluate(self,batch,candidate,capture_traces=False):
        name = candidate["memory"]
        check(name in self.tried and list(candidate)==["memory"])
        n = len(batch)
        check(n in (4,6) and sorted(batch)==(list(range(6)) if n==6 else list(range(6,10))))
        raw = [self.measure(name,i) for i in batch]
        check(all(type(v)==int and 0<=v<LIMIT for v in raw))
        ordered = [x for i,x in sorted(zip(batch,raw,strict=True))]
        check(self.seen.setdefault((name,n),ordered)==ordered)
        self.trace.append([name,list(batch),raw])
        return self.module.EvaluationBatch(outputs=raw,scores=[1-x/LIMIT for x in raw],
                     trajectories=list(zip(batch,raw,strict=True)) if capture_traces else None)

    def make_reflective_dataset(self,candidate,eval_batch,components_to_update):
        check(components_to_update==["memory"] and len(eval_batch.trajectories)==6)
        return {"memory":[{"parity":i%2,"loss":v} for i,v in eval_batch.trajectories]}

    def propose_new_texts(self,candidate,reflective_dataset,components_to_update):
        parent = candidate["memory"]
        sample = reflective_dataset["memory"]
        t = [sum(x["loss"] for x in sample if x["parity"]==w) for w in (0,1)]
        step = 1 if t[0]>=t[1] else -1
        for j in range(1,len(NAMES)):
            next_name = NAMES[(NAMES.index(parent)+step*j)%len(NAMES)]
            if next_name not in self.tried:
                self.tried.add(next_name)
                self.moves.append([parent,next_name])
                return {"memory":next_name}
        raise ValueError("proposal budget")


def recover(start,trace,moves):
    """Replay the calls in order without invoking the optimizer or evaluating new questions."""
    rows = iter(trace)
    log = {}
    visited = {start}
    frontier = [start]
    def read(name,n):
        tag,index,values = next(rows)
        check(tag==name and len(index)==n and sorted(index)==list(range(0 if n==6 else 6,
                                                                         6 if n==6 else 10)))
        check(all(type(v)==int and 0<=v<LIMIT for v in values))
        val = [v for _,v in sorted(zip(index,values,strict=True))]
        check(log.setdefault((tag,n),val)==val)
        return sum(val)
    read(start,4)
    for parent,name in moves:
        check(parent in frontier and name not in visited)
        base = read(parent,6)
        prev = log[parent,6]
        menu = list(NAMES)
        if sum(prev[1::2])>sum(prev[::2]):
            menu.reverse()
        i = menu.index(parent)
        check(name==next(v for v in menu[i:]+menu[:i] if v not in visited))
        visited.add(name)
        if read(name,6)<base:
            frontier.append(name)
            read(name,4)
    check(next(rows,None) is None and visited==set(NAMES))
    panel = {name:log[name,6]+log[name,4] for name in frontier}
    return frontier,panel


def optimize(module,year,start,measure,rule):
    a = Adapter(module,start,measure)
    with contextlib.redirect_stdout(io.StringIO()),contextlib.redirect_stderr(io.StringIO()):
        r = module.optimize(seed_candidate={"memory":start},trainset=list(range(6)),valset=list(range(6,10)),
                            adapter=a,reflection_minibatch_size=6,skip_perfect_score=False,
                            stop_callbacks=lambda state:len(a.moves)>=5,max_metric_calls=84,
                            display_progress_bar=False,track_best_outputs=False,seed=year)
    order,panel = recover(start,a.trace,a.moves)
    check([x["memory"] for x in r.candidates]==order)
    calls = sum(len(v[1]) for v in a.trace)
    check(calls==r.total_metric_calls==60+4*len(order))
    gepa = min(order, key=lambda name: sum(panel[name][6:]))
    check(gepa == r.best_candidate["memory"])
    check(rule in ("E", "H"))
    winner = gepa if rule == "E" else min(order, key=lambda name: sum(panel[name]))
    return winner, dict(start=start, accepted=order, moves=a.moves, trace=a.trace,
                        panel=panel, external=gepa)


def ab(folder, wheel, rule, start):
    check(start in STARTS and rule in ("E", "H"))
    expected = {str(y) + p + ".csv" for y in YEARS for p in "AB"}
    check(not folder.is_symlink() and {p.name for p in folder.iterdir()} == expected)
    check(all(p.is_file() and not p.is_symlink() for p in folder.iterdir()))
    module = engine(wheel)
    result = {}
    for y in YEARS:
        pre, post, blocks, meta = ab_inputs(folder, y)

        def measure(name, i):
            return evaluate(blocks[i], name, pre)["loss"]

        winner, evidence = optimize(module, y, start, measure, rule)
        bill = budget(blocks, evidence["trace"])
        check(bill["unique_labels"] == meta["B"])
        result[str(y)] = dict(choice=winner, ab=meta, fit=fingerprint([pre, post]),
                              bill=bill, evidence=evidence)
    return dict(gepa=IMAGE, rule=rule, start=start, years=result)


def use(folder, lock, rule, start):
    view = lock["choices"][start][rule]
    result = {}
    for year in YEARS:
        y = str(year)
        prior, post, _, meta = ab_inputs(folder, year)
        common = lock["runs"][start][y]
        check(common["ab"] == meta and fingerprint([prior, post]) == common["fit"])
        name = view[y]
        check(name in common["evidence"]["accepted"])
        # Freeze the choice prior to opening C. No updating during the period.
        c = days(folder, year, "C")
        result[y] = dict(choice=name, C_hash=fingerprint(c), **evaluate(c, name, post))
    return result


if __name__ == "__main__":
    phase, root, source, rule, start = sys.argv[1:]
    if phase == "ab":
        result = ab(Path(root), Path(source), rule, start)
    else:
        check(phase == "c" and rule in ("E", "H") and start in STARTS)
        result = use(Path(root), json.loads(Path(source).read_bytes()), rule, start)
    sys.stdout.buffer.write(wire(result))
