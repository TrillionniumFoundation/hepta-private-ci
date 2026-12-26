"""Synthetic local tools only. No external content, history or effect."""
import asyncio
from collections import Counter
from importlib.metadata import version
import json
from pathlib import Path
from secrets import token_hex
import subprocess
import sys
from tempfile import TemporaryDirectory
from time import perf_counter_ns
from unittest.mock import patch

from host import LEARN, SHADOW
from host.native_cell.exercise import offline, rejects
from stream_owner import require
from ..bridge import opened
from ..execute import Fixture, apply, files, stable, teach
from .gate import Pair

OPTIONS = ("S", "D")


def enroll(owner, module, purpose):
    grant = owner.allow(purpose, approved=True)
    module.allow(grant, purpose, approved=True)
    return grant


async def run(path, worker, cell, agent):
    market = Fixture()
    operations = Counter()
    reads, actions = [], []

    async def deliver(module, reader, choice):
        earlier = len(market.actual)
        result = await apply(module, reader, choice, market, OPTIONS, token_hex(32), approved=True)
        require(result[-1] == "Y" and market.actual[earlier] == choice.action, "first actual action")
        reads.append(len(market.actual)-earlier)

    with opened(path, worker, cell, create=True) as owner:
        module = Pair(owner, agent, create=True)
        reader = owner.allow(SHADOW, approved=True)
        cold = owner.project(reader)
        with rejects(PermissionError):
            module.sync(reader, cold)
        with rejects(ValueError):
            module.allow(reader, SHADOW)
        require(not module.meter, "no dispatch without approval")
        module.allow(reader, SHADOW, approved=True)
        module.sync(reader, cold)
        actions.append(cold.action)
        await deliver(module, reader, cold)
        teacher = enroll(owner, module, LEARN)
        await teach(owner, teacher, Fixture(), OPTIONS, token_hex(32), approved=True)
        changed = owner.project(reader)
        module.sync(reader, changed)
        actions.append(changed.action)
        generation = module.view(reader, changed)[0]
        first = files(path.parent/generation)
        require(module.meter["ticks"] == 3, "cold, evidence, query")
        operations.update(module.meter)
    with opened(path, worker, cell) as owner:
        module = Pair(owner, agent)
        restored = owner.reopen(reader)
        require(stable(restored) == stable(changed), "unchanged Cell")
        module.sync(reader, restored)
        module.sync(reader, restored)
        require(module.meter["ticks"] == 0 and files(path.parent/generation) == first,
                "exact recovery without new predictions")
        actions.append(restored.action)
        await deliver(module, reader, restored)
        require(owner.revoke(teacher[2]) == 1, "withdrawal")
        with rejects(ValueError):
            await deliver(module, reader, restored)
        blank = owner.project(reader)
        module.sync(reader, blank)
        actions.append(blank.action)
        await deliver(module, reader, blank)
        next_source = enroll(owner, module, LEARN)
        await teach(owner, next_source, Fixture(), OPTIONS, token_hex(32), approved=True)
        retrained = owner.project(reader)
        module.sync(reader, retrained)
        actions.append(retrained.action)
        await deliver(module, reader, retrained)
        module.remove(reader)
        with rejects(PermissionError):
            await deliver(module, reader, retrained)
        require(stable(owner.reopen(reader)) == stable(retrained), "Cell-only access preserved")
        module.remove(next_source)
        module.allow(reader, SHADOW, approved=True)
        with rejects(PermissionError):
            module.sync(reader, retrained)
        with rejects(ValueError):
            module.allow(next_source, LEARN, approved=True)
        require(len(market.actual) == 6, "no duplicate local consumption")
        operations.update(module.meter)
        require(reads == [2, 1, 2, 1] and actions == ["S", "D", "D", "S", "D"],
                "paired application")
        return dict(actions=actions, reads=reads, extra_restart_ticks=0, module=operations,
                    one_example_bytes=first, old_files_retained=first == files(path.parent/generation),
                    module_reader_withdrawn=True, module_source_withdrawn=True)


async def fault(path, worker, cell, agent, *, lost):
    with opened(path, worker, cell, create=True) as owner:
        module = Pair(owner, agent, create=True)
        reader = enroll(owner, module, SHADOW)
        teacher = enroll(owner, module, LEARN)
        module.sync(reader, owner.project(reader))
        await teach(owner, teacher, Fixture(), OPTIONS, token_hex(32), approved=True)
        changed = owner.project(reader)
        require(changed.action == "D", "fixture")
        if lost:
            def interrupt():
                raise InterruptedError("after native commit, before paired record")
            with rejects(InterruptedError):
                module.sync(reader, changed, barrier=interrupt)
        else:
            # Matched process and command budget. Swap only the evidence vote
            # on a separate, disposable synthetic route.
            execute = module._run

            def opposite(generation, seq, checkpoint, command):
                return execute(generation, seq, checkpoint, "S" if command == "D" else command)

            with patch.object(module, "_run", opposite), rejects(ValueError):
                module.sync(reader, changed)
        require(module.meter["ticks"] == 3, "native commits completed")
        counts = Counter(module.meter)
    with opened(path, worker, cell) as owner:
        module = Pair(owner, agent)
        restored = owner.reopen(reader)
        with rejects(subprocess.CalledProcessError):
            module.sync(reader, restored)
        market = Fixture()
        with rejects(ValueError):
            await apply(module, reader, restored, market, OPTIONS, token_hex(32), approved=True)
        require(not market.actual and module.meter["refused"] == 1 and not module.meter["ticks"],
                "no implicit resubmission")
        counts.update(module.meter)
        return dict(module=counts, applied=0, retry_ticks=0)


async def mid_request(path, worker, cell, agent):
    with opened(path, worker, cell, create=True) as owner:
        module = Pair(owner, agent, create=True)
        reader = enroll(owner, module, SHADOW)
        choice = owner.project(reader)
        module.sync(reader, choice)
        task = token_hex(32)

        class WithdrawAfterFirst(Fixture):
            def probe(self, which):
                result = super().probe(which)
                module.remove(reader)
                return result

        market = WithdrawAfterFirst()
        from agents.exceptions import UserError
        try:
            await apply(module, reader, choice, market, OPTIONS, task, approved=True)
        except UserError as exc:
            require(isinstance(exc.__cause__, PermissionError)
                    and str(exc.__cause__) == "reader has no module grant", "unexpected tool error")
        else:
            raise AssertionError("expected SDK permission failure")
        require(market.actual == ["S"], "no second call after module withdrawal")
        module.allow(reader, SHADOW, approved=True)
        module.sync(reader, choice)
        with rejects(ValueError):
            await apply(module, reader, choice, market, OPTIONS, task, approved=True)
        require(market.actual == ["S"], "completed first read must not be repeated")
        return dict(module=module.meter, started=1, second=0, retry=0)


async def exercise(root, worker, cell, agent):
    require(version("openai-agents") == "0.28.0", "SDK pin")
    values = dict(sdk=version("openai-agents"), binary_bytes=agent.stat().st_size)
    for key in ("main", "opposite", "interrupted", "mid_request"):
        directory = root/key
        directory.mkdir(mode=0o700)
        args = (directory/"owner.sqlite", worker, cell, agent)
        if key == "main":
            values[key] = await run(*args)
        elif key == "mid_request":
            values[key] = await mid_request(*args)
        else:
            values[key] = await fault(*args, lost=key == "interrupted")
    return values


def main(worker, cell, agent):
    start = perf_counter_ns()
    with TemporaryDirectory() as temp, offline():
        data = asyncio.run(exercise(Path(temp), Path(worker), Path(cell), Path(agent)))
    return dict(elapsed_ns=perf_counter_ns()-start, **data)


if __name__ == "__main__":
    print(json.dumps(main(*sys.argv[1:]), sort_keys=True, indent=2))
