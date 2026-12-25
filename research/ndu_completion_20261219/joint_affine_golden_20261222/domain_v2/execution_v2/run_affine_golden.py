"""Generate dt075 fit11 goldens and preserve dt100 domain rejection under Epoch."""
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

ROOT = Path("/home/qian-qi/.cache/ndu-joint-affine-golden-282018167c22-v1")
SOURCE = ROOT / "execution_source_v2"
MODEL = ROOT / "inputs/fit_11/model_affine_markov/model.json"
MODEL_PIN = dict(bytes=413193, sha256="18945a192089b98a85570fe0e1337458d73ebc1754684bc3e9b1ea09fd7c245d")
OUTPUT, STAGE, OUTPUT_CAP = None, None, None
IO = dict(reads=0, reserved_bytes=0, returned_bytes=0, observations=[], cleanup_errors=[])
READBACK = dict(reads=0, reserved_bytes=0, returned_bytes=0, observations=[], cleanup_errors=[])
WRITES = dict(reserved_bytes=0, returned_bytes=0, files={}, attempts=[], cleanup_errors=[])
FINAL_DEADLINE = float("inf")


def file_limit(name):
    return (6 << 20) if name == "RESULT.json" else (1 << 17) if name == "states_affine.json" else 413193 if name == "affine_markov.json" else (1 << 16)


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
             and len(raw) == expected["bytes"]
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
    need(name in ("affine_markov.json", "states_affine.json", "RESULT.json", "MANIFEST.json", "FINALIZATION_FAILED.json")
         and len(WRITES["attempts"]) < 16, "bounded_output_name")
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

def main():
    global FINAL_DEADLINE, OUTPUT, STAGE, OUTPUT_CAP
    start = time.monotonic(); FINAL_DEADLINE = start + 55
    parser = argparse.ArgumentParser(__doc__)
    parser.add_argument("--authorization", type=Path, required=True)
    parser.add_argument("--authorization-sha256", required=True)
    args = parser.parse_args()
    STAGE, OUTPUT, OUTPUT_CAP = "fit11_affine_golden_domain_v2", ROOT / "producer_run_v2", 8 << 20
    need(Path(__file__).resolve() == SOURCE / "run_affine_golden.py", "fixed_source_root")
    need(args.authorization == ROOT / "AUTH_affine_golden_v2.json"
         and args.authorization.stat().st_size <= 65536, "fixed_bounded_AUTH")
    auth_pin = dict(bytes=args.authorization.stat().st_size, sha256=args.authorization_sha256)
    auth = json.loads(checked(args.authorization, auth_pin))
    need(auth["schema"] == "hepta.joint-affine-golden.authorization.v2"
         and auth["stage"] == STAGE and auth["source_root"] == str(SOURCE)
         and auth["output"] == str(OUTPUT) and auth["source_review_complete"] is True
         and auth["automatic_retry"] is False and auth["work_seconds"] == 45
         and auth["final_seconds"] == 55 and auth["output_bytes"] == OUTPUT_CAP
         and auth["runtime_preflight"] == "must_complete_in_this_H_before_predictions"
         and type(auth["source_publication"]) is str and len(auth["source_publication"]) == 40
         and all(c in "0123456789abcdef" for c in auth["source_publication"]),
         "actual_Root_stage_authorization")
    OUTPUT.mkdir(mode=0o700, parents=False, exist_ok=False)
    record = dict(schema="hepta.joint-affine-golden.owner-result.v1", source_revision=2,
        stage=STAGE, output=str(OUTPUT), passed=False, first_error=None, final_errors=[],
        outputs={}, source_before={}, source_after={}, model_before=None, model_after=None,
        source_freeze=auth["source_freeze"], source_manifest=auth["source_manifest"],
        current_epoch=None, producer_progress={}, golden=None, authorization=auth, authorization_pin=auth_pin,
        runtime_preflight_status="not_started",
        scope="Unchanged fit11 bytes:14 original NumPy predictions on rebuilt dt075 fixture; original dt100 rejected by table-key admission before predict. No training, Torch forward, export/CTMC exp, decoder/packet/cohort reads or Rust execution.")
    sources, epoch, rounding, golden = {}, None, None, None
    try:
        freeze_raw = checked(SOURCE / "SOURCE_FREEZE.json", auth["source_freeze"])
        manifest_raw = checked(SOURCE / "SOURCE_MANIFEST.json", auth["source_manifest"])
        freeze, manifest = json.loads(freeze_raw), json.loads(manifest_raw)
        need(freeze["schema"] == "hepta.joint-affine-golden.execution-freeze.v2"
             and freeze["source_root"] == str(SOURCE), "fixed_execution_freeze")
        sources = freeze["files"]
        need(len(sources) == 15 and all(type(n) is str and not Path(n).is_absolute()
             and str(Path(n)) == n and ".." not in Path(n).parts and "\\" not in n for n in sources),
             "fixed_15_safe_source_paths")
        need(set(manifest["files"]) == set(sources) | {"SOURCE_FREEZE.json"}
             and {k: manifest["files"]["SOURCE_FREEZE.json"][k] for k in ("bytes", "sha256")} == pin(freeze_raw)
             and all({k: manifest["files"][n][k] for k in ("bytes", "sha256")} == p for n, p in sources.items()),
             "source_manifest_freeze_join")
        source_raw = {name: checked(SOURCE / name, p) for name, p in sources.items()}
        record["source_before"] = {name: pin(raw) for name, raw in source_raw.items()}
        plan = json.loads(source_raw["EXECUTION_PLAN.json"])
        need(plan["schema"] == "hepta.joint-affine-golden.execution-plan.v2"
             and plan["source_root"] == str(SOURCE) and plan["output"] == str(OUTPUT)
             and auth["profile"] == plan["profile"] and plan["model"]["path"] == str(MODEL)
             and plan["model"]["pin"] == MODEL_PIN
             and plan["expected_work"]["prediction_returns"] == 14
             and plan["expected_work"]["positive_domain_returns"] == 1
             and plan["expected_work"]["negative_domain_rejections"] == 1
             and plan["expected_work"]["negative_predict_calls"] == 0,
             "fixed_affine_source_and_model_plan")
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
        from tools.hcsn.digital_joint_20261102 import joint_affine_golden as affine
        from tools.hcsn.digital_joint_20261102 import joint_inference_package as package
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
        epoch.snapshot("before")
        need(all(str(Path(n).relative_to(SOURCE)) in sources
                 for n in epoch.obs["snapshots"]["before"]["files"] if Path(n).is_relative_to(SOURCE)),
             "all_loaded_local_files_in_fixed_source_map")
        model_raw = checked(MODEL, MODEL_PIN, cap=MODEL_PIN["bytes"])
        record["model_before"] = dict(pin=pin(model_raw), metadata=IO["observations"][-1]["after"])
        def checkpoint():
            need(time.monotonic() < start + 45, "affine_prediction_work_deadline")
        checkpoint()
        golden = affine.produce(model_raw, record["producer_progress"], checkpoint)
        golden_raw = json_bytes(golden)
        package.exact(golden, affine.parse(golden_raw))
        put("affine_markov.json", model_raw)
        put("states_affine.json", golden_raw)
        record["golden"] = dict(pin=pin(golden_raw), predictions=14, numeric_fields=700,
                               fixture_profile=golden["fixture_profile"],
                               negative_domain=golden["negative_domain"],
                               serialization="original exact() verified every retained F64 bit/type")
        need(torch.get_num_threads() == 1 and torch.get_num_interop_threads() == 1
             and torch.are_deterministic_algorithms_enabled() and rounding() == 0, "numeric_settings_after")
    except BaseException:
        failure = traceback.format_exc()
        record["stage_exception"] = failure
        record["first_error"] = failure
    def final(call):
        try: call()
        except BaseException: record["final_errors"].append(traceback.format_exc())
    if epoch is not None and epoch.obs["snapshots"].get("before", {}).get("complete"):
        final(lambda: epoch.snapshot("after"))
    else:
        record["current_epoch_after_scope"] = "no_complete_before_snapshot; cannot qualify"
    def final_model():
        raw = checked(MODEL, MODEL_PIN, cap=MODEL_PIN["bytes"])
        record["model_after"] = dict(pin=pin(raw), metadata=IO["observations"][-1]["after"])
        need(record["model_before"] == record["model_after"], "same_model_before_after")
    if record["model_before"] is not None:
        final(final_model)
    for name, value in sources.items():
        final(lambda n=name, p=value: record["source_after"].__setitem__(n, pin(checked(SOURCE / n, p))))
    final(lambda: checked(args.authorization, auth_pin))
    final(lambda: checked(SOURCE / "SOURCE_FREEZE.json", auth["source_freeze"]))
    final(lambda: checked(SOURCE / "SOURCE_MANIFEST.json", auth["source_manifest"]))
    record["outputs"] = dict(WRITES["files"])
    success = (record["first_error"] is None and not record["final_errors"]
        and record["source_before"] == record["source_after"] == sources
        and epoch is not None and epoch.obs["snapshots"].get("after", {}).get("complete") is True
        and record["golden"] is not None and record["model_before"] == record["model_after"]
        and record["model_before"] is not None
        and record["producer_progress"]["prediction_returns"] == 14
        and record["producer_progress"]["fixture_calls"] == 2
        and record["producer_progress"]["positive_domain_returns"] == 1
        and record["producer_progress"]["negative_domain_rejections"] == 1
        and record["producer_progress"]["negative_predict_calls"] == 0
        and record["producer_progress"]["domain_membership_checks"] == 12
        and set(WRITES["files"]) == {"affine_markov.json", "states_affine.json"}
        and not IO["cleanup_errors"] and not READBACK["cleanup_errors"] and not WRITES["cleanup_errors"])
    record.update(passed=success, elapsed_before_RESULT=time.monotonic()-start)
    if time.monotonic() >= FINAL_DEADLINE:
        record["final_errors"].append("final_deadline"); record["passed"] = False
    record["named_IO_before_RESULT"] = json.loads(json.dumps(IO))
    record["readback_IO_before_RESULT"] = json.loads(json.dumps(READBACK))
    record["output_IO_before_RESULT"] = json.loads(json.dumps(WRITES))
    record["IO_scope"] = "All named source/model and output reads are recorded; inherited Epoch separately accounts for runtime/module/maps reads. Original numerical predictor performs no file I/O; no decoder is initialized."
    try:
        put("RESULT.json", json_bytes(record))
        put("MANIFEST.json", json_bytes(WRITES["files"]))
        fd = os.open(OUTPUT, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | os.O_CLOEXEC)
        try: os.fsync(fd)
        finally: os.close(fd)
        need(time.monotonic() < FINAL_DEADLINE, "post_output_deadline")
        print(json.dumps(dict(passed=record["passed"], stage=STAGE, files=WRITES["files"],
              predictions=record["producer_progress"].get("prediction_returns", 0), read_calls=IO["reads"],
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
