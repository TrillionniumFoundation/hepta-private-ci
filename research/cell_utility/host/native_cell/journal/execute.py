"""One host-approved pair per task. Only the trusted harness receives a grant."""
from host import LEARN, SHADOW
from host.native_cell.exercise import rejects, trial
from host.native_cell.utility.replay import enroll
from stream_owner import require
from generation.lexical.repair.handoff.cell.sdk.corrections.bounded.live.agreement.restart.rolling.flex.agent import search
from .bridge import advance, opened

from collections import Counter
from dataclasses import replace
from secrets import token_hex
from time import perf_counter_ns


async def teach(owner, grant, market, pair, task, *, approved=False):
    require(approved is True and len(pair) == 2, "S-first local teaching")

    def record(agent):
        return owner.start(grant[0], task, 0, agent, learn=grant[1], approval=grant[2])

    return await search(market, pair, record=record, approved=approved)


async def apply(owner, grant, choice, market, pair, task, *, approved=False):
    """Serial host. A claim is consumed before dispatch even if the SDK fails later."""
    require(approved is True and len(pair) == 2, "explicit local application")
    owner.claim(grant, choice, task, approved=approved)
    order = pair if choice.action == "S" else pair[::-1]

    class Guard:
        def probe(self, query):
            owner.current(grant, choice)
            return market.probe(query)

    return await search(Guard(), order, approved=approved)


def stable(choice):
    return choice.version, choice.action, choice.checkpoint, choice.revision


def files(path):
    return {item.name: item.stat().st_size for item in path.iterdir() if item.is_file()}


class Fixture:
    """A private in-memory stand-in. No user data, no persistent effects."""
    def __init__(self, first="D"):
        self.first = first
        self.actual = []

    def probe(self, which):
        self.actual.append(which)
        return "Y" if which == self.first else "E"


async def lifecycle(folder, worker, cell):
    start = perf_counter_ns()
    path = folder/"host.sqlite"
    pair, sdk = ("S", "D"), Fixture()
    with opened(path, worker, cell, create=True) as owner:
        reader = owner.allow(SHADOW, approved=True)
        a, b = [owner.allow(LEARN, approved=True) for _ in range(2)]
        extra = enroll(owner, SHADOW)
        with rejects(PermissionError):
            owner.project(extra)
        with rejects(ValueError):
            owner.allow(LEARN)
        before = owner.project(reader)
        require(before.action == "S" and before.calls == 1, "cold read")
        with rejects(ValueError):
            await apply(owner, reader, before, sdk, pair, token_hex(32))
        require(not sdk.actual, "refuse before touching market")
        same = token_hex(32)
        cold = await apply(owner, reader, before, sdk, pair, same, approved=True)
        require(cold == "EY" and sdk.actual == list(pair), "two calls cold")
        require(await trial(owner, a, token_hex(32), batches=(1,), stop=True) == "stopped", "stop")
        require(await trial(owner, a, token_hex(32), batches=(1,), success=False) == "failed", "failed")
        require(stable(owner.reopen(reader)) == stable(before), "no vote")
        key = token_hex(32)
        taught = await teach(owner, a, Fixture(), pair, key, approved=True)
        require(taught == "EY" and owner.inspect(reader)[2] == "D", "one vote")
        with rejects(ValueError):
            await apply(owner, reader, before, sdk, pair, token_hex(32), approved=True)
        changed = owner.project(reader)
        require(changed.action == "D" and changed.calls == 2 and changed.replayed == 1,
                "one update plus equal-input probe")
        # Same unit, different visible method must conflict even with equal lengths.
        with rejects(ValueError):
            await trial(owner, a, key, batches=(1, 1))

        class Duplicate(Exception):
            pass

        def repeated(agent):
            observer = owner.start(a[0], key, 0, agent, learn=a[1], approval=a[2])

            class Replay:
                begin = observer.begin
                push = observer.push
                abort = observer.abort

                def finish(self, *args, **kwargs):
                    require(observer.finish(*args, **kwargs) == "duplicate", "exact replay")
                    raise Duplicate

            return Replay()

        with rejects(Duplicate):
            await search(Fixture(), pair, record=repeated, approved=True)
        require(owner.meter["teacher_processes"] == 1, "duplicate must not teach")
        version, old_gen, _ = owner.inspect(reader)
        size = files(folder/old_gen)
        restarted = owner.reopen(reader)
        require(stable(restarted) == stable(changed) and restarted.calls == 0
                and restarted.replayed == 3 and files(folder/old_gen) == size, "restart")
        with rejects(ValueError):
            await apply(owner, reader, restarted, sdk, pair, same, approved=True)
        with rejects(ValueError):
            await apply(owner, reader, replace(restarted, action="S"), sdk, pair,
                        token_hex(32), approved=True)
        require(len(sdk.actual) == 2, "rejected effects")
        warm = await apply(owner, reader, restarted, sdk, pair, token_hex(32), approved=True)
        require(warm == "Y" and sdk.actual[-1] == "D", "changed SDK action")
        with rejects(ValueError):
            owner.project(reader, barrier=lambda: owner.revoke(a[2]))
        require(owner.inspect(reader)[0] != version and not owner.inspect(reader)[2], "withdraw")
        with rejects(ValueError):
            await apply(owner, reader, changed, sdk, pair, token_hex(32), approved=True)
        restored = owner.project(reader)
        require(restored.action == "S" and restored.revision == 1, "new cold Cell")
        again = await apply(owner, reader, restored, sdk, pair, token_hex(32), approved=True)
        require(again == cold, "restore original action")
        require(await teach(owner, b, Fixture(), pair, token_hex(32), approved=True) == "EY",
                "authorized retraining")
        rebuilt = owner.project(reader)
        require(rebuilt.action == "D" and rebuilt.revision == 3, "authorized relearn")
        last = await apply(owner, reader, rebuilt, sdk, pair, token_hex(32), approved=True)
        require(last == warm and len(sdk.actual) == 6, "retrained SDK action")
        c = owner.allow(LEARN, approved=True)
        await teach(owner, c, Fixture("S"), pair, token_hex(32), approved=True)
        require(owner.project(reader).action == "S", "tie")
        with opened(path, worker, cell) as other:
            require(other.host.revoke(c[1]), "second controller withdrawal")
        kept = owner.project(reader)
        _, generation, votes = owner.inspect(reader)
        require(votes == "D" and generation != old_gen and kept.action == "D",
                "only retained unit")
        control = Counter()
        fresh = advance(cell, folder/"scratch", generation, "D", control)
        require(bytes(fresh["checkpoint"]).hex() == kept.checkpoint
                and fresh["decision"] == kept.action, "independent rebuild")
        require(stable(owner.reopen(reader)) == stable(kept), "restart after withdrawal")
        with rejects(PermissionError):
            owner.project(reader, barrier=lambda: owner.revoke(reader[2]))
        with rejects(PermissionError):
            await apply(owner, reader, kept, sdk, pair, token_hex(32), approved=True)
        require(len(sdk.actual) == 6, "no calls after rejection")
        return dict(actions=[before.action, changed.action, restarted.action,
                             restored.action, rebuilt.action], reads=list(map(len, [cold, warm, again, last])),
                    accepted_training=owner.meter["teacher_processes"], duplicate_added=0,
                    restart_hits=restarted.replayed, restart_inferences=restarted.calls,
                    after_one=size, old_files_retained=files(folder/old_gen) == size,
                    retained_checkpoint_equal=True, active=files(folder/generation),
                    local_counts=owner.meter, fresh_control=control, elapsed_ns=perf_counter_ns()-start)
