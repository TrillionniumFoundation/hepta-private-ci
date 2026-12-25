"""One bounded, separately authorized B1 admission qualification; no model."""
# The same reviewed first probe precedes argument/source/GO/runtime checks.
import sys
_SOURCE = "/home/alex/work/cell-fcf2-learn-a4-accounting-b1-20261223"
sys.path.insert(0, _SOURCE + "/source")
from prospective_start import capture
_ORIGIN = capture()

import argparse
import hashlib
import json
import os
import pathlib
import signal
import stat
import time
import traceback

_BASE = pathlib.Path("/home/alex/work/cell-fcf2-learn-a4-b1-admission-exec-20261223-v1")
_OUT = pathlib.Path("/home/alex/work/cell-fcf2-learn-a4-b1-admission-result-20261223-v1")
_HELPERS = pathlib.Path("/home/alex/work/cell-fcf2-learn-a4-b1-admission-qualification-20261223-v1")
_MAX_OUTPUT = 4194304
_DEADLINE = _ORIGIN["monotonic_ns"] + 60_000_000_000
_STAGE = "early_origin"
_CREATED = False

def require(value, message):
    if not value:
        raise ValueError(message)

def checked_path(value):
    path = pathlib.Path(value)
    require(path.is_absolute() and ".." not in path.parts, "absolute contained path")
    for item in (path, *path.parents):
        require(not item.is_symlink(), "no path alias")
    return path

def read(path, cap=1048576):
    path = checked_path(path)
    with path.open("rb") as stream:
        before = os.fstat(stream.fileno())
        require(stat.S_ISREG(before.st_mode) and before.st_nlink == 1
                and 0 <= before.st_size <= cap, "bounded independent regular input")
        raw = stream.read(cap + 1)
        after = os.fstat(stream.fileno())
    identity = lambda value: (value.st_dev, value.st_ino, value.st_size,
                              value.st_mtime_ns, value.st_ctime_ns)
    require(identity(before) == identity(after) and len(raw) == before.st_size,
            "unchanged complete input")
    return raw

def pin(path, cap=1048576):
    raw = read(path, cap)
    return {"path": str(checked_path(path)), "bytes": len(raw),
            "sha256": hashlib.sha256(raw).hexdigest()}

def pinned(value):
    raw = read(value["path"])
    require(len(raw) == value["bytes"]
            and hashlib.sha256(raw).hexdigest() == value["sha256"], "exact input pin")
    return raw

def write(path, value):
    path = checked_path(path)
    raw = (json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()
    require(len(raw) <= _MAX_OUTPUT, "bounded original observation")
    with path.open("xb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    fd = os.open(path.parent, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)
    return pin(path, _MAX_OUTPUT)

def check_deadline():
    require(time.monotonic_ns() < _DEADLINE, "original complete 60-second deadline")

def alarm(_signum, _frame):
    raise TimeoutError("original B1 admission deadline; no renewed budget")

def full_guard(inputs, go):
    manifest = json.loads(pinned(go["execution_manifest"]))
    require(manifest["schema"] == "hepta.learn.har.a4-b1-admission-source-closure.v1"
            and manifest["source_manifest"] == inputs["source_manifest"]
            and manifest["groups"] == inputs["groups"], "exact reviewed closure")
    expected = set()
    for item in manifest["files"]:
        require(item["path"] not in expected, "one source input per path")
        pinned(item)
        expected.add(item["path"])
    require(len(expected) == 79, "73 B1 members, manifest, two helpers, runner, contract, inputs")
    source = json.loads(pinned(inputs["source_manifest"]))
    require(source["schema"] == "hepta.learn.har.a4-sources.v2"
            and source["accounting_mode"] == "fixed_assets_prospective_B1"
            and len(source["files"]) == 73, "original entire B1 source")
    for item in source["files"]:
        relative = pathlib.PurePosixPath(item["path"])
        require(not relative.is_absolute() and ".." not in relative.parts,
                "contained original source member")
        full = {"path": str(pathlib.Path(_SOURCE).joinpath(*relative.parts)),
                "bytes": item["bytes"], "sha256": item["sha256"]}
        require(full["path"] in expected, "complete B1 closure included")
        pinned(full)
    return manifest

def output_bytes():
    total = 0
    for path in _OUT.rglob("*"):
        require(not path.is_symlink(), "no evidence aliases")
        if path.is_file():
            require(path.stat().st_nlink == 1, "independent evidence files")
            total += path.stat().st_size
    require(total <= _MAX_OUTPUT, "original four MiB logical retained-output limit")
    return total

def main():
    global _STAGE, _CREATED
    if not __debug__:
        raise RuntimeError("optimization is forbidden")
    os.umask(0o077)
    signal.signal(signal.SIGALRM, alarm)
    check_deadline()
    signal.setitimer(signal.ITIMER_REAL, (_DEADLINE - time.monotonic_ns()) / 1e9)
    parser = argparse.ArgumentParser()
    parser.add_argument("--inputs", required=True)
    parser.add_argument("--inputs-sha256", required=True)
    parser.add_argument("--go", required=True)
    parser.add_argument("--go-sha256", required=True)
    args = parser.parse_args()
    require(checked_path(args.inputs) == _BASE / "EXECUTION_INPUTS_V1.json"
            and checked_path(args.go) == _BASE / "ROOT_EXECUTION_GO_V1.json",
            "original fixed input and GO locations")
    input_pin = pin(args.inputs)
    go_pin = pin(args.go)
    require(input_pin["sha256"] == args.inputs_sha256
            and go_pin["sha256"] == args.go_sha256, "explicit reviewed dispatch identities")
    inputs, go = json.loads(pinned(input_pin)), json.loads(pinned(go_pin))
    require(inputs["schema"] == "hepta.learn.har.a4-b1-admission-inputs.v1"
            and inputs["source_root"] == _SOURCE
            and inputs["helper_root"] == str(_HELPERS)
            and inputs["output_root"] == str(_OUT), "fixed actual inputs")
    limits = {"outer_seconds": 90, "internal_seconds": 60, "memory_max_bytes": 268435456,
              "cpu_quota_percent": 100, "nice": 15, "logical_output_bytes": _MAX_OUTPUT}
    groups = ["original_runtime_origin", "history_and_asset_admission"]
    require(inputs["limits"] == limits and inputs["groups"] == groups,
            "original two-group bounded plan")
    require(go["schema"] == "hepta.learn.har.a4-b1-admission-go.v1"
            and go["status"] == "GO"
            and go["stage"] == "ARTIFICIAL_B1_ADMISSION_ONLY"
            and go["inputs"] == input_pin and go["runner"] == pin(__file__)
            and go["source_manifest"] == inputs["source_manifest"]
            and go["runtime_contract"] == inputs["runtime_contract"]
            and go["groups"] == groups and go["limits"] == limits
            and go["production_function_calls"] == {"initial_shared": 10, "assets": 3}
            and go["automatic_retries"] == 0
            and go["formal_study_authorized"] is False
            and go["Reader_native_training_calls"] == 0
            and go["old20_gross2_reruns"] == 0, "exact finite-only root GO")
    _STAGE = "source_and_runtime_admission"
    before_manifest = full_guard(inputs, go)
    require(not _OUT.exists(), "one create-only qualification attempt")
    _OUT.mkdir(mode=0o700)
    _CREATED = True
    write(_OUT / "ORIGINAL_START.json", _ORIGIN)
    write(_OUT / "DISPATCH_INPUTS.json", {"inputs": input_pin, "go": go_pin,
                                        "argv": sys.argv, "limits": limits})
    import runtime_owner
    import runtime_measure
    binding = runtime_owner.configure(inputs["runtime_contract"])
    after = runtime_measure.snapshot(_OUT, exclusive=True)
    require(after["memory_max_bytes"] <= limits["memory_max_bytes"], "actual finite memory cap")
    write(_OUT / "ACTUAL_OWNER_BINDING.json", binding)
    write(_OUT / "ORIGINAL_AFTER.json", after)
    originals = _OUT / "runtime_originals"
    originals.mkdir(mode=0o700)
    for name, original in binding["original_files"].items():
        raw = pinned(original)
        destination = originals / name
        with destination.open("xb") as stream:
            stream.write(raw)
            stream.flush()
            os.fsync(stream.fileno())
        require(pin(destination)["sha256"] == original["sha256"], "raw runtime original copy")
    write(_OUT / "SOURCE_BEFORE.json", before_manifest)
    for helper in inputs["helpers"]:
        pinned(helper)
    sys.path.insert(0, str(_HELPERS))
    import qualification_admission
    _STAGE = "two_admission_groups"
    result_pin = qualification_admission.run_admission_qualification(
        _OUT / "groups", source_root=pathlib.Path(_SOURCE), origin=_ORIGIN, after=after)
    result = json.loads(pinned(result_pin))
    require(result["status"] == "PASS" and result["groups_passed"] == result["groups_total"] == 2
            and result["production_function_calls"] == {"initial_shared": 10, "assets": 3}
            and result["expected_rejections"] == 11 and len(result["calls"]) == 13
            and sum(call["returned"] for call in result["calls"]) == 2,
            "complete fixed real-function roster")
    for key in ("science_gate_calls", "curator_calls", "model_calls", "Reader_calls",
                "native_calls", "formal_feature_or_label_payload_reads", "old_20_or_gross_2_reruns"):
        require(result[key] == 0, "declared finite-only scope: " + key)
    _STAGE = "final_source_and_runtime_checks"
    final = runtime_measure.snapshot(_OUT, exclusive=True)
    runtime_measure.difference(after, final)
    require(full_guard(inputs, go) == before_manifest, "complete source closure unchanged")
    write(_OUT / "SOURCE_AFTER.json", before_manifest)
    write(_OUT / "ACTUAL_FINAL_SNAPSHOT.json", final)
    total = output_bytes()
    check_deadline()
    wrapper = write(_OUT / "WRAPPER_RESULT.json", {
        "schema": "hepta.learn.har.a4-b1-admission-wrapper.v1", "status": "PASS",
        "groups": result_pin, "groups_passed": 2, "production_function_calls": 13,
        "expected_rejections": 11, "inputs": input_pin, "go": go_pin,
        "source_manifest": inputs["source_manifest"], "execution_manifest": go["execution_manifest"],
        "original_monotonic_ns": _ORIGIN["monotonic_ns"],
        "observed_monotonic_ns": time.monotonic_ns(), "deadline_ns": _DEADLINE,
        "actual_owner": binding, "actual_final_snapshot": final,
        "retained_bytes_before_wrapper": total, "Reader_native_training_calls": 0,
        "official_payload_reads": 0, "old20_gross2_reruns": 0,
        "formal_study_authorized": False, "historical_total_active_ns": None,
        "terminal_rule": "PASS requires this result, terminal PASS, and original h exit 0",
    })
    output_bytes()
    check_deadline()
    write(_OUT / "TERMINAL_GATE.json", {
        "schema": "hepta.learn.har.a4-b1-admission-terminal.v1", "status": "PASS",
        "wrapper": wrapper, "actual_monotonic_ns": time.monotonic_ns(),
        "original_deadline_ns": _DEADLINE,
        "scope": "original source checks, two groups and required retention; no hard-real-time fsync claim",
    })
    output_bytes()
    check_deadline()
    signal.setitimer(signal.ITIMER_REAL, 0)
    print(json.dumps({"status": "PASS", "wrapper": wrapper, "groups": 2, "calls": 13}))
    return 0

try:
    raise SystemExit(main())
except BaseException as error:
    if isinstance(error, SystemExit) and error.code == 0:
        raise
    signal.setitimer(signal.ITIMER_REAL, 0)
    failure = {"schema": "hepta.learn.har.a4-b1-admission-wrapper.failure.v1",
               "status": "STOPPED_NO_RETRY", "stage": _STAGE, "origin": _ORIGIN,
               "exception_type": type(error).__name__, "message": str(error),
               "traceback": traceback.format_exc(), "formal_study_authorized": False,
               "no_remaining_group_or_model_retries": True}
    if _CREATED:
        try:
            write(_OUT / "WRAPPER_FAILURE.json", failure)
        except BaseException:
            pass
    print(json.dumps(failure), file=sys.stderr)
    raise SystemExit(1)
