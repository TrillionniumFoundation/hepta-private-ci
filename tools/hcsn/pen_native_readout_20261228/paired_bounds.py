"""Fixed-roster sensitivity bounds for two bounded losses. No imputation or admission."""

from collections import Counter
from fractions import Fraction

if __package__:
    from . import paired_budget
else:
    import paired_budget


def _rational(value):
    if type(value) not in (str, int, Fraction):
        raise ValueError("expected an integer, rational string or Fraction")
    try:
        return Fraction(value)
    except (ValueError, ZeroDivisionError) as exc:
        raise ValueError("invalid rational") from exc


def _relation(low, high, margin, radius_squared):
    def above(x):
        return x > margin and (x - margin)**2 > radius_squared

    if above(low):
        return "all_above"
    if above(high):
        return "unresolved"
    return "none_above"


def identify(weights, roster, reports, *, margin=0):
    """Return sharp finite-panel bounds. A missing report and a timeout are distinct.

    Roster rows are (cluster, stratum index, number of scheduled pairs).
    Reports are (cluster, pair index, arm, loss). None records an explicit
    timeout. Absent arms have no report. Each loss is in [0, 1].
    """
    if not isinstance(weights, (list, tuple)):
        raise ValueError("supply weights in frozen order")
    w = tuple(map(_rational, weights))
    m = _rational(margin)
    if not w or min(w) <= 0 or sum(w) != 1 or not 0 <= m <= 1:
        raise ValueError("positive weights summing to one and margin in [0, 1] required")

    counts = [0] * len(w)
    clusters = {}
    for cluster, h, size in roster:
        if type(cluster) is not str or not cluster or cluster in clusters:
            raise ValueError("cluster IDs must be unique nonempty strings")
        if type(h) is not int or not 0 <= h < len(w) or type(size) is not int or size <= 0:
            raise ValueError("invalid stratum or cluster size")
        counts[h] += 1
        clusters[cluster] = (h, size)
    if not all(counts):
        raise ValueError("each stratum needs a scheduled cluster")

    pairs = sum(size for _, size in clusters.values())
    arms = ("baseline", "candidate")
    timed_out = Counter()
    seen = set()
    known = {arm: set() for arm in arms}
    sums = {arm: Fraction(0) for arm in arms}
    mass = {arm: Fraction(0) for arm in arms}
    for cluster, index, arm, value in reports:
        if type(cluster) is not str or cluster not in clusters or arm not in arms:
            raise ValueError("unregistered cluster or arm")
        h, size = clusters[cluster]
        if type(index) is not int or not 0 <= index < size:
            raise ValueError("index outside the scheduled pairs")
        key = (cluster, index, arm)
        if key in seen:
            raise ValueError("duplicate arm report")
        seen.add(key)
        if value is None:
            timed_out[arm] += 1
            continue
        loss = _rational(value)
        if not 0 <= loss <= 1:
            raise ValueError("loss outside [0, 1]")
        weight = w[h] / (counts[h] * size)
        known[arm].add((cluster, index))
        sums[arm] += weight * loss
        mass[arm] += weight

    arm_bounds = {}
    for arm in arms:
        observed = len(known[arm])
        arm_bounds[arm] = {
            "observed": observed,
            "timeout": timed_out[arm],
            "absent": pairs - observed - timed_out[arm],
            "low": str(sums[arm]),
            "high": str(sums[arm] + 1 - mass[arm]),
        }
    left, right = known["baseline"], known["candidate"]
    low = sums["baseline"] - sums["candidate"] - (1 - mass["candidate"])
    high = sums["baseline"] - sums["candidate"] + (1 - mass["baseline"])
    unknown_clusters = clusters.keys() - {c for c, _ in left | right}
    return {
        "weights": list(map(str, w)),
        "counts": counts,
        "margin": str(m),
        "pairs": pairs,
        "both": len(left & right),
        "baseline_only": len(left - right),
        "candidate_only": len(right - left),
        "neither": pairs - len(left | right),
        "clusters_without_observations": len(unknown_clusters),
        "clusters_without_reports": len(clusters) - len({c for c, _, _ in seen}),
        "arms": arm_bounds,
        "effect": [str(low), str(high)],
        "unknown_arm_mass": str(high - low),
        "margin_relation": _relation(low, high, m, 0),
    }


def plan(weights, variance_caps, gap, *, width_cap, margin=0, alpha="1/20",
         beta="1/5", mode="paired"):
    """Plan for a prespecified maximum total weight of unresolved arms."""
    gap, cap, margin = map(_rational, (gap, width_cap, margin))
    if not 0 <= cap < gap or margin + gap > 1:
        raise ValueError("require 0 <= width_cap < gap and margin + gap <= 1")
    budget = paired_budget.minimum(weights, variance_caps, gap - cap, margin=margin,
                                   alpha=alpha, beta=beta, mode=mode)
    return {"target_gap": str(gap), "width_cap": str(cap), "budget": budget}


def assess(design, roster, reports):
    """Compare every completion to a frozen research cutoff. No production decision."""
    budget = design["budget"]
    expected = plan(budget["weights"], budget["variance_caps"], design["target_gap"],
                    width_cap=design["width_cap"], margin=budget["margin"],
                    alpha=budget["alpha"], beta=budget["beta"], mode=budget["mode"])
    if expected != design:
        raise ValueError("inconsistent planning arithmetic")
    result = identify(budget["weights"], roster, reports, margin=budget["margin"])
    if result["counts"] != budget["counts"]:
        raise ValueError("roster does not match the planned allocation")
    low, high = map(Fraction, result["effect"])
    radius_squared = Fraction(budget["a"]) * Fraction(budget["scale"])
    result["radius_squared"] = str(radius_squared)
    result["cutoff_relation"] = _relation(low, high, Fraction(budget["margin"]), radius_squared)
    result["within_width_cap"] = Fraction(result["unknown_arm_mass"]) <= Fraction(design["width_cap"])
    return result
