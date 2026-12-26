"""Finite F64 decoder preimages, sigmoid boundaries, and safe-union predicates."""
from fractions import Fraction as F
import math
import struct
import numpy as np
import belief_intervals as I
from union_review_f64_action_preimage import action_preimage


BOX = F(1, 16)
MUTABLE = np.r_[np.arange(144, 192), 195]
PROTECTED = np.r_[np.arange(144), np.arange(192, 195)]


def sigmoid(value):
    return float(1/(1+np.exp(-np.clip(float(value), -700, 700))))


def first(scores, legal):
    return max((i for i in range(6) if legal[i]), key=lambda i: scores[i])


def scores(fixed, probability):
    return [*fixed, 1-2*probability, 2*probability-1]


def safety(probability, parent, fixed, legal, lower, upper):
    p, p0, lo, hi = map(F, (probability, parent, lower, upper))
    old, new = first(scores(fixed, parent), legal), first(scores(fixed, probability), legal)
    brier = max((p-p0)*(p+p0-2*lo), (p-p0)*(p+p0-2*hi)) <= 0
    stopping = new == old if old < 4 else new >= 4
    sign = old < 4 or new == old or (new == 5 and lo >= F(1, 2)) or (new == 4 and hi <= F(1, 2))
    return {"brier": brier, "stopping": stopping, "sign": sign,
            "passed": brier and stopping and sign, "parent_action": old, "action": new}


def valid_interval_point(iv, p):
    x = F(p)
    return ((x > iv.lower if iv.lower_open else x >= iv.lower)
            and (x < iv.upper if iv.upper_open else x <= iv.upper))


def qualify_probability_endpoints(brier, action, row):
    bounds = action_preimage(row["fixed_q"], row["mask"], action)
    if bounds is None:
        return None
    interval = I.Interval(F(bounds[0]), F(bounds[1])).intersect(brier)
    low, high = interval.project(-1), interval.project(2)
    if low is None or high is None:
        return None
    for probability in (low, high):
        checked = safety(probability, row["planning_parent_probability"], row["fixed_q"],
                         row["mask"], row["q_lower"], row["q_upper"])
        assert valid_interval_point(interval, probability) and checked["passed"] and checked["action"] == action
    return low, high, {"method": "F64_decoder_preimage_intersect_exact_Brier",
                       "lower_hex": low.hex(), "upper_hex": high.hex(),
                       "decoder_preimage": list(bounds)}


def inverse_endpoint(p, side):
    """Check this NumPy sigmoid and both adjacent F64 input values explicitly."""
    if side == "lower" and p <= sigmoid(-700) or side == "upper" and p >= sigmoid(700):
        return None, {"saturated_unbounded": True, "steps": 0}
    assert 0 < p < 1 and side in ("lower", "upper")
    mask, sign = (1 << 64)-1, 1 << 63
    def ordered(value):
        word = struct.unpack("<Q", struct.pack("<d", value))[0]
        return mask ^ word if word & sign else word | sign
    def floating(key):
        word = mask ^ key if key < sign else key ^ sign
        return struct.unpack("<d", struct.pack("<Q", word))[0]
    left, right = ordered(-700.), ordered(700.)
    steps = 0
    if side == "lower":
        while left < right:
            middle = (left+right)//2
            if sigmoid(floating(middle)) >= p:
                right = middle
            else:
                left = middle+1
            steps += 1
        z = floating(left)
        neighbor = math.nextafter(z, -math.inf)
        assert sigmoid(neighbor) < p <= sigmoid(z)
    else:
        while left < right:
            middle = (left+right+1)//2
            if sigmoid(floating(middle)) <= p:
                left = middle
            else:
                right = middle-1
            steps += 1
        z = floating(left)
        neighbor = math.nextafter(z, math.inf)
        assert sigmoid(z) <= p < sigmoid(neighbor)
    assert steps <= 64
    return z, {"saturated_unbounded": False, "steps": steps, "z_hex": z.hex(),
               "sigmoid_z": sigmoid(z), "neighbor_hex": neighbor.hex(),
               "sigmoid_neighbor": sigmoid(neighbor)}


def rounded_down(value):
    result = float(value)
    return math.nextafter(result, -math.inf) if F(result) > value else result


def inward_body(parent, delta):
    body = parent.copy()
    for index, proposed in zip(MUTABLE, delta):
        old = float(parent[index])
        low_exact, high_exact = F(old)-BOX, F(old)+BOX
        low, high = float(low_exact), float(high_exact)
        if F(low) < low_exact:
            low = math.nextafter(low, math.inf)
        if F(high) > high_exact:
            high = math.nextafter(high, -math.inf)
        body[index] = min(max(float(old+float(proposed)), low), high)
    return body


def parameter_contract(parent, body):
    differences = [F(float(body[i]))-F(float(parent[i])) for i in MUTABLE]
    protected = np.array_equal(body[PROTECTED].view("<u8"), parent[PROTECTED].view("<u8"))
    return {"protected_147_bit_identical": protected,
            "actual_max_abs_change": str(max(map(abs, differences))),
            "actual_norm2": str(sum(x*x for x in differences)),
            "changed_mutable_words": int(np.count_nonzero(body[MUTABLE].view("<u8") != parent[MUTABLE].view("<u8"))),
            "box_passed": max(map(abs, differences)) <= BOX,
            "passed": protected and max(map(abs, differences)) <= BOX}


def saved_feature_validation(parent, body, rows):
    W0, b0 = parent[:192].reshape(4, 48), parent[192:]
    W1, b1 = body[:192].reshape(4, 48), body[192:]
    counts = {ref: dict(brier=0, stopping=0, sign=0, any=0) for ref in ("archived_p_with_replayed_Q", "same_producer_parent")}
    protected_q_mismatches = drift = 0
    for row in rows:
        hidden = np.asarray(row["phi"][:-1])
        out0, out1 = W0 @ hidden+b0, W1 @ hidden+b1
        p0, p1 = sigmoid(out0[3]), sigmoid(out1[3])
        fixed = [0., *out0[:3].tolist()]
        protected_q_mismatches += int(not np.array_equal(out0[:3].view("<u8"), out1[:3].view("<u8")))
        drift += int(F(p0) != F(row["parent"]))
        for ref, base in (("archived_p_with_replayed_Q", row["parent"]), ("same_producer_parent", p0)):
            result = safety(p1, base, fixed, row["mask"], row["q_lower"], row["q_upper"])
            for key in ("brier", "stopping", "sign"):
                counts[ref][key] += int(not result[key])
            counts[ref]["any"] += int(not result["passed"])
    return {"saved_feature_parent_head_matvecs": len(rows), "saved_feature_candidate_head_matvecs": len(rows),
            "full_original_Actor_forwards": 0, "parent_probability_drift_rows": drift,
            "protected_q_bit_mismatch_rows": protected_q_mismatches, "failures": counts,
            "original_Actor_validation_pending": True,
            "same_producer_joint_passed": counts["same_producer_parent"]["any"] == 0 and protected_q_mismatches == 0,
            "mixed_archived_reference_joint_passed": counts["archived_p_with_replayed_Q"]["any"] == 0 and protected_q_mismatches == 0}
