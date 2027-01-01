"""SOURCE_ONLY fixed32 qualification of full-coordinate confidence composition."""
from dataclasses import fields, is_dataclass, replace
from fractions import Fraction as F

from full_grid_confidence import apply_full_radius, full_error_bound, full_grid_radius
from full_grid_reference import (bound_reference, error_box_reference, grid_reference,
                                 partial_grid_reference)


def plain(value):
    """Keep exact Fractions for the physical owner's canonical wire encoder."""
    if type(value) is F or value is None or type(value) in (str, int, bool):
        return value
    if type(value) is float:
        return {"python_type": "float", "repr": repr(value), "accepted_numeric_value": False}
    if is_dataclass(value) and not isinstance(value, type):
        return {"dataclass": type(value).__name__,
                "fields": {field.name: plain(getattr(value, field.name))
                           for field in fields(value)}}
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
        report.update(schema="hepta.full-grid-fixed32.v1", status="STARTED", calls=[],
                      checks=[], references=[], calls_entered=0, calls_returned=0,
                      expected_refusals=0, current_case=None, first_error=None, secondary_errors=[],
                      reference_entered=0, reference_returned=0, current_reference=None,
                      complete_grid_references=0, complete_grid_points_checked=0,
                      partial_grid_references=0, partial_grid_points_checked=0,
                      h_calls=0, model_calls=0, provider_calls=0, hia_calls=0,
                      old_qualification_replays=0, candidate_isqrt_calls=0,
                      reference_isqrt_calls=0, actual_statistical_event_admitted=False,
                      physical_generator_admitted=False, real_costs_settled=False,
                      policy_activation=False)

    def snapshot(self, value):
        return plain(value)

    def require(self, label, condition, evidence=None):
        row = {"label": label, "passed": bool(condition), "evidence": plain(evidence)}
        self.report["checks"].append(row)
        if not condition:
            raise AssertionError(label)

    def check(self, label, actual, expected):
        self.require(label, actual == expected,
                     {"actual": plain(actual), "expected": plain(expected)})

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
        target = {"grid": full_grid_radius, "apply": apply_full_radius,
                  "bound": full_error_bound}[kind]
        row = dict(id=label, kind=kind, inputs=plain(inputs), journal={},
                   invocation_entered=False, returned=False, returned_value=None,
                   exception=None, expected_error=expected_error, status="PREPARED")
        self.report["calls"].append(row)
        self.report["current_case"] = label
        row["invocation_entered"] = True
        row["status"] = "ENTERED"
        self.report["calls_entered"] += 1
        try:
            value = target(*inputs, journal=row["journal"])
        except BaseException as error:
            row["exception"] = {"type": type(error).__name__, "message": str(error)}
            row["status"] = "RAISED"
            if expected_error is None or type(error) is not ValueError:
                raise
            self.check(label + ".exception", row["exception"],
                       {"type": "ValueError", "message": expected_error})
            self.check(label + ".refused", row["journal"]["status"], "REFUSED")
            self.check(label + ".journal_error", row["journal"]["first_error"],
                       row["exception"])
            row["status"] = "EXPECTED_REFUSAL"
            self.report["expected_refusals"] += 1
            return None, row
        row["returned"] = True
        row["returned_value"] = value
        row["status"] = "RETURNED"
        self.report["calls_returned"] += 1
        self.require(label + ".return_expected", expected_error is None)
        self.check(label + ".complete", row["journal"]["status"], "COMPLETE")
        self.check(label + ".no_error", row["journal"]["first_error"], None)
        return value, row


def _normal(run):
    z, o = F(0), F(1)
    comp, zeros, ones, box = (o,) * 8, (z,) * 54, (o,) * 54, (F(-1), z)
    params = (F(1, 10), 1, 1, 54, 65536, 20)
    radius, call = run.call("P01", "grid", params)
    grid_reference(run, "P01.reference", radius, call["journal"], params)
    run.check("P01.hand", (radius.one_coordinate_grid.normalized_radius,
                           radius.one_coordinate_grid.selected_index,
                           radius.one_coordinate_grid.allocated_grid_budget),
              (F(5, 512), 5, F(7, 7920)))
    run.check("P01.family_budget", 54 * radius.one_coordinate_grid.allocated_grid_budget,
              F(21, 440))
    arguments = (comp, F(4), o, zeros, zeros, zeros, radius)
    first, call = run.call("P02", "apply", arguments)
    error_box_reference(run, "P02.reference", first, call["journal"], arguments)
    run.check("P02.all54", first.errors, (F(5, 512),) * 54)
    arguments = (comp, F(4), o, first.errors, box, F(1, 10))
    first_bound, call = run.call("P03", "bound", arguments)
    bound_reference(run, "P03.reference", first_bound, call["journal"], arguments)
    run.check("P03.hand", (first_bound.mean_error, first_bound.centered_second_error,
                           first_bound.variance_error, first_bound.risk_function_error),
              tuple(coefficient * F(5, 512)
                    for coefficient in (F(9), F(126), F(171), F(351, 20))))
    arguments = (comp, F(4), o, (F(1, 16),) * 54, (F(1, 64),) * 54,
                 (F(1, 32),) * 54, radius)
    pending, call = run.call("P04", "apply", arguments)
    error_box_reference(run, "P04.reference", pending, call["journal"], arguments)
    run.check("P04.two_biases", pending.errors, (F(61, 512),) * 54)
    arguments = (comp, F(4), o, pending.errors, box, F(1, 10))
    pending_bound, call = run.call("P05", "bound", arguments)
    bound_reference(run, "P05.reference", pending_bound, call["journal"], arguments)
    run.check("P05.hand", pending_bound.risk_function_error, F(351, 20) * F(61, 512))
    mixed = (o, z, F(1, 2))
    mixed_caps = (o, z, F(1, 2), o, z, F(1, 2), z, z, F(1, 4),
                  z, z, z, z, z)
    mixed_params = (F(1, 4), 1, 1, 5, 64, 0)
    small, call = run.call("P06", "grid", mixed_params)
    grid_reference(run, "P06.reference", small, call["journal"], mixed_params)
    run.check("P06.hand", (small.one_coordinate_grid.normalized_radius,
                           small.one_coordinate_grid.points[0].exponent),
              (F(7, 32), 6))
    arguments = (mixed, o, z, tuple(c / 8 for c in mixed_caps),
                 tuple(c / 16 for c in mixed_caps), tuple(c / 32 for c in mixed_caps), small)
    mixed_box, call = run.call("P07", "apply", arguments)
    error_box_reference(run, "P07.reference", mixed_box, call["journal"], arguments)
    run.check("P07.order_and_support", mixed_box.upper, mixed_caps)
    run.check("P07.hand", mixed_box.errors, tuple(c * F(7, 16) for c in mixed_caps))
    run.check("P07.zero_support", sum(c == 0 for c in mixed_box.upper), 9)
    arguments = ((z,) * 3, z, z, (z,) * 14, box, o)
    zero_bound, call = run.call("P08", "bound", arguments)
    bound_reference(run, "P08.reference", zero_bound, call["journal"], arguments)
    run.check("P08.zero", (zero_bound.payoff_lower, zero_bound.payoff_upper,
                           zero_bound.mean_error, zero_bound.centered_second_error,
                           zero_bound.variance_error, zero_bound.risk_function_error), (z,) * 6)
    offdiag = tuple(F(1, 8) if i == 3 else z for i in range(9))
    arguments = ((o, o), o, o, offdiag, box, F(1, 2))
    cross, call = run.call("P09", "bound", arguments)
    bound_reference(run, "P09.reference", cross, call["journal"], arguments)
    run.check("P09.hand", (cross.mean_error, cross.centered_second_error,
                           cross.variance_error, cross.risk_function_error),
              (z, F(1, 4), F(1, 4), F(1, 16)))
    centered = tuple(F(1, 8) if i in (0, 6, 7, 8) else z for i in range(9))
    arguments = ((o, o), o, o, centered, box, F(1, 2))
    center, call = run.call("P10", "bound", arguments)
    bound_reference(run, "P10.reference", center, call["journal"], arguments)
    run.check("P10.hand", (center.mean_error, center.centered_second_error,
                           center.variance_error, center.risk_function_error),
              (F(1, 4), F(7, 8), F(11, 8), F(19, 32)))
    arguments = ((o, o), o, o, offdiag, box, o)
    nonmonotone, call = run.call("P11", "bound", arguments)
    bound_reference(run, "P11.reference", nonmonotone, call["journal"], arguments)
    run.check("P11.hand", nonmonotone.risk_function_error, F(1, 8))
    run.check("P11.not_admitted", call["journal"]["bellman_monotonicity_numerical_condition"], False)
    unit_params = (F(1, 10), 1, 1, 54, 1, 0)
    unit, call = run.call("P12", "grid", unit_params)
    grid_reference(run, "P12.reference", unit, call["journal"], unit_params)
    run.check("P12.hand", (unit.one_coordinate_grid.normalized_radius,
                           unit.one_coordinate_grid.points[0].exponent), (o, 9))
    arguments = (comp, F(4), o, ones, ones, ones, unit)
    clipped, call = run.call("P13", "apply", arguments)
    error_box_reference(run, "P13.reference", clipped, call["journal"], arguments)
    run.check("P13.clipped", (clipped.radius, clipped.errors), (ones, ones))
    reference = run.reference("selection.two_errors", "deterministic_two_action_identity",
                              (first_bound.risk_function_error,))
    E = first_bound.risk_function_error
    true_values, anchor_values = (-o - E, -o + E), (-o, -o)
    selected = min(range(2), key=lambda i: (-anchor_values[i], i))
    reference.update(true_values=true_values, anchor_values=anchor_values,
                     selected=selected, gap=max(true_values) - true_values[selected],
                     valid_uniform_error=E, physical_activation=False)
    run.require("selection.common_box", all(F(-5) <= v <= 0 for v in true_values), reference)
    run.check("selection.uniform", max(abs(a - t) for a, t in zip(anchor_values, true_values)), E)
    run.check("selection.two_errors", reference["gap"], 2 * E)
    run.require("selection.one_error_insufficient", reference["gap"] > E, reference)
    run.complete_reference(reference)
    return radius, unit, small


def _refusals(run, radius, unit, small):
    z, o = F(0), F(1)
    comp, zeros, box = (o,) * 8, (z,) * 54, (F(-1), z)
    for label, positive in (("N01", 0), ("N02", 55)):
        _, call = run.call(label, "grid", (F(1, 10), 1, 1, positive, 1, 0),
                           "full positive coordinate count bound")
        run.check(label + ".prefix", (call["journal"]["phase"],
                                      call["journal"]["child_grid"]), ("ADMISSION", {}))
    _, call = run.call("N03", "grid", (0.5, 1, 1, 1, 1, 0), "exact Fraction required")
    run.check("N03.prefix", call["journal"]["child_grid"], {})
    alpha = F(54, 1 << 65)
    _, call = run.call("N04", "grid", (alpha, 1, 1, 54, 1, 1),
                       "exponential integer loop bound")
    partial_grid_reference(run, "N04.reference", call["journal"], alpha)
    _, call = run.call("N05", "apply", (comp, F(4), o, zeros[:-1], zeros, zeros, radius),
                       "full error vector dimension")
    run.check("N05.prefix", (call["journal"]["current_vector"],
                             call["journal"]["current_coordinate"],
                             len(call["journal"]["completed_caps"])), ("unresolved", None, 54))
    _, call = run.call("N06", "apply", (comp, F(4), o, (F(3, 2),) + zeros[1:],
                                       zeros, zeros, radius),
                       "full pending width outside support")
    run.check("N06.prefix", (call["journal"]["current_vector"],
                             call["journal"]["current_coordinate"]), ("unresolved", 0))
    negative = zeros[:-1] + (F(-1),)
    for label, sample, deploy, vector in (("N07", negative, zeros, "sampling"),
                                          ("N08", zeros, negative, "deployment")):
        _, call = run.call(label, "apply", (comp, F(4), o, zeros, sample, deploy, radius),
                           "negative full coordinate error component")
        run.check(label + ".prefix", (call["journal"]["current_vector"],
                                      call["journal"]["current_coordinate"]), (vector, 53))
    _, call = run.call("N09", "apply", (comp, F(4), o, zeros, zeros, zeros,
                                       radius.one_coordinate_grid),
                       "exact FullGridRadius required")
    run.check("N09.no_recheck", "radius_recheck" in call["journal"], False)
    mixed = (o, z, F(1, 2))
    _, call = run.call("N10", "apply", (mixed, o, z, (z,) * 14, (z,) * 14,
                                       (z,) * 14, radius),
                       "full positive coordinate family mismatch")
    run.check("N10.no_recheck", "radius_recheck" in call["journal"], False)
    altered_child = replace(radius.one_coordinate_grid,
                            normalized_radius=radius.one_coordinate_grid.normalized_radius + F(1, 1024))
    forged = replace(radius, one_coordinate_grid=altered_child)
    _, call = run.call("N11", "apply", (comp, F(4), o, zeros, zeros, zeros, forged),
                       "full radius object does not match exact construction")
    recheck = call["journal"]["radius_recheck"]
    grid_reference(run, "N11.reference", recheck["prepared_result"], recheck,
                   (radius.alpha, radius.epoch, radius.key_count, radius.positive_coordinates,
                    radius.count, radius.maximum_index))
    run.check("N11.prefix", (call["journal"]["phase"], recheck["status"]),
              ("RADIUS_RECHECK", "COMPLETE"))
    maximum = F((1 << 256) - 1)
    _, call = run.call("N12", "apply", (comp, F(4), o, zeros,
                                       zeros[:-1] + (maximum,), zeros, unit),
                       "fraction bit bound")
    recheck = call["journal"]["radius_recheck"]
    grid_reference(run, "N12.reference", recheck["prepared_result"], recheck,
                   (unit.alpha, unit.epoch, unit.key_count, unit.positive_coordinates,
                    unit.count, unit.maximum_index))
    journal = call["journal"]
    run.check("N12.completed", (journal["completed_radii"], journal["completed_errors"]),
              ([o] * 53, [o] * 53))
    run.check("N12.current", journal["current_coordinate"],
              dict(index=53, radius=o, unclipped_error=None))
    run.check("N12.operation", (journal["phase"], journal["checked_operations"],
                                journal["maximum_fraction_bits"], journal["current_operation"]),
              ("ERROR_SUM", 261, 257, ["add", "1", str(maximum)]))
    denominator = (1 << 255) - 19
    tiny = F(1, denominator)
    _, call = run.call("N13", "bound", ((tiny,), o, z, (z,) * 5, box, F(1, 10)),
                       "fraction bit bound")
    journal = call["journal"]
    run.check("N13.prefix", (journal["phase"], journal["completed_support"],
                             journal["completed_caps"], journal["current_cap"],
                             journal["checked_operations"], journal["maximum_fraction_bits"]),
              ("CAPS", [tiny, o, z], [tiny], ["A", 0, 0], 1, 510))
    run.check("N13.operand", journal["current_operation"], ["mul", str(tiny), str(tiny)])
    _, call = run.call("N14", "bound", (comp, F(4), o, zeros[:-1], box, F(1, 10)),
                       "full error vector dimension")
    run.check("N14.prefix", (call["journal"]["phase"], call["journal"]["current_cap"],
                             len(call["journal"]["completed_caps"]),
                             "current_error" in call["journal"]), ("CAPS", None, 54, False))
    _, call = run.call("N15", "bound", (comp, F(4), o, (F(3, 2),) + zeros[1:], box, F(1, 10)),
                       "full coordinate error outside support")
    run.check("N15.prefix", (call["journal"]["phase"], call["journal"]["current_error"]),
              ("ERROR_INPUTS", 0))
    _, call = run.call("N16", "bound", (comp, F(4), o, zeros, list(box), F(1, 10)),
                       "full two endpoint value box required")
    run.check("N16.prefix", call["journal"]["current_error"], 53)
    _, call = run.call("N17", "bound", (comp, F(4), o, zeros, box, F(-1)),
                       "full value box or beta outside fixed bounds")
    run.check("N17.prefix", call["journal"]["current_error"], 53)
    _, call = run.call("N18", "bound", (comp, F(4), o, (0.5,) + zeros[1:], box, F(1, 10)),
                       "exact Fraction required")
    run.check("N18.prefix", call["journal"]["current_error"], 0)
    _, call = run.call("N19", "bound", ((o,) * 9, F(4), o, (z,) * 65, box, F(1, 10)),
                       "full component dimension bound")
    run.check("N19.prefix", (call["journal"]["phase"], call["journal"]["completed_support"],
                             call["journal"]["current_support"]), ("SUPPORT", [], None))


def _work_scope(run):
    rows = []
    run.report["recorded_work_journals"] = rows
    def walk(value, path):
        if type(value) is dict:
            if "checked_operations" in value and "mode" in value:
                rows.append({"path": path, "status": value["status"],
                             "mode": value["mode"], "checked_operations": value["checked_operations"]})
                for key in ("model_calls", "provider_calls", "H_calls", "budget_mutations"):
                    run.check(path + "." + key, value[key], 0)
                for key in ("physical_law_admitted", "policy_activation"):
                    run.check(path + "." + key, value[key], False)
            for key, item in value.items():
                if type(item) in (dict, tuple, list):
                    walk(item, path + "." + key)
        elif type(value) in (tuple, list):
            for index, item in enumerate(value):
                if type(item) in (dict, tuple, list):
                    walk(item, path + "." + str(index))
    for call in run.report["calls"]:
        walk(call["journal"], call["id"] + ".journal")
    run.check("fixed.work_journals", len(rows), 48)
    run.check("fixed.checked_operations", sum(row["checked_operations"] for row in rows), 2846)
    run.check("fixed.work_statuses",
              (sum(row["status"] == "COMPLETE" for row in rows),
               sum(row["status"] == "REFUSED" for row in rows)), (28, 20))
    run.report["recorded_work_scope"] = (
        "Counts of retained Work objects in this completed fixed menu; "
        "not an assertion of zero attempts on an unexpectedly interrupted path.")


def qualify(report):
    run = Run(report)
    try:
        radius, unit, small = _normal(run)
        _refusals(run, radius, unit, small)
        _work_scope(run)
        run.check("fixed.public", (report["calls_entered"], report["calls_returned"],
                                   report["expected_refusals"], len(report["calls"])),
                  (32, 13, 19, 32))
        run.check("fixed.kinds",
                  tuple(sum(row["kind"] == kind for row in report["calls"])
                        for kind in ("grid", "apply", "bound")), (7, 12, 13))
        run.check("fixed.references", (report["reference_entered"], report["reference_returned"],
                                       report["complete_grid_references"],
                                       report["complete_grid_points_checked"],
                                       report["partial_grid_references"],
                                       report["partial_grid_points_checked"]),
                  (21, 21, 9, 89, 1, 2))
        report.update(status="PASS", current_case=None, current_reference=None)
    except BaseException as error:
        report["status"] = "FAILED"
        report["first_error"] = dict(type=type(error).__name__, message=str(error),
                                    current_case=report["current_case"],
                                    current_reference=report["current_reference"])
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
