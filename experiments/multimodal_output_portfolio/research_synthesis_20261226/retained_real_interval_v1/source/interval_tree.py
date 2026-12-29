"""Exact real recursion for the fixed four saved scalar trees only."""
from fractions import Fraction as Q
from exact_core import Engine, Interval, Refused, I_LO, I_HI, point
from retained_input import PATHS, EMIT_WORD, word_q

# Fixed before new interval evaluation; no width/degree/domain retries.
RADII = {"deep_cubic": Q(1, 1 << 42), "deep_action_ce": Q(1, 1 << 40),
         "root_cubic": Q(1, 1 << 38), "root_action_ce": Q(1, 1 << 36),
         "context_ce": Q(1, 1 << 34)}
ROOT_WIDTH = Q(1, 1 << 30)
GAIN_MARGIN = Q(1, 1 << 24)
EXPECTED = {"input_admission": 1, "retained_real_tree": 4, "emit_exact": 168,
            "law_box_gate": 80, "tanh_squared": 80, "exp_enclosure": 536,
            "cubic_certificate": 80, "saved_log_mass": 40,
            "ce_certificate": 44, "gain_interval": 3}


def evaluate_tree(table, audit):
    engine = Engine(audit)
    values = {}
    node_certificates = []
    for path in reversed(PATHS):
        node = table["nodes"][path]
        row_values = []
        for row in range(2):
            gross, fee = node["gross"][row], word_q(EMIT_WORD)
            emit = audit.call("emit_exact", {"path": path, "row": row, "gross": gross,
                "actual_emit_fee": fee}, lambda g=gross, f=fee: point(g-f))
            if len(path) == 2:
                value = emit
                node_certificates.append({"path": path, "row": row, "forced_emit": True,
                                          "value": value})
            else:
                action_values = [emit]
                for action in (1, 2):
                    sr = node["steps"][action, row]
                    children = (values[path + ((action, -1),)][row],
                                values[path + ((action, 1),)][row])
                    radius = RADII["root_cubic" if path == () else "deep_cubic"]
                    action_values.append(engine.c0(sr["weights"], sr["increments"], children,
                        sr["fee"], sr["hint"], radius))
                mass = engine.mass(node["logs"][row])
                radius = RADII["root_action_ce" if path == () else "deep_action_ce"]
                value = engine.ce(tuple(action_values), table["hints"][path][row], radius,
                                  log_weights=node["logs"][row])
                node_certificates.append({"path": path, "row": row, "forced_emit": False,
                    "action_values": tuple(action_values), "saved_log_mass": mass,
                    "value": value})
            if value.lo < I_LO or value.hi > I_HI:
                raise Refused("Complete pre-entry node certificate outside common box")
            row_values.append(value)
        values[path] = tuple(row_values)
    context_values = tuple(Interval(values[()][i].lo-table["fixed_fees"][i],
                                    values[()][i].hi-table["fixed_fees"][i]) for i in range(2))
    root = engine.ce(context_values, table["root_hint"], RADII["context_ce"],
                     rational_weights=(Q(1, 2), Q(1, 2)))
    if root.width > ROOT_WIDTH:
        raise Refused("Preregistered final root width exceeded")
    return {"index": table["index"], "identities": table["identities"],
        "root_uniform_real_ce": root, "context_values": context_values,
        "root_fee_words_as_exact_rationals": table["fixed_fees"],
        "node_certificates": tuple(node_certificates),
        "exact_law_checks_in_this_tree": 20,
        "node_mass_semantics": "exp(saved log-policy word), without normalization",
        "root_semantics": "two exact rational masses 1/2,1/2",
        "absolute_value_not_claimed_equal_to_unknown_saved_root_log_constant": True}


def evaluate_all(tables, audit):
    if len(tables) != 4:
        raise Refused("Exactly base and all three fixed endpoints")
    roots = []
    for table in tables:
        result = audit.call("retained_real_tree", {"index": table["index"],
            "identities": table["identities"]}, lambda t=table: evaluate_tree(t, audit))
        roots.append(result)
        audit.flush("COMPLETE_REAL_TREE_%d" % table["index"])
    gains = []
    base = roots[0]["root_uniform_real_ce"]
    for index in range(1, 4):
        target = roots[index]["root_uniform_real_ce"]
        def difference(t=target, i=index):
            interval = Interval(t.lo-base.hi, t.hi-base.lo)
            return {"index": i, "gain": interval, "strictly_positive_proved": interval.lo > 0,
                    "strict_margin": GAIN_MARGIN,
                    "gain_above_strict_margin_proved": interval.lo > GAIN_MARGIN,
                    "same_gain_for_any_common_equal_root_log_mass": True}
        gains.append(audit.call("gain_interval", {"index": index,
                            "base": base, "endpoint": target}, difference))
    counts = audit.counts()
    actual = {k: v["returned_recorded"] for k, v in counts["calls"].items()}
    if actual != EXPECTED or counts["records"] != 2152 or any(v["requested"] != v["attempted"] or
        v["attempted"] != v["returned"] or v["returned"] != v["returned_recorded"] or v["exceptions"]
        for v in counts["calls"].values()):
        raise Refused("Fixed complete interval operation matrix differs")
    audit.check()
    return {"schema": "ndu.saved-reference.rational-result.v1", "technical_passed": True,
        "roots": tuple(roots), "gains": tuple(gains), "expected_calls": EXPECTED,
        "total_returned_calls": sum(actual.values()),
        "all_three_positive": all(x["strictly_positive_proved"] for x in gains),
        "all_three_above_original_margin": all(x["gain_above_strict_margin_proved"] for x in gains),
        "original_menu_unchanged": tables[0]["original_menu_unchanged"],
        "original_menu_reselection": False, "new_native_model_tree_targets": 0,
        "whole_generation_IEEE_enclosure": False, "hard_quality_gain": False,
        "authority": "DENY_ALL"}
