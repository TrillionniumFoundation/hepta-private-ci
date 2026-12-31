"""Bounded, create-only synthetic qualification; separate approval required."""

import argparse
from collections import Counter
from fractions import Fraction
import hashlib
import io
import json
import os
from pathlib import Path
import platform
import resource
import signal
import struct
import sys
import time
import traceback
import types
import unittest


HERE = Path(__file__).resolve().parent
APIS = ("decode_word", "round_fraction", "add_words", "multiply_words",
        "sequential_reference", "argmax_enclosure", "review_head_edit")


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"),
                      ensure_ascii=True, allow_nan=False).encode("ascii")


def sha(blob):
    return hashlib.sha256(blob).hexdigest()


def write_new(path, value):
    blob = (json.dumps(value, sort_keys=True, indent=2, ensure_ascii=True,
                       allow_nan=False) + "\n").encode("ascii")
    with path.open("xb") as handle:
        handle.write(blob)
        handle.flush()
        os.fsync(handle.fileno())
    return {"path": path.name, "bytes": len(blob), "sha256": sha(blob)}


def read_control_bytes(path):
    if path.is_symlink() or not path.is_file():
        raise ValueError("control input must be an existing regular nonsymlink file")
    return path.read_bytes()


def identities(entries, capture=None):
    observed = []
    for entry in entries:
        rel = Path(entry["path"])
        if rel.is_absolute() or ".." in rel.parts:
            raise ValueError("source path outside fixed qualification directory")
        path = HERE / rel
        if path.resolve() != path or path.is_symlink() or not path.is_file():
            raise ValueError("missing or symlinked source")
        blob = path.read_bytes()
        got = {"path": str(rel), "bytes": len(blob), "sha256": sha(blob)}
        if got != entry:
            raise ValueError("source identity mismatch: " + str(rel))
        if capture is not None:
            capture[str(rel)] = blob
        observed.append(got)
    return observed


def exact_serializable(value):
    if value is None or type(value) in (bool, str):
        return value
    if type(value) is int:
        return {"integer": str(value)}
    if type(value) is Fraction:
        return {"fraction": [str(value.numerator), str(value.denominator)]}
    if type(value) in (tuple, list):
        return {"sequence_type": type(value).__name__,
                "items": [exact_serializable(item) for item in value]}
    if type(value) is dict and all(type(k) is str for k in value):
        return {key: exact_serializable(value[key]) for key in sorted(value)}
    raise TypeError("unrecognized synthetic journal value type")


class CallLedger:
    def __init__(self):
        self.depth = 0
        self.method = None
        self.calls = {name: {"entries": 0, "returned": 0,
                             "exceptions": Counter(), "top_level_entries": 0}
                      for name in APIS}
        self.top_level = []

    def install(self, module):
        for name in APIS:
            original = getattr(module, name)

            def wrapped(*args, _name=name, _original=original, **kwargs):
                stats = self.calls[_name]
                top = self.depth == 0
                record = None
                if top:
                    record = {"sequence": len(self.top_level) + 1,
                              "method": self.method, "api": _name,
                              "arguments_sha256": sha(canonical(exact_serializable([args, kwargs])))}
                    self.top_level.append(record)
                    stats["top_level_entries"] += 1
                stats["entries"] += 1
                nested_before = ({n: v["entries"] for n, v in self.calls.items()} if top else None)
                self.depth += 1
                try:
                    result = _original(*args, **kwargs)
                except BaseException as exc:
                    stats["exceptions"][type(exc).__name__] += 1
                    if top:
                        record["outcome"] = "exception"
                        record["exception_type"] = type(exc).__name__
                        record["message"] = str(exc)
                    raise
                else:
                    stats["returned"] += 1
                    if top:
                        record["outcome"] = "returned"
                        record["result_sha256"] = sha(canonical(exact_serializable(result)))
                        if type(result) is dict:
                            names = ("status", "reason", "decision", "adoption_authorized",
                                     "quality_evaluated", "actual_e6_action_certified",
                                     "actual_numeric_profile_qualified", "actual_overflow_proved",
                                     "proved_for_supplied_intervals", "ruled_out_for_supplied_intervals",
                                     "word", "rn_mul", "rn_add", "model_calls", "native_calls",
                                     "core_calls", "rn_reference_calls")
                            record["summary"] = {k: result[k] for k in names if k in result}
                    return result
                finally:
                    if top:
                        record["nested_api_entries"] = {
                            n: v["entries"] - nested_before[n] for n, v in self.calls.items()}
                    self.depth -= 1

            setattr(module, name, wrapped)

    def snapshot(self):
        return {name: {**item, "exceptions": dict(sorted(item["exceptions"].items()))}
                for name, item in self.calls.items()}


def python_word_probe(observations):
    """Seven finite codecs and one separate host subtraction observation.

    Synthetic host probes only. The enclosure checker uses neither this float
    subtraction nor its result; no NumPy or model record is extracted here.
    """
    observations.append({"event": "layout", "implementation": sys.implementation.name,
                         "double_bytes": struct.calcsize("d"),
                         "radix": sys.float_info.radix, "mant_dig": sys.float_info.mant_dig,
                         "min_exp": sys.float_info.min_exp, "max_exp": sys.float_info.max_exp})
    if sys.implementation.name != "cpython" or struct.calcsize("d") != 8:
        raise ValueError("declared Python binary64 word extraction unavailable")
    info = sys.float_info
    if (info.radix, info.mant_dig, info.min_exp, info.max_exp) != (2, 53, -1021, 1024):
        raise ValueError("Python float layout differs from frozen extraction contract")
    cases = (
        (0, Fraction(0)),
        (0x8000000000000000, Fraction(0)),
        (1, Fraction(1, 1 << 1074)),
        (0x7fefffffffffffff, Fraction(((1 << 53) - 1) * (1 << 971))),
        (0x3ff0000000000000, Fraction(1)),
        (0x3ff0000000000001, Fraction(1) + Fraction(1, 1 << 52)),
        (0xbc90000000000000, Fraction(-1, 1 << 54)),
    )
    records = []
    for word, expected in cases:
        raw = word.to_bytes(8, "little")
        value = struct.unpack("<d", raw)[0]
        returned = struct.pack("<d", value)
        observation = {"event": "codec", "input_word": f"{word:016x}",
                       "returned_bytes_hex": returned.hex()}
        observations.append(observation)
        interpreted = Fraction.from_float(value)
        observation["exact_value"] = [str(interpreted.numerator), str(interpreted.denominator)]
        observation["matches_expected"] = returned == raw and interpreted == expected
        if returned != raw or interpreted != expected:
            raise ValueError("synthetic Python word extraction mismatch")
        records.append({"word": f"{word:016x}", "bytes_roundtrip_equal": True,
                        "exact_value": [str(interpreted.numerator), str(interpreted.denominator)]})
    new = struct.unpack("<d", (0x3ff0000000000000).to_bytes(8, "little"))[0]
    old = struct.unpack("<d", (0xbc90000000000000).to_bytes(8, "little"))[0]
    observed_difference = new - old
    observed_word = int.from_bytes(struct.pack("<d", observed_difference), "little")
    subtraction_observation = {"event": "host_subtraction", "observed_word": f"{observed_word:016x}"}
    observations.append(subtraction_observation)
    exact_difference = Fraction(1) + Fraction(1, 1 << 54)
    rounding_term = Fraction.from_float(observed_difference) - exact_difference
    subtraction_observation["rounding_term"] = [str(rounding_term.numerator), str(rounding_term.denominator)]
    if observed_word != 0x3ff0000000000000 or rounding_term != Fraction(-1, 1 << 54):
        raise ValueError("frozen host subtraction diagnostic differs; no profile fallback")
    return {"schema": "hepta.e6.head147.python-word-probe.v1",
            "finite_roundtrips": records, "finite_roundtrip_count": 7,
            "additional_unpack_count_for_subtraction": 2,
            "host_float_subtraction_count": 1,
            "subtraction": {"new_word": "3ff0000000000000", "old_word": "bc90000000000000",
                            "observed_difference_word": f"{observed_word:016x}",
                            "exact_difference": [str(exact_difference.numerator), str(exact_difference.denominator)],
                            "rounding_term": [str(rounding_term.numerator), str(rounding_term.denominator)]},
            "numpy_or_model_values_read": 0, "actual_numpy_profile_qualified": False,
            "scope": "seven fixed finite codecs and one diagnostic only; not universal arithmetic qualification"}


def load_module(name, path, verified_blob):
    module = types.ModuleType(name)
    module.__file__ = str(path)
    module.__package__ = ""
    sys.modules[name] = module
    exec(compile(verified_blob, str(path), "exec", dont_inherit=True), module.__dict__)
    return module


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--run", action="store_true")
    parser.add_argument("--request-sha256", required=True)
    args = parser.parse_args()
    if not args.run:
        raise SystemExit("prepare-only by default; explicit --run and approved identity required")
    request_path = HERE / "REQUEST.json"
    request_blob = read_control_bytes(request_path)
    if sha(request_blob) != args.request_sha256:
        raise ValueError("REQUEST hash mismatch")
    request = json.loads(request_blob.decode("utf-8"))
    freeze_blob = read_control_bytes(HERE / "FREEZE.json")
    freeze = json.loads(freeze_blob.decode("utf-8"))
    frozen_by_path = {entry["path"]: entry for entry in freeze["members"]}
    if len(frozen_by_path) != len(freeze["members"]):
        raise ValueError("duplicate freeze member")
    if any(frozen_by_path.get(entry["path"]) != entry for entry in request["source_inputs"]):
        raise ValueError("request source pins differ from complete freeze")
    approval_path = HERE / "ROOT_EXECUTION_APPROVAL.json"
    approval_blob = read_control_bytes(approval_path)
    approval = json.loads(approval_blob.decode("utf-8"))
    for key, value in {"approved": True, "operation_key": request["operation_key"],
                       "request_sha256": sha(request_blob), "freeze_sha256": sha(freeze_blob)}.items():
        if type(approval.get(key)) is not type(value) or approval[key] != value:
            raise ValueError("execution approval does not bind the frozen request")
    output = HERE / "results_q1"
    output.mkdir(exist_ok=False)
    write_new(output / "RUN_CLAIM.json", {"operation_key": request["operation_key"],
              "request_sha256": sha(request_blob), "freeze_sha256": sha(freeze_blob),
              "approval_sha256": sha(approval_blob), "state": "claimed-once"})
    start = time.monotonic()
    start_cpu = time.process_time()
    phase = "resource-preflight"
    ledger = CallLedger()
    text_stream = io.StringIO()
    outcome = None
    failure = None
    original_affinity = None
    before = None
    after = None
    after_verified = False
    word_observations = []
    try:
        if sys.version != request["python_version"] or sys.executable != request["python_executable"]:
            raise ValueError("Python identity differs from approved request")
        if not (sys.flags.isolated and sys.flags.no_site and sys.dont_write_bytecode):
            raise ValueError("frozen -I -S -B import isolation is required")
        if platform.system() != "Linux" or not hasattr(os, "sched_setaffinity"):
            raise ValueError("this bounded qualification profile requires Linux process affinity")
        original_affinity = sorted(os.sched_getaffinity(0))
        if not original_affinity:
            raise ValueError("empty CPU affinity")
        os.sched_setaffinity(0, {original_affinity[0]})
        os.nice(max(0, 19 - os.getpriority(os.PRIO_PROCESS, 0)))
        resource.setrlimit(resource.RLIMIT_AS, (256 * 1024 * 1024, 256 * 1024 * 1024))
        resource.setrlimit(resource.RLIMIT_CPU, (10, 12))
        resource.setrlimit(resource.RLIMIT_FSIZE, (4 * 1024 * 1024, 4 * 1024 * 1024))

        def deadline(signum, frame):
            raise TimeoutError("frozen qualification wall alarm")

        signal.signal(signal.SIGALRM, deadline)
        signal.alarm(20)
        phase = "source-before"
        verified_blobs = {}
        before = identities(freeze["members"], capture=verified_blobs)
        write_new(output / "SOURCE_BEFORE.json", before)
        phase = "python-word-probe"
        word_probe = python_word_probe(word_observations)
        write_new(output / "PYTHON_WORD_PROBE.json", word_probe)
        phase = "load-frozen-source"
        module = load_module("enclosure", HERE / "module" / "enclosure.py",
                             verified_blobs["module/enclosure.py"])
        ledger.install(module)
        tests = load_module("e6_machine_synthetic_tests", HERE / "module" / "test_enclosure.py",
                            verified_blobs["module/test_enclosure.py"])
        suite = unittest.defaultTestLoader.loadTestsFromModule(tests)
        if suite.countTestCases() != 12:
            raise ValueError("fixture method extent differs from request")

        class RecordingResult(unittest.TextTestResult):
            def startTest(self, test):
                ledger.method = test._testMethodName
                super().startTest(test)

        phase = "twelve-frozen-fixture-methods"
        runner = unittest.TextTestRunner(stream=text_stream, verbosity=2,
                                         failfast=True, resultclass=RecordingResult)
        outcome = runner.run(suite)
        if not outcome.wasSuccessful() or outcome.testsRun != 12:
            raise AssertionError("synthetic fixture failure; no retry")
        phase = "exact-execution-counts"
        expected = json.loads(verified_blobs["EXPECTED_EXECUTION_COUNTS.json"].decode("utf-8"))
        actual = ledger.snapshot()
        if actual != expected["tracked_api_counts"] or len(ledger.top_level) != expected["top_level_calls"]:
            raise AssertionError("actual API execution counts differ from predeclared record")
        method_counts = dict(sorted(Counter(r["method"] for r in ledger.top_level).items()))
        if method_counts != expected["top_level_calls_by_method"] or ledger.depth != 0:
            raise AssertionError("per-method count or final nesting differs")
        head_outcomes = {"enclosure_returned": 0, "not_evaluated_returned": 0, "contract_error": 0}
        for record in ledger.top_level:
            if record["api"] == "review_head_edit":
                if record["nested_api_entries"]["round_fraction"] != 0:
                    raise AssertionError("head enclosure executed RN reference operations")
                if record["outcome"] == "exception":
                    if record["exception_type"] != "ContractError":
                        raise AssertionError("unexpected head review exception")
                    head_outcomes["contract_error"] += 1
                else:
                    summary = record["summary"]
                    category = {"SPECIFIED_PROGRAM_ENCLOSURE": "enclosure_returned",
                                "NOT_EVALUATED": "not_evaluated_returned"}.get(summary.get("status"))
                    if category is None:
                        raise AssertionError("unrecognized head review status")
                    head_outcomes[category] += 1
                    if summary.get("decision", "missing") is not None:
                        raise AssertionError("synthetic review granted a decision")
                    for key in ("adoption_authorized", "quality_evaluated", "actual_e6_action_certified",
                                "actual_numeric_profile_qualified"):
                        if summary.get(key) is not False:
                            raise AssertionError("synthetic review granted authority")
                    for key in ("model_calls", "native_calls", "core_calls", "rn_reference_calls"):
                        if type(summary.get(key)) is not int or summary[key] != 0:
                            raise AssertionError("unexpected review scientific call count")
            elif record["api"] == "sequential_reference":
                nested = record["nested_api_entries"]
                if (nested["round_fraction"], nested["multiply_words"], nested["add_words"]) != (97, 48, 49):
                    raise AssertionError("sequential reference operation count differs")
        if head_outcomes != expected["head_review_outcomes"]:
            raise AssertionError("head status distribution differs from declared counts")
        phase = "source-after"
        after = identities(freeze["members"])
        if (after != before or request_path.read_bytes() != request_blob
                or (HERE / "FREEZE.json").read_bytes() != freeze_blob
                or approval_path.read_bytes() != approval_blob):
            raise AssertionError("source or control bytes changed")
        write_new(output / "SOURCE_AFTER.json", after)
        after_verified = True
        phase = "completed"
    except BaseException as exc:
        failure = {"phase": phase, "type": type(exc).__name__, "message": str(exc),
                   "traceback": traceback.format_exc()}
    finally:
        # The outer timeout also covers this finalization; the inner alarm does not.
        signal.alarm(0)
        if not after_verified:
            try:
                after = identities(freeze["members"])
                if (request_path.read_bytes() != request_blob
                        or (HERE / "FREEZE.json").read_bytes() != freeze_blob
                        or approval_path.read_bytes() != approval_blob):
                    raise AssertionError("control bytes changed during failed run")
                write_new(output / "SOURCE_AFTER_FAILURE.json", after)
                after_verified = True
            except BaseException as exc:
                secondary = {"phase": "source-after-failure", "type": type(exc).__name__,
                             "message": str(exc), "traceback": traceback.format_exc()}
                if failure is None:
                    failure = secondary
                else:
                    failure["after_failure_integrity_error"] = secondary
        stdout = text_stream.getvalue().encode("utf-8")
        with (output / "UNITTEST.raw.txt").open("xb") as handle:
            handle.write(stdout)
        call_counts = ledger.snapshot()
        write_new(output / "PYTHON_WORD_OBSERVATIONS.json", word_observations)
        write_new(output / "CALL_COUNTS.json", call_counts)
        write_new(output / "TOP_LEVEL_CALLS.json", ledger.top_level)
        if failure is not None:
            write_new(output / "FAILURE.json", failure)
        usage = resource.getrusage(resource.RUSAGE_SELF)
        result = {"schema": "hepta.e6.head147.machine-enclosure.synthetic-result.v1",
                  "status": "PASSED_SYNTHETIC_SOURCE" if failure is None else "FAILED",
                  "phase": phase, "operation_key": request["operation_key"],
                  "request_sha256": sha(request_blob),
                  "tests_run": outcome.testsRun if outcome else 0,
                  "test_failures": len(outcome.failures) if outcome else 0,
                  "test_errors": len(outcome.errors) if outcome else 0,
                  "top_level_calls": len(ledger.top_level),
                  "source_before_completed": before is not None,
                  "source_after_completed": after_verified,
                  "wall_before_final_result_writes_seconds": time.monotonic() - start,
                  "cpu_before_final_result_writes_seconds": time.process_time() - start_cpu,
                  "maxrss_KiB_linux": usage.ru_maxrss,
                  "python_version": sys.version, "python_executable": sys.executable,
                  "original_cpu_affinity": original_affinity,
                  "observed_cpu_affinity": (sorted(os.sched_getaffinity(0))
                                            if hasattr(os, "sched_getaffinity") else None),
                  "observed_nice": (os.getpriority(os.PRIO_PROCESS, 0)
                                    if hasattr(os, "getpriority") else None),
                  "observed_limits": {"AS": list(resource.getrlimit(resource.RLIMIT_AS)),
                                      "CPU": list(resource.getrlimit(resource.RLIMIT_CPU)),
                                      "FSIZE": list(resource.getrlimit(resource.RLIMIT_FSIZE))},
                  "inner_alarm_excludes_finalization": True,
                  "conditional_rn291_is_only_a_proof_subject": True,
                  "reference_counts": {"round_entries": call_counts["round_fraction"]["entries"],
                                       "finite_round_returns": call_counts["round_fraction"]["returned"],
                                       "round_exceptions": call_counts["round_fraction"]["exceptions"],
                                       "sequential_reference_calls": call_counts["sequential_reference"]["entries"]},
                  "decision": None, "adoption_authorized": False,
                  "actual_numpy_profile_qualified": False,
                  "model": 0, "core": 0, "native": 0, "fit": 0, "pmf": 0,
                  "train_read": 0, "test_data_read": 0, "parameter_write": 0}
        write_new(output / "RESULT.json", result)
        members = []
        for path in sorted(output.iterdir()):
            if path.is_file():
                blob = path.read_bytes()
                members.append({"path": path.name, "bytes": len(blob), "sha256": sha(blob)})
        if sum(item["bytes"] for item in members) > 8 * 1024 * 1024:
            raise RuntimeError("artifact limit exceeded")
        write_new(output / "MANIFEST.json", {"members": members})
        print(json.dumps(result, sort_keys=True), flush=True)
    return 0 if failure is None else 1


if __name__ == "__main__":
    raise SystemExit(main())
