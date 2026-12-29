"""Independent arithmetic checks of fixed analytic witnesses; no optimizer."""
from fractions import Fraction as F


def check_witness(case, returned):
    routes, ceiling, expected = case["routes"], case["ceiling"], case["expected"]
    if expected["feasible"] is False:
        minimum = min(route.external_moment for route in routes)
        if not (returned["feasible"] is False and minimum == expected["minimum"]
                and minimum > ceiling and returned["minimum_external_moment"] == minimum
                and returned["ceiling"] == ceiling):
            raise AssertionError("Independent infeasibility witness failed")
        return {"minimum": minimum, "ceiling": ceiling, "strict_gap": minimum - ceiling}
    weights = expected["weights"]
    if sum(weights, F()) != 1 or any(weight < 0 for weight in weights):
        raise AssertionError("Hand witness is not normalized")
    loss = sum((weight * route.ndu_loss for weight, route in zip(weights, routes)), F())
    moment = sum((weight * route.external_moment for weight, route in zip(weights, routes)), F())
    price, intercept = expected["price"], expected["intercept"]
    gaps = tuple(route.ndu_loss + price * route.external_moment - intercept for route in routes)
    if (price < 0 or any(gap < 0 for gap in gaps) or moment > ceiling
            or any(weight * gap != 0 for weight, gap in zip(weights, gaps))
            or price * (ceiling - moment) != 0
            or loss != intercept - price * ceiling
            or (loss, moment) != (expected["loss"], expected["moment"])):
        raise AssertionError("Hand-written global lower bound is inconsistent")
    if not (returned["feasible"] is True and returned["weights"] == weights
            and returned["ndu_loss"] == loss and returned["external_moment"] == moment):
        raise AssertionError("Solver differs from the independent hand witness")
    return {"loss": loss, "moment": moment, "lower_bound": intercept - price * ceiling,
            "price": price, "intercept": intercept, "route_gaps": gaps,
            "zero_duality_gap": True, "scope": "declared rational menu"}
