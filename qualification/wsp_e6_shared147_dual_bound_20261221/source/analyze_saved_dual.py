"""One deterministic exact analysis of a saved dual; no solver or model call."""
import gzip
import hashlib
import json
import math
import struct
import sys
import time
import traceback
from fractions import Fraction as F
from pathlib import Path
import durable
import dual_bound_math as proof


def main(protocol_path, output):
    durable.checks_enabled()
    protocol = json.loads(protocol_path.read_bytes())
    assert protocol["review_complete"] and protocol["maximum_solver_calls"] == 0
    import numpy as np
    import load_shared_problem as common
    import shared_q147_codec as codec
    import target_rows
    assert np.__version__ == "2.3.5" and sys.version.split()[0] == "3.12.16"
    started_wall, started_cpu = time.monotonic(), time.process_time()
    counts, files = {}, []
    result = dict(scientific_key=protocol["scientific_key"], scientific_completed=False,
                  status="ADMISSION_STARTED", counts=counts, new_weight_candidates=0,
                  solver_calls=0, new_head_matvecs=0, new_argmax_calls=0,
                  new_full_Actor_calls=0, new_value_DP_calls=0, training_steps=0,
                  Fresh6_read=False, blind_data_read=False, old_keys_replayed=False)
    journal = output/"WORK_EVENTS.jsonl"
    def event(kind, **fields):
        durable.event(journal, kind, counts=counts.copy(), **fields)
    def write(name, raw):
        event("ARTIFACT_WRITE_INTENT", name=name, **durable.pin(raw))
        durable.write_bytes(output/name, raw)
        item = dict(name=name, **durable.pin(raw)); files.append(item)
        event("ARTIFACT_WRITE_COMPLETED", **item)
        return item
    def save(name, value):
        raw = (json.dumps(value, sort_keys=True, separators=(",",":"), allow_nan=False)+"\n").encode()
        return write(name, gzip.compress(raw, mtime=0) if name.endswith(".gz") else raw)
    def checked(role):
        return durable.checked(protocol["shared_inputs"][role])
    def budget(stage, index):
        result["last_stage"], result["last_index"] = stage, index
        if time.process_time()-started_cpu > protocol["resource"]["cpu_seconds"]-5:
            raise TimeoutError("exact analysis CPU budget")
        if time.monotonic()-started_wall > protocol["resource"]["wall_seconds"]-5:
            raise TimeoutError("exact analysis wall budget")
    exit_code = 1
    try:
        counts["exact_analysis_started"] = 1
        event("EXACT_ANALYSIS_INTENT", maximum_analyses=1, maximum_support_checks=3)
        save("NUMERICAL_ENVIRONMENT.json", dict(python=sys.version, numpy=np.__version__,
             floating_model_linear_algebra_called=False, exact_arithmetic="fractions.Fraction"))
        original = json.loads(checked("original_protocol"))
        parent = json.loads(checked("original_parent"))
        terminal = json.loads(checked("original_result"))
        claim = json.loads(checked("original_claim"))
        expected_sha = protocol["shared_inputs"]["original_protocol"]["sha256"]
        assert expected_sha == "4fa4d427208528c2d77924ca25f130beb5a5c2d049621cfeb8b7ef4ebee5fb03"
        assert claim["protocol_sha256"] == parent["protocol_sha256"] == expected_sha
        assert parent["child_reaped"] and parent["exit_code"] == 0 and not parent["timed_out"]
        assert not parent["failure"] and not parent["cleanup_errors"]
        assert parent["work_accounting"] == "complete_result_and_durable_intents"
        assert terminal["scientific_completed"] and terminal["exit_code"] == 0
        assert terminal["solver"]["status"] == "PrimalInfeasible"
        assert terminal["counts"]["solver_calls_started"] == terminal["counts"]["solver_calls_completed"] == 1
        assert terminal["new_weight_candidates"] == 0
        names = {x["name"]: x for x in parent["artifacts"]}
        for role, name in (("saved_dual","SOLVER_TERMINAL_z.f64le"),
                           ("saved_target_mapping","TARGET_ACTIVE_IDENTITY.u32le"),
                           ("saved_compile_result","CONSTRAINT_COMPILE_RESULT.json"),
                           ("original_result","RESULT_PUBLIC.json")):
            assert {k:names[name][k] for k in ("bytes","sha256")} == {
                k:protocol["shared_inputs"][role][k] for k in ("bytes","sha256")}
        for name, item in original["shared_inputs"].items():
            assert protocol["shared_inputs"][name] == item
        data = {name: checked(name) for name in original["shared_inputs"]}
        compiled = common.load_problem(np, data, json.loads(checked("upstream_protocol")), counts, budget)
        records = target_rows.load_group_records(Path(protocol["shared_inputs"]["group_records"]["path"]),
                                                 protocol["shared_inputs"]["group_records"])
        compile_report = json.loads(checked("saved_compile_result"))
        assert compile_report["original_active_rows"] == 13165
        assert compile_report["unique_active_target_rows"] == 63733
        assert compile_report["linear_cone_dimension"] == 77192
        assert compile_report["second_order_cone_dimension"] == 148
        z = struct.unpack("<77340d", checked("saved_dual"))
        assert all(math.isfinite(x) for x in z)
        exact_z = list(map(F.from_float, z))
        lam = [proof.positive_part(x) for x in exact_z[:76898]]
        write("FIXED_POSITIVE_MULTIPLIERS.private.rationals", codec.rationals_encode(lam))
        save("MULTIPLIER_TRANSFORM.json", dict(rule="max(0, exact saved F64); no normalization or threshold",
             comparison_rows=76898, positive=sum(x>0 for x in lam),
             negative_clamped=sum(x<0 for x in exact_z[:76898]), zeros=sum(x==0 for x in lam),
             lower_box_words_used_only_for_arbitrary_split=[76898,77045],
             upper_box_words_used_only_for_arbitrary_split=[77045,77192],
             SOC_words_not_used=[77192,77340]))
        old_weights, old_h = {}, {}
        d_old = F(0); d_new = F(0); weighted_stream = hashlib.sha256()
        counts["old_comparison_rows_started"] = 0
        event("OLD_EXACT_ROWS_INTENT", maximum_rows=13165)
        for index, ((origin, row, gid, target, competitor), rhs) in enumerate(
                zip(compiled["identities"], compiled["original_active_rhs"])):
            if index % 512 == 0: budget("old_exact_rows", index)
            counts["old_comparison_rows_started"] = index+1
            key = (origin, gid)
            if key not in old_h:
                raw = compiled["old_H_words"] if origin == 0 else compiled["new_H_words"]
                offset = 392*gid if origin == 0 else compiled["new_gid_offsets"][gid]
                old_h[key] = struct.unpack_from("<49d", raw, offset)
                old_weights[key] = [F(0)]*3
            h = old_h[key]; expected = np.zeros(147, dtype="<f8")
            for action, sign in ((target,1), (competitor,-1)):
                if action in (1,2,3):
                    expected[49*(action-1):49*action] = sign*np.asarray(h, dtype="<f8")
                    old_weights[key][action-1] += sign*lam[index]
            assert np.array_equal(expected, compiled["A"][index])
            d_old += lam[index]*rhs
            weighted_stream.update(("old|"+str(index)+"|"+str(lam[index])+"|"+str(rhs)+"\n").encode())
            counts["old_comparison_rows_completed"] = index+1
        counts["old_decoded_matrix_exact_coefficient_comparisons"] = 13165*147
        c_old = [F(0)]*147
        for index, key in enumerate(old_weights):
            if index % 256 == 0: budget("old_exact_coefficient_aggregation", index)
            count = proof.add_form(c_old, list(map(F.from_float, old_h[key])), old_weights[key])
            counts["coefficient_product_terms"] = counts.get("coefficient_product_terms",0)+count
        event("OLD_EXACT_ROWS_COMPLETED", rows=13165)
        mapping = list(struct.iter_unpack("<4I", checked("saved_target_mapping")))
        assert len(mapping) == 63733
        index = constant_checks = strict_checks = raw_coverage = 0
        c_new = [F(0)]*147; d_by_family = {"revert":F(0), "keep":F(0)}
        counts["new_comparison_rows_started"] = 0
        event("NEW_EXACT_ROWS_INTENT", maximum_rows=63733, maximum_groups=48139)
        for gid, group in enumerate(records["groups"]):
            if gid % 256 == 0: budget("new_exact_rows", gid)
            key, target = group["key"], group["target"]
            h = target_rows.hidden_fractions(key); fixed = target_rows.fixed_scores(key)
            weights = [F(0)]*3
            for competitor, legal in enumerate(key[384:390]):
                if not legal or competitor == target: continue
                strict = competitor < target; strict_checks += strict
                raw_coverage += len(group["rows"])
                if target in fixed and competitor in fixed:
                    difference = fixed[target]-fixed[competitor]
                    assert difference > 0 if strict else difference >= 0
                    constant_checks += 1
                    continue
                assert mapping[index] == (gid, target, competitor, int(strict))
                counts["new_comparison_rows_started"] = index+1
                weight = lam[13165+index]
                rhs = fixed.get(competitor,F(0))-fixed.get(target,F(0))
                d_new += weight*rhs
                d_by_family["revert" if target != group["e6"] else "keep"] += weight*rhs
                for action, sign in ((target,1), (competitor,-1)):
                    if action in (1,2,3): weights[action-1] += sign*weight
                weighted_stream.update(("new|"+str(index)+"|"+str(weight)+"|"+str(rhs)+"\n").encode())
                index += 1; counts["new_comparison_rows_completed"] = index
            counts["coefficient_product_terms"] += proof.add_form(c_new, h, weights)
        assert (index,constant_checks,strict_checks,raw_coverage) == (63733,72756,88403,212182)
        assert counts["coefficient_product_terms"] <= 8935983
        counts.update(new_constant_predicates_checked=constant_checks,
                      raw_target_comparisons_bound=raw_coverage, full_groups_bound=48139)
        event("NEW_EXACT_ROWS_COMPLETED", rows=index)
        c = [x+y for x,y in zip(c_old,c_new)]; d = d_old+d_new
        p = compiled["parent_exact"]; eta = compiled["halfside"]
        fixed_B = [F.from_float(float(x)) for x in compiled["theta0"][147:]]
        fixed_distance = sum(((x-y)**2 for x,y in zip(fixed_B,p[147:])),F(0))
        radius2 = F(16)-fixed_distance
        assert radius2 >= 0
        counts["support_check_batches_started"] = 1
        event("THREE_EXACT_SUPPORT_CHECKS_INTENT")
        checks, witness = proof.support_checks(c,d,p[:147],eta,radius2,
                    exact_z[76898:77045],exact_z[77045:77192])
        counts["support_check_batches_completed"] = 1
        counts["support_checks_completed"] = 3
        excluded = any(item["contradiction"] for item in checks.values())
        witness.update(fixed_B_parent_distance_squared=str(fixed_distance),
                       c_old=[str(x) for x in c_old], c_new=[str(x) for x in c_new],
                       d_old=str(d_old), d_new=str(d_new),
                       d_new_family={k:str(v) for k,v in d_by_family.items()},
                       weighted_original_row_stream_sha256=weighted_stream.hexdigest())
        save("EXACT_WEIGHTED_ROW_AND_SUPPORT.private.json", witness)
        counts["exact_analysis_completed"] = 1
        result.update(scientific_completed=True,
                      status="EXACT_ORIGINAL_REAL_CONTRACT_EXCLUDED" if excluded else "NO_EXACT_CONTRADICTION_PROVED",
                      support_checks=checks, original_real_contract_excluded=excluded,
                      stored_F32_with_exact_and_native_gates_excluded=excluded,
                      native_argmax_only_domain_excluded=False,
                      other_safe_action_tables_or_changed_body_excluded=False,
                      exact_input_old_rows=13165, exact_input_new_rows=63733,
                      original_46686_contract_and_parent_box_R4_preserved=True,
                      all_new_strict_comparisons_relaxed_to_nonstrict=True,
                      original_positive_margins_unchanged=True,
                      fixed_saved_multiplier_rule_unchanged=True)
        event("EXACT_ANALYSIS_COMPLETED", original_real_contract_excluded=excluded)
        exit_code = 0
    except BaseException as exc:
        result.update(status="FAILED_CLOSED", error_type=type(exc).__name__, error=str(exc))
        write("EXCEPTION.txt", traceback.format_exc().encode())
    finally:
        result.update(cpu_seconds=time.process_time()-started_cpu,
                      wall_seconds=time.monotonic()-started_wall, exit_code=exit_code,
                      completed_artifacts=files.copy())
        save("RESULT_PUBLIC.json", result)
        print(json.dumps(result,sort_keys=True),flush=True)
        if exit_code: raise SystemExit(exit_code)


if __name__ == "__main__":
    durable.checks_enabled()
    main(Path(sys.argv[1]),Path(sys.argv[2]))
