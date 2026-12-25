"""Post-hoc overlap diagnostics for the frozen simulated-agent study. Counts only."""

import argparse
from collections import Counter, defaultdict
from fractions import Fraction
import json
from pathlib import Path

if __package__:
    from . import prefix
else:
    import prefix

INPUTS = "c0049ef0c9e8fe642d6bb9201d1dec87acbecdc1a7eea4b90c934f0cdd4584da"
COHORT = "43ffc6fd58ef7f2e745937c2f331d9df3398929682a2c74b9c1dbefd54744b75"
ROLES = ("parent", "reference", "candidate")
FIELDS = {"airline": ("user_id", "reservation_id"), "retail": ("user_id", "order_id")}


def identifiers(domain, episode):
    """Only typed, nonempty simulated arguments, including parallel calls."""
    return {(field, value)
            for message in episode["messages"] if message["role"] == "assistant"
            for call in message.get("tool_calls") or []
            for field in FIELDS[domain]
            if isinstance(value := call["arguments"].get(field), str) and value}


def check_trials(domain, tasks, episodes):
    expected = {(task, i) for task in tasks for i in range(4)}
    actual = {(prefix.task_root(domain, ep["task_id"]), ep["trial"]) for ep in episodes}
    if len(expected) != len(episodes) or expected != actual:
        raise ValueError("incomplete simulated trials")


def collect(archive, domain):
    tasks = None
    seen, features = set(), set()
    entities, steps = defaultdict(set), defaultdict(list)
    for teacher in ("gpt", "claude", "o4"):
        ids, episodes = prefix.read(archive, domain, teacher)
        if tasks is not None and ids != tasks:
            raise ValueError("task inventory changed")
        tasks = ids
        check_trials(domain, tasks, episodes)
        train, evaluation = map(set, prefix.split(tasks))
        for ep in episodes:
            key = prefix.task_root(domain, ep["task_id"])
            if teacher == "o4" and key in evaluation:
                entities[key].update(identifiers(domain, ep))
                steps[key].extend(prefix.project(domain, teacher, ep))
            elif teacher != "o4" and key in train and ep["reward_info"]["reward"] == 1:
                seen.update(identifiers(domain, ep))
                features.update(s.x for s in prefix.project(domain, teacher, ep))
    if set(steps) != evaluation or not all(steps.values()):
        raise ValueError("missing evaluation actions")
    return seen, features, entities, steps


def components(entities, tasks):
    """Join retained tasks by shared simulated identifiers, including transitive links."""
    owner, parent = {}, {k: k for k in tasks}

    def find(k):
        while parent[k] != k:
            parent[k] = parent[parent[k]]
            k = parent[k]
        return k

    for task in sorted(parent):
        for key in entities[task]:
            other = owner.setdefault(key, task)
            parent[find(task)] = find(other)
    return {k: find(k) for k in parent}


def score(rows, equal_features=False, clusters=None):
    """Keep every label when repeated features have different target actions."""
    by_task = {}
    for task, values in rows.items():
        if not values:
            continue
        frequency = Counter(x for x, _ in values)
        weights = [Fraction(1, frequency[x] if equal_features else 1) for x, _ in values]
        by_task[task] = [
            sum(w * hits[i] for w, (_, hits) in zip(weights, values, strict=True)) / sum(weights)
            for i in range(len(ROLES))
        ]
    if not by_task:
        return dict(tasks=0, groups=0, steps=0, macro=None, comparisons=None)
    grouped = defaultdict(list)
    for task, scores in by_task.items():
        grouped[task if clusters is None else clusters[task]].append(scores)
    means = [[sum(col) / len(group) for col in zip(*group)] for group in grouped.values()]
    n = len(means)
    macro = {k: float(sum(r[i] for r in means)/n) for i, k in enumerate(ROLES)}
    comparisons = {}
    for i, role in enumerate(ROLES[:-1]):
        deltas = [r[-1] - r[i] for r in means]
        total = sum(deltas)
        comparisons[role] = dict(
            delta=float(total/n), wins=sum(d > 0 for d in deltas),
            ties=deltas.count(0), losses=sum(d < 0 for d in deltas),
            leave_one_out_range=[float((total-max(deltas))/(n-1)),
                                 float((total-min(deltas))/(n-1))] if n > 1 else None)
    return dict(tasks=len(by_task), groups=n, steps=sum(map(len, rows.values())),
                macro=macro, comparisons=comparisons)


def audit(domain, groups, seen, features, entities, steps):
    if groups.keys() != steps.keys() or steps.keys() != entities.keys():
        raise ValueError("evaluation inventory mismatch")
    rows = {}
    for task, observations in steps.items():
        group = groups[task]
        if group["target"] != [s.y for s in observations]:
            raise ValueError("target order mismatch")
        if any(len(group[r]) != len(observations) for r in ROLES):
            raise ValueError("observation length mismatch")
        rows[task] = [(s.x, tuple(group[r][i] == s.y for r in ROLES))
                      for i, s in enumerate(observations)]
    detail = {}
    for field in FIELDS[domain]:
        shared = {key for ids in entities.values() for key in ids & seen if key[0] == field}
        detail[field] = dict(shared_values=len(shared),
                             shared_tasks=sum(bool(ids & shared) for ids in entities.values()))
    kept = {k: v for k, v in rows.items() if not entities[k] & seen}
    novel = {k: [(x, hit) for x, hit in v if x not in features] for k, v in rows.items()}
    both = {k: novel[k] for k in kept}
    counts = Counter(key for k in kept for key in entities[k])
    return dict(
        overlap=detail, excluded_tasks=len(rows)-len(kept),
        no_observed_identifier=sum(not ids for ids in entities.values()),
        retained_tasks_sharing_any_identifier=sum(
            any(counts[key] > 1 for key in entities[k]) for k in kept),
        seen_steps=sum(map(len, rows.values())) - sum(map(len, novel.values())),
        all=score(rows), unseen_entities=score(kept), unseen_features=score(novel),
        both=score(both), both_task_unique_feature_weight=score(both, equal_features=True),
        both_entity_components=score(both, clusters=components(entities, kept)))


def run(archive, panel):
    fields = ("schema", "models", "groups", "training", "calibration")
    if prefix.root(prefix.PINS) != INPUTS or prefix.root({k: panel[k] for k in fields}) != COHORT:
        raise ValueError("different study, no comparable sensitivity report")
    result = dict(input_root=INPUTS, cohort_root=COHORT, post_hoc=True)
    for domain, stratum in (("airline", "gain"), ("retail", "retain")):
        groups = {g["source"]: g for g in panel["groups"] if g["stratum"] == stratum}
        result[domain] = audit(domain, groups, *collect(archive, domain))
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("panel", type=Path)
    args = parser.parse_args()
    print(json.dumps(run(args.archive, json.loads(args.panel.read_bytes())), allow_nan=False, indent=2))
