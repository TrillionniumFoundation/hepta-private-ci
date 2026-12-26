"""Deliberate exits in public toy streams. Restarts submit the cursor only."""
from tempfile import TemporaryDirectory
from time import perf_counter_ns

from ...durable import Refused, inspect
from ...replay import steps
from ..delta.replay import final, space as downstream_space
from ..combine.recover import double
from ..replay import toy
from .client import Host, CUTS
from .storage import MODES, bootstrap, host_db, stop, space, verify

CASES = tuple((mode, strategy) for mode in MODES for strategy in ("separate", "combined"))


def cut(mode, strategy, fault, dual=False):
    with TemporaryDirectory(prefix="upstream-cut-") as root:
        bootstrap(root, mode)
        host = Host(root, mode, strategy, fault)
        info, output = None, []
        for index, op in enumerate(steps(double() if dual else toy()), 1):
            result = host.step(index, op)
            if result is None:
                assert host.failed and info is None
                host.close()
                tick = perf_counter_ns()
                host = Host(root, mode, strategy)
                result = host.step(index)
                stored = bool(result)
                assert stored == (mode != "ram" and fault != "before_admission")
                if not stored:
                    assert result == b""
                    result = host.step(index, op)
                sent, returned, lower_sent, lower_returned, duplicate = host.detail
                assert result and duplicate == int(fault in ("reader_ack", "end_receipt", "second_staged")
                                                   or (fault == "before_commit" and strategy == "combined"))
                local = fault == "published" and mode == "output"
                assert (not sent) == local
                info = dict(host_found=stored, source_required=not stored, served_from_host=local,
                            sent=sent, returned=returned, lower_sent=lower_sent, lower_returned=lower_returned,
                            duplicate=duplicate, recovery_ns=perf_counter_ns()-tick)
            output.append(result)
        host.close()
        signature, stats = final(root, "delta")
        assert stats["events"] == stats["delivered"] == (2 if dual else 9)
        assert (info is None) == (fault == "none")
        return info, (output, signature)


def refused(root, mode):
    try:
        verify(root, mode)
    except Refused:
        return True
    return False


def safeguards(mode, strategy, through):
    with TemporaryDirectory(prefix="upstream-disable-") as root:
        bootstrap(root, mode)
        host = Host(root, mode, strategy)
        for i, op in enumerate(steps(toy()), 1):
            assert host.step(i, op)
        host.close()
        db = host_db(root)
        with db:
            db.execute("UPDATE last SET i=i+2")
        progress = refused(root, mode)
        with db:
            db.execute("UPDATE last SET i=i-2")
            db.execute("UPDATE meta SET version=version||'old'")
        version = refused(root, mode)
        with db:
            db.execute("UPDATE meta SET version=substr(version,1,length(version)-3)")
        db.close()
        verify(root, mode)
        before = space(root, mode)["body"]
        stop(root, mode, through)
        after = downstream_space(root, "delta")
        disabled = refused(root, mode)
        cleared = downstream_space(root, "delta")
        assert before and progress and version and disabled and all(row[3] for row in inspect(root))
        assert not space(root, mode)["body"] and not sum(cleared[k] for k in ("tail", "checkpoint", "reader_body"))
        assert after["reader_body"] and bool(after["checkpoint"]) == (through == 1)
        return dict(progress=progress, version=version, disabled=disabled, cleared=True, retained=space(root, mode))


def synthetic():
    reference = {}
    for dual in (False, True):
        _, reference[dual] = cut("ram", "separate", "none", dual)
    rows = {}
    for mode, strategy in CASES:
        logs = {}
        for fault in CUTS:
            dual = fault == "second_staged"
            summary, observed = cut(mode, strategy, fault, dual)
            assert reference[dual] == observed
            logs[fault] = summary
        controls = [] if mode == "ram" else [safeguards(mode, strategy, n) for n in (1, 2)]
        rows.setdefault(mode, {})[strategy] = dict(cuts=logs, controls=controls)
    return rows
