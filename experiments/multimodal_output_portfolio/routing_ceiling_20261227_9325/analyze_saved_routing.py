"""Read saved development tables and source bytes; never execute a model.

Dominance uses exact saved rational hard scores and exact fee differences.
Decimal CE values are high-precision approximations, not outward intervals.
"""
import ast
from decimal import Decimal, localcontext
from fractions import Fraction
import hashlib
import json
from pathlib import Path


HERE = Path(__file__).resolve().parent
TABLES = HERE.parent / "supervised_joint_once_20261227_9325" / "original"


def identity(data):
    return {
        "bytes": len(data),
        "sha256": hashlib.sha256(data).hexdigest(),
        "git_blob_sha1": hashlib.sha1(
            b"blob " + str(len(data)).encode() + b"\0" + data
        ).hexdigest(),
    }


def assignments(source):
    answer = {}
    for node in ast.parse(source).body:
        if isinstance(node, ast.Assign):
            for target in node.targets:
                if isinstance(target, ast.Name):
                    answer[target.id] = node.value
    return answer


def decimal_fraction(value):
    return Decimal(value.numerator) / Decimal(value.denominator)


def ce(values, eta):
    # Uniform, exactly normalized context law; saved binary64 payoff words.
    converted = [Decimal.from_float(x) if isinstance(x, float) else x for x in values]
    maximum = max(-eta * x for x in converted)
    moment = sum((-eta * x - maximum).exp() for x in converted) / len(converted)
    return -(maximum + moment.ln()) / eta


def main():
    manifest = json.loads((HERE / "SOURCE_INPUTS.json").read_text())
    admitted = []
    for item in manifest["sources"]:
        raw = (HERE / item["file"]).read_bytes()
        observed = identity(raw)
        assert observed["bytes"] == item["bytes"]
        assert observed["sha256"] == item["sha256"]
        assert observed["git_blob_sha1"] == item["expected_git_blob_sha1"]
        admitted.append({**item, "verified": True})
    fee_source = (HERE / "source_evidence/mm4_fees.py").read_text()
    original_source = (HERE / "source_evidence/natural400_objective_adaptive_actor_native.py").read_text()
    fee = assignments(fee_source)
    original = assignments(original_source)
    price_call = fee["PRICE"]
    assert isinstance(price_call, ast.Call) and isinstance(price_call.func, ast.Name)
    assert price_call.func.id == "F" and len(price_call.args) == 2
    price = Fraction(*(ast.literal_eval(x) for x in price_call.args))
    assert price == Fraction(1, 2000)
    assert ast.literal_eval(fee["CRITIC_UNITS"]) == 1
    assert ast.literal_eval(fee["MODAL_UNITS"]) == (1, 1, 1, 1)
    eta = Decimal.from_float(ast.literal_eval(original["ETA"]))
    assert eta == 4
    # Audited frozen per_row source: current is the original F64 18*PRICE word.
    current = Fraction.from_float(18 * float(price))
    # Both routed alternatives pay critic; all common terms cancel exactly.
    paid_extra_over_routed_stop = current + 2 * price
    result = {
        "schema": "ndu.saved-development-routing-ceiling.v1",
        "source_admission": admitted,
        "script": identity(Path(__file__).read_bytes()),
        "eta": str(eta), "critic_fee_exact": str(price),
        "refine_fee_original_F64_exact": str(current),
        "paid_extra_over_routed_stop_exact": str(paid_extra_over_routed_stop),
        "decimal_precision": 80, "outward_interval_claim": False,
        "scope": {
            "already_exposed_two_development_contexts": True,
            "frozen_output_tables_and_prices_only": True,
            "perfect_context_router_uses_targets_for_upper_bound_only": True,
            "deployable_target_reading_policy_claim": False,
            "upper_bound_for_future_outputs_or_new_windows": False,
            "upper_bound_for_all_recursive_NDU_drivers": False,
            "new_model_native_codec_target_optimizer_calls": 0,
            "source_imports_or_execution": 0,
        },
        "endpoints": [],
    }
    with localcontext() as context:
        context.prec = 80
        price_dec = decimal_fraction(price)
        for name in ("HARD_BEFORE.json", "HARD_AFTER.json"):
            raw = (TABLES / name).read_bytes()
            data = json.loads(raw)
            rows = data["rows"]
            assert len(rows) == 2
            endpoint = {"table": name, "input": identity(raw), "rows": []}
            exact_static_less_common = []
            for index, row in enumerate(rows):
                assert len(row["static_values"]) == 16
                bundles = {tuple(x["key"]): x for x in row["hard_bundles"]}
                expected = {("static", mask) for mask in range(16)}
                expected |= {("paid", mode, sign) for mode in range(4) for sign in (-1, 1)}
                assert set(bundles) == expected and len(row["hard_bundles"]) == 24
                for bundle in bundles.values():
                    modal = [Fraction(x) for x in bundle["per_modality_exact"]]
                    assert all(0 <= x <= 1 for x in modal)
                    assert Fraction(bundle["joint_exact"]) == sum(modal) / 8 + min(modal) / 2
                stop = Fraction(bundles["static", 15]["joint_exact"])
                exact_static_less_common.append([
                    Fraction(bundles["static", mask]["joint_exact"])
                    - price * mask.bit_count() for mask in range(16)
                ])
                paid_rows = []
                for key in sorted(expected):
                    if key[0] != "paid":
                        continue
                    gain = Fraction(bundles[key]["joint_exact"]) - stop
                    margin = paid_extra_over_routed_stop - gain
                    assert margin > 0
                    paid_rows.append({
                        "key": key, "gross_gain_exact": str(gain),
                        "gross_gain": float(gain),
                        "routed_stop_net_advantage_exact": str(margin),
                        "routed_stop_net_advantage": float(margin),
                    })
                assert max(row["action_values"][1:]) < row["action_values"][0]
                endpoint["rows"].append({
                    "index": index, "row_identity": row["row_identity"],
                    "all_eight_paid_leaves_net_dominated_by_stop": True,
                    "min_exact_dominance_margin": str(min(Fraction(x["routed_stop_net_advantage_exact"]) for x in paid_rows)),
                    "max_paid_gross_gain": max(x["gross_gain"] for x in paid_rows),
                    "paid_leaves": paid_rows,
                    "saved_recursive_action_values_also_below_stop": True,
                    "saved_stop_probability": row["routing_policy"][0],
                })
            statics = [ce([row["static_values"][m] for row in rows], eta) for m in range(16)]
            discrepancy = max(abs(float(v) - old) for v, old in zip(statics, data["constant_static_values"]))
            assert discrepancy < 4e-15
            best = max(range(16), key=lambda m: (statics[m], -m))
            assert best == data["best_static_development_diagnostic"]
            masks = [max(range(16), key=lambda m: (row["static_values"][m], -m)) for row in rows]
            oracle = ce([row["static_values"][m] for row, m in zip(rows, masks)], eta)
            routed_stop = ce([Decimal.from_float(row["static_values"][15]) - price_dec for row in rows], eta)
            endpoint.update({
                "constant_static_CE_decimal": [str(x) for x in statics],
                "max_CE_recompute_discrepancy_from_saved_F64": discrepancy,
                "best_constant_mask": best, "best_constant_CE": float(statics[best]),
                "perfect_context_static_masks": masks,
                "perfect_context_static_CE": float(oracle),
                "perfect_context_extra_constant_fee_ceiling": float(oracle - statics[best]),
                "critic_fee_exceeds_perfect_context_static_edge": price_dec > oracle - statics[best],
                "perfect_context_static_CE_after_critic_fee": float(oracle - price_dec),
                "routed_five_action_external_CE_upper": float(routed_stop),
                "routed_five_action_external_CE_upper_decimal": str(routed_stop),
                "actual_saved_external_CE": data["external_CE"],
                "actual_to_routed_stop_upper_gap": float(routed_stop - Decimal.from_float(data["external_CE"])),
                "best_constant_minus_routed_stop_upper": float(statics[best] - routed_stop),
                "every_paid_fee_minus_gross_gain_positive_exact": True,
            })
            if name == "HARD_AFTER.json":
                exact_masks = [max(range(16), key=lambda m: (values[m], -m))
                               for values in exact_static_less_common]
                exact_gains = [values[m] - values[11]
                               for values, m in zip(exact_static_less_common, exact_masks)]
                assert exact_masks == [10, 11]
                assert exact_gains == [price, Fraction(0)]
                endpoint["exact_after_static_router_proof"] = {
                    "oracle_masks": exact_masks,
                    "oracle_row_gains_over_fixed_mask11_exact": [str(x) for x in exact_gains],
                    "positive_probability_both_contexts": True,
                    "strict_CE_monotonicity_and_cash_translation": True,
                    "oracle_edge_over_fixed_mask11_strictly_less_than_critic_fee": True,
                    "does_not_require_Decimal_or_best_constant_selection": True,
                    "valid_for_every_positive_entropic_eta": True,
                    "proof": "The gain vector is exactly (P,0), strictly between 0 and (P,P) in a positive-probability coordinate. Cash translation and strict monotonicity give 0 < CE(v+(P,0))-CE(v) < P. Thus oracle minus P is strictly below the feasible fixed mask11.",
                }
            result["endpoints"].append(endpoint)
    result["passed"] = True
    (HERE / "RESULT.json").write_text(json.dumps(result, indent=2, sort_keys=True) + "\n")
    print(json.dumps({"passed": True, "endpoints": [
        {k: e[k] for k in ("table", "best_constant_CE", "perfect_context_static_CE", "perfect_context_extra_constant_fee_ceiling", "routed_five_action_external_CE_upper", "actual_saved_external_CE")}
        for e in result["endpoints"]
    ]}))


if __name__ == "__main__":
    main()
