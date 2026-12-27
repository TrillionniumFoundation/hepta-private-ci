"""Original eight typed exports and original 240 Reader/selector calls."""
import json
from english384_head_export import export_head
from english_pair_math import Q24, canonical, f64words, need
from english_pair_fit import critic_projections, critic_scores
from common_clock_reference import meter, selected_action

ACTION_NAMES = ("emit", "left", "right", "abstain")
SIDE_NAMES = ("left", "right")


def exports(columns, model, identity, provenance, save, tick, out):
    out.update(attempts=0, returns=0, persisted_triplets=0, rows=[])
    decoded = [[None, None] for _ in range(4)]
    for action, name in enumerate(ACTION_NAMES):
        for side, side_name in enumerate(SIDE_NAMES):
            tick()
            base = "CRITIC_" + name + "_" + side_name
            master = {"schema": "hepta.english384.linear-master.v1",
                      "role": "critic-" + name + "-" + side_name,
                      "weights_f64_le": f64words(columns[action][side*384:(side+1)*384]),
                      "bias_f64_le": "0000000000000000", "provenance": provenance}
            master_pin = save(base + "_MASTER.json", master)
            out["attempts"] += 1
            head_raw, evidence_raw = export_head(master, identity, "english-" + name + "-" + side_name)
            out["returns"] += 1
            head_pin = save(base + "_HEAD.json", head_raw)
            evidence_pin = save(base + "_EXPORT.json", evidence_raw)
            actual = json.loads(head_raw)
            need(actual["value_q24"] == model["heads_q24"][action][side]
                 and actual["local_q24"] == actual["value_q24"]
                 and actual["query_q24"] == actual["key_q24"] == [0] * 384
                 and actual["bias_q24"] == 0, "actual typed head equals native coefficients")
            decoded[action][side] = actual["value_q24"]
            out["persisted_triplets"] += 1
            out["rows"].append({"action": action, "side": side, "master": master_pin,
                                "head": head_pin, "export": evidence_pin})
    model["heads_q24"] = decoded
    model.update(schema="hepta.english-pair.critic-q24.v1",
                 input_layout="two full384 plus original 32 public controls",
                 score_semantics="ranking_logits_not_calibrated_NDU_values",
                 construction_provenance=provenance)
    save("CRITIC_Q24.json", model)
    return model


def read_all(model, rows, scale, tick, out):
    work, selector_work = {}, meter()
    out.update(complete=False, matches=0, mismatches=0, rows=[],
               arithmetic=work, selector_work=selector_work,
               actor_rollouts=0, oracle_calls=0, flow_calls=0)
    denominators = list(map(int, scale["ideal_affine_tick_denominators"]))
    for index, row in enumerate(rows):
        tick()
        x, legal = row["x"], row["legal"]
        before_clips = work.get("critic_value_clips", 0)
        projections = critic_projections(model, [x[:384], x[384:768]], work)
        q32 = critic_scores(model, projections, x[768:], work)
        state = dict(row["state"])
        state.update(history=tuple(state["history"]), true_p=tuple(state["true_p"]),
                     p_hat=tuple(state["p_hat"]), p_table=row["p_table"],
                     pending=None, scores=tuple(q32),
                     select_scope="root" if not state["history"] else "child")
        # Future P entries are retained audit data solely for the original state
        # validator. They never enter logits, feature vectors, or comparison.
        actual_mask = ([True] * 4 if not state["history"] else
                       [True, 0 not in state["history"], 1 not in state["history"], True])
        need(actual_mask == legal, "original selector has the exact physical menu")
        selected = selected_action(selector_work, state)
        highest = max(q32[a] for a in range(4) if legal[a])
        ties = [a for a in range(4) if legal[a] and q32[a] == highest]
        need(selected == (ties[0] if len(ties) == 1 else 3), "original tie-to-3 rule")
        target = row["target"]
        match = selected == target
        out["matches" if match else "mismatches"] += 1
        clips = work.get("critic_value_clips", 0) - before_clips
        cert = []
        sum_abs = sum(abs(v) for v in x)
        for a in range(4):
            need(q32[a] % 16384 == 0, "original Q24 to scaled Q32 conversion")
            ticks = q32[a] // 16384
            numerator = int(scale["ideal_affine_tick_numerators"][index][a])
            error = ticks * denominators[a] - numerator
            ok = 2 * Q24 * abs(error) <= (sum_abs + 4 * Q24) * denominators[a]
            cert.append({"error_numerator": str(error), "denominator": str(denominators[a]),
                         "within_coefficient_plus_three_RNE_bound": ok})
        out["rows"].append({"index": index, "gid_audit_only": row["gid"],
                            "public_key_sha256": row["key_sha256"],
                            "legal": legal, "target": target, "selected": selected,
                            "projection_q24": projections, "scores_q32": q32,
                            "top_ties": ties, "matches": match, "clip_events": clips,
                            "target_margin_q32": q32[target] - max(q32[a] for a in range(4)
                                if legal[a] and a != target), "rounding": cert})
        need(clips == 0 and all(c["within_coefficient_plus_three_RNE_bound"] for c in cert),
             "actual native rounding/clip certificate")
    expected = {"head_attempts": 1920, "head_returns": 1920,
                "projection_multiplies": 2949120, "attention_pairs": 1920,
                "control_multiplies": 30720, "control_returns": 960,
                "critic_value_clips": 0}
    need(all(work.get(k, 0) == v for k, v in expected.items()), "complete actual Reader counts")
    need(selector_work["selectors"] == 240 and selector_work["flow_calls"] == 0
         and selector_work["transitions"] == 0, "selector-only replay")
    out["complete"] = True
    out["all_targets_realized"] = out["matches"] == 240
    return out["all_targets_realized"]
