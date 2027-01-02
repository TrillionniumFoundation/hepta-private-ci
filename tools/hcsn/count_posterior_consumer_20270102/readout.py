"""PCT1 count-frame consumer for the existing truncated-Beta reference model.

This module reads bytes and produces numerical advice only. A matching digest,
valid count table, or committed marker does not authenticate an observation,
provide an owner lease, authorize a state install, or settle a cost.
"""

from dataclasses import dataclass
from fractions import Fraction
import hashlib
import struct

from tools.hcsn.continuous_prior_reference_20261231.continuous_count import (
    ContinuousCountBayes,
    State,
    exact_int,
    integral_table,
)


FRAME_BYTES = 66688
FRAME_WORDS = 8320
PROFILE = "hepta.pct1.truncated-beta-readout.v1"


@dataclass(frozen=True)
class CountReadout:
    """Exact joint/readout plus a state consumable by the unchanged reference."""

    model_id: str
    frame_sha256: str
    history: tuple
    joint: tuple
    evidence: Fraction
    forecast_plus: Fraction
    posterior_plus: Fraction
    posterior_p_mean: Fraction
    posterior_h_mean: Fraction
    covariance_p_sign: Fraction
    covariance_h_sign: Fraction
    covariance_p_h: Fraction
    reference_state: State


def _moments(ratios):
    """Normalized moments E[x^s (1-x)^(n-s)] from the original exact ratios."""
    rows = [(Fraction(1),)]
    for n, previous in enumerate(ratios):
        row = [rows[n][0] * (1 - previous[0])]
        row.extend(rows[n][s - 1] * previous[s - 1] for s in range(1, n + 2))
        rows.append(tuple(row))
    return tuple(rows)


def _decode(raw, history):
    if type(raw) is not bytes or len(raw) != FRAME_BYTES:
        raise ValueError("complete immutable PCT1 frame required")
    if type(history) is not tuple or len(history) > 64 or any(
        type(symbol) is not int or symbol not in (0, 1) for symbol in history
    ):
        raise ValueError("exact binary history of at most 64 symbols required")
    t = len(history)
    if (
        raw[:4] != b"PCT1"
        or struct.unpack_from("<7I", raw, 4) != (1, 1, t, 66560, 64, 2, 64)
        or any(raw[32:64])
        or raw[64:128] != bytes(history) + bytes(64 - t)
    ):
        raise ValueError("frame header, cursor, or exact history differs")
    words = struct.unpack_from("<8320Q", raw, 128)
    plane = 1 if t == 0 else 1 << (t - 1)
    totals = [0, 0]
    for index, value in enumerate(words):
        sign, local = divmod(index, 4160)
        flips, correct = divmod(local, 65)
        active = (flips == correct == 0) if t == 0 else (flips < t and correct <= t)
        if value > plane or (not active and value):
            raise ValueError("count outside the declared PCT1 domain")
        totals[sign] += value
    if totals != [plane, plane]:
        raise ValueError("separate sign-plane totals differ")

    # The native ABI checks domain and totals, not reachability. This readout
    # boundary independently binds *all* cells to the exact supplied prefix;
    # it still cannot authenticate who observed that prefix.
    counts = {(0, 0, 0): 1, (1, 0, 0): 1}
    for index, symbol in enumerate(history):
        following = {}
        for (sign, flips, correct), count in counts.items():
            for flip in ((0, 1) if index else (0,)):
                next_sign = sign ^ flip
                key = next_sign, flips + flip, correct + int(next_sign == symbol)
                following[key] = following.get(key, 0) + count
        counts = following
    for index, value in enumerate(words):
        sign, local = divmod(index, 4160)
        flips, correct = divmod(local, 65)
        if value != counts.get((sign, flips, correct), 0):
            raise ValueError("count table does not match the exact history")
    return words


def read_count_frame(
    raw,
    *,
    expected_history,
    expected_frame_sha256,
    horizon=64,
    p_alpha=1,
    p_beta=1,
    h_alpha=1,
    h_beta=1,
):
    """Read one complete frame, preserving the existing model's time semantics.

    Histories use the PCT1 codes 0/1, while ContinuousCountBayes.step uses -1/+1.
    The returned forecast concerns the *next* observation. At t=0 the first
    observation has no hazard trial; at t>=1 there are exactly t-1 past trials.
    At the declared horizon this read-only forecast remains defined, but the
    original reference's step still refuses to advance beyond its horizon.

    The supplied pin detects byte mismatches; the caller must obtain its own
    original receipt and current owner/version validation before any install.
    """
    if type(expected_frame_sha256) is not str or len(expected_frame_sha256) != 64 or any(
        char not in "0123456789abcdef" for char in expected_frame_sha256
    ):
        raise ValueError("canonical frame SHA256 required")
    if (type(raw) is not bytes or len(raw) != FRAME_BYTES
            or hashlib.sha256(raw).hexdigest() != expected_frame_sha256):
        raise ValueError("frame bytes differ from the supplied pin")
    words = _decode(raw, expected_history)
    model = ContinuousCountBayes(horizon, p_alpha, p_beta, h_alpha, h_beta)
    t = exact_int(len(expected_history), 0, model.horizon, "count cursor")
    # Reuse the existing positive binomial-integration tables. No F64 ratio or
    # unnormalized count is used in the exact evidence/posterior calculation.
    p_ratios = integral_table(p_alpha, p_beta, "upper", horizon)
    h_ratios = integral_table(h_alpha, h_beta, "lower", horizon)
    p_moments, h_moments = _moments(p_ratios), _moments(h_ratios)
    coordinates = (
        [(sign, 0, 0) for sign in range(2)]
        if t == 0
        else [(sign, flips, correct) for sign in range(2)
              for flips in range(t) for correct in range(t + 1)]
    )
    h_trials = max(0, t - 1)
    weights = tuple(
        Fraction(words[(sign * 64 + flips) * 65 + correct], 2)
        * h_moments[h_trials][flips] * p_moments[t][correct]
        for sign, flips, correct in coordinates
    )
    evidence = sum(weights, Fraction())
    if evidence <= 0:
        raise ArithmeticError("strictly positive evidence required")
    joint = tuple(weight / evidence for weight in weights)
    plus = mean_p = mean_h = mean_pz = mean_hz = mean_ph = forecast = Fraction()
    for (sign, flips, correct), mass in zip(coordinates, joint, strict=True):
        if not mass:
            continue
        p = p_ratios[t][correct]
        h = h_ratios[h_trials][flips]
        z = 2 * sign - 1
        plus += mass * sign
        mean_p += mass * p
        mean_h += mass * h
        mean_pz += mass * p * z
        mean_hz += mass * h * z
        mean_ph += mass * p * h
        future_flip = h if t else Fraction()
        same_sign_plus = p if sign else 1 - p
        forecast += mass * ((1 - future_flip) * same_sign_plus
                            + future_flip * (1 - same_sign_plus))
    if sum(joint, Fraction()) != 1 or not 0 < forecast < 1:
        raise ArithmeticError("normalized joint and interior forecast required")
    mean_z = 2 * plus - 1
    state = State(model.identity, t, tuple(float(mass) for mass in joint))
    model.validate(state)
    return CountReadout(
        model.identity, expected_frame_sha256, expected_history, joint, evidence,
        forecast, plus, mean_p, mean_h, mean_pz - mean_p * mean_z,
        mean_hz - mean_h * mean_z, mean_ph - mean_p * mean_h, state,
    )
