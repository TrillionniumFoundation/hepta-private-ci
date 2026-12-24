"""Once-only retained-output closure. Never invoke the old collector or scientific entry."""
import hashlib
import importlib
import json
import os
from pathlib import Path
import stat
import sys
import time
import traceback

SOURCE = Path("/home/qian-qi/.cache/ndu-hard-mac-strict-endpoint-retained-source-282018167c22-v1/revision_02")
OUTPUT = Path("/home/qian-qi/.cache/ndu-hard-mac-strict-endpoint-retained-result-282018167c22-v2")
CONTROL = Path("/home/qian-qi/.cache/ndu-hard-mac-strict-endpoint-retained-control-282018167c22-v2/ORIGINAL_H_PUBLIC.json")
SUPPORT = {"SOURCE_FREEZE.json", "MANIFEST.json", "REQUEST_NOT_RUN.json", "GROUPS.json"}
PAYLOAD = {"check_once.py", "retained_io.py", "retained_identity.py", "retained_owner.py",
           "retained_science.py", "retained_parent.py", "BINDINGS.json", "PROTOCOL_ZH.md",
           "ORIGINAL_H_PUBLIC_TEMPLATE.json"}


def bootstrap(started):
    def need(ok, text):
        if not ok:
            raise ValueError(text)
    initial = dict(bytes=0, attempts=0, reserved=0)
    def read(path, limit):
        need(time.monotonic()-started < 30 and path.resolve(strict=True) == path,
             "bounded_bootstrap_canonical_source")
        before = path.lstat()
        need(stat.S_ISREG(before.st_mode) and before.st_nlink == 1 and before.st_size <= limit,
             "bootstrap_single_regular_source")
        need(initial["reserved"] + limit + 1 <= 4 << 20, "bootstrap_read_cap")
        initial["reserved"] += limit + 1
        initial["attempts"] += 1
        with path.open("rb") as stream:
            opened = os.fstat(stream.fileno())
            raw = stream.read(limit+1)
            final = os.fstat(stream.fileno())
        initial["bytes"] += len(raw)
        keys = ("st_dev", "st_ino", "st_mode", "st_nlink", "st_size", "st_mtime_ns", "st_ctime_ns")
        need(len(raw) == before.st_size <= limit
             and all(getattr(before, k) == getattr(opened, k) == getattr(final, k)
                     == getattr(path.lstat(), k) for k in keys), "bootstrap_stable_full_source")
        return raw
    need(__debug__ and sys.flags.optimize == 0 and sys.flags.isolated == sys.flags.no_site == 1
         and sys.flags.dont_write_bytecode == 1 and Path(__file__).resolve(strict=True) == SOURCE/"check_once.py"
         and len(sys.argv) == 3 and all(len(s) == 64 and all(c in "0123456789abcdef" for c in s)
                                      for s in sys.argv[1:]), "fixed_verifier_entry_and_arguments")
    raw = read(SOURCE/"SOURCE_FREEZE.json", 65536)
    need(hashlib.sha256(raw).hexdigest() == sys.argv[1], "actual_new_source_freeze_pin")
    frozen = json.loads(raw)
    need(frozen["schema"] == "hepta.strict-endpoint.retained-source.v1"
         and frozen["source_root"] == str(SOURCE) and set(frozen["files"]) == PAYLOAD,
         "closed_verifier_source_schema")
    need({p.name for p in SOURCE.iterdir()} == PAYLOAD | SUPPORT, "closed_verifier_source_directory")
    pins = dict(frozen["files"])
    pins["SOURCE_FREEZE.json"] = dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())
    for name, p in pins.items():
        raw = read(SOURCE/name, 262144)
        need(type(p["bytes"]) is int and len(raw) == p["bytes"]
             and hashlib.sha256(raw).hexdigest() == p["sha256"], "all_new_source_payload_bytes")
    sys.path.insert(0, str(SOURCE))
    module = importlib.import_module("retained_io")
    return module, pins, initial


def main():
    began, cpu = time.monotonic(), time.process_time_ns()
    io = None
    try:
        support, source_pins, initial = bootstrap(began)
        need, same = support.need, support.same
        io = support.IO(OUTPUT, began, cpu, initial)
        modules = {n: importlib.import_module(n) for n in
                   ("retained_identity", "retained_owner", "retained_science", "retained_parent")}
        for name, module in modules.items():
            need(Path(module.__file__).resolve(strict=True) == SOURCE/(name+".py"), "fixed_new_helper_origin")
        bindings = io.json(SOURCE/"BINDINGS.json", source_pins["BINDINGS.json"], "new/bindings")
        need(bindings["schema"] == "hepta.strict-endpoint.retained-bindings.v1"
             and bindings["run_root"] == str(modules["retained_identity"].RUN), "fixed_original_result_root")
        interpreter = bindings["verifier_interpreter"]
        need(sys.executable == interpreter["path"], "fixed_stdlib_verifier_interpreter")
        io.read(Path(interpreter["path"]), {k: interpreter[k] for k in ("bytes", "sha256")}, "new/interpreter")
        meta = CONTROL.lstat()
        need(stat.S_ISREG(meta.st_mode) and meta.st_nlink == 1 and 0 < meta.st_size <= 16384,
             "bounded_root_public_H_projection")
        control_pin = dict(bytes=meta.st_size, sha256=sys.argv[2])
        raw = io.read(CONTROL, control_pin, "original_H/public", keep=True)
        public = modules["retained_owner"].public_h(support.parse(raw), bindings)
        need(raw == support.wire(public), "canonical_complete_public_H_projection")
        RUN, FROZEN = modules["retained_identity"].RUN, modules["retained_identity"].FROZEN
        manifest = io.json(RUN/"MANIFEST.json", bindings["original_manifest"], "original/manifest")
        need(len(manifest) == 677 and "MANIFEST.json" not in manifest, "original_manifest_extent")
        original = manifest | {"MANIFEST.json": bindings["original_manifest"]}
        need(len(original) == 678 and sum(p["bytes"] for p in original.values()) == 1919665000
             and same(manifest["RESULT.json"], bindings["original_outer_result"])
             and same(manifest["science/RESULT.json"], bindings["original_science_result"]),
             "entire_original_retained_inventory_bound")
        outer = io.json(RUN/"RESULT.json", bindings["original_outer_result"], "original/outer")
        freeze = io.json(FROZEN/"SOURCE_FREEZE.json", bindings["source_freeze"], "original/source_freeze")
        io.make()
        io.save("READ_PLAN.json", dict(schema="hepta.strict-endpoint.retained-read-plan.v1",
                original_files=678, original_bytes=1919665000, full_file_passes=2,
                source_files=118, parent_source_files=48, original_model_inputs=10,
                selected_runtime_files=14, stdlib_and_RNG_files=703,
                original_H_job_id=public["job_id"], original_H_exit_code=1,
                limits=support.LIMITS, science_or_array_or_LP_rerun=False))
        io.save("ORIGINAL_H_PUBLIC.json", public)
        io.tree(RUN, original, "original/before")
        before = modules["retained_identity"].verify(io, bindings, outer, "before")
        owner = modules["retained_owner"].owner(io, outer, manifest, bindings)
        science, driver, trials = modules["retained_science"].check(io, manifest, outer, freeze)
        parent = modules["retained_parent"].check(io, manifest, outer, science, driver, freeze)
        need(len(outer["science"]["files"])+10 == 676
             and sum(p["bytes"] for p in original.values()) <= freeze["limits"]["science"]["output_limit_bytes"],
             "stale_numeric_count_diagnosis_and_current_saved_size")
        after = modules["retained_identity"].verify(io, bindings, outer, "after")
        need(same({k: v for k, v in before.items() if k != "phase"},
                  {k: v for k, v in after.items() if k != "phase"}), "source_input_runtime_before_after")
        io.tree(RUN, original, "original/after")
        io.read(CONTROL, control_pin, "original_H/public_after")
        for name, p in source_pins.items():
            io.read(SOURCE/name, p, "new/source_after")
        io.read(Path(interpreter["path"]), {k: interpreter[k] for k in ("bytes", "sha256")}, "new/interpreter_after")
        need("torch" not in sys.modules and "numpy" not in sys.modules
             and not any(n.startswith(("backtrack", "margin_certificate", "strict_slots", "bounded_npz"))
                         for n in sys.modules), "no_original_scientific_import")
        io.save("SOURCE_INPUT_RUNTIME_BEFORE.json", before)
        io.save("SOURCE_INPUT_RUNTIME_AFTER.json", after)
        io.save("OWNER_EVIDENCE.json", owner)
        io.save("ORIGINAL_CHECKS.json", parent)
        io.save("TRIALS_RETAINED.json", dict(trials=trials, all_slots=science["search"],
                first_accepted_k={"7103": 4, "8207": 5, "9301": 4},
                mean_gates_are_not_pointwise_guarantees=True, all_original_negative_rows_retained=True,
                raw_negative_rows_location="Unchanged complete original 678-file tree.",
                production_adopted=False, real_holdout_qualified=False))
        io.save("WHOLE_BYTE_READS.json", dict(records=io.read_records,
                bootstrap=initial, scope="All primary full-byte reads before this report; final report readback follows."))
        result = dict(schema="hepta.strict-endpoint.retained-result.v1", retained_checks_complete=True,
            original_H_exit_code=1, original_H_job_id=public["job_id"],
            original_outer_snapshot_passed=True, original_child_exit_code=0,
            original_final_count_gate_passed=False, original_numeric_expected_count=676,
            complete_explicit_output_set=678, original_manifest=bindings["original_manifest"],
            complete_original_bytes=1919665000, original_final_size_and_deadline_gate_executed=False,
            original_final_return_time_proved=False, current_saved_size_within_original_4GiB_limit=True,
            adopted_original_scientific_scope="Retained 512-input training domain only; no holdout or deployment.",
            original_selected_k={"7103": 4, "8207": 5, "9301": 4}, original_completed_trials=16,
            original_not_run_after_first_accept=8, original_all_24_slots_preserved=True,
            original_parent_before_final_artifacts_wall_ns=outer["before_final_artifacts_wall_ns"],
            original_parent_before_final_artifacts_cpu_ns=outer["before_final_artifacts_cpu_ns"],
            original_child_before_final_artifacts_wall_ns=driver["before_final_artifacts_wall_ns"],
            original_child_before_final_artifacts_cpu_ns=driver["before_final_artifacts_cpu_ns"],
            original_science_before_result_wall_ns=science["elapsed_before_result_ns"],
            original_science_before_result_cpu_ns=science["cpu_before_result_ns"],
            original_actual_registered_work=parent["original_actual_registered_work"],
            new_model_calls=0, new_LP_solves=0, new_reverse_calls=0, new_gradient_calls=0,
            new_exp_log_calls=0, new_probability_laws=0, NPZ_decodes=0,
            current_five_gate_scalar_rows=16, upstream_reverse_API_calls=4608,
            own_cost_snapshot=io.report(),
            own_cost_scope="Snapshot before RESULT/MANIFEST writes and final output hash pass; final stdout/H follow.",
            adoption_requires_new_actual_H_zero_complete_durable_confirmed_and_both_EOF=True,
            original_failed_H_and_all_original_files_unchanged=True)
        io.save("RESULT.json", result)
        io.save("MANIFEST.json", dict(files=dict(io.outputs), excludes_itself=True))
        need(len(io.outputs) == 10, "ten_complete_new_reports")
        io.tree(OUTPUT, dict(io.outputs), "new/final_output_readback")
        io.check()
        tail = support.wire(dict(retained_checks_complete=True, original_H_exit_code=1,
                original_files=678, original_bytes=1919665000, new_report_files=len(io.outputs),
                result=io.outputs["RESULT.json"], manifest=io.outputs["MANIFEST.json"],
                own_final_cost=io.report()))
        need(len(tail) <= 4096, "bounded_final_stdout")
        need(sys.stdout.buffer.write(tail) == len(tail), "complete_final_stdout_write")
        sys.stdout.buffer.flush()
        io.check()
        return 0
    except BaseException as error:
        first = dict(type=type(error).__name__, message=str(error), traceback=traceback.format_exc())
        if io is not None and io.owned:
            try:
                io.save("FAILURE.json", dict(first_error=first, cost=io.report(),
                        original_H_exit_code=1, retained_adoption_incomplete=True), failure=True)
            except BaseException as cleanup:
                first["failure_record_error"] = dict(type=type(cleanup).__name__, message=str(cleanup))
        print(json.dumps(dict(retained_checks_complete=False, first_error=first,
                              original_H_exit_code=1), sort_keys=True), flush=True)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
