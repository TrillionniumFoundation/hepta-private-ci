"""One joint candidate and two actual parents on the same exposed177 states.

No training, model selection, new worlds, external holdout data or optimizer.
The parent factory and four reference modules are frozen and admitted before
calling this function; this is a Python reference, not a native-owner bridge.
"""
from fractions import Fraction as F
import gzip
import hashlib
import io
import json
import math
import struct
import zipfile
from fkeep_core import need
import lossless_words

LAWS = ("independent", "learned")
ARMS = ("parent_R3", "sole_joint_Q8")
FULL_RETURN = struct.Struct("<50d")
Q_RETURN = struct.Struct("<6d")


def fixed_action(q, mask):
    need(len(q) == len(mask) == 6 and all(type(x) is bool for x in mask) and any(mask), "original legal six-action axis")
    # Enumerating in ascending order implements the original first-legal tie.
    return max((a for a in range(6) if mask[a]), key=lambda a: q[a])


def run(bound, candidate, parent_factory, candidate_parent_factory, sidecar, reference, core,
        write_bytes, emit, record_row, budget, count):
    need(candidate["candidate"] is not None and candidate["actual_storage_passed"]
         and candidate["same_16_bound_passed"], "unique stored legal research point")
    need(tuple(sidecar.words) == candidate["candidate"], "actual readback sidecar, not caller summary")
    parent = parent_factory()
    joint_parent = candidate_parent_factory()
    count["actual_joint_parent_instances"] = 1
    count["actual_R3_parent_instances"] = 1
    count["new_model_forward_calls"] = 0
    count["new_sidecar_predict_calls"] = 0
    count["quality_DP_calls"] = 0
    count["actual_action_rows"] = 0
    contexts = {}
    for row in bound["rows"]:
        for identity in row.members:
            contexts.setdefault(identity, []).append(row.index)
    need(sum(map(len, contexts.values())) == 24122 and len(contexts) == 10740, "full expanded comparison states")
    summaries, total_negative_states, total_positive_states = [], 0, 0
    with zipfile.ZipFile(io.BytesIO(bound["world_archive"])) as worlds:
        for ordinal, case in enumerate(bound["bound"].cases):
            budget("quality_world_begin", ordinal)
            packed = worlds.read("recovered_inputs/"+case["world"]["name"])
            need(len(packed) == case["world"]["bytes"] and hashlib.sha256(packed).hexdigest() == case["world"]["sha256"],
                 "same complete original world")
            body = gzip.decompress(packed)
            need(len(body) <= 1 << 20, "bounded frozen world expansion")
            world = json.loads(body)
            n = case["states"]
            need(len(world["states"]) == len(world["masks"]) == n and world["root"] == case["root"] == 0
                 and set(world["raw_laws"]) == set(LAWS), "full original law and state axes")
            public_count = reference["Counts"](128)
            clock = reference["prepare_public"](world["public"], public_count)
            need([format(w, "016x") for w in clock.original_words] == bound["public_word_tables"][ordinal],
                 "actual Python public values exactly match V82 causal tap inputs")
            actions = {a: [] for a in ARMS}
            returned = bytearray()
            protected_failures = []
            bridge_rows, action_failed, max_variable_bridge_error = [], [], F(0)
            block_first = 0
            for state_index, state in enumerate(world["states"]):
                if state_index % 64 == 0:
                    budget("original_parent_forward_block", ordinal*2048+state_index)
                need(count["new_model_forward_calls"] < 153968, "two fixed complete parent sweeps")
                count["new_model_forward_calls"] += 1
                original = parent.predict(world["public"], state)
                need(set(original) == {"q", "belief", "logit", "mass", "bank"}
                     and len(original["q"]) == 6 and len(original["mass"]) == 33 and len(original["bank"]) == 9,
                     "complete original Actor return")
                words = original["q"]+[original["belief"], original["logit"]]+original["mass"]+original["bank"]
                need(len(words) == 50 and all(type(v) is float and math.isfinite(v) for v in words),
                     "finite actual50 returned words")
                count["new_model_forward_calls"] += 1
                joint_original = joint_parent.predict(world["public"], state)
                need(set(joint_original) == set(original) and len(joint_original["q"]) == 6
                     and len(joint_original["mass"]) == 33 and len(joint_original["bank"]) == 9,
                     "same complete candidate return schema")
                joint_words = joint_original["q"]+[joint_original["belief"], joint_original["logit"]]+joint_original["mass"]+joint_original["bank"]
                need(len(joint_words) == 50 and all(type(v) is float and math.isfinite(v) for v in joint_words),
                     "candidate actual50 finite returned words")
                protected = (0, 4, 5)+tuple(range(6, 50))
                different = [k for k in protected if struct.pack("<d", words[k]) != struct.pack("<d", joint_words[k])]
                if different: protected_failures.append({"state": state_index, "word_columns": different})
                local_count = reference["Counts"](128)
                edited, trace = reference["apply_residual"](joint_original, sidecar, world["public"], state, local_count)
                for key, value in local_count.values.items():
                    name = "reference_"+key
                    count[name] = count.get(name, 0)+value
                count["new_sidecar_predict_calls"] += 1
                need(all(struct.pack("<d", edited["q"][a]) == struct.pack("<d", joint_original["q"][a])
                         for a in (0, 3, 4, 5)), "same actual fixed Q0/Q3/Call/Put words")
                need(all(edited[k] is joint_original[k] for k in joint_original if k != "q"), "same actual Belief/mass/bank objects")
                returned.extend(FULL_RETURN.pack(*words)+FULL_RETURN.pack(*joint_words)+Q_RETURN.pack(*edited["q"]))
                actions["parent_R3"].append(fixed_action(original["q"], world["masks"][state_index]))
                actions["sole_joint_Q8"].append(fixed_action(edited["q"], world["masks"][state_index]))
                count["actual_action_rows"] += 2
                for row_index in contexts.get((ordinal, state_index), ()):
                    row = bound["rows"][row_index]
                    w, u = row.target, row.opponent
                    need(world["masks"][state_index][w] and world["masks"][state_index][u], "both original compared actions legal")
                    variable = (F(joint_original["q"][w]) if w in (1, 2, 3) else F(0)) - (
                        F(joint_original["q"][u]) if u in (1, 2, 3) else F(0))
                    bridge = variable-candidate["candidate_Q_row_dots"][row_index]
                    max_variable_bridge_error = max(max_variable_bridge_error, abs(bridge))
                    actual_difference = F(edited["q"][w])-F(edited["q"][u])
                    action_ok = actual_difference > 0 if w > u else actual_difference >= 0
                    if not action_ok: action_failed.append([row_index, state_index])
                    bridge_rows.append({"row": row_index, "state": state_index, "target": w, "opponent": u,
                        "candidate_variable_minus_saved_Aq_exact": str(bridge),
                        "actual_edited_score_difference_exact": str(actual_difference),
                        "actual_first_legal_action_order_passed": action_ok,
                        "saved_linear_margin_equivalence_claimed": False})
                if len(actions["parent_R3"]) % 64 == 0 or state_index+1 == n:
                    label = "WORLD_%03d_ROWS_%04d_%04d" % (ordinal, block_first, state_index+1)
                    block = bytes(returned)
                    packed = lossless_words.pack(block)
                    need(lossless_words.unpack(packed) == block, "all actual106 words lossless byte readback")
                    write_bytes(label+"_RETURN106.f64le.bp8gz", packed)
                    count["retained_return106_raw_bytes"] = count.get("retained_return106_raw_bytes", 0)+len(block)
                    returned.clear(); block_first = state_index+1
            write_bytes("WORLD_%03d_PARENT_ACTIONS.u8" % ordinal, bytes(actions["parent_R3"]))
            write_bytes("WORLD_%03d_JOINT_ACTIONS.u8" % ordinal, bytes(actions["sole_joint_Q8"]))
            bridge_bytes = (json.dumps(bridge_rows, sort_keys=True, separators=(",", ":"))+"\n").encode()
            write_bytes("WORLD_%03d_RETURN_BRIDGE.json.gz" % ordinal, gzip.compress(bridge_bytes, mtime=0))
            laws_summary = {}
            for law_name in LAWS:
                budget("quality_fixed_law", ordinal)
                law = core.prepare_law(world["raw_laws"][law_name], world["states"], world["masks"], count)
                values = {}
                for arm in ARMS:
                    budget("quality_unique_DP", count["quality_DP_calls"])
                    count["quality_DP_calls"] += 1
                    value = core.evaluate(law, actions[arm], count, 708, 307936)
                    values[arm] = value
                    packed_values = (json.dumps({"ordinal": ordinal, "case_id": case["case_id"], "law": law_name,
                        "arm": arm, "values_exact": list(map(str, value))}, separators=(",", ":"))+"\n").encode()
                    write_bytes("WORLD_%03d_%s_%s_VALUES.json.gz" % (ordinal, law_name, arm),
                                gzip.compress(packed_values, mtime=0))
                difference = [a-b for a, b in zip(values["sole_joint_Q8"], values["parent_R3"])]
                negative, positive = sum(x < 0 for x in difference), sum(x > 0 for x in difference)
                total_negative_states += negative; total_positive_states += positive
                laws_summary[law_name] = {"parent_root_exact": str(values["parent_R3"][0]),
                    "joint_root_exact": str(values["sole_joint_Q8"][0]), "root_gain_exact": str(difference[0]),
                    "positive_state_count": positive, "zero_state_count": sum(x == 0 for x in difference),
                    "negative_state_count": negative, "minimum_state_gain_exact": str(min(difference)),
                    "maximum_state_gain_exact": str(max(difference))}
            summary = {"ordinal": ordinal, "case_id": case["case_id"], "states": n,
                "source_group": case["source_group"], "cohort": case["cohort"], "stratum": case["stratum"],
                "all_cases_previously_exposed": True, "laws": laws_summary,
                "actual_expanded_action_order_failures": action_failed,
                "expanded_comparisons": len(bridge_rows), "max_parent_variable_bridge_error_exact": str(max_variable_bridge_error),
                "same_actual_non_Q_outputs_across_parents": not protected_failures,
                "actual_protected_output_failures": protected_failures, "no_candidate_selection": True}
            summaries.append(summary)
            emit("WORLD_%03d_QUALITY_SUMMARY.json" % ordinal, summary)
    need(count["new_model_forward_calls"] == 153968 and count["new_sidecar_predict_calls"] == 76984
         and count["actual_action_rows"] == 153968 and count["quality_DP_calls"] == 708
         and count["fresh_value_updates"] == 307936 and count["law_graphs_validated"] == 354,
         "entire fixed exposed177 quality workload returned")
    need(sum(r["expanded_comparisons"] for r in summaries) == 24122, "all inherited members and root comparisons evaluated")
    need(count["retained_return106_raw_bytes"] == 65282432,
         "all R3-50/candidate-50/edited-6 actual words retained losslessly")
    result = {"worlds": 177, "states": 76984, "cases": summaries,
        "all_state_law_pairs_nondecreasing": total_negative_states == 0,
        "positive_state_law_pairs": total_positive_states, "negative_state_law_pairs": total_negative_states,
        "all_expanded_actual_action_orders_passed": all(not r["actual_expanded_action_order_failures"] for r in summaries),
        "all_protected_outputs_across_parents_identical": all(r["same_actual_non_Q_outputs_across_parents"] for r in summaries),
        "actual_return_record_columns": {"parent_R3": [0, 50], "joint_parent": [50, 100], "joint_edited_q": [100, 106]},
        "unexposed_generalization_claimed": False, "Fresh6_read": False,
        "risk_CVaR_or_real_market_return_qualified": False, "native_HIA_owner_qualified": False,
        "candidate_repaired_retried_or_selected_after_quality": False}
    emit("EXPOSED177_QUALITY_RESULT.json", result)
    return result
