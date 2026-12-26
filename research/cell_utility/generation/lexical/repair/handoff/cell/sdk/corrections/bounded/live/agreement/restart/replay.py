"""Reproducible local crash trials with published aggregates only."""
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter_ns
import json
import os
import sys

from .durable import initialize, inspect, open_db, Refused, restore, revoke, space, WIDTH
from .engine import CTX, FAULTS, Pair, SEQ


def steps(tasks):
    for task in tasks:
        for trial in task:
            yield b"B"
            for group in trial:
                yield b"M"+bytes(m for m, _ in group)
                yield b"R"+bytes(y for _, y in group)
            yield b"E"
    yield b"F"


def sample():
    batch = ((1, 1),)
    return (((batch,)*(WIDTH+1),),)


def state(folder):
    db = open_db(folder, "sender")
    logged = db.execute("SELECT i,op,output FROM intents ORDER BY i").fetchall()
    accepted = db.execute("SELECT seq,request,reply FROM accepted ORDER BY seq").fetchall()
    db.close()
    db = open_db(folder, "reader")
    latest = db.execute("SELECT seq,request,reply,snapshot,completed FROM latest").fetchone()
    consumed = db.execute("SELECT seq,first,last FROM consumed ORDER BY seq").fetchall()
    db.close()
    model = restore(latest[3])
    assert all(seq == j for j, (seq, _, _) in enumerate(accepted, 1))
    assert all(seq == j for j, (seq, _, _) in enumerate(logged, 1))
    assert len(accepted) <= latest[0] <= len(accepted)+1
    assert len(consumed) == model.stats["delivered"]
    last, confirmed = 0, 0
    for index, first, finish in consumed:
        assert first == last+1 and finish >= first
        last = finish
        if index <= len(accepted):
            assert accepted[index-1][1][:1] == b"W"
            confirmed = finish
    assert last == model.stats["events"]
    info = dict(commands=len(logged), acknowledgements=len(accepted),
                pending=sum(result is None for _, _, result in logged),
                consumed=last, confirmed=confirmed, deliveries=len(consumed),
                receiver_closed=bool(latest[4]), model_bytes=len(latest[3]))
    return info, (logged, accepted, latest, consumed)


def refused(folder, version=None):
    try:
        pair = Pair(folder, version=version) if version else Pair(folder)
    except Refused:
        return True
    pair.close()
    return False


def after_crash(folder, index, op, phase, exits):
    before, snapshot = state(folder)
    assert before["pending"] == 1
    assert before["consumed"] >= before["confirmed"]
    assert exits == (81, 82)
    peak = space(folder)
    reader_seq = snapshot[2][0]
    assert reader_seq-before["acknowledgements"] == int(phase != "before")
    assert refused(folder, "different") and state(folder)[1] == snapshot
    t = perf_counter_ns()
    replacement = Pair(folder)
    ready = perf_counter_ns()
    assert replacement.known+1 == index and replacement.reused <= before["acknowledgements"]
    assert replacement.confirmed <= before["confirmed"]
    answer = replacement.step(index, op)
    end = perf_counter_ns()
    assert answer is not None and replacement.metrics[3] == int(phase != "before")
    after, newstate = state(folder)
    assert after["pending"] == 0 and after["consumed"] == after["confirmed"]
    assert after["confirmed"] >= before["confirmed"]
    assert all(new[:len(old)] == old for new, old in ((newstate[1], snapshot[1]), (newstate[3], snapshot[3])))
    retried = newstate[1][before["acknowledgements"]]
    restart = dict(before=before, after=after, pending_db=peak,
                   stop_codes=list(exits), version_refused=True, sender_replayed=replacement.known,
                   cached_replies=replacement.metrics[4], duplicate_rpc=replacement.metrics[3],
                   extra_request_bytes=4+len(retried[1]), resend_tx=replacement.metrics[1],
                   resend_rx=replacement.metrics[2])
    time = dict(spawn_and_rebuild=ready-t, retry=end-ready, recovery=end-t)
    return replacement, answer, restart, time


def run_case(tasks, phase):
    with TemporaryDirectory(prefix="public-restart-") as folder:
        start = perf_counter_ns()
        initialize(folder)
        empty = space(folder)
        pair = Pair(folder, phase)
        setup = pair.ready
        resumed, resume_times, predictions = None, None, []
        for index, op in enumerate(steps(tasks), 1):
            answer = pair.step(index, op)
            if answer is None:
                assert phase in FAULTS and resumed is None
                exits = pair.close()
                pair, answer, resumed, resume_times = after_crash(folder, index, op, phase, exits)
            if op[:1] == b"M":
                predictions.append(answer)
        assert op == b"F"
        terminal = answer
        confirmed = pair.metrics[0]
        pair.close()
        end = perf_counter_ns()
        stats, signature = state(folder)
        retained = space(folder)
        assert stats["receiver_closed"] and stats["confirmed"] == stats["consumed"] == confirmed
        assert confirmed == sum(map(len, predictions)) == SEQ.unpack(terminal[:4])[0]
        observed = (group for task in tasks for trial in task for group in trial)
        wrong = sum(y != p for chosen, group in zip(predictions, observed, strict=True)
                    for p, (_, y) in zip(chosen, group, strict=True))
        assert wrong == SEQ.unpack(terminal[4:])[0]
        assert stats["pending"] == 0
        tick = perf_counter_ns()
        check = Pair(folder)
        assert check.known == index and check.confirmed == confirmed
        assert check.step(index, op) == terminal and check.metrics[1:4] == (0, 0, 0)
        check.close()
        elapsed = perf_counter_ns()-tick
        assert state(folder)[1] == signature
        tx = sum(len(req)+4 for _, req, _ in signature[1])
        rx = sum(len(reply)+1 for _, _, reply in signature[1])
        report = dict(final=stats, fresh_db=empty, retained=retained, terminal_repeat=True,
                      wire=dict(tx=tx, rx=rx, total=tx+rx+(resumed["extra_request_bytes"] if resumed else 0)),
                      wrong=SEQ.unpack(terminal[4:])[0], fault=phase, restart=resumed)
        timing = dict(first_ready=setup, run_with_probes=end-start, final_reopen=elapsed,
                      interruption=resume_times)
        return report, timing, signature


def compare(tasks, phases):
    outcome, cost, reference = run_case(tasks, "none")
    results, costs = {"none": outcome}, {"none": cost}
    for phase in phases:
        record, timing, actual = run_case(tasks, phase)
        assert reference == actual
        assert outcome["final"] == record["final"] and outcome["wrong"] == record["wrong"]
        results[phase] = record
        costs[phase] = timing
    return results, costs


def stop_withdrawing(folder):
    revoke(folder, partial=True)
    os._exit(83)


def withdrawal():
    with TemporaryDirectory(prefix="public-retire-") as folder:
        initialize(folder)
        pair = Pair(folder, "after")
        for i, op in enumerate(steps(sample()), 1):
            if pair.step(i, op) is None:
                break
        assert pair.close() == (81, 82)
        old, _ = state(folder)
        pre = space(folder)
        actor = CTX.Process(target=stop_withdrawing, args=(folder,))
        actor.start()
        actor.join()
        assert actor.exitcode == 83
        actor.close()
        assert [r[3] for r in inspect(folder)] == [1, 0]
        partial = space(folder)
        assert partial["sender_blobs"] == 0 and partial["reader_blobs"] > 0
        assert refused(folder) and refused(folder)
        assert [r[3] for r in inspect(folder)] == [1, 1]
        post = space(folder)
        for side, names in (("sender", ("intents", "accepted")), ("reader", ("latest", "consumed"))):
            db = open_db(folder, side)
            for table in names:
                assert db.execute("SELECT count(*) FROM "+table).fetchone()[0] == 0
            db.close()
        return dict(before=old, pre=pre, partial=partial, post=post, opens_refused=2, exit_code=83)


def run(repo):
    # Import the archive reader only in this non-worker process.
    from ......telemetry import corpus
    start = perf_counter_ns()
    data, _ = corpus.load(repo, True)
    dev = {k: v[37:] for k, v in data.items()}
    assert len(dev) == 18 and all(len(v) == 37 for v in dev.values())
    keys = (*corpus.PRIMARY, *sorted(k for k in dev if k not in corpus.PRIMARY))
    reports, timings = {}, {}
    reports["synthetic"], timings["synthetic"] = compare(sample(), FAULTS)
    reports["withdrawal"] = withdrawal()
    for i, key in enumerate(keys):
        reports[key], timings[key] = compare(dev[key][:1], (FAULTS[i % len(FAULTS)],))
    reports["long"], timings["long"] = compare(dev["gpt"], ("finish",))
    return reports, dict(wall=perf_counter_ns()-start, times=timings)


if __name__ == "__main__":
    values, timing = run(Path(sys.argv[1]))
    print(json.dumps(values, indent=2, sort_keys=True))
    print(json.dumps(timing, indent=2, sort_keys=True), file=sys.stderr)
