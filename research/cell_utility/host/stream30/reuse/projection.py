"""Project confirmed batches without reading text, results, unrelated parameters or suffixes."""
from collections import Counter
from pathlib import Path

from prefix import read, split, task_root
from stream_owner import require
from ..connection.archive import TEACHERS, INSPECT, key_of
from ..connection.public import DIRECT, CONNECTION


def stages(messages, stats):
    groups = []
    fresh = True
    for pos, message in enumerate(messages):
        role = message["role"]
        if role == "user":
            fresh = True
            continue
        if role != "assistant":
            continue
        batch = message.get("tool_calls") or []
        methods = {c["name"] for c in batch}
        if methods - INSPECT - {DIRECT}:
            stats["stopped"] += 1
            break
        if not methods or methods - {DIRECT, CONNECTION}:
            if methods & {DIRECT, CONNECTION}:
                stats["mixed"] += 1
            fresh = True
            continue
        keys = [key_of(c) for c in batch]
        if not all(keys):
            stats["invalid"] += 1
            fresh = True
            continue
        ids = {c.get("id") for c in batch}
        tail = messages[pos+1:pos+1+len(batch)]
        valid = (all(ids) and len(ids) == len(batch) == len(tail) and
                 all(v["role"] == "tool" and v.get("error") is False for v in tail) and
                 {v.get("id") for v in tail} == ids)
        if not valid:
            stats["unconfirmed"] += 1
            fresh = True
            continue
        if fresh:
            groups.append([])
            fresh = False
        groups[-1].append(tuple((call["name"], *key) for call, key in zip(batch, keys, strict=True)))
    stats["episodes"] += 1
    stats["used"] += bool(groups)
    return groups


def panels(root):
    old = None
    inventory = {k: ([], Counter()) for k in ("first33", "first17", "repeat33", "repeat17")}
    for source in TEACHERS:
        tasks, episodes = read(Path(root)/"data/tau2/results/final", "airline", source)
        require(len(tasks) == 50 and (old is None or tasks == old), "matched tasks")
        old = tasks
        early, late = split(tasks)
        require(len(early) == 33 and len(late) == 17, "stable groups")
        roster = {task: [] for task in tasks}
        for ep in episodes:
            roster[task_root("airline", ep["task_id"])].append(ep)
        for task in tasks:
            require(len(roster[task]) == 4, "four trials")
            for i, ep in enumerate(sorted(roster[task], key=lambda row: row["trial"])):
                key = ("repeat" if i else "first")+("17" if task in late else "33")
                trials, stats = inventory[key]
                trials.append(stages(ep["messages"], stats))
    return inventory
