"""Cost and loss audit of the frozen eight-source replay. No raw dialogue access."""
from hashlib import sha256
import json
from math import floor, fsum, isclose, log, sqrt
from pathlib import Path
from statistics import median

UPSTREAM = Path(__file__).resolve().parent.parent / "neuro_joint/relay/online_feedback"
DIGESTS = {
    "results.json": "95166cd2816bd46841925b9e5458dc50f84c8d94591ffcb03766f2d4a9fe3ae2",
    "timing.json": "954ad6dd7d61be1f163e99d0d4f47a644851f598e35fe759ddabda9f3b40df31",
}
ARMS = ("mixed", "matched")


def check(ok, message):
    if not ok:
        raise ValueError(message)


def read(name):
    data = (UPSTREAM / name).read_bytes()
    check(sha256(data).hexdigest() == DIGESTS[name], name)
    return json.loads(data)


def mean(xs):
    return fsum(xs) / len(xs)


def stats(values):
    return dict(mean=mean(values), median=median(values), min=min(values), max=max(values))


def subset_bounds(n, k, control, candidate):
    """Sharp bounds on the SUM of gains using just two marginal loss sums."""
    check(0 <= k <= n and 0 <= control <= n and 0 <= candidate <= n, "subset")
    omitted = n - k
    low = max(0, control - omitted) - min(k, candidate)
    high = min(k, control) - max(0, candidate - omitted)
    return low, high


def action_cost(p, y, threshold):
    """Cost of a binary decision, scaled to FP + FN = 1."""
    if p >= threshold:
        return threshold * (1 - y)
    return (1 - threshold) * y


def threshold_counterexample():
    y = (1, 0)
    values = {}
    for name, probabilities in (("control", (0.51, 0.49)), ("candidate", (0.49, 0.1))):
        pairs = list(zip(probabilities, y, strict=True))
        brier = mean([(p - label)**2 for p, label in pairs])
        values[name] = dict(brier=brier, uniform_threshold=brier / 2,
                            fixed_half=mean([action_cost(p, label, 0.5) for p, label in pairs]))
    return values


def future_gate(effect, n, alpha=0.025):
    """Fixed-horizon one-sided Hoeffding sensitivity for differences in [-1,1]."""
    check(0 < effect <= 1 and n > 0 and 0 < alpha < 1, "gate")
    c = 2 * log(1 / alpha)
    return dict(alpha=alpha, radius=sqrt(c / n),
                hypothetical_lower=effect - sqrt(c / n),
                groups_for_strict_positive_at_same_effect=floor(c / effect**2) + 1)


def gains(scores, ref):
    post, first, rest = scores["post"], scores["sources"][0], scores["sources"][1:]
    n = post["dialogues"]
    check(first[ref] == first["mixed"] and len(rest) == 7, "first")
    check(sum(x["dialogues"] for x in rest) == n, "dialogues")
    for arm in ("mixed", ref):
        pooled = fsum(x[arm] * x["dialogues"] for x in rest) / n
        check(isclose(post[arm], pooled, rel_tol=0, abs_tol=1e-12), "pooling")
    # Upstream reported candidate minus reference. Reverse the quantiles too.
    raw, left, right = scores["paired"][ref]
    delta = -raw
    check(isclose(post[ref] - post["mixed"], delta, rel_tol=0, abs_tol=1e-12), "delta")
    check(0 < -right < delta < -left, "paired interval")
    s = [x[ref] - x["mixed"] for x in rest]
    b, c = n * post[ref], n * post["mixed"]
    # Exhibit the first sign reversal even while respecting all seven source means.
    r = floor(n * delta)
    witnesses = {}
    for omit in (r, r + 1):
        x = rest[0]
        m = x["dialogues"]
        bounds = subset_bounds(m, m - omit, m * x[ref], m * x["mixed"])
        other = fsum(t["dialogues"] * (t[ref] - t["mixed"]) for t in rest[1:])
        sharp = subset_bounds(n, n - omit, b, c)
        check(all(isclose(v + other, j, rel_tol=0, abs_tol=1e-10)
                  for v, j in zip(bounds, sharp, strict=True)), "source witness")
        witnesses[str(omit)] = list(sharp)
    return dict(dialogues=n, gain=delta, descriptive_95=[-right, -left],
                sum_gain=n * delta, sum_descriptive_95=[-n * right, -n * left],
                uniform_threshold_gain=delta / 2, source_means=s,
                omitted_dialogues_to_sum_bounds=witnesses,
                future_design_only=future_gate(delta, n))


def resources(out, clock):
    """One paired row per seed and repeat. Preserve Adam's single replay charge."""
    check(out["seeds"].keys() == clock["seeds"].keys(), "seeds")
    check(all(out["gates"].values()), "upstream gates")
    pairs = []
    wire = {}
    for seed, repeats in clock["seeds"].items():
        check(len(repeats) == out["repeats"], "repeats")
        for times in repeats:
            record = {"seed": seed}
            for arm in ARMS:
                meter = out["seeds"][seed][arm]
                tick = times[arm]
                for leg in ("complete", "clean"):
                    frame = meter[leg]
                    size = sum(v for k, v in frame.items() if k not in ("rows", "batches", "total"))
                    check(size == frame["total"], "wire")
                    check(frame["batches"] == tick[leg]["batches"]["samples"], "batches")
                check(tick["complete"]["ns"] + tick["withdraw_ns"] == tick["combined_ns"], "sum")
                if arm == "matched":
                    check(tick["withdraw_ns"] == tick["clean"]["ns"] and
                          meter["withdraw_bytes"] == meter["clean"]["total"], "Adam replay")
                counts = dict(full=meter["complete"]["total"], withdraw=meter["withdraw_bytes"],
                              clean=meter["clean"]["total"])
                check(wire.setdefault(arm, counts) == counts, "byte stability")
                record[arm] = dict(full=tick["complete"]["ns"] / 1e9,
                                   withdraw=tick["withdraw_ns"] / 1e9,
                                   clean=tick["clean"]["ns"] / 1e9)
            pairs.append(record)
    return wire, pairs


def changes(pair, wire, audit, per_mb=0.0):
    """Intercept and slope in withdrawal probability, in wall-second equivalents."""
    check(0 <= audit <= 1 and per_mb >= 0, "price or audit")
    def diff(x):
        m, a = x["mixed"], x["matched"]
        return m["full"] - a["full"], m["withdraw"] - a["withdraw"] + audit * m["clean"]
    t, b = diff(pair), diff(wire)
    return tuple(x + per_mb * y / 1e6 for x, y in zip(t, b, strict=True))


def frontier(rows, wire, audit, per_mb=0.0):
    terms = [changes(r, wire, audit, per_mb) for r in rows]
    start, slope = map(mean, zip(*terms, strict=True))
    end = [x + y for x, y in terms]
    root = -start / slope if slope else None
    return dict(intercept=start, slope=slope, endpoint=stats(end),
                lower_cost_at_end=sum(v < 0 for v in end),
                tie_in_unit_interval=root if root is not None and 0 <= root <= 1 else None)


def economics(delta, n, pre, fixed, marginal, adoption, price):
    """Signed expected net gain and algebraic ties, with zero exposure handled."""
    check(n >= 0 and 0 <= adoption <= 1 and price >= 0, "adoption")
    margin = price * delta - marginal
    benefit = n * margin - fixed
    quantity = n * adoption * delta
    cost = pre + adoption * (fixed + n * marginal)
    return dict(net=adoption * benefit - pre,
                price_tie=cost / quantity if quantity else None,
                adoption_tie=pre / benefit if benefit else None,
                volume_tie=(pre + adoption * fixed) / (adoption * margin)
                if adoption * margin else None)


def accounting():
    out, clock = read("results.json"), read("timing.json")
    wire, rows = resources(out, clock)
    gains_by_ref = {key: gains(out["scores"], key) for key in ("baseline", "matched")}
    adam = gains_by_ref["matched"]
    seconds = {arm: {k: stats([x[arm][k] for x in rows]) for k in wire[arm]} for arm in ARMS}
    diff = [x["mixed"]["full"] - x["matched"]["full"] for x in rows]
    full = dict(**stats(diff), faster=sum(x < 0 for x in diff))
    gain = adam["sum_gain"]
    gross = gains_by_ref["baseline"]["sum_gain"]
    per_unit = dict(full_s_increment_vs_adam=mean(diff) / gain,
                    full_s_increment_vs_adam_effect_only=[
                        mean(diff) / z for z in reversed(adam["sum_descriptive_95"])],
                    full_s_gross_mixed_per_gain_vs_Q8=seconds["mixed"]["full"]["mean"] / gross,
                    bytes_gross_mixed_per_gain_vs_Q8=wire["mixed"]["full"] / gross)
    curves = {}
    for q in (0, 0.5, 1):
        curves[str(q)] = dict(wall=frontier(rows, wire, q),
                              wall_by_seed={k: frontier([x for x in rows if x["seed"] == k], wire, q)
                                            for k in clock["seeds"]},
                              byte_slope=wire["mixed"]["withdraw"] - wire["matched"]["withdraw"]
                              + q * wire["mixed"]["clean"])
    # Arbitrary prices for sensitivity. A replay of the original size is hypothetical.
    pricing = dict(per_mb=0.01, withdrawal=0.1, audit=1, validation=0.1, fixed=0.2,
                   marginal=1e-5, price=0.05, n=adam["dialogues"])
    line = frontier(rows, wire, pricing["audit"], pricing["per_mb"])
    pre = line["intercept"] + pricing["withdrawal"] * line["slope"] + pricing["validation"]
    # A rectangular sensitivity set, not a joint confidence interval.
    observed_pre = []
    for row in rows:
        t, w = changes(row, wire, pricing["audit"], pricing["per_mb"])
        observed_pre.append(t + pricing["withdrawal"] * w + pricing["validation"])
    scenarios = {}
    for rho in (0, 0.5, 1):
        def evaluate(d, cost=pre):
            return economics(d, pricing["n"], cost, pricing["fixed"], pricing["marginal"],
                             rho, pricing["price"])
        effects = adam["descriptive_95"]
        rectangle = [evaluate(d, cost)["net"] for d in effects for cost in observed_pre]
        scenarios[str(rho)] = dict(**evaluate(adam["gain"]),
                                   net_effect_only=[evaluate(d)["net"] for d in effects],
                                   net_effect_and_clock_range=[min(rectangle), max(rectangle)])
    setup = dict(bytes=out["setup"], ns=clock["setup"], read_ns=clock["read_ns"])
    return dict(inputs=DIGESTS, observed_gains=gains_by_ref, paired_runs=len(rows), seconds=seconds,
                setup_shared=setup, bytes=wire, paired_full_difference_s=full,
                per_sum_gain=per_unit, withdrawal_curves_by_audit_rate=curves,
                synthetic_counterexample=threshold_counterexample(),
                hypothetical=dict(parameters=pricing, pre_adoption=pre, by_adoption_probability=scenarios))


if __name__ == "__main__":
    print(json.dumps(accounting(), sort_keys=True, indent=1, allow_nan=False))
