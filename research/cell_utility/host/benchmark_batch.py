"""Four producers on the same pinned observations. No foreign model or raw events."""
import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing, nullcontext
from hashlib import sha256
import json
from pathlib import Path
import tempfile
from threading import Barrier, get_ident
from time import perf_counter_ns

import numpy as np

from host import Controller, LEARN
from host.benchmark_inbox import HERE, prepare
from host.inbox import Inbox
from host.passive import Passive, Evidence, commitment, request
from prefix import DOMAINS, PINS, encoded, project, read, root, split, task_root
import stream_owner as stream
from stream_owner import require


PROTOCOL = "86a86f286099e2decfe2cd187281ae7d65efb0dbdaf30279dc5a2cf504c055b7"


def byte_count(ep):
    end = dict(seq=len(ep.events), kind="end", success=ep.success)
    return sum(len(encoded(item)) + 1 for item in (*ep.events, end))


def remaining(archive, domain):
    tasks, data = read(archive, domain, "gpt")
    train = set(split(tasks)[0])
    kept = [ep for ep in data if task_root(domain, ep["task_id"]) in train][:32]
    steps = [step for ep in kept if ep["reward_info"]["reward"] == 1
             for step in project(domain, "gpt", ep)]
    return stream.recompute(domain, steps)


def issue(registry, domain, episodes, tokens):
    items = []
    for ep in episodes:
        item = request(domain, ep.source, ep.group, ep.trial, tokens[ep.source])
        digest = commitment(domain, ep.events, success=ep.success)
        registry[item.source_id, item.unit] = Evidence(
            item.source_id, item.unit, digest, root(["frozen-simulation", PROTOCOL]),
            platform_suggested=False, model_selected=False, model_acted=False,
            model_stopped=False, model_scored=False, model_chose_to_keep=False)
        items.append(item)
    return items


def submit(ticket, ep, rendezvous=None):
    for event in ep.events:
        require(ticket.push(event), "unexpected foreground rejection")
    if rendezvous is not None:
        rendezvous.wait()
    require(ticket.finish(success=ep.success), "unexpected terminal rejection")
    return get_ident(), ticket.wait(30)


def collect(batch, i, episode, rendezvous):
    size = batch.collect(i, episode.events, success=episode.success)
    rendezvous.wait()
    return get_ident(), size


def four_jobs(jobs):
    result = [job.result(timeout=45) for job in jobs]
    require(len({tid for tid, value in result}) == 4, "four concurrent producers required")
    return [value for tid, value in result]


def trial(path, domain, episodes, target, remainder, passive):
    def clock():
        return 10
    registry = {}
    if passive:
        local = Passive(path, domain, lambda s, u: registry.get((s, u)), create=True, clock=clock)
        store = local._local._store
        queue = nullcontext()
    else:
        local = Controller(path, domain, create=True, clock=clock)
        store = local._store
        queue = Inbox(path, domain, capacity=2048, max_sessions=4, clock=clock)
    with closing(local), queue as inbox, ThreadPoolExecutor(max_workers=4) as pool:
        tokens = {}
        for source in sorted({ep.source for ep in episodes}):
            tokens[source] = (local.grant(source, until=100, approved=True) if passive else
                              local.grant(source, LEARN, until=100, approved=True))
        setup = 0
        if passive:
            start = perf_counter_ns()
            items = issue(registry, domain, episodes, tokens)
            setup = perf_counter_ns() - start
        first, retries, repeated = Counter(), Counter(), []
        packed_bytes = 0
        start = perf_counter_ns()
        for offset in range(0, len(episodes), 4):
            group = episodes[offset:offset+4]
            barrier = Barrier(4, timeout=20)
            if passive:
                batch = local.begin(tuple(items[offset:offset+4]))
                sizes = four_jobs([pool.submit(collect, batch, i, ep, barrier)
                                   for i, ep in enumerate(group)])
                packed_bytes += sum(sizes)
                outcomes = batch.commit()
            else:
                tickets = [inbox.start(ep.source, ep.group, ep.trial, learn=tokens[ep.source])
                           for ep in group]
                outcomes = four_jobs([pool.submit(submit, ticket, ep, barrier)
                                      for ticket, ep in zip(tickets, group, strict=True)])
            first.update(outcomes)
            for ep, status in zip(group, outcomes, strict=True):
                if status == "stale":
                    require(not passive, "passive conflict")
                    repeated.append(ep)
                    ticket = inbox.start(ep.source, ep.group, ep.trial, learn=tokens[ep.source])
                    retries[submit(ticket, ep)[1]] += 1
        wall = perf_counter_ns() - start
        expected = Counter("learned" if ep.success else "failed" for ep in episodes)
        completed = first + retries
        require(completed.pop("stale", 0) == len(repeated) and completed == expected, "completion")
        _, revision, actual, _ = store._read()
        require(store.db.execute("SELECT count(*) FROM seen").fetchone()[0] == len(episodes),
                "seen inventory")
        require(np.array_equal(actual, target) and stream.heads(actual) == stream.heads(target),
                "final model")
        start = perf_counter_ns()
        require(local.withdraw(root(["source", "claude"])) == 1, "withdrawal")
        withdrawal = perf_counter_ns() - start
        restored = store._read()[2]
        require(np.array_equal(restored, remainder) and stream.heads(restored) == stream.heads(remainder),
                "remaining model")
        return dict(mode="passive" if passive else "inbox", first=first, retries=retries,
                    completed=completed, initial_processed=len(episodes)-len(repeated),
                    replayed_callbacks=sum(len(ep.events) for ep in repeated),
                    replayed_bytes=sum(byte_count(ep) for ep in repeated), packed_bytes=packed_bytes,
                    version_increments=revision, final_model=root(stream.heads(actual)),
                    after_withdrawal=root(stream.heads(restored)), wall_ns=wall,
                    setup_ns=setup, withdrawal_ns=withdrawal,
                    episodes_per_second=len(episodes)*1e9/wall)


def run(archive):
    require(sha256((HERE / "BATCH_PROTOCOL.md").read_bytes()).hexdigest() == PROTOCOL
            and root(PINS) == stream.INPUTS, "changed experiment or input")
    previous = json.loads((HERE / "inbox_results.json").read_bytes())
    require(all(sha256((HERE / name).read_bytes()).hexdigest() == digest
                for name, digest in previous["sources"].items()), "changed comparator")
    data = {}
    for domain in DOMAINS:
        episodes, target = prepare(archive, domain)
        remainder = remaining(archive, domain)
        runs = []
        for i in range(3):
            for passive in ((False, True) if i % 2 == 0 else (True, False)):
                with tempfile.TemporaryDirectory() as tmp:
                    runs.append(trial(Path(tmp) / "batch", domain, episodes, target, remainder, passive))
        data[domain] = dict(episodes=len(episodes), callbacks=sum(len(ep.events) for ep in episodes),
                            original_logical_bytes=sum(byte_count(ep) for ep in episodes),
                            steps=int(target[:,64,64].sum()), runs=runs)
    return dict(protocol=PROTOCOL, inputs=stream.INPUTS, domains=data,
                sources={name: sha256((HERE / name).read_bytes()).hexdigest()
                         for name in ("passive.py", "benchmark_batch.py")})


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    args = parser.parse_args()
    print(json.dumps(run(args.archive), indent=2, sort_keys=True))
