"""Task-balanced typed slot votes, finite evidence accounting and teacher withdrawal."""
from collections import Counter, defaultdict
from fractions import Fraction as F
from hashlib import sha256
import json
from pathlib import Path
import sys

from prefix import root, task_root
from student.search import host
from . import visible as v

HERE = Path(__file__).parent
FILES = ("PLAN.md", "visible.py", "train.py", "../student_slots/learner.py",
         "../../student/search/host.py", "../../student/retail.py", "../../prefix.py", "../../inputs.json")
SOURCES = host.SOURCES
check = v.check
ALL = 7


def rows(episodes, tasks, training):
    for ep in episodes:
        if task_root("retail", ep["task_id"]) not in tasks:
            continue
        if training and ep["reward_info"]["reward"] != 1:
            continue
        yield from v.project(ep)


def visibility(data):
    slots, steps, by_tool = Counter(), Counter(), defaultdict(Counter)
    for row in data:
        outcomes = []
        for arg, label in row.supported.items():
            slots[label] += 1
            by_tool[v.env.LABELS[row.action]][label] += 1
            if label == "absent" and row.hindsight[arg] != "absent":
                slots["future_only"] += 1
            outcomes.append(label)
            if any(x == row.target[arg] for x in row.fields.values()):
                slots["candidate_exact"] += 1
        steps["total"] += 1
        steps["all_visible"] += int(not set(outcomes) & {"absent", "empty"})
        steps["all_reachable"] += int(all(t in row.fields.values() for t in row.target.values()))
        steps["contains_empty"] += int("empty" in outcomes)
        steps["contains_absent"] += int("absent" in outcomes)
    slots["total"] = sum(slots[k] for k in v.CATEGORIES)
    return dict(slots=dict(slots), calls=dict(steps), by_tool={k: dict(vv) for k, vv in by_tool.items()})


def atoms(data):
    return {(row.task, row.action, arg, v.canonical(value)) for row in data
            for arg, value in row.target.items() if row.supported[arg] not in ("absent", "empty")}


def coverage(sets):
    freq = Counter(x for part in sets.values() for x in part)
    summary = {}
    for name, part in sets.items():
        alone = {x for x in part if freq[x] == 1}
        by_tool = Counter(v.env.LABELS[x[1]] for x in alone)
        rest = set().union(*(value for k, value in sets.items() if k != name))
        check(len(freq) - len(rest) == len(alone))
        summary[name] = dict(atoms=len(part), exclusive=len(alone), shared=len(part)-len(alone),
                             after_removal=len(rest), exclusive_tools=dict(by_tool),
                             shapley=str(sum((F(1, freq[x]) for x in part), F(0))))
    check(sum(F(row["shapley"]) for row in summary.values()) == len(freq))
    return dict(total=len(freq), frequency=dict(Counter(freq.values())), sources=summary)


def votes(data):
    calls = defaultdict(Counter)
    for row in data:
        for arg, value in row.target.items():
            for field, candidate in row.fields.items():
                if v.l.shape(arg, candidate):
                    calls[row.task, row.action, arg, field][int(candidate == value)] += 1
    result = Counter()
    for (_, action, arg, field), tally in calls.items():
        if tally[1] > tally[0]:
            result[action, arg, field, 1] += 1
        elif tally[0]:
            result[action, arg, field, 0] += 1
    return result


def learn(table):
    options = defaultdict(list)
    for (action, arg, field, positive), yes in table.items():
        if not positive:
            continue
        no = table[action, arg, field, 0]
        if yes >= 2 and yes > no:
            options[action, arg].append((no-yes, no, field))
    return {action: {arg: min(options[action, arg])[2] if options[action, arg] else None
                     for arg in args} for action, args in v.l.SCHEMA.items()}


def merge(parts, mask):
    return sum((parts[name] for i, name in enumerate(SOURCES) if mask & (1 << i)), Counter())


def fit(episodes, selected):
    data = {k: list(rows(episodes[k], selected, True)) for k in SOURCES}
    parts = {k: votes(values) for k, values in data.items()}
    models = {m: learn(merge(parts, m)) for m in range(8)}
    whole, changes = merge(parts, ALL), {}
    for i, key in enumerate(SOURCES):
        reduced = whole.copy()
        reduced.subtract(parts[key])
        check(min(reduced.values()) >= 0)
        compare = merge(parts, ALL ^ (1 << i))
        check(+reduced == compare and reduced + parts[key] == whole)
        other = learn(compare)
        check(other == models[ALL ^ (1 << i)])
        changes[key] = sorted(f"{v.env.LABELS[a]}.{arg}" for a, args in models[ALL].items()
                              for arg in args if args[arg] != other[a][arg])
    union = coverage({k: atoms(values) for k, values in data.items()})
    lock = dict(sources={k: sha256((HERE/k).read_bytes()).hexdigest() for k in FILES},
                exposure={k: visibility(values) for k, values in data.items()},
                samples={k: dict(tasks=len({x.task for x in calls}),
                                 digest=root(sorted(parts[k].items()))) for k, calls in data.items()},
                union=union, changed_fields=changes, models=models)
    return json.loads(json.dumps(lock)), models


if __name__ == "__main__":
    _, _, episodes, training, _ = host.load(Path(sys.argv[1]))
    print(json.dumps(fit(episodes, training)[0], sort_keys=True, indent=2, allow_nan=False))
