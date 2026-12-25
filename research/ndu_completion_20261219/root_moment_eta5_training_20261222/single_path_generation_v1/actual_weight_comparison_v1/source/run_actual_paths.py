"""Six fixed actual-weight references and thirty selected paths; inherited bounded outer and Epoch."""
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

ROOT = Path("/home/qian-qi/.cache/ndu-single-path-generation-282018167c22-v1")
SOURCE = ROOT / "actual_comparison_source_v1"
OUTPUT, STAGE, OUTPUT_CAP = None, None, None
IO = dict(reads=0, reserved_bytes=0, returned_bytes=0, observations=[], cleanup_errors=[])
READBACK = dict(reads=0, reserved_bytes=0, returned_bytes=0, observations=[], cleanup_errors=[])
WRITES = dict(reserved_bytes=0, returned_bytes=0, files={}, attempts=[], cleanup_errors=[])
FINAL_DEADLINE = float("inf")


def file_limit(name):
    return (6 << 20) if name == "RESULT.json" else (3 << 19) if name == "COMPARISONS.json" else (4 << 20)


def need(ok, why):
    if not ok: raise ValueError(why)

def pin(raw):
    return dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())

def stamp(s):
    return {k: getattr(s, k) for k in ("st_dev", "st_ino", "st_mode", "st_nlink",
                                      "st_size", "st_mtime_ns", "st_ctime_ns")}

def checked(path, expected, output=False, cap=4 << 20):
    book = READBACK if output else IO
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
             and event["returned"] == expected, "stable_exact_complete_input")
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
    need("/" not in name and "\\" not in name and len(WRITES["attempts"]) < 16, "bounded_output_name")
    limit = file_limit(name)
    need(len(raw) <= limit and WRITES["reserved_bytes"] + len(raw) <= OUTPUT_CAP - (0 if emergency else 65536),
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

def core_sources(source_raw, sources):
    mf = json.loads(source_raw["CORE_SOURCE_MANIFEST.json"])
    freeze = json.loads(source_raw["CORE_SOURCE_FREEZE.json"])
    need(mf["schema"] == "hepta.internal-soft-law.source-manifest.v1"
         and freeze["schema"] == "hepta.internal-soft-law.source-freeze.v1"
         and freeze["files"] == mf["files"]
         and {k: freeze["manifest"][k] for k in ("bytes", "sha256")}
             == pin(source_raw["CORE_SOURCE_MANIFEST.json"]), "complete_unchanged_core_freeze")
    for row in mf["files"]:
        if row["path"].startswith("source/") or row["path"] == "INPUT_PLAN.json":
            name = row["path"].removeprefix("source/")
            need(sources[name] == {k: row[k] for k in ("bytes", "sha256")}, "unchanged_core_member:" + name)
    for row in freeze["unchanged_capture_dependencies"]:
        name = row["name"].removeprefix("internal_law_")
        need(sources[name] == {k: row[k] for k in ("bytes", "sha256")}, "unchanged_capture_dependency:" + name)


def actual_inputs(inputs, plan):
    rows = {n: dict(r) for n, r in inputs["weight_inputs"].items()}
    for role in ("qualification", "capture"):
        prior = plan["prerequisites"][role]
        for kind, filename in (("result", "RESULT.json"), ("manifest", "MANIFEST.json")):
            rows[role + "_" + kind] = dict(path=str(Path(prior["output"]) / filename), **prior[kind])
    need(len(rows) == 12, "eight_original_NPZs_and_four_closed_prerequisites")
    return rows


def study_summary(report):
    keys = ("schema", "prepared", "completed", "strict_equivalent", "first_error", "first_mismatch",
        "final_errors", "identities", "public_before", "public_after", "identity_reserved",
        "identity_returned", "public_copy_bytes", "public_hash_bytes", "data_join", "actual_path_calls",
        "selected_mac_reserved", "selected_mac_returned", "path_totals", "expected", "scope",
        "normal_exact_cost", "total_forward_mac_reserved", "total_forward_mac_returned",
        "training_updates", "reverse_calls", "random_draws", "explicit_moment_exp", "root_log_calls",
        "physical_budget_pass", "decoder_equivalence", "conditional_uniformity",
        "old_batch64_snapshot_word_equivalence")
    summary = {k: report.get(k) for k in keys}
    calls = [p["work"] for g in report["groups"] for p in g["paths"] if p["work"] is not None]
    summary["selected_partial_work"] = {phase: {
        k: sum(w[phase][k] for w in calls) for k in (calls[0][phase] if calls else ())}
        for phase in ("attempted", "returned")}
    summary["groups"] = [dict(policy=g["policy"], index=g["index"], identity=g["identity"],
        status=g["status"], paths=[dict(route=p["route"], status=p["status"], error=p["error"])
                                 for p in g["paths"]]) for g in report["groups"]]
    summary["reference_partial_work"] = {k: v for k, v in report["reference"].items()
                                        if k not in ("exports", "reference_nodes")}
    summary["decode"] = dict(archives=len(report["decode"]["archives"]),
        members=report["decode"]["members"], reserved_bytes=report["decode"]["reserved_bytes"],
        returned_bytes=report["decode"]["returned_bytes"])
    summary["detail_artifact"] = "COMPARISONS.json"
    return summary


def main():
    global FINAL_DEADLINE, OUTPUT, STAGE, OUTPUT_CAP
    start = time.monotonic(); FINAL_DEADLINE = start + 280
    parser = argparse.ArgumentParser(__doc__)
    parser.add_argument("--stage", choices=("comparison",), required=True)
    parser.add_argument("--authorization", type=Path, required=True)
    parser.add_argument("--authorization-sha256", required=True)
    args = parser.parse_args()
    STAGE, OUTPUT, OUTPUT_CAP = args.stage, ROOT / "actual_comparison_v1", 8 << 20
    need(Path(__file__).resolve() == SOURCE / "run_actual_paths.py", "fixed_source_root")
    need(args.authorization == ROOT / "AUTH_comparison_v1.json"
         and args.authorization.stat().st_size <= 65536, "fixed_bounded_AUTH")
    auth_pin = dict(bytes=args.authorization.stat().st_size, sha256=args.authorization_sha256)
    auth = json.loads(checked(args.authorization, auth_pin))
    need(auth["schema"] == "hepta.single-path.actual-comparison-authorization.v1"
         and auth["stage"] == STAGE and auth["source_root"] == str(SOURCE)
         and auth["output"] == str(OUTPUT) and auth["source_review_complete"] is True
         and auth["automatic_retry"] is False and auth["work_seconds"] == 240
         and auth["final_seconds"] == 280 and auth["output_bytes"] == OUTPUT_CAP
         and type(auth["source_publication"]) is str and len(auth["source_publication"]) == 40
         and all(c in "0123456789abcdef" for c in auth["source_publication"]),
         "actual_Root_stage_authorization")
    OUTPUT.mkdir(parents=True, exist_ok=False)
    record = dict(schema="hepta.single-path.actual-comparison-owner-result.v1", source_revision=1,
        stage=STAGE, output=str(OUTPUT), passed=False, first_error=None, final_errors=[],
        outputs={}, source_before={}, source_after={}, input_before={}, input_after={},
        source_freeze=auth["source_freeze"], source_manifest=auth["source_manifest"],
        current_epoch=None, study=None, qualification_admission=None, capture_admission=None,
        authorization=auth, authorization_pin=auth_pin, runtime_preflight_status="not_started",
        post_numeric_serialization_scope="Complete comparison JSON follows the inherited numeric after-snapshot. No NPZ serialization, old qualification, capture, training or reverse is executed.")
    sources, input_paths, expected_inputs, input_caps = {}, {}, {}, {}
    epoch, study, rounding, report = None, None, None, None
    try:
        freeze_raw = checked(SOURCE / "SOURCE_FREEZE.json", auth["source_freeze"])
        manifest_raw = checked(SOURCE / "SOURCE_MANIFEST.json", auth["source_manifest"])
        freeze, manifest = json.loads(freeze_raw), json.loads(manifest_raw)
        need(freeze["schema"] == "hepta.single-path.actual-comparison-freeze.v1"
             and freeze["source_root"] == str(SOURCE), "fixed_execution_freeze")
        sources = freeze["files"]
        need(len(sources) == 38 and all("/" not in n and "\\" not in n for n in sources),
             "bounded_flat_source_set")
        need(all({k: manifest["files"][n][k] for k in ("bytes", "sha256")} == p for n, p in sources.items()),
             "source_manifest_freeze_join")
        source_raw = {name: checked(SOURCE / name, p) for name, p in sources.items()}
        record["source_before"] = {name: pin(raw) for name, raw in source_raw.items()}
        core_sources(source_raw, sources)
        plan, inputs = json.loads(source_raw["EXECUTION_PLAN.json"]), json.loads(source_raw["INPUT_PLAN.json"])
        fixed = json.loads(source_raw["FIXED_COMPARISON_PLAN.json"])
        need(plan["schema"] == "hepta.single-path.actual-comparison-plan.v1"
             and plan["source_root"] == str(SOURCE) and plan["output"] == str(OUTPUT)
             and auth["profile"] == plan["profile"]
             and inputs["current_runtime_history"] == plan["current_system"]
             and pin(source_raw["FIXED_COMPARISON_PLAN.json"]) == plan["fixed_design"]
             and fixed["input_npzs"] == inputs["weight_inputs"]
             and auth["qualification"] == {k: plan["prerequisites"]["qualification"][k]
                                          for k in ("actual_H", "result", "manifest")},
             "fixed_actual_stage_and_closed_qualification")
        record["profile"] = plan
        rows = actual_inputs(inputs, plan)
        need(auth["input_paths"] == {n: r["path"] for n, r in rows.items()}, "fixed_twelve_input_paths")
        input_paths = {n: Path(r["path"]) for n, r in rows.items()}
        expected_inputs = {n: {k: r[k] for k in ("bytes", "sha256")} for n, r in rows.items()}
        input_caps = {n: (6 << 20 if n.endswith("_result") else 4 << 20) for n in rows}
        input_raw = {n: checked(p, expected_inputs[n], cap=input_caps[n]) for n, p in input_paths.items()}
        record["input_before"] = {n: pin(raw) for n, raw in input_raw.items()}
        current = json.loads(source_raw["CURRENT_PROFILE_1.json"])
        prior = json.loads(source_raw["CURRENT_RUNTIME_ROOT_REVIEW.json"])
        need(prior["H_exit"] == 0 and prior["complete"] is True and prior["durable"] is True
             and prior["terminal_confirmed"] is True and prior["current_profile_full_bytes_twice_equal"] is True
             and prior["summary"]["current_profile_pin"] == plan["current_diagnostic"]["profile"]
             and pin(source_raw["CURRENT_PROFILE_1.json"]) == plan["current_diagnostic"]["profile"]
             and all(current["objects"][n]["pin"] == p for n, p in plan["current_system"].items()),
             "closed_current_runtime_observation_provenance")
        record["current_runtime_provenance"] = prior
        historical = json.loads(source_raw["RUNTIME.json"])
        need(__debug__ and sys.flags.isolated == sys.flags.no_site == sys.flags.dont_write_bytecode == 1
             and sys.byteorder == "little" and sys.pycache_prefix == str(OUTPUT / "pycache"),
             "fixed_isolated_startup")
        venv = Path(historical["executable"]).parent.parent
        sys.path[:] = [str(SOURCE), str(venv / "lib/python3.14/site-packages"), "/usr/lib/python314.zip",
                       "/usr/lib/python3.14", "/usr/lib/python3.14/lib-dynload"]
        from rescore_runtime import Epoch
        epoch = Epoch(SOURCE, OUTPUT, historical, plan["current_system"], start + 240, start + 280)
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
        import law_capture_study as _unchanged_capture
        import law_run_checks as _unchanged_old_checks
        import single_path_cases as _unchanged_single_path_checks
        import evaluate_saved_law
        import path_comparison_study as study
        import path_comparison_admission as admission
        need(sys.version_info[:3] == (3, 14, 4) and np.__version__ == "2.3.5"
             and torch.__version__ == "2.14.0+cpu" and torch.version.cuda is None and torch.version.hip is None,
             "fixed_CPU_package_versions")
        need(all(Path(p).resolve().is_relative_to(venv) for p in (np.__file__, torch.__file__)),
             "same_venv_package_paths")
        need(all(Path(sys.modules[n].__file__).resolve() == SOURCE / (n + ".py")
                 for n in plan["loaded_local_modules"]), "actual_frozen_module_paths")
        torch.set_num_threads(2); torch.set_num_interop_threads(1)
        torch.use_deterministic_algorithms(True)
        need(torch.get_default_device().type == "cpu" and rounding() == 0, "CPU_RNE")
        record["qualification_admission"] = admission.qualification(input_raw["qualification_result"],
            input_raw["qualification_manifest"], auth["qualification"], plan["prerequisites"]["qualification"], sources)
        record["capture_admission"] = admission.capture(input_raw["capture_result"],
            input_raw["capture_manifest"], plan["prerequisites"]["capture"], sources, inputs)
        report = study.new_record()
        need(report["expected"] == plan["expected_work"]
             and fixed["contexts"] == [{"row": i, "id": n} for i, n in study.CONTEXTS]
             and fixed["policies"] == list(study.ORDER), "fixed_predeclared_comparison_scope")
        prepared = study.prepare({n: input_raw[n] for n in inputs["weight_inputs"]}, inputs, report)
        epoch.snapshot("before")
        need(time.monotonic() < start + 240, "work_deadline_before_stage")
        study.run(prepared, start + 240, report)
        need(torch.get_num_threads() == 2 and torch.get_num_interop_threads() == 1
             and torch.are_deterministic_algorithms_enabled() and rounding() == 0, "numeric_settings_after")
    except BaseException:
        record["first_error"] = traceback.format_exc()
    def final(call):
        try: call()
        except BaseException: record["final_errors"].append(traceback.format_exc())
    if epoch is not None and epoch.obs["snapshots"].get("before", {}).get("complete"):
        final(lambda: epoch.snapshot("after"))
    else:
        record["current_epoch_after_scope"] = "no_complete_before_snapshot; cannot qualify"
    for name, path in input_paths.items():
        final(lambda n=name, p=path: record["input_after"].__setitem__(n, pin(checked(
            p, expected_inputs[n], cap=input_caps[n]))))
    for name, value in sources.items():
        final(lambda n=name, p=value: record["source_after"].__setitem__(n, pin(checked(SOURCE / n, p))))
    final(lambda: checked(args.authorization, auth_pin))
    final(lambda: checked(SOURCE / "SOURCE_FREEZE.json", auth["source_freeze"]))
    final(lambda: checked(SOURCE / "SOURCE_MANIFEST.json", auth["source_manifest"]))
    if report is not None:
        final(lambda: put("COMPARISONS.json", json_bytes(report)))
        record["study"] = study_summary(report)
    record["outputs"] = dict(WRITES["files"])
    stage_complete = (report is not None and report["strict_equivalent"] is True
        and record["qualification_admission"] is not None and record["capture_admission"] is not None
        and set(record["outputs"]) == {"COMPARISONS.json"})
    success = (record["first_error"] is None and not record["final_errors"]
        and record["source_before"] == record["source_after"] == sources
        and record["input_before"] == record["input_after"] == expected_inputs
        and epoch is not None and epoch.obs["snapshots"].get("after", {}).get("complete") is True
        and stage_complete and not IO["cleanup_errors"] and not READBACK["cleanup_errors"]
        and not WRITES["cleanup_errors"])
    record.update(passed=success, elapsed_before_RESULT=time.monotonic()-start)
    if time.monotonic() >= FINAL_DEADLINE:
        record["final_errors"].append("final_deadline"); record["passed"] = False
    record["named_IO_before_RESULT"] = json.loads(json.dumps(IO))
    record["readback_IO_before_RESULT"] = json.loads(json.dumps(READBACK))
    record["output_IO_before_RESULT"] = json.loads(json.dumps(WRITES))
    try:
        put("RESULT.json", json_bytes(record))
        put("MANIFEST.json", json_bytes(dict(WRITES["files"])))
        need(time.monotonic() < FINAL_DEADLINE, "post_output_deadline")
        print(json.dumps(dict(passed=record["passed"], stage=STAGE, files=WRITES["files"],
              read_calls=IO["reads"], returned_bytes=IO["returned_bytes"],
              readback_calls=READBACK["reads"], readback_bytes=READBACK["returned_bytes"],
              wall_before_stdout=time.monotonic()-start)), flush=True)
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
