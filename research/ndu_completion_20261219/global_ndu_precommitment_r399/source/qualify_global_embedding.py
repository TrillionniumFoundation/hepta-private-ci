"""SOURCE_ONLY fixed24 exact global-NDU embedding qualification."""
from dataclasses import fields, is_dataclass
from fractions import Fraction as F

from global_ndu_embedding import embedding_value, outer_grid_bound
from joint_moment_state import Evaluation
from embedding_reference import grid_reference, point_reference


def plain(value):
    if type(value) is F or value is None or type(value) in (str, int, bool):
        return value
    if type(value) is float:
        return {"python_type": "float", "repr": repr(value), "accepted_numeric_value": False}
    if is_dataclass(value) and not isinstance(value, type):
        return {"dataclass": type(value).__name__,
                "fields": {field.name: plain(getattr(value, field.name)) for field in fields(value)}}
    if type(value) in (tuple, list):
        return [plain(item) for item in value]
    if type(value) is dict:
        if any(type(key) is not str for key in value):
            raise TypeError("qualification output dict keys must be strings")
        return {key: plain(item) for key, item in value.items()}
    raise TypeError("unsupported qualification output type: " + type(value).__name__)


class Run:
    def __init__(self, report):
        if type(report) is not dict or report:
            raise ValueError("fresh qualification report required")
        self.report = report
        report.update(schema="hepta.global-embedding.fixed24.v1", status="STARTED",
                      calls=[], checks=[], references=[], calls_entered=0, calls_returned=0,
                      expected_refusals=0, reference_entered=0, reference_returned=0,
                      reference_atomic_rows=0, current_case=None, current_reference=None,
                      first_error=None, secondary_errors=[], h_calls=0, model_calls=0,
                      provider_calls=0, hia_calls=0, old_qualification_replays=0,
                      candidate_sqrt_calls=0, reference_sqrt_calls=0,
                      actual_terminal_law_admitted=False, policy_activation=False,
                      global_training_optimum_claimed=False)

    def require(self, label, condition, evidence=None):
        self.report["checks"].append(dict(label=label, passed=bool(condition), evidence=plain(evidence)))
        if not condition:
            raise AssertionError(label)

    def check(self, label, actual, expected):
        self.require(label, actual == expected, dict(actual=plain(actual), expected=plain(expected)))

    def reference(self, label, mode, inputs):
        row = dict(label=label, mode=mode, inputs=plain(inputs), status="STARTED")
        self.report["references"].append(row)
        self.report["current_reference"] = label
        self.report["reference_entered"] += 1
        return row

    def complete_reference(self, row):
        row["status"] = "COMPLETE"
        self.report["reference_returned"] += 1
        self.report["current_reference"] = None

    def call(self, label, kind, inputs, expected_error=None):
        target = {"embedding": embedding_value, "grid": outer_grid_bound}[kind]
        row = dict(id=label, kind=kind, inputs=plain(inputs), journal={},
                   invocation_entered=False, returned=False, returned_value=None,
                   exception=None, expected_error=expected_error, status="PREPARED")
        self.report["calls"].append(row)
        self.report["current_case"] = label
        row.update(invocation_entered=True, status="ENTERED")
        self.report["calls_entered"] += 1
        try:
            value = target(*inputs, journal=row["journal"])
        except BaseException as error:
            row.update(exception=dict(type=type(error).__name__, message=str(error)), status="RAISED")
            if expected_error is None or type(error) is not ValueError:
                raise
            self.check(label + ".exception", row["exception"],
                       dict(type="ValueError", message=expected_error))
            self.check(label + ".status", row["journal"]["status"], "REFUSED")
            self.check(label + ".first_error", row["journal"]["first_error"], row["exception"])
            row["status"] = "EXPECTED_REFUSAL"
            self.report["expected_refusals"] += 1
            return None, row
        row.update(returned=True, returned_value=value, status="RETURNED")
        self.report["calls_returned"] += 1
        self.require(label + ".return_expected", expected_error is None)
        self.check(label + ".status", row["journal"]["status"], "COMPLETE")
        self.check(label + ".first_error", row["journal"]["first_error"], None)
        return value, row


def _normal(run):
    z, o = F(0), F(1)
    binary = Evaluation(F(-1, 2), F(1, 2), F(1, 4))
    deterministic = Evaluation(F(-1, 2), F(1, 4), z)
    atoms_binary, atoms_half = ((F(1, 2), F(-1)), (F(1, 2), z)), ((o, F(-1, 2)),)
    cases = (
        ("P01", (deterministic, o, F(1, 12), F(-1, 2), o, (F(-1), z)),
         atoms_half, o, F(-1, 2)),
        ("P02", (binary, o, F(1, 12), F(-1, 2), F(2), (F(-1), z)),
         atoms_binary, F(2), F(-7, 12)),
        ("P03", (binary, o, F(1, 12), z, o, (F(-1), z)),
         atoms_binary, F(2), F(-3, 4)),
        ("P04", (deterministic, o, F(1, 12), F(-1, 2), F(2), (F(-1), z)),
         atoms_half, o, F(-25, 48)),
        ("P05", (binary, z, F(1, 12), z, F(64), (F(-1), z)),
         atoms_binary, F(2), F(-1, 2)),
        ("P06", (Evaluation(o, o, z), o, o, F(-1), o, (F(-1), o)),
         ((o, o),), o, F(-1)),
        ("P07", (Evaluation(z, z, z), o, o, F(-1), o, (F(-1), o)),
         ((o, z),), o, F(-1, 2)),
        ("P08", (Evaluation(z, z, z), F(4), o, z, o, (z, o)),
         ((o, z),), o, z),
        ("P09", (Evaluation(o, o, z), F(4), o, z, o, (z, o)),
         ((o, o),), o, F(-1)),
    )
    answers = {}
    run.report["point_case_results"] = answers
    for label, inputs, atoms, lambda_star, hand in cases:
        value, call = run.call(label, "embedding", inputs)
        reference = point_reference(run, label + ".reference", value, call["journal"],
                                    inputs, atoms, lambda_star)
        answers[label] = dict(candidate=value, reference=reference)
        run.check(label + ".hand_value", value.value, hand)
    eta = tuple(F(-1) + F(i, 16) for i in range(17))
    scales = tuple(o + F(i, 16) for i in range(17))
    grid_cases = (
        ("P10", (o, F(1, 12), (F(-1), z), eta, scales), F(-1, 2), F(2), F(13, 24576), 289),
        ("P11", (o, o, (F(-1), F(-1)), (F(-1),), (o,)), F(-1), o, z, 1),
        ("P12", (o, F(1, 12), (F(-1), z), (F(-1), F(-3, 4), z),
                  (o, F(5, 4), F(2))), F(-1, 2), F(2), F(39, 512), 9),
    )
    for label, inputs, mean, lambda_star, hand, pairs in grid_cases:
        value, call = run.call(label, "grid", inputs)
        reference = grid_reference(run, label + ".reference", value, call["journal"],
                                   inputs, mean, lambda_star)
        answers[label] = dict(candidate=value, reference=reference)
        run.check(label + ".hand", (value.optimization_error_upper_bound, value.grid_pairs),
                  (hand, pairs))
    return answers


def _edit_references(run, answers):
    calls = {row["id"]: row for row in run.report["calls"]}
    old, new = answers["P02"]["reference"], answers["P04"]["reference"]
    row = run.reference("EDIT_EXACT", "common_exact_old_parameters", ("P02", "P04"))
    row.update(old=old, new=new, true_gain=new["original"] - old["original"],
               auxiliary_gain=new["value"] - old["value"])
    run.check("EDIT_EXACT.same_parameters", calls["P02"]["inputs"][1:], calls["P04"]["inputs"][1:])
    run.check("EDIT_EXACT.zero_old_gap", old["gap"], F(0))
    run.check("EDIT_EXACT.hand", (row["true_gain"], row["auxiliary_gain"]), (F(1, 12), F(1, 16)))
    run.require("EDIT_EXACT.lower", row["true_gain"] >= row["auxiliary_gain"], row)
    run.complete_reference(row)
    old, new = answers["P06"]["reference"], answers["P07"]["reference"]
    row = run.reference("EDIT_APPROX", "approximate_old_gap_and_both_errors", ("P06", "P07"))
    row.update(old=old, new=new, true_gain=new["original"] - old["original"],
               auxiliary_gain=new["value"] - old["value"],
               old_mean_interval=(F(15, 16), F(1)), old_scale_interval=(F(1), F(9, 8)),
               eta=F(-1), scale=F(1), old_evaluation_error=F(1, 16),
               new_evaluation_error=F(1, 32))
    row["eta_distance"] = max(abs(row["eta"] - x) for x in row["old_mean_interval"])
    row["scale_distance"] = max(abs(row["scale"] - x) for x in row["old_scale_interval"])
    row["old_gap_upper"] = (row["eta_distance"] ** 2 + row["scale_distance"] ** 2) / 2
    row["accepted_gain_lower"] = (row["auxiliary_gain"] - row["old_gap_upper"]
                                  - row["old_evaluation_error"] - row["new_evaluation_error"])
    row["raw_moment_error_bound"] = abs(1 + row["eta"] / row["scale"]) * F(1, 16) + F(1, 2) * F(1, 32)
    run.check("EDIT_APPROX.same_parameters", calls["P06"]["inputs"][1:], calls["P07"]["inputs"][1:])
    run.check("EDIT_APPROX.hand",
              (row["true_gain"], row["auxiliary_gain"], old["gap"], row["old_gap_upper"],
               row["accepted_gain_lower"], row["raw_moment_error_bound"]),
              (F(-1), F(1, 2), F(2), F(257, 128), F(-205, 128), F(1, 64)))
    run.require("EDIT_APPROX.no_false_acceptance",
                row["auxiliary_gain"] > 0 and row["true_gain"] < 0
                and row["accepted_gain_lower"] <= row["true_gain"], row)
    run.complete_reference(row)
    old, new = answers["P08"]["reference"], answers["P09"]["reference"]
    row = run.reference("ALTERNATING", "two_deterministic_policy_counterexample", ("P08", "P09"))
    row.update(old=old, new=new, selected_by_auxiliary="constant_0",
               selected_by_original="constant_1", neural_policy_admitted=False)
    run.check("ALTERNATING.same_parameters", calls["P08"]["inputs"][1:], calls["P09"]["inputs"][1:])
    run.check("ALTERNATING.hand", (old["value"], new["value"], old["original"], new["original"]),
              (F(0), F(-1), F(0), F(1)))
    run.require("ALTERNATING.strict_reversal",
                old["value"] > new["value"] and old["original"] < new["original"], row)
    run.complete_reference(row)


def _refusals(run):
    z, o = F(0), F(1)
    evaluation, box = Evaluation(z, z, z), (F(-1), o)
    _, call = run.call("N01", "embedding", ({"mean": z, "second": z, "variance": z},
                                           o, o, z, o, box), "exact Evaluation required")
    run.check("N01.prefix", call["journal"]["evaluation_admission"], {"current": "type"})
    _, call = run.call("N02", "embedding", (evaluation, 0.5, o, z, o, box), "exact Fraction required")
    run.check("N02.prefix", call["journal"]["parameter_admission"], {"current": "beta"})
    _, call = run.call("N03", "embedding", (evaluation, o, z, z, o, box),
                       "beta or delta outside fixed support")
    run.check("N03.prefix", call["journal"]["parameter_admission"],
              {"current": "delta", "beta": o, "delta": z})
    _, call = run.call("N04", "embedding", (Evaluation(z, o, z), o, o, z, o, box),
                       "inconsistent evaluation moments")
    run.check("N04.prefix", (call["journal"]["checked_operations"],
                             call["journal"]["evaluation_admission"]["recomputed_variance"],
                             "maximum_supported_variance" in call["journal"]["evaluation_admission"]),
              (2, o, False))
    _, call = run.call("N05", "embedding", (Evaluation(z, F(2), F(2)), o, o, z, o, box),
                       "variance outside bounded moment support")
    run.check("N05.prefix", (call["journal"]["checked_operations"],
                             call["journal"]["evaluation_admission"]["maximum_supported_variance"]),
              (5, o))
    _, call = run.call("N06", "embedding", (evaluation, o, o, z, F(65), box),
                       "embedding parameter outside fixed support")
    run.check("N06.prefix", (call["journal"]["checked_operations"],
                             call["journal"]["evaluation_admission"]["current"],
                             call["journal"]["evaluation_admission"]["scale"]), (5, "scale", F(65)))
    mean = F((1 << 128) - 1, 1 << 128)
    _, call = run.call("N07", "embedding", (Evaluation(mean, z, z), o, o, z, o, (z, o)),
                       "fraction bit bound")
    run.check("N07.prefix", (call["journal"]["checked_operations"],
                             call["journal"]["maximum_fraction_bits"],
                             call["journal"]["current_operation"],
                             "recomputed_variance" in call["journal"]["evaluation_admission"]),
              (1, 257, ["mul", str(mean), str(mean)], False))
    short_box = (F(-1), z)
    _, call = run.call("N08", "grid", (o, F(1, 12), short_box, [F(-1), z], (o, F(2))),
                       "finite exact parameter grid required")
    run.check("N08.prefix", call["journal"]["grids"]["eta"],
              {"values": [], "current_index": None, "maximum_gap": z})
    _, call = run.call("N09", "grid", (o, F(1, 12), short_box, (F(-1), z, z), (o, F(2))),
                       "strictly increasing parameter grid required")
    run.check("N09.prefix", (call["journal"]["checked_operations"], call["journal"]["grids"]["eta"]),
              (2, {"values": [F(-1), z], "current_index": 2, "maximum_gap": o}))
    _, call = run.call("N10", "grid", (o, F(1, 12), short_box, (F(-1), F(-1, 2)), (o, F(2))),
                       "complete parameter interval endpoints required")
    run.check("N10.prefix", (call["journal"]["checked_operations"],
                             call["journal"]["grids"]["eta"]["current_index"],
                             call["journal"]["grids"]["scale"]["current_index"],
                             call["journal"]["completed_fraction_stages"]),
              (2, None, None, {}))
    _, call = run.call("N11", "grid", (o, F(1, 12), short_box, (F(-1), z), (o, F(3, 2))),
                       "scale grid misses uniform variance envelope")
    run.check("N11.prefix", (call["journal"]["checked_operations"],
                             call["journal"]["completed_fraction_stages"]),
              (8, {"required_scale_square": F(4), "actual_scale_square": F(9, 4)}))
    denominator = (1 << 255) - 19
    delta = F(1, denominator)
    _, call = run.call("N12", "grid", (o, delta, (F(-4), F(4)),
                                      (F(-4), F(4)), (o, F(64))), "fraction bit bound")
    run.check("N12.prefix", (call["journal"]["checked_operations"],
                             call["journal"]["maximum_fraction_bits"],
                             call["journal"]["current_operation"],
                             call["journal"]["completed_fraction_stages"]),
              (6, 259, ["div", "64", str(F(4, denominator))], {}))


def qualify(report):
    run = Run(report)
    try:
        answers = _normal(run)
        _edit_references(run, answers)
        _refusals(run)
        for call in report["calls"]:
            journal = call["journal"]
            for name in ("model_calls", "provider_calls", "H_calls", "budget_mutations"):
                run.check(call["id"] + "." + name, journal[name], 0)
            for name in ("physical_law_admitted", "policy_activation", "terminal_law_admitted",
                         "global_policy_optimum_claimed"):
                run.check(call["id"] + "." + name, journal[name], False)
            run.check(call["id"] + ".conditional", journal["conditional_on_valid_terminal_law"], True)
        report["checked_operations"] = sum(row["journal"]["checked_operations"] for row in report["calls"])
        report["maximum_fraction_bits"] = max(row["journal"]["maximum_fraction_bits"] for row in report["calls"])
        run.check("fixed.public", (len(report["calls"]), report["calls_entered"],
                                   report["calls_returned"], report["expected_refusals"]), (24, 24, 12, 12))
        run.check("fixed.kinds", tuple(sum(row["kind"] == k for row in report["calls"])
                                      for k in ("embedding", "grid")), (16, 8))
        run.check("fixed.references", (report["reference_entered"], report["reference_returned"],
                                       report["reference_atomic_rows"]), (15, 15, 12))
        run.check("fixed.work", (report["checked_operations"], report["maximum_fraction_bits"]), (274, 259))
        report.update(status="PASS", current_case=None, current_reference=None)
    except BaseException as error:
        report.update(status="FAILED",
                      first_error=dict(type=type(error).__name__, message=str(error),
                                       current_case=report["current_case"],
                                       current_reference=report["current_reference"]))
        raise
    finally:
        try:
            frozen = plain(report)
        except BaseException as error:
            secondary = dict(stage="plain", type=type(error).__name__, message=str(error))
            report["secondary_errors"].append(secondary)
            if report["first_error"] is None:
                report.update(status="FAILED", first_error=secondary)
                raise
        else:
            report.clear()
            report.update(frozen)
    return report
