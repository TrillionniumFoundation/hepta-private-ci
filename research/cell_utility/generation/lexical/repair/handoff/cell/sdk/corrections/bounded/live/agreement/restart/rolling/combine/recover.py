"""Synthetic paired cuts; no external operations, secrets, or service calls."""
from tempfile import TemporaryDirectory
from time import perf_counter_ns
from unittest.mock import patch

from ...durable import open_db
from ...replay import steps
from ..delta import replay as prior, transport
from ..pages.layout import page
from ..replay import toy
from .sender import CASES, CUTS, pair


def double():
    trial = (((1, 3),), ((1, 1),))
    return ((trial,),)


def restart(root, mode, fault, index, op):
    db = open_db(root, "sender")
    trial, = db.execute("SELECT trial FROM checkpoint").fetchone()
    pending = db.execute("SELECT i,op FROM intents WHERE output IS NULL").fetchall()
    db.close()
    cached = fault in ("after_commit", "after_output")
    blank = mode == "combined" and fault == "before_local"
    assert pending == ([] if cached or blank else [(index, op)])
    tick = perf_counter_ns()
    channel = pair(root, mode)
    assert channel.known == index-1+int(cached)
    result = channel.step(index, op)
    elapsed = perf_counter_ns()-tick
    confirmed, sent, returned, duplicate, reused, _ = channel.metrics
    assert result and duplicate == int(fault in ("reader_ack", "end_receipt", "staged",
                                                  "second_staged", "before_commit") and
                                        (fault != "before_commit" or mode == "combined"))
    if cached:
        assert not sent and not returned
    if fault in ("first_ack", "second_staged"):
        assert reused == 2 and confirmed == 1
    return result, channel, dict(trial=trial, saved=len(pending), confirmed=confirmed, sent=sent, returned=returned,
                                 duplicate=duplicate, reused=reused, elapsed_ns=elapsed)


def cut(mode, fault, dual):
    with TemporaryDirectory(prefix="combine-cut-") as root:
        transport.create(root, "delta")
        channel = pair(root, mode, fault)
        info, responses = None, []
        for index, op in enumerate(steps(double() if dual else toy()), 1):
            result = channel.step(index, op)
            if result is None:
                assert info is None
                channel.close()
                result, channel, info = restart(root, mode, fault, index, op)
            responses.append(result)
        channel.close()
        signature, stats = prior.final(root, "delta")
        assert stats["events"] == stats["delivered"] == (2 if dual else 9)
        assert (info is None) == (fault == "none")
        return info, (responses, signature)


def safeguards(mode):
    def local_pair(root, layout, fault="none", version=None):
        if layout != "delta":
            return original(root, layout, fault, version)
        with patch.object(transport, "pair", original):
            return pair(root, mode, fault, version)

    original = transport.pair
    with patch.object(transport, "pair", local_pair):
        return prior.safeguards("delta")


def synthetic():
    out, references = {}, {}
    for size, mode in CASES:
        with page(size):
            details = {}
            for dual in (False, True):
                _, normal = cut(mode, "none", dual)
                assert normal == references.setdefault(dual, normal)
            for fault in CUTS:
                dual = fault in ("first_ack", "second_staged")
                report, signature = cut(mode, fault, dual)
                assert signature == references[dual]
                details[fault] = report
            out.setdefault(size, {})[mode] = dict(cuts=details, controls=safeguards(mode))
    return out
