"""Use a real input-ledger restart whenever an operation had been admitted."""
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter_ns

from ...durable import Refused, inspect, open_db
from ...replay import steps
from ..combine.recover import double
from ..combine import sender
from ..delta.replay import final, space
from ..host import client, storage
from ..replay import toy
from .authority import Channel, initialize, inspect_prefix, MODES, CUTS

FAULTS = client.HOST_CUTS+CUTS
PREFIX = dict(before_admission=(0, 0, 0), after_admission=(1, 0, 0), reply_received=(0, 0, 0),
              published=(0, 0, 0), reader_ack=(1, 0, 1), before_commit=(1, 0, 1),
              second_staged=(1, 1, 1), end_receipt=(1, 0, 1), first_ack=(1, 1, 0))


def cut(mode, fault, dual=False):
    with TemporaryDirectory(prefix="sole-cut-") as root:
        initialize(root, mode)
        channel = Channel(root, mode, fault)
        outcome, outputs = None, []
        for index, op in enumerate(steps(double() if dual else toy()), 1):
            result = channel.step(index, op)
            if result is None:
                assert channel.failed and outcome is None
                channel.close()
                prefix = inspect_prefix(root, mode)
                if mode == "sole":
                    assert prefix == PREFIX[fault]
                db = open_db(root, "sender")
                unfinished, = db.execute("SELECT count(*) FROM intents WHERE output IS NULL").fetchone()
                db.close()
                assert unfinished == int(mode == "duplicate" and fault in CUTS)
                tick = perf_counter_ns()
                channel = Channel(root, mode)
                result = channel.step(index)
                if fault == "before_admission":
                    assert result == b""
                    result = channel.step(index, op)
                assert result
                qs, qr, lower_sent, lower_returned, duplicate = channel.detail
                assert duplicate == int(fault in ("reader_ack", "end_receipt", "second_staged", "before_commit"))
                outcome = dict(unfinished=unfinished, source_required=fault == "before_admission", prefix=prefix,
                               sent=qs, returned=qr, lower_sent=lower_sent, lower_returned=lower_returned,
                               duplicate=duplicate, ns=perf_counter_ns()-tick)
            outputs.append(result)
        channel.close()
        signature, stats = final(root, "delta")
        assert stats["events"] == stats["delivered"] == (2 if dual else 9)
        assert (outcome is None) == (fault == "none")
        return outcome, (outputs, signature)


def refused(action):
    try:
        item = action()
    except Refused:
        return True
    if hasattr(item, "close"):
        item.close()
    return False


def safeguards():
    with TemporaryDirectory(prefix="sole-required-") as root:
        initialize(root, "sole")
        host = Path(root)/"host.sqlite"
        temp = Path(root)/"absent.sqlite"
        host.rename(temp)
        checks = dict(missing=refused(lambda: Channel(root, "sole")), no_recreate=not host.exists(),
                      ram=refused(lambda: client.Host(root, "ram", "combined")))
        temp.rename(host)
        db = storage.host_db(root)
        with db:
            db.execute("DELETE FROM last")
        checks["no_row"] = refused(lambda: Channel(root, "sole"))
        with db:
            db.execute("INSERT INTO last VALUES (1,0,?,NULL)", (b"",))
        db.close()
        channel = Channel(root, "sole", "second_staged")
        for i, op in enumerate(steps(double()), 1):
            if channel.step(i, op) is None:
                break
        channel.close()
        expected = (1, 1, 1)
        assert inspect_prefix(root, "sole") == expected
        checks["legacy"] = refused(lambda: Channel(root, "duplicate"))
        checks["downstream_only"] = refused(lambda: sender.pair(root, "combined"))
        host.rename(temp)
        checks["missing_midway"] = refused(lambda: Channel(root, "sole"))
        temp.rename(host)
        db = storage.host_db(root)
        with db:
            db.execute("UPDATE last SET i=i-1")
        checks["behind"] = refused(lambda: Channel(root, "sole"))
        with db:
            db.execute("UPDATE last SET i=i+2")
        checks["ahead"] = refused(lambda: Channel(root, "sole"))
        with db:
            db.execute("UPDATE last SET i=i-1")
        db.close()
        assert inspect_prefix(root, "sole") == expected
        restored = Channel(root, "sole")
        assert restored.step(i) and restored.detail[-1] == 1
        restored.close()
        assert all(checks.values())
        return checks


def stop_test(side):
    with TemporaryDirectory(prefix="sole-stopped-") as root:
        initialize(root, "sole")
        channel = Channel(root, "sole")
        for index, op in enumerate(steps(toy()), 1):
            assert channel.step(index, op)
        channel.close()
        db = storage.host_db(root) if side == "host" else open_db(root, side)
        with db:
            db.execute("UPDATE meta SET disabled=1")
        db.close()
        assert refused(lambda: Channel(root, "sole"))
        cleared = space(root, "delta")
        assert not any(cleared[k] for k in ("tail", "reader_body", "checkpoint"))
        assert all(item[3] for item in inspect(root))
        db = storage.host_db(root)
        assert db.execute("SELECT count(*) FROM last").fetchone() == (0,)
        db.close()
        return True


def synthetic():
    references = {dual: cut("duplicate", "none", dual)[1] for dual in (False, True)}
    rows = {}
    for mode in MODES:
        rows[mode] = {}
        for fault in FAULTS:
            dual = fault in ("first_ack", "second_staged")
            data, trace = cut(mode, fault, dual)
            assert trace == references[dual]
            rows[mode][fault] = data
    return dict(cuts=rows, required=safeguards(), withdrawal={k: stop_test(k) for k in ("host", "sender", "reader")})
