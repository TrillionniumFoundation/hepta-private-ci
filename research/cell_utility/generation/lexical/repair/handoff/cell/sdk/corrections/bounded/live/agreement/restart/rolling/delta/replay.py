"""Compare the same confirmed requests, normal recovery, and synthetic hard exits."""
from collections import Counter
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from time import perf_counter_ns

from ...durable import Refused, open_db
from ...replay import steps
from .. import snapshot
from ..engine import CUTS
from ..replay import RESTARTS, add, retained, toy
from ..writes.instrumentation import calibration
from . import state, transport as t

ROOT = Path(__file__).resolve().parent


def space(root, mode):
    report = retained(root)
    db = open_db(root, "reader")
    columns = ("snapshot",) if mode == "existing" else state.KEYS
    expression = "+".join("length("+field+")" for field in ("request", "reply", *columns))
    report["reader_body"] = db.execute("SELECT coalesce(sum("+expression+"),0) FROM latest").fetchone()[0]
    db.close()
    return report


def final(root, mode):
    signature, stats = t.canonical(root, mode)
    assert signature[3] and signature[1] == b"F"
    assert stats["live_wrong"] == stats["actual_wrong"] and not stats["changed"]
    return signature, stats


def execute(tasks, mode):
    with TemporaryDirectory(prefix="public-columns-") as root:
        t.create(root, mode)
        logs = dict(sender=Counter(), reader=Counter())
        cold = perf_counter_ns()
        channel = t.pair(root, mode)
        startup = perf_counter_ns()-cold
        responses, checkpoints, starts = [], [], {}
        trials = 0
        for i, op in enumerate(steps(tasks), 1):
            reply = channel.step(i, op)
            assert reply is not None
            responses.append(reply)
            if op != b"E":
                continue
            trials += 1
            if trials in RESTARTS:
                confirmed = channel.metrics[0]
                add(logs, channel.close())
                check = t.canonical(root, mode)
                checkpoints.append(check[0])
                assert check[1]["events"] == confirmed
                tick = perf_counter_ns()
                channel = t.pair(root, mode)
                assert channel.known == i and channel.confirmed == confirmed
                assert channel.step(i, op) == reply
                starts[trials] = perf_counter_ns()-tick
                assert channel.metrics[1:4] == (0, 0, 0)
                assert t.canonical(root, mode) == check
        add(logs, channel.close())
        signature, stats = final(root, mode)
        for measures in logs.values():
            assert 0 < measures["db_wchar"] <= measures["wchar"]
            assert 0 < measures["db_syscw"] <= measures["syscw"]
        reader = logs["reader"]
        assert reader["transactions"] == reader["commits"] == signature[0]
        assert reader["logical"] == sum(reader[k] for k in ("ack", "head", "reports", "methods"))
        assert logs["sender"]["transactions"] == 2*len(responses)+signature[0]
        assert logs["sender"]["snapshots"] == trials//t.K and trials == len(tasks)*4 == 148
        result = dict(work=logs, retained=space(root, mode), trials=trials, events=stats["events"],
                      wrong=stats["live_wrong"], windows=stats["delivered"], first_ns=startup,
                      restart_ns=starts, inputs=len(responses))
        return result, (responses, checkpoints, signature)


def cut(mode, fault):
    with TemporaryDirectory(prefix="columns-cut-") as root:
        t.create(root, mode)
        channel = t.pair(root, mode, fault)
        result, info = [], None
        for i, op in enumerate(steps(toy()), 1):
            reply = channel.step(i, op)
            if reply is None:
                assert info is None
                channel.close()
                db = open_db(root, "sender")
                trial, = db.execute("SELECT trial FROM checkpoint").fetchone()
                pending, = db.execute("SELECT count(*) FROM intents WHERE output IS NULL").fetchone()
                db.close()
                tick = perf_counter_ns()
                channel = t.pair(root, mode)
                reply = channel.step(i, op)
                info = dict(base_trial=trial, pending=pending, reused=channel.metrics[4],
                            duplicate=channel.metrics[3], redispatched=channel.metrics[1],
                            elapsed_ns=perf_counter_ns()-tick)
                assert reply and channel.known == i-1+int(fault == "after_commit")
                assert pending == int(fault != "after_commit")
                assert info["duplicate"] == int(fault in ("reader_ack", "end_receipt"))
                assert trial == (8 if fault in ("after_commit", "end_receipt") else 4)
            result.append(reply)
        channel.close()
        signature, stats = final(root, mode)
        assert stats["events"] == stats["delivered"] == 9
        return info, (result, signature)


def refused(root, mode, version=None):
    try:
        channel = t.pair(root, mode, version=version)
    except Refused:
        return True
    channel.close()
    return False


def safeguards(mode):
    with TemporaryDirectory(prefix="columns-withdraw-") as root:
        t.create(root, mode)
        channel = t.pair(root, mode)
        for i, op in enumerate(steps(toy()), 1):
            assert channel.step(i, op)
        channel.close()
        other = state.NAMES[(state.NAMES.index(mode)+1) % len(state.NAMES)]
        summary = dict(old=refused(root, mode, "old"), incompatible=refused(root, other))
        db = open_db(root, "sender")
        with db:
            db.execute("UPDATE checkpoint SET trial=trial-1")
        summary["mismatched_checkpoint"] = refused(root, mode)
        with db:
            db.execute("UPDATE checkpoint SET trial=trial+1")
        db.close()
        reader = open_db(root, "reader")
        with reader:
            reader.execute("UPDATE latest SET seq=seq-1")
        summary["reader_behind"] = refused(root, mode)
        with reader:
            reader.execute("UPDATE latest SET seq=seq+2")
        summary["reader_ahead"] = refused(root, mode)
        with reader:
            reader.execute("UPDATE latest SET seq=seq-1")
        reader.close()
        assert not refused(root, mode)
        before = space(root, mode)
        snapshot.stop(root, partial=True)
        partial = space(root, mode)
        summary["disabled"] = refused(root, mode)
        cleared = space(root, mode)
        assert all(summary.values())
        assert not cleared["checkpoint"]+cleared["tail"]+cleared["reader_body"]
        assert partial["checkpoint"] == partial["tail"] == 0 and partial["reader_body"] > 0
        for side, tables in (("sender", ("intents", "accepted", "checkpoint")), ("reader", ("latest", "consumed"))):
            db = open_db(root, side)
            for table in tables:
                assert db.execute("SELECT count(*) FROM "+table).fetchone() == (0,)
            db.close()
        return dict(refused=summary, before=before, partial=partial, cleared=cleared)


def synthetic():
    reference = None
    outputs = {}
    for mode in state.NAMES:
        _, normal = cut(mode, "none")
        if reference is None:
            reference = normal
        assert normal == reference
        trials = {}
        for fault in CUTS:
            stats, sample = cut(mode, fault)
            assert stats and sample == reference
            trials[fault] = stats
        outputs[mode] = dict(cuts=trials, controls=safeguards(mode))
    return outputs


def study(repo):
    from ........telemetry import corpus
    prior = json.loads((ROOT.parent/"writes"/"results.json").read_text())["streams"]
    tick = perf_counter_ns()
    dataset, _ = corpus.load(repo, True)
    results = {}
    for i, key in enumerate(corpus.PRIMARY):
        tasks = dataset[key][37:]
        assert len(tasks) == 37
        row, reference = {}, None
        start = i % len(state.NAMES)
        for mode in state.NAMES[start:]+state.NAMES[:start]:
            out, result = execute(tasks, mode)
            if reference is None:
                reference = result
            assert reference == result
            old = prior[key][str(t.K)]
            assert all(out[k] == old[k] for k in ("trials", "events", "wrong", "windows"))
            if mode == "existing":
                for side in ("sender", "reader"):
                    assert old["work"][side]["logical"] == out["work"][side]["logical"]
                assert old["retained"] == out["retained"]
            row[mode] = out
        results[key] = row
    return dict(streams=results, control=calibration(), synthetic=synthetic(), wall_ns=perf_counter_ns()-tick)


if __name__ == "__main__":
    if sys.argv[1] == "--synthetic":
        print(json.dumps(synthetic(), sort_keys=True, indent=2))
    else:
        print(json.dumps(study(Path(sys.argv[1])), sort_keys=True, indent=2))
