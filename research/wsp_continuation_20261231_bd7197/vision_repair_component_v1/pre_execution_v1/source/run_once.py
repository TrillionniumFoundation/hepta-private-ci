"""One create-only stdlib component run. No child process or SDK."""
import os
import sys
import time
import resource
import signal

START_NS = time.monotonic_ns()
class BudgetExceeded(RuntimeError):
    pass
def budget_signal(signum, frame):
    raise BudgetExceeded("resource signal " + str(signum))

resource.setrlimit(resource.RLIMIT_CPU, (4, 5))
resource.setrlimit(resource.RLIMIT_AS, (268435456, 268435456))
resource.setrlimit(resource.RLIMIT_FSIZE, (524288, 524288))
os.sched_setaffinity(0, {0})
signal.signal(signal.SIGALRM, budget_signal)
signal.signal(signal.SIGXCPU, budget_signal)
signal.setitimer(signal.ITIMER_REAL, 8.0)

import hashlib
import importlib.util
import json
from pathlib import Path
import struct
from fractions import Fraction

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "run_once"
EXPECTED_ID = "vision-repair-component-bd719729-v1"
SOURCE_NAMES = ("source/word_patch.py", "source/run_once.py")
COUNTS = {"semantic_groups_declared": 0, "semantic_cases": 0, "builder_attempts": 0,
          "builder_returns": 0, "expected_builder_rejections": 0,
          "transactions": 0, "injected_failures": 0, "restorations": 0,
          "delta_counterexamples": 0, "diagnostic_cases": 0,
          "analytic_channel_hypotheses": 0, "channel_reversal_recovered": 0,
          "spatial_negative_controls_unidentified": 0,
          "nonlinear_moment_laws": 0, "total_case_records": 0}
ACCESS = {"open_events": 0, "denied": 0, "explicit_random_api_calls": 0,
          "process_spawn_calls": 0, "network_calls": 0}
OUTPUT_NAMES = {"EXECUTION_INTENT.json", "CASE_RECORDS.jsonl", "RESULT.json",
                "INPUTS_AFTER.json", "ARTIFACT_MANIFEST.json", "TERMINAL.json"}
written_bytes = 0

def digest(data):
    return hashlib.sha256(data).hexdigest()

def json_bytes(value):
    return (json.dumps(value, ensure_ascii=False, sort_keys=True,
                       separators=(",", ":"), allow_nan=False) + "\n").encode("utf-8")

def require(condition, message):
    if not condition:
        raise RuntimeError(message)

def elapsed():
    return (time.monotonic_ns() - START_NS) / 1e9

def cpu_used():
    r = resource.getrusage(resource.RUSAGE_SELF)
    return r.ru_utime + r.ru_stime

def check_deadline():
    require(elapsed() <= 8.0 and cpu_used() <= 5.0, "budget exceeded")

def write_new(name, data):
    global written_bytes
    require(name in OUTPUT_NAMES and len(data) <= 524288, "output contract")
    written_bytes += len(data)
    require(written_bytes <= 2097152, "aggregate output limit")
    fd = os.open(str(OUT / name), os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    try:
        offset = 0
        while offset < len(data):
            n = os.write(fd, data[offset:])
            require(n > 0, "short output write")
            offset += n
        os.fsync(fd)
    finally:
        os.close(fd)

def describe(path):
    raw = path.read_bytes()
    return {"path": str(path), "bytes": len(raw), "sha256": digest(raw)}

def check_descriptor(path, item):
    value = describe(path)
    require(value["bytes"] == item["bytes"] and value["sha256"] == item["sha256"],
            "identity mismatch: " + str(path))
    return value

def raw_fixture_snapshot(spec):
    # Capture target words even for a deliberately invalid nonfinite fixture.
    return {name: {"shape": list(item["shape"]),
                   "hex_bytes": b"".join(struct.pack("<I", int(w, 16))
                                      for w in item["words"]).hex()}
            for name, item in sorted(spec.items())}

def rational_record(value):
    if isinstance(value, Fraction):
        return {"numerator": value.numerator, "denominator": value.denominator}
    if isinstance(value, dict):
        return {k: rational_record(v) for k, v in value.items()}
    if isinstance(value, (tuple, list)):
        return [rational_record(v) for v in value]
    return value

def word_from_float(value):
    return struct.unpack("<I", struct.pack("<f", value))[0]

def float_from_word(word):
    return struct.unpack("<f", struct.pack("<I", word))[0]

def semantic_case(core, case):
    result = {"id": case["id"], "group": case["group"], "kind": case["kind"]}
    COUNTS["semantic_cases"] += 1
    if case["kind"] == "delta_counterexample":
        w = int(case["old_word"], 16)
        t = int(case["target_word"], 16)
        exact_difference = core.word_fraction(t) - core.word_fraction(w)
        exact_rounded = core.round32_finite_interval(exact_difference)
        # Independent runtime double arithmetic + binary32 pack on this exact
        # integer fixture, with expected words frozen independently.
        actual_delta = word_from_float(float_from_word(t) - float_from_word(w))
        actual_additive = word_from_float(float_from_word(w) + float_from_word(actual_delta))
        direct = struct.pack("<I", t)
        ok = (exact_rounded == actual_delta == int(case["expected_delta_word"], 16)
              and actual_additive == int(case["expected_additive_result_word"], 16)
              and direct.hex() == struct.pack("<I", int(case["expected_direct_result_word"], 16)).hex()
              and (actual_additive == t) == case["expected_additive_target_equal"])
        COUNTS["delta_counterexamples"] += 1
        result.update({"passed": ok, "exact_difference": rational_record(exact_difference),
                       "fraction_reference_delta_word": format(exact_rounded, "08x"),
                       "struct_delta_word": format(actual_delta, "08x"),
                       "actual_additive_result_word": format(actual_additive, "08x"),
                       "direct_target_word": format(t, "08x"),
                       "additive_target_equal": actual_additive == t})
        return result
    frozen_input = json_bytes(case["input"])
    external_target = raw_fixture_snapshot(case["input"])
    target_before = json_bytes(external_target)
    COUNTS["builder_attempts"] += 1
    try:
        parent, candidate = core.build(
            case["input"], case["program"], case["allowed_write_set"])
        COUNTS["builder_returns"] += 1
    except core.Rejected as error:
        expected = case.get("expected_rejection")
        matched = expected == error.code
        if matched:
            COUNTS["expected_builder_rejections"] += 1
        unchanged = (json_bytes(case["input"]) == frozen_input
                     and json_bytes(external_target) == target_before)
        result.update({"passed": matched and unchanged,
                       "expected_rejection": expected,
                       "actual_rejection": error.code, "detail": str(error),
                       "transaction_started": False, "parent_unchanged": unchanged,
                       "target_before_sha256": digest(target_before),
                       "target_after_sha256": digest(json_bytes(external_target))})
        return result
    displayed = core.display(candidate)
    expected = case.get("expected_output")
    correct_candidate = displayed == expected and "expected_rejection" not in case
    outside_unchanged = all(candidate[name] == parent[name] for name in parent
                            if name not in case["allowed_write_set"])
    independent_struct = None
    if case.get("independent_struct_reference"):
        op = case["program"][0]
        name = op["tensor"]
        original_words = case["input"][name]["words"]
        independent_words = [format(word_from_float(
            float_from_word(int(w, 16)) * (2.0 ** op["exponent"])), "08x")
            for w in original_words]
        independent_struct = independent_words == displayed[name]["words"]
    COUNTS["transactions"] += 1
    tx = core.roundtrip(parent, candidate, case["allowed_write_set"],
                        case.get("inject_after_first_write", False))
    if tx["injected_failure"]:
        COUNTS["injected_failures"] += 1
    if tx["restored"]:
        COUNTS["restorations"] += 1
    applied = json.loads(tx["applied_bytes"])
    expected_applied = case.get("expected_applied", expected)
    passed = (correct_candidate and outside_unchanged and tx["restored"]
              and tx["before_bytes"] == tx["after_bytes"] == core.canonical_bytes(parent)
              and applied == expected_applied
              and tx["injected_failure"] == case.get("inject_after_first_write", False)
              and json_bytes(case["input"]) == frozen_input
              and independent_struct is not False)
    result.update({"passed": passed, "candidate": displayed, "applied": applied,
                   "outside_write_set_unchanged": outside_unchanged,
                   "independent_struct_reference_pass": independent_struct,
                   "transaction_started": True, "injected_failure": tx["injected_failure"],
                   "written_names": tx["written_names"], "restored": tx["restored"],
                   "target_before_sha256": digest(tx["before_bytes"]),
                   "target_after_sha256": digest(tx["after_bytes"])})
    return result

def diagnostic_case(core, instance, variant):
    means = [Fraction(v) for v in instance["means"]]
    bias = [Fraction(v) for v in instance["bias"]]
    stored = [Fraction(v) for v in instance["stored_next_means"]]
    delivered = [[[Fraction(w) for w in kernel] for kernel in row]
                 for row in variant["delivered"]]
    # Deliberately not passed to the diagnostic function.
    pristine = [[[Fraction(w) for w in kernel] for kernel in row]
                for row in instance["pristine"]]
    observed = core.analytic_channel_order(means, bias, stored, delivered)
    COUNTS["analytic_channel_hypotheses"] += 2
    kind = variant["kind"]
    restored = delivered if not observed["selected_reverse"] else [
        list(reversed(row)) for row in delivered]
    coefficient_equal = delivered == pristine
    same_kernel_sums = ([[sum(k, Fraction(0)) for k in row] for row in delivered]
                        == [[sum(k, Fraction(0)) for k in row] for row in pristine])
    if kind == "channel_reversal":
        passed = (observed["verdict"] == "CHANNEL_ORDER_CANDIDATE"
                  and observed["selected_reverse"] is True and restored == pristine
                  and observed["residuals"][0]["residual"] > 0)
        if passed:
            COUNTS["channel_reversal_recovered"] += 1
    elif kind == "spatial_reversal":
        passed = (observed["verdict"] == "STATISTICS_COMPATIBLE_NOT_CERTIFIED_FAULT_FREE"
                  and observed["selected_reverse"] is False and not coefficient_equal
                  and same_kernel_sums and observed["residuals"][0]["residual"] == 0)
        if passed:
            COUNTS["spatial_negative_controls_unidentified"] += 1
    else:
        passed = (kind == "none" and coefficient_equal and same_kernel_sums
                  and observed["selected_reverse"] is False
                  and observed["verdict"] == "STATISTICS_COMPATIBLE_NOT_CERTIFIED_FAULT_FREE")
    COUNTS["diagnostic_cases"] += 1
    return {"id": instance["id"] + "_" + kind, "kind": "analytic_diagnostic",
            "passed": passed, "planted_variant": kind,
            "observed": rational_record(observed),
            "delivered_equals_pristine_coefficients": coefficient_equal,
            "kernel_sums_equal_to_pristine": same_kernel_sums,
            "selected_candidate_equals_pristine": restored == pristine,
            "function_change_negative_control_basis":
                "Different convolution coefficients imply different linear maps on unrestricted patches; no input or model forward was evaluated." if kind == "spatial_reversal" else None,
            "not_a_fault_free_certificate": True}

def nonlinear_case(law):
    xs = [Fraction(x) for x in law["support"]]
    ps = [Fraction(p) for p in law["probabilities"]]
    mean = sum((p*x for p, x in zip(ps, xs)), Fraction(0))
    second = sum((p*x*x for p, x in zip(ps, xs)), Fraction(0))
    relu = sum((p*max(x, Fraction(0)) for p, x in zip(ps, xs)), Fraction(0))
    passed = (len(xs) == len(ps) == 2 and sum(ps) == 1 and min(ps) > 0
              and mean == Fraction(law["expected_mean"])
              and second == Fraction(law["expected_second_moment"])
              and relu == Fraction(law["expected_relu_mean"]))
    COUNTS["nonlinear_moment_laws"] += 1
    return {"id": law["id"], "kind": "exact_nonidentifiability_law",
            "passed": passed, "mean": rational_record(mean),
            "second_moment": rational_record(second), "relu_mean": rational_record(relu)}

def main():
    require(len(sys.argv) == 3 and sys.argv[1] == "--freeze-sha256", "CLI")
    freeze_bytes = (ROOT / "SOURCE_FREEZE.json").read_bytes()
    require(digest(freeze_bytes) == sys.argv[2], "source freeze")
    freeze = json.loads(freeze_bytes)
    require(freeze["execution_id"] == EXPECTED_ID, "execution identity")
    require(not OUT.exists(), "run_once already exists; no replay")
    source_descriptors = []
    bound_paths = {str(ROOT / "SOURCE_FREEZE.json")}
    for item in freeze["files"]:
        relative = item["path"]
        require(relative == str(Path(relative)) and not Path(relative).is_absolute()
                and ".." not in Path(relative).parts, "relative binding")
        path = ROOT / relative
        require(not path.is_symlink(), "source symlink")
        source_descriptors.append(check_descriptor(path, item))
        bound_paths.add(str(path))
    env = json.loads((ROOT / "ENVIRONMENT.json").read_bytes())
    require(sys.version == env["python_version"]
            and sys.executable == env["python_executable"]
            and sys.byteorder == "little" and sys.platform == "linux",
            "actual interpreter")
    for item in env["runtime_key_files"]:
        check_descriptor(Path(item["path"]), item)
        bound_paths.add(item["path"])
    require(sorted(os.sched_getaffinity(0)) == [0], "single core")
    for name in sys.modules:
        require(name.split(".")[0] not in {"numpy", "torch", "random", "secrets",
                                        "socket", "subprocess"},
                "forbidden preimport " + name)
    core_path = ROOT / "source" / "word_patch.py"
    spec = importlib.util.spec_from_file_location("fixed_word_patch", core_path)
    core = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(core)
    # Frozen output namespace and ordinary stdlib source reads only.
    output_paths = {str(OUT / name) for name in OUTPUT_NAMES}
    allowed_reads = bound_paths | output_paths | {str(OUT)}
    def audit(event, args):
        denied = False
        if event.startswith(("socket.", "subprocess.", "os.exec", "os.spawn",
                             "os.fork", "ctypes.dlopen")) or event == "os.system":
            denied = True
        elif event in {"os.remove", "os.rename", "os.rmdir"}:
            denied = True
        elif event == "import":
            if str(args[0]).split(".")[0] in {"numpy", "torch", "random", "secrets",
                                               "socket", "subprocess", "ctypes"}:
                denied = True
        elif event == "open":
            ACCESS["open_events"] += 1
            path = args[0]
            if not isinstance(path, (str, bytes, os.PathLike)):
                denied = True
            else:
                path = os.fsdecode(path)
                flags = args[2] if len(args) > 2 and isinstance(args[2], int) else 0
                mode = args[1] if len(args) > 1 and isinstance(args[1], str) else ""
                writing = bool(flags & (os.O_WRONLY | os.O_RDWR | os.O_CREAT |
                                        os.O_TRUNC | os.O_APPEND)) or any(c in mode for c in "wax+")
                denied = path not in (output_paths if writing else allowed_reads)
        if denied:
            ACCESS["denied"] += 1
            raise PermissionError("component audit denied " + event)
    OUT.mkdir(mode=0o700)
    sys.addaudithook(audit)
    write_new("EXECUTION_INTENT.json", json_bytes({
        "schema": "hepta.vision-repair-component.intent.v1",
        "execution_id": EXPECTED_ID, "source_freeze_sha256": sys.argv[2],
        "pid": os.getpid(), "parent_pid": os.getppid(),
        "planned": freeze["planned_counts"], "single_process": True,
        "target": "isolated in-memory component only",
        "resource_limits": {"internal_wall_seconds": 8, "external_wall_seconds": 10,
                            "cpu_soft_hard_seconds": [4,5],
                            "address_space_bytes": 268435456, "cpu_ids": [0]},
        "no_retry": True}))
    fd = os.open(str(OUT / "CASE_RECORDS.jsonl"),
                 os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    records = []
    error = None
    fixture = None
    try:
        fixture = json.loads((ROOT / "FIXTURES.json").read_bytes())
        COUNTS["semantic_groups_declared"] = len(set(c["group"] for c in fixture["semantic_cases"]))
        def record(value):
            global written_bytes
            data = json_bytes(value)
            written_bytes += len(data)
            require(written_bytes <= 2097152, "aggregate output")
            offset = 0
            while offset < len(data):
                n = os.write(fd, data[offset:])
                require(n > 0, "record short write")
                offset += n
            os.fsync(fd)
            records.append(value)
            COUNTS["total_case_records"] += 1
        for case in fixture["semantic_cases"]:
            check_deadline()
            record(semantic_case(core, case))
        for instance in fixture["diagnostic_instances"]:
            for variant in instance["variants"]:
                check_deadline()
                record(diagnostic_case(core, instance, variant))
        for law in fixture["nonlinear_moment_laws"]:
            check_deadline()
            record(nonlinear_case(law))
        require(COUNTS == fixture["expected_counts"] == freeze["planned_counts"],
                "count mismatch")
        relu_values = {(r["relu_mean"]["numerator"], r["relu_mean"]["denominator"])
                       for r in records if r["kind"] == "exact_nonidentifiability_law"}
        require(len(relu_values) == 3, "nonidentifiability witnesses not distinct")
        require(all(r["passed"] for r in records), "at least one frozen case failed")
        require(ACCESS["denied"] == 0, "forbidden access attempted")
    except BaseException as exc:
        error = {"type": type(exc).__name__, "message": str(exc)}
    finally:
        os.fsync(fd)
        os.close(fd)
    after = []
    postcheck_pass = True
    try:
        for item in freeze["files"]:
            after.append(check_descriptor(ROOT / item["path"], item))
        check_descriptor(ROOT / "SOURCE_FREEZE.json",
                         {"bytes": len(freeze_bytes), "sha256": sys.argv[2]})
        for item in env["runtime_key_files"]:
            check_descriptor(Path(item["path"]), item)
    except BaseException as exc:
        postcheck_pass = False
        if error is None:
            error = {"type": type(exc).__name__, "message": str(exc)}
    success = error is None
    write_new("INPUTS_AFTER.json", json_bytes({"source_files": after,
              "source_freeze_sha256": sys.argv[2], "runtime_key_files_unchanged": postcheck_pass}))
    if success:
        check_deadline()
    result = {
        "schema": "hepta.vision-repair-component.result.v1",
        "execution_id": EXPECTED_ID, "source_freeze_sha256": sys.argv[2],
        "status": "COMPLETED" if success else "FAILED",
        "component_mechanism_qualification_pass": success,
        "author_benchmark_reproduction": False, "production_adoption": False,
        "counts": dict(COUNTS), "access": dict(ACCESS),
        "failed_case_ids": [r["id"] for r in records if not r["passed"]],
        "error": error, "cases": records,
        "resource_observation": {
            "elapsed_seconds_before_result_fsync": elapsed(),
            "process_cpu_seconds_before_result_fsync": cpu_used(),
            "max_rss_bytes": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * 1024,
            "actual_affinity": sorted(os.sched_getaffinity(0)),
            "measurement_kind": "prefix; external tool return and Bash time recorded separately"},
        "scope": {"model_forward_calls": 0, "gradient_calls": 0, "optimizer_updates": 0,
                  "scientific_RNG_API_calls": 0, "H_calls": 0, "SDK_calls": 0,
                  "HIA_native_calls": 0, "new_processes_from_component": 0,
                  "analytic_linear_moment_contractions_are_not_forward_calls": True,
                  "Fraction_internal_operation_count": "NOT_INSTRUMENTED",
                  "logical_diagnostic_information_boundary_not_adversarial_process_isolation": True}}
    write_new("RESULT.json", json_bytes(result))
    manifest = {"schema": "hepta.vision-repair-component.artifacts.v1",
                "excludes_itself_and_terminal": True,
                "files": [describe(OUT / n) for n in
                          ("EXECUTION_INTENT.json","CASE_RECORDS.jsonl","INPUTS_AFTER.json","RESULT.json")]}
    write_new("ARTIFACT_MANIFEST.json", json_bytes(manifest))
    terminal = {"schema": "hepta.vision-repair-component.terminal.v1",
                "execution_id": EXPECTED_ID, "status": "COMPLETED" if success else "FAILED",
                "intended_exit_code": 0 if success else 1,
                "result": describe(OUT / "RESULT.json"),
                "manifest": describe(OUT / "ARTIFACT_MANIFEST.json"),
                "elapsed_seconds_before_terminal_fsync": elapsed(),
                "process_cpu_seconds_before_terminal_fsync": cpu_used(),
                "source_freeze_sha256": sys.argv[2]}
    write_new("TERMINAL.json", json_bytes(terminal))
    directory_fd = os.open(str(OUT), os.O_RDONLY | os.O_DIRECTORY)
    os.fsync(directory_fd)
    os.close(directory_fd)
    if success:
        check_deadline()
    print(json.dumps({"status": terminal["status"], "result": terminal["result"],
                      "elapsed_seconds_through_terminal_directory_fsync": elapsed(),
                      "process_cpu_seconds_through_terminal_directory_fsync": cpu_used(),
                      "output_bytes": written_bytes}, sort_keys=True), flush=True)
    return terminal["intended_exit_code"]

if __name__ == "__main__":
    raise SystemExit(main())
