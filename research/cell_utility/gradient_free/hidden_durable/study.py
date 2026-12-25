"""Six private local databases, process exits at eight cuts, and independent reopens."""
import argparse
import base64
from copy import deepcopy
import json
from pathlib import Path
import resource
import shutil
import tempfile
from time import perf_counter_ns

import numpy as np
from threadpoolctl import threadpool_limits

from .. import clinc as c
from ..hidden_kernel import calibrate as cal
from ..hidden_reference import audit
from ..hidden_row import study as prior
from . import fixture

HERE = Path(__file__).parent
FILES = ("PLAN.md", "study.py", "fixture.py", "model.py", "durable.py",
         "../hidden_row/results.json", "../hidden_row/owner.py", "../hidden_row/study.py",
         "../hidden_reference/ledger.py", "../hidden_packed/codec.py", "../hidden_shares/shares.py")


def read(geo, version):
    return dict(operation="read", version=version, basis=geo.identity)


def check(raw, geo, version, reference):
    result = fixture.call(raw, read(geo, version), "ready")
    b = np.frombuffer(base64.b64decode(result.pop("head")), "<f8").reshape(-1, 10)
    gap = float(np.abs(b-reference[0]).max())
    same = result.pop("digest") == reference[1].hex()
    result.update(same=same, difference=gap)
    if not same or gap >= 1e-7:
        raise ArithmeticError("recovered state drift")
    return result, b


def exercise(root, geo, commands, references, injected):
    rows, values = [], []
    for j, cmd in enumerate(commands, 1):
        before = read(geo, j)
        after = read(geo, j+1)
        if injected:
            failure = fixture.call(root, dict(cmd, fault=j), None, crash=True)
            fixture.call(root, before, "ready" if j == 1 else "blocked")
            fixture.call(root, after, "ready" if j == 8 else "blocked")
            recover = fixture.call(root, dict(operation="recover"), "idle" if j in (1, 8) else "published")
            submit = fixture.call(root, cmd, "published" if j == 1 else "duplicate")
            trial = dict(failure=failure, recovery=recover, submit=submit)
        else:
            trial = dict(submit=fixture.call(root, cmd, "published"))
        duplicate = fixture.call(root, cmd, "duplicate")
        if duplicate["version"] != j+1:
            raise ValueError("wrong duplicate receipt")
        wrong = deepcopy(cmd)
        wrong["request"]["ordinal"] += 1
        fixture.call(root, wrong, "blocked")
        fixture.call(root, before, "blocked")
        response, head = check(root, geo, j+1, references[j])
        values.append(head)
        trial.update(read=response, database=fixture.size(root))
        rows.append(trial)
    old = fixture.call(root, commands[0], "duplicate")
    if old["version"] != 2:
        raise ValueError("old id returned a newer receipt")
    return rows, values


def controls(initial, latest, geo, commands):
    old, current = read(geo, 1), read(geo, 9)
    branch = initial.parent/"controls"
    shutil.copytree(initial, branch)
    rival = deepcopy(commands[1])
    rival["request"]["version"] = 1
    concurrent = [fixture.spawn(branch, v) for v in (commands[0], rival)]
    outcomes = sorted(fixture.finish(task)["status"] for task in concurrent)
    if outcomes != ["blocked", "published"]:
        raise AssertionError("different concurrent requests both accepted")
    fixture.call(branch, read(geo, 2), "ready")
    shutil.rmtree(branch)
    shutil.copytree(latest, branch)
    blocked = 0
    for name in ("local0.db", "model.db", "gate.db"):
        shutil.copyfile(initial/name, branch/name)
        fixture.call(branch, current, "blocked")
        fixture.call(branch, old, "blocked")
        blocked += 1
        shutil.copyfile(latest/name, branch/name)
        (branch/name).unlink()
        fixture.call(branch, current, "blocked")
        if (branch/name).exists():
            raise RuntimeError("missing node was silently replaced")
        shutil.copyfile(latest/name, branch/name)
    fixture.call(branch, current, "ready")
    # An external observer remembering version 9 rejects version 1. A fresh client cannot know.
    fixture.call(initial, current, "blocked")
    fixture.call(initial, old, "ready")
    return dict(concurrent=outcomes, single_node_rollback_denied=blocked, missing_denied=blocked,
                old_full_copy_accepts_old=True, latest_version_on_old_copy_denied=True)


def execute(repo):
    start = perf_counter_ns()
    data, geo, projected, sizes, _ = prior.fixture(repo)
    records, models = {}, {}
    for bits in (64, 12):
        with tempfile.TemporaryDirectory(prefix="local-row-") as tmp:
            root = Path(tmp)
            initial = root/"reference"
            setup, references, commands = fixture.bootstrap(initial, geo, projected, data, sizes, 11, bits)
            output = dict(install_ms=setup, initial_bytes=fixture.size(initial))
            models[bits] = {}
            for tested, name in ((False, "normal"), (True, "interrupted")):
                path = root/name
                shutil.copytree(initial, path)
                output[name], models[bits][name] = exercise(path, geo, commands, references, tested)
            output["checks"] = controls(initial, root/"interrupted", geo, commands)
            models[bits]["reference"] = [m[0] for m in references[1:]]
            records[str(bits)] = output
    design = {tag: geo.mapping.transform(geo.project(rows))
              for tag, (rows, _, _) in audit.panels(data, repo).items()}
    for bits in (64, 12):
        for name in ("normal", "interrupted"):
            for j, (b, other) in enumerate(zip(models[bits][name], models[bits]["reference"], strict=True)):
                differences = {tag: int(np.sum((x @ b).argmax(axis=1) != (x @ other).argmax(axis=1)))
                               for tag, x in design.items()}
                records[str(bits)][name][j]["changes"] = differences
    return dict(records=records, total_ms=cal.duration(start),
                parent_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                child_kib=resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss,
                sources={f: c.digest((HERE/f).read_bytes()) for f in FILES})


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("repo")
    with threadpool_limits(limits=1):
        print(c.canonical(execute(parser.parse_args().repo)).decode())
