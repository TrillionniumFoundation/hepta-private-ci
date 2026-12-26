"""Build development bundles before the test replay. No individual event records are written."""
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
from ..reader import catalog
from ..replay import enroll, score
from ..report import timing
from ..study import freeze
from .latency import benchmark
from .models import TARGETS, TEACHERS, HostScores, calibrate, fingerprint, load, ordinary, structural
from .receiver import reader


async def train(owner, archive, domain, target):
    inventory, roster = {}, None
    counts = [[0,0] for _ in range(5)]
    for source in TEACHERS:
        if source == target:
            continue
        roster, inventory[source], groups = load(archive, domain, source, "train", roster)
        grant = enroll(owner, LEARN)
        for k, (windows,) in enumerate(groups):
            for i, batches in enumerate(windows):
                key = root(["priced-v1", domain, target, source, k, i])
                require(await trial(owner, grant, key, batches=batches) == "learned", "fit")
                for pair, inc in zip(counts, independent([*batches, 0]), strict=True):
                    pair[0] += inc[0]
                    pair[1] += inc[1]
    shadow = enroll(owner, SHADOW)
    feedback = enroll(owner, LEARN, shadow[0], native=False)
    frozen = freeze(owner, counts)
    require(frozen[1] == sum(inv["windows"] for inv in inventory.values()), "training units")
    weights = structural(owner, shadow)
    package = dict(train=counts, inventory=inventory, domain=domain, target=target,
                   binding=fingerprint(weights, counts))
    return package, weights, shadow, feedback, frozen, roster


async def one(path, owner, archive, domain, target, lock):
    start = time.perf_counter()
    package, weights, shadow, feedback, frozen, roster = await train(owner, archive, domain, target)
    elapsed = dict(fit_s=time.perf_counter()-start)
    if lock is None:
        _, report, groups = load(archive, domain, target, "calibrate", roster)
        estimator = HostScores(domain, weights)
        cal = calibrate(owner, shadow, feedback, groups, estimator, ordinary(package["train"]), approved=True)
        bench = benchmark(owner, shadow)
        require(frozen == freeze(owner, package["train"]), "changed calibration model")
        return dict(**package, cal=cal, calibration=report, latency=bench), None
    require(all(value == lock[k] for k, value in package.items()), "training mismatch")
    _, report, groups = load(archive, domain, target, "test", roster)
    rows = []
    with reader(owner, path, shadow, feedback, target, lock) as link:
        start = time.perf_counter()
        for trials in groups:
            task = []
            for windows in trials:
                require(link.rpc("control", ["trial"]) is True, "trial")
                for batches in windows:
                    task.extend(await score(owner, shadow, link, batches))
            rows.append(task)
        elapsed["score_s"] = time.perf_counter()-start
        require(frozen == freeze(owner, package["train"]), "scoring changed shared model")
        require(owner.revoke(shadow[2]) == 1, "withdraw")
        require(link.rpc("control", ["predict", 0, 0]) is False, "denial")
    require(len(link.elapsed) == report["decisions"] and link.bytes["settle"][0] == report["windows"]
            and sum(row[0] in (2,4) for task in rows for row in task) == report["parallel"], "coverage")
    elapsed.update(startup_s=link.start_ns/1e9, request=timing(link.elapsed), native_read=timing(link.read_ns))
    return dict(test=report, abstained=sum(r[1] < 0 for task in rows for r in task),
                seconds=elapsed, frozen=True, revoked=True, checked_receipts=len(link.elapsed)), rows


async def study(folder, worker, archive, lock):
    require(version("openai-agents") == "0.28.0", "offline SDK pin")
    reports, data = {}, {}
    for domain in DOMAINS:
        reports[domain], data[domain] = {}, {}
        for target in TARGETS:
            path = Path(folder)/(domain+target)
            saved = None if lock is None else lock[domain][target]
            with closing(Controller(path, domain, create=True)) as host:
                owner = Native(Endpoint(host, catalog(domain)), worker)
                reports[domain][target], data[domain][target] = await one(path, owner, archive, domain,
                                                                         target, saved)
    if lock is None:
        return reports
    from .curves import summarize
    return dict(sdk=version("openai-agents"), checks=reports, locked=root(lock),
                **summarize(data, lock))


def run(phase, worker, archive):
    require(phase in ("develop", "test"), "phase")
    lock = None if phase == "develop" else json.loads(Path(__file__).with_name("development.json").read_bytes())
    with offline(), TemporaryDirectory() as folder:
        return asyncio.run(study(folder, worker, archive, lock))


if __name__ == "__main__":
    print(json.dumps(run(*sys.argv[1:]), indent=1, sort_keys=True, allow_nan=False))
