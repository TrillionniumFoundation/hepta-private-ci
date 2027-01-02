"""Pure rational sufficient bounds. This layer grants no execution authority."""
from fractions import Fraction
SCALE = 10_000_000_000
KEYS = tuple("copy_video"+str(k) for k in range(5))
WORK = dict(bound_attempts=0, completed_bounds=0, fee_terms=0, margins=0)

def require(test, message):
    if not test:
        raise ValueError(message)

def ratio(x):
    require(type(x) is Fraction and max(x.numerator.bit_length(), x.denominator.bit_length()) <= 8192,
            "bounded exact rational")
    return [str(x.numerator), str(x.denominator)]

def prefix_bounds(plans, d, upper):
    """No catalog, source, law or owner authentication is asserted by this kernel."""
    WORK["bound_attempts"] += 1
    require(type(plans) is list and len(plans) == 5 and
            [p["key"] for p in plans] == list(KEYS), "all five ordered copy prefixes")
    require(type(d) is Fraction and type(upper) is Fraction and 0 < d <= upper <= 1,
            "exact inverse derivative bounds inside the fixed contract")
    ratio(d); ratio(upper)
    fees = []
    for k, plan in enumerate(plans):
        require(plan["image_mode"] == "copy" and type(plan["video"]) is int and plan["video"] == k and
                type(plan["steps"]) is list and len(plan["steps"]) == 8,
                "fixed eight-slot prefix shape")
        row = []
        for t, step in enumerate(plan["steps"]):
            fee = step["fee_rate_ticks"]
            require(type(step["slot"]) is int and step["slot"] == t and type(fee) is int and 0 <= fee <= SCALE//32,
                    "actual or hypothetical in-domain slot fee")
            row.append(fee)
        fees.append(row)
    powers = [upper**(t+1) for t in range(8)]
    records = []
    for k in range(4):
        delta = Fraction(31*(4-k), 256)
        ticks = SCALE*delta
        require(ticks.denominator == 1, "integer terminal-difference quantization bridge")
        differences = [max(fees[4][t]-fees[k][t], 0) for t in range(8)]
        penalty = Fraction(0)
        for t, value in enumerate(differences):
            WORK["fee_terms"] += 1
            penalty += powers[t]*value/SCALE
        margin = delta*d**8 - penalty
        WORK["margins"] += 1
        records.append(dict(key=KEYS[k], target=KEYS[4], minimum_terminal_gain=ratio(delta),
            minimum_terminal_gain_ticks=ticks.numerator,
            positive_full_minus_prefix_fee_ticks=differences,
            terminal_contribution_lower=ratio(delta*d**8), fee_penalty_upper=ratio(penalty),
            strict_generation_advantage_lower=ratio(margin), passed=margin > 0))
    WORK["completed_bounds"] += 1
    return dict(authority="DENY_ALL", schema="hepta.copy-prefix-rational-bounds.v1",
        derivative_lower=ratio(d), derivative_upper=ratio(upper), scale=SCALE,
        formula="delta_k*d**8-sum(K**(t+1)*positive_fee_difference[t]/S)",
        all_four_strictly_positive=all(r["passed"] for r in records), margins=records,
        kernel_has_no_catalog_or_owner_authentication=True)
