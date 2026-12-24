"""Read traffic during public simulated withdrawals. Only aggregate observations leave the fixture."""
import argparse
from pathlib import Path
import resource
import shutil
import sys
import tempfile
from time import perf_counter_ns

from threadpoolctl import threadpool_limits

from .. import clinc as c
from ..hidden_durable import fixture
from ..hidden_hot import study as prior
from ..hidden_row import study as rows
from ..hidden_snapshot import harness
from . import load, scenarios

HERE = Path(__file__).parent
FILES = ("PLAN.md", "study.py", "load.py", "scenarios.py", "guard.py", "bounded.py",
         "../hidden_snapshot/reader.py", "../hidden_snapshot/publisher.py", "../hidden_snapshot/harness.py",
         "../hidden_snapshot/results.json", "../hidden_durable/fixture.py", "../hidden_hot/wire.py",
         "../hidden_hot/service.py", "../hidden_hot/study.py")


def execute(repo):
    started = perf_counter_ns()
    data, geo, projected, sizes, _ = rows.fixture(repo)
    with tempfile.TemporaryDirectory(prefix="withdraw-read-") as tmp:
        root = Path(tmp)
        _, refs, commands = fixture.bootstrap(root/"base", geo, projected, data, sizes, 11, 12)
        prior.separate(root/"base", root/"source")
        initial = root/"initial"
        harness.start_image(root/"source", geo, initial)
        report = {}
        for name, bounded in (("original", False), ("fenced", True)):
            print("Mixed reads", name, file=sys.stderr)
            branch = root/name
            shutil.copytree(initial, branch)
            mixed = load.measure(branch, geo, refs, commands, bounded)
            print("Controlled reads", name, file=sys.stderr)
            controls = root/(name+"-control")
            shutil.copytree(initial, controls)
            probes = scenarios.controlled(controls, geo, commands, refs, bounded)
            report[name] = dict(mixed=mixed, **probes)
        print("Three explicit interruptions", file=sys.stderr)
        report["interruptions"] = scenarios.failures(initial, geo, commands[0], refs)
    report["stall_improved"] = report["fenced"]["stall"]["submit_ms"] < report["original"]["stall"]["submit_ms"]
    return dict(report, total_ms=load.elapsed(started),
                parent_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                child_kib=resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss,
                sources={name: c.digest((HERE/name).read_bytes()) for name in FILES})


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("repo")
    with threadpool_limits(limits=1):
        print(c.canonical(execute(parser.parse_args().repo)).decode())
