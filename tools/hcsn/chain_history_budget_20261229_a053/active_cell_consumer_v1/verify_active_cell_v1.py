"""Independent standard-library verification of the one approved Active Cell run."""
from pathlib import Path
import json
import os
import sys

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
import verification_codec_v1 as codec
from verification_codec_v1 import need, pin, read
from verification_models_v1 import PHASE1, PHASE2, UPSTREAM, evaluator, models, real_solvers, real_steps
from verification_lifecycle_v1 import CASES1, CASES2, base_database, counts, lifecycle

OUT = ROOT/"actual-v1/verify"
WRAPPER_FILES = {"PLAN.original.json", "DISPATCH_INTENT.json", "STARTED.json", "stdout.log", "stderr.log"}
TRACE_FILES = {"STEM_TRACE.jsonl", "STEM_TRACE.json", "SOLVER_TRACE.jsonl", "SOLVER_TRACE.json", "TRACE_COUNTS.json"}
COMMON_FILES = TRACE_FILES | {"FINAL_DATABASE_SNAPSHOT.json", "CHECKS.json", "RESULTS.json"} | WRAPPER_FILES


def terminals(plan, plan_raw):
    expected_inputs = {x["path"]: x["pin"] for x in plan["inputs"]}
    need(len(expected_inputs) == len(plan["inputs"]), "unique original input list")
    expected_inputs["RUN_PLAN_V1.json"] = pin(plan_raw)
    for path, expected in expected_inputs.items():
        need(pin((ROOT/path).read_bytes()) == expected, "current fixed source/input identity")
    output_sets = {
        PHASE1: COMMON_FILES | {"CASE_"+n+".json" for n in CASES1} | {
            "AFTER_ACTIVATION.sqlite", "OLD_PREFIX_RECEIPT.json", "MODEL1.npz", "ACTIVE_LEASE.json",
            "EVALUATION_OBSERVATIONS.json", "EVALUATOR_CALL_0.json", "EVALUATOR_CALL_1.json"},
        PHASE2: COMMON_FILES | {"CASE_"+n+".json" for n in CASES2} | {
            "CONSUMPTION.sqlite", "RESTORED_ACTIVE_LEASE.json", "FORGED_LEASE_CONTROL.json",
            "NEW_LEASE_NEXT_RECEIPT.json", "OLD_LEASE_NEXT_RECEIPT.json"},
    }
    result = {}
    starts = []
    for phase in (PHASE1, PHASE2):
        d = ROOT/"actual-v1"/phase
        raw = (d/"TERMINAL.json").read_bytes()
        t = json.loads(raw)
        need(t["schema"] == "a053.active-cell.bounded-actual.v1" and t["phase"] == phase
             and t["execution_complete"] is True and t["exit_code"] == 0
             and t["direct_child_started"] is True and t["direct_child_reaped"] is True
             and t["group_empty"] is True and t["timed_out"] is False
             and t["signals"] == [] and t["errors"] == [] and t["automatic_retry"] is False,
             "actual original phase complete and owned children reaped")
        need((d/"PLAN.original.json").read_bytes() == plan_raw, "same frozen original plan")
        guards = t["input_checks"]
        need(len(guards) == len(expected_inputs) and {x["path"] for x in guards} == set(expected_inputs)
             and all(x["unchanged"] is True and x["before"] == x["after"] == expected_inputs[x["path"]]
                     for x in guards), "complete before/after source and data guards")
        recorded = t["outputs_before_terminal"]
        names = {x["path"] for x in recorded}
        actual_names = {p.relative_to(d).as_posix() for p in d.rglob("*") if p.is_file() and p.name != "TERMINAL.json"}
        need(len(recorded) == len(names) and names == actual_names == output_sets[phase],
             "closed original output set with no omitted failed case")
        for item in recorded:
            p = d/item["path"]
            need(not p.is_symlink() and pin(p.read_bytes()) == item["pin"], "every full original output pin")
        intent = read(d/"DISPATCH_INTENT.json")
        need(intent["argv"] == plan["phases"][phase]["argv"] and intent["cwd"] == str(ROOT)
             and intent["child_wall_timeout_seconds"] == 60 and intent["cpu_soft_hard_seconds"] == [40, 45]
             and intent["child_address_space_bytes"] == 1024**3 and intent["one_cpu_affinity"] is True
             and intent["blas_threads"] == 1 and intent["nice"] == 15
             and intent["strict_end_to_end_wall_bound_claimed"] is False
             and intent["aggregate_cgroup_memory_claimed"] is False, "original bounded resource contract")
        start = read(d/"STARTED.json")
        need(type(start["pid"]) is int and start["pid"] > 0 and start["pid"] == start["process_group"]
             and start["retry"] is False, "one fresh direct process for the phase")
        starts.append(start["monotonic_ns"])
        result[phase] = pin(raw)
    need(starts[1] > starts[0], "ordered distinct phase process starts")
    return result


def summaries(m, evidence):
    results = []
    for phase, cases, expected_counts, schema in (
        (PHASE1, CASES1, counts(5, 3), "a053.active-cell.edit-adopt-lease.v1"),
        (PHASE2, CASES2, counts(2, 0), "a053.active-cell.cold-consumption.v1"),
    ):
        d = ROOT/"actual-v1"/phase
        r, checks, profile = read(d/"RESULTS.json"), read(d/"CHECKS.json"), read(d/"TRACE_COUNTS.json")
        need(r["schema"] == schema and r["success"] is True and r["cases"] == list(cases)
             and profile == r["counts"] == expected_counts and r["predicate_count"] == len(checks)
             and len(checks) > 0 and all(x["passed"] is True and type(x["name"]) is str for x in checks),
             "qualification summary agrees with actual case stream and profile")
        need(r["natural_task_quality"] is False, "no natural-task quality claim")
        results.append(r)
    first, second = results
    need(first["upstream_profile_ref"] == UPSTREAM and first["parent_model"] == first["old_lease_model"] == m["ids"][0]
         and first["candidate_model"] == first["new_lease_model"] == m["ids"][1] and first["core"] == m["core"]
         and first["active_epoch"] == 1 and first["adopt_entries"] == 4 and first["evaluator_calls"] == 2
         and first["candidate_payload"] == pin(m["raw"][1]) and first["lease"] == evidence["lease"]
         and first["database"] == evidence["phase1_database"] and first["heldout_quality"] is False
         and first["original_HIA_qualified"] is False and first["source_plan_has_not_been_replayed"] is True,
         "phase1 accepted software lifecycle boundary")
    need(second["source_database"] == evidence["phase1_database"] and second["database"] == evidence["phase2_database"]
         and second["restored_lease"] == evidence["lease"] and second["old_next"] == evidence["receipts"]["old_next"]
         and second["new_next"] == evidence["receipts"]["new_next"]
         and second["old_model"] == second["final_active_model"] == m["ids"][0] and second["new_model"] == m["ids"][1]
         and second["first_new_event_epoch"] == 1 and second["final_active_epoch"] == 2
         and second["new_model_revoked"] is True and second["old_session_closed"] is True
         and second["fresh_process_reopen"] is True and second["crash_recovery"] is False
         and second["HIA_execution_qualified"] is False and second["external_actions"] == 0
         and second["new_random_trajectories"] == 0, "phase2 retained lease and refusal boundary")


def main():
    plan_raw = (ROOT/"RUN_PLAN_V1.json").read_bytes()
    plan = json.loads(plan_raw)
    need(plan["upstream_profile_ref"] == UPSTREAM and plan["Stem_step_completed"] == 7
         and plan["real_solver_completed"] == 3 and plan["software_case_groups"] == 18
         and plan["natural_task_quality"] is False and plan["automatic_retry"] is False,
         "frozen one-run scientific scope")
    terminal_pins = terminals(plan, plan_raw)
    m = models(ROOT, plan)
    base, initial_state = base_database(ROOT, m)
    solver_pairs, solver_reconciliation = real_solvers(ROOT, m)
    phase1, phase2, decoded, shifts = real_steps(ROOT, m, initial_state)
    callbacks = evaluator(ROOT, m, phase1, decoded)
    evidence = lifecycle(ROOT, m, base, decoded, solver_pairs, callbacks)
    summaries(m, evidence)
    need(not any(k == "numpy" or k.startswith(("numpy.", "scipy", "tools.hcsn"))
                 for k in sys.modules), "verifier imports no candidate, model, NumPy or solver")
    result = dict(schema="a053.active-cell.independent-reconciliation.v1", success=True,
                  predicates=codec.CHECKS, original_terminal_pins=terminal_pins,
                  model0=m["ids"][0], model1=m["ids"][1], core=m["core"], runtime=m["runtime"],
                  producer_identity=m["producer"], consumer_binding=m["consumer"],
                  software_case_groups=18, original_Stem_normal_returns=7, real_solver_normal_returns=3,
                  actual_adopt_entries=4, actual_evaluator_callbacks=2, solver_controls=solver_reconciliation,
                  independent_finite_readout_shifts=shifts, lifecycle=evidence,
                  verifier_candidate_imports=0, verifier_numpy_imports=0, verifier_model_calls=0,
                  verifier_solver_calls=0, historical_2x28_field_calls=0, old_qualification_reruns=0,
                  natural_task_quality=False, heldout_quality=False, automatic_adoption=False,
                  HIA_execution_qualified=False, process_crash_recovery_qualified=False,
                  distributed_consensus_qualified=False, source_binding_is_execution_attestation=False)
    with (OUT/"RESULTS.json").open("xb") as handle:
        handle.write((json.dumps(result, indent=2, allow_nan=False)+"\n").encode())
        handle.flush()
        os.fsync(handle.fileno())
    print(json.dumps(dict(success=True, predicates=codec.CHECKS, cases=18)))


if __name__ == "__main__":
    main()
