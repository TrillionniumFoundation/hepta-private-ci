"""Once-run saved-interval algebra qualification. No original evaluator imports."""
import argparse
import json
import resource
import signal
import sys
from fractions import Fraction as Q
from pathlib import Path
from time import monotonic
from fixed_spec import (VERSION,NONTERMINAL,CANDIDATE_FRACTION_OPS,CHECKER_FRACTION_OPS,
                        ADDRESS_SPACE_BYTES,EXPECTED_COUNTS,NO_SCIENCE,label_index)
from exact_work import Work
from saved_inputs import load_original,verify_original_unchanged
from sparse_moments import moments
from bernstein_bounds import qualify_state
from independent_checker import audit_state,independent_bound
from qualification_io import Evidence,source_snapshot,error_record,encode

def candidate_bound(core,saved):
    stop = Q(saved["stop"])
    ceiling = max(stop,(Q(core["mean_upper"])-Q(1,64))/Q(2))
    new_upper = min(ceiling,Q(saved["grid_value"][1])) if core["vertices_global_proved"] else ceiling
    low = Q(saved["fixed_policy_value"][0])
    if new_upper < low:
        raise ArithmeticError("new upper below original feasible policy lower")
    return {"progress":core["progress"],"mean_only_upper":str(ceiling),
            "new_continuous_upper":str(new_upper),"new_policy_gap_upper":str(new_upper-low),
            "vertices_global_proved":core["vertices_global_proved"],
            "old_continuous_upper":saved["continuous_optimum_upper"],
            "saved_grid_interval":saved["grid_value"],"saved_policy_interval":saved["fixed_policy_value"]}

def count_records(records):
    answer = {"states":len(records),"first_directions":0,"second_directions":0,
              "first_coefficients":0,"second_coefficients":0,"mean_coefficients":0}
    for core in records:
        answer["first_directions"] += len(core["first"])
        answer["second_directions"] += len(core["second"])
        answer["mean_coefficients"] += len(core["mean_coefficients"])
        for label in ("first","second"):
            answer[label+"_coefficients"] += sum(len(f["coefficients"])
                for d in core[label] for f in d["families"])
    answer["all_coefficients"] = sum(answer[k] for k in (
        "first_coefficients","second_coefficients","mean_coefficients"))
    return answer

def expired(_signum,_frame):
    raise TimeoutError("fixed 450-second computation deadline; outer owner must cap 480 seconds")

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--archive",required=True)
    parser.add_argument("--output",required=True)
    args = parser.parse_args()
    started = monotonic()
    candidate_work = Work("candidate",CANDIDATE_FRACTION_OPS,started)
    checker_work = Work("checker",CHECKER_FRACTION_OPS,started)
    progress = {"phase":"NOT_STARTED","current_progress":None,
                "candidate_states_started":0,"candidate_states_completed":0,
                "audit_states_started":0,"audit_states_completed":0}
    evidence = None
    source_before = None
    source_after = None
    original = None
    input_after = None
    primary_failure = None
    cleanup_failures = []
    final_write_failure = None
    audit_rows = []
    bounds = []
    candidate_counts = None
    independent_counts = None
    exit_code = 1
    completed_status = None
    source_root = Path(__file__).resolve().parent
    try:
        current_soft,current_hard = resource.getrlimit(resource.RLIMIT_AS)
        requested = ADDRESS_SPACE_BYTES
        if current_hard != resource.RLIM_INFINITY:
            requested = min(requested,current_hard)
        if current_soft != resource.RLIM_INFINITY:
            requested = min(requested,current_soft)
        resource.setrlimit(resource.RLIMIT_AS,(requested,current_hard))
        signal.signal(signal.SIGALRM,expired)
        signal.alarm(450)
        evidence = Evidence(args.output)
        evidence.write("START.json",{"schema":VERSION,"status":"STARTED",
            "operation":"saved-data exact polynomial qualification","new_science":NO_SCIENCE,
            "python":sys.version,"implementation":sys.implementation.name,
            "requested_address_space_bytes":requested,"compute_seconds":450,
            "required_outer_wall_seconds":480})
        progress["phase"] = "SOURCE_AND_INPUT_JOIN"
        source_before = source_snapshot(source_root)
        evidence.write("SOURCE_BEFORE.json",source_before)
        original = load_original(args.archive)
        evidence.write("INPUT_JOIN.json",{
            "archive":original["archive_identity"],"rows":original["rows_identity"],
            "result":original["result_identity"],"original_sources":original["source_identities"],
            "original_row_type_counts":original["row_type_counts"],
            "continuation_and_two_step_original_rows":original["selected_rows"],
            "live_provider_claim":"NONE; original observations belong to the original owner",
            "one_stage_theorem":"ONE_STEP_VERTEX_THEOREM_ZH.md"})
        progress["phase"] = "CANDIDATE_ALGEBRA"
        for label in NONTERMINAL:
            progress["current_progress"] = list(label)
            progress["candidate_states_started"] += 1
            symbolic = moments(label,candidate_work)
            core = qualify_state(label,symbolic,original["theta"],candidate_work)
            bound = candidate_bound(core,original["second"][label_index(label)])
            name = "STATE_"+''.join(map(str,label))+".json"
            evidence.write(name,core)
            bounds.append(bound)
            progress["candidate_states_completed"] += 1
            del symbolic,core
        records = [evidence.read("STATE_"+''.join(map(str,k))+".json") for k in NONTERMINAL]
        candidate_counts = count_records(records)
        del records
        if candidate_counts != EXPECTED_COUNTS:
            raise ArithmeticError("candidate finite coefficient menu mismatch")
        progress["phase"] = "INDEPENDENT_RAW_ALGEBRA"
        for index,label in enumerate(NONTERMINAL):
            progress["current_progress"] = list(label)
            progress["audit_states_started"] += 1
            stored = evidence.read("STATE_"+''.join(map(str,label))+".json")
            row = audit_state(label,original["theta"],stored,checker_work)
            separately_derived = independent_bound(stored,original["second"][label_index(label)])
            if separately_derived != bounds[index]:
                raise ArithmeticError("independent final-bound arithmetic mismatch")
            audit_rows.append(row)
            progress["audit_states_completed"] += 1
        independent_counts = {
            "states":len(audit_rows),
            "first_coefficients":sum(x["first_coefficients_compared"] for x in audit_rows),
            "second_coefficients":sum(x["second_coefficients_compared"] for x in audit_rows),
            "mean_coefficients":sum(x["mean_coefficients_compared"] for x in audit_rows),
            "symbolic_moments":sum(x["symbolic_moments_compared"] for x in audit_rows)}
        for key in ("states","first_coefficients","second_coefficients","mean_coefficients"):
            if independent_counts[key] != EXPECTED_COUNTS[key]:
                raise ArithmeticError("independent coefficient coverage mismatch")
        if independent_counts["symbolic_moments"] != 45:
            raise ArithmeticError("independent moment coverage mismatch")
        evidence.write("AUDIT.json",{"status":"ALL_COMPUTED_RECORDS_EQUAL",
            "rows":audit_rows,"counts":independent_counts,"new_science":NO_SCIENCE})
        complete_proof = all(row["vertices_global_proved"] for row in bounds)
        completed_status = "COMPLETE_GLOBAL_VERTEX_PROOF" if complete_proof else "COMPLETE_WITH_UNRESOLVED"
        progress["phase"] = "MATHEMATICS_COMPLETE"
        exit_code = 0
    except BaseException as error:
        primary_failure = error_record(error)
        if evidence is not None and hasattr(error,"independent_state"):
            try:
                evidence.write("INDEPENDENT_MISMATCH.json",error.independent_state)
            except BaseException as retained:
                cleanup_failures.append({"phase":"independent mismatch retention","error":error_record(retained)})
    finally:
        signal.alarm(0)
        if source_before is not None:
            try:
                source_after = source_snapshot(source_root)
                if source_before != source_after:
                    raise ValueError("qualification source changed")
                if evidence is not None:
                    evidence.write("SOURCE_AFTER.json",source_after)
            except BaseException as error:
                cleanup_failures.append({"phase":"source after","error":error_record(error)})
        if original is not None:
            try:
                input_after = verify_original_unchanged(args.archive)
            except BaseException as error:
                cleanup_failures.append({"phase":"original input after","error":error_record(error)})
        if primary_failure is not None or cleanup_failures:
            exit_code = 1
        initial = bounds[0] if bounds else None
        proven = initial is not None and initial["vertices_global_proved"] and progress["audit_states_completed"] == 15
        record = {"schema":VERSION,"status":completed_status if exit_code == 0 else "FAILED",
                  "exit_code":exit_code,"progress":dict(progress),"primary_failure":primary_failure,
                  "cleanup_failures":cleanup_failures,"new_science":NO_SCIENCE,
                  "candidate_work":candidate_work.snapshot(),"checker_work":checker_work.snapshot(),
                  "candidate_counts":candidate_counts,"independent_counts":independent_counts,
                  "state_bounds":bounds,"source_before":source_before,"source_after":source_after,
                  "original_input_after":input_after,"elapsed_seconds":monotonic()-started,
                  "full_frozen_domain_vertices_proved":exit_code == 0 and len(bounds)==15 and all(
                      x["vertices_global_proved"] for x in bounds),
                  "initial_gap_le_3_over_2_pow_32":(
                      Q(initial["new_policy_gap_upper"]) <= Q(3,1<<32)) if exit_code == 0 and proven else None,
                  "one_stage_proof_is_required":"ONE_STEP_VERTEX_THEOREM_ZH.md",
                  "original_coarse_result_unchanged":True,
                  "actual_verification_cost_in_original_target":False,
                  "real_decoder_or_encoder_population_claim":False,
                  "evidence_before_final":evidence.snapshot() if evidence is not None else None}
        if evidence is not None:
            try:
                result_pin = evidence.write("RESULT.json",record,final=True)
            except BaseException as error:
                final_write_failure = error_record(error)
                result_pin = None
                exit_code = 1
        else:
            result_pin = None
            final_write_failure = {"type":"NoEvidenceDirectory","message":"result directory was not created"}
            exit_code = 1
        summary = {"schema":VERSION,"exit_code":exit_code,
                   "status":record["status"] if final_write_failure is None else "FINAL_RETENTION_FAILED",
                   "progress":dict(progress),"result_pin":result_pin,
                   "primary_failure":primary_failure,"cleanup_failures":cleanup_failures,
                   "final_write_failure":final_write_failure,"new_science":NO_SCIENCE}
        data = encode(summary)
        if len(data)>65536:
            for name in ("primary_failure","final_write_failure"):
                if summary[name] is not None:
                    summary[name].pop("traceback",None)
            for error in summary["cleanup_failures"]:
                error["error"].pop("traceback",None)
            data = encode(summary)
        sys.stdout.buffer.write(data)
        sys.stdout.buffer.flush()
    return exit_code

if __name__ == "__main__":
    raise SystemExit(main())
