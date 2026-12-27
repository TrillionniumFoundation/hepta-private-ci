"""A single extra pinned public object. No URL, account or service in the replay."""
from collections import Counter
from hashlib import sha1, sha256
import json
from pathlib import Path

from prefix import read, split, task_root
from stream_owner import require
from ..connection.archive import project, independently

EXTRA = "cfd3fc81927dab2ed942251ee5b4066e6a78cb1c"
NAME = "gpt-4.1-mini-2025-04-14_airline_base_gpt-4.1-2025-04-14_4trials.json"
OLD = {"C": "claude", "G": "gpt", "O": "o4"}
POOLS = ("C", "CO", "CGO", "CG", "GO")


def verify(raw):
    require(len(raw) <= 32*1024**2 and sha1(b"blob "+str(len(raw)).encode()+
            b"\x00"+raw).hexdigest() == EXTRA, "unexpected fourth public object")


def material(root, source):
    if source == "F":
        raw = (Path(root)/NAME).read_bytes()
        verify(raw)
        records = json.loads(raw)["simulations"]
        tasks = sorted({task_root("airline", r["task_id"]) for r in records})
        digest = sha256(raw).hexdigest()
    else:
        tasks, records = read(Path(root)/"data/tau2/results/final", "airline", OLD[source])
        digest = None
    by_task = {k: [] for k in tasks}
    for row in records:
        by_task[task_root("airline", row["task_id"])].append(row)
    require(len(tasks) == 50 and all(len(seq) == len({e["trial"] for e in seq}) == 4
                                    for seq in by_task.values()), "matched roster with four trials")
    for values in by_task.values():
        values.sort(key=lambda e: e["trial"])
    return tasks, by_task, digest


def scoped(root, sources, *, test):
    require(test or ("F" not in sources and sources in POOLS), "fourth archive never trains")
    counts, groups = {}, {}
    roster = object_hash = None
    for source in sources:
        tasks, rows, extra = material(root, source)
        require(roster is None or tasks == roster, "task overlap mismatch")
        roster = tasks
        if extra:
            object_hash = extra
        prev, held = split(tasks)
        require(len(held) == 17, "task partition")
        for key in held if test else prev:
            examples = rows[key] if test else rows[key][:1]
            for index, ep in enumerate(examples):
                stage = source+str(int(index > 0)) if test else ("fit" if key in prev[:22] else "dev")
                why, item = project(ep["messages"])
                counts.setdefault(stage, Counter())[why] += 1
                current = groups.setdefault(stage, [])
                if item is not None:
                    require(independently(ep["messages"], item[0]) == item[2], "same key check")
                    current.append((key, *item))
    return groups, counts, object_hash


def jobs():
    # Only the fourth panel sees all three candidate pools. Earlier panels are cross-fitted.
    for target in "FCGO":
        pools = POOLS[:3] if target == "F" else ("CGO".replace(target, ""),)
        for pool in pools:
            require(target not in pool, "teacher leakage")
            for layer in "01":
                for delay in ((2, 0) if target == "F" and layer == "0" else (2,)):
                    yield target+layer, pool, delay
