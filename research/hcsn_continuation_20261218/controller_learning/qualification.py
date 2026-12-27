"""Fixed full-coordinate qualification of the boundary-history VJP wrapper."""

import numpy as np

from known import Counts, observation
from direct import inverse_target, solve_design
from bp import loss_and_gradient


def gradient_check(known, initial_vector, observed, protocol):
    counts = Counts()
    result = loss_and_gradient(known, initial_vector, [observed],
                               protocol["adam"]["loss_scale"], counts)
    manual, stencils = result["gradient"], []
    passed = True
    for step in protocol["gradient_qualification"]["steps"]:
        finite = np.zeros_like(initial_vector)
        values = []
        for j in range(len(initial_vector)):
            positive, negative = initial_vector.copy(), initial_vector.copy()
            positive[j] += step
            negative[j] -= step
            plus = loss_and_gradient(known, positive, [observed],
                protocol["adam"]["loss_scale"], counts, gradient=False)["loss"]
            minus = loss_and_gradient(known, negative, [observed],
                protocol["adam"]["loss_scale"], counts, gradient=False)["loss"]
            finite[j] = (plus - minus) / (2 * step)
            values.append({"coordinate": j, "plus": plus, "minus": minus})
        difference = np.abs(manual - finite)
        allowed = (protocol["gradient_qualification"]["absolute_tolerance"]
            + protocol["gradient_qualification"]["relative_tolerance"]
            * np.maximum(np.abs(manual), np.abs(finite)))
        one_pass = bool(np.all(difference <= allowed))
        passed = passed and one_pass
        stencils.append({"step": step, "finite_difference": finite,
                         "maximum_absolute_error": float(difference.max()),
                         "passed": one_pass, "values": values})
    detached = loss_and_gradient(known, initial_vector, [observed],
        protocol["adam"]["loss_scale"], counts, stop_messages=True)
    delta = float(np.max(np.abs(detached["gradient"] - manual)))
    detached_pass = (detached["loss"] == result["loss"]
        and delta > protocol["gradient_qualification"]["detached_minimum_difference"])
    return {"passed": bool(passed and detached_pass), "manual": manual,
            "stencils": stencils, "detached_gradient": detached["gradient"],
            "detached_maximum_gradient_difference": delta,
            "detached_forward_equal": detached["loss"] == result["loss"],
            "counts": counts.__dict__}


def guards_and_rank(known, observed, design, target, radius):
    rejections = []
    for name in ("positive_outside_chart", "negative_outside_chart",
                 "nonfinite_boundary", "wrong_initial_boundary"):
        boundary = observed["boundary"].copy()
        if name == "positive_outside_chart":
            boundary[1] = boundary[0] + 1.1 * known.profile.dt * known.velocity
        elif name == "negative_outside_chart":
            boundary[1] = boundary[0] - 1.1 * known.profile.dt * known.velocity
        elif name == "nonfinite_boundary":
            boundary[1, 0] = float("nan")
        else:
            boundary[0, 0] += 1e-8
        try:
            valid = observation(known, boundary, observed["inputs"])
            inverse_target(known, valid["boundary"], radius)
        except ValueError as error:
            rejections.append({"case": name, "reason": str(error)})
        else:
            rejections.append({"case": name, "not_rejected": True})
    duplicate = design.copy()
    first_input = 2 * known.cells
    duplicate[:, first_input + 1] = duplicate[:, first_input]
    null = np.zeros(duplicate.shape[1])
    null[first_input:first_input + 2] = [1, -1]
    rank = solve_design(known, duplicate, target)
    return {"rejections": rejections, "duplicate_input_column": rank,
            "exact_duplicate_null_residual": float(np.max(np.abs(duplicate @ null))),
            "passed": (all("not_rejected" not in v for v in rejections)
                       and rank["status"] == "rank_deficient")}

