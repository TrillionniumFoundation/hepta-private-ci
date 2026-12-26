"""Use only roles and cardinalities from pinned public simulations. IDs stay with the task splitter."""
from collections import Counter, defaultdict

from prefix import read, split, task_root
from stream_owner import require


def window(group):
    if group[0].get("tool_calls"):
        return None
    remaining = 0
    batches = []
    for i, m in enumerate(group[1:], start=1):
        if remaining:
            if m["role"] != "tool" or m.get("requestor") != "assistant":
                return None
            remaining -= 1
            continue
        if m["role"] != "assistant":
            return None
        calls = m.get("tool_calls") or []
        if not calls:
            return tuple(batches) if i == len(group)-1 else None
        if len(calls) > 16 or len(batches) >= 64 or any(c.get("requestor") != "assistant" for c in calls):
            return None
        remaining = len(calls)
        batches.append(min(remaining, 2))
    return None


def project(messages, report):
    starts = [i for i, m in enumerate(messages) if m["role"] == "user"]
    report["pre_user_items"] += starts[0] if starts else len(messages)
    for lo, hi in zip(starts, starts[1:]+[len(messages)]):
        batches = window(messages[lo:hi])
        if batches is None:
            report["dropped"] += 1
            continue
        report["windows"] += 1
        report["decisions"] += len(batches)+1
        report["parallel"] += batches.count(2)
        yield batches


def load(archive, domain, name, roster):
    tasks, episodes = read(archive, domain, name)
    require(roster is None or tasks == roster, "task roster")
    fitting = name in ("gpt", "claude")
    early, late = split(tasks)
    require(not set(early).intersection(late), "task overlap")
    selected = early if fitting else late
    by_task = defaultdict(list)
    for ep in episodes:
        by_task[task_root(domain, ep["task_id"])].append(ep)
    report = Counter(tasks=len(selected))
    observations = []
    for key in selected:
        episodes = sorted(by_task[key], key=lambda e: e["trial"])
        require(len(episodes) == 4, "four simulations per task")
        if fitting:
            episodes = episodes[:1]
            if episodes[0]["reward_info"]["reward"] != 1:
                report["unsuccessful"] += 1
                continue
        report["trials"] += len(episodes)
        trials = [list(project(ep["messages"], report)) for ep in episodes]
        if not any(trials):
            report["empty_tasks"] += 1
        else:
            observations.append(trials)
    return tasks, dict(report), observations
