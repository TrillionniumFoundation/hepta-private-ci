"""Temporal V2 time-constant credit and exact fixed-input edit comparison.

The derivative belongs to the unquantized implicit-Euler shadow. Actual Q61
state/Q24 output edits are replayed with integer semantics. These values are
numerical evidence, never Sparse eligibility, owner authority or adoption.
"""

from dataclasses import asdict, dataclass
from fractions import Fraction
import hashlib
import json

Q = 1 << 24
F = 1 << 37
H = 8 * Q
MAX_TAU = 86_400_000_000
U64_MAX = (1 << 64) - 1
MAX_REFERENCE_STEPS = 512


def integer(value, low, high, name):
    if type(value) is not int or not low <= value <= high:
        raise ValueError(name)


def digest(value, name):
    if (type(value) is not str or len(value) != 64 or value == "0" * 64
            or any(c not in "0123456789abcdef" for c in value)):
        raise ValueError(name)


def identity(domain, value):
    payload = json.dumps(value, sort_keys=True, separators=(",", ":"),
                         allow_nan=False).encode()
    return hashlib.sha256(domain.encode() + b"\0" + payload).hexdigest()


def trunc_div(numerator, denominator):
    if denominator <= 0:
        raise ValueError("denominator")
    return (1 if numerator >= 0 else -1) * (abs(numerator) // denominator)


def integrate_q61(old, drive, tau, elapsed):
    """Same safe algebra and complete-value toward-zero rounding as Rust V2."""
    denominator = tau + elapsed
    numerator = tau * (old - drive)
    quotient = trunc_div(numerator, denominator)
    remainder = numerator - quotient * denominator
    base = drive + quotient
    if base > 0 and remainder < 0:
        return base - 1
    if base < 0 and remainder > 0:
        return base + 1
    return base


@dataclass(frozen=True)
class TraceConfig:
    model_digest: str
    normalization_digest: str
    generation: int
    width: int
    time_constant_micros: int

    def validate(self):
        digest(self.model_digest, "model")
        digest(self.normalization_digest, "normalization")
        integer(self.generation, 1, U64_MAX, "generation")
        integer(self.width, 1, 256, "width")
        integer(self.time_constant_micros, 1, MAX_TAU, "tau")

    def rust_config_digest(self):
        self.validate()
        payload = b"hepta.cell.temporal-trace.config.v2"
        payload += bytes.fromhex(self.model_digest)
        payload += bytes.fromhex(self.normalization_digest)
        for value in (self.generation, self.width, self.time_constant_micros, 37):
            payload += value.to_bytes(8, "big")
        return hashlib.sha256(payload).hexdigest()


@dataclass(frozen=True)
class RunBinding:
    source_header_digest: str
    scope_digest: str
    objective_digest: str
    body_digest: str
    runtime_digest: str
    clock_epoch_digest: str
    run_digest: str
    writer_epoch: int

    def validate(self):
        for name, value in asdict(self).items():
            if name != "writer_epoch":
                digest(value, name)
        integer(self.writer_epoch, 0, U64_MAX, "writer_epoch")


@dataclass(frozen=True)
class Tick:
    sequence: int
    monotonic_micros: int
    input_digest: str
    ndu_digest: str
    drive_q24: tuple
    prediction_q24: tuple


@dataclass(frozen=True)
class FrozenRun:
    config: TraceConfig
    binding: RunBinding
    ticks: tuple

    def validate(self):
        self.config.validate()
        self.binding.validate()
        if type(self.ticks) is not tuple or not 1 <= len(self.ticks) <= MAX_REFERENCE_STEPS:
            raise ValueError("reference transcript length")
        previous_time = 0
        for sequence, tick in enumerate(self.ticks, 1):
            integer(tick.sequence, sequence, sequence, "sequence")
            integer(tick.monotonic_micros, previous_time + 1, U64_MAX, "time")
            digest(tick.input_digest, "input")
            digest(tick.ndu_digest, "ndu")
            for values in (tick.drive_q24, tick.prediction_q24):
                if type(values) is not tuple or len(values) != self.config.width:
                    raise ValueError("drive/prediction width")
                for value in values:
                    integer(value, -H, H, "drive/prediction range")
            previous_time = tick.monotonic_micros

    def prefix_digest(self, sequence):
        self.validate()
        integer(sequence, 1, len(self.ticks), "action sequence")
        return identity("hepta.research.temporal-v2.fixed-prefix.v1", {
            "config": self.config.rust_config_digest(),
            "binding": asdict(self.binding),
            "ticks": [asdict(t) for t in self.ticks[:sequence]],
        })


@dataclass(frozen=True)
class ReplayPoint:
    sequence: int
    monotonic_micros: int
    state_q61: tuple
    output_q24: tuple
    shadow_q24: tuple
    tangent_q24_per_micro: tuple
    second_q24_per_micro2: tuple
    state_error_bound_q24: Fraction


def replay(run, tau=None, through=None):
    """Fresh-seed replay; never mix a candidate config with an old checkpoint."""
    run.validate()
    tau = run.config.time_constant_micros if tau is None else tau
    integer(tau, 1, MAX_TAU, "counterfactual tau")
    through = len(run.ticks) if through is None else through
    integer(through, 1, len(run.ticks), "through")
    points = []
    for tick in run.ticks[:through]:
        if not points:
            state = tuple(d * F for d in tick.drive_q24)
            shadow = tuple(Fraction(d) for d in tick.drive_q24)
            tangent = second = (Fraction(0),) * run.config.width
            radius = Fraction(0)
        else:
            old = points[-1]
            dt = tick.monotonic_micros - old.monotonic_micros
            a = Fraction(tau, tau + dt)
            first_a = Fraction(dt, (tau + dt) ** 2)
            second_a = Fraction(-2 * dt, (tau + dt) ** 3)
            state = tuple(integrate_q61(x, d * F, tau, dt)
                          for x, d in zip(old.state_q61, tick.drive_q24))
            shadow = tuple(a * x + (1 - a) * d
                           for x, d in zip(old.shadow_q24, tick.drive_q24))
            tangent = tuple(a * e + first_a * (x - d)
                            for e, x, d in zip(old.tangent_q24_per_micro,
                                              old.shadow_q24, tick.drive_q24))
            second = tuple(a * h + 2 * first_a * e + second_a * (x - d)
                           for h, e, x, d in zip(old.second_q24_per_micro2,
                                                old.tangent_q24_per_micro,
                                                old.shadow_q24, tick.drive_q24))
            radius = a * old.state_error_bound_q24 + Fraction(1, F)
        points.append(ReplayPoint(
            tick.sequence, tick.monotonic_micros, state,
            tuple(trunc_div(x, F) for x in state), shadow, tangent, second, radius))
    return tuple(points)


def curvature_bounds(run, lower_tau, upper_tau, through):
    """Uniform analytic |d2 shadow / d tau2| bound on the entire tau interval."""
    run.validate()
    integer(lower_tau, 1, MAX_TAU, "lower tau")
    integer(upper_tau, lower_tau, MAX_TAU, "upper tau")
    integer(through, 1, len(run.ticks), "through")
    first = [Fraction(0)] * run.config.width
    second = first.copy()
    low_drive = list(run.ticks[0].drive_q24)
    high_drive = low_drive.copy()
    for old, tick in zip(run.ticks[:through], run.ticks[1:through]):
        dt = tick.monotonic_micros - old.monotonic_micros
        a = Fraction(upper_tau, upper_tau + dt)
        da = Fraction(dt, (lower_tau + dt) ** 2)
        dda = Fraction(2 * dt, (lower_tau + dt) ** 3)
        for j, drive in enumerate(tick.drive_q24):
            distance = max(abs(low_drive[j] - drive), abs(high_drive[j] - drive))
            second[j] = a * second[j] + 2 * da * first[j] + dda * distance
            first[j] = a * first[j] + da * distance
            low_drive[j] = min(low_drive[j], drive)
            high_drive[j] = max(high_drive[j], drive)
    return tuple(second)


@dataclass(frozen=True)
class ActionCredit:
    prefix_digest: str
    config_digest: str
    binding_digest: str
    sequence: int
    monotonic_micros: int
    output_q24: tuple
    tangent_q24_per_micro: tuple

    def validate(self):
        """Require exact schema types before Python numeric equality or JSON."""
        if type(self) is not ActionCredit:
            raise ValueError("action credit type")
        for name in ("prefix_digest", "config_digest", "binding_digest"):
            digest(getattr(self, name), name)
        integer(self.sequence, 1, U64_MAX, "credit sequence")
        integer(self.monotonic_micros, 1, U64_MAX, "credit time")
        if (type(self.output_q24) is not tuple
                or not 1 <= len(self.output_q24) <= 256
                or type(self.tangent_q24_per_micro) is not tuple
                or len(self.tangent_q24_per_micro) != len(self.output_q24)):
            raise ValueError("credit vector type/width")
        for value in self.output_q24:
            integer(value, -H, H, "credit output")
        if any(type(value) is not Fraction for value in self.tangent_q24_per_micro):
            raise ValueError("credit tangent type")

    def subject_digest(self):
        ActionCredit.validate(self)
        value = asdict(self)
        value["tangent_q24_per_micro"] = [
            [v.numerator, v.denominator] for v in self.tangent_q24_per_micro]
        return identity("hepta.research.temporal-v2.action-credit.v1", value)


def action_credit(run, sequence):
    point = replay(run, through=sequence)[-1]
    return ActionCredit(
        run.prefix_digest(sequence), run.config.rust_config_digest(),
        identity("hepta.research.temporal-v2.run-binding.v1", asdict(run.binding)),
        sequence, point.monotonic_micros, point.output_q24,
        point.tangent_q24_per_micro)


@dataclass(frozen=True)
class Feedback:
    action_subject_digest: str
    available_monotonic_micros: int
    max_delay_micros: int
    target_q24: tuple


def compare_tau_edit(run, credit, feedback, candidate_tau):
    """Bind delayed feedback and compare exact fixed-prefix squared readout error.

    Caller-provided bindings are checked for consistency, not authenticated.
    Counterfactual drives stay frozen; this is not on-policy future task utility.
    """
    run.validate()
    integer(candidate_tau, 1, MAX_TAU, "candidate tau")
    ActionCredit.validate(credit)
    digest(feedback.action_subject_digest, "feedback action subject")
    original = action_credit(run, credit.sequence)
    original_subject = original.subject_digest()
    if (credit != original or credit.subject_digest() != original_subject
            or feedback.action_subject_digest != original_subject):
        raise ValueError("stale or altered action/config/lineage")
    integer(feedback.available_monotonic_micros, credit.monotonic_micros,
            U64_MAX, "feedback time")
    integer(feedback.max_delay_micros, 0, U64_MAX, "feedback max delay")
    if feedback.available_monotonic_micros - credit.monotonic_micros > feedback.max_delay_micros:
        raise ValueError("expired feedback")
    if type(feedback.target_q24) is not tuple or len(feedback.target_q24) != run.config.width:
        raise ValueError("feedback width")
    for target in feedback.target_q24:
        integer(target, -H, H, "target")
    old = replay(run, through=credit.sequence)[-1]
    new = replay(run, tau=candidate_tau, through=credit.sequence)[-1]
    tau = run.config.time_constant_micros
    delta_tau = candidate_tau - tau
    curvature = curvature_bounds(run, min(tau, candidate_tau), max(tau, candidate_tau),
                                 credit.sequence)
    projection = 0 if credit.sequence == 1 else 2
    error_bounds = tuple(
        old.state_error_bound_q24 + new.state_error_bound_q24 + projection
        + Fraction(delta_tau ** 2, 2) * bound for bound in curvature)
    predicted_response = tuple(delta_tau * e for e in old.tangent_q24_per_micro)
    actual_response = tuple(b - a for a, b in zip(old.output_q24, new.output_q24))
    if any(abs(actual - predicted) > bound for actual, predicted, bound in
           zip(actual_response, predicted_response, error_bounds)):
        raise ArithmeticError("response exceeds analytic bound")
    old_loss = Fraction(sum((a - t) ** 2 for a, t in zip(old.output_q24, feedback.target_q24)),
                        run.config.width * Q ** 2)
    new_loss = Fraction(sum((a - t) ** 2 for a, t in zip(new.output_q24, feedback.target_q24)),
                        run.config.width * Q ** 2)
    return {
        "schema": "hepta.research.temporal-v2.finite-edit.v1",
        "action_subject_digest": original_subject,
        "baseline_config_digest": credit.config_digest,
        "baseline_tau": tau,
        "candidate_tau": candidate_tau,
        "actual_response_q24": actual_response,
        "shadow_response_hint_q24": predicted_response,
        "response_error_bound_q24": error_bounds,
        "baseline_loss": old_loss,
        "candidate_loss": new_loss,
        "observed_loss_reduction": old_loss - new_loss,
        "improves_observed_squared_error": new_loss < old_loss,
        "owner_adoption": False,
        "future_net_benefit": None,
    }
