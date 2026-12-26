"""Coordinator merges evidence from both sides without requesting per-service messages."""
import numpy as np

from .....data import require
from ...context.explore import pack
from ..learn import initial, coverage
from .codec import send, receive
from .stream import AUDIT, COUNTERS


def exchange(pair, mode):
    counted = dict.fromkeys(("up_bytes", "down_bytes", "up_frames", "down_frames",
                             "empty", "new", "duplicate", "rounds", "solo"), 0)
    common = initial()
    versions = []

    def take(side):
        value, finished, n = receive(pair[side].stdout, mode, common)
        counted["up_bytes"] += n
        counted["up_frames"] += 1
        counted["empty"] += int(n == 1)
        return value, finished

    def give(side, base, merged, last):
        n = send(pair[side].stdin, mode, base, merged, last)
        counted["down_bytes"] += n
        counted["down_frames"] += 1
        counted["empty"] += int(n == 1)

    def commit(merged):
        nonlocal common
        counted["rounds"] += 1
        counted["new"] += int((common & ~merged).sum())
        versions.append(pack(merged))
        common = merged

    while True:
        updates, done = zip(take(0), take(1))
        merged = updates[0] & updates[1]
        counted["duplicate"] += int((common & ~updates[0] & ~updates[1]).sum())
        for side in range(2):
            give(side, updates[side], merged, done[1-side])
        commit(merged)
        if all(done):
            break
        if any(done):
            finished = int(done[1])
            counted["solo"] += 1
            updated, last = take(1-finished)
            require(last, "only one final upload")
            give(finished, common, updated, True)
            commit(updated)
            break
    counted["bytes"] = counted["up_bytes"] + counted["down_bytes"]
    counted["headers"] = counted["up_frames"] + counted["down_frames"]
    counted["payload"] = counted["bytes"] - counted["headers"]
    counted["coverage"] = coverage(common)
    require(counted["new"] == 162 - int(common.sum()), "telescoping new evidence")
    return counted, versions, common


def postrun(pair, row):
    # Neither the model nor the scheduling loop above can read the timing counters.
    lengths = []
    for side, process in enumerate(pair):
        raw = AUDIT.unpack(process.stdout.read(AUDIT.size))
        state = dict(zip(COUNTERS, raw))
        steps = raw[len(COUNTERS):]
        require(sum(steps) == state["teacher"] + state["student"] == 41
                and state["teacher"] <= 9, "per-endpoint bound")
        lengths.append(steps)
        row["waits_"+str(side)] = state["waits"]
        for k, v in state.items():
            row[k] = row.get(k, 0) + v
    require(row.pop("sent") == row["up_bytes"] and row.pop("received") == row["down_bytes"]
            and row["waits"] == row["down_frames"] and row["up_frames"] == row["down_frames"]
            == 2*row["rounds"]-row["solo"], "endpoint and coordinator counts match")
    stages = [max(a, b) for a, b in zip(*lengths)]
    require(np.count_nonzero(stages) == row["rounds"], "aligned barriers")
    row["steps"] = sum(stages)
    row["idle"] = row["steps"]-41
    row["diagnostics"] = 5*82
    row["checks"] = 82
    row["writes"] = row["teacher_writes"] + row["student_writes"]
    row["requests"] = row["writes"] + row["checks"] + row["diagnostics"]
    row["teacher_requests"] = 6*row["teacher"] + row["teacher_writes"]
    row["student_requests"] = 6*row["student"] + row["student_writes"]
    return row
