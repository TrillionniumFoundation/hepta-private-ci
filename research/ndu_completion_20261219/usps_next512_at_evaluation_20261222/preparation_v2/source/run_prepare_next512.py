"""Fixed eight selector cases then data-only USPS rows [512,1024); inherited bounded outer."""
import argparse
import ctypes
import hashlib
import json
import importlib
import os
from pathlib import Path
import stat
import sys
import time
import traceback

ROOT = Path("/home/qian-qi/.cache/ndu-usps-next512-at-evaluation-282018167c22-v1")
SOURCE = ROOT / "preparation_source_v2"
OUTPUT, STAGE, OUTPUT_CAP = None, None, None
IO = dict(reads=0, reserved_bytes=0, returned_bytes=0, observations=[], cleanup_errors=[])
READBACK = dict(reads=0, reserved_bytes=0, returned_bytes=0, observations=[], cleanup_errors=[])
WRITES = dict(reserved_bytes=0, returned_bytes=0, files={}, attempts=[], cleanup_errors=[])
FINAL_DEADLINE = float("inf")


def file_limit(name):
    if name == "RESULT.json": return 6 << 20
    if name == "COHORT.npz": return 795526
    if name == "FINALIZATION_FAILED.json": return 1 << 20
    return 65536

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
    need(len(raw) <= limit and WRITES["reserved_bytes"] + len(raw) <= OUTPUT_CAP - (0 if emergency else 1 << 20),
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


def main():
    global FINAL_DEADLINE, OUTPUT, STAGE, OUTPUT_CAP
    start = time.monotonic(); FINAL_DEADLINE = start + 280
    parser = argparse.ArgumentParser(__doc__)
    parser.add_argument("--authorization", type=Path, required=True)
    parser.add_argument("--authorization-sha256", required=True)
    args = parser.parse_args()
    STAGE, OUTPUT, OUTPUT_CAP = "prepare_next512", ROOT / "preparation_run_v2", 8 << 20
    need(Path(__file__).resolve() == SOURCE / "run_prepare_next512.py", "fixed_source_root")
    need(args.authorization == ROOT / "AUTH_prepare_next512_v2.json"
         and args.authorization.stat().st_size <= 65536, "fixed_bounded_AUTH")
    auth_pin = dict(bytes=args.authorization.stat().st_size, sha256=args.authorization_sha256)
    auth = json.loads(checked(args.authorization, auth_pin, cap=65536))
    need(auth["schema"] == "hepta.usps-next512.prepare-authorization.v1"
         and auth["stage"] == STAGE and auth["source_root"] == str(SOURCE)
         and auth["output"] == str(OUTPUT) and auth["source_review_complete"] is True
         and auth["previous_results_review_complete"] is True
         and auth["automatic_retry"] is False and auth["work_seconds"] == 240
         and auth["final_seconds"] == 280 and auth["output_bytes"] == OUTPUT_CAP
         and auth["runtime_preflight_scope"] == "inside_this_H_not_predeclared_complete"
         and type(auth["source_publication"]) is str and len(auth["source_publication"]) == 40
         and all(c in "0123456789abcdef" for c in auth["source_publication"]),
         "actual_Root_stage_authorization")
    OUTPUT.mkdir(parents=True, exist_ok=False)
    record = dict(schema="hepta.usps-next512.prepare-owner-result.v1", source_revision=2,
        stage=STAGE, output=str(OUTPUT), passed=False, first_error=None, final_errors=[],
        outputs={}, source_before={}, source_after={}, input_before={}, input_after={},
        source_freeze=auth["source_freeze"], source_manifest=auth["source_manifest"],
        current_epoch=None, history_admission=None, checks=dict(started=False, completed=False,
        passed=False, cases=[]), conversion_work={}, selection_work=None, archive_work={},
        NPZ_work=dict(archives=[], members=0, reserved_bytes=0, returned_bytes=0),
        authorization=auth, authorization_pin=auth_pin, runtime_preflight_status="not_started",
        full_raw_previously_decoded=True, selected_raw_rows=[512, 1024], replacement_rows=0,
        model_calls=0, training_updates=0, reverse_calls=0, random_draws=0,
        real_holdout_qualified=False, private_historical_exposure_certified=False,
        writer_disjointness_certified=False,
        serialization_scope="All successful scientific outputs precede after-snapshot. Final RESULT/manifest and failure reports serialize recorded values only.")
    sources, input_paths, expected_inputs = {}, {}, {}
    epoch, rounding = None, None
    def checkpoint():
        need(time.monotonic() < start + 240, "data_preparation_work_deadline")
    try:
        freeze_raw = checked(SOURCE / "SOURCE_FREEZE.json", auth["source_freeze"], cap=65536)
        manifest_raw = checked(SOURCE / "SOURCE_MANIFEST.json", auth["source_manifest"], cap=65536)
        freeze, manifest = json.loads(freeze_raw), json.loads(manifest_raw)
        need(freeze["schema"] == "hepta.usps-next512.prepare-freeze.v1"
             and manifest["schema"] == "hepta.usps-next512.prepare-manifest.v1"
             and freeze["source_root"] == str(SOURCE), "fixed_preparation_freeze")
        sources = freeze["files"]
        need(1 <= len(sources) <= 32 and sum(p["bytes"] for p in sources.values()) <= 1 << 20
             and all("/" not in n and "\\" not in n for n in sources)
             and set(manifest["files"]) == set(sources), "bounded_flat_source_set")
        need(all({k: manifest["files"][n][k] for k in ("bytes", "sha256")} == p for n, p in sources.items()),
             "source_manifest_freeze_join")
        source_raw = {name: checked(SOURCE / name, p) for name, p in sources.items()}
        record["source_before"] = {name: pin(raw) for name, raw in source_raw.items()}
        plan = json.loads(source_raw["EXECUTION_PLAN.json"])
        need(plan["schema"] == "hepta.usps-next512.prepare-plan.v1"
             and plan["source_root"] == str(SOURCE) and plan["output"] == str(OUTPUT)
             and sorted(sources) == plan["source_payload_names"]
             and auth["input_paths"] == {n: p["path"] for n, p in plan["inputs"].items()}
             and len(plan["inputs"]) == 8, "fixed_sources_and_eight_data_inputs")
        historical_input = json.loads(source_raw["EVALUATION_INPUTS.actual.json"])
        names = dict(raw="raw_archive", known_index="exposure_index", known_result="exposure_result",
                     known_manifest="exposure_manifest", old_cohort="cohort",
                     old_cohort_receipt="cohort_receipt", old_cohort_result="cohort_result",
                     old_cohort_manifest="cohort_manifest")
        need(all(plan["inputs"][n] == historical_input[v] for n, v in names.items())
             and plan["historical_H"] == {n: historical_input[n] for n in
                                        ("acquisition_H", "exposure_H", "cohort_H")},
             "unchanged_historical_input_and_H_projection")
        record["profile"] = plan
        input_paths = {n: Path(r["path"]) for n, r in plan["inputs"].items()}
        expected_inputs = {n: {k: r[k] for k in ("bytes", "sha256")} for n, r in plan["inputs"].items()}
        input_raw = {n: checked(p, expected_inputs[n], cap=8 << 20) for n, p in input_paths.items()}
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
        from rescore_runtime import Epoch, MODULE_CAP
        class NumPyEpoch(Epoch):
            def _modules(self):
                table = dict(sys.modules)
                need(len(table) <= MODULE_CAP and "numpy" in table
                     and not any(n == "torch" or n.startswith("torch.") for n in table),
                     "bounded_numpy_only_loaded_set")
                return {n: self._module(n, m, table) for n, m in sorted(table.items())}
        # Preserve all original critical-file, maps, and per-request Reader gates.
        # Only the loaded-module profile changes: NumPy is required; Torch is forbidden.
        epoch = NumPyEpoch(SOURCE, OUTPUT, historical, plan["current_system"], start + 240, start + 280)
        record["current_epoch"] = epoch.obs
        record["runtime_preflight_status"] = "started_in_this_H"
        epoch.preflight()
        record["runtime_preflight_status"] = "complete_in_this_H"
        rounding = ctypes.CDLL(None).fegetround
        rounding.argtypes, rounding.restype = [], ctypes.c_int
        need(rounding() == 0, "FE_TONEAREST_before_import")
        import numpy as np
        import encodings.cp437
        for name in plan["loaded_local_modules"]:
            importlib.import_module(name)
        import next512_data as data_module
        import usps_train_inputs as converter
        import usps_next512 as selector
        import usps_next512_cases as cases
        need(sys.version_info[:3] == (3, 14, 4) and np.__version__ == "2.3.5"
             and Path(np.__file__).resolve() == venv / "lib/python3.14/site-packages/numpy/__init__.py"
             and all(Path(sys.modules[n].__file__).resolve() == SOURCE / (n + ".py")
                     for n in plan["loaded_local_modules"]), "fixed_NumPy_and_frozen_helpers")
        epoch.snapshot("before")
        index, old_receipt, record["history_admission"] = data_module.admit_history(input_raw, plan)
        old_cohort = data_module.decoded_cohort(input_raw["old_cohort"], "old_first512", record["NPZ_work"])
        record["checks"]["started"] = True
        case_result = cases.run_cases(observe=record["checks"]["cases"].append, checkpoint=checkpoint)
        need(case_result["passed"] is True and [r["name"] for r in case_result["cases"]] == plan["case_names"]
             and all(r["verified"] is True for r in case_result["cases"])
             and sum(r["returned"] for r in case_result["cases"]) == 2
             and sum(r["error"] is not None for r in case_result["cases"]) == 6,
             "exact_eight_data_selection_cases")
        record["checks"].update(completed=True, passed=True)
        put("CASES.json", json_bytes(case_result))
        data, rule = converter.load_train_inputs(input_raw["raw"], expected_inputs["raw"]["sha256"],
                                                 checkpoint, record["conversion_work"])
        record["selection_work"] = selector.new_work()
        cohort, receipt = selector.fixed_next_512(data, index, old_cohort, old_receipt,
            work=record["selection_work"], checkpoint=checkpoint)
        need(record["conversion_work"]["complete"] is True
             and (record["conversion_work"]["rows_parsed"], record["conversion_work"]["fraction_pixels"],
                  record["conversion_work"]["f64_target_values"]) == (7291, 1866496, 466624)
             and record["selection_work"]["complete"] is True and record["selection_work"]["conflicts"] == [],
             "complete_original_conversion_and_fixed_block")
        record["conversion_rule"] = rule
        checkpoint()
        archive = data_module.archive(cohort, record["archive_work"], data_module.close_preserving)
        need(len(archive) == 795526, "exact_fixed_four_array_archive_size")
        decoded = data_module.decoded_cohort(archive, "new_next512", record["NPZ_work"])
        need(all(decoded[n].tobytes(order="C") == cohort[n].tobytes(order="C") for n in cohort)
             and record["NPZ_work"]["members"] == 8, "independent_complete_NPY_payload_readback")
        checkpoint()
        put("COHORT.npz", archive)
        put("COHORT_RECEIPT.json", json_bytes(receipt))
        record["cohort_receipt"] = receipt
        need(rounding() == 0 and not any(n == "torch" or n.startswith("torch.") for n in sys.modules),
             "data_only_numeric_settings_after")
    except BaseException:
        record["first_error"] = traceback.format_exc()
    def final(call):
        try: call()
        except BaseException: record["final_errors"].append(traceback.format_exc())
    if rounding is not None:
        final(lambda: need(rounding() == 0, "FE_TONEAREST_final"))
    if epoch is not None and epoch.obs["snapshots"].get("before", {}).get("complete"):
        final(lambda: epoch.snapshot("after"))
    else:
        record["current_epoch_after_scope"] = "no_complete_before_snapshot; cannot qualify"
    for name, path in input_paths.items():
        final(lambda n=name, p=path: record["input_after"].__setitem__(n, pin(checked(
            p, expected_inputs[n], cap=8 << 20))))
    for name, value in sources.items():
        final(lambda n=name, p=value: record["source_after"].__setitem__(n, pin(checked(SOURCE / n, p))))
    final(lambda: checked(args.authorization, auth_pin, cap=65536))
    final(lambda: checked(SOURCE / "SOURCE_FREEZE.json", auth["source_freeze"], cap=65536))
    final(lambda: checked(SOURCE / "SOURCE_MANIFEST.json", auth["source_manifest"], cap=65536))
    if not any(r["name"] == "CASES.json" for r in WRITES["attempts"]):
        final(lambda: put("CASES.json", json_bytes(dict(
            schema="hepta.usps-next512.partial-selection-cases.v1", **record["checks"]))))
    record["outputs"] = dict(WRITES["files"])
    stage_complete = (record["checks"]["passed"] is True and record["checks"]["completed"] is True
        and record["conversion_work"].get("complete") is True
        and record["selection_work"] is not None and record["selection_work"]["complete"] is True
        and record["selection_work"]["first_error"] is None
        and record["history_admission"] is not None and record["archive_work"].get("NPZ_complete") is True
        and record["archive_work"]["cleanup_errors"] == []
        and set(record["outputs"]) == {"CASES.json", "COHORT.npz", "COHORT_RECEIPT.json"})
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
