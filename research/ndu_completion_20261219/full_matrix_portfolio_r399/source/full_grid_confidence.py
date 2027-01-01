"""Full-coordinate confidence composition with the unchanged R398 scalar grid.
All statistical and physical premises remain external, explicit requirements.
"""
from dataclasses import dataclass
from fractions import Fraction as F

from grid_confidence import GridRadius, bounded_int, grid_radius
from joint_moment_state import DifferenceBound, Work

MAX_DIMENSION = 8
MAX_FULL_COORDINATES = 54


@dataclass(frozen=True)
class FullGridRadius:
    alpha: F
    epoch: int
    key_count: int
    positive_coordinates: int
    count: int
    maximum_index: int
    one_coordinate_grid: GridRadius


@dataclass(frozen=True)
class FullErrorBox:
    component_gamma: tuple
    total_gamma: F
    fee_max: F
    upper: tuple
    errors: tuple
    radius: tuple
    unresolved_width: tuple
    sampling_bias: tuple
    deployment_bias: tuple
    confidence_grid: FullGridRadius


def _finish(work, result):
    work.journal["prepared_result"] = result
    work.journal["phase"] = "RETURN_PREPARED"
    return work.finish(result)


def _caps(work, component_gamma, total_gamma, fee_max):
    work.journal.update(phase="SUPPORT", completed_support=[], current_support=None)
    if type(component_gamma) is not tuple or not 1 <= len(component_gamma) <= MAX_DIMENSION:
        raise ValueError("full component dimension bound")
    for index, value in enumerate(component_gamma + (total_gamma, fee_max)):
        work.journal["current_support"] = index
        work.number(value)
        if not 0 <= value <= 4:
            raise ValueError("full declared support outside [0,4]")
        work.journal["completed_support"].append(value)
    caps = list(component_gamma)
    work.journal.update(completed_caps=caps, current_cap=None, phase="CAPS")
    for i in range(len(component_gamma)):
        for j in range(i, len(component_gamma)):
            work.journal["current_cap"] = ["A", i, j]
            caps.append(work.op("mul", component_gamma[i], component_gamma[j]))
    for i, gamma in enumerate(component_gamma):
        work.journal["current_cap"] = ["b", i]
        caps.append(work.op("mul", gamma, fee_max))
    caps.append(fee_max)
    work.journal["current_cap"] = ["d0"]
    caps.append(work.op("mul", fee_max, fee_max))
    work.journal.update(current_support=None, current_cap=None)
    return tuple(caps)


def full_grid_radius(alpha, epoch, key_count, positive_coordinates,
                     count, maximum_index, journal):
    with Work(journal, "full_coordinate_anytime_radius") as work:
        journal.update(schema="hepta.full-coordinate-grid.v1", phase="ADMISSION",
                       declared_family_size=positive_coordinates,
                       child_grid={}, family_budget_verified=False,
                       statistical_assumptions_verified=False)
        work.number(alpha)
        if not 0 < alpha < 1:
            raise ValueError("full alpha outside (0,1)")
        bounded_int(positive_coordinates, 1, MAX_FULL_COORDINATES,
                    "full positive coordinate count bound")
        one_alpha = work.op("div", alpha, F(positive_coordinates))
        journal.update(one_coordinate_alpha=one_alpha, phase="ONE_COORDINATE_GRID")
        child = grid_radius(alpha=one_alpha, epoch=epoch, key_count=key_count,
                            positive_coordinates=1, count=count,
                            maximum_index=maximum_index, journal=journal["child_grid"])
        journal.update(phase="FAMILY_ALLOCATION", completed_allocation_checks=[])
        common = work.op("div", work.op("div", alpha, F(epoch)), F(epoch + 1))
        common = work.op("div", work.op("div", common, F(key_count)), F(positive_coordinates))
        for point in child.points:
            journal["current_grid_index"] = point.index
            expected = work.op("div", work.op("div", common, F(point.index + 1)),
                               F(point.index + 2))
            if point.allocation != expected:
                raise ValueError("full family allocation identity")
            journal["completed_allocation_checks"].append(
                {"index": point.index, "expected": expected, "actual": point.allocation})
        journal.update(current_grid_index=None, family_budget_verified=True,
                       child_coordinates_are_one=True, old_family_admission_reused=False,
                       nested_work_counters_are_separate=True)
        return _finish(work, FullGridRadius(
            alpha, epoch, key_count, positive_coordinates, count, maximum_index, child))


def apply_full_radius(component_gamma, total_gamma, fee_max, unresolved_width,
                      sampling_bias, deployment_bias, radius, journal):
    with Work(journal, "full_coordinate_error_box") as work:
        journal.update(schema="hepta.full-coordinate-error-box.v1",
                       physical_attempts_verified=False, joint_law_witness_verified=False,
                       statistical_assumptions_verified=False, receipt_intervals_verified=False,
                       unknown_costs_settled=False, policy_bound_admitted=False)
        upper = _caps(work, component_gamma, total_gamma, fee_max)
        journal.update(phase="ERROR_INPUTS", current_vector=None, current_coordinate=None)
        for label, vector in (("unresolved", unresolved_width), ("sampling", sampling_bias),
                              ("deployment", deployment_bias)):
            journal["current_vector"] = label
            if type(vector) is not tuple or len(vector) != len(upper):
                raise ValueError("full error vector dimension")
            for index, value in enumerate(vector):
                journal["current_coordinate"] = index
                work.number(value)
                if value < 0:
                    raise ValueError("negative full coordinate error component")
                if label == "unresolved" and value > upper[index]:
                    raise ValueError("full pending width outside support")
        if type(radius) is not FullGridRadius:
            raise ValueError("exact FullGridRadius required")
        positive = sum(value > 0 for value in upper)
        if positive == 0 or positive != radius.positive_coordinates:
            raise ValueError("full positive coordinate family mismatch")
        journal.update(phase="RADIUS_RECHECK", radius_recheck={})
        checked = full_grid_radius(radius.alpha, radius.epoch, radius.key_count,
                                   positive, radius.count, radius.maximum_index,
                                   journal["radius_recheck"])
        if checked != radius:
            raise ValueError("full radius object does not match exact construction")
        radii, errors = [], []
        journal.update(phase="ERROR_SUM", completed_radii=radii, completed_errors=errors,
                       current_vector=None, current_coordinate=None)
        for index, (cap, width, sample, deploy) in enumerate(
                zip(upper, unresolved_width, sampling_bias, deployment_bias)):
            current = {"index": index, "radius": None, "unclipped_error": None}
            journal["current_coordinate"] = current
            r = work.op("mul", cap, radius.one_coordinate_grid.normalized_radius)
            current["radius"] = r
            e = work.op("add", work.op("add", r, width), work.op("add", sample, deploy))
            current["unclipped_error"] = e
            radii.append(r)
            errors.append(min(cap, e))
        journal.update(current_coordinate=None, radius_object_rechecked=True)
        return _finish(work, FullErrorBox(
            component_gamma, total_gamma, fee_max, upper, tuple(errors), tuple(radii),
            unresolved_width, sampling_bias, deployment_bias, radius))


def full_error_bound(component_gamma, total_gamma, fee_max, errors,
                     value_box, beta, journal):
    """Conditional uniform risk error; does not admit the input statistical errors."""
    with Work(journal, "full_coordinate_uniform_risk_error") as work:
        journal.update(schema="hepta.full-coordinate-uniform-risk-error.v1",
                       statistical_errors_admitted=False, physical_law_admitted=False,
                       joint_law_witness_checked=False, policy_bound_admitted=False)
        upper = _caps(work, component_gamma, total_gamma, fee_max)
        if type(errors) is not tuple or len(errors) != len(upper):
            raise ValueError("full error vector dimension")
        journal.update(phase="ERROR_INPUTS", current_error=None)
        for index, (error, cap) in enumerate(zip(errors, upper)):
            journal["current_error"] = index
            work.number(error)
            if not 0 <= error <= cap:
                raise ValueError("full coordinate error outside support")
        if type(value_box) is not tuple or len(value_box) != 2:
            raise ValueError("full two endpoint value box required")
        lower, upper_value = value_box
        for value in (lower, upper_value, beta):
            work.number(value)
        if not -4 <= lower <= upper_value <= 4 or not 0 <= beta <= 4:
            raise ValueError("full value box or beta outside fixed bounds")
        values = {}
        journal.update(phase="BOUND", current_error=None, completed_bound=values)
        values["payoff_lower"] = work.op(
            "sub", work.op("mul", total_gamma, min(lower, F(0))), fee_max)
        values["payoff_upper"] = work.op("mul", total_gamma, max(upper_value, F(0)))
        values["diameter"] = work.op("sub", values["payoff_upper"], values["payoff_lower"])
        values["center"] = work.op(
            "div", work.op("add", values["payoff_lower"], values["payoff_upper"]), F(2))
        B, h = max(abs(lower), abs(upper_value)), abs(values["center"])
        d = len(component_gamma)
        triangular = d * (d + 1) // 2
        em, ea = errors[:d], errors[d:d + triangular]
        eb, ec, ed = errors[d + triangular:-2], errors[-2], errors[-1]
        values["mean_error"] = work.op("add", work.op("mul", B, work.total(em)), ec)
        values["ordered_A_error"] = F(0)
        index = 0
        for i in range(d):
            for j in range(i, d):
                journal["current_A"] = [i, j, index]
                term = ea[index] if i == j else work.op("mul", F(2), ea[index])
                values["ordered_A_error"] = work.op("add", values["ordered_A_error"], term)
                index += 1
        values["centered_b_error"] = F(0)
        for i in range(d):
            journal["current_b"] = i
            term = work.op("add", eb[i], work.op("mul", h, em[i]))
            values["centered_b_error"] = work.op("add", values["centered_b_error"], term)
        t1 = work.op("mul", work.op("mul", B, B), values["ordered_A_error"])
        t2 = work.op("mul", work.op("mul", F(2), B), values["centered_b_error"])
        t3 = work.op("add", ed, work.op("mul", work.op("mul", F(2), h), ec))
        values["centered_second_error"] = work.op("add", work.op("add", t1, t2), t3)
        values["variance_error"] = work.op(
            "add", values["centered_second_error"],
            work.op("mul", values["diameter"], values["mean_error"]))
        values["risk_function_error"] = work.op(
            "add", values["mean_error"],
            work.op("mul", work.op("div", beta, F(2)), values["variance_error"]))
        values["beta_diameter"] = work.op("mul", beta, values["diameter"])
        journal.update(current_A=None, current_b=None,
                       bellman_monotonicity_numerical_condition=values["beta_diameter"] <= 1,
                       selection_loss_requires_two_model_errors=True)
        return _finish(work, DifferenceBound(
            values["payoff_lower"], values["payoff_upper"], values["mean_error"],
            values["centered_second_error"], values["variance_error"],
            values["risk_function_error"]))
