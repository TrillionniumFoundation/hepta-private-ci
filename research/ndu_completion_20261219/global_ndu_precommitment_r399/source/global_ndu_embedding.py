"""Exact two-parameter embedding of the global terminal NDU objective.
Conditional moment algebra only; no transition law, model or policy is admitted.
"""
from dataclasses import dataclass
from fractions import Fraction as F

from joint_moment_state import Evaluation, Work

MAX_SCALE = F(64)
MAX_GRID_POINTS = 17


@dataclass(frozen=True)
class EmbeddedValue:
    mean: F
    variance: F
    eta: F
    scale: F
    terminal_expectation: F
    outer_constant: F
    value: F


@dataclass(frozen=True)
class OuterGridBound:
    payoff_lower: F
    payoff_upper: F
    eta_mesh: F
    scale_mesh: F
    scale_maximum: F
    grid_pairs: int
    optimization_error_upper_bound: F


def _parameters(work, journal, beta, delta, payoff_box):
    prefix = journal["parameter_admission"]
    for name, value in (("beta", beta), ("delta", delta)):
        prefix["current"] = name
        work.number(value)
        prefix[name] = value
    if not 0 <= beta <= 4 or not 0 < delta <= 4:
        raise ValueError("beta or delta outside fixed support")
    prefix["current"] = "payoff_box"
    if type(payoff_box) is not tuple or len(payoff_box) != 2:
        raise ValueError("two exact payoff endpoints required")
    lower, upper = payoff_box
    for name, value in (("lower", lower), ("upper", upper)):
        prefix["current"] = name
        work.number(value)
        prefix[name] = value
    if not -4 <= lower <= upper <= 4:
        raise ValueError("payoff box outside [-4,4]")
    prefix["current"] = None
    return lower, upper


def _start(journal):
    journal.update(schema="hepta.global-ndu-embedding.v1",
                   parameter_admission={}, evaluation_admission={},
                   grids={}, completed_fraction_stages={}, prepared_result=None,
                   conditional_on_valid_terminal_law=True,
                   terminal_law_admitted=False, global_policy_optimum_claimed=False)


def embedding_value(evaluation, beta, delta, eta, scale, payoff_box, journal):
    """Return E[Y-beta*(Y-eta)^2/(2*scale)] plus its outer constant."""
    with Work(journal, "global_ndu_embedding_value") as work:
        _start(journal)
        lower, upper = _parameters(work, journal, beta, delta, payoff_box)
        prefix = journal["evaluation_admission"]
        prefix["current"] = "type"
        if type(evaluation) is not Evaluation:
            raise ValueError("exact Evaluation required")
        for name in ("mean", "second", "variance"):
            prefix["current"] = name
            value = getattr(evaluation, name)
            work.number(value)
            prefix[name] = value
        if not lower <= evaluation.mean <= upper or evaluation.variance < 0:
            raise ValueError("evaluation outside declared payoff support")
        square = work.op("mul", evaluation.mean, evaluation.mean)
        actual_variance = work.op("sub", evaluation.second, square)
        prefix["recomputed_variance"] = actual_variance
        if actual_variance != evaluation.variance:
            raise ValueError("inconsistent evaluation moments")
        left = work.op("sub", evaluation.mean, lower)
        right = work.op("sub", upper, evaluation.mean)
        maximum_variance = work.op("mul", left, right)
        prefix["maximum_supported_variance"] = maximum_variance
        if evaluation.variance > maximum_variance:
            raise ValueError("variance outside bounded moment support")
        for name, value in (("eta", eta), ("scale", scale)):
            prefix["current"] = name
            work.number(value)
            prefix[name] = value
        if not lower <= eta <= upper or not F(1) <= scale <= MAX_SCALE:
            raise ValueError("embedding parameter outside fixed support")
        prefix["current"] = None
        stages = journal["completed_fraction_stages"]
        offset = work.op("sub", evaluation.mean, eta)
        stages["mean_offset"] = offset
        centered = work.op("add", evaluation.variance, work.op("mul", offset, offset))
        stages["mean_square_distance"] = centered
        coefficient = work.op("div", beta, work.op("mul", F(2), scale))
        stages["quadratic_coefficient"] = coefficient
        terminal = work.op("sub", evaluation.mean, work.op("mul", coefficient, centered))
        stages["terminal_expectation"] = terminal
        beta_delta = work.op("mul", beta, delta)
        scale_sum = work.op("add", scale, work.op("div", F(1), scale))
        constant = work.op("sub", beta_delta,
                           work.op("mul", work.op("div", beta_delta, F(2)), scale_sum))
        stages["outer_constant"] = constant
        value = work.op("add", terminal, constant)
        stages["embedded_value"] = value
        result = EmbeddedValue(evaluation.mean, evaluation.variance, eta, scale,
                               terminal, constant, value)
        journal["prepared_result"] = result
        return work.finish(result)


def outer_grid_bound(beta, delta, payoff_box, eta_grid, scale_grid, journal):
    """Bound only outer discretization error; inner/evaluation errors are separate."""
    with Work(journal, "global_ndu_outer_grid_bound") as work:
        _start(journal)
        lower, upper = _parameters(work, journal, beta, delta, payoff_box)
        meshes = {}
        for name, values in (("eta", eta_grid), ("scale", scale_grid)):
            row = {"values": [], "current_index": None, "maximum_gap": F(0)}
            journal["grids"][name] = row
            if type(values) is not tuple or not 1 <= len(values) <= MAX_GRID_POINTS:
                raise ValueError("finite exact parameter grid required")
            for index, value in enumerate(values):
                row["current_index"] = index
                work.number(value)
                if (name == "eta" and not lower <= value <= upper) or (
                        name == "scale" and not F(1) <= value <= MAX_SCALE):
                    raise ValueError("grid coordinate outside parameter support")
                if index:
                    gap = work.op("sub", value, values[index - 1])
                    if gap <= 0:
                        raise ValueError("strictly increasing parameter grid required")
                    row["maximum_gap"] = max(row["maximum_gap"], gap)
                row["values"].append(value)
            row["current_index"] = None
            meshes[name] = row["maximum_gap"]
        if eta_grid[0] != lower or eta_grid[-1] != upper or scale_grid[0] != 1:
            raise ValueError("complete parameter interval endpoints required")
        stages = journal["completed_fraction_stages"]
        diameter = work.op("sub", upper, lower)
        square = work.op("mul", diameter, diameter)
        required_square = work.op("add", F(1), work.op("div", square, work.op("mul", F(4), delta)))
        actual_square = work.op("mul", scale_grid[-1], scale_grid[-1])
        stages.update(required_scale_square=required_square, actual_scale_square=actual_square)
        if actual_square < required_square:
            raise ValueError("scale grid misses uniform variance envelope")
        eta_error = work.op("mul", meshes["eta"], meshes["eta"])
        scale_error = work.op("mul", delta, work.op("mul", meshes["scale"], meshes["scale"]))
        total = work.op("add", eta_error, scale_error)
        bound = work.op("mul", work.op("div", beta, F(8)), total)
        stages["outer_discretization_bound"] = bound
        result = OuterGridBound(lower, upper, meshes["eta"], meshes["scale"],
                                scale_grid[-1], len(eta_grid) * len(scale_grid), bound)
        journal["prepared_result"] = result
        return work.finish(result)
