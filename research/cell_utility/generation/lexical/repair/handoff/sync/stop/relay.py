"""Count actual model frames. No policy reads an audit packet before the last exchange."""
from hashlib import sha256
import numpy as np

from ......data import require
from ....context.explore import pack
from ...learn import initial, coverage
from ..codec import send, receive
from ..stream import COUNTERS
from .client import AUDIT, certified


def exchange(pair, stop):
    row = dict.fromkeys(("up_bytes", "down_bytes", "up_frames", "down_frames", "new",
                         "empty", "duplicate", "rounds", "solo", "silent"), 0)
    common = initial()
    checks = [sha256(), sha256()]
    history = []

    def upload(side):
        live, done, n = receive(pair[side].stdout, "D", common)
        row["up_frames"] += 1
        row["up_bytes"] += n
        row["empty"] += int(n == 1)
        return live, done

    def down(side, local, value, last):
        n = send(pair[side].stdin, "D", local, value, last)
        checks[side].update(pack(value))
        row["down_frames"] += 1
        row["down_bytes"] += n
        row["empty"] += int(n == 1)

    def commit(merged):
        nonlocal common
        history.append(pack(merged))
        row["rounds"] += 1
        row["new"] += int((common & ~merged).sum())
        common = merged

    while True:
        local, done = zip(upload(0), upload(1))
        merged = local[0] & local[1]
        row["duplicate"] += int((common & ~local[0] & ~local[1]).sum())
        for side in range(2):
            down(side, local[side], merged, done[1-side])
        commit(merged)
        if all(done):
            break
        if stop and certified(common):
            row["silent"] = 1
            break
        if any(done):
            finished = int(done[1])
            row["solo"] = 1
            final, last = upload(1-finished)
            require(last, "one last upload")
            down(finished, common, final, True)
            commit(final)
            break
    for check in checks:
        check.update(pack(common))
    row["bytes"] = row["up_bytes"]+row["down_bytes"]
    row["headers"] = row["up_frames"]+row["down_frames"]
    row["payload"] = row["bytes"]-row["headers"]
    row["coverage"] = coverage(common)
    require(row["new"] == 162-int(common.sum()), "monotone evidence")
    return row, history, common, [c.digest() for c in checks]


def postrun(pair, row, proofs):
    lengths = []
    for side, p in enumerate(pair):
        raw = AUDIT.unpack(p.stdout.read(AUDIT.size))
        require(raw[-1] == proofs[side], "all received versions and final local version")
        steps = raw[len(COUNTERS):-1]
        lengths.append(steps)
        stats = dict(zip(COUNTERS, raw))
        require(sum(steps) == stats["teacher"]+stats["student"] == 41 and stats["teacher"] <= 9,
                "complete endpoint")
        row["waits_"+str(side)] = stats["waits"]
        for k, v in stats.items():
            row[k] = row.get(k, 0)+v
    require(row.pop("sent") == row["up_bytes"] and row.pop("received") == row["down_bytes"]
            and row["waits"] == row["up_frames"] == row["down_frames"] == 2*row["rounds"]-row["solo"],
            "both directions paid")
    times = [max(a, b) for a, b in zip(*lengths)]
    require(np.count_nonzero(times) == row["rounds"]+row["silent"], "include unmetered tail")
    row["unmessaged_services"] = sum(l[row["rounds"]] for l in lengths) if row["silent"] else 0
    row["steps"] = sum(times)
    row["idle"] = row["steps"]-41
    require(2*row["idle"] == sum(abs(a-b) for a, b in zip(*lengths)), "equal-step bound")
    row["diagnostics"], row["checks"] = 410, 82
    row["writes"] = row["teacher_writes"]+row["student_writes"]
    row["requests"] = row["writes"]+row["checks"]+row["diagnostics"]
    row["teacher_requests"] = 6*row["teacher"]+row["teacher_writes"]
    row["student_requests"] = 6*row["student"]+row["student_writes"]
