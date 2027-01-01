"""Observation-only integer moments for the frozen two-state study."""
from fractions import Fraction as F
from math import isqrt
import itertools
import json

Q = 65536
H_MIN, H_MAX = F(1, 64), F(31, 64)
P_MIN, P_MAX = F(33, 64), F(63, 64)
R_MIN, R_MAX = (2 * P_MIN - 1) ** 2, (2 * P_MAX - 1) ** 2


def rational_grid(value):
    value = F(value)
    if value < 0:
        raise ValueError("POSITIVE_PARAMETER_REQUIRED")
    whole, remainder = divmod(value.numerator * Q, value.denominator)
    return whole + int(2 * remainder >= value.denominator)


def emission_grid_from_squared_amplitude(value):
    value = F(value)
    if not 0 < value < 1:
        raise ValueError("INTERIOR_SQUARED_AMPLITUDE_REQUIRED")
    n, d = value.numerator, value.denominator
    lower_root = isqrt((n * Q * Q) // d)
    lower = (Q + lower_root) // 2
    threshold = 2 * lower + 1 - Q
    return lower + int(n * Q * Q >= d * threshold * threshold)


def validate_observations(episodes):
    if type(episodes) is not list or len(episodes) != 64:
        raise ValueError("EXACT_64_EPISODES_REQUIRED")
    seen = set()
    for episode in episodes:
        if type(episode) is not dict or set(episode) != {"id", "observations"}:
            raise ValueError("OBSERVATIONS_ONLY_EXACT_SCHEMA")
        identity, values = episode["id"], episode["observations"]
        if type(identity) is not str or not identity or identity in seen:
            raise ValueError("UNIQUE_EPISODE_ID_REQUIRED")
        seen.add(identity)
        if type(values) is not list or len(values) != 64:
            raise ValueError("EXACT_64_OBSERVATIONS_REQUIRED")
        if any(type(x) is not int or x not in (-1, 1) for x in values):
            raise ValueError("SIGNED_INTEGER_OBSERVATION_REQUIRED")


class BlockAccumulator:
    def __init__(self):
        self.count = self.sum_u = self.sum_v = 0
        self.identities = set()

    def add(self, identity, u, v):
        if (type(identity) is not tuple or len(identity) != 2
                or type(identity[0]) is not str or not identity[0]
                or type(identity[1]) is not int or identity[1] < 0
                or identity in self.identities):
            raise ValueError("UNIQUE_BLOCK_ID_REQUIRED")
        if type(u) is not int or type(v) is not int or u not in (-1, 1) or v not in (-1, 1):
            raise ValueError("BINARY_BLOCK_MOMENTS_REQUIRED")
        self.identities.add(identity)
        self.count += 1
        self.sum_u += u
        self.sum_v += v

    def summary(self):
        return {"count": self.count, "sum_u": self.sum_u, "sum_v": self.sum_v,
                "identities": [list(x) for x in sorted(self.identities)]}


def interval_report(count, c1, c2):
    epsilon, delta = F(1, 12), F(1, 20)
    exponent = F(count) * epsilon * epsilon / 2
    term = F(1)
    exponential_lower = F(1)
    for k in range(1, 13):
        term *= exponent / k
        exponential_lower += term
    if 4 / exponential_lower > delta:
        raise ValueError("FROZEN_RATIONAL_CONFIDENCE_RADIUS_NOT_JUSTIFIED")
    report = {"delta": str(delta), "radius": str(epsilon),
              "independent_blocks_assumption": "fixed iid flip/emission triple-block model",
              "exp_lower_13_positive_terms": str(exponential_lower),
              "rigorous_failure_upper": str(4 / exponential_lower),
              "fixed_sample_size_only": True, "weight_adoption_authority": False}
    l1, u1 = max(F(-1), c1 - epsilon), min(F(1), c1 + epsilon)
    l2, u2 = max(F(-1), c2 - epsilon), min(F(1), c2 + epsilon)
    report["moment_intervals"] = [[str(l1), str(u1)], [str(l2), str(u2)]]
    if l1 <= 0 or l2 <= 0:
        return dict(report, status="UNKNOWN_NONPOSITIVE_DENOMINATOR_LOWER")
    b_lo, b_hi = max(F(1, 32), l2 / u1), min(F(31, 32), u2 / l1)
    r_lo, r_hi = max(R_MIN, l1 * l1 / u2), min(R_MAX, u1 * u1 / l2)
    if b_lo > b_hi or r_lo > r_hi:
        return dict(report, status="INCONSISTENT_INTERVAL_WITH_DECLARED_BOX")
    return dict(report, status="CONDITIONAL_OUTER_REGION",
                h_interval=[str((1 - b_hi) / 2), str((1 - b_lo) / 2)],
                squared_amplitude_interval=[str(r_lo), str(r_hi)],
                p_interval_rule="(1+sqrt(r_endpoint))/2; endpoints retained symbolically")


def fit_moments(episodes):
    validate_observations(episodes)
    central, shards = BlockAccumulator(), [BlockAccumulator() for _ in range(4)]
    for episode_index, episode in enumerate(episodes):
        values = episode["observations"]
        for start in range(0, 62, 3):
            identity = (episode["id"], start)
            u, v = values[start] * values[start + 1], values[start] * values[start + 2]
            central.add(identity, u, v)
            shards[episode_index % 4].add(identity, u, v)
    summaries = [s.summary() for s in shards]
    merged = []
    for order in itertools.permutations(range(4)):
        count = sum_u = sum_v = 0
        identities = set()
        for index in order:
            item = summaries[index]
            keys = {tuple(x) for x in item["identities"]}
            if identities.intersection(keys):
                raise ValueError("OVERLAPPING_SHARDS")
            identities.update(keys)
            count += item["count"]
            sum_u += item["sum_u"]
            sum_v += item["sum_v"]
        if (count, sum_u, sum_v, identities) != (
                central.count, central.sum_u, central.sum_v, central.identities):
            raise ValueError("EXACT_SHARD_AGGREGATION_DIFFERS")
        merged.append({"order": list(order), "count": count, "sum_u": sum_u, "sum_v": sum_v})
    if central.count != 1344:
        raise ValueError("FROZEN_BLOCK_ROSTER_DIFFERS")
    c1, c2 = F(central.sum_u, central.count), F(central.sum_v, central.count)
    result = {"schema": "hepta.regime-moment-fit.v1", "status": "NO_ESTIMATE",
              "central": central.summary(), "shards": summaries, "merge_controls": merged,
              "c1": str(c1), "c2": str(c2), "training_observations": 4096,
              "unused_tail_observations": 64, "independent_block_count": 1344,
              "block_products": 2688, "accumulator_add_calls": 2688,
              "shard_summary_json_bytes": sum(len(json.dumps(s, sort_keys=True,
                  separators=(",", ":")).encode("ascii")) for s in summaries),
              "confidence": interval_report(central.count, c1, c2),
              "uses_hidden_labels": False, "production_adoption": False}
    if not (c1 > 0 and c1 * c1 < c2 < c1):
        return dict(result, reason="INVALID_INTERIOR_MOMENT_REGION")
    h, amplitude_squared = (1 - c2 / c1) / 2, c1 * c1 / c2
    result.update(h_continuous=str(h), squared_amplitude_continuous=str(amplitude_squared))
    if not (H_MIN <= h <= H_MAX and R_MIN <= amplitude_squared <= R_MAX):
        return dict(result, reason="POINT_OUTSIDE_PREDECLARED_PARAMETER_BOX")
    h_raw = rational_grid(h)
    p_raw = emission_grid_from_squared_amplitude(amplitude_squared)
    if not (H_MIN <= F(h_raw, Q) <= H_MAX and P_MIN <= F(p_raw, Q) <= P_MAX):
        return dict(result, reason="ENCODED_PARAMETER_OUTSIDE_BOX")
    return dict(result, status="RESEARCH_POINT_CANDIDATE",
                h_raw=h_raw, p_raw=p_raw, denominator=Q,
                h_encoded=str(F(h_raw, Q)), p_encoded=str(F(p_raw, Q)),
                confidence_does_not_grant_adoption=True)
