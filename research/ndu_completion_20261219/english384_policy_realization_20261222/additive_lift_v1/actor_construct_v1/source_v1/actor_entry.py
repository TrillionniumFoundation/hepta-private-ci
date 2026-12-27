#!/usr/bin/env python3
"""One bounded joint96 parameter construction; Root dispatches this fixed entry."""
import sys
import time
START = time.monotonic()
import hashlib
import importlib
import json
import math
import os
from pathlib import Path
import resource
import stat
import struct
import warnings
import zlib
from fractions import Fraction

ROOT = Path("/home/qian-qi/.cache/ndu-actor-additive-joint96-282018-v1")
SOURCE = ROOT / "source_v1"
BOOT = {"source_reads": {}, "bytes_read": 0, "source_imports_after_pin_check": False}


def require(value, rule):
    if not value:
        raise ValueError(rule)


def bootstrap_read(path, cap):
    require(time.monotonic() - START < 60 and path.resolve(strict=True) == path,
            "bounded canonical bootstrap path")
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    try:
        before = os.fstat(fd)
        require(stat.S_ISREG(before.st_mode) and before.st_size <= cap, "bootstrap file bound")
        raw = b""
        while True:
            part = os.read(fd, min(65536, cap - len(raw) + 1))
            raw += part
            require(len(raw) <= cap, "bootstrap complete read bound")
            if not part:
                break
        after, named = os.fstat(fd), os.stat(path, follow_symlinks=False)
        fields = ("st_dev", "st_ino", "st_mode", "st_nlink", "st_size", "st_mtime_ns", "st_ctime_ns")
        require(all(getattr(before, f) == getattr(after, f) == getattr(named, f) for f in fields),
                "stable bootstrap fd and name")
        BOOT["bytes_read"] += len(raw)
        require(BOOT["bytes_read"] <= 2 << 20, "bootstrap aggregate bound")
        return raw
    finally:
        os.close(fd)


def launch():
    require(sys.flags.isolated == sys.flags.no_site == sys.flags.dont_write_bytecode == 1,
            "isolated no-site no-bytecode entry")
    require(len(sys.argv) == 2 and Path(__file__).resolve() == SOURCE / "actor_entry.py",
            "one source-freeze argument and exact entry path")
    freeze_raw = bootstrap_read(SOURCE / "SOURCE_FREEZE.json", 65536)
    require(hashlib.sha256(freeze_raw).hexdigest() == sys.argv[1], "Root-fixed whole freeze SHA")
    freeze = json.loads(freeze_raw)
    require(freeze["schema"] == "hepta.joint96.additive-source-freeze.v1"
            and freeze["root"] == str(ROOT), "new fixed namespace")
    for name, expected in sorted(freeze["files"].items()):
        require(Path(name).name == name and name not in ("", ".", ".."), "flat source")
        raw = bootstrap_read(SOURCE / name, 1 << 20)
        actual = {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}
        require(actual == expected, "bootstrap whole source pin " + name)
        BOOT["source_reads"][name] = actual
    require({p.name for p in SOURCE.iterdir()} == set(freeze["files"]) | {"SOURCE_FREEZE.json"},
            "exact source namespace")
    sys.path.insert(0, str(SOURCE))
    from actor_io import Budget, decode, need, pin, pinned_files, raw_json
    import task_cpu600_runtime as runtime
    import actor_inputs as inputs
    import actor_potentials as potentials
    import actor_gram as gram
    import actor_scale as scale
    import actor_reader as reader
    import english_pair_reference as parent_reference
    import english_pair_fit as parent_fit
    import english384_head_export as parent_export
    require(parent_reference.critic_projections is parent_fit.critic_projections
            and parent_reference.critic_scores is parent_fit.critic_scores
            and parent_reference.export_head is parent_export.export_head,
            "original reference/export/Reader bindings")
    BOOT["source_imports_after_pin_check"] = True
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    resource.setrlimit(resource.RLIMIT_FSIZE, (16 << 20, 16 << 20))
    budget = Budget(START)
    state = {"schema": "hepta.joint96.additive-construction.v1", "complete": False,
             "all_240_targets_realized": False, "first_error": None, "late_errors": [],
             "phases": {}, "potential": {}, "grams": {}, "scale": {}, "exports": {},
             "readout": {}, "new_action_potential_fit_attempts": 0,
             "old_200step_critic_fits": 0, "task_fits": 0, "preference_fits": 0,
             "encoder_forwards": 0, "teacher_calls": 0, "DP_calls": 0,
             "flow_calls": 0, "actor_rollouts": 0, "automatic_adoption": False,
             "NDU_value_calibration_claimed": False}
    source_before, source_after, old_before, old_after = {}, {}, {}, {}
    runtime_before, runtime_after = {}, {}
    freeze_before = None
    code, created, input_spec = 1, False, None
    try:
        need(ROOT.resolve(strict=True) == ROOT and SOURCE.resolve(strict=True) == SOURCE,
             "canonical prepared roots")
        free = os.statvfs(ROOT)
        need(free.f_bavail * free.f_frsize >= 96 << 20, "declared output headroom, not reservation")
        source_before = pinned_files(budget, SOURCE, freeze)
        _, freeze_before = budget.read(SOURCE / "SOURCE_FREEZE.json", 65536)
        need(freeze_before["pin"] == pin(freeze_raw), "same freeze after imports")
        budget.make_root(ROOT / "run_v1")
        created = True
        # These two small JSONs were fully pinned twice above; re-read under budget.
        input_raw, ir = budget.read(SOURCE / "INPUTS.json", 65536)
        geometry_raw, gr = budget.read(SOURCE / "GEOMETRY.json", 1 << 20)
        need(ir == source_before["INPUTS.json"] and gr == source_before["GEOMETRY.json"],
             "same exact source data before decode")
        input_spec, geometry = decode(input_raw), decode(geometry_raw)
        need(input_spec["schema"] == "hepta.joint96.additive-inputs.v1", "fixed input contract")
        runtime.snapshot(budget, SOURCE, SOURCE / "actor_entry.py", runtime_before)
        runtime_pin = budget.save("RUNTIME_BEFORE.json", runtime_before)
        state["phases"]["inputs"] = "running"
        physical = {}
        for name, spec in input_spec["physical"].items():
            raw, observation = budget.read(Path(spec["path"]), spec["pin"]["bytes"])
            need(observation["pin"] == spec["pin"], "original whole physical pin " + name)
            physical[name], old_before[name] = raw, observation
        original, transport = inputs.load_originals(
            physical["science.frames"], input_spec, budget.tick, budget.work)
        rows, matrices, identity, admission = inputs.admit(original, geometry, budget.tick)
        state["input_admission"] = {**admission, "transport": transport}
        budget.save("INPUT_ADMISSION.json", state["input_admission"])
        state["phases"]["inputs"] = "complete"
        state["phases"]["potential"] = "running"
        state["new_action_potential_fit_attempts"] = 1
        tables = potentials.construct(rows, budget.tick, budget.journal, state["potential"])
        budget.close_journal()
        budget.save("POTENTIAL_RESULT.json", state["potential"])
        need(state["potential"]["converged"], "bounded perceptron did not realize margin-one table")
        state["phases"]["potential"] = "complete"
        state["phases"]["gram"] = "running"
        raw_columns = gram.solve(matrices, tables, budget.tick, state["grams"])
        for name, record in state["grams"].items():
            budget.save("GRAM_" + name + ".json", record)
        state["phases"]["gram"] = "complete"
        state["phases"]["scale"] = "running"
        columns, model = scale.select_scale(raw_columns, rows, budget.tick, state["scale"])
        budget.save("SCALING_RESULT.json", state["scale"])
        state["phases"]["scale"] = "complete"
        construction = {"schema": "hepta.joint96.additive-master-construction.v1",
                        "method": "margin-perceptron_then_F64_Gram_proposal_exact_residual",
                        "new_fit": True, "potential": budget.created["POTENTIAL_RESULT.json"]["pin"],
                        "grams": {n: budget.created["GRAM_" + n + ".json"]["pin"]
                                  for n in state["grams"]},
                        "scale": budget.created["SCALING_RESULT.json"]["pin"],
                        "master_columns_f64_le": state["scale"]["master_columns_f64_le"],
                        "score_semantics": "ranking_logits_not_calibrated_NDU_values",
                        "actual_native_reader_result": None}
        construction_pin = budget.save("CONSTRUCTION_RESULT.json", construction)
        provenance = {"dataset_manifest_sha256": freeze["files"]["INPUTS.json"]["sha256"],
                      "training_source_sha256": pin(freeze_raw)["sha256"],
                      "training_result_sha256": construction_pin["sha256"],
                      "objective_sha256": freeze["files"]["OBJECTIVE.json"]["sha256"],
                      "normalization_sha256": freeze["files"]["NORMALIZATION.json"]["sha256"],
                      "numeric_epoch_sha256": runtime_pin["sha256"]}
        state["phases"]["typed_export"] = "coupled_pending"
        model = reader.exports(columns, model, identity, provenance, budget.save,
                               budget.tick, state["exports"])
        state["phases"]["typed_export"] = "eight_triplets_complete"
        state["phases"]["reader"] = "running"
        matched = reader.read_all(model, rows, state["scale"], budget.tick, state["readout"])
        budget.save("READOUT_240.json", state["readout"])
        state["phases"]["reader"] = "complete"
        state["all_240_targets_realized"] = matched
        need(matched, "original Reader selected-slot mismatch; preserve negative result")
        state["complete"] = True
        code = 0
    except BaseException as exc:
        state["first_error"] = {"type": type(exc).__name__, "message": str(exc)[:2000]}
    finally:
        budget.final = True
        try:
            budget.close_journal()
        except BaseException as exc:
            state["late_errors"].append({"phase": "journal_close", "message": str(exc)[:2000]})
            code = 1
        try:
            source_after = pinned_files(budget, SOURCE, freeze)
            _, freeze_after = budget.read(SOURCE / "SOURCE_FREEZE.json", 65536)
            need(source_after == source_before and freeze_after == freeze_before,
                 "all immutable sources/data and freeze unchanged")
            if input_spec is not None:
                for name, spec in input_spec["physical"].items():
                    _, row = budget.read(Path(spec["path"]), spec["pin"]["bytes"], keep=False)
                    old_after[name] = row
                need(old_after == old_before, "old complete physical inputs unchanged")
            if runtime_before.get("complete"):
                runtime.snapshot(budget, SOURCE, SOURCE / "actor_entry.py", runtime_after)
                runtime.same(runtime_before, runtime_after)
        except BaseException as exc:
            state["late_errors"].append({"phase": "identity_close", "message": str(exc)[:2000]})
            code = 1
        state["complete"] = state["complete"] and code == 0 and not state["late_errors"]
        if created:
            try:
                for name, value in (("POTENTIAL_RESULT.json", state["potential"]),
                                    ("SCALING_RESULT.json", state["scale"]),
                                    ("READOUT_240.json", state["readout"])):
                    if value and name not in budget.created:
                        budget.save(name, value)
                for name, value in state["grams"].items():
                    if "GRAM_" + name + ".json" not in budget.created:
                        budget.save("GRAM_" + name + ".json", value)
                budget.save("SOURCE_OBSERVATIONS.json", {"before": source_before, "after": source_after,
                            "original_before": old_before, "original_after": old_after,
                            "freeze_before": freeze_before, "bootstrap": BOOT})
                budget.save("RUNTIME_OBSERVATIONS.json", {"before": runtime_before, "after": runtime_after})
                budget.save("SCIENCE_STATE.json", state)
                if state["complete"]:
                    expected = {"RUNTIME_BEFORE.json", "INPUT_ADMISSION.json", "UPDATE_INTENTS.jsonl",
                                "POTENTIAL_RESULT.json", "SCALING_RESULT.json", "CONSTRUCTION_RESULT.json",
                                "CRITIC_Q24.json", "READOUT_240.json", "SOURCE_OBSERVATIONS.json",
                                "RUNTIME_OBSERVATIONS.json", "SCIENCE_STATE.json"}
                    expected |= {"GRAM_" + n + ".json" for n in ("left", "right", "control")}
                    expected |= {"CRITIC_" + a + "_" + s + "_" + kind + ".json"
                                 for a in reader.ACTION_NAMES for s in reader.SIDE_NAMES
                                 for kind in ("MASTER", "HEAD", "EXPORT")}
                    need(set(budget.created) == expected and len(expected) == 38
                         and all(item["complete"] for item in budget.created.values()),
                         "complete 38-member prefix before RESULT and MF")
                need(budget.work.get("opens", 0) == budget.work.get("closes", 0), "closed descriptors")
                result = {"schema": state["schema"], "complete": state["complete"],
                          "all_240_targets_realized": state["all_240_targets_realized"],
                          "first_error": state["first_error"], "late_errors": state["late_errors"],
                          "phases": state["phases"], "exports": state["exports"],
                          "work_before_result": dict(budget.work), "journal": budget.journal_state,
                          "source_freeze": pin(freeze_raw), "elapsed_seconds": time.monotonic()-START,
                          "physical_limits_do_not_prove_feasibility": True,
                          "same_slots_only_operational_path_cost_assessment_equivalence": True,
                          "raw_score_trace_and_NDU_value_calibration_not_inherited": True,
                          "old_P_estimator_steps": 0, "automatic_adoption": False,
                          "final_H_terminal_still_required": True}
                budget.save("RESULT.json", result)
                members = {name: item["pin"] for name, item in budget.created.items() if item["complete"]}
                budget.save("OUTPUT_MANIFEST.json", {"schema": "hepta.joint96.additive-manifest.v1",
                            "complete_before_final_H": state["complete"], "members": members,
                            "manifest_excludes_itself": True, "actual_H": None})
                need(budget.work.get("opens", 0) == budget.work.get("closes", 0), "final descriptors closed")
                budget.tick()
            except BaseException as exc:
                code = 1
                state["complete"] = False
                state["late_errors"].append({"phase": "final_output", "message": str(exc)[:2000]})
        print(raw_json({"schema": state["schema"], "complete": state["complete"] and code == 0,
                        "all_240_targets_realized": state["all_240_targets_realized"],
                        "first_error": state["first_error"], "late_errors": state["late_errors"],
                        "new_potential_fit_attempts": state["new_action_potential_fit_attempts"],
                        "updates": state["potential"].get("updates"),
                        "typed_exports": state["exports"].get("returns", 0),
                        "Reader_rows": len(state["readout"].get("rows", [])),
                        "files_complete": sum(v["complete"] for v in budget.created.values()),
                        "manifest_pin": budget.created.get("OUTPUT_MANIFEST.json", {}).get("pin"),
                        "elapsed_seconds": time.monotonic()-START}).decode("ascii"), flush=True)
    return code


if __name__ == "__main__":
    try:
        status = launch()
    except BaseException as error:
        print(json.dumps({"complete": False, "bootstrap": BOOT,
                          "first_error": {"type": type(error).__name__, "message": str(error)[:2000]}}),
              flush=True)
        status = 1
    raise SystemExit(status)
