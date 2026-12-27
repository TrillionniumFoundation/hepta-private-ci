"""Authorized histories for fitted statistics. The selector sees candidate flags only."""
from collections import Counter
from fractions import Fraction
import json
from pathlib import Path
import sys

from prefix import read, task_root
from stream_owner import require
from ..connection.archive import TEACHERS
from ..connection.public import DIRECT, CONNECTION, answer, schedule
from ..connection.model import begin, elapsed
from ..reuse.projection import stages
from ..reuse.service import count_only
from ..expand.model import teachers

ARMS = "DAEBFHUX"
LEARNERS = "HUX"


def candidates(keys):
    found = {}
    for i, key in enumerate(keys):
        new = (CONNECTION, *key[1:])
        if key[0] == DIRECT and new not in keys:
            found.setdefault(new, i)
    return list(found.items())


def features(flags):
    return [(flag, len(flags) == 1, i == 0) for i, flag in enumerate(flags)]


def decide(mode, flags, model, *, grant=True, teach=True):
    require(mode in ARMS and len(mode) == 1, "policy")
    if not grant or not flags or mode == "D":
        return None
    if mode in LEARNERS and not teach:
        mode = "E"
    if mode == "A":
        return 0
    if mode in "EFB":
        if mode == "F" and len(flags) > 1:
            return None
        return next((i for i, empty in enumerate(flags) if empty), 0 if mode == "B" else None)
    probs = []
    for key in features(flags):
        h, n = model.get(key, (0, 0))
        probs.append(Fraction(h+1, n+2))
    return probs.index(max(probs)) if max(probs) > Fraction(1, 2) else None


def project(root, teaching):
    tasks, volume, streams = None, Counter(), {}
    for j, who in enumerate(TEACHERS):
        roster, episodes = read(Path(root)/"data/tau2/results/final", "airline", who)
        require(len(roster) == 50 and (tasks is None or roster == tasks), "task alignment")
        tasks = roster
        by_task = {k: [] for k in tasks}
        for ep in episodes:
            by_task[task_root("airline", ep["task_id"])].append(ep)
        for i, task in enumerate(tasks):
            if not teaching and i < 33:
                continue
            trials = sorted(by_task[task], key=lambda v: v["trial"])
            require(len(trials) == 4, "original trials")
            for t, ep in enumerate(trials[:1] if teaching else trials):
                streams[j, i, t] = stages(ep["messages"], volume)
    return streams


def teach(root, *, authorized):
    require(authorized is True, "training disabled")
    start = begin()
    data, db = project(root, True), schedule(root)
    load = elapsed(start)
    ledger, samples = {}, {}
    for label, runs in data.items():
        t = begin()
        rows, size = [], Counter()
        for batches in runs:
            for pos, batch in enumerate(batches):
                size.update(batches=1, positions=len(batch))
                choices = candidates(batch)
                empty = []
                for _, k in choices:
                    n = count_only(db, batch[k])
                    require(n == len(answer(db, batch[k][1:], connect=False)), "teaching outcome")
                    empty.append(n == 0)
                follow = set(batches[pos+1]) if pos+1 < len(batches) else set()
                for x, (candidate, _) in zip(features(empty), choices, strict=True):
                    rows.append((x, candidate in follow))
        size.update(samples=len(rows), positives=sum(v for _, v in rows))
        samples[label] = rows, size
        ledger[label] = elapsed(t)
    panels, registered, charges = {}, {}, {}
    for mode in LEARNERS:
        t = begin()
        volume, distinct = Counter(), set()
        for j in range(3):
            for i in range(33, 50):
                origins = teachers(j, i, mode)
                require(all(a != j and (mode == "U") == (b == i) and t0 == 0
                            for a, b, t0 in origins), "admissible teaching records")
                distinct.update(origins)
                positive, total = Counter(), Counter()
                for origin in origins:
                    rows, size = samples[origin]
                    volume.update(size)
                    for x, wanted in rows:
                        total[x] += 1
                        positive[x] += int(wanted)
                panels[mode, j, i] = {x: (positive[x], total[x]) for x in total}
                volume.update(targets=1, trials=len(origins), cells=len(total),
                              act=sum(2*positive[x] > total[x] for x in total))
        volume.update(unique_trials=len(distinct),
                      unique_samples=sum(len(samples[k][0]) for k in distinct))
        registered[mode] = dict(volume)
        fit = elapsed(t)
        charges[mode] = [load[p]+fit[p]+sum(ledger[k][p] for k in distinct) for p in (0, 1)]
    return panels, dict(registered=registered, charges=charges, load=load, total=elapsed(start))


if __name__ == "__main__":
    print(json.dumps(teach(Path(sys.argv[1]), authorized=True)[1]))
