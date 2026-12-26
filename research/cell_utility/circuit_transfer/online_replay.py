"""Ingest fit-only archived episodes through isolated, ephemeral Hepta hosts."""
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from contextlib import closing
import multiprocessing
from pathlib import Path
from tempfile import TemporaryDirectory
import time

import numpy as np

from teachers import NAMES, load, prefix, require
from host import Controller, LEARN, SHADOW
from stream_owner import simulation_events, recompute


def relay(host, source, fit, preview, domain, ep):
    group = prefix.root([source, prefix.task_root(domain, ep["task_id"])])
    session = host.start(source, group, ep["trial"], learn=fit, shadow=preview)
    count = Counter()
    prev, last = None, None
    for event in simulation_events(ep):
        kind = event["kind"]
        if kind == "end":
            status = session.finish(success=event["success"])
            count[status] += 1
            return count
        if kind == "assistant" and prev in ("user", "tool"):
            count["possible"] += 1
            if last:
                count["suggestions"] += 1
                count["hits"] += int(last.label == event["action"])
        last = session.push(event)
        if event["seq"] == 0:
            require(session.push(event) == last, "callback retry")
        prev = kind
        count["events"] += 1
    raise ValueError("missing end")


def worker(folder, domain, name, train):
    _, all_episodes = load(folder, domain, name)
    episodes = [ep for ep in all_episodes if prefix.task_root(domain, ep["task_id"]) in train]
    source = prefix.root(["simulation", domain, name])
    count = Counter()
    rows = []
    with TemporaryDirectory() as tmp:
        db = Path(tmp) / "local.sqlite"
        with closing(Controller(db, domain, create=True)) as host:
            until = int(time.time()) + 3600
            fit = host.grant(source, LEARN, until=until, approved=True)
            shadow = host.grant(source, SHADOW, until=until, approved=True)
            for i, ep in enumerate(episodes):
                current = relay(host, source, fit, shadow, domain, ep)
                count.update(current)
                if ep["reward_info"]["reward"] == 1:
                    rows.extend(prefix.project(domain, name, ep))
                if i == 0:
                    now = host.version(source, shadow)
                    retry = relay(host, source, fit, shadow, domain, ep)
                    require(retry["duplicate"] == 1 and not retry["suggestions"]
                            and host.version(source, shadow) == now, "non-idempotent replay")
                    count["duplicates_rejected"] += 1
            _, revision, total, version = host._store._read()
            require(count["failed"] + count["learned"] == len(episodes), "coverage")
            require(revision == count["learned"], "version")
            require(np.array_equal(total, recompute(domain, rows)), "online/batch mismatch")
            count["written_positions"] = len(rows)
        with closing(Controller(db, domain)) as host:
            require(host.version(source, shadow) == version, "reopen")
            require(host.withdraw(source) == 2 and not host._store._read()[2].any(), "withdraw")
            try:
                host.version(source, shadow)
            except PermissionError:
                count["revocations_verified"] += 1
            else:
                raise ValueError("stale preview")
    return dict(count), total


def run(folder, study):
    with ProcessPoolExecutor(max_workers=4, mp_context=multiprocessing.get_context("spawn")) as pool:
        jobs = {n: pool.submit(worker, folder, study.domain, n, study.blocks[0]) for n in NAMES}
        return {n: job.result() for n, job in jobs.items()}


if __name__ == "__main__":
    from teachers import prepare
    import sys
    data, task = sys.argv[1:]
    print({key: pair[0] for key, pair in run(data, prepare(data, task)).items()})
