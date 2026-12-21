"""Original q0/e6 endpoint predicates and exact original protection interval.

This performs new exact linear-constraint arithmetic at two existing points.
It does not create weights or call the model, native head, argmax, or value DP.
"""
import copy
import gzip
import hashlib
import json
import struct
import sys
import time
import traceback
from fractions import Fraction as F
from pathlib import Path
import affine_interval
import durable


def non_q_fields(model):
    result = copy.deepcopy(model)
    for j in range(3):
        result["network"]["w2"][j] = [0]*48
        result["network"]["b2"][j] = 0
    return durable.json_bytes(result)


def main(path, output):
    durable.checks_enabled()
    protocol = json.loads(path.read_bytes())
    assert protocol["review_complete"] and protocol["maximum_candidates"] == 0
    import numpy as np
    import load_shared_problem as common
    assert np.__version__ == protocol["numpy_version"]
    assert sys.version.split()[0] == protocol["python_version"]
    started_cpu, started_wall = time.process_time(), time.monotonic()
    counts, files = {}, []
    journal = output/"WORK_EVENTS.jsonl"
    result = dict(scientific_key=protocol["scientific_key"], scientific_completed=False,
                  counts=counts, status="ADMISSION_STARTED", new_weight_candidates=0,
                  native_head_calls=0, floating_head_matvecs=0, new_argmax_calls=0,
                  Actor_calls=0, DP_calls=0, solver_calls=0, training_steps=0,
                  Fresh6_read=False, blind_data_read=False,
                  full_safe_action_segment_feasibility_claimed=False)
    def event(kind, **fields):
        durable.event(journal, kind, counts=counts.copy(), **fields)
    def save(name, value):
        raw = durable.json_bytes(value)
        if name.endswith(".gz"):
            raw = gzip.compress(raw, mtime=0)
        event("ARTIFACT_WRITE_INTENT", name=name, **durable.pin(raw))
        durable.write_bytes(output/name, raw)
        item = dict(name=name, **durable.pin(raw)); files.append(item)
        event("ARTIFACT_WRITE_COMPLETED", **item)
    def checked(name):
        return durable.checked(protocol["shared_inputs"][name])
    def budget(stage, index):
        result["last_stage"], result["last_index"] = stage, index
        if time.process_time()-started_cpu > protocol["resource"]["cpu_seconds"]-5:
            raise TimeoutError("frozen exact-constraint CPU budget")
        if time.monotonic()-started_wall > protocol["resource"]["wall_seconds"]-5:
            raise TimeoutError("frozen exact-constraint wall budget")
    exit_code = 1
    try:
        counts["endpoint_analysis_started"] = 1
        event("EXISTING_ENDPOINT_ANALYSIS_INTENT", maximum_points=2, maximum_rows=13165)
        upstream = json.loads(checked("upstream_protocol"))
        data = {name:checked(name) for name in protocol["original_shared_names"]}
        compiled = common.load_problem(np, data, upstream, counts, budget)
        q0_raw = compiled["q0"].tobytes()
        q1_raw = checked("e6_lift")
        q1_f32 = checked("e6_q147")
        q0 = list(map(F.from_float, struct.unpack("<147d", q0_raw)))
        q1 = list(map(F.from_float, struct.unpack("<147d", q1_raw)))
        assert struct.pack("<147d", *struct.unpack("<147f", q1_f32)) == q1_raw
        e6 = json.loads(gzip.decompress(checked("e6_model")))
        assert common.head(np,e6).tobytes() == q1_raw+compiled["theta0"][147:].tobytes()
        assert non_q_fields(e6) == non_q_fields(compiled["model"])
        original_e6 = json.loads(checked("original_e6_result"))
        assert original_e6["scientific_key"] == "wsp601614-support1-actual-value-fixed177-20261220-v1"
        assert original_e6["scientific_completed"] and original_e6["status"] == "COMPLETE_FIXED177_SINGLE_CANDIDATE_DIAGNOSTIC"
        assert {k:original_e6["candidate"][k] for k in ("bytes","sha256")} == {
            k:protocol["shared_inputs"]["e6_model"][k] for k in ("bytes","sha256")}
        fixed_b = list(map(F.from_float, struct.unpack("<49d", compiled["theta0"][147:].tobytes())))
        parent, eta = compiled["parent_exact"], compiled["halfside"]
        endpoint_domain = []
        for name,q in (("original_R3_unquantized",q0),("stored_e6_exact_lift",q1)):
            deviations = [abs(x-y) for x,y in zip(q,parent[:147])]
            distance2 = sum(((x-y)**2 for x,y in zip(q+fixed_b,parent)),F(0))
            endpoint_domain.append(dict(name=name, all147_outer_box_pass=all(d<=eta for d in deviations),
                maximum_coordinate_deviation_exact=str(max(deviations)),
                full196_distance_squared_exact=str(distance2), full196_R4_pass=distance2<=16))
        old_rows, private_rows = [], []
        q0_failed, q1_failed = [], []
        q0_min = q1_min = None
        counts["original_active_rows_started"] = 0
        counts["exact_constraint_product_terms"] = 0
        event("ORIGINAL_ACTIVE_ENDPOINT_ROWS_INTENT", maximum_rows=13165, maximum_dot_products=26330)
        for index,(identity,rhs,row) in enumerate(zip(compiled["identities"],compiled["original_active_rhs"],compiled["A"])):
            if index%64 == 0:
                budget("original_active_endpoint_rows",index)
                event("ACTIVE_ENDPOINT_BATCH_INTENT", start=index, end=min(index+64,13165))
            counts["original_active_rows_started"] += 1
            left = right = F(0)
            for j,coefficient in enumerate(row):
                if coefficient == 0:
                    continue
                a = F.from_float(float(coefficient))
                left += a*q0[j]; right += a*q1[j]
                counts["exact_constraint_product_terms"] += 2
            left -= rhs; right -= rhs
            record = dict(active_index=index, original_identity=list(identity),
                          q0_slack_exact=str(left), e6_slack_exact=str(right), rhs_exact=str(rhs))
            private_rows.append(record); old_rows.append((index,left,right))
            if left<0:q0_failed.append(record)
            if right<0:q1_failed.append(record)
            if q0_min is None or left<q0_min[0]:q0_min=(left,index)
            if q1_min is None or right<q1_min[0]:q1_min=(right,index)
            counts["original_active_rows_completed"] = index+1
        assert counts["original_active_rows_completed"] == 13165
        counts["exact_constraint_dot_products"] = 26330
        assert counts["exact_constraint_product_terms"] <= protocol["maximum_constraint_product_terms"]
        interval = affine_interval.intersect_closed(old_rows)
        fixed = compiled["fixed_gate_report"]
        assert fixed["all_saved_scalar_predicates_passed"]
        domain_pass = all(x["all147_outer_box_pass"] and x["full196_R4_pass"] for x in endpoint_domain)
        counts["endpoint_analysis_completed"] = 1
        save("ALL_ORIGINAL_ACTIVE_ENDPOINT_SLACKS.private.json.gz",private_rows)
        save("ORIGINAL_Q0_FAILED_ROWS.private.json.gz",q0_failed)
        save("ORIGINAL_E6_FAILED_ROWS.private.json.gz",q1_failed)
        save("ORIGINAL_PROTECTION_LINE_INTERVAL.json",interval)
        result.update(status="ORIGINAL_ENDPOINT_AND_PROTECTION_INTERVAL_COMPLETE",
            scientific_completed=True, original_fixed_predicates=fixed,
            original_active_constraints=13165, original_total_conditions_including_full196_R4=46686,
            original_outer_box_coordinates=147, endpoint_domain=endpoint_domain,
            both_endpoints_in_original_box_and_R4=domain_pass,
            all_segment_box_and_R4_by_convexity=domain_pass,
            R3_unquantized_old_active_failures=len(q0_failed), e6_old_active_failures=len(q1_failed),
            R3_minimum_active_slack_exact=str(q0_min[0]), R3_minimum_active_index=q0_min[1],
            e6_minimum_active_slack_exact=str(q1_min[0]), e6_minimum_active_index=q1_min[1],
            original_protection_line_interval=interval,
            original_R3_all_old_protection_pass=not q0_failed and endpoint_domain[0]["all147_outer_box_pass"] and endpoint_domain[0]["full196_R4_pass"],
            e6_all_old_protection_pass=not q1_failed and endpoint_domain[1]["all147_outer_box_pass"] and endpoint_domain[1]["full196_R4_pass"],
            q0_F32_conversion_performed=False, original_B49_unchanged=True,
            both_endpoints_are_preexisting_and_unmodified=True,
            new_full_state_logits_or_envelopes_computed=False,
            exact_linear_constraint_evaluations_are_new_work=True)
        event("EXISTING_ENDPOINT_ANALYSIS_COMPLETED")
        exit_code=0
    except BaseException as exc:
        result.update(status="FAILED_PRESERVED",error=dict(type=type(exc).__name__,message=str(exc),traceback=traceback.format_exc()))
        event("ENDPOINT_ANALYSIS_FAILURE",error=result["error"])
    finally:
        result.update(exit_code=exit_code,cpu_seconds=time.process_time()-started_cpu,
                      wall_seconds=time.monotonic()-started_wall,artifacts=files)
        durable.save(output/"RESULT_PUBLIC.json",result)
        print(json.dumps(result,sort_keys=True),flush=True)
    return exit_code


if __name__ == "__main__":
    raise SystemExit(main(Path(sys.argv[1]),Path(sys.argv[2])))
