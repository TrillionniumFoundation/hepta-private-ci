"""Run only the twelve frozen due-time methods under the inherited bounded Epoch."""
import argparse
import ctypes
import hashlib
import json
import os
from pathlib import Path
import stat
import sys
import time
import traceback

ROOT = Path("/home/qian-qi/.cache/ndu-joint-due-time-causality-282018167c22-v1")
SOURCE = ROOT / "execution_source_v1"
OUTPUT, STAGE, OUTPUT_CAP = None, None, None
IO = dict(reads=0, reserved_bytes=0, returned_bytes=0, observations=[], cleanup_errors=[])
READBACK = dict(reads=0, reserved_bytes=0, returned_bytes=0, observations=[], cleanup_errors=[])
WRITES = dict(reserved_bytes=0, returned_bytes=0, files={}, attempts=[], cleanup_errors=[])
FINAL_DEADLINE = float("inf")


def file_limit(name):
    return (6 << 20) if name == "RESULT.json" else (1 << 18) if name == "CASES.json" else (1 << 16)


def need(ok, why):
    if not ok: raise ValueError(why)

def pin(raw):
    return dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())

def stamp(s):
    return {k: getattr(s, k) for k in ("st_dev", "st_ino", "st_mode", "st_nlink",
                                      "st_size", "st_mtime_ns", "st_ctime_ns")}

def checked(path, expected, output=False, cap=4 << 20, generated=False):
    book = READBACK if output else IO
    if generated:
        need(not output and path in {OUTPUT / n for n in BUSINESS_FILES}
             and expected["sha256"] is None, "only_fixed_generated_initial_pin")
    if output:
        need(path.parent == OUTPUT, "fixed_output_readback_root")
        cap = file_limit(path.name)
    event = dict(path=str(path), expected=expected, before=None, after=None, returned=None, error=None)
    book["observations"].append(event)
    stream, fd, primary, raw = None, None, None, None
    try:
        need(time.monotonic() < FINAL_DEADLINE and path.is_absolute()
             and path.resolve(strict=True) == path, "canonical_input_and_deadline")
        before = path.lstat(); event["before"] = stamp(before)
        need(stat.S_ISREG(before.st_mode) and before.st_nlink == 1
             and type(expected["bytes"]) is int and 0 <= expected["bytes"] <= cap
             and before.st_size == expected["bytes"], "regular_exact_bounded_input")
        need(book["reads"] < (16 if output else 192)
             and book["reserved_bytes"] + expected["bytes"] + 1 <= ((OUTPUT_CAP + 16) if output else 32 << 20),
             "named_IO_pre_read_cap")
        book["reads"] += 1; book["reserved_bytes"] += expected["bytes"] + 1
        fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC)
        stream = os.fdopen(fd, "rb"); fd = None
        need(stamp(os.fstat(stream.fileno())) == event["before"], "same_open_input")
        raw = stream.read(expected["bytes"] + 1)
        book["returned_bytes"] += len(raw); event["returned"] = pin(raw)
        event["after"] = stamp(path.lstat())
        need(event["before"] == event["after"] == stamp(os.fstat(stream.fileno()))
             and len(raw) == expected["bytes"]
             and (generated or event["returned"] == expected), "stable_exact_complete_input")
        if generated: os.fsync(stream.fileno())
    except BaseException as error:
        primary = error; event["error"] = dict(type=type(error).__name__, message=str(error)[:2000])
    for close in ([lambda: os.close(fd)] if fd is not None else []) + ([stream.close] if stream is not None else []):
        try: close()
        except BaseException as error:
            book["cleanup_errors"].append(dict(type=type(error).__name__, message=str(error)))
            if primary is None: primary = error
    if primary is not None: raise primary
    return raw

def put(name, raw, emergency=False):
    need(name in ("CASES.json", "RESULT.json", "MANIFEST.json", "FINALIZATION_FAILED.json")
         and len(WRITES["attempts"]) < 16, "bounded_output_name")
    limit = file_limit(name)
    need(len(raw) <= limit and WRITES["reserved_bytes"] + len(raw) <= OUTPUT_CAP - BUSINESS_CAP - (0 if emergency else 65536),
         "whole_output_write_cap")
    WRITES["reserved_bytes"] += len(raw)
    item = dict(name=name, expected=pin(raw), returned=0, readback=False)
    WRITES["attempts"].append(item)
    with (OUTPUT / name).open("xb") as stream:
        returned = stream.write(raw); item["returned"] = returned
        WRITES["returned_bytes"] += returned
        need(returned == len(raw), "complete_output_write")
        stream.flush(); os.fsync(stream.fileno())
    need(checked(OUTPUT / name, item["expected"], output=True) == raw, "whole_output_bytes_readback")
    item["readback"] = True; WRITES["files"][name] = item["expected"]

def json_bytes(value):
    return (json.dumps(value, sort_keys=True, allow_nan=False) + "\n").encode()

BUSINESS_FILES = ("cases/actual_due_member/packet_0.json", "cases/actual_due_member/packet_1.json",
                  "cases/actual_due_member/public.json", "cases/actual_missing_due/public.json")
BUSINESS_CAP = 4 * (1 << 16)


def fixed_business_files(record):
    found = {}
    for folder, children in (("cases", ("actual_due_member", "actual_missing_due")),
        ("cases/actual_due_member", ("packet_0.json", "packet_1.json", "public.json")),
        ("cases/actual_missing_due", ("public.json",))):
        path = OUTPUT / folder
        if not path.exists(): continue
        need(path.resolve(strict=True) == path and stat.S_ISDIR(path.lstat().st_mode),
             "ordinary_case_directory")
        entries = []
        with os.scandir(path) as rows:
            for row in rows:
                need(len(entries) < len(children), "fixed_case_entry_cap")
                entries.append(row.name)
        need(set(entries) <= set(children), "only_fixed_case_members")
        for name in entries:
            child = path / name
            if str(child.relative_to(OUTPUT)) not in BUSINESS_FILES: continue
            size = child.lstat().st_size
            raw = checked(child, dict(bytes=size, sha256=None), cap=1 << 16, generated=True)
            observed = pin(raw); record["business_outputs"][str(child.relative_to(OUTPUT))] = observed
            need(checked(child, observed, cap=1 << 16) == raw, "complete_case_byte_readback")
            found[str(child.relative_to(OUTPUT))] = observed
        fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | os.O_CLOEXEC)
        try: os.fsync(fd)
        finally: os.close(fd)
    return found


def run_cases(module, names, deadline, report):
    import unittest
    need(unittest.defaultTestLoader.getTestCaseNames(module.DueTimeTests) == names,
         "exact_twelve_frozen_names")
    need(module.OUTPUT is None and module.ADAPTER is None and module.ACTUAL == [],
         "one_due_time_invocation")
    module.OUTPUT = OUTPUT / "cases"; module.OUTPUT.mkdir(mode=0o700)
    module.STARTED = time.monotonic()
    result = unittest.TestResult()
    report["actual_reads"] = module.ACTUAL
    try:
        for row in report["cases"]:
            need(time.monotonic() < deadline, "due12_work_deadline_before_case")
            row["status"] = "started"; row["wall_start"] = time.monotonic()
            failure_count, error_count = len(result.failures), len(result.errors)
            module.DueTimeTests(row["name"]).run(result)
            row.update(status="failed" if len(result.failures) > failure_count
                       or len(result.errors) > error_count else "returned",
                       wall_end=time.monotonic())
            if row["status"] == "failed" and report["first_error"] is None:
                report["first_error"] = dict(case=row["name"],
                    failures=[detail for _, detail in result.failures[failure_count:]],
                    errors=[detail for _, detail in result.errors[error_count:]])
            need(time.monotonic() < deadline, "due12_work_deadline_after_case")
    finally:
        report.update(testsRun=result.testsRun,
            failures=[(str(t), detail) for t, detail in result.failures],
            errors=[(str(t), detail) for t, detail in result.errors],
            skipped=[(str(t), reason) for t, reason in result.skipped],
            expectedFailures=[(str(t), detail) for t, detail in result.expectedFailures],
            unexpectedSuccesses=[str(t) for t in result.unexpectedSuccesses])
        report["observed_content"] = dict(
            decoder_setup_attempts=sum(r["decoder_setup_attempted"] for r in module.ACTUAL),
            decoder_setup_returns=sum(r["decoder_setup_attempted"] and r["decoder_setup"] is not None
                                      for r in module.ACTUAL),
            due_file_attempts=sum(len(r["attempts"]) for r in module.ACTUAL),
            due_file_returns=sum(a["returned"] for r in module.ACTUAL for a in r["attempts"]),
            due_file_errors=[a["error"] for r in module.ACTUAL for a in r["attempts"] if a["error"]])
        report["passed"] = (result.testsRun == 12 and result.wasSuccessful()
            and not result.skipped and not result.expectedFailures and not result.unexpectedSuccesses
            and all(r["status"] == "returned" for r in report["cases"]))


def main():
    global FINAL_DEADLINE, OUTPUT, STAGE, OUTPUT_CAP
    start = time.monotonic(); FINAL_DEADLINE = start + 55
    parser = argparse.ArgumentParser(__doc__)
    parser.add_argument("--authorization", type=Path, required=True)
    parser.add_argument("--authorization-sha256", required=True)
    args = parser.parse_args()
    STAGE, OUTPUT, OUTPUT_CAP = "due12", ROOT / "qualification_run_v2", 8 << 20
    need(Path(__file__).resolve() == SOURCE / "run_due12.py", "fixed_source_root")
    need(args.authorization == ROOT / "AUTH_due12_v2.json"
         and args.authorization.stat().st_size <= 65536, "fixed_bounded_AUTH")
    auth_pin = dict(bytes=args.authorization.stat().st_size, sha256=args.authorization_sha256)
    auth = json.loads(checked(args.authorization, auth_pin))
    need(auth["schema"] == "hepta.joint-due-time.authorization.v1"
         and auth["stage"] == STAGE and auth["source_root"] == str(SOURCE)
         and auth["output"] == str(OUTPUT) and auth["source_review_complete"] is True
         and auth["automatic_retry"] is False and auth["work_seconds"] == 45
         and auth["final_seconds"] == 55 and auth["output_bytes"] == OUTPUT_CAP
         and auth["runtime_preflight"] == "must_complete_in_this_H_before_cases"
         and type(auth["source_publication"]) is str and len(auth["source_publication"]) == 40
         and all(c in "0123456789abcdef" for c in auth["source_publication"]),
         "actual_Root_stage_authorization")
    OUTPUT.mkdir(mode=0o700, parents=False, exist_ok=False)
    record = dict(schema="hepta.joint-due-time.owner-result.v1", source_revision=1,
        stage=STAGE, output=str(OUTPUT), passed=False, first_error=None, final_errors=[],
        outputs={}, business_outputs={}, source_before={}, source_after={},
        source_freeze=auth["source_freeze"], source_manifest=auth["source_manifest"],
        current_epoch=None, cases=None, authorization=auth, authorization_pin=auth_pin,
        runtime_preflight_status="not_started",
        scope="Original 12 methods and actual FullHX reader; no training, policy inference/export, CTMC exponential or affine golden.")
    sources, epoch, rounding, report = {}, None, None, None
    try:
        freeze_raw = checked(SOURCE / "SOURCE_FREEZE.json", auth["source_freeze"])
        manifest_raw = checked(SOURCE / "SOURCE_MANIFEST.json", auth["source_manifest"])
        freeze, manifest = json.loads(freeze_raw), json.loads(manifest_raw)
        need(freeze["schema"] == "hepta.joint-due-time.execution-freeze.v1"
             and freeze["source_root"] == str(SOURCE), "fixed_execution_freeze")
        sources = freeze["files"]
        need(len(sources) == 32 and all(type(n) is str and not Path(n).is_absolute()
             and str(Path(n)) == n and ".." not in Path(n).parts and "\\" not in n for n in sources),
             "fixed_32_safe_source_paths")
        need(set(manifest["files"]) == set(sources) | {"SOURCE_FREEZE.json"}
             and {k: manifest["files"]["SOURCE_FREEZE.json"][k] for k in ("bytes", "sha256")} == pin(freeze_raw)
             and all({k: manifest["files"][n][k] for k in ("bytes", "sha256")} == p for n, p in sources.items()),
             "source_manifest_freeze_join")
        source_raw = {name: checked(SOURCE / name, p) for name, p in sources.items()}
        record["source_before"] = {name: pin(raw) for name, raw in source_raw.items()}
        plan, design = json.loads(source_raw["EXECUTION_PLAN.json"]), json.loads(source_raw["DUE_TIME_PLAN.json"])
        need(plan["schema"] == "hepta.joint-due-time.execution-plan.v1"
             and plan["source_root"] == str(SOURCE) and plan["output"] == str(OUTPUT)
             and auth["profile"] == plan["profile"]
             and pin(source_raw["DUE_TIME_PLAN.json"]) == plan["original_design"]
             and len(design["files"]) == 22 and len(design["expected_case_names"]) == 12
             and all(sources[r["path"]] == {k: r[k] for k in ("bytes", "sha256")} for r in design["files"]),
             "exact_frozen_twenty_two_and_original_twelve")
        record["profile"] = plan
        current, prior = json.loads(source_raw["CURRENT_PROFILE_1.json"]), json.loads(source_raw["CURRENT_RUNTIME_ROOT_REVIEW.json"])
        need(prior["H_exit"] == 0 and prior["complete"] is True and prior["durable"] is True
             and prior["terminal_confirmed"] is True and prior["current_profile_full_bytes_twice_equal"] is True
             and prior["summary"]["current_profile_pin"] == plan["current_diagnostic"]["profile"]
             and pin(source_raw["CURRENT_PROFILE_1.json"]) == plan["current_diagnostic"]["profile"]
             and all(current["objects"][n]["pin"] == p for n, p in plan["current_system"].items()),
             "closed_runtime_provenance_not_current_admission")
        record["current_runtime_provenance"] = prior
        historical = json.loads(source_raw["RUNTIME.json"])
        need(__debug__ and sys.flags.isolated == sys.flags.no_site == sys.flags.dont_write_bytecode == 1
             and sys.byteorder == "little" and sys.pycache_prefix == str(OUTPUT / "pycache"),
             "fixed_isolated_startup")
        need(all(os.environ.get(n) == "1" for n in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS")),
             "fixed_single_CPU_threads")
        venv = Path(historical["executable"]).parent.parent
        sys.path[:] = [str(SOURCE), str(venv / "lib/python3.14/site-packages"), "/usr/lib/python314.zip",
                       "/usr/lib/python3.14", "/usr/lib/python3.14/lib-dynload"]
        from rescore_runtime import Epoch
        epoch = Epoch(SOURCE, OUTPUT, historical, plan["current_system"], start + 45, start + 55)
        record["current_epoch"] = epoch.obs
        record["runtime_preflight_status"] = "started_in_this_H"
        epoch.preflight()
        record["runtime_preflight_status"] = "complete_in_this_H"
        rounding = ctypes.CDLL(None).fegetround
        rounding.argtypes, rounding.restype = [], ctypes.c_int
        need(rounding() == 0, "FE_TONEAREST_before_import")
        import numpy as np
        import torch
        import encodings.cp437
        import numpy.random
        import numpy.linalg
        import numpy.lib.format
        import numpy.lib._npyio_impl
        import zipfile
        import unittest
        from tools.hcsn.digital_joint_20261102 import joint_due_time_causality_tests as due
        need(sys.version_info[:3] == (3, 14, 4) and np.__version__ == "2.3.5"
             and torch.__version__ == "2.14.0+cpu" and torch.version.cuda is None and torch.version.hip is None,
             "fixed_CPU_package_versions")
        need(all(Path(p).resolve().is_relative_to(venv) for p in (np.__file__, torch.__file__)),
             "same_venv_package_paths")
        for name, relative in plan["loaded_local_modules"].items():
            need(Path(vars(sys.modules[name])["__file__"]).resolve() == SOURCE / relative,
                 "actual_frozen_module_path:" + name)
        for name, relative in plan["namespace_packages"].items():
            need(list(vars(sys.modules[name])["__path__"]) == [str(SOURCE / relative)],
                 "single_fixed_namespace_package:" + name)
        torch.set_num_threads(1); torch.set_num_interop_threads(1)
        torch.use_deterministic_algorithms(True)
        need(torch.get_default_device().type == "cpu" and rounding() == 0, "CPU_RNE")
        report = dict(schema="hepta.joint-due-time-causality.v1",
            expected_names=design["expected_case_names"], expected_work=design["work"],
            cases=[dict(name=n, status="not_run") for n in design["expected_case_names"]],
            passed=False, testsRun=0, actual_reads=[], first_error=None,
            scope=design["scope"], dynamic_reference="Original ContentAdapter loads its fixed reference through importlib; complete source/data pins cover it although the original loader does not register it in sys.modules.")
        epoch.snapshot("before")
        need(all(str(Path(n).relative_to(SOURCE)) in sources
                 for n in epoch.obs["snapshots"]["before"]["files"] if Path(n).is_relative_to(SOURCE)),
             "all_loaded_local_files_in_fixed_source_map")
        need(time.monotonic() < start + 45, "work_deadline_before_cases")
        run_cases(due, design["expected_case_names"], start + 45, report)
        need(report["passed"], "fixed_due12_cases_passed")
        need(report["observed_content"] == dict(decoder_setup_attempts=1, decoder_setup_returns=1,
             due_file_attempts=2, due_file_returns=1,
             due_file_errors=[dict(type="FileNotFoundError", message=due.ACTUAL[1]["attempts"][0]["error"]["message"])]),
             "one_actual_adapter_two_due_attempts_one_return")
        need(torch.get_num_threads() == 1 and torch.get_num_interop_threads() == 1
             and torch.are_deterministic_algorithms_enabled() and rounding() == 0, "numeric_settings_after")
    except BaseException:
        failure = traceback.format_exc()
        record["stage_exception"] = failure
        record["first_error"] = report["first_error"] if report is not None and report["first_error"] is not None else failure
        if report is not None:
            if report["first_error"] is None: report["first_error"] = failure
            report["passed"] = False
    def final(call):
        try: call()
        except BaseException: record["final_errors"].append(traceback.format_exc())
    if epoch is not None and epoch.obs["snapshots"].get("before", {}).get("complete"):
        final(lambda: epoch.snapshot("after"))
    else:
        record["current_epoch_after_scope"] = "no_complete_before_snapshot; cannot qualify"
    final(lambda: fixed_business_files(record))
    for name, value in sources.items():
        final(lambda n=name, p=value: record["source_after"].__setitem__(n, pin(checked(SOURCE / n, p))))
    final(lambda: checked(args.authorization, auth_pin))
    final(lambda: checked(SOURCE / "SOURCE_FREEZE.json", auth["source_freeze"]))
    final(lambda: checked(SOURCE / "SOURCE_MANIFEST.json", auth["source_manifest"]))
    if report is not None:
        final(lambda: put("CASES.json", json_bytes(report)))
        record["cases"] = {k: report[k] for k in ("passed", "testsRun", "cases", "first_error")}
    record["outputs"] = {**record["business_outputs"], **WRITES["files"]}
    success = (record["first_error"] is None and not record["final_errors"]
        and record["source_before"] == record["source_after"] == sources
        and epoch is not None and epoch.obs["snapshots"].get("after", {}).get("complete") is True
        and report is not None and report["passed"] is True
        and set(record["business_outputs"]) == set(BUSINESS_FILES)
        and set(WRITES["files"]) == {"CASES.json"}
        and not IO["cleanup_errors"] and not READBACK["cleanup_errors"] and not WRITES["cleanup_errors"])
    record.update(passed=success, elapsed_before_RESULT=time.monotonic()-start)
    if time.monotonic() >= FINAL_DEADLINE:
        record["final_errors"].append("final_deadline"); record["passed"] = False
    record["named_IO_before_RESULT"] = json.loads(json.dumps(IO))
    record["readback_IO_before_RESULT"] = json.loads(json.dumps(READBACK))
    record["output_IO_before_RESULT"] = json.loads(json.dumps(WRITES))
    record["business_IO_scope"] = "Four fixed original packet/public writes and original ContentAdapter/NumPy reads are not counted as wrapper reads. Their fixed source/data and actual read receipts are retained; host CPU/wall/memory includes all work."
    try:
        put("RESULT.json", json_bytes(record))
        put("MANIFEST.json", json_bytes({**record["business_outputs"], **WRITES["files"]}))
        fd = os.open(OUTPUT, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | os.O_CLOEXEC)
        try: os.fsync(fd)
        finally: os.close(fd)
        need(time.monotonic() < FINAL_DEADLINE, "post_output_deadline")
        print(json.dumps(dict(passed=record["passed"], stage=STAGE, files=WRITES["files"],
              business_outputs=record["business_outputs"], read_calls=IO["reads"],
              returned_bytes=IO["returned_bytes"], readback_calls=READBACK["reads"],
              readback_bytes=READBACK["returned_bytes"], wall_before_stdout=time.monotonic()-start)), flush=True)
        need(time.monotonic() < FINAL_DEADLINE, "post_stdout_deadline")
        return 0 if record["passed"] else 1
    except BaseException:
        error = dict(passed=False, first_error=record["first_error"], final_errors=record["final_errors"],
                     late_error=traceback.format_exc(), verified_output_files=WRITES["files"],
                     output_attempts=WRITES["attempts"])
        try: put("FINALIZATION_FAILED.json", json_bytes(error), True)
        except BaseException: error["failure_artifact_error"] = traceback.format_exc()
        print(json.dumps(error, allow_nan=False), flush=True)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
