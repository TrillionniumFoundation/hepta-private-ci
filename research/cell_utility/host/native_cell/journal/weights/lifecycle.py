"""Four public synthetic contexts. No solver receives held-out outcomes."""
from collections import Counter
from dataclasses import replace
from secrets import token_hex
import subprocess

from host import LEARN, SHADOW
from host.native_cell.exercise import rejects
from host.native_cell.utility.replay import enroll
from stream_owner import require
from ..bridge import opened
from ..execute import Fixture, teach
from .codec import COLD, Program, pack, words
from .registry import Registry, serve
from .restart import restart


async def lesson(registry, reader, index, winner):
    grant = registry.allow(LEARN, index, approved=True)
    market = Fixture(winner)
    require(registry.context(grant) == index, "binding precedes learning")
    # The observer receives only visible events. The trainer consumes counts after commit.
    log = await teach(registry.owner, grant, market, ("S", "D"), token_hex(32), approved=True)
    require(log in ("Y", "EY"), "one eligible option by construction")
    with rejects(ValueError):
        registry.current(reader)
    version = registry.publish(reader, incremental=True)
    return grant, version, len(log)


async def chosen(store, reader, bundle, index, winner, *, task=None):
    action = store.decide(reader, bundle, index)
    market = Fixture(winner)
    finished = await serve(store, reader, bundle, task or token_hex(32), market, action,
                           approved=True)
    require(market.actual[0] == action and finished.endswith("Y"), "served through native weights")
    return len(finished)


async def checks(folder, worker, cell, head):
    path = folder/"lifecycle.sqlite"
    program = Program(head)
    control = Counter()
    with opened(path, worker, cell, create=True) as owner:
        store = Registry(owner, program, create=True)
        with rejects(ValueError):
            store.allow(LEARN, 1)
        reader = store.allow(SHADOW, 0, approved=True)
        extra = enroll(owner, SHADOW)
        with rejects(PermissionError):
            store.publish(extra)
        baseline = store.publish(reader)
        reads = [await chosen(store, reader, baseline, 1, "D")]
        a, first, _ = await lesson(store, reader, 1, "D")
        require(words(first.weights) == (2048, 0, 0, -1024), "single update")
        require(program.read(pack(first.stamp, COLD), 1, group="receipt") == "S",
                "reissued baseline cannot change action")
        for broken in (replace(first, weights=first.weights[:-1]),
                       replace(first, weights=COLD),
                       replace(first, stamp=baseline.stamp),
                       replace(first, manifest=baseline.manifest)):
            with rejects(subprocess.CalledProcessError):
                program.read(broken, 1, group="refused")
                raise AssertionError("wrong binding")
            control["bad_layout_or_binding"] += 1
        old_key = token_hex(32)
        reads.append(await chosen(store, reader, first, 1, "D", task=old_key))
        answers, restart_cost = restart(store, reader, first)
        require(answers == ["S", "D", "S", "S"], "fresh process")
        with rejects(ValueError):
            await chosen(store, reader, first, 1, "D", task=old_key)
        b, second, _ = await lesson(store, reader, 2, "D")
        require(words(second.weights) == (2048, 2048, 0, -1024), "retained first row")
        with rejects(ValueError):
            store.decide(reader, second, 1, barrier=lambda: owner.revoke(a[2]))
        with rejects(ValueError):
            store.current(reader, first)
        kept = store.publish(reader)
        require(words(kept.weights) == (0, 2048, 0, -1024), "only still permitted source")
        reads.append(await chosen(store, reader, kept, 1, "D"))
        independent, _ = restart(store, reader, kept)
        require(independent == ["S", "S", "D", "S"], "retained readback")
        _, retrained, _ = await lesson(store, reader, 1, "D")
        require(retrained.weights == second.weights and retrained.pin != second.pin, "new version")
        reads.append(await chosen(store, reader, retrained, 1, "D"))
        with rejects(ValueError):
            store.publish(reader, barrier=lambda: owner.revoke(b[2]))
        with rejects(ValueError):
            store.current(reader)
        live = store.publish(reader)
        with rejects(PermissionError):
            store.decide(reader, live, 1, barrier=lambda: owner.revoke(reader[2]))
        require(reads == [2, 1, 2, 1], "intervention")
    with opened(folder/"never-included.sqlite", worker, cell, create=True) as owner:
        fresh = Registry(owner, program, create=True)
        other = fresh.allow(SHADOW, 0, approved=True)
        fresh.publish(other)
        _, singleton, _ = await lesson(fresh, other, 2, "D")
        require(kept.weights == singleton.weights and kept.pin != singleton.pin, "independent clean build")
    return dict(reads=reads, restart_matches=True, retained_byte_equal=True,
                swapped_or_invalid_rejected=control["bad_layout_or_binding"],
                restored_after_retrain=True, stale_or_withdrawn_applied=0,
                restart=restart_cost, native=program.meter,
                words_changed_once=sum(a != b for a, b in zip(words(first.weights), words(COLD))))
