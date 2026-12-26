"""Recreate anonymized next-action utility measurements on six existing public simulations."""
import asyncio
from contextlib import closing
from importlib.metadata import version
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import time

from host import Controller, LEARN, SHADOW
from host.adapter.receiver import Endpoint
from host.native_cell.exercise import offline, trial
from host.native_cell.owner import Native, independent
from prefix import DOMAINS, root
from stream_owner import require
from .reader import catalog
from .replay import enroll, reader, score
from .report import summarize, timing
from .windows import load


def freeze(owner, expected):
    with owner.host._transaction():
        rows = [[0, 0] for _ in range(5)]
        for raw, in owner.db.execute("SELECT counts FROM cell_counts"):
            for pair, add in zip(rows, json.loads(raw), strict=True):
                pair[0] += add[0]
                pair[1] += add[1]
        seen = owner.db.execute("SELECT count(*) FROM seen").fetchone()[0]
        _, _, total, version_id = owner.host._store._read()
        require(rows == expected and total[:, 64, 64].sum() == sum(map(sum, rows)), "training counts")
        return owner._epoch(), seen, version_id


async def run_domain(path, owner, archive, domain):
    inventory, roster = {}, None
    train = [[0, 0] for _ in range(5)]
    seconds = {}
    start = time.perf_counter()
    for source in ("gpt", "claude"):
        roster, inventory[source], tasks = load(archive, domain, source, roster)
        grant = enroll(owner, LEARN)
        for k, group in enumerate(tasks):
            windows, = group
            for i, batches in enumerate(windows):
                unit = root(["study-v1", domain, source, k, i])
                require(await trial(owner, grant, unit, batches=batches) == "learned", "train once")
                for row, delta in zip(train, independent([*batches, 0]), strict=True):
                    row[0] += delta[0]
                    row[1] += delta[1]
    seconds["fit_s"] = time.perf_counter()-start
    shadow = enroll(owner, SHADOW)
    feedback = enroll(owner, LEARN, shadow[0], native=False)
    frozen = freeze(owner, train)
    require(frozen[1] == sum(inv["windows"] for inv in inventory.values()), "unit count")
    _, inventory["o4"], tasks = load(archive, domain, "o4", roster)
    ledger = []
    with reader(owner, path, shadow, feedback) as link:
        start = time.perf_counter()
        for group in tasks:
            rows = []
            for windows in group:
                require(link.rpc("control", ["trial"]) is True, "trial reset")
                for batches in windows:
                    rows.extend(await score(owner, shadow, link, batches))
            ledger.append(rows)
        seconds["score_s"] = time.perf_counter()-start
        owner.revoke(shadow[2])
        require(link.rpc("control", ["predict", 0, 0]) is False, "revoked prediction")
        require(link.child.wait(timeout=30) == 0, "receiver did not close")
    # Dropping only reader permission should advance the Cell epoch exactly once.
    after = freeze(owner, train)
    require(after == (frozen[0]+1, *frozen[1:]), "unexpected write during replay")
    require(len(link.elapsed) == inventory["o4"]["decisions"]
            and link.bytes["settle"][0] == inventory["o4"]["windows"], "receipt coverage")
    seconds.update(startup_s=link.start_ns/1e9, request=timing(link.elapsed), read=timing(link.read_ns))
    check = dict(inventory=inventory, training_counts=train, version_frozen=True,
                 reader_revoked=True, ipc_calls_sent_received=link.bytes)
    return ledger, check, seconds


async def study(folder, worker, archive):
    data, checks, seconds = {}, {}, {}
    require(version("openai-agents") == "0.28.0", "pinned SDK")
    for domain in DOMAINS:
        path = Path(folder)/domain
        with closing(Controller(path, domain, create=True)) as host:
            owner = Native(Endpoint(host, catalog(domain)), worker)
            data[domain], checks[domain], seconds[domain] = await run_domain(path, owner, archive, domain)
    return dict(checks=checks, sdk=version("openai-agents"), results=summarize(data),
                seconds=seconds, external_calls=0)


def run(worker, archive):
    with offline(), TemporaryDirectory() as folder:
        return asyncio.run(study(folder, worker, archive))


if __name__ == "__main__":
    print(json.dumps(run(*sys.argv[1:]), sort_keys=True, indent=1, allow_nan=False))
