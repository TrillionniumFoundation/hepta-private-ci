"""Measure per-trial recovery and whole-program reopening on the prior training partition."""
from collections import Counter
import json
from pathlib import Path
from statistics import median
import sys
from tempfile import TemporaryDirectory
from time import perf_counter_ns, process_time_ns

from ..durable import open_db, restore, Refused
from ..replay import steps
from .engine import CheckpointPair, CUTS
from .snapshot import INTERVALS, create, verify, probe, stop, record

RESTARTS = (64, 127, 148)


def retained(root):
    sender = open_db(root, "sender")
    checkpoint = sender.execute("SELECT coalesce(sum(length(body)),0) FROM checkpoint").fetchone()[0]
    history = sender.execute("SELECT coalesce(sum(length(op)+coalesce(length(output),0)),0) FROM intents").fetchone()[0]
    replies = sender.execute("SELECT coalesce(sum(length(request)+length(reply)),0) FROM accepted").fetchone()[0]
    sender.close()
    reader = open_db(root, "reader")
    state = reader.execute("SELECT coalesce(sum(length(snapshot)+length(request)+length(reply)),0) "
                           "FROM latest").fetchone()[0]
    reader.close()
    p = Path(root)
    return dict(checkpoint=checkpoint, tail=history+replies, reader_body=state,
                sender_bytes=(p/"sender.sqlite").stat().st_size,
                reader_bytes=(p/"reader.sqlite").stat().st_size,
                retained=sum(f.stat().st_size for f in p.iterdir()))


def final(root):
    peer = open_db(root, "reader")
    columns = peer.execute("SELECT seq,request,reply,snapshot,completed FROM latest").fetchone()
    peer.close()
    assert columns[-1] and columns[1] == b"F"
    state = restore(columns[3])
    assert state.stats["live_wrong"] == state.stats["actual_wrong"] and not state.stats["changed"]
    return columns, state.stats


def distribution(data):
    return dict(count=len(data), total=sum(data), median=median(data), maximum=max(data), minimum=min(data))


def add(meters, info):
    for side, group in info.items():
        meters[side].update(group)


def run_stream(tasks, interval):
    output = []
    with TemporaryDirectory(prefix="public-snapshot-") as root:
        create(root, interval)
        pair = CheckpointPair(root, interval)
        meters = dict(sender=Counter(), reader=Counter())
        cpu, wall, seen, actions, traffic = [], [], [], [], []
        peak, starts = Counter(), {}
        startup = pair.ready
        for i, op in enumerate(steps(tasks), 1):
            result = pair.step(i, op)
            assert result is not None
            output.append(result)
            if op != b"E":
                continue
            a, b = perf_counter_ns(), process_time_ns()
            age, replayed, cached, acknowledged = probe(root, interval, i)
            cpu.append(process_time_ns()-b)
            wall.append(perf_counter_ns()-a)
            assert acknowledged == pair.metrics[0] and age == (len(cpu) % interval if interval else len(cpu))
            seen.append(age)
            actions.append(replayed)
            traffic.append(cached)
            for name, value in retained(root).items():
                peak[name] = max(peak[name], value)
            if len(cpu) in RESTARTS:
                add(meters, pair.close())
                t = perf_counter_ns()
                pair = CheckpointPair(root, interval)
                assert pair.known == i and pair.confirmed == acknowledged
                assert pair.step(i, op) == result and pair.metrics[1:4] == (0, 0, 0)
                starts[len(cpu)] = dict(ready=pair.ready, elapsed=perf_counter_ns()-t,
                                        suffix=age, replayed=replayed, cached=cached)
        add(meters, pair.close())
        signature, stats = final(root)
        assert len(cpu) == len(tasks)*4 == 148
        assert meters["sender"]["snapshots"] == (len(cpu)//interval if interval else 0)
        report = dict(first_ready=startup, restarts=starts, work=meters, peak=peak, final=retained(root),
                      suffix=distribution(seen), input_replay=distribution(actions),
                      acknowledged_replay=distribution(traffic), restore_ns=distribution(cpu),
                      wall_ns=distribution(wall), events=stats["events"], wrong=stats["live_wrong"],
                      windows=stats["delivered"], trials=len(cpu), cross_ops=signature[0])
        return report, (output, signature)


def toy():
    batch = ((1, 1),)
    trial = (batch,)
    return ((trial,)*4, (trial,)*4, (trial,))


def cut(fault):
    with TemporaryDirectory(prefix="snapshot-cut-") as root:
        create(root, 4)
        pair = CheckpointPair(root, 4, fault)
        result, info = [], None
        for i, op in enumerate(steps(toy()), 1):
            reply = pair.step(i, op)
            if reply is None:
                assert info is None
                pair.close()
                verify(root, 4)
                db = open_db(root, "sender")
                _, _, trial, _ = record(db, 4)
                pending, = db.execute("SELECT count(*) FROM intents WHERE output IS NULL").fetchone()
                db.close()
                pair = CheckpointPair(root, 4)
                reply = pair.step(i, op)
                info = dict(base_trial=trial, pending=pending, reused=pair.metrics[4],
                            duplicate=pair.metrics[3], redispatched=pair.metrics[1])
                assert reply and pair.known == i-1+int(fault == "after_commit")
            result.append(reply)
        pair.close()
        signature, stats = final(root)
        assert stats["events"] == stats["delivered"] == 9
        return info, (result, signature)


def should_refuse(root, k, version=None):
    try:
        verify(root, k, version) if version else verify(root, k)
    except Refused:
        return True
    return False


def safeguards():
    with TemporaryDirectory(prefix="snapshot-old-") as root:
        create(root, 4)
        pair = CheckpointPair(root, 4)
        for i, op in enumerate(steps(toy()), 1):
            assert pair.step(i, op)
        pair.close()
        summary = dict(cadence=should_refuse(root, 1), version=should_refuse(root, 4, "old"))
        db = open_db(root, "sender")
        with db:
            db.execute("UPDATE checkpoint SET trial=trial-1")
        summary["mismatched_checkpoint"] = should_refuse(root, 4)
        with db:
            db.execute("UPDATE checkpoint SET trial=trial+1")
        db.close()
        reader = open_db(root, "reader")
        with reader:
            reader.execute("UPDATE latest SET seq=seq-1")
        summary["reader_behind"] = should_refuse(root, 4)
        with reader:
            reader.execute("UPDATE latest SET seq=seq+2")
        summary["reader_ahead"] = should_refuse(root, 4)
        with reader:
            reader.execute("UPDATE latest SET seq=seq-1")
        reader.close()
        verify(root, 4)
        before = retained(root)
        stop(root, partial=True)
        partial = retained(root)
        summary["disabled"] = should_refuse(root, 4)
        cleared = retained(root)
        assert all(summary.values())
        assert not cleared["checkpoint"]+cleared["tail"]+cleared["reader_body"]
        assert partial["checkpoint"] == 0 and partial["reader_body"] > 0
        return dict(refused=summary, before=before, partial=partial, cleared=cleared)


def synthetic():
    _, control = cut("none")
    output = {}
    for fault in CUTS:
        info, actual = cut(fault)
        assert info and control == actual
        output[fault] = info
    return dict(cuts=output, controls=safeguards())


def study(repo):
    from .......telemetry import corpus
    t = perf_counter_ns()
    training, _ = corpus.load(repo, True)
    results = {}
    for index, key in enumerate(corpus.PRIMARY):
        stream = training[key][37:]
        assert len(stream) == 37
        owner = {}
        reference = None
        for interval in INTERVALS[index:]+INTERVALS[:index]:
            measured, signature = run_stream(stream, interval)
            if reference is None:
                reference = signature
            assert signature == reference
            owner[interval] = measured
        results[key] = owner
    return dict(streams=results, synthetic=synthetic(), wall_ns=perf_counter_ns()-t)


if __name__ == "__main__":
    print(json.dumps(study(Path(sys.argv[1])), sort_keys=True, indent=2))
