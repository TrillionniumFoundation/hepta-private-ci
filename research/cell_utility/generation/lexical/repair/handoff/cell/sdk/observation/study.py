"""Train and evaluate with separate local endpoints and per-read offline SDK approvals."""
import asyncio
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
from time import perf_counter_ns as wall

from host.native_cell.exercise import offline
from .......data import require
from .model import (ARMS, QUERIES, DONE, Student, NTRAIN, NTEST, PERMUTATIONS, symbols)
from .runner import observe

HERE = Path(__file__).resolve().parent


class Pipe:
    def __init__(self, handle):
        self.handle = handle
        self.sent = self.received = 0

    def send(self, raw):
        require(self.handle.stdin.write(raw) == len(raw), "local request")
        self.handle.stdin.flush()
        self.sent += len(raw)

    def read(self, n):
        raw = self.handle.stdout.read(n)
        require(len(raw) == n, "local reply")
        self.received += n
        return raw

    def one(self, step):
        self.send(bytes([step]))
        return self.read(1)[0]


async def interactive(pipe, student):
    tests = student is not None
    train = []
    arms = ARMS if tests else ("UD",)
    tally = {arm: Counter() for arm in arms}
    timing = Counter()
    election = Counter()
    for _ in range(NTEST if tests else NTRAIN):
        r = pipe.read(1)[0]
        for arm in arms:
            t = wall()
            q = student.query(r, arm) if tests else arm
            if arm == "C":
                election[q] += 1
            pipe.send(bytes([QUERIES.index(q)]))
            x, stats = await observe(q, arm != "deny", pipe.one)
            pipe.send(bytes((DONE, stats["entered"], stats["denied"])))
            if tests:
                a = wall()
                pair, missing = student.forecast(r, arm, x)
                timing["forecast_ns"] += wall()-a
                stats["fallback"] += int(missing)
                pipe.send(bytes(pair))
                if arm == "C":
                    pipe.send(student.control(r, x))
                require(pipe.read(1) == b"K", "committed prediction")
            else:
                y = pipe.read(1)[0]
                train.append((r, x, y))
            tally[arm].update(stats)
            timing[arm] += wall()-t
    return train, tally, timing, election


def execute(repo, student=None):
    tests = student is not None
    split = "test" if tests else "train"
    start = wall()
    with subprocess.Popen([sys.executable, "-B", "-m", __package__+".endpoint", str(repo), split],
                          stdin=subprocess.PIPE, stdout=subprocess.PIPE) as handle:
        pipe = Pipe(handle)
        try:
            with offline():
                training, tally, elapsed, election = asyncio.run(interactive(pipe, student))
        finally:
            handle.stdin.close()
        summary = handle.stdout.read()
        handle.stdout.close()
        require(handle.wait() == 0, "completed local endpoint")
    child = json.loads(summary)
    elapsed.update(child["timing"])
    elapsed["process_ns"] = wall()-start
    elapsed["report_and_timing_bytes"] = len(summary)
    report = child["report"]
    require(all(report["calls"][k] == v["entered"] for k, v in tally.items()),
            "matching approvals and independent reads")
    report.update(operations=tally, sent_bytes=pipe.sent, received_bytes=pipe.received)
    if tests:
        report.update(election=election, shuffled_bytes=NTEST*PERMUTATIONS)
    return training, report, elapsed


def fit(repo):
    train, report, timing = execute(repo)
    start = wall()
    student = Student(train)
    timing["fit_and_permutations_ns"] = wall()-start
    digest = sha256()
    for r in sorted(student.selected):
        digest.update(bytes([r, QUERIES.index(student.selected[r])]))
        for arm in QUERIES:
            for x in symbols(arm):
                prediction, miss = student.forecast(r, arm, x)
                digest.update(bytes((*prediction, int(miss))))
        for x in symbols(student.selected[r]):
            digest.update(student.control(r, x))
    report.update(teachers=len(train), decision=digest.hexdigest(), selected=Counter(student.selected.values()),
                  loo_utility=student.loo, permutations=PERMUTATIONS)
    return report, timing, student


def study(repo, stage):
    start = wall()
    require(stage in ("train", "test"), "explicit phase")
    report, clocks, student = fit(repo)
    times = dict(train=clocks)
    if stage == "test":
        require(report == json.loads((HERE/"lock.json").read_text()), "frozen training before tests")
        _, report, times["test"] = execute(repo, student)
    times["total_ns"] = wall()-start
    return report, times


if __name__ == "__main__":
    results, timing = study(Path(sys.argv[1]), sys.argv[2])
    print(json.dumps(results, sort_keys=True, indent=2))
    print(json.dumps(timing, sort_keys=True, indent=2), file=sys.stderr)
