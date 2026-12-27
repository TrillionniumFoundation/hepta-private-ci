"""Fixed structure-only curriculum. The teacher never uses the target model's episodes."""
from collections import Counter
from pathlib import Path
import json
import sys

from prefix import read, split, task_root
from stream_owner import require
from ..connection.archive import TEACHERS
from ..connection.model import begin, elapsed
from ..connection.public import CONNECTION, answer, schedule
from ..reuse.projection import stages
from ..reuse.service import count_only

LEARNERS = "HTUX"
DIRECT = "DLSROI"
STRATEGIES = DIRECT+LEARNERS


def selected(counts, policy, coins=()):
    if policy == "none":
        return []
    if policy == "all":
        return list(range(len(counts)))
    if policy == "half":
        require(len(coins) == len(counts), "review-only coins")
        return [i for i, yes in enumerate(coins) if yes]
    require(policy == "min", "review mode")
    candidates = [i for i, n in enumerate(counts) if n > 0]
    return [min(candidates, key=lambda i: counts[i])] if candidates else []


def features(group):
    return [(int(k[0] == CONNECTION), int(len(group) > 1)+int(len(group) >= 5), int(i > 0))
            for i, k in enumerate(group)]


def inventory(root, *, serve):
    books, exposed, phases = {}, None, {}
    for j, source in enumerate(TEACHERS):
        started = begin()
        roster, episodes = read(Path(root)/"data/tau2/results/final", "airline", source)
        require(len(roster) == 50 and (exposed is None or exposed == roster), "matched tasks")
        exposed = roster
        by_task = {k: [] for k in roster}
        for e in episodes:
            by_task[task_root("airline", e["task_id"])].append(e)
        for i, task in enumerate(roster):
            trials = sorted(by_task[task], key=lambda e: e["trial"])
            require(len(trials) == 4, "four trials")
            if serve and i < 33:
                continue
            for t, row in enumerate(trials if serve else trials[:1]):
                books[j, i, t] = [b for scope in stages(row["messages"], Counter()) for b in scope]
        phases[str(j)] = elapsed(started)
    return books, phases


def teachers(source, task, method):
    require(source in range(3) and task in range(33, 50), "target")
    if method == "H":
        ids = range(33)
    elif method == "T":
        ids = [i for i in range(50) if i != task]
    elif method == "U":
        ids = [task]
    else:
        require(method == "X", "unrecognized curriculum")
        ids = [33+(task-33+1) % 17]
    return [(j, i, 0) for j in range(3) if j != source for i in ids]


def preliminary(mode, group, model):
    if mode in LEARNERS:
        return ["L" if model.get(x, False) else "R" for x in features(group)]
    require(mode in DIRECT, "policy")
    return [mode]*len(group)


def train(root, *, approved):
    require(approved is True, "teaching and independent verification")
    total = begin()
    source, load_cost = inventory(root, serve=False)
    t = begin()
    db = schedule(root)
    db_cost = elapsed(t)
    examples, cost = {}, {}
    # Each row may be a teacher for *other* models only. No receipt is fed back during replay.
    for label, batches in source.items():
        t = begin()
        examples[label] = []
        for batch in batches:
            counts = [count_only(db, key) for key in batch]
            require(counts == [len(answer(db, k[1:], connect=k[0] == CONNECTION)) for k in batch],
                    "teaching cross-check")
            wanted = selected(counts, "min")
            examples[label].extend((x, slot in wanted) for slot, x in enumerate(features(batch)))
        cost[label] = elapsed(t)
    policies, registered, charge = {}, {}, {}
    for mode in LEARNERS:
        t, used = begin(), set()
        blocks = Counter()
        for j in range(3):
            for i in range(33, 50):
                allowed = teachers(j, i, mode)
                require(all(k != j and (mode == "U") == (i == n) and trial == 0
                            for k, n, trial in allowed), "source exclusion")
                used.update(allowed)
                count, positive = Counter(), Counter()
                for key in allowed:
                    blocks["batches"] += len(source[key])
                    for x, yes in examples[key]:
                        count[x] += 1
                        positive[x] += int(yes)
                actions = {x: 2*positive[x] > count[x] for x in count}
                policies[mode, j, i] = actions
                blocks.update(targets=1, episodes=len(allowed), positions=sum(count.values()),
                              positives=sum(positive.values()), cells=len(count), early=sum(actions.values()))
        fit_cost = elapsed(t)
        registered[mode] = dict(**blocks, unique_episodes=len(used),
                                unique_batches=sum(len(source[k]) for k in used),
                                unique_positions=sum(len(examples[k]) for k in used))
        charge[mode] = [fit_cost[a]+db_cost[a]+sum(v[a] for v in load_cost.values())
                        +sum(cost[k][a] for k in used) for a in (0, 1)]
    return policies, dict(registered=registered, reading=load_cost, schedule=db_cost, charges=charge,
                          total=elapsed(total))


if __name__ == "__main__":
    print(json.dumps(train(Path(sys.argv[1]), approved=True)[1]))
