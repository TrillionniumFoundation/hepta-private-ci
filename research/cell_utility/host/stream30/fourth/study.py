"""Same real SDK, absolute timing and explicit local permissions as the prior replay."""
import asyncio
import json
from importlib.metadata import version
from pathlib import Path
import sys

from prefix import encoded
from stream_owner import require
from ..trial import offline
from ..connection.model import allow, begin, elapsed
from ..connection.session import controls, invoke
from ..connection.study import COLUMNS, batch, get_time
from ..connection.public import DIRECT
from ..connection.worker import open_child
from .clock import start_clock
from .model import ALL, bind, train
from .archive import jobs


async def replay(root, training):
    start = begin()
    initial = get_time()
    models, fitted = train(root, allow())
    require(encoded(training["frozen"]) == encoded(fitted["frozen"]), "training lock")
    phases = dict(teaching=elapsed(start))
    panels = {}
    with start_clock(root, phases) as (clock, metadata), open_child("desk", root, phases) as (desk, _):
        t = begin()
        await invoke(DIRECT, lambda: 0)
        phases["warm"] = elapsed(t)
        sizes = {s: n for s, n, _ in metadata}
        for stage, pool, delay in jobs():
            choices = fitted["frozen"][pool]["selected"]
            for rev in (False, True):
                block = stage+"_"+pool+"_"+str(delay)+"_"+str(int(rev))
                panels[block] = {}
                for name in (ALL[::-1] if rev else ALL):
                    approved, applied = bind(models[pool], name)
                    panels[block][name] = await batch(desk, clock, stage, sizes[stage], delay*1_000_000,
                                                       approved, applied, choices, rev)
        t = begin()
        _, active = bind(models["C"], "T")
        # Start by looking for a fourth-source positive. If absent, use an earlier one and say so.
        guards = await controls(desk, clock, metadata, active, fitted["frozen"]["C"]["selected"])
        guards["from_fourth"] = bool(guards["positive"] and
                                     guards["scanned"] <= sizes["F0"]+sizes["F1"])
        phases["guard"] = elapsed(t)
        inventory = clock.call("inventory")
        digest, overlap, phases["diagnosis"] = clock.call("audit")
    phases["all"] = [*elapsed(start), get_time()-initial]
    for block, values in panels.items():
        stage, pool, _, _ = block.split("_")
        for a, raw in values.items():
            tally = dict(zip(COLUMNS, raw, strict=True))
            require([tally["pred"], tally["hit"]] == overlap[stage+"_"+pool]["counts"][a][:2],
                    "post-service reconstruction")
    return dict(columns=COLUMNS, results=panels, inventory=inventory, phases=phases, checks=guards,
                diagnosis=overlap, sdk=version("openai-agents"), fourth=digest)


def execute(stage, root):
    with offline():
        if stage == "train":
            t = begin()
            _, doc = train(root, allow())
            doc["total"] = elapsed(t)
        else:
            require(stage == "replay", "allowed stage")
            doc = asyncio.run(replay(root, json.loads(Path(__file__).with_name("training.json").read_bytes())))
        print(json.dumps(doc, separators=(",", ":")))


if __name__ == "__main__":
    execute(sys.argv[1], Path(sys.argv[2]))
