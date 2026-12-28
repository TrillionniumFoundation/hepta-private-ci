"""Fixed routes, no content-dependent scheduling. Serialize only targeted relay packets."""
from collections import Counter
from dataclasses import dataclass
from secrets import token_bytes
from time import monotonic

import numpy as np

from ..runtime.pipes import Relay
from ..runtime.worker import END, F64, HOST, K, N, PERIOD, check, read
from .client import subscribed
from .deadlines import TimedOut, launch


@dataclass(frozen=True)
class Policy:
    mode: str
    faults: bool = False
    phase: int = 0


def routes(length, policy):
    events = [[] for _ in range(length)]
    stats = Counter()
    for tick in range(PERIOD, length, PERIOD):
        b = tick // PERIOD
        for dst in range(N):
            wanted = subscribed("edge" if policy.mode == "blackout" else policy.mode,
                                policy.phase, b, dst)
            for src in sorted(wanted):
                stats["requested"] += 1
                if policy.mode == "blackout" or (policy.faults and b in (5, 6)):
                    stats["blackout"] += 1
                    continue
                when, stamp = tick, tick
                if policy.faults and src == (dst + 1) % N:
                    if dst == b % N:
                        stats["omitted"] += 1
                        continue
                    if dst == (b + 1) % N:
                        when += 1
                        if when == length:
                            stats["after_end"] += 1
                            continue
                        stats["delayed"] += 1
                    if b > 1 and dst == (b + 2) % N:
                        stamp -= PERIOD
                        stats["expired"] += 1
                events[when].append((stamp, src, dst))
    return tuple(map(tuple, events)), stats


def execute(tasks, policy, *, audit=None, stall=False):
    length = len(tasks)
    plan, faults = routes(length, policy)
    run = token_bytes(8)
    if audit is None:
        audit = {}
    audit.update(complete=False, labels=[0] * length)
    scores = np.empty((length, N, 5, 2))
    decisions = []
    mask = np.zeros((length, N), dtype=np.uint8)
    with launch(length, run, policy.mode, policy.phase, audit, stall) as (procs, clock):
        relay = Relay(procs, run)
        for t, batch in enumerate(tasks):
            clock.arm(30 if t == 0 else 15)
            check(len(batch) == N, "number of slots")
            relay.returned.clear()
            if t and t % PERIOD == 0 and policy.mode != "off":
                for i in range(N):
                    relay.uploads[t, i] = relay.receive(b"U", i, t, 8 * K)
            for packet in plan[t]:
                relay.peer(*packet)
            sizes = []
            for i in range(N):
                x = batch[i][0]
                check(x.shape == (len(x), K) and np.isin(x, [0, 0.5, 1]).all(), "local input")
                sizes.append(len(x))
                relay.local(b"X", i, t, (2 * x).astype(np.uint8).tobytes())
            step = []
            for i in range(N):
                if stall and t == 1 and i == N - 1:
                    check(read(procs[i].stdout) == (b"H", run, i, HOST, t, b""), "stall marker")
                    audit["prior_receipts"] = len(relay.returned)
                    audit["ack"] = monotonic()
                    clock.arm(1.0)
                body = relay.receive(b"P", i, t, 1 + 8 * sizes[i])
                mask[t, i] = body[0]
                step.append(np.frombuffer(body[1:], dtype=F64))
            check(len(relay.returned) == N, "settlement barrier")
            decisions.append(step)
            for i in range(N):
                y = batch[i][1]
                check(y.shape == (sizes[i],) and np.isin(y, [0, 1]).all(), "settlement")
                relay.local(b"Y", i, t, y.astype(np.uint8).tobytes())
                audit["labels"][t] += 1
            for i in range(N):
                scores[t, i] = np.frombuffer(relay.receive(b"S", i, t, 80), dtype=F64).reshape(5, 2)
        final, discarded = [], 0
        for i in range(N):
            end = relay.receive(b"F", i, length, END.size + 8 * N)
            final.append(np.frombuffer(end[END.size:], dtype=F64))
            discarded += END.unpack(end[:END.size])[0]
        check(discarded == faults["delayed"] + faults["expired"], "delivery count")
        ops = relay.stats
        check(ops["M"]["frames"] == sum(map(len, plan)), "fanout")
        info = dict(traffic=ops, schedule=dict(faults), discarded=discarded,
                    exchange_bytes=ops["U"]["bytes"] + ops["M"]["bytes"],
                    total_bytes=sum(v["bytes"] for v in ops.values()))
    check(audit["complete"] and audit["reaped"] == N, "cleanup")
    return info, scores, decisions, mask, np.array(final), relay.uploads


def hang_test(tasks):
    audit = {}
    policy = Policy("edge", faults=True)
    try:
        execute(tasks, policy, audit=audit, stall=True)
    except TimedOut as exc:
        check(str(exc) == "receipt deadline" and "ack" in audit and
              audit["prior_receipts"] == N - 1, "unexpected timeout")
    else:
        raise AssertionError("expected stall")
    check(audit["labels"] == [N] + [0] * (len(tasks) - 1) and not audit["complete"],
          "state advanced without all receipts")
    check(audit["reaped"] == N and audit["cleanup_seconds"] <= 3, "cleanup bound")
    elapsed = audit["cleanup_start"] - audit["ack"]
    check(elapsed >= 0.99, "unexpected early deadline")
    baseline = execute(tasks, policy)
    restarted = execute(tasks, policy)
    check(baseline[0] == restarted[0] and baseline[5] == restarted[5], "replay traffic")
    for index in (1, 3, 4):
        check(np.array_equal(baseline[index], restarted[index], equal_nan=True), "replay results")
    for a, b in zip(baseline[2], restarted[2], strict=True):
        check(all(np.array_equal(x, y) for x, y in zip(a, b, strict=True)), "replay predictions")
    return dict(ack_to_timeout_s=elapsed, cleanup_s=audit["cleanup_seconds"],
                deadline_s=1, cleanup_limit_s=3, reaped=audit["reaped"],
                released_on_stall=audit["labels"][1], prior_receipts=audit["prior_receipts"],
                fresh_replay_exact=True)
