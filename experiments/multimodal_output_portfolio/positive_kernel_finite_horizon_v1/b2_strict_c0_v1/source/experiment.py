"""Fixed strict forward qualification and a saved-B2 pointwise gap study.

SOURCE-ONLY until the root launches the unchanged create-only runner.
Four synthetic groups, 16 saved records with two child interpretations,
four row laws, and explicit equal-context real references. No new targets.
"""
from fractions import Fraction as F
import importlib.util
import json
from pathlib import Path
import sys
import traceback

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "source"))
from audit_io import Retainer, identity, load_json, read_regular
from saved_inputs import need, word, projected_float, fraction, unique_pairs, array_words, fees
import strict_c0
import ce_combine

RESULT_PIN = {"bytes": 1311551, "sha256": "1087489704c9458949bfd828160d1c575c705ce95582bd3bec87ab4aa653604a"}
STRICT_PIN = {"bytes": 10406, "sha256": "c5bdcc79d8f3de0c5a61bb7ed599642437dbdcdab62ed31d51e94d9759e96a37"}
CHOICES = ("retained_child_words", "canonical_saved_hard_children")
ARMS = ("baseline", "shared")
VISIBLE = (16459, 16455)
BOX = (F(-7, 20), F(1))


def dependency():
    path = ROOT / "dependencies/action_ce_intervals.py"
    need(identity(read_regular(path)) == STRICT_PIN, "unchanged strict interval dependency")
    spec = importlib.util.spec_from_file_location("_b2_strict_ce", path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


class Study:
    def __init__(self, output):
        self.save = Retainer(output)
        self.api = None
        self.stage = "admission"
        self.completed = []
        self.checks = []
        self.binding = None
        self.counts = {"synthetic_groups_retained": 0, "saved_records_retained": 0,
                       "strict_C0_requested": 0, "strict_C0_returned": 0, "strict_C0_expected_rejections": 0,
                       "exp_requested": 0, "exp_returned": 0, "exp_retained": 0,
                       "lse_requested": 0, "lse_returned": 0, "lse_retained": 0,
                       "bisection_steps": 0, "polynomial_evaluations": 0,
                       "row_references_retained": 0, "equal_context_references_retained": 0,
                       "new_models": 0, "new_native_calls": 0, "new_target_file_reads": 0,
                       "new_scoring_calls": 0, "Qhat_inference": 0}

    def checks_after(self, label, result, checks):
        self.save.json(label + ".return.json", result)
        self.save.json(label + ".checks.json", checks)
        self.checks.extend({"group": label, "name": k, "passed": v} for k, v in checks.items())
        need(all(type(v) is bool and v for v in checks.values()), "retained check failed: " + label)
        self.completed.append(label)

    def interval_call(self, kind, label, argument):
        self.stage = label
        self.save.json(label + ".request.json", {"API": kind, "argument": argument,
                       "strict_source_sha256": STRICT_PIN["sha256"]})
        self.counts[kind + "_requested"] += 1
        try:
            result = self.api.exp_point(argument) if kind == "exp" else self.api.logsumexp_enclosure(argument)
        except BaseException as exc:
            self.save.json(label + ".failure.json", {"type": type(exc).__name__, "message": str(exc),
                                                     "traceback": traceback.format_exc()})
            raise
        self.counts[kind + "_returned"] += 1
        self.save.json(label + ".return.json", result)
        self.counts[kind + "_retained"] += 1
        return result

    def lse(self, label, terms):
        return self.interval_call("lse", label, terms)

    def forward(self, label, request, *, expect_rejection=False):
        self.stage = label
        self.save.json(label + ".request.json", request)
        self.counts["strict_C0_requested"] += 1

        def emit(suffix, value):
            self.stage = label + "." + suffix
            self.save.json(label + "." + suffix + ".json", value)

        try:
            result = strict_c0.forward(request,
                exp=lambda x: self.interval_call("exp", label + ".exp", x), emit=emit)
        except BaseException as exc:
            failure = {"type": type(exc).__name__, "message": str(exc), "traceback": traceback.format_exc(),
                       "expected_rejection": expect_rejection}
            self.save.json(label + ".failure.json", failure)
            if expect_rejection and type(exc) is ValueError and str(exc) == "strict whole-box score positivity gate":
                self.counts["strict_C0_expected_rejections"] += 1
                return {"expected_rejection": failure}
            raise
        self.counts["strict_C0_returned"] += 1
        self.counts["bisection_steps"] += result["bisection_steps"]
        self.counts["polynomial_evaluations"] += result["polynomial_evaluations"]
        need(not expect_rejection, "expected gate rejection did not occur")
        return result

    def admit(self):
        raw = read_regular(ROOT / "INPUT_BINDING.json")
        self.save.raw("INPUT_BINDING.original.json", raw)
        self.binding = load_json(raw)
        original = read_regular(self.binding["result"]["path"], 2 * 1024 * 1024)
        self.save.raw("INPUT_RESULT.original.json", original)
        need(identity(original) == RESULT_PIN, "exact original published RESULT")
        sources = {}
        for item in self.binding["sources"]:
            old = read_regular(item["original_path"])
            frozen = read_regular(ROOT / item["frozen_copy"])
            expected = {k: item[k] for k in ("bytes", "sha256")}
            sources[item["frozen_copy"]] = {"original": identity(old), "frozen": identity(frozen), "expected": expected}
            need(old == frozen and identity(old) == expected, "complete immutable source closure")
        self.save.json("INPUT_SOURCE_BEFORE.json", sources)
        data = load_json(original)
        need(data["passed"] is True, "actual published B2 returned success")
        self.api = dependency()
        return data["study"]

    def synthetic(self):
        cases = []
        constant = F(561, 2048)  # F(1/4) for rho=3/32,kappa=1/32.
        request = {"weights": (F(1, 3), F(2, 3)), "increments": (F(-1), F(1)),
                   "children": (constant, constant), "coefficients": (F(3, 32), F(1, 32), F(3, 16)), "box": BOX}
        value = self.forward("S01_constant_child", request)
        expected = F(1, 4)
        checks = {"constant_mean": value["domain"]["mean"] == constant,
                  "zero_Z": value["domain"]["Z"] == 0,
                  "exact_zero_risk": value["score"]["tanh_squared_interval"] == (F(), F()),
                  "independent_known_root_enclosed": value["root_interval"][0] <= expected <= value["root_interval"][1]}
        self.checks_after("S01", {"request": request, "complete_forward": value, "independent_root": expected}, checks)
        cases.append({"id": "S01", "expected_root": expected})
        request = {"weights": (F(1), F(2)), "increments": (F(-1), F(1)),
                   "children": (F(1, 8), F(3, 8)), "coefficients": (F(1, 8), F(), F()), "box": BOX}
        value = self.forward("S02_linear_inverse", request)
        expected = F(7, 27)
        self.checks_after("S02", {"request": request, "complete_forward": value, "independent_root": expected},
                             {"nonunit_raw_total": value["domain"]["raw_weight_total"] == 3,
                              "analytic_mean": value["domain"]["mean"] == F(7, 24),
                              "known_linear_root_enclosed": value["root_interval"][0] <= expected <= value["root_interval"][1]})
        cases.append({"id": "S02", "expected_root": expected})
        request = (F(-1, 8), F(1, 4))
        self.save.json("S03.request.json", request)
        returned = strict_c0.square_interval(request)
        self.checks_after("S03", {"input": request, "returned": returned, "independent_expected": (F(), F(1, 16))},
                             {"zero_crossing_square": returned == (F(), F(1, 16))})
        cases.append({"id": "S03", "expected_square": (F(), F(1, 16))})
        request = {"weights": (F(1, 10000), F(9999, 10000)), "increments": (F(-1), F(1)),
                   "children": (F(), F(1)), "coefficients": (F(3, 32), F(1, 32), F(1, 4)), "box": BOX}
        before = dict(self.counts)
        value = self.forward("S04_reject_narrow_mass", request, expect_rejection=True)
        self.checks_after("S04", {"request": request, "returned_rejection": value, "counts_before": before,
                                  "counts_after": dict(self.counts)},
                             {"whole_box_rejected_before_exp": self.counts["exp_requested"] == before["exp_requested"]
                              and "expected_rejection" in value})
        cases.append({"id": "S04", "expected_error": "ValueError: strict whole-box score positivity gate"})
        self.counts["synthetic_groups_retained"] = 4
        return tuple(cases)

    def row(self, study, arm, index):
        self.stage = "ROW_%s_%d" % (arm, index)
        prefix = self.stage
        row = study[arm]["local_objectives"][index]
        fee, fid = fees(row["fees"], study["fee_policy"], VISIBLE[index])
        need(row["fee_identity"] == fid and row["stop_mask"] == 15, "unchanged fee identity/Stop mask")
        need(study["fee_records"][index]["visible_count"] == VISIBLE[index], "original fixed visible count")
        expected_fee, expected_id = fees(study["fee_records"][index]["fees"], study["fee_policy"], VISIBLE[index])
        need(fee == expected_fee and fid == expected_id, "same original fee row across arms")
        need(len(row["native_records"]) == len(row["whole_box_checks"]) == 4, "four actual modal records")
        external = row["actual_external_net_fractions"]
        need(type(external) is list and len(external) == 9, "one Stop plus ordered four two-atom external outcomes")
        exact_external = tuple(fraction(x) for x in external)
        historical_action = array_words(row["action_values"], 5)
        routing = array_words(row["routing_log_words"], 5)
        stop = exact_external[0] + fee["critic"]
        stop_gross = stop + fee["static_total"][15]
        need(0 <= stop_gross <= 1, "saved exact Stop score range")
        historical_row = projected_float(row["recursive_ndu"])
        self.save.json(prefix + ".input.json", {"row_identity": row["row_identity"], "fees": row["fees"],
                       "fee_identity": row["fee_identity"], "external_original": external,
                       "historical_action_descriptor": row["action_values"], "routing_descriptor": row["routing_log_words"],
                       "historical_recursive_NDU_projection": historical_row})
        self.save.raw(prefix + ".actions.original.bin", historical_action["raw_bytes"])
        self.save.raw(prefix + ".routing.original.bin", routing["raw_bytes"])
        actions = {choice: [(stop, stop)] for choice in CHOICES}
        scalar_records = []
        for modality in range(4):
            local_prefix = prefix + "_MODAL_" + str(modality)
            record = row["native_records"][modality]
            need(type(record["scalar_steps"]) is list and len(record["scalar_steps"]) == 1,
                 "one scalar per native record")
            scalar = record["scalar_steps"][0]
            native = unique_pairs(scalar["native_primal"])
            original_words = native["input_words"]
            need(type(original_words) is list and len(original_words) == 6, "six actual original input words")
            wm, wp, xm, xp, vm, vp = tuple(word(w) for w in original_words)
            need(wm > 0 and wp > 0 and xm < 0 < xp, "positive original raw law and signed increments")
            need(F(1, 16) <= min(wm, wp) / (wm + wp)
                 and max(wm, wp) / (wm + wp) <= F(15, 16), "original normalized law range")
            coefficients = tuple(projected_float(x) for x in scalar["coefficients"])
            need(len(coefficients) == 3, "three projected coefficients")
            rho, kappa, amplitude = tuple(x["exact"] for x in coefficients)
            need(F(1, 20) <= rho <= F(1, 8) and F(1, 50) <= kappa <= F(1, 16)
                 and F(1, 10) <= amplitude <= F(1, 4), "original coefficient box")
            current, dynamic, critic = fee["current"][modality], fee["dynamic_root"], fee["critic"]
            need(type(record["current_fees"]) is list and len(record["current_fees"]) == 1
                 and projected_float(record["current_fees"][0])["exact"] == current,
                 "historical current fee projection agrees with unchanged fee word")
            canonical = tuple(exact_external[1 + 2 * modality + j] + current + dynamic + critic for j in range(2))
            canonical_gross = tuple(v + fee["terminal"][modality] for v in canonical)
            need(all(0 <= v <= 1 for v in canonical_gross), "canonical saved hard gross range")
            historical_scalar = projected_float(scalar["value"])
            need(type(record["values"]) is list and len(record["values"]) == 1, "one historical post-current value")
            historical_net = projected_float(record["values"][0])
            pre = {"native_input_words": tuple(original_words), "exact_original_native_inputs": (wm, wp, xm, xp, vm, vp),
                   "coefficient_projections": coefficients, "canonical_saved_children": canonical,
                   "canonical_saved_gross": canonical_gross, "original_external_terms": exact_external[1 + 2 * modality:3 + 2 * modality],
                   "child_word_minus_canonical_exact": (vm - canonical[0], vp - canonical[1]),
                   "fee_positions": {"current_after_C0": current, "dynamic_after_C0": dynamic,
                                     "critic_after_CE": critic, "terminal_already_inside_children": fee["terminal"][modality]},
                   "historical_scalar_projection": historical_scalar, "historical_net_projection": historical_net,
                   "historical_action_original_word": historical_action["big_endian_words"][modality + 1],
                   "original_whole_box_certificate": row["whole_box_checks"][modality]}
            self.save.json(local_prefix + ".input.json", pre)
            cert = row["whole_box_checks"][modality]
            need(cert["passed"] is True, "historical whole-box status")
            d = xp - xm
            certificate = cert["certificate"]
            old_width = F(1) - projected_float(-.35)["exact"]
            need(fraction(certificate["increment_difference"]) == d
                 and fraction(certificate["box_width"]) == old_width
                 and tuple(fraction(x) for x in certificate["normalized_weights"]) == (wm / (wm + wp), wp / (wm + wp))
                 and fraction(certificate["strict_margin"]) == min(wm, wp) / (wm + wp) * d * d - 2 * amplitude * old_width
                 and fraction(certificate["sup_norm_contraction"]) == 1 / (1 + rho), "original exact whole-box certificate")
            references = {}
            for choice, children in zip(CHOICES, ((vm, vp), canonical)):
                request = {"weights": (wm, wp), "increments": (xm, xp), "children": children,
                           "coefficients": (rho, kappa, amplitude), "box": BOX}
                computed = self.forward(local_prefix + "_" + choice, request)
                lo, hi = computed["root_interval"]
                net = (lo - current, hi - current)
                action = (lo - current - dynamic, hi - current - dynamic)
                actions[choice].append(action)
                references[choice] = {"forward": computed,
                    "root_interval": (lo, hi), "post_current_interval": net, "precritic_action_interval": action,
                    "saved_scalar_value_gap": ce_combine.point_gap(historical_scalar["exact"], (lo, hi)),
                    "saved_net_value_gap": ce_combine.point_gap(historical_net["exact"], net),
                    "saved_action_word_gap": ce_combine.point_gap(historical_action["exact_values"][modality + 1], action),
                    "scope": "historical pointwise gap only; not a uniform operator epsilon"}
            result = {"arm": arm, "row": index, "modality": modality, "inputs": pre, "references": references}
            self.checks_after(local_prefix, result,
                {"two_fixed_reference_choices": set(references) == set(CHOICES),
                 "no_second_terminal_fee": canonical == tuple(
                     exact_external[1 + 2 * modality + j] + current + dynamic + critic for j in range(2))})
            scalar_records.append(result)
            self.counts["saved_records_retained"] += 1
        mass = self.lse(prefix + ".log_mass", routing["exact_values"])
        row_references = {}
        for choice in CHOICES:
            value = ce_combine.from_actions(tuple(actions[choice]), routing["exact_values"], mass,
                critic_fee=fee["critic"], lse=self.lse, label=prefix + "_" + choice)
            self.save.json(prefix + "_" + choice + ".CE_composition.return.json", value)
            value["historical_raw_row_pointwise_gap"] = ce_combine.point_gap(historical_row["exact"], value["raw_row_interval"])
            value["historical_point_minus_normalized_row_reference"] = {
                **ce_combine.point_gap(historical_row["exact"], value["normalized_row_interval"]),
                "includes_known_raw_action_mass_difference_not_pure_roundoff": True}
            self.checks_after(prefix + "_" + choice + "_CE", value,
                             {"ordered_raw_row": value["raw_row_interval"][0] <= value["raw_row_interval"][1],
                              "ordered_normalized_row": value["normalized_row_interval"][0] <= value["normalized_row_interval"][1]})
            row_references[choice] = value
            self.counts["row_references_retained"] += 1
        output = {"arm": arm, "row": index, "row_identity": row["row_identity"], "fee_identity": fid,
                  "exact_Stop_precritic": stop, "exact_Stop_gross": stop_gross,
                  "saved_Stop_action_word_gap": ce_combine.point_gap(historical_action["exact_values"][0], (stop, stop)),
                  "historical_row_F64_projection": historical_row,
                  "modalities": tuple(scalar_records), "row_references": row_references,
                  "raw_mass_complete_return": mass,
                  "context_word_not_available": True}
        self.save.json(prefix + ".complete.json", output)
        return output

    def run(self):
        study = self.admit()
        synthetic = self.synthetic()
        rows = {arm: [] for arm in ARMS}
        for arm in ARMS:
            need(type(study[arm]["local_objectives"]) is list and len(study[arm]["local_objectives"]) == 2,
                 "two fixed original rows per arm")
            for i in range(2):
                rows[arm].append(self.row(study, arm, i))
        log_two = self.lse("CONTEXT_uniform_log_two", (F(), F()))
        contexts = {}
        for arm in ARMS:
            historical = projected_float(study[arm]["global_objectives"]["recursive_NDU"])
            for choice in CHOICES:
                for row_semantics in ("raw_row_interval", "normalized_row_interval"):
                    label = "CONTEXT_%s_%s_%s" % (arm, choice, row_semantics)
                    intervals = tuple(rows[arm][i]["row_references"][choice][row_semantics] for i in range(2))
                    value = ce_combine.equal_context(intervals, log_two, lse=self.lse, label=label)
                    self.save.json(label + ".CE_composition.return.json", value)
                    value["arm"] = arm
                    value["child_reference"] = choice
                    value["row_semantics"] = row_semantics
                    value["historical_global_F64_projection"] = historical
                    value["historical_global_minus_chosen_reference"] = ce_combine.point_gap(
                        historical["exact"], value["uniform_normalized_context_interval"])
                    value["known_row_mass_model_difference_also_included"] = row_semantics == "normalized_row_interval"
                    self.checks_after(label, value, {"explicit_equal_contexts": value["context_probabilities"] == (F(1, 2), F(1, 2)),
                        "no_machine_context_word_invented": value["actual_context_log_word"] is None})
                    contexts[label] = value
                    self.counts["equal_context_references_retained"] += 1
        expected = {"synthetic_groups_retained": 4, "saved_records_retained": 16,
                    "strict_C0_requested": 35, "strict_C0_returned": 34, "strict_C0_expected_rejections": 1,
                    "exp_requested": 34, "exp_returned": 34, "exp_retained": 34,
                    "lse_requested": 37, "lse_returned": 37, "lse_retained": 37,
                    "bisection_steps": 13056, "polynomial_evaluations": 13328,
                    "row_references_retained": 8, "equal_context_references_retained": 8,
                    "new_models": 0, "new_native_calls": 0, "new_target_file_reads": 0,
                    "new_scoring_calls": 0, "Qhat_inference": 0}
        result = {"schema": "ndu.b2.strict-c0.result.v1", "passed": True,
                  "synthetic_groups": synthetic, "rows": rows, "equal_context_references": contexts,
                  "complete_context_normalization_call": log_two, "counts": dict(self.counts), "expected_counts": expected,
                  "checks": tuple(self.checks), "input_result": RESULT_PIN, "strict_dependency": STRICT_PIN,
                  "actual_Qhat_inferred": False, "actual_uniform_operator_error_certified": False,
                  "generator_or_all_IEEE_graph_enclosed": False,
                  "actual_context_mass_shift": None,
                  "historical_global_gap_includes_unknown_context_mass_and_is_not_pure_roundoff": True}
        self.save.json("COMPLETE_STUDY_RETURN.json", result)
        need(self.counts == expected, "fixed complete matrix counts")
        self.stage = "complete"
        return result

    def source_after(self):
        if self.binding is None:
            return {"admission_completed": False}
        result = {"input": identity(read_regular(self.binding["result"]["path"], 2 * 1024 * 1024)), "sources": {}}
        for item in self.binding["sources"]:
            result["sources"][item["frozen_copy"]] = identity(read_regular(item["original_path"]))
        result["unchanged"] = result["input"] == RESULT_PIN and all(
            result["sources"][item["frozen_copy"]] == {k: item[k] for k in ("bytes", "sha256")}
            for item in self.binding["sources"])
        return result


def main():
    need(len(sys.argv) == 2, "outer-created output path")
    study = Study(sys.argv[1])
    failure = None
    result = None
    try:
        result = study.run()
    except BaseException as exc:
        failure = {"type": type(exc).__name__, "message": str(exc), "traceback": traceback.format_exc(),
                   "stage": study.stage, "counts": dict(study.counts), "completed": tuple(study.completed)}
        study.save.json("FAILED.original.json", failure)
    try:
        after = study.source_after()
        study.save.json("INPUT_SOURCE_AFTER.json", after)
        need(after.get("unchanged") is True, "original input/source unchanged after study")
    except BaseException as exc:
        error = {"type": type(exc).__name__, "message": str(exc), "traceback": traceback.format_exc()}
        study.save.json("SOURCE_AFTER_FAILED.original.json", error)
        if failure is None:
            failure = error
    study.save.json("ACTUAL_COUNTERS.json", dict(study.counts))
    study.save.json("CHECKS_PREFIX.json", tuple(study.checks))
    study.save.json("COMPLETED_PREFIX.json", tuple(study.completed))
    if failure is None:
        study.save.json("RESULT.json", result)
    study.save.json("RETAINED_INDEX.json", tuple(study.save.files))
    print(json.dumps({"passed": failure is None, "counts": study.counts,
                      "failure": failure}), file=sys.stdout if failure is None else sys.stderr)
    return 0 if failure is None else 1


if __name__ == "__main__":
    raise SystemExit(main())
