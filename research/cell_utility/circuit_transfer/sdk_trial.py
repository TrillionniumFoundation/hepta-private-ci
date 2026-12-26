"""Measure acceptance, exact fit, deletion and teacher-forced action matches."""
import asyncio
from collections import Counter
from importlib.metadata import version
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

import numpy as np

from sdk_fixture import MARK, local, permits, prefix, problems, require, run


def readd(entries):
    """Independent, non-incremental reference for these at-most-four-tool requests."""
    names = prefix.ACTIONS["retail"]
    result = np.zeros((2, 65, 65+len(names)), dtype=np.int64)
    for request, reverse in entries:
        order = request.plan[::-1] if reverse else request.plan
        ids = [names.index(name) for name in order]
        for i, label in enumerate([*ids, 0]):
            x = np.zeros(65, dtype=np.int64)
            x[0:3] = [i > 0, i < 2, i >= 4]
            if i:
                x[8+ids[i-1]] = 1
                x[[24+n for n in ids[:i]]] = 1
            x[[40+prefix.CUES.index(n) for n in request.cues]] = 1
            x[64] = 1
            row = np.concatenate((x, np.eye(len(names), dtype=np.int64)[label]))
            result[int(i > 0)] += x[:, None] * row
    return result


def checked(host, entries):
    data = host._store._read()[2]
    require(np.array_equal(data, readd(entries)), "independent matrix")
    return int(data[:, 64, 64].sum())


def clean(folder, keys):
    for path in Path(folder).iterdir():
        raw = path.read_bytes()
        require(all(x.encode() not in raw for x in [MARK, *keys]), "unexpected literal")


def unit(i, name="concurrency"):
    return prefix.root(["agent-host-fixture", name, i])


async def simultaneous(mode, n):
    # A common depth isolates the commit race from changes in task length.
    request = next(p for p in problems("fit") if len(p.plan) == 2)
    with TemporaryDirectory() as tmp, local(tmp) as host:
        keys = [permits(host) for _ in range(n)]
        barrier = asyncio.Barrier(n)
        results = await asyncio.wait_for(asyncio.gather(*(
            run(host, keys[i], unit(i), mode, request, i, backward=bool(i%2), barrier=barrier)
            for i in range(n))), timeout=90)
        require(all(r["verified"] for r in results), "host task")
        accepted = [i for i, r in enumerate(results) if r["status"] == "learned"]
        rows = checked(host, [(request, i%2) for i in accepted])
        retried = 0
        for i in accepted:
            retry = await run(host, keys[i], unit(i), mode, request, i, backward=bool(i%2))
            require(retry["status"] == "duplicate", "same unit")
            retried += 1
        checked(host, [(request, i%2) for i in accepted])
        for i in range(0, n, 2):
            require(host.withdraw(keys[i][0]) == 2, "withdraw")
        half = checked(host, [(request, i%2) for i in accepted if i%2])
        for i in range(1, n, 2):
            require(host.withdraw(keys[i][0]) == 2, "withdraw rest")
        checked(host, [])
        clean(tmp, [x for pair in keys for x in pair])
        return dict(n=n, mode=mode, verified=n, status=dict(Counter(r["status"] for r in results)),
                    learned_rows=rows, replay_duplicates=retried, after_even_removed=half,
                    restored=True)


def add(results):
    return {key: sum(row[key] for row in results) for key in
            ("actions", "offers", "hits", "verified", "calls")}


async def panels():
    with TemporaryDirectory() as tmp, local(tmp) as host:
        keys = [permits(host), permits(host)]
        learned = []
        rows = []
        for teacher in range(2):
            for i, item in enumerate(problems("fit")):
                record = await run(host, keys[teacher], unit(i, str(teacher)), "arrival",
                                   item, i+teacher*100, backward=bool(teacher))
                require(record["verified"] and record["status"] == "learned", "fit")
                learned.append((item, teacher))
                checked(host, learned)
            rows.append(checked(host, learned))
        snapshots = []
        for state in ("both", "second", "empty"):
            before = host._store._read()[-1]
            for teacher in range(2):
                for panel in ("familiar", "compose"):
                    records = [await run(host, keys[1], unit(i, panel), "shadow", item,
                                         i+400, backward=bool(teacher))
                               for i, item in enumerate(problems(panel))]
                    require(all(r["verified"] and r["status"] == "observed" for r in records),
                            "shadow assessment")
                    snapshots.append(dict(active=state, teacher=teacher, panel=panel, **add(records)))
            require(before == host._store._read()[-1], "shadow modified state")
            if state == "both":
                host.withdraw(keys[0][0])
                checked(host, learned[40:])
            if state == "second":
                host.revoke(keys[1][1])
                checked(host, [])
        clean(tmp, [x for pair in keys for x in pair])
        return dict(rows=rows, fit_runs=len(learned), observations=snapshots)


def offline_only():
    def guard(event, args):
        if event in ("socket.connect", "socket.getaddrinfo"):
            raise RuntimeError("network outside the fixture")
    sys.addaudithook(guard)


async def trial():
    versions = {package: version(package) for package in ("openai-agents", "openai", "numpy")}
    require(versions["openai-agents"] == "0.30.0", "sdk version")
    return dict(versions=versions, python=sys.version.split()[0],
                groups=[await simultaneous(mode, n) for mode in ("off", "learn", "arrival", "shadow")
                        for n in (1, 2, 4, 8, 16, 32)], imitation=await panels())


if __name__ == "__main__":
    offline_only()
    print(json.dumps(asyncio.run(trial()), sort_keys=True, separators=(",", ":")))
