"""Exact closed rational interval intersected with a one-coordinate sphere.
Source-only preparation. Finite F32 *numeric values* have one rank for zero.
No F64 arithmetic, sqrt, model/DP, solver, dataset read, or checkpoint write.
"""
from fractions import Fraction as F
import rational_f32 as rn

K = 0x7f7fffff
LAST_RANK = 2 * K
SIGN = 0x80000000
MAG = 0x7fffffff

def need(ok, why):
    if not ok: raise ValueError(why)

def add(count, key, amount=1):
    count[key] = count.get(key, 0) + amount

def finite_word_rank(word):
    need(type(word) is int and 0 <= word < 1 << 32 and (word & MAG) <= K,
         "finite original F32 word")
    mag = word & MAG
    return K - mag if word & SIGN else K + mag

def rank_word(rank):
    need(type(rank) is int and 0 <= rank <= LAST_RANK, "finite unique-value rank")
    return SIGN | (K-rank) if rank < K else rank-K

def rank_value(rank):
    return rn.f32_value(rank_word(rank))

def rounded_numeric_rank(target, count):
    need(type(target) is F, "exact target")
    add(count, "auxiliary_direct_rational_RN32_intents")
    word = rn.round_rational_to_f32(target, zero_sign=0)
    need(rn.verify_rational_nearest_even(target, word, zero_sign=0),
         "unchanged independent nearest-even verification")
    add(count, "auxiliary_direct_rational_RN32_completed")
    add(count, "auxiliary_RN32_neighbour_checks")
    return finite_word_rank(word)

def linear_rank_interval(lower, upper, count):
    """Exact ceil_F32(lower), floor_F32(upper), with infinity excluded."""
    need(type(lower) is F and type(upper) is F, "finite exact rational linear interval")
    if lower > upper:
        return {"empty": True, "reason": "empty_real_linear_interval"}
    minimum, maximum = rank_value(0), rank_value(LAST_RANK)
    if lower > maximum or upper < minimum:
        return {"empty": True, "reason": "linear_interval_outside_finite_F32_range"}
    if lower <= minimum:
        lo = 0
    else:
        lo = rounded_numeric_rank(lower, count)
        if rank_value(lo) < lower:
            lo += 1
            add(count, "linear_endpoint_adjacent_rank_adjustments")
    if upper >= maximum:
        hi = LAST_RANK
    else:
        hi = rounded_numeric_rank(upper, count)
        if rank_value(hi) > upper:
            hi -= 1
            add(count, "linear_endpoint_adjacent_rank_adjustments")
    if lo > hi:
        return {"empty": True, "reason": "no_F32_in_real_linear_interval",
                "first_permitted_rank": lo, "last_permitted_rank": hi}
    need(0 <= lo <= hi <= LAST_RANK and lower <= rank_value(lo)
         and rank_value(hi) <= upper, "closed exact representable linear interval")
    if lo:
        need(rank_value(lo-1) < lower, "strictly excluded preceding value")
    if hi < LAST_RANK:
        need(rank_value(hi+1) > upper, "strictly excluded following value")
    add(count, "linear_rank_intervals_nonempty")
    return {"empty": False, "lower_rank": lo, "upper_rank": hi}

def nearest_rank(target, lo, hi, count):
    """Nearest numeric F32 on [lo,hi]; exact ties use RN-even."""
    need(type(target) is F and 0 <= lo <= hi <= LAST_RANK, "exact target/rank segment")
    left, right = rank_value(lo), rank_value(hi)
    if target <= left:
        chosen = lo
    elif target >= right:
        chosen = hi
    else:
        # The target is between finite representable endpoints: no overflow.
        chosen = rounded_numeric_rank(target, count)
    need(lo <= chosen <= hi, "nearest representable value remains in closed segment")
    add(count, "nearest_rank_selections")
    return chosen

def squared_ball_member(rank, center, radius_squared, count):
    value = rank_value(rank)
    difference = value-center
    add(count, "exact_ball_squared_comparisons")
    return difference*difference <= radius_squared

def sphere_rank_interval(lower, upper, center, radius_squared, count, budget):
    """Complete feasible F32 rank interval, or exact emptiness for this family."""
    need(all(type(x) is F for x in (lower, upper, center, radius_squared)),
         "exact rational interval, center and squared radius")
    add(count, "one_coordinate_sphere_interval_calls")
    if radius_squared < 0:
        return {"empty": True, "reason": "negative_remaining_radius_squared",
                "radius_squared_exact": str(radius_squared)}
    linear = linear_rank_interval(lower, upper, count)
    if linear["empty"]:
        return dict(linear, radius_squared_exact=str(radius_squared))
    a, z = linear["lower_rank"], linear["upper_rank"]
    c = nearest_rank(center, a, z, count)
    budget("coordinate_ball_nearest_center", 0)
    # On the finite line segment this c minimizes squared distance to center.
    if not squared_ball_member(c, center, radius_squared, count):
        add(count, "coordinate_ball_nearest_center_refusals")
        return {"empty": True, "reason": "nearest_linear_F32_outside_ball",
                "linear_lower_rank": a, "linear_upper_rank": z,
                "nearest_center_rank": c, "nearest_center_word": "%08x" % rank_word(c),
                "radius_squared_exact": str(radius_squared)}
    left_steps = right_steps = 0
    if squared_ball_member(a, center, radius_squared, count):
        lo = a
    else:
        # c is admitted. On [a,c], ball membership is false then true.
        bad, good = a, c
        while good-bad > 1:
            budget("coordinate_ball_lower_binary_search", left_steps)
            mid = (bad+good)//2
            if squared_ball_member(mid, center, radius_squared, count):
                good = mid
            else:
                bad = mid
            left_steps += 1
            need(left_steps <= 32, "finite lower rank search")
        lo = good
    if squared_ball_member(z, center, radius_squared, count):
        hi = z
    else:
        # On [c,z], ball membership is true then false.
        good, bad = c, z
        while bad-good > 1:
            budget("coordinate_ball_upper_binary_search", right_steps)
            mid = (good+bad)//2
            if squared_ball_member(mid, center, radius_squared, count):
                good = mid
            else:
                bad = mid
            right_steps += 1
            need(right_steps <= 32, "finite upper rank search")
        hi = good
    add(count, "ball_lower_binary_search_steps", left_steps)
    add(count, "ball_upper_binary_search_steps", right_steps)
    need(a <= lo <= c <= hi <= z and squared_ball_member(lo, center, radius_squared, count)
         and squared_ball_member(hi, center, radius_squared, count), "exact admitted interval endpoints")
    if lo > a:
        need(not squared_ball_member(lo-1, center, radius_squared, count), "lower neighbor excluded")
    if hi < z:
        need(not squared_ball_member(hi+1, center, radius_squared, count), "upper neighbor excluded")
    add(count, "one_coordinate_F32_intervals_nonempty")
    return {"empty": False, "lower_rank": lo, "upper_rank": hi,
            "lower_word": "%08x" % rank_word(lo), "upper_word": "%08x" % rank_word(hi),
            "linear_lower_rank": a, "linear_upper_rank": z,
            "nearest_center_rank": c, "lower_binary_steps": left_steps,
            "upper_binary_steps": right_steps, "radius_squared_exact": str(radius_squared),
            "sqrt_evaluations": 0}

def objective_optimal_word(q0, interval, baseline_word, count):
    """One implicit scalar family optimum, not a whole model/checkpoint."""
    need(not interval["empty"], "nonempty complete F32 family interval")
    finite_word_rank(baseline_word)
    rank = nearest_rank(q0, interval["lower_rank"], interval["upper_rank"], count)
    word = rank_word(rank)  # canonical +0 for the unique zero numeric rank
    if rank == K and (baseline_word & MAG) == 0:
        word = baseline_word  # explicitly preserve a baseline signed zero
    need(finite_word_rank(word) == rank, "zero policy preserves the chosen numeric value")
    add(count, "implicit_one_coordinate_family_optima")
    return word
