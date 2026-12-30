"""Run the local multi-process, crash-window and quorum tests."""
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from contextlib import closing
from fractions import Fraction
from itertools import combinations
from pathlib import Path
from tempfile import TemporaryDirectory
import json
import multiprocessing as mp
import os
import sqlite3

from witness import bootstrap, Log, LostReply, NoQuorum, MEMBERS, QUORUM, path
from accounting import (
    AWARD, CAP, SLOTS, SOURCE, ALPHA, INITIAL, Event, issue, replay, submit,
    observe, candidate, expected,
)


def invariant(state):
    v = state.view()
    assert v["free"] >= 0 and v["spent"] + v["free"] + v["held"] == INITIAL
    assert v["spent"] == AWARD * sum(
        item.status in ("used", "stopped") for item in state.jobs.values()
    )
    assert all((item.status in ("used", "stopped")) == (j in state.applied)
               for j, item in state.jobs.items())
    assert sorted(x.ordinal for x in state.jobs.values()) == list(range(1, len(state.jobs)+1))
    assert Fraction(v["risk"]) == sum(
        (ALPHA / item.ordinal / (item.ordinal+1) for item in state.jobs.values()), Fraction()
    ) <= ALPHA
    if state.retired:
        assert not any(item.status in ("held", "used") for item in state.jobs.values())


def read(base, name, live=MEMBERS):
    s = submit(base, Event(name, "barrier", "reader"), live)
    invariant(s)
    return s


def init(barrier):
    global gate
    gate = barrier


def wave(base, worker, data):
    gate.wait(40)
    replies = Counter()
    for event in data:
        # Vary the visible majority. All writers use identical trusted code.
        live = tuple(i for i in MEMBERS if i != worker % 5)
        s = submit(base, event, live)
        invariant(s)
        replies[s.result] += 1
    return os.getpid(), replies


def launch(base, batches):
    ctx = mp.get_context("spawn")
    options = dict(mp_context=ctx, initializer=init, initargs=(ctx.Barrier(len(batches)),))
    with ProcessPoolExecutor(len(batches), **options) as pool:
        jobs = [pool.submit(wave, base, j, data) for j, data in enumerate(batches)]
        pids, counters = zip(*(j.result() for j in jobs))
    assert len(set(pids)) == len(batches)
    return dict(sorted(sum(counters, Counter()).items()))


def run(root):
    base = root / "witnesses"
    bootstrap(base)
    for name in ("one", "two"):
        (root / f"{name}.model").write_bytes(candidate(name))
    everyone = list(range(SLOTS))
    batches = [[issue(f"r{job}", "reserve", job) for job in everyone] for _ in range(6)]
    reservations = launch(base, batches)
    assert sum(reservations.values()) == 108
    assert set(reservations) <= {"reserved", "repeat"} and reservations.get("reserved", 0) <= 18
    held = read(base, "after-reserve")
    assert all(held.first_outcome(e) == "reserved" for e in batches[0])
    assert held.view()["held"] == INITIAL and held.view()["risk"] == "9/190"
    # Only a consumer can supply an independent application observation in this model.
    ctx = mp.get_context("spawn")
    with ProcessPoolExecutor(1, mp_context=ctx) as pool:
        receipts = [pool.submit(observe, root, j, "one").result() for j in everyone]
    assert receipts == [expected(j, "one") for j in everyone]
    with closing(sqlite3.connect(root/"consumer.sqlite3")) as db:
        assert db.execute("SELECT COUNT(*) FROM observations").fetchone() == (18,)
    claim = issue("misbound", "apply", 1, receipt=receipts[0])
    assert submit(base, claim).result == "rejected"
    assert submit(base, issue("version", "apply", 1, name="two",
                              receipt=receipts[1])).result == "unavailable"
    assert submit(base, issue("r1", "reserve", 1, name="two")).result == "conflict"
    assert submit(base, issue("r1b", "reserve", 1, name="two")).result == "occupied"
    # Simulate loss of an owner's entire derived cache after a committed use.
    before = submit(base, issue("a0", "apply", 0, receipt=receipts[0]))
    assert before.result == "adopted"
    cache = root/"owner-view.sqlite3"
    with closing(sqlite3.connect(cache)) as db, db:
        db.execute("CREATE TABLE cache(summary TEXT)")
        db.execute("INSERT INTO cache VALUES (?)", (json.dumps(before.view()),))
    cache.unlink()
    with closing(sqlite3.connect(cache)) as db:
        assert db.execute("SELECT COUNT(*) FROM sqlite_master").fetchone() == (0,)
    rebuilt = read(base, "rebuilt", (2, 3, 4))
    assert rebuilt.view() == before.view()
    assert submit(base, issue("again", "apply", 0, receipt=receipts[0])).result == "unavailable"
    # Transfer group 0, which includes both used and still pending jobs.
    moved = submit(base, Event("handoff", "handoff", "registry", 0), (0, 1, 2))
    assert moved.result == "moved" and moved.epoch == [1, 0, 0]
    assert submit(base, issue("late", "apply", 3, receipt=receipts[3]),
                  (2, 3, 4)).result == "stale"
    assert submit(base, issue("twice", "apply", 0, epoch=1,
                              receipt=receipts[0])).result == "unavailable"
    # Fresh request IDs compete for the same logical uses.
    ids = list(range(1, 9))
    batches = [[issue(f"w{p}-{j}", "apply", j, int(j%3 == 0), receipt=receipts[j])
                for j in ids] for p in range(6)]
    claims = launch(base, batches)
    assert sum(claims.values()) == 48
    assert set(claims) <= {"adopted", "unavailable", "repeat"}
    assert claims.get("adopted", 0) <= 8
    used = read(base, "after-adopt")
    first = Counter(used.first_outcome(e) for batch in batches for e in batch)
    assert first == {"adopted": 8, "unavailable": 40}
    for col in range(len(ids)):
        assert sum(used.first_outcome(batch[col]) == "adopted" for batch in batches) == 1
    assert used.view()["spent"] == 3276 and used.view()["held"] == 3600
    # A delivery to only two replicas cannot reach the revocation cut.
    withdrawal = Event("withdrawal", "withdraw", SOURCE)
    try:
        submit(base, withdrawal, (0, 1))
    except NoQuorum:
        pass
    else:
        raise AssertionError("Quorum required")
    applied = submit(base, withdrawal, (0, 1, 2))
    assert applied.result == "withdrawn"
    # All retries use a different majority and open a fresh coordinator.
    rejected = 0
    for j in everyone:
        age = int(j%3 == 0)
        late = issue(f"d{j}", "apply", j, age, receipt=receipts[j])
        assert submit(base, late, (2, 3, 4)).result == "retired"
        rejected += 1
    final = read(base, "after-late", (1, 3, 4))
    assert applied.view() == final.view()
    assert final.view()["spent"] == 3276 and final.view()["free"] == 3924
    counts = Counter(x.status for x in final.jobs.values())
    assert counts == {"stopped": 9, "cancelled": 9}
    return dict(witnesses=len(MEMBERS), quorum=QUORUM, writers=6, independent_consumer_rows=18,
                reservation_submissions=sum(reservations.values()), reserved_slots=len(held.jobs),
                new_request_same_slot_first_outcomes=dict(sorted(first.items())),
                cache_recovery_equal=True, handoff_epochs=final.epoch,
                held_before_withdraw=used.view()["held"], history=final.view()["spent"],
                unused=final.view()["free"], risk=final.view()["risk"],
                statuses=dict(sorted(counts.items())), rejected_after_cut=rejected,
                actual_payment=0, production_authority=False)


def loss_windows(root):
    """Try every size-three recovery subset and every cut in the five writes."""
    totals = []
    for cut in range(6):
        recovered = 0
        for i, group in enumerate(combinations(MEMBERS, QUORUM)):
            base = root / f"w{cut}-{i}"
            bootstrap(base)
            assert submit(base, issue("r", "reserve", 0)).result == "reserved"
            old = issue("a", "apply", 0, receipt=expected(0, "one"))
            try:
                submit(base, old, cut=cut)
            except LostReply:
                pass
            else:
                raise AssertionError("Expected lost reply")
            # Learn or supersede the incomplete entry before cancelling.
            state = submit(base, issue("c", "cancel", 0), group)
            committed = int(bool(state.applied))
            assert committed == int(bool(set(group) & set(range(cut))))
            assert committed or cut < QUORUM
            recovered += committed
            retry = submit(base, old, (0, 3, 4))
            assert retry.view() == state.view() and retry.result in ("repeat", "unavailable")
            stable = read(base, "fresh")
            assert stable.view() == retry.view()
            assert stable.view()["spent"] in (0, AWARD)
        totals.append(recovered)
    return totals


def remote_revoke(root):
    """Contrast an unobserved client request against an ordered withdrawal."""
    d = root / "order"
    bootstrap(d)
    for j in (0, 1):
        submit(d, issue(f"r{j}", "reserve", j))
    delayed = Event("later", "withdraw", SOURCE)
    # Notice exists only on the source endpoint.
    try:
        submit(d, delayed, (3, 4))
    except NoQuorum:
        pass
    else:
        raise AssertionError
    a = submit(d, issue("a", "apply", 0, receipt=expected(0, "one")), (0, 1, 2))
    assert a.result == "adopted"
    b = submit(d, delayed, (2, 3, 4))
    assert b.result == "withdrawn" and b.jobs[0].status == "stopped"
    c = submit(d, issue("b", "apply", 1, receipt=expected(1, "one")), (0, 1, 2))
    assert c.result == "retired" and b.view() == c.view()
    # Missing witness files stay offline. They are never silently regenerated.
    for i in (0, 1, 2):
        path(d, i).unlink()
    try:
        read(d, "lost")
    except NoQuorum:
        pass
    else:
        raise AssertionError("Missing majority must stall")
    assert not any(path(d, i).exists() for i in (0, 1, 2))
    return dict(before_delivery=a.result, at_cut=b.result, after_cut=c.result, absent_majority="stop")


def no_first_response(root):
    """A different coordinator may recover the first writer's unfinished value."""
    d = root / "silent"
    bootstrap(d)
    submit(d, issue("reserve", "reserve", 0))
    intent = issue("use", "apply", 0, receipt=expected(0, "one"))
    try:
        submit(d, intent, cut=1)
    except LostReply:
        pass
    else:
        raise AssertionError
    other = submit(d, intent, (0, 1, 2))
    retried = submit(d, intent, (2, 3, 4))
    assert other.result == retried.result == "repeat"
    assert other.first_outcome(intent) == retried.first_outcome(intent) == "adopted"
    assert retried.first_outcome(issue("use", "cancel", 0)) == "conflict"
    assert retried.first_outcome(issue("unknown", "reserve", 1)) == "unknown"
    retired = submit(d, Event("stop", "withdraw", SOURCE))
    assert retired.first_outcome(intent) == "adopted" and retired.jobs[0].status == "stopped"
    assert retired.view()["spent"] == AWARD
    return dict(delivered=[other.result, retried.result], first=retired.first_outcome(intent),
                held_status=retired.jobs[0].status, total=retired.view()["spent"])


def run_all():
    with TemporaryDirectory() as t:
        root = Path(t)
        result = run(root)
        result["lost_reply_recovered_out_of_ten"] = loss_windows(root)
        result["delayed_notice"] = remote_revoke(root)
        result["no_first_response"] = no_first_response(root)
        return result


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Enable Python assertions")
    print(json.dumps(run_all(), sort_keys=True, indent=2))
