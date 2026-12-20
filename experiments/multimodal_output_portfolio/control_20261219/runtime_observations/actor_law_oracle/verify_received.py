"""Post-reception exact checks; no optimizer, original scientific imports, or new proposal."""
import hashlib
import json
import os
from pathlib import Path
import resource
import subprocess
import time
from fractions import Fraction as F

HERE = Path(__file__).resolve().parent
RESEARCH = HERE.parents[1]
RUN = RESEARCH / "actor_law_oracle_v1/actual_local_v1"
REPO = RESEARCH.parents[2]


def read(path):
    return json.loads(path.read_bytes())


def frac(v):
    return F(int(v[0]), int(v[1]))


def encode(v):
    if isinstance(v, F):
        return [str(v.numerator), str(v.denominator)]
    if isinstance(v, dict):
        return {str(k): encode(x) for k, x in v.items()}
    if isinstance(v, (tuple, list)):
        return [encode(x) for x in v]
    return v


def rows(raw):
    out = []
    for r in raw:
        terms = ({j: F(int(n), int(d)) for j, n, d in r["terms"]} if isinstance(r["terms"], list)
                 else {int(j): frac(v) for j, v in r["terms"].items()})
        out.append((terms, frac(r["rhs"])))
    return out


def product(r, x):
    return sum((v * x[j] for j, v in r.items()), F(0))


def logarithm(value):
    """Independent 256-bit / 128-term outward arithmetic, not the frozen core."""
    grid, terms = 2**256, 128
    ceil = lambda n, d: -(-n // d)
    def unit(z):
        t = (z - 1) / (z + 1)
        assert 0 <= t <= F(1, 3)
        if t == 0:
            return F(0), F(0)
        lo, hi = t.numerator * grid // t.denominator, ceil(t.numerator * grid, t.denominator)
        low2, high2 = lo * lo // grid, ceil(hi * hi, grid)
        sumlo = sumhi = 0
        for j in range(terms):
            sumlo += lo // (2 * j + 1)
            sumhi += ceil(hi, 2 * j + 1)
            lo, hi = lo * low2 // grid, ceil(hi * high2, grid)
        tail = ceil(9 * grid, 4 * 257 * 3**257)
        return F(2 * sumlo, grid), F(2 * sumhi + tail, grid)
    assert value > 0
    exponent, z = 0, value
    while z < 1:
        exponent, z = exponent - 1, z * 2
    while z > 2:
        exponent, z = exponent + 1, z / 2
    lower, upper = unit(z)
    two = unit(F(2))
    return lower + exponent * two[exponent < 0], upper + exponent * two[exponent >= 0]


def main():
    started = time.monotonic()
    resource.setrlimit(resource.RLIMIT_AS, (2 * 1024**3, 2 * 1024**3))
    os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
    process, protocol = read(HERE / "LOCAL_PROCESS.json"), read(RESEARCH / "actor_law_oracle_v1/PROTOCOL.json")
    assert process["launcher_success"] and process["scientific_launches"] == 1 and process["exit_code"] == 0
    for name, spec in process["artifacts"].items():
        raw = (RESEARCH / name).read_bytes()
        assert len(raw) == spec["bytes"] and hashlib.sha256(raw).hexdigest() == spec["sha256"]
    spec = protocol["upstream"]["MAPPING.json"]
    raw = subprocess.check_output(["git", "show", protocol["upstream_commit"] + ":" + spec["path"]], cwd=REPO)
    assert hashlib.sha256(raw).hexdigest() == spec["sha256"]
    mapping, problem, objective, result = json.loads(raw), read(RUN / "PROBLEM.json"), read(RUN / "OBJECTIVE.json"), read(RUN / "RESULT.json")
    equalities, inequalities = rows(mapping["equalities"]), rows(mapping["greater_equal_inequalities"])
    cache, grid = objective["unique_exponential_intervals"], objective["grid"]
    assert grid == 2**192
    for raw_x, interval in cache.items():
        x = F(int(raw_x), 2**32)
        assert 0 <= x <= F(1, 2)
        term = total = F(1)
        for n in range(1, 41):
            term *= -x / n
            total += term
        assert F(interval[0], grid) <= total - term * x / 41 <= total <= F(interval[1], grid)
    costs = []
    for side in (0, 1):
        c = [F(0)] * 360
        for leaf in mapping["leaves"]:
            c[leaf["variable"]] += frac(leaf["chance"]) * F(cache[str(leaf["shifted_exponent_numerator_q32"])][side], 8 * grid)
        assert c == [frac(v) for v in objective["cost_lower" if side == 0 else "cost_upper"]]
        costs.append(c)
    original = objective["baseline_interval"]
    rec = lambda v: F(int(v["numerator"]), int(v["denominator"]))
    baseline_ce = [rec(original["ce_interval"][s]) for s in ("lower", "upper")]
    center = F(mapping["center_q32_raw"], 2**32)
    assert baseline_ce[0] <= center - logarithm(rec(original["partition_interval"]["upper"]))[1]
    assert baseline_ce[1] >= center - logarithm(rec(original["partition_interval"]["lower"]))[0]
    checks, variants = {}, {}
    for name, extra in problem["extra_equalities"].items():
        e = variants[name] = equalities + rows(extra)
        witness = read(RUN / (name + "_DUAL_BOUND.json"))
        y, lam = [frac(v) for v in witness["y"]], [frac(v) for v in witness["lambda"]]
        assert len(y) == len(e) and len(lam) == len(inequalities) and min(lam) >= 0
        reduced = [costs[0][j] - sum((r.get(j, F(0)) * w for (r, b), w in zip(e + inequalities, y + lam)), F(0)) for j in range(360)]
        assert min(reduced) >= 0 and reduced == [frac(v) for v in witness["column_slacks"]]
        lower = sum((b * w for (r, b), w in zip(e + inequalities, y + lam)), F(0))
        assert lower == frac(witness["cost_lower"])
        bound = result["summaries"][name]
        positive = max(lower, F(1, 8192))
        assert positive == frac(bound["cost_lower"])
        assert frac(bound["ce_upper"]) >= center - logarithm(positive)[0]
        gain = frac(bound["ce_upper"]) - baseline_ce[0]
        assert gain == frac(bound["quantized_gain_upper"]) >= 0
        assert gain + F(1, 2**32) == frac(bound["unquantized_gain_upper"])
        checks[name] = {"equalities": len(e), "dual_columns_passed": 360, "lambda_rows_passed": 392,
                        "ce_upper_display": float(frac(bound["ce_upper"])), "gain_upper_display": float(gain)}
    witness = read(RUN / "CONTINUOUS_WITNESS.json")
    x = [frac(v) for v in witness["values"]]
    assert len(x) == 360 and min(x) >= 0
    assert all(product(r, x) == b for r, b in variants["fixed_root_public_history"])
    slacks = [product(r, x) - b for r, b in inequalities]
    assert min(slacks) >= 0 and slacks == [frac(v) for v in witness["slacks"]]
    upper = sum((c * v for c, v in zip(costs[1], x)), F(0))
    assert upper == frac(witness["cost_upper"])
    alias_lower = frac(result["summaries"]["fixed_root_actor_input"]["cost_lower"])
    gap = result["alias_separation"]["continuous"]
    assert gap["strict_positive_cost_separation"] == (upper < alias_lower)
    if upper < alias_lower:
        assert frac(gap["quantized_ce_gap_lower"]) <= -logarithm(upper / alias_lower)[1]
    violation_rows = [i for i, (r, b) in enumerate(variants["fixed_root_actor_input"]) if product(r, x) != b]
    counts = []
    for start in range(0, 360, 5):
        mass = sum(x[start:start + 5], F(0)); quota = [16 * v / mass for v in x[start:start + 5]]
        k = [v.numerator // v.denominator for v in quota]
        for j in sorted(range(5), key=lambda j: (k[j] - quota[j], j))[:16 - sum(k)]:
            k[j] += 1
        counts.append(k)
    rounded = []
    for c in range(8):
        for h in range(9):
            reach = F(1) if h == 0 else F(counts[9 * c][(h - 1) // 2], 32)
            rounded.extend(reach * F(k, 16) for k in counts[9 * c + h])
    assert all(product(r, rounded) == b for r, b in variants["fixed_root_public_history"])
    failed = [{"row": i, "context": mapping["greater_equal_inequalities"][i].get("context"),
               "modality": mapping["greater_equal_inequalities"][i].get("modality"), "slack": product(r, rounded) - b}
              for i, (r, b) in enumerate(inequalities) if product(r, rounded) < b]
    assert failed and all(r["context"] is not None for r in failed)
    output = {"status": "PASS", "new_solver_calls": 0, "new_model_calls": 0, "new_proposals": 0,
              "original_artifacts_verified": len(process["artifacts"]), "independent_exp_intervals": len(cache),
              "independent_log_grid_bits": 256, "independent_log_terms": 128, "dual_checks": checks,
              "original_primal_inequalities_passed": 392, "original_quality_floors_passed": 32,
              "continuous_witness_violated_C_alias_rows": violation_rows,
              "continuous_cost_upper": upper, "continuous_ce_lower": center - logarithm(upper)[1],
              "alias_separation": gap, "single_rejected_D16_replay_floor_violations": failed,
              "replay_counts": counts, "wall_seconds": time.monotonic() - started,
              "verifier_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest()}
    with (HERE / "INDEPENDENT_RECEPTION.json").open("x") as stream:
        json.dump(encode(output), stream, indent=2, sort_keys=True)
        stream.write("\n")
    print(json.dumps(encode(output), sort_keys=True))


if __name__ == "__main__":
    main()
