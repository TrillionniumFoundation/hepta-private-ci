"""Exact saved Q24 weights -> original typed heads -> one public cross combiner.

Source-only candidate core. No fit, teacher, model, flow, policy rollout, NumPy
or network. The outer admits original files, the fixed weights and their source
bindings, and owns create-only writes and final runtime/IO acceptance.
"""
import json
import math

from english_pair_math import Q24, Q32, canonical, pin, f64words, need
from english_pair_fit import quantized_critic, critic_projections
from single_cross_critic_scores import (critic_scores_single_cross, CROSS_LIMITS,
    RESPONSE_SCALE, SHIFT, NUMERATOR, DENOMINATOR, CROSS_LIMIT, FULL_MIXED_LIMIT)
from english_critic_certificates import quantization_certificate
from english384_head_export import export_head, IDENTITIES, PROVENANCE

WIDTH, COLUMNS, MAX_KEYS = 800, 4, 240
SIDE_BOUND, CONTROL_BOUND, BIAS_BOUND = 2097120, 8388480, 2097120
SLOTS, SIDES = ("emit", "left", "right", "abstain"), ("left", "right")


class ReadOnlyColumns:
    """Only the existing quantizer's three slice/column operations."""
    def __init__(self, rows):
        self.rows = tuple(tuple(row) for row in rows)

    def __len__(self):
        return len(self.rows)

    def __iter__(self):
        return iter(self.rows)

    def __getitem__(self, key):
        if type(key) is int:
            return self.rows[key]
        need(type(key) is tuple and len(key) == 2, "column-view key")
        part, column = key
        need(type(part) is slice and part.step is None
             and (part.start, part.stop) in ((0, 384), (384, 768), (768, 800))
             and type(column) is int and 0 <= column < 4,
             "only original side/control slices")
        return tuple(row[column] for row in self.rows[part])


def save_head_part(name, raw, persist, state):
    need(type(raw) is bytes and len(state["artifacts"]) < 24,
         "bounded original typed-export member")
    receipt = dict(pin(raw), name=name)
    state["write_intent"] = receipt
    actual = persist(name, raw)
    need(actual == receipt, "original named complete writer receipt")
    state["artifacts"][name] = receipt
    state["write_intent"] = None
    return receipt


def admit_codes(weights, biases, state):
    need(type(weights) is list and len(weights) == WIDTH
         and all(type(row) is list and len(row) == COLUMNS for row in weights)
         and type(biases) is list and len(biases) == COLUMNS,
         "full800-by4 plus4 exact Q24 codes")
    need(all(type(x) is int and abs(x) <= Q24
             for row in weights for x in row)
         and all(type(x) is int and abs(x) <= BIAS_BOUND for x in biases),
         "bounded integer coefficients, no booleans")
    rows = []
    for action in range(COLUMNS):
        side_squares = [sum(weights[i][action] ** 2 for i in range(lo, hi))
                        for lo, hi in ((0, 384), (384, 768))]
        control_l1 = sum(abs(weights[i][action]) for i in range(768, 800))
        need(all(z <= SIDE_BOUND ** 2 for z in side_squares)
             and control_l1 <= CONTROL_BOUND and abs(biases[action]) <= BIAS_BOUND,
             "original inner product C, exact integer inequalities")
        rows.append({"action": action, "side_squared_codes": side_squares,
                     "control_l1_codes": control_l1, "bias_abs_code": abs(biases[action])})
    floats = [[code / Q24 for code in row] for row in weights]
    bias_floats = [code / Q24 for code in biases]
    for codes, values in zip(weights + [biases], floats + [bias_floats]):
        for code, value in zip(codes, values):
            need(math.isfinite(value), "finite exact dyadic master")
            n, d = value.as_integer_ratio()
            need(n * Q24 == code * d, "F64 master exactly equals supplied p/Q")
    state["parameter_admission"] = {
        "complete": True, "parameter_words": 3204, "denominator": Q24,
        "all_integer_C_checks": rows,
        "side_radius_codes": SIDE_BOUND, "control_l1_codes": CONTROL_BOUND,
        "bias_radius_codes": BIAS_BOUND, "F64_conversion_error": ["0", "1"],
        "zero_code_master_convention": "positive zero generated from integer p/Q",
        "exact_master_f64_le": [f64words(row) for row in floats],
        "bias_master_f64_le": f64words(bias_floats),
        "no_fit_or_projection_performed": True}
    return ReadOnlyColumns(floats), tuple(bias_floats)


def admit_rows(rows, expected_keys):
    need(type(expected_keys) is int and expected_keys == 88
         and type(rows) is list and len(rows) == expected_keys,
         "exact Root-bound reachable key count")
    seen, audit_ids = set(), set()
    for row in rows:
        need(type(row) is dict and set(row) == {
            "canonical_public_key", "query_input_q24", "legal",
            "target_native_slot", "audit_key_id"}, "explicit admitted public row")
        x, legal, action = row["query_input_q24"], row["legal"], row["target_native_slot"]
        need(type(x) is list and len(x) == WIDTH
             and all(type(v) is int and abs(v) <= Q24 for v in x)
             and type(legal) is list and len(legal) == 4
             and all(type(v) is bool for v in legal) and legal[3]
             and type(action) is int and 0 <= action < 4 and legal[action],
             "original full800/native legal4/any legal target slot")
        key = canonical({"schema": "hepta.fit64.queried-native-slot-table.v1",
                         "query_input_q24": x, "legal": legal}).decode("ascii")
        need(row["canonical_public_key"] == key and key not in seen,
             "full exact canonical identity, not audit number")
        audit_id = row["audit_key_id"]
        need(type(audit_id) is int and 0 <= audit_id < 240 and audit_id not in audit_ids,
             "bounded unique original-registry audit id")
        seen.add(key)
        audit_ids.add(audit_id)


def run_exact_parameters(weights, biases, rows, *, expected_keys, source_binding,
                         identities, provenance, persist, tick, state):
    need(type(state) is dict and not state, "fresh caller-owned failure prefix")
    state.update(schema="hepta.fit64.single-cross-q24-parameter-readout.v1",
        complete=False, stage="admission", first_error=None, write_intent=None,
        artifacts={}, export_rows=[], quantizer_attempts=0, quantizer_returns=0,
        certificate_attempts=0, certificate_returns=0, export_attempts=0,
        export_returns=0, complete_export_groups=0, readout=None,
        extended_parameter_checks_passed=False, new_fits=0, constraint_projection_calls=0,
        cross_attempts=0, cross_returns=0, original_additive_reader_class=False,
        base_parameters_checked_in_original_C=False, new_reader_fee_admission=False,
        new_encoder_calls=0, new_teacher_calls=0, new_flow_calls=0,
        new_policy_rollouts=0, old_P_estimator_steps=0, belief_updates=0,
        Rust_or_Cell_execution=0, NumPy_imports=0, production_adopted=False)
    try:
        tick()
        need(type(source_binding) is dict and source_binding,
             "outer-admitted fixed source and weight identities")
        need(type(identities) is dict and set(identities) == set(IDENTITIES)
             and type(provenance) is dict and set(provenance) == set(PROVENANCE),
             "original typed identity/provenance shape")
        admit_rows(rows, expected_keys)
        W, B = admit_codes(weights, biases, state)
        state["base_parameters_checked_in_original_C"] = True
        state["stage"] = "original_quantizer"
        state["quantizer_attempts"] = 1
        model = quantized_critic(W, B)
        state["quantizer_returns"] = 1
        for action in range(4):
            need(model["heads_q24"][action] == [
                [weights[i][action] for i in range(0, 384)],
                [weights[i][action] for i in range(384, 768)]]
                and model["control"][action] == {
                    "weights_q24": [weights[i][action] for i in range(768, 800)],
                    "bias_q24": biases[action]},
                "original F64-to-Q24 quantizer returns every supplied integer code")
        state["certificate_attempts"] = 1
        certificate = quantization_certificate(W, B, model)
        state["certificate_returns"] = 1
        need(len(certificate["actions"]) == 4 and all(
             row["coefficient_l1_error"] == ["0", "1"] for row in certificate["actions"]),
             "zero coefficient quantization error for actual p/Q master")
        state["quantization_certificate"] = certificate
        state["zero_parameter_error_transfers_exact_heads"] = True
        state["old_affine_certificate_is_not_a_general_cross_error_bound"] = True
        state["stage"] = "typed_exports"
        for action, action_name in enumerate(SLOTS):
            for side, side_name in enumerate(SIDES):
                tick()
                row = {"action": action, "side": side, "generated": False,
                       "master_saved": False, "head_saved": False, "receipt_saved": False}
                state["export_rows"].append(row)
                master = {"schema": "hepta.english384.linear-master.v1",
                    "role": "critic-" + action_name + "-" + side_name,
                    "weights_f64_le": f64words(W[side*384:(side+1)*384, action]),
                    "bias_f64_le": "0000000000000000", "provenance": dict(provenance)}
                state["export_attempts"] += 1
                raw, evidence = export_head(master, identities,
                    "english-risk-fixed-" + action_name + "-" + side_name)
                state["export_returns"] += 1
                row["generated"] = True
                decoded, receipt = json.loads(raw), json.loads(evidence)
                need(decoded["query_q24"] == decoded["key_q24"] == [0] * 384
                     and decoded["value_q24"] == decoded["local_q24"]
                         == model["heads_q24"][action][side]
                     and decoded["bias_q24"] == 0
                     and decoded["modality"] == "text" and decoded["attention"] == "causal"
                     and all(decoded[name] == identities[name] for name in IDENTITIES),
                     "executed typed head has exactly the original parameterization")
                master_raw = canonical(master)
                need(receipt["master"] == pin(master_raw) and receipt["head"] == pin(raw)
                     and all(v["numerator"] == "0" for v in receipt["weight_errors"])
                     and receipt["bias_error"]["numerator"] == "0",
                     "exact zero-error master/head receipt")
                name = "CRITIC_" + action_name + "_" + side_name
                row["master"] = save_head_part(name+"_MASTER.json", master_raw, persist, state)
                row["master_saved"] = True
                row["head"] = save_head_part(name+"_HEAD.json", raw, persist, state)
                row["head_saved"] = True
                row["receipt"] = save_head_part(name+"_EXPORT.json", evidence, persist, state)
                row["receipt_saved"] = True
                model["heads_q24"][action][side] = list(decoded["value_q24"])
                state["complete_export_groups"] += 1
        need(state["complete_export_groups"] == state["export_attempts"]
             == state["export_returns"] == 8 and len(state["artifacts"]) == 24,
             "all8 complete typed groups and24 retained raw artifacts")
        state["critic_q24"] = model
        state["single_cross_constants"] = {
            "response_scale": RESPONSE_SCALE, "shift_q24": SHIFT,
            "inner_numerator": NUMERATOR, "signed_numerator": -NUMERATOR,
            "denominator": DENOMINATOR,
            "correction_abs_bound": CROSS_LIMIT, "mixed_abs_bound": FULL_MIXED_LIMIT,
            "mixed_guard_basis": "full head clip plus unshrunk control bound5Q/8"}
        need(RESPONSE_SCALE == 256 and SHIFT == 8192
             and NUMERATOR == 7 and DENOMINATOR == 131072,
             "one fixed scaled successor, no fit or scale search")
        state["source_binding"] = source_binding
        state["stage"] = "single_cross_integer_reader"
        readout = {"complete": False, "rows": [], "work": {},
                   "score_words": 0, "matching_keys": 0, "mismatch_keys": []}
        state["readout"] = readout
        for index, item in enumerate(rows):
            tick()
            x = item["query_input_q24"]
            row = {"index": index, "audit_key_id": item["audit_key_id"],
                   "canonical_key_sha256": pin(item["canonical_public_key"].encode("ascii"))["sha256"],
                   "desired_slot": item["target_native_slot"], "complete": False,
                   "head_projections_returned": False, "control_returned": False,
                   "cross_reader_returned": False, "cross": {}}
            readout["rows"].append(row)
            projections = critic_projections(model, [x[:384], x[384:768]], readout["work"])
            row["head_projections_returned"] = True
            state["cross_attempts"] += 1
            scores = critic_scores_single_cross(model, projections, x[768:800],
                                                readout["work"], trace=row["cross"])
            state["cross_returns"] += 1
            row["control_returned"] = row["cross_reader_returned"] = True
            need(row["cross"]["complete"] is True
                 and row["cross"]["returned_score_words"] == 4,
                 "same actual cross invocation has complete trace")
            need(all(type(v) is int and abs(v) <= 4*Q32 and v % (1 << 14) == 0
                     for v in scores), "original Q32 clip/scale lattice")
            legal = item["legal"]
            maximum = max(scores[a] for a in range(4) if legal[a])
            ties = [a for a in range(4) if legal[a] and scores[a] == maximum]
            selected = ties[0] if len(ties) == 1 else 3
            match = selected == item["target_native_slot"]
            row.update(projections_q24=projections, scores_q32=scores,
                       selected=selected, ties=ties, matches=match, complete=True)
            readout["score_words"] += 4
            readout["matching_keys"] += int(match)
            if not match:
                readout["mismatch_keys"].append(item["audit_key_id"])
        k, work = expected_keys, readout["work"]
        need(len(readout["rows"]) == k and readout["score_words"] == 4*k
             and work["head_attempts"] == work["head_returns"] == work["attention_pairs"] == 8*k
             and work["projection_multiplies"] == 12288*k
             and work["control_multiplies"] == 128*k and work["control_returns"] == 4*k,
             "complete fixed-key original head/control work ledger")
        need(state["cross_attempts"] == state["cross_returns"] == k
             and all(work.get(name, 0) == limit for name, limit in CROSS_LIMITS.items()),
             "one actual bounded cross combiner per required key")
        all_match = readout["matching_keys"] == k
        readout.update(complete=True, all_selected_slots_match=all_match,
                       saved_nominal_graph_slot_table_reproduced=all_match,
                       operational_transfer_requires_final_wrapper_and_H_acceptance=True,
                       same_fee_clock_requires_extended_service_admission=True,
                       original_additive_reader_class=False,
                       raw_query_score_identity_claimed=False,
                       critic_value_calibration_claimed=False)
        state["stage"] = "readout_complete"
        state["extended_parameter_checks_passed"] = all_match
        state["complete"] = True
        return state
    except BaseException as exc:
        if state["first_error"] is None:
            state["first_error"] = {"type": type(exc).__name__,
                                   "message": str(exc)[:2000], "stage": state["stage"]}
        raise
