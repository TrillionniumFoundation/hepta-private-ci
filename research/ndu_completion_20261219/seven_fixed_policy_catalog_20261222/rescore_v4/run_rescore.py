"""One fixed seven-endpoint no-grad rescore in one explicitly recorded current epoch."""
import argparse
import ctypes
import hashlib
import io
import json
import os
from pathlib import Path
import stat
import sys
import time
import traceback

ROOT = Path("/home/qian-qi/.cache/ndu-seven-fixed-endpoint-rescore-282018167c22-v1")
SOURCE, OUTPUT = ROOT / "source_v4", ROOT / "run_v4"
IO = dict(reads=0, reserved_bytes=0, returned_bytes=0, observations=[], cleanup_errors=[])
WRITES = dict(reserved_bytes=0, returned_bytes=0, files={}, attempts=[], cleanup_errors=[])
FINAL_DEADLINE = float("inf")

def need(ok, why):
    if not ok: raise ValueError(why)

def pin(raw):
    return dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())

def stamp(s):
    return {k: getattr(s, k) for k in ("st_dev", "st_ino", "st_mode", "st_nlink",
                                      "st_size", "st_mtime_ns", "st_ctime_ns")}

def checked(path, expected):
    event = dict(path=str(path), expected=expected, before=None, after=None, returned=None, error=None)
    IO["observations"].append(event)
    stream, fd, primary, raw = None, None, None, None
    try:
        need(time.monotonic() < FINAL_DEADLINE and path.is_absolute()
             and path.resolve(strict=True) == path, "canonical_input_and_deadline")
        before = path.lstat(); event["before"] = stamp(before)
        need(stat.S_ISREG(before.st_mode) and before.st_nlink == 1
             and type(expected["bytes"]) is int and 0 <= expected["bytes"] <= 16 << 20
             and before.st_size == expected["bytes"], "regular_exact_bounded_input")
        need(IO["reads"] < 192 and IO["reserved_bytes"] + expected["bytes"] + 1 <= 32 << 20,
             "named_IO_pre_read_cap")
        IO["reads"] += 1; IO["reserved_bytes"] += expected["bytes"] + 1
        fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC)
        stream = os.fdopen(fd, "rb"); fd = None
        need(stamp(os.fstat(stream.fileno())) == event["before"], "same_open_input")
        raw = stream.read(expected["bytes"] + 1)
        IO["returned_bytes"] += len(raw); event["returned"] = pin(raw)
        event["after"] = stamp(path.lstat())
        need(event["before"] == event["after"] == stamp(os.fstat(stream.fileno()))
             and event["returned"] == expected, "stable_exact_complete_input")
    except BaseException as error:
        primary = error; event["error"] = dict(type=type(error).__name__, message=str(error)[:2000])
    for close in ([lambda: os.close(fd)] if fd is not None else []) + ([stream.close] if stream is not None else []):
        try: close()
        except BaseException as error:
            IO["cleanup_errors"].append(dict(type=type(error).__name__, message=str(error)))
            if primary is None: primary = error
    if primary is not None: raise primary
    return raw

def put(name, raw, emergency=False):
    need("/" not in name and "\\" not in name and len(WRITES["attempts"]) < 28, "bounded_output_name")
    limit = (6 if name == "RESULT.json" else 4) << 20
    need(len(raw) <= limit and WRITES["reserved_bytes"] + len(raw) <= (8 << 20) - (0 if emergency else 65536),
         "whole_output_write_cap")
    WRITES["reserved_bytes"] += len(raw)
    item = dict(name=name, expected=pin(raw), returned=0, readback=False)
    WRITES["attempts"].append(item)
    with (OUTPUT / name).open("xb") as stream:
        returned = stream.write(raw); item["returned"] = returned
        WRITES["returned_bytes"] += returned
        need(returned == len(raw), "complete_output_write")
        stream.flush(); os.fsync(stream.fileno())
    need(checked(OUTPUT / name, item["expected"]) == raw, "whole_output_bytes_readback")
    item["readback"] = True; WRITES["files"][name] = item["expected"]

def json_bytes(value):
    return (json.dumps(value, sort_keys=True, allow_nan=False) + "\n").encode()

def qualification(raw, mf_raw, q, source):
    need(json.loads(mf_raw) == {"RESULT.json": q["result"]}, "original_qualification_manifest")
    r = json.loads(raw)
    need(r["schema"] == q["result_schema"] and r["passed"] is True and r["testsRun"] == 16
         and r["first_error"] is None and r["optimizer_updates"] == 0
         and all(r[k] == [] for k in ("cleanup_errors", "failures", "errors", "skipped",
                                     "expectedFailures", "unexpectedSuccesses", "not_started_tests")),
         "closed_original_sixteen")
    need([n.rsplit(".", 1)[-1] for n in r["started_tests"]] == q["expected_names"]
         and r["source_freeze_sha256"] == q["freeze_sha256"] and r["source_freeze"] == q["freeze"]
         and r["expected_registered_work"] == r["registered_work"]["observed"] == q["expected_registered_work"]
         and r["registered_work"]["state_caps"] == q["state_caps"]
         and r["registered_work"]["caps_satisfied"] is True
         and r["registered_work"]["all_expected_checks_complete"] is True,
         "original_qualification_names_and_work")
    need(r["source_before"] == r["source_after"] == q["source_files"]
         and r["critical_before"] == r["critical_after"] and len(r["critical_before"]) == 14,
         "original_qualification_source_runtime_join")
    for name in ("model.py", "same_mu_contract.py", "selected_metrics.py", "full_metrics.py",
                 "bootstrap.py", "recovered_runtime.py", "RUNTIME.json", "EPOCH_BINDINGS.json"):
        need(q["source_files"][name] == source[name], "unchanged_previously_tested_source:" + name)
    h = q["actual_H"]
    need(h["exit_code"] == 0 and type(h["exit_code"]) is int
         and all(h[k] is True for k in ("complete", "durable", "terminal_confirmed", "stdout_eof", "stderr_eof")),
         "original_qualification_actual_H")
    return dict(actual_H=h, result=q["result"], scope="historical source qualification; not this new epoch")

def column_sources(plan, catalog, same_mu, raw):
    need(plan["common"] == catalog["common"]
         and [c["name"] for c in plan["columns"]] == [c["name"] for c in catalog["columns"]],
         "fixed_published_seven_catalog")
    inp = plan["input_files"]
    need(inp["initial_generator"] == catalog["common"]["original_initial"]["generator"]
         and inp["initial_actor"] == catalog["common"]["original_initial"]["actor"]
         and inp["train"] == catalog["common"]["P"]["file"] and inp["cohort"] == catalog["common"]["C"]["file"],
         "original_shared_inputs")
    for column, old in zip(plan["columns"], catalog["columns"]):
        need(column["parameter_after"] == old["parameter_after"]
             and column["old_full"] == old["complete_four_metric_table"], "frozen_18_and_old_table_scope")
        old_pin = old["full_four_table"] if column["name"] == "initial_baseline" else old["table"]
        need(inp[column["old"]] == old_pin, "fixed_old_table_pin")
        if column["name"] != "initial_baseline":
            weights = {"generator": same_mu["generator.npz"], "actor": same_mu["actor.npz"]} if column["name"] == "same_mu600" else old["model"]
            need(all(inp[column[k]] == weights[k] for k in ("generator", "actor")), "fixed_final_weight_bytes")
    need(inp["old_context_baseline"] == same_mu["context_baseline.npz"]
         and inp["old_initial_full"] == same_mu["initial_training.npz"]
         and inp["old_initial_legacy"] == raw["initial_training.npz"]
         and all(inp["raw_selected600_" + k] == raw[k + ".npz"] for k in ("generator", "actor")),
         "original_manifest_members")

def main():
    global FINAL_DEADLINE
    start = time.monotonic(); FINAL_DEADLINE = start + 280
    parser = argparse.ArgumentParser(__doc__)
    parser.add_argument("--authorization", type=Path, required=True)
    parser.add_argument("--authorization-sha256", required=True)
    args = parser.parse_args()
    need(Path(__file__).resolve() == SOURCE / "run_rescore.py", "fixed_source_root")
    need(args.authorization.is_absolute() and args.authorization.stat().st_size <= 65536, "bounded_AUTH")
    auth_pin = dict(bytes=args.authorization.stat().st_size, sha256=args.authorization_sha256)
    auth = json.loads(checked(args.authorization, auth_pin))
    need(auth["schema"] == "hepta.seven-fixed-rescore.authorization.v1"
         and auth["source_root"] == str(SOURCE) and auth["output"] == str(OUTPUT)
         and auth["source_review_complete"] is True and auth["automatic_retry"] is False
         and auth["work_seconds"] == 240 and auth["final_seconds"] == 280
         and type(auth["source_publication"]) is str and len(auth["source_publication"]) == 40
         and all(c in "0123456789abcdef" for c in auth["source_publication"]),
         "actual_Root_authorization")
    OUTPUT.mkdir(parents=True, exist_ok=False)
    record = dict(schema="hepta.seven-fixed-endpoint-rescore.result.v1", source_revision=4, passed=False,
                  first_error=None, final_errors=[], outputs={}, source_before={}, source_after={},
                  input_before={}, input_after={}, current_epoch=None, study=None,
                  authorization=auth, authorization_pin=auth_pin, runtime_preflight_status="not_started")
    sources, input_paths, expected_inputs, artifacts = {}, {}, {}, {}
    epoch, study, rounding, np, torch, q = None, None, None, None, None, None
    try:
        freeze_raw = checked(SOURCE / "SOURCE_FREEZE.json", auth["source_freeze"])
        manifest_raw = checked(SOURCE / "SOURCE_MANIFEST.json", auth["source_manifest"])
        freeze, manifest = json.loads(freeze_raw), json.loads(manifest_raw)
        need(freeze["schema"] == "hepta.seven-fixed-rescore.freeze.v1"
             and freeze["source_root"] == str(SOURCE), "fixed_freeze")
        sources = freeze["files"]
        need(len(sources) <= 32 and all("/" not in n and "\\" not in n for n in sources), "bounded_flat_source_set")
        need(all({k: manifest["files"][n][k] for k in ("bytes", "sha256")} == p for n, p in sources.items()),
             "source_manifest_freeze_join")
        source_raw = {name: checked(SOURCE / name, p) for name, p in sources.items()}
        record["source_before"] = {name: pin(raw) for name, raw in source_raw.items()}
        plan = json.loads(source_raw["RESCORE_PLAN.json"])
        need(auth["profile"] == plan["profile"] and plan["source_root"] == str(SOURCE)
             and plan["output"] == str(OUTPUT) and plan["source_revision"] == 4
             and len(plan["columns"]) == 7, "fixed_seven_plan")
        column_sources(plan, json.loads(source_raw["COLUMNS_CATALOG.json"]),
                       json.loads(source_raw["SAME_MU_ACTUAL_MANIFEST.json"]),
                       json.loads(source_raw["RAW_ACTUAL_MANIFEST.json"]))
        record["profile"] = plan; expected_inputs = plan["input_files"]
        need(set(auth["input_paths"]) == set(expected_inputs) and len(expected_inputs) == 25, "all_fixed_input_roles")
        for name, value in auth["input_paths"].items():
            need(type(value) is str and value.startswith("/home/qian-qi/.cache/"), "authorized_input_location")
            default = plan["default_input_paths"][name]
            need(default is None or value == default, "unchanged_declared_input_path")
            input_paths[name] = Path(value)
        input_raw = {name: checked(path, expected_inputs[name]) for name, path in input_paths.items()}
        record["input_before"] = {name: pin(raw) for name, raw in input_raw.items()}
        q = plan["qualification"]
        record["historical_qualification"] = qualification(
            checked(Path(q["result_path"]), q["result"]), checked(Path(q["manifest_path"]), q["manifest"]), q, sources)
        current = json.loads(source_raw["CURRENT_PROFILE_1.json"])
        prior_review = json.loads(source_raw["CURRENT_RUNTIME_ROOT_REVIEW.json"])
        need(prior_review["H_exit"] == 0 and prior_review["complete"] is True
             and prior_review["durable"] is True and prior_review["terminal_confirmed"] is True
             and prior_review["current_profile_full_bytes_twice_equal"] is True
             and prior_review["summary"]["current_profile_pin"] == plan["current_diagnostic"]["profile"],
             "closed_current_runtime_observation_provenance")
        record["current_runtime_provenance"] = prior_review
        need(all(current["objects"][name]["pin"] == v for name, v in plan["current_system"].items())
             and pin(source_raw["CURRENT_PROFILE_1.json"]) == plan["current_diagnostic"]["profile"],
             "actual_current_system_pins")
        historical = json.loads(source_raw["RUNTIME.json"])
        need(__debug__ and sys.flags.isolated == sys.flags.no_site == sys.flags.dont_write_bytecode == 1
             and sys.byteorder == "little" and sys.pycache_prefix == str(OUTPUT / "pycache"),
             "fixed_isolated_startup")
        venv = Path(historical["executable"]).parent.parent
        site = venv / "lib/python3.14/site-packages"
        sys.path[:] = [str(SOURCE), str(site), "/usr/lib/python314.zip",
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
        import rescore_study as study
        import rescore_layout_cases as layout
        need(sys.version_info[:3] == (3, 14, 4) and np.__version__ == "2.3.5"
             and torch.__version__ == "2.14.0+cpu" and torch.version.cuda is None and torch.version.hip is None,
             "fixed_CPU_package_versions")
        need(all(Path(p).resolve().is_relative_to(venv) for p in (np.__file__, torch.__file__)),
             "same_venv_package_paths")
        names = ("bootstrap", "recovered_runtime", "rescore_runtime", "model", "train", "common",
                 "same_mu_contract", "selected_metrics", "full_metrics", "training_shape",
                 "same_mu_support", "rescore_arrays", "rescore_study", "rescore_layout_cases")
        need(all(Path(sys.modules[n].__file__).resolve() == SOURCE / (n + ".py") for n in names),
             "actual_frozen_module_paths")
        torch.set_num_threads(2); torch.set_num_interop_threads(1)
        torch.use_deterministic_algorithms(True)
        need(torch.get_default_device().type == "cpu" and rounding() == 0, "CPU_RNE")
        record["study"] = study.new_record()
        record["study"]["layout_qualification"] = {}
        layout.run(record["study"]["decode"], start + 240, record["study"]["layout_qualification"])
        need(list(layout.NAMES) == plan["layout_qualification"]["expected_names"], "fixed_layout_cases")
        record["study"]["module_qualification"] = {}
        layout.run_modules(epoch, start + 240, record["study"]["module_qualification"])
        need(list(layout.MODULE_NAMES) == plan["module_qualification"]["expected_names"], "fixed_module_cases")
        prepared = study.prepare(input_raw, plan, record["study"])
        epoch.snapshot("before")
        need(time.monotonic() < start + 240, "work_deadline_before_scores")
        study.score(prepared, plan, start + 240, record["study"], artifacts)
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
        final(lambda n=name, p=path: record["input_after"].__setitem__(n, pin(checked(p, expected_inputs[n]))))
    for name, value in sources.items():
        final(lambda n=name, p=value: record["source_after"].__setitem__(n, pin(checked(SOURCE / n, p))))
    record["qualification_after"] = {}
    if q is not None:
        for role in ("result", "manifest"):
            final(lambda n=role: record["qualification_after"].__setitem__(
                n, pin(checked(Path(q[n + "_path"]), q[n]))))
    final(lambda: checked(args.authorization, auth_pin))
    final(lambda: checked(SOURCE / "SOURCE_FREEZE.json", auth["source_freeze"]))
    final(lambda: checked(SOURCE / "SOURCE_MANIFEST.json", auth["source_manifest"]))
    if study is not None and record["study"] is not None:
        record["study"]["partial_cost"] = study.fold_work(record["study"]["score_work"])
    if np is not None:
        for name, arrays in artifacts.items():
            def write_arrays(n=name, a=arrays):
                stream = io.BytesIO(); np.savez_compressed(stream, **a)
                put(n, stream.getvalue())
            final(write_arrays)
    record["outputs"] = dict(WRITES["files"])
    success = (record["first_error"] is None and not record["final_errors"]
        and record["source_before"] == record["source_after"] == sources
        and record["input_before"] == record["input_after"] == expected_inputs
        and epoch is not None and epoch.obs["snapshots"].get("after", {}).get("complete") is True
        and record["study"] is not None and tuple(record["study"]["completed"]) == study.ORDER
        and record["study"]["layout_qualification"]["passed"] is True
        and record["study"]["layout_qualification"]["first_error"] is None
        and record["study"]["module_qualification"]["passed"] is True
        and record["study"]["module_qualification"]["first_error"] is None
        and len(record["outputs"]) == 22 and q is not None
        and record["qualification_after"] == {k: q[k] for k in ("result", "manifest")}
        and not IO["cleanup_errors"] and not WRITES["cleanup_errors"])
    record.update(passed=success, elapsed_before_RESULT=time.monotonic()-start)
    if time.monotonic() >= FINAL_DEADLINE:
        record["final_errors"].append("final_deadline"); record["passed"] = False
    record["named_IO_before_RESULT"] = json.loads(json.dumps(IO))
    record["output_IO_before_RESULT"] = json.loads(json.dumps(WRITES))
    try:
        put("RESULT.json", json_bytes(record))
        put("MANIFEST.json", json_bytes(dict(WRITES["files"])))
        need(time.monotonic() < FINAL_DEADLINE, "post_output_deadline")
        print(json.dumps(dict(passed=record["passed"], completed=record["study"]["completed"] if record["study"] else [],
              files=WRITES["files"], read_calls=IO["reads"], returned_bytes=IO["returned_bytes"],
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
