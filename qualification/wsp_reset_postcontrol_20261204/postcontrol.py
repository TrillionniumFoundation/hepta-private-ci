"""Read-only postcontrol of a preserved failed Reset qualification.

Only lossless diagnostic decoding changes. The original numerical gates,
thresholds, runtime/source checks and immutable evidence remain in force.
This process cannot turn the original failed H job into a successful job.
"""

import time

START = time.perf_counter()
CPU_START = time.process_time()

import argparse
import datetime
import hashlib
import json
import math
import os
from pathlib import Path
import signal
import stat
import sys
import traceback
import types


SCHEMA = "hcsn-reset-diagnostic-postcontrol-v1"
SOURCE_SCHEMA = "hcsn-reset-diagnostic-postcontrol-source-v1"
ORIGINAL_JOB = "1a23fde5dd8-e37d-83e8"
ORIGINAL_ROOT = "/home/qian-qi/.local/state/hcsn-moving-boundary-reset-kernel-qualification-20261204-v1"
SOURCE_MANIFEST_SHA = "6dbdd9e61dc509bc900dbc7e8db4b3021e08feaf54bbace13d9a6a8ec1eda624"
PLAN_SHA = "235a00b3b3d3d45195c81549edcd4d128124da06eb4fab1cc9ba98cb9371b447"
CODEC_SHA = "4a99b35f7806913c7db9945e3c3127143bcd44759c964791d92b9c1d87b97455"
PINS = {
    "controls/reset_supervisor.py": (39905, "936725a8dda61a9abb728697b98dba21f0a07aecac116aba3118abb7974865eb"),
    "PLAN_v1.json": (26595, PLAN_SHA),
    "RUNTIME_CAPTURE_v1.json": (22613, "11d86fdc64ae370cc7837b130a3a72868e9fe3d85c66dcba694d3571f6e814c2"),
    "run_v1/SUPERVISOR.json": (6498, "f84ce7037b34acbeec8738d8a2665dfe34140757f4780302a2dfb7485fa5618d"),
    "run_v1/START.json": (997, "c00b78ffa1b532f95d32aab6b7882de33351ca24c7ac93f1da25699c9b0949bf"),
    "run_v1/worker/RESULT.json": (49336, "bd93772ef1a687d5adfea6db5009ea32394bab42f25fff59035553e17ab8d577"),
    "run_v1/worker/METADATA.json": (26197, "bf4c656f291b0634b37506512cdeda5c3d98119e3aaddb239f7e0c2d994f9922"),
    "run_v1/worker/COMPLETION.json": (958, "00f2dcf40e6c4c6dbdafc01f31219bbb030d88205eeadc6c2acfe310640547e8"),
}
BUDGET = {
    "work_seconds": 120,
    "external_hard_seconds": 150,
    "cpu_count": 1,
    "memory_bytes": 1024 ** 3,
    "output_bytes": 128 * 1024,
    "new_MP_kernel_calls": 0,
    "model_calls": 0,
    "backward": 0,
    "training": 0,
    "random_draws": 0,
}


def need(condition, message):
    if not condition:
        raise ValueError(message)


def pin_pair(pair):
    return {"bytes": pair[0], "sha256": pair[1]}


def load_verified_module(name, path, expected):
    """Compile exactly the verified bytes; never execute an adjacent pyc."""
    path = Path(path)
    info = path.lstat()
    need(stat.S_ISREG(info.st_mode) and info.st_nlink == 1
         and info.st_uid == os.getuid() and stat.S_IMODE(info.st_mode) == 0o600,
         "private regular source required")
    with os.fdopen(os.open(path, os.O_RDONLY | os.O_NOFOLLOW), "rb") as stream:
        opened = os.fstat(stream.fileno())
        fields = ("st_dev", "st_ino", "st_size", "st_mtime_ns", "st_ctime_ns",
                  "st_mode", "st_uid", "st_gid", "st_nlink")
        need(all(getattr(info, key) == getattr(opened, key) for key in fields),
             "actual source descriptor identity changed")
        raw = stream.read(131073)
        after = os.fstat(stream.fileno())
    current = path.lstat()
    need(all(getattr(info, key) == getattr(after, key) == getattr(current, key)
             for key in fields), "source changed during verified read")
    need(len(raw) <= 131072 and len(raw) == expected["bytes"]
         and hashlib.sha256(raw).hexdigest() == expected["sha256"],
         "source bytes differ before compile")
    module = types.ModuleType(name)
    module.__file__ = str(path)
    sys.modules[name] = module
    exec(compile(raw, str(path), "exec"), module.__dict__)
    return module


def write_new(path, document):
    raw = (json.dumps(document, indent=2, allow_nan=False) + "\n").encode()
    need(len(raw) <= BUDGET["output_bytes"], "bounded postcontrol output")
    with os.fdopen(os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600), "wb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    fd = os.open(Path(path).parent, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def validate_historical_command(supervisor, root):
    command = supervisor["command"]
    prefix = [sys.executable, "-B", "-u", str(root / "candidate_v1/reset_worker.py"),
              "--plan", str(root / "PLAN_v1.json"), "--plan-sha256", PLAN_SHA,
              "--manifest-sha256", SOURCE_MANIFEST_SHA,
              "--output", str(root / "run_v1/worker"), "--deadline-monotonic"]
    need(type(command) is list and len(command) == 16 and command[:13] == prefix
         and command[14] == "--cooperative-deadline-monotonic", "original exact worker argv")
    work = float(command[13])
    cooperative = float(command[15])
    origin = work - 120
    need(math.isfinite(work) and math.isfinite(cooperative) and work > 120
         and work == origin + 120 and cooperative == origin + 150,
         "original command clock arithmetic")
    return origin


def verify(root, output, manifest_sha, receipt):
    deadline = START + BUDGET["work_seconds"]
    control = root / "controls/reset_supervisor.py"
    legacy = load_verified_module("preserved_supervisor", control, pin_pair(PINS["controls/reset_supervisor.py"]))
    source_root = Path(__file__).resolve().parent
    own_manifest, own_manifest_pin = legacy.read_json(source_root / "POSTCONTROL_SOURCE.json", deadline)
    need(own_manifest_pin["sha256"] == manifest_sha
         and own_manifest["schema"] == SOURCE_SCHEMA
         and own_manifest["original_root"] == str(root)
         and own_manifest["output"] == str(output)
         and own_manifest["budget"] == BUDGET, "frozen prospective postcontrol manifest")
    own_rows = own_manifest["files"]
    need(type(own_rows) is list and len(own_rows) == 2
         and {row["path"] for row in own_rows} == {"postcontrol.py", "lossless_codec.py"},
         "exact two postcontrol sources")
    own_before = {row["path"]: legacy.strict_file(source_root / row["path"], deadline, expected=row)
                  for row in own_rows}
    need(own_before["lossless_codec.py"]["sha256"] == CODEC_SHA, "reviewed narrow codec source")
    original_before = {name: legacy.strict_file(root / name, deadline, expected=pin_pair(pair))
                       for name, pair in PINS.items()}
    plan, _ = legacy.read_json(root / "PLAN_v1.json", deadline, expected=original_before["PLAN_v1.json"])
    candidate, run = root / "candidate_v1", root / "run_v1"
    need(plan["schema"] == legacy.PLAN_SCHEMA and plan["candidate"] == str(candidate)
         and plan["output"] == str(run) and plan["budget"] == legacy.BUDGET,
         "unchanged original plan paths and numerical budget")
    controls_before = legacy.control_inventory(plan, deadline)
    sources_before = legacy.runtime_inventory(candidate, plan, SOURCE_MANIFEST_SHA, deadline)
    # New temporary/cache directories keep even tempfile's path probe outside
    # the original evidence tree. No original-plan field is mutated.
    new_resources = own_manifest["resource_paths"]
    need(set(new_resources) == {"TMPDIR", "TMP", "TEMP", "XDG_CACHE_HOME"}
         and all(Path(value).is_relative_to(source_root.parent / "resources")
                 for value in new_resources.values()), "new task-owned resource paths")
    # This observes the new process's cgroup; it does not reuse historical claims.
    receipt["actual_resource_enforcement"] = legacy.resource_gate({"resource_paths": new_resources}, deadline)
    original_supervisor, _ = legacy.read_json(run / "SUPERVISOR.json", deadline,
                                             expected=original_before["run_v1/SUPERVISOR.json"])
    need(original_supervisor["schema"] == legacy.SUP_SCHEMA
         and original_supervisor["passed"] is False and original_supervisor["status"] == "PARTIAL_OR_FAILED"
         and original_supervisor["returncode"] == 0 and original_supervisor["timed_out"] is False
         and original_supervisor["remaining_owned_group"] == []
         and original_supervisor["exception"]["type"] == "ValueError"
         and original_supervisor["exception"]["message"] == "MP tuple scalar format"
         and original_supervisor["plan_sha256"] == PLAN_SHA
         and original_supervisor["source_manifest_sha256"] == SOURCE_MANIFEST_SHA,
         "preserved original failure must be the diagnosed decoder failure")
    original_monotonic_start = validate_historical_command(original_supervisor, root)
    legacy.MONOTONIC_START = original_monotonic_start
    receipt["historical_clock_readback"] = {
        "original_monotonic_start_derived_from_pinned_argv": original_monotonic_start,
        "used_only_for_original_saved_clock_checks": True,
        "new_process_deadline_is_separate": True,
    }
    receipt["original_process_group_members_now"] = legacy.own_members(original_supervisor["child_identity"])
    need(receipt["original_process_group_members_now"] == [], "original owned group still active")
    before_gates = {name: getattr(legacy, name) for name in ("mp_value", "numerical_gate", "verify_records", "inspect_worker")}
    codec = load_verified_module("postcontrol_lossless_codec", source_root / "lossless_codec.py",
                                 own_before["lossless_codec.py"])
    legacy.validate_lossless, stats = codec.make_validator(legacy)
    # Only source-checked definition modules are imported; no mpmath module or kernel is executed.
    need(not any(name in sys.modules for name in ("reset_runtime", "qualification_spec", "reset_kernel_reference")),
         "no preloaded candidate module")
    for name in ("reset_kernel_reference", "qualification_spec", "reset_runtime"):
        load_verified_module(name, candidate / (name + ".py"),
                             pin_pair(legacy.FIXED_SOURCES[name + ".py"]))
    runtime, spec = sys.modules["reset_runtime"], sys.modules["qualification_spec"]
    for name in ("reset_runtime", "qualification_spec", "reset_kernel_reference"):
        module = sys.modules[name]
        need(Path(module.__file__).resolve() == candidate / (name + ".py")
             and name + ".py" in legacy.FIXED_SOURCES, "actual candidate import origin")
    need(spec.BUDGET == legacy.BUDGET and list(map(list, spec.PRECISIONS)) == plan["precisions"] == [[80, 269], [160, 535]]
         and spec.SCHEMA == plan["specification_schema"] and spec.logical_counts() == plan["logical_counts"],
         "original complete specification interface")
    runtime_before = runtime.verify_runtime(plan, check_time=lambda: legacy.check_time(deadline), module=None)
    quadrature_path = Path(plan["runtime_contract"]["mpmath"]["root"]) / "calculus/quadrature.py"
    quadrature_pin = runtime.file_identity(quadrature_path, lambda: legacy.check_time(deadline))
    need(quadrature_pin["bytes"] == 42432
         and quadrature_pin["sha256"] == "9fe6afb52f04e377e857ee6daf99687e03816a2314604f0026341c588f5070a9",
         "reviewed mpmath guard-bit provenance")
    # This calls the unchanged 191-file inventory, record layout and 3485-gate readback.
    artifact = legacy.inspect_worker(run, candidate, plan, SOURCE_MANIFEST_SHA, PLAN_SHA, deadline, spec)
    after_rows, after_bytes = legacy.actual_inventory(run / "worker", deadline)
    need(after_rows == artifact["physical_files"] and after_bytes == artifact["worker_physical_bytes"],
         "every original worker byte unchanged after gate validation")
    sources_after = legacy.runtime_inventory(candidate, plan, SOURCE_MANIFEST_SHA, deadline)
    controls_after = legacy.control_inventory(plan, deadline)
    runtime_after = runtime.verify_runtime(plan, check_time=lambda: legacy.check_time(deadline), module=None)
    original_after = {name: legacy.strict_file(root / name, deadline, expected=pin_pair(pair))
                      for name, pair in PINS.items()}
    own_after = {row["path"]: legacy.strict_file(source_root / row["path"], deadline, expected=row)
                 for row in own_rows}
    legacy.strict_file(source_root / "POSTCONTROL_SOURCE.json", deadline, expected=own_manifest_pin)
    need(original_after == original_before and sources_before == sources_after
         and controls_before == controls_after and own_before == own_after
         and runtime_before == runtime_after, "before/after source, evidence and runtime equality")
    need(all(getattr(legacy, name) is function for name, function in before_gates.items()),
         "unchanged original numerical functions")
    need(not any(name == "mpmath" or name.startswith("mpmath.") or name == "numpy"
                 or name.startswith("numpy.") or name == "torch" or name.startswith("torch.")
                 for name in sys.modules), "no MP or model framework execution")
    need(artifact["complete_publication"] and artifact["artifact_passed"]
         and artifact["scientific_passed"] and artifact["worker_passed"], "original complete scientific conjunction")
    receipt.update({
        "source_manifest": own_manifest_pin,
        "postcontrol_sources": own_before,
        "original_pins": original_before,
        "original_source_inventory": sources_before,
        "original_control_inventory": controls_before,
        "runtime_before": runtime_before,
        "runtime_after": runtime_after,
        "mpmath_quadrature_source": quadrature_pin,
        "codec_statistics": dict(stats),
        "artifact_readback": artifact,
        "every_original_worker_byte_unchanged": True,
        "original_numerical_functions_and_thresholds_unchanged": True,
        "source_control_runtime_unchanged": True,
        "postcontrol_passed": True,
        "status": "POSTCONTROL_COMPLETE",
    })
    legacy.check_time(deadline)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--original-root", required=True)
    parser.add_argument("--output", required=True)
    parser.add_argument("--manifest-sha256", required=True)
    args = parser.parse_args()
    root, output = Path(args.original_root), Path(args.output)
    need(str(root) == ORIGINAL_ROOT and root.resolve(strict=True) == root,
         "this postcontrol is bound to the diagnosed immutable original run")
    need(output.is_absolute() and ".." not in output.parts
         and output.parent.resolve(strict=True) == output.parent
         and not output.is_relative_to(root), "new output outside original evidence tree")
    receipt = {
        "schema": SCHEMA, "status": "POSTCONTROL_FAILED", "postcontrol_passed": False,
        "started_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "budget": BUDGET, "original_job_id": ORIGINAL_JOB,
        "original_job_status": "failed", "original_job_exit_code": 2,
        "original_failure_overridden": False,
        "original_job_terminal_observed_separately": True,
        "new_authoritative_H_terminal_required": True,
        "new_MP_kernel_calls": 0, "model_calls": 0, "backward": 0, "training": 0,
        "quadrature_error_enclosure_claimed": False,
        "model_quality_or_profit_claimed": False,
    }
    created = False

    def expire(_signum, _frame):
        raise TimeoutError("new postcontrol whole-stage deadline")

    signal.signal(signal.SIGALRM, expire)
    signal.setitimer(signal.ITIMER_REAL, max(0.001, START + BUDGET["work_seconds"] - time.perf_counter()))
    try:
        output.mkdir(mode=0o700, exist_ok=False)
        created = True
        info = output.lstat()
        need(stat.S_IMODE(info.st_mode) == 0o700 and info.st_uid == os.getuid(), "private new output")
        verify(root, output, args.manifest_sha256, receipt)
    except BaseException as error:
        receipt["postcontrol_passed"] = False
        receipt["status"] = "POSTCONTROL_FAILED"
        receipt["exception"] = {"type": type(error).__name__, "message": str(error),
                                "traceback": "".join(traceback.format_exception(error))[-6000:]}
    finally:
        receipt["wall_seconds_before_receipt"] = time.perf_counter() - START
        receipt["cpu_seconds_before_receipt"] = time.process_time() - CPU_START
        receipt["receipt_tail_and_python_startup_unmeasured"] = True
        if created:
            try:
                receipt_pin = write_new(output / "POSTCONTROL.json", receipt)
            except BaseException as error:
                receipt["postcontrol_passed"] = False
                receipt["status"] = "POSTCONTROL_FAILED"
                receipt["publication_error"] = {"type": type(error).__name__, "message": str(error)}
                receipt_pin = None
        else:
            receipt_pin = None
        print(json.dumps({key: receipt.get(key) for key in ("schema", "status", "postcontrol_passed",
              "original_job_status", "original_failure_overridden", "codec_statistics",
              "wall_seconds_before_receipt", "exception", "publication_error")}
              | {"receipt": receipt_pin}, allow_nan=False), flush=True)
        signal.setitimer(signal.ITIMER_REAL, 0)
    return 0 if receipt["postcontrol_passed"] else 2


if __name__ == "__main__":
    raise SystemExit(main())
