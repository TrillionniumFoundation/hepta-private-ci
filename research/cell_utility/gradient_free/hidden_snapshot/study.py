"""Compare cold and resident delivery under a common sequence of eight admitted withdrawals."""
import argparse
from pathlib import Path
import resource
import shutil
import sys
import tempfile
from time import perf_counter_ns

import numpy as np
from threadpoolctl import threadpool_limits

from .. import clinc as c
from ..hidden_durable import fixture
from ..hidden_hot import study as prior
from ..hidden_kernel import calibrate as cal
from ..hidden_reference import audit
from ..hidden_row import study as rows
from . import harness, reader

HERE = Path(__file__).parent
FILES = ("PLAN.md", "study.py", "harness.py", "publisher.py", "reader.py",
         "../hidden_hot/participant.py", "../hidden_hot/service.py", "../hidden_hot/wire.py",
         "../hidden_hot/study.py", "../hidden_hot/results.json", "../hidden_durable/durable.py",
         "../hidden_durable/fixture.py")


def execute(repo):
    start = perf_counter_ns()
    data, geo, projected, sizes, _ = rows.fixture(repo)
    with tempfile.TemporaryDirectory(prefix="read-only-") as tmp:
        root = Path(tmp)
        fixture_root = root/"original"
        _, references, commands = fixture.bootstrap(fixture_root, geo, projected, data, sizes, 11, 12)
        service = root/"service"
        prior.separate(fixture_root, service)
        initial = root/"held"
        print("Installing initial authorized snapshot", file=sys.stderr)
        harness.start_image(service, geo, initial)
        faults = root/"interruptions"
        shutil.copytree(initial, faults)
        print("Checking concurrent release and process interruptions", file=sys.stderr)
        checks = harness.fault_checks(faults, geo, commands[0], references)
        print("Running matched delivery measurements", file=sys.stderr)
        metrics, models = harness.compare(service, geo, commands, references)
        size = (service/"delivery"/reader.NAME).stat().st_size
        negative, head = harness.negatives(service, initial, geo, references)
    panels = {tag: geo.mapping.transform(geo.project(texts))
              for tag, (texts, _, _) in audit.panels(data, repo).items()}
    differences, timing = {}, {}
    for label, values in models.items():
        differences[label] = {
            key: sum(int(np.sum((x @ actual).argmax(axis=1) != (x @ target[0]).argmax(axis=1)))
                     for actual, target in zip(values, references[1:], strict=True))
            for key, x in panels.items()}
        timing[label] = float(np.median([v[label]["wall_ms"] for v in metrics["records"]]))
    external = {key: int(np.sum((x @ head).argmax(axis=1) != (x @ references[-1][0]).argmax(axis=1)))
                for key, x in panels.items()}
    return dict(metrics=metrics, snapshot_bytes=size, checks=checks, negative=negative,
                differences=differences, external=external, median_ms=timing,
                cold_ok=timing["light_cold"] < .1*timing["original_cold"],
                hot_ok=timing["light_hot"] <= timing["original_hot"],
                total_ms=cal.duration(start), parent_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                child_kib=resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss,
                sources={f: c.digest((HERE/f).read_bytes()) for f in FILES})


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("repo")
    with threadpool_limits(limits=1):
        print(c.canonical(execute(parser.parse_args().repo)).decode())
