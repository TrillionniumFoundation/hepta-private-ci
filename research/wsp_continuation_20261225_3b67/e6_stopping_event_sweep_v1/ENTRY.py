"""Single, bounded, source-pinned qualification of the fixed synthetic menu."""
import hashlib
import io
import json
import os
from pathlib import Path
import platform
import resource
import signal
import sys
import time
import traceback
import types
import unittest


def pin(path):
    data = path.read_bytes()
    return data, {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}


def write(path, value):
    data = (json.dumps(value, ensure_ascii=False, indent=2, sort_keys=True) + "\n").encode()
    with path.open("xb") as handle:
        handle.write(data)


def require(condition, name):
    if not condition:
        raise ValueError(name)


def main():
    start_wall, start_cpu = time.monotonic(), time.process_time()
    root = Path(__file__).resolve().parent
    protocol_bytes, protocol_pin = pin(root / "PROTOCOL.json")
    protocol = json.loads(protocol_bytes)
    approval = json.loads((root / "ROOT_TINY_APPROVAL.json").read_bytes())
    require(approval["protocol"] == protocol_pin and approval["allowed_runs"] == 1,
            "EXPLICIT_PROTOCOL_APPROVAL")
    require(protocol["status"] == "frozen_not_run", "FROZEN_PROTOCOL")
    require(sys.flags.isolated == 1 and sys.flags.no_site == 1 and sys.dont_write_bytecode,
            "ISOLATED_STDLIB_INTERPRETER")
    interpreter = Path(sys.executable).resolve()
    _binary, runtime_pin = pin(interpreter)
    require(str(interpreter) == protocol["runtime"]["realpath"] and
            runtime_pin == protocol["runtime"]["identity"] and
            sys.version == protocol["runtime"]["version"], "EXACT_INTERPRETER")
    del _binary
    sources = {}
    for name, expected in protocol["sources"].items():
        data, observed = pin(root / name)
        require(observed == expected, "SOURCE_BEFORE:" + name)
        sources[name] = data
    out = root / "tiny_q1"
    out.mkdir(exist_ok=False)
    old_limits = {key: list(resource.getrlimit(getattr(resource, key))) for key in
                  ("RLIMIT_CPU", "RLIMIT_AS", "RLIMIT_FSIZE")}
    resource.setrlimit(resource.RLIMIT_CPU, (5, 8))
    resource.setrlimit(resource.RLIMIT_AS, (256 << 20, 256 << 20))
    resource.setrlimit(resource.RLIMIT_FSIZE, (2 << 20, 2 << 20))
    affinity = os.sched_getaffinity(0)
    os.sched_setaffinity(0, {min(affinity)})
    if os.getpriority(os.PRIO_PROCESS, 0) < 19:
        os.setpriority(os.PRIO_PROCESS, 0, 19)
    signal.signal(signal.SIGALRM, lambda *_: (_ for _ in ()).throw(TimeoutError("WALL_LIMIT")))
    signal.alarm(12)
    write(out / "ENVIRONMENT.json", {
        "interpreter": str(interpreter), "runtime_identity": runtime_pin,
        "version": sys.version, "platform": platform.platform(),
        "limits_before": old_limits,
        "limits_applied": {key: list(resource.getrlimit(getattr(resource, key))) for key in old_limits},
        "affinity": sorted(os.sched_getaffinity(0)), "nice": os.getpriority(os.PRIO_PROCESS, 0),
        "protocol": protocol_pin, "source_before": protocol["sources"],
    })
    output, tests, result, error = io.StringIO(), None, None, None
    try:
        for name in ("source_graph", "antichain_exact", "composite", "events", "test_tiny"):
            require(name not in sys.modules, "NO_PRELOADED_RESEARCH_MODULE:" + name)
            module = types.ModuleType(name)
            module.__file__ = str(root / (name + ".py"))
            sys.modules[name] = module
            exec(compile(sources[name + ".py"], module.__file__, "exec"), module.__dict__)
        tests = sys.modules["test_tiny"]
        require(tests.EXPECTED == protocol["expected"], "INDEPENDENT_MENU_EXPECTATION")
        suite = unittest.defaultTestLoader.loadTestsFromTestCase(tests.Tiny)
        require(suite.countTestCases() == protocol["expected"]["methods"], "FIXED_METHOD_COUNT")
        result = unittest.TextTestRunner(stream=output, verbosity=2).run(suite)
        require(result.wasSuccessful(), "TEST_METHODS_PASS")
        observed = {"methods": result.testsRun, **dict(tests.API),
                    "independent_direct_root_pmfs": tests.DIRECT["independent_direct_root_pmfs"],
                    "independent_tail_evaluations": tests.DIRECT["tail_metric_evaluations"]}
        require(observed == protocol["expected"], "DYNAMIC_COUNTERS_MATCH")
    except BaseException as exc:
        error = {"type": type(exc).__name__, "message": str(exc), "traceback": traceback.format_exc()}
    source_after = {}
    for name, expected in protocol["sources"].items():
        _data, observed_pin = pin(root / name)
        source_after[name] = observed_pin
        if observed_pin != expected and error is None:
            error = {"type": "SourceChanged", "message": name}
    signal.alarm(0)
    (out / "UNITTEST.txt").write_text(output.getvalue(), encoding="utf-8")
    counts = {"API": dict(tests.API) if tests else {}, "work": dict(tests.WORK) if tests else {},
              "independent": dict(tests.DIRECT) if tests else {}}
    write(out / "COUNTERS.json", counts)
    write(out / "RESULT.json", {
        "status": "PASS" if error is None else "FAIL", "error": error,
        "tests_run": result.testsRun if result else None,
        "failures": len(result.failures) if result else None,
        "errors": len(result.errors) if result else None,
        "counts": counts, "protocol": protocol_pin,
        "source_after": source_after, "source_before_after_equal": source_after == protocol["sources"],
        "wall_seconds": time.monotonic() - start_wall, "cpu_seconds": time.process_time() - start_cpu,
        "max_rss_kib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
        "actual_worlds": 0, "model_forwards": 0, "parameter_writes": 0,
        "TRAIN_queries": 0, "TEST_queries": 0, "threshold_searches": 0,
        "new_data_quality_selection": 0, "Core_calls": 0, "native_calls": 0,
    })
    manifest = {p.name: pin(p)[1] for p in sorted(out.iterdir()) if p.is_file()}
    write(out / "MANIFEST.json", {"files": manifest, "bytes_before_manifest": sum(v["bytes"] for v in manifest.values())})
    print(json.dumps({"status": "PASS" if error is None else "FAIL", "output": str(out),
                      "result": manifest["RESULT.json"]}, sort_keys=True))
    return 0 if error is None else 1


if __name__ == "__main__":
    sys.exit(main())
