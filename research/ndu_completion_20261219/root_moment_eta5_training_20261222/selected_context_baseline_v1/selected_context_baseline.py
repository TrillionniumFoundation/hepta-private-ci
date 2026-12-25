"""Predictable context-baseline control variate over the fixed selected-leaf API.
No full tree, optimizer, hidden RNG, extra exponential, or model mutation.
"""
import torch
import selected_leaf as core
from model import ROUTES

MAX_REDUCTION_OPS = 4 * core.MAX_BATCH * 5 * core.MAX_DRAWS + 8 * core.MAX_BATCH


def new_work():
    return dict(schema="hepta.selected-context-baseline.work.v1",
                selected=core.new_work(), selected_started=False,
                baseline_validated=False, reduction_events=[],
                scalar_attempted=0, scalar_returned=0,
                reduction_completed=False, completed=False, first_error=None)


def _baseline(value, inputs):
    core.need(isinstance(inputs, torch.Tensor) and inputs.ndim == 2,
              "baseline_inputs_rank")
    batch = len(inputs)
    core.need(1 <= batch <= core.MAX_BATCH
              and type(value) is torch.Tensor and value.device.type == "cpu"
              and value.dtype == torch.float64 and tuple(value.shape) == (batch,)
              and not value.requires_grad, "frozen_context_baseline")
    core.need(bool(torch.isfinite(value).all())
              and bool(((value >= 0) & (value <= 2)).all()), "baseline_finite_range")
    return value.detach()


def _scalar(work, name, count, operation):
    core.need(type(count) is int and 0 <= count <= MAX_REDUCTION_OPS - work["scalar_attempted"],
              "control_variate_scalar_budget")
    row = dict(name=name, scalar_ops=count, returned=False)
    work["reduction_events"].append(row)
    work["scalar_attempted"] += count
    result = operation()
    row["returned"] = True
    work["scalar_returned"] += count
    return result


def _reduce(raw, baseline, work):
    """Internal reducer; production caller supplies a completed fixed-core result."""
    batch, selected_elements = len(baseline), 0
    centered, route_mass = {}, []
    for route in ROUTES:
        row = raw["strata"][route]
        mass, proposal = row["mass"], row["proposal"].detach()
        count = mass.numel()
        selected_elements += count
        ratio = _scalar(work, route + "/mass_over_q", count, lambda: mass / proposal)
        correction = _scalar(work, route + "/baseline_mass", count,
                             lambda: baseline[:, None] * ratio)
        centered[route] = _scalar(work, route + "/centered_importance", count,
                                 lambda: row["importance_moment"] - correction)
        route_mass.append(_scalar(work, route + "/mean_mass", count,
                                  lambda: ratio.mean(-1)))
    estimated_mass = _scalar(work, "sum_route_mass", 4 * batch,
                             lambda: torch.stack(route_mass, -1).sum(-1))
    gap = _scalar(work, "one_minus_mass", batch, lambda: 1.0 - estimated_mass)
    adjustment = _scalar(work, "baseline_adjustment", batch, lambda: baseline * gap)
    estimate = _scalar(work, "centered_moment", batch,
                       lambda: raw["estimated_moment"] + adjustment)
    loss = _scalar(work, "context_mean", batch, lambda: estimate.mean())
    core.need(bool(torch.isfinite(estimate).all()) and bool(torch.isfinite(loss)),
              "finite_signed_control_variate")
    expected = 4 * selected_elements + 8 * batch
    core.need(len(work["reduction_events"]) == 25
              and work["scalar_attempted"] == work["scalar_returned"] == expected,
              "complete_control_variate_reduction")
    work["reduction_completed"] = True
    # This exact zero branch preserves the existing estimator and its AD graph.
    if bool((baseline == 0).all()):
        estimate, loss = raw["estimated_moment"], raw["loss"]
    return dict(schema="hepta.selected-context-baseline.estimate.v1",
                estimated_moment=estimate, loss=loss, baseline=baseline,
                raw_estimated_moment=raw["estimated_moment"],
                estimated_total_mass=estimated_mass,
                centered_importance=centered, strata=raw["strata"],
                estimator_can_be_negative=True)


def selected_context_baseline(model, inputs, target, label, counts, words, baseline,
                              *, work, arm="joint", static=False, greedy=False,
                              forward_mac_limit=core.MAX_FORWARD_MACS):
    """One common b(x) across all five routes, fixed before this call.
    Signed estimates are valid stochastic losses; never take their logarithm.
    Only the fixed proposal and baseline are stopped, not p or reward.
    """
    core.need(type(work) is dict and work == new_work(), "fresh_control_variate_work")
    try:
        fixed = _baseline(baseline, inputs)
        work["baseline_validated"] = True
        work["selected_started"] = True
        raw = core.selected_moment(model, inputs, target, label, counts, words,
                                   work=work["selected"], arm=arm, static=static,
                                   greedy=greedy, forward_mac_limit=forward_mac_limit)
        result = _reduce(raw, fixed, work)
        work["completed"] = True
        return result
    except BaseException as error:
        if work["first_error"] is None:
            work["first_error"] = dict(type=type(error).__name__, message=str(error)[:1000])
        raise
