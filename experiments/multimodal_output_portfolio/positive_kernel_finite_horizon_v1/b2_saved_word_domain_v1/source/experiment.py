"""One fixed saved-word/domain audit. SOURCE-ONLY until root starts run_once.py.

No production module is imported. The only numerical dependency entry called
is the frozen logsumexp_enclosure, exactly once per retained row (four calls).
No Qhat, score, C0 value, native residual, tanh, cubic root or context log word
is inferred or evaluated. Public coefficient floats are labelled projections.
"""
from fractions import Fraction as F
import hashlib
import importlib.util
import json
from pathlib import Path
import struct
import sys
import traceback

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "source"))
from audit_io import Retainer, identity, load_json, read_regular

ARMS = ("baseline", "shared")
VISIBLE = (16459, 16455)
P = F(1, 2000)
LOWER, UPPER = F(-7, 20), F(1)
WIDTH = F(27, 20)
E = F(1297036692682703, 288230376151711744)
R = F(1297036692682703, 144115188075855872)
EXTRA = F(3458764513820541, 2305843009213693952)
EXPECTED_RESULT = {"bytes": 1311551,
                   "sha256": "1087489704c9458949bfd828160d1c575c705ce95582bd3bec87ab4aa653604a"}
STRICT_CE_SHA = "c5bdcc79d8f3de0c5a61bb7ed599642437dbdcdab62ed31d51e94d9759e96a37"


def require(condition, message):
    if not condition:
        raise ValueError(message)


def hex_string(value, length):
    require(type(value) is str and len(value) == length
            and all(c in "0123456789abcdef" for c in value),
            "canonical lowercase hexadecimal field required")
    return value


def exact_word(word):
    """Independent integer IEEE-754 decoding; retain signed-zero word separately."""
    bits = int(hex_string(word, 16), 16)
    exponent = (bits >> 52) & 2047
    fraction = bits & ((1 << 52) - 1)
    require(exponent != 2047, "finite binary64 input required")
    mantissa = fraction if exponent == 0 else (1 << 52) + fraction
    power = -1074 if exponent == 0 else exponent - 1075
    value = F(mantissa << power) if power >= 0 else F(mantissa, 1 << (-power))
    return -value if bits >> 63 else value


def json_f64(value):
    require(type(value) is float, "public JSON floating coefficient/field required")
    word = struct.pack(">d", value).hex()
    return {"word": word, "exact": exact_word(word),
            "provenance": "PUBLIC_JSON_REENCODED_F64_PROJECTION_NOT_TYPED_CAPTURE"}


def ratio(value):
    require(type(value) is dict and set(value) == {"numerator", "denominator"},
            "exact public Fraction projection required")
    n, d = value["numerator"], value["denominator"]
    require(type(n) is str and type(d) is str and len(n) <= 8192 and len(d) <= 8192,
            "bounded decimal numerator/denominator strings required")
    ni, di = int(n), int(d)
    require(str(ni) == n and str(di) == d and di > 0,
            "canonical rational integer strings required")
    result = F(ni, di)
    require(str(result.numerator) == n and str(result.denominator) == d,
            "reduced positive-denominator Fraction required")
    return result


def pairs_to_dict(value):
    require(type(value) is list and 1 <= len(value) <= 64,
            "native_primal must be its retained bounded list-of-pairs")
    result = {}
    for pair in value:
        require(type(pair) is list and len(pair) == 2 and type(pair[0]) is str,
                "native pair shape")
        require(pair[0] not in result, "duplicate native field: " + pair[0])
        result[pair[0]] = pair[1]
    return result


def canonical_digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":"),
                                    ensure_ascii=True, allow_nan=False).encode()).hexdigest()


def parsed_fees(value):
    required = {"static_total", "terminal", "current", "dynamic_root", "critic",
                "resource_policy_sha256", "old_fee_record_sha256", "hardware_time_calibrated"}
    require(type(value) is dict and set(value) == required, "complete fee field set")
    result = {}
    for key, count in (("static_total", 16), ("terminal", 4), ("current", 4)):
        require(type(value[key]) is list and len(value[key]) == count, "public fee list shape")
        result[key] = tuple(ratio(x) for x in value[key])
    for key in ("dynamic_root", "critic"):
        result[key] = ratio(value[key])
    for key in ("resource_policy_sha256", "old_fee_record_sha256"):
        result[key] = hex_string(value[key], 64)
    require(value["hardware_time_calibrated"] is False, "no invented hardware calibration")
    result["hardware_time_calibrated"] = False
    return result


def fee_digest(value):
    plain = {k: ([str(x) for x in v] if type(v) is tuple else
                  str(v) if type(v) is F else v) for k, v in value.items()}
    return canonical_digest(plain)


def load_strict_dependency():
    path = ROOT / "dependencies/action_ce_intervals.py"
    raw = read_regular(path)
    require(identity(raw) == {"bytes": 10406, "sha256": STRICT_CE_SHA},
            "exact original strict interval implementation required")
    spec = importlib.util.spec_from_file_location("_b2_strict_ce", path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


class Audit:
    def __init__(self, output):
        self.save = Retainer(output)
        self.checks = []
        self.completed = []
        self.stage = "input_admission"
        self.counts = {"fee_rows_attempted": 0, "fee_rows_retained": 0,
                       "native_records_attempted": 0, "native_records_retained": 0,
                       "row_domains_retained": 0, "logsumexp_requested": 0,
                       "logsumexp_returned": 0, "logsumexp_retained": 0,
                       "model_calls": 0, "native_calls": 0, "new_target_reads": 0,
                       "Qhat_or_action_value_consumptions": 0, "cubic_root_or_tanh_evaluations": 0}
        self.external = None

    def check_saved(self, label, result, checks):
        require(type(checks) is dict and all(type(v) is bool for v in checks.values()),
                "explicit named Boolean checks")
        self.save.json(label + ".return.json", result)
        self.save.json(label + ".checks.json", checks)
        self.checks.extend({"group": label, "name": k, "passed": v} for k, v in checks.items())
        require(all(checks.values()), "saved audit check failed: " + label)
        self.completed.append(label)

    def admit(self):
        binding_raw = read_regular(ROOT / "INPUT_BINDING.json")
        self.save.raw("INPUT_BINDING.original.json", binding_raw)
        binding = load_json(binding_raw)
        pin = binding["original_result"]
        self.save.json("INPUT_ADMISSION.request.json", binding)
        original = read_regular(pin["path"], cap=2 * 1024 * 1024)
        self.save.raw("INPUT_RESULT.original.json", original)
        actual = identity(original)
        require(actual == EXPECTED_RESULT and actual == {k: pin[k] for k in ("bytes", "sha256")},
                "exact published RESULT identity")
        source_before = {}
        for record in binding["sources"]:
            expected = {k: record[k] for k in ("bytes", "sha256")}
            old = read_regular(record["original_path"])
            new = read_regular(ROOT / record["frozen_copy"])
            source_before[record["frozen_copy"]] = {
                "original": identity(old), "frozen": identity(new), "expected": expected}
            require(old == new and identity(old) == expected, "exact original/frozen source identity")
        self.external = binding
        self.save.json("INPUT_SOURCE_BEFORE.json", source_before)
        result = load_json(original)  # Reject duplicate keys before selecting any mathematical fields.
        require(result["passed"] is True, "published source result status")
        self.save.json("INPUT_ADMISSION.return.json", {"result": actual, "sources": source_before,
                       "duplicate_JSON_keys_rejected": True,
                       "original_JSON_is_not_original_typed_graph": True})
        return result["study"]

    def fees(self, study):
        self.stage = "fixed_fee_policy"
        policy = study["fee_policy"]
        self.save.json("FEE_POLICY.input.json", policy)
        require(type(policy) is dict and set(policy) == {"value", "identity", "emit", "refine", "extra"},
                "fee policy projection shape")
        actual_e, actual_r, extra = (ratio(policy[k]) for k in ("emit", "refine", "extra"))
        value = policy["value"]
        policy_checks = {
            "canonical_policy_identity": canonical_digest(value) == policy["identity"],
            "original_emit_fraction": actual_e == E,
            "original_refine_fraction": actual_r == R,
            "original_extra_fraction": extra == EXTRA == exact_word("3f589374bc6a7efa"),
            "nominal_price_is_unchanged": value["price_nominal"] == "1/2000",
            "nominal_price_distinct_from_actual_F64_price": value["price_actual_hex"] == "0x1.0624dd2f1a9fcp-11",
            "recorded_emit_and_refine_words": value["emit_actual_fraction"] == str(E)
                and value["refine_actual_fraction"] == str(R),
            "recorded_extra_word": value["extra_root_F64_word"] == "3f589374bc6a7efa"
                and value["extra_root_exact"] == str(EXTRA),
            "fixed_resource_units": value["static_base_units"] == 6
                and value["dynamic_base_units"] == 7 and value["emit_units"] == 9
                and value["refine_units"] == 18 and value["new_whole_modal_units"] == [1, 1, 1, 1]
                and value["new_critic_units"] == 1,
            "copy_setup": value["copy_price"] == "1/16777216" and value["setup"] == "1/1024",
            "no_hardware_or_new_preference_claim": value["hardware_time_calibrated"] is False
                and value["old_preference_map_or_prices_changed"] is False,
        }
        self.check_saved("FEE_POLICY", {"P": P, "emit": E, "refine": R, "extra": EXTRA,
                         "identity": policy["identity"],
                         "e_and_r_are_original_fee_words_not_9P_and_18P": True}, policy_checks)
        require(type(study["fee_records"]) is list and len(study["fee_records"]) == 2,
                "two exact fee rows")
        rows = []
        for i, original in enumerate(study["fee_records"]):
            self.counts["fee_rows_attempted"] += 1
            label = "FEE_ROW_" + str(i)
            self.save.json(label + ".input.json", original)
            common = F(1, 1024) + F(VISIBLE[i], 1 << 24) + EXTRA
            expected = {"static_total": tuple(6 * P + E + common + mask.bit_count() * P
                                               for mask in range(16)),
                        "terminal": (E + P,) * 4, "current": (R,) * 4,
                        "dynamic_root": 11 * P + common, "critic": P,
                        "resource_policy_sha256": policy["identity"],
                        "old_fee_record_sha256": value["old_fee_source_sha256"],
                        "hardware_time_calibrated": False}
            actual = parsed_fees(original["fees"])
            c = R + expected["dynamic_root"] + P
            one_layer = E + R + 13 * P + common
            record = {"row_index": i, "visible_count": VISIBLE[i], "B": common,
                      "fees": actual, "expected": expected, "identity": fee_digest(actual),
                      "one_layer_total": one_layer, "one_layer_limit": -LOWER,
                      "one_layer_margin": -LOWER - one_layer,
                      "after_C0_cost_c": c,
                      "source_uniform_multistep_gate": {"cost": c, "limit": F(1, 60),
                          "margin": F(1, 60) - c, "passed": c <= F(1, 60),
                          "mandatory_for_overall_audit_pass": False,
                          "cost_only_gate_requires_future_common_domain_monotonicity": True,
                          "false_is_retained_not_relaxed": True},
                      "fixed_fee_not_measured_hardware_cost": True}
            checks = {"visible_count": original["visible_count"] == VISIBLE[i],
                      "all_16_static_and_all_other_fees": actual == expected,
                      "source_fee_identity": original["fee_identity"] == fee_digest(actual),
                      "entry_delta": ratio(original["entry_delta_before_continuation_only"]) == P,
                      "one_layer_fee_gate": one_layer <= -LOWER,
                      "chosen_path_root": ratio(original["one_chosen_continuation_path"]["root"]) == expected["dynamic_root"],
                      "chosen_path_critic": ratio(original["one_chosen_continuation_path"]["critic"]) == P,
                      "chosen_path_current": tuple(ratio(x) for x in original["one_chosen_continuation_path"]["current"]) == (R,) * 4,
                      "chosen_path_terminal": tuple(ratio(x) for x in original["one_chosen_continuation_path"]["terminal"]) == (E + P,) * 4,
                      "Stop_fee_position": original["Stop_pays_actual_common_four_blocks_and_critic_but_no_dynamic_entry"] is True,
                      "static_bypass_no_critic": original["constant_static_bypass_does_not_run_or_pay_critic"] is True}
            self.check_saved(label, record, checks)
            self.counts["fee_rows_retained"] += 1
            rows.append(record)
        return rows

    def scalar(self, arm, row_index, action_index, original, gate, fee_row):
        self.stage = "%s_row%d_scalar%d" % (arm, row_index, action_index)
        self.counts["native_records_attempted"] += 1
        label = "SCALAR_%s_%d_%d" % (arm, row_index, action_index)
        require(type(original["scalar_steps"]) is list and len(original["scalar_steps"]) == 1,
                "one recorded scalar step per modality")
        step = original["scalar_steps"][0]
        selected = {"native_primal": step["native_primal"], "coefficients": step["coefficients"],
                    "increments": step["increments"], "weights": step["weights"],
                    "probability_plus": step["probability_plus"], "complement": step["complement"],
                    "current_fees": original["current_fees"], "whole_box_check": gate}
        self.save.json(label + ".input.json", selected)
        native = pairs_to_dict(step["native_primal"])
        words = native["input_words"]
        require(type(words) is list and len(words) == 6, "six original native input words")
        wm, wp, xm, xp, vm, vp = tuple(exact_word(word) for word in words)
        require(wm > 0 and wp > 0 and xm < 0 < xp, "positive law and signed nondegenerate increments")
        total = wm + wp
        q, p = wm / total, wp / total
        d = xp - xm
        require(type(step["coefficients"]) is list and len(step["coefficients"]) == 3,
                "three public coefficient projections")
        coefficient_projection = tuple(json_f64(v) for v in step["coefficients"])
        rho, kappa, amplitude = tuple(x["exact"] for x in coefficient_projection)
        require(type(gate) is dict and set(gate) == {"passed", "certificate"}, "saved whole-box result")
        cert = gate["certificate"]
        require(set(cert) == {"normalized_weights", "increment_difference", "box_width", "strict_margin",
                    "sup_norm_contraction", "coefficient_and_law_fixed_in_comparison",
                    "input_box_invariance_proved_here", "IEEE_enclosure_proved_here"},
                "saved whole-box certificate field set")
        source_lower_projection = json_f64(-.35)
        source_lower_projection["provenance"] = "FROZEN_SOURCE_F64_LITERAL_NOT_TYPED_CAPTURE"
        source_width = F(1) - source_lower_projection["exact"]
        saved_margin = min(q, p) * d * d - 2 * amplitude * source_width
        uniform_margin = min(q, p) * d * d - 2 * F(1, 4) * WIDTH
        c = fee_row["after_C0_cost_c"]
        prefee_bounds = (min(F(), vm, vp), max(F(), vm, vp))
        postfee_bounds = (prefee_bounds[0] - c, prefee_bounds[1] - c)
        probe = LOWER + c
        polynomial = (1 + rho) * probe + kappa * probe ** 3
        increments_projection = tuple(json_f64(x) for x in step["increments"])
        weights_projection = tuple(json_f64(x) for x in step["weights"])
        record = {"arm": arm, "row_index": row_index, "action_index": action_index + 1,
                  "input_words": tuple(words), "exact_native_inputs": (wm, wp, xm, xp, vm, vp),
                  "raw_weight_total": total, "normalized_weights": (q, p), "increment_difference": d,
                  "source_uniform_Amax": F(1, 4), "nominal_box": (LOWER, UPPER),
                  "source_F64_lower_projection": source_lower_projection, "source_F64_box_width": source_width,
                  "coefficient_projection": coefficient_projection,
                  "square_margins": (64 * wm * xm * xm - 49 * wp, 64 * wp * xp * xp - 49 * wm),
                  "uniform_law_margin": uniform_margin, "proved_uniform_lower_bound": F(17, 120),
                  "saved_certificate_recomputed_margin": saved_margin,
                  "sup_norm_contraction": 1 / (1 + rho),
                  "prefee_reference_bounds": prefee_bounds, "postfee_reference_bounds": postfee_bounds,
                  "after_C0_cost": c,
                  "fixed_projected_coefficient_polynomial_gate": {
                      "argument": probe, "F_at_argument": polynomial, "comparison_lower": LOWER,
                      "margin": LOWER - polynomial, "passed": polynomial <= LOWER,
                      "scope": "this fixed law and projected coefficient triple only; not all future states",
                      "cubic_objective_or_root_evaluated": False},
                  "native_normalized_weight_outputs_not_used_as_exact_law": True,
                  "reference_is_not_full_IEEE_graph": True,
                  "Stop_or_target_quality_was_not_inferred": True}
        checks = {
            "native_word_count_and_duration": native["duration_micros"] == 1000000
                and native["convention"] == "Increment",
            "normalized_support": F(1, 16) <= min(q, p) and max(q, p) <= F(15, 16),
            "first_square_gate": 64 * wm * xm * xm >= 49 * wp,
            "second_square_gate": 64 * wp * xp * xp >= 49 * wm,
            "uniform_margin_at_least_17_over_120": uniform_margin >= F(17, 120),
            "coefficient_box": F(1, 20) <= rho <= F(1, 8)
                and F(1, 50) <= kappa <= F(1, 16) and F(1, 10) <= amplitude <= F(1, 4),
            "saved_children_in_original_box": source_lower_projection["exact"] <= min(vm, vp)
                and max(vm, vp) <= UPPER,
            "six_word_law_matches_public_fields": tuple(x["exact"] for x in increments_projection) == (xm, xp)
                and json_f64(step["probability_plus"])["exact"] == wp
                and json_f64(step["complement"])["exact"] == wm,
            "stored_normalized_output_projection_consistency_only": tuple(x["exact"] for x in weights_projection)
                == tuple(json_f64(native[k])["exact"] for k in
                         ("normalized_weight_minus", "normalized_weight_plus")),
            "original_current_fee_projection": len(original["current_fees"]) == 1
                and json_f64(original["current_fees"][0])["exact"] == R,
            "historical_gate_passed": gate["passed"] is True,
            "historical_normalized_law": tuple(ratio(x) for x in cert["normalized_weights"]) == (q, p),
            "historical_increment_difference": ratio(cert["increment_difference"]) == d,
            "historical_exact_F64_box_width": ratio(cert["box_width"]) == source_width,
            "historical_margin": ratio(cert["strict_margin"]) == saved_margin and saved_margin > 0,
            "historical_rho_contraction": ratio(cert["sup_norm_contraction"]) == 1 / (1 + rho),
            "historical_scope": cert["coefficient_and_law_fixed_in_comparison"] is True
                and cert["input_box_invariance_proved_here"] is False and cert["IEEE_enclosure_proved_here"] is False,
            "fixed_saved_child_postfee_domain": LOWER <= postfee_bounds[0] <= postfee_bounds[1] <= UPPER,
        }
        self.check_saved(label, record, checks)
        self.counts["native_records_retained"] += 1
        return record

    def row(self, arm, index, local, metadata, fee_row, strict):
        self.stage = "%s_row%d" % (arm, index)
        label = "ROW_%s_%d" % (arm, index)
        self.save.json(label + ".input.json", {"row_identity": local["row_identity"],
                       "metadata_row_identity": metadata["row_identity"], "stop_mask": local["stop_mask"],
                       "fee_identity": local["fee_identity"], "fees": local["fees"],
                       "routing_log_words": local["routing_log_words"],
                       "new_native_linearisations": local["new_native_linearisations"],
                       "native_VJPs": local["native_VJPs"]})
        fees = parsed_fees(local["fees"])
        require(fees == fee_row["fees"] and local["fee_identity"] == fee_row["identity"],
                "same fixed fees in both arms")
        require(local["stop_mask"] == 15 and local["row_identity"] == metadata["row_identity"],
                "actual row identity and common-prefix Stop")
        require(type(local["native_records"]) is list and len(local["native_records"]) == 4
                and type(local["whole_box_checks"]) is list and len(local["whole_box_checks"]) == 4,
                "four fixed scalar records and gates")
        scalar_records = tuple(self.scalar(arm, index, action, original, gate, fee_row)
                               for action, (original, gate) in enumerate(zip(
                                   local["native_records"], local["whole_box_checks"])))
        stop_cost = fees["static_total"][15] + fees["critic"]
        stop = (-stop_cost, F(1) - stop_cost)
        action_domains = (stop,) + tuple(x["postfee_reference_bounds"] for x in scalar_records)
        normalized_domain = (min(x[0] for x in action_domains), max(x[1] for x in action_domains))
        descriptor = local["routing_log_words"]
        require(type(descriptor) is dict and set(descriptor) == {
            "schema", "dtype", "shape", "bytes", "data_hex", "sha256", "typed_original_retained_separately"},
            "complete retained routing array descriptor")
        require(descriptor["schema"] == "ndu.modal4.public-array-words.v1"
                and descriptor["dtype"] == "<f8" and descriptor["shape"] == [5]
                and descriptor["bytes"] == 40 and descriptor["typed_original_retained_separately"] is True,
                "exact five-word little-endian routing ABI")
        raw = bytes.fromhex(hex_string(descriptor["data_hex"], 80))
        require(hashlib.sha256(raw).hexdigest() == hex_string(descriptor["sha256"], 64),
                "routing raw byte identity")
        words = tuple(raw[j:j + 8][::-1].hex() for j in range(0, 40, 8))
        logs = tuple(exact_word(word) for word in words)
        self.save.raw(label + ".routing.original.bin", raw)
        self.save.json(label + ".logsumexp.request.json", {"input_descriptor": descriptor,
                       "big_endian_word_view": words, "exact_log_terms": logs,
                       "only_called_API": "logsumexp_enclosure", "original_strict_source_sha256": STRICT_CE_SHA})
        self.counts["logsumexp_requested"] += 1
        returned = strict.logsumexp_enclosure(logs)
        self.counts["logsumexp_returned"] += 1
        self.save.json(label + ".logsumexp.return.json", returned)  # Complete return before any check.
        self.counts["logsumexp_retained"] += 1
        mass = returned["result"]
        b = (mass.lo / 4, mass.hi / 4)
        raw_domain = (normalized_domain[0] - b[1], normalized_domain[1] - b[0])
        result = {"arm": arm, "row_index": index, "row_identity": local["row_identity"],
                  "fee_identity": local["fee_identity"], "scalar_record_ids": tuple(
                      "SCALAR_%s_%d_%d" % (arm, index, a) for a in range(4)),
                  "stop_reference_domain": stop, "all_five_postcritic_domains": action_domains,
                  "normalized_row_reference_domain": normalized_domain,
                  "raw_log_mass_interval": (mass.lo, mass.hi), "signed_b_interval": b,
                  "raw_row_reference_domain": raw_domain,
                  "signed_endpoints_subtracted_without_clipping": True,
                  "raw_domain_inside_nominal_box": LOWER <= raw_domain[0] and raw_domain[1] <= UPPER,
                  "actual_Qhat_or_action_values_used": False,
                  "context_log_word": None, "context_mass_interval": None,
                  "global_context_domain_certified": False,
                  "scope": "real reference of six native words, projected coefficients and exact fees; not entire IEEE graph"}
        checks = {"historical_native_count": local["new_native_linearisations"] == 4 and local["native_VJPs"] == 0,
                  "normalized_row_reference_inside_box": LOWER <= normalized_domain[0] <= normalized_domain[1] <= UPPER,
                  "positive_logsumexp_sum": returned["positive_sum_interval"].lo > 0,
                  "finite_ordered_mass_interval": type(mass.lo) is F and type(mass.hi) is F and mass.lo <= mass.hi,
                  "unchanged_complete_log_input": returned["terms"] == logs}
        self.check_saved(label, result, checks)
        self.counts["row_domains_retained"] += 1
        return result

    def run(self):
        study = self.admit()
        fee_rows = self.fees(study)
        strict = load_strict_dependency()
        rows = []
        for arm in ARMS:
            require(type(study[arm]["local_objectives"]) is list and len(study[arm]["local_objectives"]) == 2,
                    "two fixed local objectives per arm")
            require(type(study[arm]["rows"]) is list and len(study[arm]["rows"]) == 2,
                    "two fixed row metadata records")
            for index in range(2):
                rows.append(self.row(arm, index, study[arm]["local_objectives"][index],
                                     study[arm]["rows"][index], fee_rows[index], strict))
        require(self.counts["logsumexp_requested"] == self.counts["logsumexp_returned"]
                == self.counts["logsumexp_retained"] == 4, "four retained mass calculations only")
        require(self.counts["native_records_retained"] == 16 and self.counts["fee_rows_retained"] == 2
                and self.counts["row_domains_retained"] == 4, "complete fixed matrix")
        self.stage = "complete"
        return {"schema": "ndu.b2.saved-word-domain.result.v1", "passed": True,
                "counts": dict(self.counts), "rows": tuple(rows), "fee_rows": tuple(fee_rows),
                "all_mandatory_checks": True, "checks": tuple(self.checks),
                "source_uniform_multistep_all_rows": all(
                    r["source_uniform_multistep_gate"]["passed"] for r in fee_rows),
                "source_uniform_multistep_false_does_not_become_audit_failure": True,
                "future_control_states_uniformly_certified": False,
                "actual_IEEE_error_enclosure": None, "actual_policy_regret_certificate": None,
                "context_log_word_status": "NOT_RETAINED_IN_THIS_LOCAL_RESULT; NO_GUESS",
                "global_context_domain_certified": False,
                "reference_definition": "normalize original raw native weights; exact original increments/children; public-JSON F64 coefficient projections; original exact fee policy",
                "original_B2_science_replayed": False}

    def source_after(self):
        if self.external is None:
            return {"admission_completed": False}
        report = {"admission_completed": True, "sources": {}, "result": None}
        pin = self.external["original_result"]
        report["result"] = identity(read_regular(pin["path"], 2 * 1024 * 1024))
        for rec in self.external["sources"]:
            report["sources"][rec["frozen_copy"]] = identity(read_regular(rec["original_path"]))
        report["unchanged"] = report["result"] == EXPECTED_RESULT and all(
            report["sources"][rec["frozen_copy"]] == {k: rec[k] for k in ("bytes", "sha256")}
            for rec in self.external["sources"])
        return report


def main():
    require(len(sys.argv) == 2, "one outer-created output directory")
    audit = Audit(sys.argv[1])
    pending = None
    error = None
    try:
        pending = audit.run()
        audit.save.json("COMPLETE_AUDIT_RETURN.json", pending)
    except BaseException as exc:
        error = {"type": type(exc).__name__, "message": str(exc), "traceback": traceback.format_exc(),
                 "stage": audit.stage, "counts": dict(audit.counts), "completed": tuple(audit.completed)}
        audit.save.json("FAILED.original.json", error)
    try:
        after = audit.source_after()
        audit.save.json("INPUT_SOURCE_AFTER.json", after)
        require(after.get("unchanged") is True, "external source/input after identity")
    except BaseException as exc:
        later = {"type": type(exc).__name__, "message": str(exc), "traceback": traceback.format_exc()}
        audit.save.json("SOURCE_AFTER_FAILED.original.json", later)
        if error is None:
            error = later
    audit.save.json("ACTUAL_COUNTERS.json", dict(audit.counts))
    audit.save.json("CHECKS_PREFIX.json", tuple(audit.checks))
    audit.save.json("COMPLETED_PREFIX.json", tuple(audit.completed))
    if error is not None:
        audit.save.json("RETAINED_INDEX.json", tuple(audit.save.files))
        print(json.dumps({"passed": False, "error": error, "counts": audit.counts}), file=sys.stderr)
        return 1
    audit.save.json("RESULT.json", pending)
    audit.save.json("RETAINED_INDEX.json", tuple(audit.save.files))
    print(json.dumps({"passed": True, "counts": audit.counts,
                      "source_uniform_multistep_all_rows": pending["source_uniform_multistep_all_rows"],
                      "global_context_domain_certified": False}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
