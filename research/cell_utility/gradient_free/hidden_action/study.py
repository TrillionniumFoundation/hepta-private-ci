"""Eight exposed SLURP versions, 256 same-input paired actions, and simulated execution controls."""
import argparse
from pathlib import Path
import resource
import shutil
import sys
import tempfile
from time import perf_counter_ns as clock

import numpy as np
from threadpoolctl import threadpool_limits

from .. import clinc as c
from ..hidden_durable import durable as d, fixture
from ..hidden_hot import study as prior
from ..hidden_pressure import load
from ..hidden_reference import audit
from ..hidden_row import study as rows
from ..hidden_snapshot import harness
from . import broker, exercise as ex

HERE = Path(__file__).parent
FILES = ("PLAN.md", "study.py", "broker.py", "exercise.py", "../hidden_pressure/load.py",
         "../hidden_pressure/guard.py", "../hidden_pressure/results.json", "../hidden_snapshot/reader.py",
         "../hidden_snapshot/publisher.py", "../hidden_snapshot/harness.py", "../hidden_hot/wire.py",
         "../hidden_hot/service.py", "../hidden_durable/durable.py", "../hidden_durable/fixture.py")


def storage(root):
    with d.connect(root/"witness", "gate") as db:
        records = {name: db.execute("SELECT count(*) FROM "+name).fetchone()[0]
                   for name in ("inputs", "offers", "effects")}
    return dict(records, gate_bytes=(root/"witness/gate.db").stat().st_size)


def measure(root, geo, vectors, references, commands):
    baseline, proposed, executed, combined, write, direct_bytes, served_bytes = [], [], [], [], [], [], []
    before = storage(root)
    start = clock()
    with harness.running("publisher", root) as writer:
        prior.request(writer, dict(prior.query(geo, 1), operation="warm"), "warmed")
        warm_writer = load.elapsed(start)
        start = clock()
        with load.client(root, False) as origin:
            load.read(origin, 0, prior.query(geo, 1), references[0], "ready")
            warm_reader = load.elapsed(start)
            start = clock()
            with ex.connected(root) as trusted:
                ex.call(trusted, dict(event="warm", operation="ping"), "blocked")
                warm_actor = load.elapsed(start)
                for version, command in enumerate(commands, 1):
                    query = prior.query(geo, version)
                    reference = references[version-1]
                    for slot, vector in enumerate(vectors):
                        event = f"{version}-{slot}"
                        target = int(np.argmax(vector @ reference[0]))
                        for direct in ((True, False) if (slot+version) % 2 else (False, True)):
                            if direct:
                                mark = clock()
                                response, body, amount = origin.request(query)
                                chosen = int(np.argmax(vector @ np.frombuffer(body, "<f8").reshape(-1, 10)))
                                baseline.append(load.elapsed(mark))
                                direct_bytes.append(amount)
                                load.checked(response, body, query, reference, "ready")
                                ex.check(chosen == target)
                            else:
                                doc = ex.proposal(event, version=version, slot=slot)
                                mark = clock()
                                receipt, queued_bytes = ex.validate(trusted.request(doc), ("queued",))
                                midway = clock()
                                perform = dict(operation="perform", event=event, ticket=receipt["ticket"])
                                applied, applied_bytes = ex.validate(trusted.request(perform), ("applied",))
                                done = clock()
                                proposed.append(load.elapsed(mark, midway))
                                executed.append(load.elapsed(midway, done))
                                combined.append(load.elapsed(mark, done))
                                served_bytes.append(queued_bytes+applied_bytes)
                                ex.check(receipt["version"] == applied["version"] == version)
                                ex.check(ex.effect(root, event) == (version, target, 1))
                    mark = clock()
                    ex.withdraw(root, writer, geo, command)
                    write.append(load.elapsed(mark))
    after = storage(root)
    ex.check(after["offers"] == after["effects"] == len(combined) == 256)
    return dict(before=before, after=after, warm_writer_ms=warm_writer, warm_reader_ms=warm_reader,
                warm_actor_ms=warm_actor, withdrawal_ms=load.summarize(write),
                download_ms=load.summarize(baseline), proposal_ms=load.summarize(proposed),
                execution_ms=load.summarize(executed), combined_ms=load.summarize(combined),
                download_bytes=sum(direct_bytes), action_bytes=sum(served_bytes),
                action_binary_bytes=0, verified=len(combined), disagreements=0)


def execute(repo):
    started = clock()
    data, geo, projected, sizes, _ = rows.fixture(repo)
    with tempfile.TemporaryDirectory(prefix="private-effect-") as tmp:
        root = Path(tmp)
        _, refs, commands = fixture.bootstrap(root/"base", geo, projected, data, sizes, 11, 12)
        service = root/"service"
        prior.separate(root/"base", service)
        initial = root/"initial"
        harness.start_image(service, geo, initial)
        original_size = (service/"witness/gate.db").stat().st_size
        start = clock()
        panels = audit.panels(data, repo)
        vectors = geo.mapping.transform(geo.project(panels["known"][0][:16]+panels["novel"][0][:16])).astype("<f8")
        broker.setup(service, geo.identity, [row.tobytes() for row in vectors])
        prepare_ms = load.elapsed(start)
        checks = root/"checks"
        shutil.copytree(service, checks)
        print("Interruptions, contention and adverse order", file=sys.stderr)
        controls = ex.controls(checks, geo, commands)
        print("Running paired actions", file=sys.stderr)
        results = measure(service, geo, vectors, refs, commands)
    return dict(controls=controls, metrics=results, input_bytes=vectors.nbytes, prepared_ms=prepare_ms,
                original_gate_bytes=original_size, total_ms=load.elapsed(started),
                parent_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                child_kib=resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss,
                sources={name: c.digest((HERE/name).read_bytes()) for name in FILES})


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("repo")
    with threadpool_limits(limits=1):
        print(c.canonical(execute(parser.parse_args().repo)).decode())
