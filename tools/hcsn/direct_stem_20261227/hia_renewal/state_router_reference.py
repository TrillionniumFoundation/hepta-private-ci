"""Independent continuous-image residuals and finite-time tracking envelopes."""
from dataclasses import dataclass, replace
from fractions import Fraction as F

from . import state_router as router
from . import state_router_oracle as oracle
from .native_renewal import Q
from .state_router_session import _identity

PICARD_STEPS, MAX_RADIUS = 128, F(1, 65536)


def require(condition, reason):
    if not condition:
        raise ArithmeticError(reason)


def checked_state(state):
    require(type(state) is tuple and len(state) == 8
            and all(type(word) is int and 0 <= word <= Q for word in state), "reference_state_domain")
    return state


@dataclass(frozen=True)
class ContinuousBlock:
    probability: oracle.Probability
    intervals: tuple


@dataclass(frozen=True)
class FixedPointBox:
    endpoint: str
    parameters_identity: str
    center_words: tuple
    residual_intervals: tuple
    residual_upper: F
    radius: F
    steps: int


def continuous_block(parameters, cell, values, features):
    """Independent numerical oracle; feature/value reads may be different vectors."""
    router.gain_bound(parameters)
    require(type(cell) is int and 0 <= cell < 4, "reference_cell")
    checked_state(values)
    checked_state(features)
    row = parameters.rows[cell]
    feature_pairs = tuple(zip(features[::2], features[1::2]))
    probability = oracle.probability(row, feature_pairs)
    first, second = row.support
    db, g, rb, da, ra = parameters.coefficients[cell]
    results = [[], []]
    for weight in (probability.lower, probability.upper):
        b = (weight*values[2*first]+(1-weight)*values[2*second])/Q
        a = (weight*values[2*first+1]+(1-weight)*values[2*second+1])/Q
        results[0].append((db*b+g*a+rb)/Q)
        results[1].append((da*a+ra)/Q)
    intervals = tuple((min(items), max(items)) for items in results)
    require(all(0 <= lo <= hi <= 1 for lo, hi in intervals), "continuous_image_domain")
    return ContinuousBlock(probability, intervals)


def endpoint_parameters(base):
    row = base.rows[0]
    require(row.biases == (F(0), F(0)), "registered_zero_bias_bootstrap")
    edited = replace(base, rows=(replace(row, biases=(F(1, 1024), F(0))),)+base.rows[1:])
    return (("bias_zero", base), ("bias_1/1024", edited))


def residual_box(parameters, center, endpoint, steps, journal, metrics):
    center = checked_state(center)
    bounds = []
    for cell in range(4):
        journal.append("fixed_point_residual_request", dict(endpoint=endpoint, cell=cell, center=center))
        metrics["residual_block_attempts"] += 1
        image = continuous_block(parameters, cell, center, center)
        metrics["residual_blocks_returned"] += 1
        metrics["probabilities_in_returned_residual_blocks"] += 1
        journal.append("fixed_point_residual_returned", dict(endpoint=endpoint, cell=cell, image=image))
        bounds.extend(image.intervals)
    residual = max(max(abs(F(word, Q)-low), abs(F(word, Q)-high))
                   for word, (low, high) in zip(center, bounds))
    box = FixedPointBox(endpoint, _identity(parameters), center, tuple(bounds),
                        residual, residual/(1-router.ALPHA), steps)
    journal.append("fixed_point_enclosure", box)
    require(box.radius <= MAX_RADIUS, "fixed_point_radius_exceeds_registered_limit")
    return box


class EndpointBook:
    """Exactly two registered endpoints, without cross-case/global point reuse."""
    def __init__(self, base, journal):
        router.gain_bound(base)
        self.endpoints = endpoint_parameters(base)
        self.journal, self.boxes = journal, {}
        self.metrics = dict(picard_full_map_attempts=0, picard_full_map_returned=0,
            local_evaluations_in_returned_picard_outputs=0, residual_block_attempts=0,
            residual_blocks_returned=0, probabilities_in_returned_residual_blocks=0, native_FFI_calls=0)

    def build(self):
        require(not self.boxes and not self.metrics["picard_full_map_attempts"],
                "fixed_point_book_is_single_use")
        for name, parameters in self.endpoints:
            self.journal.append("fixed_point_endpoint", dict(name=name, parameters=parameters,
                                                           identity=_identity(parameters)))
            center = (Q//2,)*8
            for iteration in range(PICARD_STEPS):
                self.journal.append("fixed_point_picard_request", dict(
                    endpoint=name, iteration=iteration, state=center))
                self.metrics["picard_full_map_attempts"] += 1
                result = router.evaluate(parameters, tuple(zip(center[::2], center[1::2])))
                self.metrics["picard_full_map_returned"] += 1
                self.metrics["local_evaluations_in_returned_picard_outputs"] += result.local_integer_evaluations
                self.journal.append("fixed_point_picard_returned", dict(
                    endpoint=name, iteration=iteration, result=result))
                center = tuple(word for pair in result.words for word in pair)
            box = residual_box(parameters, center, name, PICARD_STEPS, self.journal, self.metrics)
            self.boxes[parameters] = box
        require(self.metrics["local_evaluations_in_returned_picard_outputs"] == 1024
                and self.metrics["residual_blocks_returned"] == 8
                and self.metrics["probabilities_in_returned_residual_blocks"] == 8, "fixed_point_case_denominator")
        return tuple(self.boxes[parameters] for _, parameters in self.endpoints)

    def get(self, parameters):
        require(parameters in self.boxes and len(self.boxes) == 2, "unregistered_or_incomplete_fixed_point")
        box = self.boxes[parameters]
        require(box.parameters_identity == _identity(parameters), "fixed_point_parameter_identity")
        return box

    def snapshot(self):
        return dict(metrics=dict(self.metrics), completed_endpoints=len(self.boxes),
            uncompleted_local_evaluations=None if self.metrics["picard_full_map_attempts"] !=
                self.metrics["picard_full_map_returned"] else 0,
            uncompleted_residual_probability=None if self.metrics["residual_block_attempts"] !=
                self.metrics["residual_blocks_returned"] else 0)


def finite_envelope(contract):
    alpha, gap, nu = router.ALPHA, 1-router.ALPHA, F(3, 16384)
    constant = (contract.H+alpha*contract.D)*nu/gap+router.EPSILON+contract.P*nu
    values = []
    for index in range(contract.transitions+1):
        value = F(1) if index < contract.H+contract.D else alpha*max(
            values[index-contract.H-contract.D:index])+constant
        values.append(value)
    require(values[-1] <= F(1, 16), "finite_terminal_theoretical_envelope")
    return tuple(values)


def tracking_interval(state, box, envelope, index, *, terminal=False):
    checked_state(state)
    require(type(box) is FixedPointBox and type(box.radius) is F
            and 0 <= box.radius <= MAX_RADIUS and box.steps == PICARD_STEPS, "fixed_point_box")
    checked_state(box.center_words)
    require(type(box.residual_intervals) is tuple and len(box.residual_intervals) == 8
            and all(type(pair) is tuple and len(pair) == 2
                    and all(type(x) is F for x in pair) and 0 <= pair[0] <= pair[1] <= 1
                    for pair in box.residual_intervals), "fixed_point_interval_shape")
    actual_residual = max(max(abs(F(word, Q)-lo), abs(F(word, Q)-hi))
                          for word, (lo, hi) in zip(box.center_words, box.residual_intervals))
    require(box.residual_upper == actual_residual and box.radius == actual_residual/(1-router.ALPHA),
            "fixed_point_residual_consistency")
    require(type(envelope) is tuple and all(type(bound) is F and bound >= 0 for bound in envelope),
            "tracking_envelope")
    require(type(index) is int and 0 <= index < len(envelope), "tracking_clock")
    distance = max(F(abs(word-center), Q) for word, center in zip(state, box.center_words))
    lower, upper = max(F(0), distance-box.radius), distance+box.radius
    consistency = upper <= envelope[index]+2*box.radius
    target_pass = upper <= F(1, 16)
    result = dict(index=index, endpoint=box.endpoint, distance_to_center=distance,
        residual_radius=box.radius, error_lower=lower, error_upper=upper,
        theoretical_envelope=envelope[index], interval_readback_consistent=consistency,
        observed_exact_error=False, terminal=terminal, terminal_target_pass=target_pass if terminal else None)
    return result
