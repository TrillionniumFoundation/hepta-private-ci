"""Timing and application byte meters on successful stopped-store recovery."""
from contextlib import ExitStack
import json
from pathlib import Path
from shutil import copytree
import sys
from tempfile import TemporaryDirectory
from time import perf_counter_ns as now
from unittest.mock import patch

from ...engine import SEQ, METRICS
from ..deadline.custody import owner, CTX
from ..deadline.timed import Attempt
from ..host.client import DETAIL
from ..startup import start, workers
from .confirm import admission, confirm
from .fixtures import audit, crash, points, toy, snapshot_locked, LIMIT, CASE, SIDES

ROOT = Path(__file__).resolve().parent
FIELDS = ("logical", "transactions", "db_wchar", "db_syscw")
PHASES = ("consumed", "done")
ROUTES = ("regular", "direct")
STOPS = (64, 127, 148)
SYNTHETIC = ("single", "parallel")


class Meter:
    def __init__(self, pipe, counts, idx):
        self.pipe, self.counts, self.idx = pipe, counts, idx

    def send_bytes(self, data):
        # One writer per cell. Only successful paths are measured, after complete exchange.
        self.counts[self.idx] += len(data)
        self.pipe.send_bytes(data)

    def close(self):
        self.pipe.close()


class MeasuredWorker:
    def __init__(self, name, counts):
        self.__name__, self.counts = name, counts

    def __call__(self, *args):
        data = list(args)
        for position, idx in {"host": ((3, 0), (4, 1)), "sender": ((2, 2), (3, 3)),
                              "reader": ((2, 4), (3, 5))}[self.__name__]:
            data[position] = Meter(data[position], self.counts, idx)
        getattr(workers, self.__name__)(*data)


def conventional(root, grant, retry=True):
    tick = now()
    counts = CTX.RawArray("Q", 7)
    with ExitStack() as patches:
        patches.enter_context(patch.object(start, "header", lambda folder: admission(folder, grant)))
        for side in SIDES:
            patches.enter_context(patch.object(workers, side, MeasuredWorker(side, counts)))
        app = Attempt(root, CASE, budget=LIMIT)
    ready = now()
    try:
        assert app.open
        stage = app.channel
        startup = counts[:]
        assert sum(startup) == stage.stats["ready_bytes"]
        assert stage.prefix in ((0, 0, 0), (1, 0, 1))
        if retry:
            stage.tx = Meter(stage.tx, counts, 6)
            result = app.step(grant.index, budget=LIMIT)
        else:
            assert stage.prefix == (0, 0, 0)
        reply = now()
        seen = counts[:]
    finally:
        charges = app.close()
    end = now()
    before = [v-u for u, v in zip(startup, seen, strict=True)]
    close = [v-u for u, v in zip(seen, counts, strict=True)]
    tx = {name: {k: charges[name][k] for k in FIELDS} for name in SIDES}
    data = dict(ready_ns=ready-tick, reply_ns=reply-tick, full_ns=end-tick, started=3,
                ready_bytes=sum(startup), control=before[6]+before[0], host=before[1]+before[2],
                peer=before[3]+before[4], shutdown_bytes=sum(close), costs=tx)
    if retry:
        assert result == b"K"
        assert before[1:5] == list(stage.detail[:4])
        assert before[6] == 1+SEQ.size and before[0] == 1+DETAIL.size+len(result)
        assert before[1:3] == [SEQ.size+1, METRICS.size+1]
        assert stage.detail[-1] == stage.prefix[-1]
        data.update(stage="consumed" if stage.prefix[-1] else "done")
    else:
        assert not any(before) and not any(sum(row.values()) for row in tx.values())
    return data


def direct(root, grant):
    tick = now()
    result, stage, work = confirm(root, grant)
    elapsed = now()-tick
    assert result == b"K"
    charges = {name: dict.fromkeys(FIELDS, 0) for name in SIDES}
    charges["sender"] = work
    return dict(stage=stage, reply_ns=elapsed, full_ns=elapsed, started=0, ready_ns=0,
                ready_bytes=0, control=0, host=0, peer=0, shutdown_bytes=0, costs=charges)


def run(point, route, phase):
    grant = point["grant"]
    with TemporaryDirectory(prefix="local-delivery-") as folder:
        tick = now()
        with owner(point["root"]):
            root = copytree(point["root"], Path(folder)/"active")
        copied = now()
        crash(root, grant, phase)
        interrupted = now()
        before, encoded, initial = audit(root)
        assert encoded == point["reference"] and point["events"] == initial["events"]
        verified = now()
        data = (direct if route == "direct" else conventional)(root, grant)
        answered = now()
        assert data["stage"] == phase
        costs = data["costs"]
        assert costs["sender"]["transactions"] == int(phase == "consumed")
        assert not any(sum(costs[side].values()) for side in ("host", "reader"))
        after, last, final = audit(root)
        assert before[0] == after[0] and before[2] == after[2]
        assert after == point["final"] and encoded == last and initial == final
        assert (before == after) == (phase == "done")
        status = direct(root, grant)
        assert status["stage"] == "done" and not sum(status["costs"]["sender"].values())
        with owner(root):
            assert snapshot_locked(root) == after
        data.update(first=initial["events"], last=final["events"], windows=final["delivered"],
                    copy_ns=copied-tick, interruption_ns=interrupted-copied,
                    before_check_ns=verified-interrupted, after_check_ns=now()-answered,
                    repeat_read_ns=status["reply_ns"])
        if route == "direct":
            data["restart"] = conventional(root, grant, retry=False)
            with owner(root):
                assert snapshot_locked(root) == after
        return before, data


def paired(point, phase, order, repeat):
    routes = ROUTES[::-1] if order % 2 else ROUTES
    common = None
    data = {}
    for route in routes:
        ledger, data[route] = run(point, route, phase)
        assert common is None or common == ledger
        common = ledger
    for side in SIDES:
        for field in ("logical", "transactions"):
            assert data["direct"]["costs"][side][field] == data["regular"]["costs"][side][field]
    return dict(trial=point["trial"], phase=phase, repeat=repeat, first_route=routes[0],
                initial=point["initial"], **data)


def evaluate(tasks, cuts, repeats, offset):
    with TemporaryDirectory(prefix="paired-confirm-") as base:
        stops, profile = points(tasks, Path(base), cuts)
        reports, absent = [], []
        for repeat in range(repeats):
            for position, point in enumerate(stops):
                for idx, phase in enumerate(PHASES):
                    if phase == "consumed" and not point["window"]:
                        absent.append(point["trial"])
                        continue
                    order = offset+repeat+position+idx
                    reports.append(paired(point, phase, order, repeat))
        return dict(profile=profile, paired=reports, no_window=absent)


def study(repo):
    tick = now()
    tab = {}
    for index, key in enumerate(SYNTHETIC):
        tab[key] = evaluate(toy(bool(index)), (7, 8), 2, index)
    if repo:
        from ........telemetry import corpus
        old = json.loads((ROOT.parent/"startup"/"results.json").read_text())["streams"]
        groups, _ = corpus.load(repo, True)
        for index, key in enumerate(corpus.PRIMARY):
            tasks = groups[key][37:]
            assert len(tasks) == 37
            tab[key] = evaluate(tasks, STOPS, 1, index)
            prior = old[key]["stream"]
            report = tab[key]["profile"]
            assert all(report[f] == prior[f] for f in ("events", "windows", "wrong", "trials", "commands"))
    return dict(streams=tab, elapsed_ns=now()-tick)


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("audit checks must be enabled")
    print(json.dumps(study(None if sys.argv[1] == "--synthetic" else Path(sys.argv[1])),
                     indent=2, sort_keys=True))
