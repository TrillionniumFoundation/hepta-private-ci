"""Bounded functional qualification of the full finite joint-law graph.

Uses actual original modules and explicit sparse/valid-media fixtures only.
No historical checkpoint, TRAIN/EVAL cohort, theta-ball, foundation encoder or
scientific improvement is claimed. Control deliberately detaches probabilities.
"""
import hashlib
import importlib
import json
import os
from pathlib import Path
import resource
import sys
import time
import traceback
import unittest

START = time.monotonic()
ROOT = Path("/home/qian-qi/HeptaRuntimeTasks/ndu-finite-joint-gradient-native-v1")
WORKER_SECONDS = 40

def need(condition, message):
    if not condition:
        raise ValueError(message)

def pin(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest(),
            "git_blob": hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()}

def read_bounded(path, limit):
    with path.open("rb") as stream:
        value = stream.read(limit + 1)
    need(len(value) <= limit, "bounded complete worker input")
    return value

def flatten(suite):
    for item in suite:
        if isinstance(item, unittest.TestSuite):
            yield from flatten(item)
        else:
            yield item

def check_budget():
    need(time.monotonic() - START <= WORKER_SECONDS, "worker publication deadline")


need(len(sys.argv) == 3, "worker phase and exact input identity")
label, input_sha = sys.argv[1:]
need(label in ("old_positive", "old_negative", "after"), "fixed worker phase")
raw = read_bounded(ROOT / "INPUT.json", 1024 * 1024)
need(pin(raw)["sha256"] == input_sha, "whole input binding")
cfg = json.loads(raw)
need(cfg["root"] == str(ROOT) and cfg["schema"] == "hepta.finite-joint-gradient.native-input.v1",
     "fixed new-family input")
need(os.path.abspath(sys.executable) == cfg["torch_python"]["path"], "actual qualified Torch Python")
need(sys.version.split()[0] == cfg["runtime_expected"]["python"], "qualified Python release")
need(sys.dont_write_bytecode and len(os.sched_getaffinity(0)) == 1
     and os.getpriority(os.PRIO_PROCESS, 0) >= 15, "actual isolated CPU profile")
arm = "after" if label == "after" else "control"
compiled_sources = []
for row in cfg["expected_sources"][arm]:
    path = ROOT / arm / row["path"]
    need(path.is_file() and not path.is_symlink(), "ordinary actual source")
    body = read_bounded(path, 2 * 1024 * 1024)
    need(pin(body) == {key: row[key] for key in ("bytes", "sha256", "git_blob")}, "exact source identity")
    compile(body, str(path), "exec", dont_inherit=True)
    compiled_sources.append({"path": row["path"], **pin(body)})

import torch
torch.set_num_threads(1)
torch.set_num_interop_threads(1)
runtime = {
    "python": sys.version.split()[0],
    "torch": torch.__version__,
    "torch_git_version": torch.version.git_version,
    "torch_config_sha256": hashlib.sha256(torch.__config__.show().encode()).hexdigest(),
    "torch_threads": [torch.get_num_threads(), torch.get_num_interop_threads()],
    "torch_root": str(Path(torch.__file__).resolve().parent),
    "default_dtype": str(torch.get_default_dtype()),
    "cpu_autocast": torch.is_autocast_enabled("cpu"),
    "inference_mode": torch.is_inference_mode_enabled(),
    "grad_enabled": torch.is_grad_enabled(),
}
need(runtime == cfg["runtime_expected"], "same observed qualified CPU Torch runtime metadata")
origins = {}
for name, relative in cfg["python_modules"].items():
    directory = ROOT / arm / str(Path(relative).parent)
    if str(directory) not in sys.path:
        sys.path.insert(0, str(directory))
    need(name not in sys.modules, "adjacent test module was not previously loaded")
    module = importlib.import_module(name)
    source = Path(module.__file__).resolve()
    need(source == ROOT / arm / relative, "actual adjacent module " + name)
    origins[name] = {"path": str(source), **pin(read_bounded(source, 2 * 1024 * 1024))}
tests = sys.modules["test_finite_joint_gradient"]
original = sys.modules["neural_media_model"]
adapter = sys.modules["actual_joint_catalogue_adapter"]
joint = sys.modules["joint_core"]
interface = sys.modules["allocation_interface"]
codec = sys.modules["neural_media_codecs"]
ndu = sys.modules["actual_ndu_assessment"]
need(tests.original is original and tests.adapter is adapter and tests.joint is joint
     and tests.interface is interface and tests.codec is codec and tests.ndu is ndu,
     "all actual adjacent test dependencies")
need(original.codec is joint.codec is interface.codec is codec
     and joint.original is interface.original is original
     and joint.ndu is interface.ndu is ndu and interface.joint is joint
     and tests.torch is original.torch is joint.torch is interface.torch is torch,
     "one connected actual model codec allocation and preference implementation")
need(original.NeuralMedia.initial.__module__ == original.NeuralMedia.head.__module__ == "neural_media_model"
     and joint.proxy_ce.__module__ == "joint_core" and interface.control.__module__ == "allocation_interface",
     "unchanged actual operators, no substituted or wrapped implementations")
collected = sorted(test.id() for test in flatten(
    unittest.defaultTestLoader.loadTestsFromModule(tests)))
need(collected == cfg["python_all_ids"], "exact five full-gradient functional methods")
requested = cfg["python_plans"][label]["tests"]
suite = unittest.defaultTestLoader.loadTestsFromNames(requested)
need([test.id() for test in flatten(suite)] == requested, "exact requested methods")
events = []

class RecordingResult(unittest.TextTestResult):
    def startTest(self, test):
        events.append({"event": "start", "id": test.id()})
        super().startTest(test)

    def stopTest(self, test):
        events.append({"event": "stop", "id": test.id()})
        super().stopTest(test)

    def addSuccess(self, test):
        events.append({"event": "success", "id": test.id()})
        super().addSuccess(test)

    def addFailure(self, test, error):
        events.append({"event": "failure", "id": test.id(),
                       "exception_type": error[0].__name__, "exception_message": str(error[1]),
                       "traceback": "".join(traceback.format_exception(*error))})
        super().addFailure(test, error)

    def addError(self, test, error):
        events.append({"event": "error", "id": test.id(),
                       "exception_type": error[0].__name__, "exception_message": str(error[1]),
                       "traceback": "".join(traceback.format_exception(*error))})
        super().addError(test, error)

    def addSkip(self, test, reason):
        events.append({"event": "skip", "id": test.id(), "reason": reason})
        super().addSkip(test, reason)

    def addExpectedFailure(self, test, error):
        events.append({"event": "expected_failure", "id": test.id()})
        super().addExpectedFailure(test, error)

    def addUnexpectedSuccess(self, test):
        events.append({"event": "unexpected_success", "id": test.id()})
        super().addUnexpectedSuccess(test)

    def addSubTest(self, test, subtest, error):
        row = {"event": "subtest", "id": test.id(), "subtest_id": subtest.id(),
               "parameters": dict(subtest.params), "successful": error is None}
        if error is not None:
            row.update(exception_type=error[0].__name__, exception_message=str(error[1]),
                       traceback="".join(traceback.format_exception(*error)))
        events.append(row)
        super().addSubTest(test, subtest, error)

tests.configure(ROOT / ("fixture_" + label), check_budget)
check_budget()
run = unittest.TextTestRunner(stream=sys.stderr, verbosity=2, resultclass=RecordingResult).run(suite)
check_budget()
report = {
    "schema": "hepta.finite-joint-gradient.python-worker.v1", "phase": label, "arm": arm,
    "input_sha256": input_sha, "runtime": runtime,
    "actual_limits": {key: list(resource.getrlimit(getattr(resource, "RLIMIT_" + key)))
                      for key in ("AS", "CPU", "FSIZE", "NOFILE", "CORE")},
    "affinity": sorted(os.sched_getaffinity(0)),
    "nice": os.getpriority(os.PRIO_PROCESS, 0),
    "peak_process_rss_bytes": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * 1024,
    "module_origins": origins, "compiled_sources": compiled_sources,
    "observations": tests.OBSERVATIONS, "full_graph_call_tallies": joint.RUN_TALLIES["proxy"],
    "collected_ids": collected, "requested_ids": requested,
    "testsRun": run.testsRun, "successes": sum(row["event"] == "success" for row in events),
    "failures": len(run.failures), "errors": len(run.errors), "skips": len(run.skipped),
    "expected_failures": len(run.expectedFailures), "unexpected_successes": len(run.unexpectedSuccesses),
    "wasSuccessful": run.wasSuccessful(), "worker_exit_code": 0 if run.wasSuccessful() else 1,
    "events": events, "wall_seconds": time.monotonic() - START,
    "cpu_seconds": time.process_time(),
    "foundation_encoder_forward_calls": 0, "foundation_encoder_parameter_vjps": 0,
    "R3_diagnostic_calls": 0, "optimizer_calls": 0, "dependency_installations": 0,
    "function_monkeypatches": 0,
    "scope": "Five actual-source functional methods; sparse analytic NeuralMedia and complete original-codec public media fixtures. Full one/two-decision mean/NDU shared gradients and finite differences. No TRAIN/EVAL cohort, historical checkpoint, theta-ball, foundation encoder, frozen R3 run, optimizer, or quality-improvement claim. Synthetic detach control is not a historical product failure.",
    "historical_model_or_quality_study": False,
    "full_gradient_words_native_hashed_not_copied": True,
}
body = (json.dumps(report, indent=2, sort_keys=True, allow_nan=False) + "\n").encode()
need(len(body) <= 2 * 1024 * 1024, "bounded complete worker report")
path = ROOT / ("python_" + label + ".RESULT.json")
with path.open("xb") as stream:
    stream.write(body)
    stream.flush()
    os.fsync(stream.fileno())
need(read_bounded(path, 2 * 1024 * 1024) == body, "whole worker report readback")
check_budget()
print(json.dumps({"phase": label, "report": pin(body), "testsRun": run.testsRun,
                  "wasSuccessful": run.wasSuccessful()}, sort_keys=True), flush=True)
check_budget()
raise SystemExit(report["worker_exit_code"])
