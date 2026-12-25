"""Pure functions copied verbatim from the fixed original staged evaluator."""
from fractions import Fraction as F
from interval_math import Interval as I, exp, ce, ceil_div
from exact_cost import need

DENOMINATOR=1<<208

def bump(work, key, amount=1):
    work[key] = work.get(key, 0) + amount


def interval_score(numerators, rewards, cache, work):
    values = []
    for reward in rewards:
        if reward not in cache:
            cache[reward] = exp(I.fraction(reward).times(-5))
            bump(work, "new_reward_exp_keys")
        values.append(cache[reward])
    low = sum(n * e.lo for n, e in zip(numerators, values))
    high = sum(n * e.hi for n, e in zip(numerators, values))
    answer = ce(I(low // DENOMINATOR, ceil_div(high, DENOMINATOR)))
    bump(work, "new_qplus_CE_interval_calls")
    return answer


def actual_moment(arrays, metrics, cache):
    numerators = metrics["law"][1]
    rewards = tuple(F.from_float(float(v)) for v in arrays["reward"])
    need(len(numerators) == len(rewards) == 320
         and all(type(n) is int and n >= 0 for n in numerators)
         and sum(numerators) == DENOMINATOR and all(r in cache for r in rewards),
         "full_endpoint_moment_sources")
    low = sum(n * cache[r].lo for n, r in zip(numerators, rewards))
    high = sum(n * cache[r].hi for n, r in zip(numerators, rewards))
    result = I(low // DENOMINATOR, ceil_div(high, DENOMINATOR))
    need(result.lo > 0 and ce(result) == metrics["interval"], "same_actual_leaf_CE")
    return result
