"""Fixed keep/omit-at qualification and complete positive-support law; inherited bounded outer/Epoch."""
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

ROOT = Path("/home/qian-qi/.cache/ndu-single-path-generation-282018167c22-v1")
SOURCE = ROOT / "at_hia_binding_source_v2"
OUTPUT, STAGE, OUTPUT_CAP = None, None, None
IO = dict(reads=0, reserved_bytes=0, returned_bytes=0, observations=[], cleanup_errors=[])
READBACK = dict(reads=0, reserved_bytes=0, returned_bytes=0, observations=[], cleanup_errors=[])
WRITES = dict(reserved_bytes=0, returned_bytes=0, files={}, attempts=[], cleanup_errors=[])
FINAL_DEADLINE = float("inf")


def file_limit(name):
    if name == "RESULT.json": return 6 << 20
    if name == "STUDY.json": return 14 << 20
    if name == "REWARD.json": return 8 << 20
    if name == "HIA_NATIVE.json": return 1 << 20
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

def closed_prior(r):
    need(r["passed"] is True and r["first_error"] is None and r["final_errors"] == []
         and r["runtime_preflight_status"] == "complete_in_this_H"
         and all(r["current_epoch"]["snapshots"][p]["complete"] is True for p in ("before", "after"))
         and r["current_epoch"]["cleanup_errors"] == []
         and all(r[n]["cleanup_errors"] == [] for n in
                  ("named_IO_before_RESULT", "readback_IO_before_RESULT", "output_IO_before_RESULT")),
         "complete_source_epoch_and_output_result")


def admit_history(raw, plan):
    answer = {}
    for role, schema, stage in (("canonical", "hepta.canonical-single-path-law.owner-result.v1", "canonical_law"),
                                ("reward", "hepta.canonical-reward.owner-result.v1", "fold")):
        prior = plan["priors"][role]
        r = json.loads(raw[role + "_result"])
        closed_prior(r)
        need(r["schema"] == schema and r["source_revision"] == 1 and r["stage"] == stage
             and r["output"] == prior["output"]
             and r["source_freeze"] == prior["source_freeze"]
             and r["source_manifest"] == prior["source_manifest"]
             and r["source_before"] == r["source_after"] == prior["source_files"]
             and r["input_before"] == r["input_after"]
             and r["study"]["completed"] is True and r["study"]["passed"] is True
             and json.loads(raw[role + "_manifest"]) == r["outputs"] | {"RESULT.json": prior["result"]},
             "exact_original_" + role + "_result_and_inventory")
        answer[role] = dict(actual_H=prior["actual_H"], result=prior["result"],
            manifest=prior["manifest"], input_inventory=r["input_before"], outputs=r["outputs"])
    need(all(answer["canonical"]["outputs"][n] == {k: plan["inputs"][n][k] for k in ("bytes", "sha256")}
             for n in ("LAW_mean600_P0.json", "LAW_mean600_P1.json"))
         and answer["reward"]["outputs"]["REWARD_RESULT.json"]
             == {k: plan["inputs"]["REWARD_RESULT.json"][k] for k in ("bytes", "sha256")},
         "only_accepted_original_numeric_artifacts")
    return answer


def main():
    global FINAL_DEADLINE, OUTPUT, STAGE, OUTPUT_CAP
    start = time.monotonic(); FINAL_DEADLINE = start + 540
    parser = argparse.ArgumentParser(__doc__)
    parser.add_argument("--stage", choices=("at_hia_profiles",), required=True)
    parser.add_argument("--authorization", type=Path, required=True)
    parser.add_argument("--authorization-sha256", required=True)
    args = parser.parse_args()
    STAGE, OUTPUT, OUTPUT_CAP = args.stage, ROOT / "at_hia_binding_run_v2", 32 << 20
    need(Path(__file__).resolve() == SOURCE / "run_at_hia.py", "fixed_source_root")
    need(args.authorization == ROOT / "AUTH_at_hia_binding_v2.json"
         and args.authorization.stat().st_size <= 65536, "fixed_bounded_AUTH")
    auth_pin = dict(bytes=args.authorization.stat().st_size, sha256=args.authorization_sha256)
    auth = json.loads(checked(args.authorization, auth_pin, cap=65536))
    need(auth["schema"] == "hepta.at-hia-generator.authorization.v1"
         and auth["stage"] == STAGE and auth["source_root"] == str(SOURCE)
         and auth["output"] == str(OUTPUT) and auth["source_review_complete"] is True
         and auth["previous_results_review_complete"] is True
         and auth["automatic_retry"] is False and auth["work_seconds"] == 480
         and auth["final_seconds"] == 540 and auth["output_bytes"] == OUTPUT_CAP
         and auth["runtime_preflight_scope"] == "inside_this_H_not_predeclared_complete"
         and type(auth["source_publication"]) is str and len(auth["source_publication"]) == 40
         and all(c in "0123456789abcdef" for c in auth["source_publication"]),
         "actual_Root_stage_authorization")
    OUTPUT.mkdir(parents=True, exist_ok=False)
    record = dict(schema="hepta.at-hia-generator.owner-result.v1", source_revision=2,
        stage=STAGE, output=str(OUTPUT), passed=False, first_error=None, final_errors=[],
        outputs={}, source_before={}, source_after={}, input_before={}, input_after={},
        source_freeze=auth["source_freeze"], source_manifest=auth["source_manifest"],
        current_epoch=None, history_admission=None, preparation=None, study=None, reward=None, checks=None,
        hia_native=None, hia_checks=None, hia_image_mapped_before=False,
        authorization=auth, authorization_pin=auth_pin, runtime_preflight_status="not_started",
        post_numeric_serialization_scope="Successful STUDY whole-byte write/readback precedes the one-factor reward; REWARD is written before after-snapshot. Failure partials may be serialized after that snapshot, with no later numerical work.",
        preparation_scope="Only original prepare/identity_pass; original full-tree/reference cases stay not_run.",
        favorable_outcome_required_for_execution_success=False, actual_total_physical_budget=None)
    sources, input_paths, expected_inputs, input_caps = {}, {}, {}, {}
    epoch, study, rounding, report = None, None, None, None
    preparation, prepared, reward_report = None, None, None
    identity_after_attempted = False
    native, native_checks, native_close_attempted = None, None, False
    try:
        freeze_raw = checked(SOURCE / "SOURCE_FREEZE.json", auth["source_freeze"], cap=65536)
        manifest_raw = checked(SOURCE / "SOURCE_MANIFEST.json", auth["source_manifest"], cap=65536)
        freeze, manifest = json.loads(freeze_raw), json.loads(manifest_raw)
        need(freeze["schema"] == "hepta.at-hia-generator.execution-freeze.v1"
             and manifest["schema"] == "hepta.at-hia-generator.execution-manifest.v1"
             and freeze["source_root"] == str(SOURCE), "fixed_execution_freeze")
        sources = freeze["files"]
        need(1 <= len(sources) <= 64 and sum(p["bytes"] for p in sources.values()) <= 1 << 20
             and all("/" not in n and "\\" not in n for n in sources)
             and set(manifest["files"]) == set(sources), "bounded_flat_source_set")
        need(all({k: manifest["files"][n][k] for k in ("bytes", "sha256")} == p for n, p in sources.items()),
             "source_manifest_freeze_join")
        source_raw = {name: checked(SOURCE / name, p) for name, p in sources.items()}
        record["source_before"] = {name: pin(raw) for name, raw in source_raw.items()}
        plan, inputs = json.loads(source_raw["EXECUTION_PLAN.json"]), json.loads(source_raw["INPUT_PLAN.json"])
        need(plan["schema"] == "hepta.at-hia-generator.execution-plan.v1"
             and plan["source_root"] == str(SOURCE) and plan["output"] == str(OUTPUT)
             and auth["profile"] == plan["profile"]
             and sorted(sources) == plan["source_payload_names"]
             and auth["priors"] == plan["priors"]
             and pin(source_raw["INPUT_PLAN.json"]) == plan["core_input_plan"],
             "fixed_at_stage_and_closed_prior_records")
        record["profile"] = plan
        build = json.loads(source_raw["HIA_BUILD_RECEIPT.json"])
        machine = json.loads(source_raw["HIA_MACHINE_EVIDENCE.json"])
        need(pin(source_raw["HIA_BUILD_RECEIPT.json"]) == plan["hia_build"]
             and pin(source_raw["HIA_MACHINE_EVIDENCE.json"]) == plan["hia_machine"]
             and build["signatures"] == {"at_q52_control": {"params": ["u64", "u64"], "returns": ["u64"]}}
             and build["native_build"]["artifact_sha256"] == plan["elf"]["sha256"]
             and build["native_build"]["artifact_bytes"] == plan["elf"]["bytes"]
             and build["native_build"]["binary_inventory"]["dynamic_exports"] == ["at_q52_control"]
             and build["native_build"]["binary_inventory"]["unresolved_imports"] == ["abort"]
             and machine["outcome"] == "proved"
             and machine["artifact_binding"]["final_image_sha256"] == plan["elf"]["sha256"]
             and sources["libat_q52_control.so"] == plan["elf"], "same_retained_HIA_image_and_ABI")
        science_inputs = dict(inputs["weight_inputs"])
        for row in inputs["original_laws"] + [inputs["old_reward"]]:
            science_inputs[row["name"]] = {k: row[k] for k in ("path", "bytes", "sha256")}
        need(len(science_inputs) == 11 and all(plan["inputs"][n] == p for n, p in science_inputs.items()),
             "unchanged_core_scientific_input_paths_and_pins")
        need(len(plan["inputs"]) == 15
             and auth["input_paths"] == {n: r["path"] for n, r in plan["inputs"].items()},
             "fixed_eight_NPZs_three_numeric_and_four_receipt_inputs")
        input_paths = {n: Path(r["path"]) for n, r in plan["inputs"].items()}
        expected_inputs = {n: {k: r[k] for k in ("bytes", "sha256")} for n, r in plan["inputs"].items()}
        input_caps = {n: (8 << 20 if n == "REWARD_RESULT.json" else
                          6 << 20 if n.endswith("_result") else 4 << 20) for n in input_paths}
        input_raw = {n: checked(p, expected_inputs[n], cap=input_caps[n]) for n, p in input_paths.items()}
        record["input_before"] = {n: pin(raw) for n, raw in input_raw.items()}
        record["history_admission"] = admit_history(input_raw, plan)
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
        epoch = Epoch(SOURCE, OUTPUT, historical, plan["current_system"], start + 480, start + 540)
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
        for name in plan["loaded_local_modules"]:
            importlib.import_module(name)
        import path_comparison_study as preparation_module
        import at_profile_study as study
        import at_profile_reward as reward_module
        import at_hia_native as hia_native_module
        import at_hia_checks as hia_checks_module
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
        need(plan["elf"] == hia_native_module.ELF_PIN, "fixed_hia_ELF_pin")
        native_checks = hia_checks_module.new_record()
        record["hia_checks"] = native_checks
        hia_checks_module.qualify(native_checks)
        record["hia_native"] = hia_native_module.new_record()
        native = hia_native_module.AtHiaBinding(SOURCE, record=record["hia_native"],
                                                deadline=start + 480, final_deadline=start + 540)
        native.open()
        epoch.snapshot("before")
        image_path = str(SOURCE / hia_native_module.ELF_NAME)
        mapped = epoch.obs["snapshots"]["before"]["maps"]["files"].get(image_path)
        observed_image = epoch.obs["snapshots"]["before"]["files"].get(image_path)
        first_image = native.obs["reads"][0]["before"]
        need(mapped is not None and observed_image is not None
             and mapped["inode"] == first_image["st_ino"] and mapped["device"] == first_image["st_dev"]
             and observed_image["pin"] == hia_native_module.ELF_PIN,
             "held_fd_HIA_image_in_original_Epoch")
        record["hia_image_mapped_before"] = True
        previous = json.loads(input_raw["REWARD_RESULT.json"])
        original_names = ["LAW_" + policy + "_P" + str(i) + ".json"
                          for policy in ("initial_baseline", "mean600", "full_root600") for i in (0, 1)]
        need(previous["schema"] == "hepta.canonical-reward.study.v1"
             and previous["passed"] is True and previous["completed"] is True
             and previous["first_error"] is None
             and [g["name"] for g in previous["groups"]] == original_names
             and all(g["status"] == "complete" and g["error"] is None
                     and g["work"]["completed"] is True and g["work"]["first_error"] is None
                     for g in previous["groups"]), "complete_original_six_reward_groups")
        old_groups = [json.loads(input_raw["LAW_mean600_P" + str(i) + ".json"]) for i in (0, 1)]
        old_scores = [previous["groups"][2 + i]["result"] for i in (0, 1)]
        need(all(g["policy"] == score["policy"] == "mean600"
                 and g["index"] == score["index"] == i
                 and g["identity"] == score["identity"] == (1059, 205)[i]
                 for i, (g, score) in enumerate(zip(old_groups, old_scores))),
             "only_two_original_mean_context_scores")
        preparation = preparation_module.new_record()
        record["preparation"] = preparation
        prepared = preparation_module.prepare({n: input_raw[n] for n in inputs["weight_inputs"]},
                                              inputs, preparation)
        preparation_module.identity_pass(prepared, preparation, "before")
        policies, publics, _ = prepared
        report = study.new_record()
        study.run(policies, publics, old_groups, old_scores, record=report,
                  deadline=start + 480, at_native=native)
        record["checks"] = report["qualification"]
        need(report["passed"] is True and report["completed"] is True
             and report["qualification"] == plan["expected_qualification"]
             and (report["calls_started"], report["calls_returned"], report["expected_rejections"])
                  == (1107, 1102, 5)
             and report["network_returned"]["linear_mac"] == 13392288,
             "exact_27_then_1080_positive_path_gate")
        hia_checks_module.audit(native, report, native_checks)
        identity_after_attempted = True
        preparation_module.identity_pass(prepared, preparation, "after")
        put("STUDY.json", json_bytes(report))
        reward_report = reward_module.new_record()
        reward_module.evaluate(report, old_groups, old_scores,
            study_sha256=WRITES["files"]["STUDY.json"]["sha256"],
            source_freeze_sha256=auth["source_freeze"]["sha256"],
            record=reward_report, deadline=start + 480)
        need(reward_report["completed"] is True and reward_report["first_error"] is None
             and reward_report["new_exp_calls_started"] == reward_report["new_exp_calls_returned"] == 1,
             "actual_one_new_cost_factor_after_word_gate")
        put("REWARD.json", json_bytes(reward_report))
        need(torch.get_num_threads() == 2 and torch.get_num_interop_threads() == 1
             and torch.are_deterministic_algorithms_enabled() and rounding() == 0, "numeric_settings_after")
    except BaseException:
        record["first_error"] = traceback.format_exc()
    def final(call):
        try: call()
        except BaseException: record["final_errors"].append(traceback.format_exc())
    if prepared is not None and not identity_after_attempted:
        identity_after_attempted = True
        final(lambda: preparation_module.identity_pass(prepared, preparation, "after"))
    record["model_identity_after_attempted"] = identity_after_attempted
    if rounding is not None:
        final(lambda: need(rounding() == 0, "FE_TONEAREST_final"))
    if epoch is not None and epoch.obs["snapshots"].get("before", {}).get("complete"):
        final(lambda: epoch.snapshot("after"))
    else:
        record["current_epoch_after_scope"] = "no_complete_before_snapshot; cannot qualify"
    if native is not None:
        native_close_attempted = True
        final(native.close)
    record["hia_close_attempted"] = native_close_attempted
    for name, path in input_paths.items():
        final(lambda n=name, p=path: record["input_after"].__setitem__(n, pin(checked(
            p, expected_inputs[n], cap=input_caps[n]))))
    for name, value in sources.items():
        final(lambda n=name, p=value: record["source_after"].__setitem__(n, pin(checked(SOURCE / n, p))))
    final(lambda: checked(args.authorization, auth_pin, cap=65536))
    final(lambda: checked(SOURCE / "SOURCE_FREEZE.json", auth["source_freeze"], cap=65536))
    final(lambda: checked(SOURCE / "SOURCE_MANIFEST.json", auth["source_manifest"], cap=65536))
    if report is not None:
        if not any(row["name"] == "STUDY.json" for row in WRITES["attempts"]):
            final(lambda: put("STUDY.json", json_bytes(report)))
        record["checks"] = report["qualification"]
        record["study"] = {k: report[k] for k in (
            "schema", "started", "completed", "passed", "first_error", "mismatch_count", "mismatch_prefix",
            "calls_started", "calls_returned", "expected_rejections", "qualification",
            "network_reserved", "network_attempted", "network_returned", "expected",
            "exports_reserved", "exports_returned", "checks_reserved", "hash_bytes",
            "mass_rows_reserved", "mass_factors_reserved", "ticket_rows_reserved",
            "ticket_prefix_steps_reserved", "full_tree_calls", "training_updates", "reverse_calls",
            "random_draws", "new_exp_calls")}
    if reward_report is not None:
        if not any(row["name"] == "REWARD.json" for row in WRITES["attempts"]):
            final(lambda: put("REWARD.json", json_bytes(reward_report)))
        record["reward"] = {k: reward_report[k] for k in (
            "schema", "completed", "first_error", "common_factor", "leaf_rows", "positive_rows",
            "factor_products_reserved", "factor_products_returned", "new_model_calls",
            "new_log_calls", "new_exp_calls_started", "new_exp_calls_returned",
            "comparisons", "physical_controller_cost", "loading_and_residency_cost",
            "decoder_cost", "full_physical_feasibility", "optimality_claim")}
    if record["hia_native"] is not None:
        final(lambda: put("HIA_NATIVE.json", json_bytes(record["hia_native"])))
    if native_checks is not None:
        final(lambda: put("HIA_CHECKS.json", json_bytes(native_checks)))
    record["outputs"] = dict(WRITES["files"])
    stage_complete = (report is not None and report["passed"] is True
        and report["qualification"] == plan["expected_qualification"]
        and reward_report is not None and reward_report["completed"] is True
        and reward_report["first_error"] is None and prepared is not None
        and record["history_admission"] is not None
        and native is not None and native.obs["completed"] is True
        and record["hia_image_mapped_before"] and native_close_attempted
        and native_checks is not None and native_checks["qualification_complete"]
        and native_checks["audit_completed"] and native_checks["first_error"] is None
        and set(record["outputs"]) == {"STUDY.json", "REWARD.json", "HIA_NATIVE.json", "HIA_CHECKS.json"})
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
