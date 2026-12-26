"""Bounded public simulation only. All telemetry, credentials and structure records stay local."""
import asyncio
from importlib.metadata import version
import json
import sys
import tempfile
from time import perf_counter_ns as now

from host import SHADOW
from host.native_cell.exercise import offline
from host.native_cell.utility.replay import enroll
from host.native_cell.utility.windows import load
from stream_owner import require
from .codec import encode, NATIVE, PLAIN
from .protocol import REF, HEADER, readout, OK, DENY
from .trial import PARTS, session


def conflicts(panel, estimates, ids, wires, actual):
    link = panel.link
    before = link.totals()
    for name in PARTS:
        ref = REF.pack(ids[name], NATIVE, 0)
        different = ((),) if actual != ((),) else ((1,),)
        wire = HEADER.pack(ids[name], NATIVE, 0, len(different))+encode(different, estimates[name][1])
        link.check("conflict", b"P"+wire, DENY)
        require(link.ask("retained", b"V"+ref)[:1] == OK, "original answer lost")
    key = ids["B"]
    owner, shadow = panel.owners["B"], panel.grants["B"]
    # Hold the proposed publication between decoding and the final authorization check.
    delayed = HEADER.pack(key, PLAIN, 1, len(actual))+encode(actual, estimates["B"][1])
    link.check("hold", b"S"+delayed)
    require(owner.host.withdraw(panel.foreign["B", "claude"][0]) == 1, "foreign source removed")
    link.check("no_release", b"F", DENY)
    link.check("expired_source", b"P"+wires["B"], DENY)
    link.check("expired_source", b"V"+REF.pack(key, NATIVE, 0), DENY)
    restored = readout(owner, shadow)
    require(restored[1:] == estimates["L"][1:], "local model was not restored")
    after = panel.bind("B", estimates["B"], restored, True)
    extra = enroll(owner, SHADOW)
    require(owner.revoke(extra[2]) == 1, "version change")
    latest = readout(owner, shadow)
    require(latest[0] != restored[0] and latest[1:] == restored[1:], "same-value test")
    equal = HEADER.pack(after, NATIVE, 0, len(actual))+encode(actual, latest[1])
    link.check("equal_values_old_epoch", b"P"+equal, DENY)
    # Registration alone cannot deliver events or reactivate any prior slot.
    panel.bind("B", restored, latest, True)
    for name in ("L", "M"):
        link.check("retained", b"P"+wires[name], b"D\x00")
        require(link.ask("retained", b"V"+REF.pack(ids[name], NATIVE, 0))[:1] == OK, "other slot lost")
    require(panel.owners["L"].revoke(panel.grants["L"][2]) == 1, "reader withdrawal")
    link.check("expired_reader", b"P"+wires["L"], DENY)
    link.check("expired_reader", b"V"+REF.pack(ids["L"], NATIVE, 0), DENY)
    link.check("retained", b"P"+wires["M"], b"D\x00")
    require(link.totals() == before, "evidence checks changed consumption")
    return dict(conflicts=3, stale_reader=True, duplicate_unchanged=True, other_partitions_readable=2,
                pending_cancelled=True, source_erased=True, same_values_old_epoch_refused=True)


async def evaluate(domain, worker, teachers, groups):
    start = now()
    first = None
    with session(domain, worker) as panel:
        await panel.prior(teachers)
        for episodes in groups:
            windows = episodes[0]
            if not windows:
                panel.usage.update(empty=1)
                continue
            estimates, ids, previous = await panel.prefix(windows[0], False)
            if len(windows) == 1:
                panel.usage.update(only_teaching=1)
                panel.reset(None, previous)
                continue
            if first is None:
                first = windows
            actual = await panel.observe(windows[1:], estimates)
            wires = panel.consume(actual, estimates, ids)
            panel.reset(wires, previous)
        primary = panel.finish()
    primary["wall_ns"] = now()-start
    require(first is not None, "no eligible first episode")
    begin = now()
    with session(domain, worker) as panel:
        await panel.prior(teachers)
        estimates, ids, _ = await panel.prefix(first[0], True)
        actual = await panel.observe(first[1:], estimates)
        wires = panel.consume(actual, estimates, ids)
        evidence = conflicts(panel, estimates, ids, wires, actual)
        replay = panel.finish()
    return dict(primary=primary, controls=dict(evidence=evidence, wall_ns=now()-begin, costs=replay["costs"],
                native=replay["native"], reader=replay["reader"], teaching=replay["training"]))


async def study(worker, archive):
    start = now()
    result = {}
    for domain in ("airline", "retail"):
        roster = None
        teachers = {}
        tick = now()
        for name in ("gpt", "claude"):
            roster, _, tasks = load(archive, domain, name, roster)
            teachers[name] = tuple(w for group in tasks for w in group[0])
        _, _, groups = load(archive, domain, "o4", roster)
        require(len(groups) >= 12, "old task coverage")
        elapsed = now()-tick
        result[domain] = await evaluate(domain, worker, teachers, groups[:12])
        result[domain]["loading_ns"] = elapsed
    return dict(domains=result, full_ns=now()-start, sdk=version("openai-agents"), external_calls=0)


if __name__ == "__main__":
    require(version("openai-agents") == "0.28.0", "pinned SDK")
    tempfile.gettempdir()
    with offline():
        result = asyncio.run(study(*sys.argv[1:]))
    print(json.dumps(result, indent=2, sort_keys=True))
