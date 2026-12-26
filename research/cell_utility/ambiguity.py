"""Descriptive oracle upper bounds on the exposed sample. No model selection."""
from collections import Counter, defaultdict
from fractions import Fraction
import json
import os

from prefix import DOMAINS, project, read, split, task_root


def bound(records, horizon):
    sizes = Counter(task for task, _, _ in records)
    if not sizes:
        raise ValueError("empty panel")
    stats, counts = defaultdict(Counter), Counter()
    for task, history, y in records:
        if not history or horizon not in (1, 2, None):
            raise ValueError("invalid history")
        key = history[-horizon:] if horizon else history
        stats[key][y] += Fraction(1, len(sizes) * sizes[task])
        counts[key] += 1
    ceiling = sum(max(actions.values()) for actions in stats.values())
    return dict(tasks=len(sizes), rows=len(records), keys=len(stats),
                conflicting_keys=sum(len(v) > 1 for v in stats.values()),
                rows_in_conflicts=sum(counts[k] for k, v in stats.items() if len(v) > 1),
                ceiling=float(ceiling), irreducible_on_this_panel=float(1-ceiling),
                exact=[str(ceiling.numerator), str(ceiling.denominator)])


def observations(domain, archive, teacher):
    tasks, episodes = read(archive, domain, teacher)
    test = teacher == "o4"
    allowed = set(split(tasks)[int(test)])
    for ep in episodes:
        if task_root(domain, ep["task_id"]) not in allowed or (not test and not ep["reward_info"]["reward"]):
            continue
        history = []
        for s in project(domain, teacher, ep):
            history.append(s.x)
            yield s.source, tuple(history), s.y


def teacher_conflict(first, second):
    def sets(data):
        mapping = defaultdict(set)
        for _, history, y in data:
            mapping[history[-1]].add(y)
        return mapping
    a, b = sets(first), sets(second)
    shared = a.keys() & b.keys()
    mutually_exclusive = [k for k in shared if not (a[k] & b[k])]
    unanimous = [k for k in shared if len(a[k]) == len(b[k]) == 1]
    return dict(shared=len(shared), disjoint_support=len(mutually_exclusive),
                individually_unanimous=len(unanimous),
                disagree_when_unanimous=sum(a[k] != b[k] for k in unanimous))


def study(domain, archive):
    data = {t: list(observations(domain, archive, t)) for t in ("gpt", "claude", "o4")}
    if {g for g, *_ in data["o4"]} & {g for g, *_ in data["gpt"]+data["claude"]}:
        raise ValueError("exposure overlap")
    out = dict(teacher_conflict=teacher_conflict(data["gpt"], data["claude"]))
    for name, records in (("successful_teachers", data["gpt"]+data["claude"]),
                          ("exposed_evaluation", data["o4"])):
        result = {k: bound(records, h) for k, h in (("current", 1), ("two", 2), ("all", None))}
        limits = [Fraction(*map(int, p["exact"])) for p in result.values()]
        if limits != sorted(limits):
            raise ValueError("nonmonotonic refinement bound")
        out[name] = result
    return out


if __name__ == "__main__":
    print(json.dumps({d: study(d, os.environ["TAU"]) for d in DOMAINS}, sort_keys=True, indent=2))
