"""One-shot qualification of the seven frozen Workflow compute contracts."""
import argparse
from collections import Counter
import hashlib
import importlib
import importlib.metadata
import json
import os
from pathlib import Path
import platform
import sys
import time
import unittest

HERE = Path(__file__).resolve().parent
ROOT = HERE / "source"
MODULE = "tools.hcsn.program_cell_20261231.object_tasks.test_workflow_compute"
sys.path.insert(0, str(ROOT))
module = importlib.import_module(MODULE)
numeric = importlib.import_module("tools.hcsn.program_cell_20261231.numeric")
compiler = importlib.import_module("tools.hcsn.program_cell_20261231.compiler")
policy = importlib.import_module("tools.hcsn.program_cell_20261231.object_tasks.policy")
editor = importlib.import_module("tools.hcsn.foundation_20261227.editor")
budget = importlib.import_module(
    "research.ndu_portfolio_continuation_20261229.natural_inputs.durable_state_v1.shared_budget"
)
import numpy

def row(path, label=None):
    path = Path(path)
    raw = path.read_bytes()
    return {"path": str(path) if label is None else label, "bytes": len(raw),
            "sha256": hashlib.sha256(raw).hexdigest(),
            "git_blob": hashlib.sha1(
                b"blob " + str(len(raw)).encode() + b"\0" + raw
            ).hexdigest()}

def sources():
    expected = json.loads((HERE / "EXPECTED_SOURCE.json").read_text())
    found = []
    for item in expected:
        actual = row(ROOT / item["path"], item["path"])
        if actual["git_blob"] != item["git_blob"]:
            raise RuntimeError("source blob mismatch: " + item["path"])
        found.append(actual)
    loaded = sorted({
        str(Path(m.__file__).resolve().relative_to(ROOT))
        for m in list(sys.modules.values())
        if getattr(m, "__file__", None)
        and Path(m.__file__).resolve().is_relative_to(ROOT)
    })
    wanted = sorted(i["path"] for i in expected if i["path"].endswith(".py"))
    if loaded != wanted:
        raise RuntimeError("actual repository import closure differs: " + repr(loaded))
    return {"files": found, "actual_imported_source_paths": loaded}

def environment():
    runtime = {}
    for name, m in list(sys.modules.items()):
        value = getattr(m, "__file__", None)
        if value and Path(value).is_file():
            path = Path(value).resolve()
            if not path.is_relative_to(ROOT) and path != Path(__file__).resolve():
                runtime[str(path)] = row(path)
    libraries = {}
    maps = Path("/proc/self/maps")
    if maps.exists():
        for line in maps.read_text().splitlines():
            pieces = line.split(None, 5)
            if len(pieces) == 6 and pieces[5].startswith("/"):
                path = Path(pieces[5])
                if path.is_file() and ".so" in path.name:
                    libraries[str(path)] = row(path)
    dist = importlib.metadata.distribution("numpy")
    distribution = [
        row(dist.locate_file(item))
        for item in dist.files or ()
        if Path(str(item)).name in {"METADATA", "WHEEL", "RECORD"}
    ]
    return {
        "python": sys.version, "executable": row(Path(sys.executable).resolve()),
        "platform": platform.platform(), "numpy_version": numpy.__version__,
        "numpy_metadata": distribution,
        "loaded_module_files": sorted(runtime.values(), key=lambda r: r["path"]),
        "loaded_shared_libraries": sorted(libraries.values(), key=lambda r: r["path"]),
        "environment": {name: os.environ.get(name) for name in
            ("PYTHONDONTWRITEBYTECODE", "OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS",
             "MKL_NUM_THREADS", "PYTHONPATH")},
        "candidate_commit": "8529dd84be33ebec9711d938ce7d1264e15345b9",
        "base_commit": "437d56c0805ec85d5fed05106bb9736a6d46b51e",
    }

def write_new(path, value):
    with path.open("x") as f:
        json.dump(value, f, indent=2, sort_keys=True)
        f.write("\n")
        f.flush()
        os.fsync(f.fileno())

def suite():
    result = unittest.defaultTestLoader.loadTestsFromTestCase(
        module.WorkflowComputeContracts
    )
    if result.countTestCases() != 7:
        raise RuntimeError("exactly the seven frozen tests are required")
    return result

CODES = {
    numeric.forward.__code__: "numeric.forward",
    policy.Model.step.__code__: "Model.step.original",
    policy.Model.point.__code__: "Model.point.python",
    policy.Model.authored.__func__.__code__: "Model.authored",
    compiler.compile_program.__code__: "compile_program",
    editor.apply.__code__: "editor.apply",
    policy.differentiate_recovery.__code__: "differentiate_recovery",
    budget.BudgetOwner.admit.__code__: "BudgetOwner.admit",
    module.DurableOwner.complete_state.__code__: "DurableOwner.complete_state",
}
current_test = None
events = []
exceptions = []
retained_exceptions = []
seen_exceptions = set()
counts = Counter()
per_test = {}
results = []

def profile(frame, event, arg):
    name = CODES.get(frame.f_code)
    if name is None or current_test is None:
        return
    if event == "call":
        counts[name] += 1
        per_test[current_test][name] += 1
        entry = {"test": current_test, "kind": "call", "entry": name}
        if name == "Model.step.original":
            entry["event"] = frame.f_locals["event"]
        if name == "numeric.forward":
            entry["event_index"] = frame.f_locals["event"]
        events.append(entry)
    elif event == "return" and name == "BudgetOwner.admit" and arg is not None:
        # This is a completed admission, not an estimate of model work.
        cost = frame.f_locals["cost"]
        events.append({
            "test": current_test, "kind": "admission_return",
            "action": frame.f_locals["action"],
            "reserved_neural_calls": cost.neural_calls,
        })

def trace(frame, event, arg):
    if event == "exception" and current_test is not None:
        _, error, _ = arg
        if isinstance(error, (module.BudgetError, RuntimeError, OSError)):
            key = id(error)
            if key not in seen_exceptions:
                seen_exceptions.add(key)
                retained_exceptions.append(error)
                exceptions.append({
                    "test": current_test, "type": type(error).__name__,
                    "message": str(error), "origin_file": frame.f_code.co_filename,
                    "origin_function": frame.f_code.co_name, "origin_line": frame.f_lineno,
                })
    return trace

class Result(unittest.TextTestResult):
    def startTest(self, test):
        global current_test
        current_test = test.id()
        per_test[current_test] = Counter()
        super().startTest(test)

    def addSuccess(self, test):
        results.append({"test": test.id(), "status": "passed"})
        super().addSuccess(test)

    def addFailure(self, test, error):
        results.append({"test": test.id(), "status": "failed"})
        super().addFailure(test, error)

    def addError(self, test, error):
        results.append({"test": test.id(), "status": "error"})
        super().addError(test, error)

    def addSkip(self, test, reason):
        results.append({"test": test.id(), "status": "skipped", "reason": reason})
        super().addSkip(test, reason)

    def stopTest(self, test):
        global current_test
        with (HERE / "PER_TEST.jsonl").open("a") as f:
            f.write(json.dumps(results[-1], sort_keys=True) + "\n")
            f.flush()
            os.fsync(f.fileno())
        current_test = None
        super().stopTest(test)

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("mode", choices=("freeze", "run"))
    mode = parser.parse_args().mode
    loaded_suite = suite()
    if mode == "freeze":
        freeze = {
            "source": sources(), "runtime": environment(),
            "runner": row(__file__, "qualify.py"),
            "tests": [test.id() for test in loaded_suite],
            "test_command": [sys.executable, "-B", str(Path(__file__).resolve()), "run"],
            "scope": "seven new Python integration contracts only",
            "native_execution": False, "device_execution": False,
        }
        write_new(HERE / "FROZEN_INPUTS.json", freeze)
        print(json.dumps({"freeze": row(HERE / "FROZEN_INPUTS.json"),
                          "sources": len(freeze["source"]["files"]),
                          "tests": len(freeze["tests"])}))
        return 0
    frozen = json.loads((HERE / "FROZEN_INPUTS.json").read_text())
    if row(__file__, "qualify.py") != frozen["runner"]:
        raise RuntimeError("runner changed after freeze")
    before = sources()
    if before != frozen["source"]:
        raise RuntimeError("execution source differs from frozen inputs")
    env_before = environment()
    write_new(HERE / "BEFORE.json", {"source": before, "runtime": env_before})
    with (HERE / "STARTED.json").open("x") as f:
        json.dump({"started_ns": time.time_ns(), "pid": os.getpid()}, f)
    started = time.perf_counter_ns()
    sys.setprofile(profile)
    sys.settrace(trace)
    try:
        result = unittest.TextTestRunner(
            stream=sys.stderr, verbosity=2, resultclass=Result
        ).run(loaded_suite)
    finally:
        sys.settrace(None)
        sys.setprofile(None)
    elapsed = time.perf_counter_ns() - started
    after = sources()
    write_new(HERE / "AFTER.json", {"source": after, "runtime": environment()})
    injections = [entry for entry in exceptions if entry["message"] in {
        "point failure", "future start failure", "before commit", "after commit"
    }]
    report = {
        "tests_run": result.testsRun, "failures": len(result.failures),
        "errors": len(result.errors), "skipped": len(result.skipped),
        "successful": result.wasSuccessful(), "wall_ns": elapsed,
        "source_before_equals_after": before == after,
        "counts": dict(counts), "per_test_counts": {k: dict(v) for k, v in per_test.items()},
        "results": results, "exceptions": exceptions, "injections": injections,
        "events": events,
        "cost_semantics": "1/3/2 are no-refund reservations; entry counts are separate",
        "point_semantics": "one Python point readout evaluates both axes; no native axis call",
        "native_calls": 0,
    }
    write_new(HERE / "RESULT.json", report)
    print(json.dumps({
        key: report[key] for key in ("tests_run", "failures", "errors", "skipped",
            "successful", "wall_ns", "source_before_equals_after", "counts")
    }, sort_keys=True))
    return 0 if result.wasSuccessful() and before == after else 1

if __name__ == "__main__":
    raise SystemExit(main())
