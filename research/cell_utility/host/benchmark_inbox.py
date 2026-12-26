"""Frozen measurement of local callbacks. Only the pinned training split is read."""
import argparse
from collections import Counter
from contextlib import closing, nullcontext
from dataclasses import dataclass
from hashlib import sha256
import json
from pathlib import Path
import tempfile
from time import perf_counter_ns

import numpy as np

from host import Controller, LEARN
from host.inbox import Inbox
from prefix import DOMAINS, PINS, project, read, root, split, task_root
import stream_owner as stream
from stream_owner import require


HERE = Path(__file__).resolve().parent
PROTOCOL = "1a56c6683441317f11e0df5500db1174301243906c84ad7b82b508c82ccbe89f"
MODES = ("sync", "async_one", "async_four")


@dataclass(frozen=True)
class Episode:
    source: str
    group: str
    trial: int
    events: tuple
    success: bool


def prepare(archive, domain):
    teachers, targets = [], []
    for teacher in ("gpt", "claude"):
        tasks, data = read(archive, domain, teacher)
        train = set(split(tasks)[0])
        episodes = []
        for ep in data:
            task = task_root(domain, ep["task_id"])
            if task not in train:
                continue
            *events, end = stream.simulation_events(ep)
            episodes.append(Episode(root(["source", teacher]), root([teacher, task]), ep["trial"],
                                    tuple(events), end["success"]))
            if end["success"]:
                targets.extend(project(domain, teacher, ep))
            if len(episodes) == 32:
                break
        require(len(episodes) == 32, "insufficient training episodes")
        teachers.append(episodes)
    return [item for pair in zip(*teachers, strict=True) for item in pair], stream.recompute(domain, targets)


def timing(samples):
    times = sorted(samples)
    out = {f"p{p}_ns": times[(len(times)*p+99)//100-1] for p in (50, 95, 99)}
    return dict(out, count=len(times), total_ns=sum(times), max_ns=max(times))


class Run:
    def __init__(self, endpoint, tokens, mode):
        self.endpoint, self.tokens, self.mode = endpoint, tokens, mode
        self.push, self.finish = [], []
        self.open_ns = self.wait_ns = 0

    def batch(self, episodes):
        handles = []
        for ep in episodes:
            before = perf_counter_ns()
            session = self.endpoint.start(ep.source, ep.group, ep.trial, learn=self.tokens[ep.source])
            self.open_ns += perf_counter_ns() - before
            handles.append(session)
        for seq in range(max(len(ep.events) for ep in episodes)):
            for session, ep in zip(handles, episodes, strict=True):
                if seq < len(ep.events):
                    before = perf_counter_ns()
                    accepted = session.push(ep.events[seq])
                    self.push.append(perf_counter_ns() - before)
                    require(accepted is not False, "unexpected foreground rejection")
        outcomes = []
        for session, ep in zip(handles, episodes, strict=True):
            before = perf_counter_ns()
            result = session.finish(success=ep.success)
            self.finish.append(perf_counter_ns() - before)
            if self.mode == "sync":
                outcomes.append(result)
            else:
                require(result is True, "unexpected finish rejection")
        if self.mode != "sync":
            for session in handles:
                before = perf_counter_ns()
                outcomes.append(session.wait(30))
                self.wait_ns += perf_counter_ns() - before
        return outcomes

    def measure(self, episodes, width):
        first, retried = Counter(), Counter()
        before = perf_counter_ns()
        for index in range(0, len(episodes), width):
            cohort = episodes[index:index+width]
            statuses = self.batch(cohort)
            first.update(statuses)
            for ep, status in zip(cohort, statuses, strict=True):
                if status == "stale":
                    retried.update(self.batch([ep]))
        wall = perf_counter_ns() - before
        expected = Counter("learned" if ep.success else "failed" for ep in episodes)
        actual = first + retried
        require(actual.pop("stale", 0) == sum(retried.values()) and actual == expected,
                "unresolved or duplicate episode")
        return dict(mode=self.mode, wall_ns=wall, episodes_per_second=len(episodes)*1e9/wall,
                    first=first, retries=retried, completed=actual,
                    push=timing(self.push), finish=timing(self.finish),
                    open_wait_ns=self.open_ns, completion_wait_ns=self.wait_ns,
                    queue=None if self.mode == "sync" else self.endpoint.metrics())


def benchmark(path, domain, mode, episodes, target):
    width = 4 if mode == "async_four" else 1
    def fixed_clock():
        return 10
    with closing(Controller(path, domain, create=True, clock=fixed_clock)) as host:
        tokens = {source: host.grant(source, LEARN, until=500, approved=True)
                  for source in sorted({ep.source for ep in episodes})}
        context = (nullcontext(host) if mode == "sync" else
                   Inbox(path, domain, max_sessions=width, capacity=512*width, clock=fixed_clock))
        with context as endpoint:
            result = Run(endpoint, tokens, mode).measure(episodes, width)
        total = host._store._read()[2]
        require(np.array_equal(total, target) and stream.heads(total) == stream.heads(target),
                "final model differs from original batch fit")
        require(host._store.db.execute("SELECT count(*) FROM seen").fetchone()[0] == len(episodes),
                "episode inventory")
        result["model"] = root(stream.heads(total))
        return result


def run(archive):
    require(sha256((HERE / "INBOX_PROTOCOL.md").read_bytes()).hexdigest() == PROTOCOL
            and root(PINS) == stream.INPUTS, "changed experiment or inputs")
    data = {}
    for domain in DOMAINS:
        episodes, target = prepare(archive, domain)
        results = []
        for repeat in range(3):
            for mode in MODES[repeat:] + MODES[:repeat]:
                with tempfile.TemporaryDirectory() as tmp:
                    results.append(benchmark(Path(tmp) / "local", domain, mode, episodes, target))
        data[domain] = dict(episodes=len(episodes), steps=int(target[:, 64, 64].sum()),
                            training_callbacks=sum(len(ep.events) for ep in episodes), runs=results)
    return dict(protocol=PROTOCOL, inputs=stream.INPUTS, domains=data,
                sources={file: sha256((HERE / file).read_bytes()).hexdigest()
                         for file in ("controller.py", "inbox.py", "benchmark_inbox.py")})


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    args = parser.parse_args()
    print(json.dumps(run(args.archive), indent=2, sort_keys=True))
