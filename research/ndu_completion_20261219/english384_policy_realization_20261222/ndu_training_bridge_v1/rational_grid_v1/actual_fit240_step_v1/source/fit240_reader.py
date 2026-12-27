"""Original typed exporter and Reader; the selector here is a pure public-mask adapter."""
from actor_reader import exports
from english_pair_fit import quantized_critic, critic_projections, critic_scores
from fit240_exact import Q
from fit240_inputs import canonical, parse


class Columns:
    def __init__(self, values):
        self.values = values

    def __getitem__(self, key):
        span, action = key
        if type(span) is not slice or type(action) is not int or not 0 <= action < 4:
            raise ValueError("original_quantizer_column_access")
        return self.values[action][span]


def native_exports(integer_columns, identity, provenance, save, tick, out):
    values = [[p / Q for p in column] for column in integer_columns]
    for pcolumn, fcolumn in zip(integer_columns, values):
        for p, value in zip(pcolumn, fcolumn):
            numerator, denominator = value.as_integer_ratio()
            if numerator * Q != p * denominator:
                raise ValueError("exact_p_over_Q_F64")
    out.update(model_quantizer_attempts=1, model_quantizer_returns=0,
               original_quantized_words=0, typed={})
    model = quantized_critic(Columns(values), [column[800] for column in values])
    out["model_quantizer_returns"] = 1
    out["last_returned_model"] = parse(canonical(model))
    out["original_quantized_words"] = 3204
    for a, column in enumerate(integer_columns):
        if (model["heads_q24"][a] != [column[:384], column[384:768]]
                or model["control"][a] != {
                    "weights_q24": column[768:800], "bias_q24": column[800]}):
            raise ValueError("original_quantizer_exact_integer_identity")
    model = exports(values, model, identity, provenance, save, tick, out["typed"])
    out["exporter_quantized_words"] = 8 * 385
    return model


def public_selected(scores, legal):
    """Original comparison rule, without fabricating or validating owner state."""
    if (len(scores) != 4 or len(legal) != 4
            or any(type(v) is not bool for v in legal) or not legal[3]):
        raise ValueError("public_selector_input")
    available = [i for i, enabled in enumerate(legal) if enabled]
    highest = max(scores[i] for i in available)
    ties = [i for i in available if scores[i] == highest]
    return (ties[0] if len(ties) == 1 else 3), ties


def native_readout(model, rows, affine, tick, out):
    arithmetic = {}
    out.update(complete=False, row_attempts=0, returned_projection_rows=0,
               returned_score_rows=0, selector_calls=0, matches=0, mismatches=0,
               rows=[], arithmetic=arithmetic, owner_check_state_calls=0,
               actor_rollouts=0, graph_transitions=0, flow_calls=0,
               selector_scope="exact pure integer rule over retained public mask")
    for index, (row, dots) in enumerate(zip(rows, affine)):
        tick()
        out["row_attempts"] += 1
        current = {"index": index, "public_key_sha256": row["key_sha256"],
                   "legal": row["legal"], "target": row["target"],
                   "status": "reader_pending"}
        out["rows"].append(current)
        projections = critic_projections(
            model, [row["x"][:384], row["x"][384:768]], arithmetic)
        out["returned_projection_rows"] += 1
        current["projection_q24"] = projections
        scores = critic_scores(model, projections, row["x"][768:], arithmetic)
        out["returned_score_rows"] += 1
        current.update(scores_q32=scores, status="returned_scores")
        selected, ties = public_selected(scores, row["legal"])
        out["selector_calls"] += 1
        current.update(selected=selected, top_ties=ties,
                       matches=selected == row["target"],
                       baseline_scores_q32=row["baseline_scores_q32"])
        rounding = []
        for a in range(4):
            if scores[a] % 16384:
                raise ValueError("original_Q24_to_Q32_scale")
            error = (scores[a] // 16384) * Q - dots[a]
            passed = 2 * abs(error) <= 3 * Q
            rounding.append({"action": a, "error_numerator": str(error),
                             "denominator": str(Q), "three_RNE_bound_passed": passed})
        current["rounding"] = rounding
        if not all(value["three_RNE_bound_passed"] for value in rounding):
            raise ValueError("actual_integer_three_RNE_bound")
        current["status"] = "complete"
        out["matches" if current["matches"] else "mismatches"] += 1
    expected = {"head_attempts": 1920, "head_returns": 1920,
                "projection_multiplies": 2949120, "attention_pairs": 1920,
                "control_multiplies": 30720, "control_returns": 960,
                "critic_value_clips": 0}
    if any(arithmetic.get(k, 0) != v for k, v in expected.items()):
        raise ValueError("actual_240_reader_counts")
    if (len(out["rows"]) != 240 or out["selector_calls"] != 240
            or out["returned_projection_rows"] != 240
            or out["returned_score_rows"] != 240):
        raise ValueError("complete_240_native_rows")
    out.update(complete=True, same_selected_full_table=out["matches"] == 240,
               real_NDU_or_risk_evaluation_performed=False,
               same_slot_operational_equivalence_is_conditional=True)
    return out["matches"] == 240
