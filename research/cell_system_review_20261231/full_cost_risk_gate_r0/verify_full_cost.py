"""Fixed exhaustive numerical tests and retrospective diagnostics; no new evidence gate."""
from copy import deepcopy
from fractions import Fraction as F
import hashlib
import json
from pathlib import Path
import sys
import time

import full_cost_gate as G


def main(output):
    if output.exists():
        raise FileExistsError("preserve the original run")
    started = time.monotonic()
    source = G.ROOT / "q16_action_r2/value_bridge/FROZEN_LEARNING_INPUTS_R0.json"
    raw = source.read_bytes()
    assert hashlib.sha256(raw).hexdigest() == "38444e4c3091987117b7acd183ad3cdda165d92ecbffcc291f2d834d58105a55"
    frozen = json.loads(raw)
    catalog, base = frozen["catalog"], G.A.Q // 2
    checks = []

    def check(name, ok):
        checks.append({"name": name, "passed": bool(ok)})
        if not ok:
            raise AssertionError(name)

    def refuses(call):
        try:
            call()
        except (ValueError, TypeError):
            return True
        return False

    def statement(plan):
        return {"scope": G.SCOPE, "plan_sha256": G.digest(plan), "source_pins": G.PINS,
                "risk_claim": "each_future_conditional_law_in_declared_closed_D5_interval",
                "cost_claim": "all_categories_are_explicit_utility_upper_bounds"}

    source_bytes = G.canonical({"catalog": catalog, "candidate_word": G.A.Q // 4, "baseline_word": base})
    plan = {"catalog": catalog, "candidate_word": G.A.Q // 4, "baseline_word": base,
            "risk_domain_words": [G.A.Q // 4, G.A.Q // 4], "fee": [0, 1], "future_uses": 1,
            "unit": G.UNIT, "costs": {key: {"one_time": [0, 1], "per_use_upper": [0, 1]}
                                       for key in G.CATEGORIES},
            "source_record_sha256": hashlib.sha256(source_bytes).hexdigest()}
    first = G.qualify(plan, statement(plan), source_bytes)
    check("fixed known-law fixture can pass conditionally without deploying",
          first["conditional_numerical_pass"] and not first["deployment_authorized"])
    lower = F(*map(int, first["net_lower"]))
    costed = deepcopy(plan)
    costed["costs"]["failed_search"]["one_time"] = [lower.numerator, lower.denominator]
    equal = G.qualify(costed, statement(costed), source_bytes)
    check("failed search cost at the exact lower-bound equality prevents acceptance",
          equal["net_lower"] == ["0", "1"] and not equal["conditional_numerical_pass"])
    costed["future_uses"] = 2
    twice = G.qualify(costed, statement(costed), source_bytes)
    check("explicit two-use amortization changes the same fixed example",
          twice["conditional_numerical_pass"] and twice["minimum_sufficient_uses"] == 2)
    omitted, negative = 0, 0
    for category in G.CATEGORIES:
        bad = deepcopy(plan)
        del bad["costs"][category]
        omitted += refuses(lambda: G.qualify(bad, statement(bad), source_bytes))
        bad = deepcopy(plan)
        bad["costs"][category]["per_use_upper"] = [-1, 1]
        negative += refuses(lambda: G.qualify(bad, statement(bad), source_bytes))
    check("every omitted category and negative cost is refused", omitted == negative == len(G.CATEGORIES))
    mismatches = 0
    for key, value in [("future_uses", 2), ("fee", [1, 200]), ("risk_domain_words", [base, base]),
                       ("candidate_word", base), ("unit", "USD")]:
        bad = deepcopy(plan)
        bad[key] = value
        mismatches += refuses(lambda: G.qualify(bad, statement(plan), source_bytes))
    check("stale source domain fee use count or unit cannot reuse the old statement", mismatches == 5)
    check("missing statement and changed actual source bytes are refused",
          refuses(lambda: G.qualify(plan, None, source_bytes))
          and refuses(lambda: G.qualify(plan, statement(plan), source_bytes + b"\n")))
    check("unknown cost and boolean future count are refused",
          refuses(lambda: G.qualify({**plan, "future_uses": True}, statement(plan), source_bytes))
          and refuses(lambda: G.rational([None, 1])))
    # Independent rational atanh expansion; no production log implementation is called.
    def series(x):
        value = 2 * sum((x ** (2*k+1) / (2*k+1) for k in range(96)), F(0))
        return value, value + 2*x**193 / (193*(1-x*x))
    log2 = series(F(1, 3))
    def reference_log(r):
        exponent = 0
        while r >= 2:
            r /= 2
            exponent += 1
        while r < 1:
            r *= 2
            exponent -= 1
        lo, hi = series((r-1)/(r+1))
        return (lo+exponent*log2[0], hi+exponent*log2[1]) if exponent >= 0 else (
            lo+exponent*log2[1], hi+exponent*log2[0])
    independent = []
    for policy in (G.A.Q // 4, base):
        values = []
        for history in range(32):
            w = F(1)
            for depth in range(5):
                indices = [i for i in range(32) if i >> (5-depth) == history >> (5-depth)]
                masses = [(G.A.Q-policy)*u+policy*v for u, v in catalog]
                total = sum(masses[i] for i in indices)
                plus = sum(masses[i] for i in indices if (i >> (4-depth)) & 1)
                real = F(2*plus-total, total) * G.A.ACTION_Q
                floor = real // 1
                nearest = min((floor, floor+1), key=lambda k: (abs(real-k), k % 2))
                w *= 1 + F(nearest, G.A.ACTION_Q) * (1 if history >> (4-depth) & 1 else -1)
            values.append(w)
        independent.append(values)
    logs = [reference_log(c/b) for c, b in zip(*independent)]
    check("all 32 path log bounds contain independent Fraction series",
          all(F(int(a), G.L.SCALE) <= lo <= hi <= F(int(b), G.L.SCALE)
              for (a, b), (lo, hi) in zip(first["path_log_intervals_q128"], logs)))
    whole = G.bound_domain(catalog, G.A.Q // 4, base, [G.A.Q//4, 3*G.A.Q//4], F(0))
    check("checking only favorable endpoint would miss full-domain rejection", int(whole["upper_q128"]) < 0)
    endpoint_lowers = []
    for theta in (F(G.A.Q, 4), F(3*G.A.Q, 4)):
        endpoint_lowers.append(sum(F((G.A.Q-theta)*u+theta*v, G.A.Q*G.A.D5)*lo
                                   for (u, v), (lo, hi) in zip(catalog, logs)))
    for weight in (F(0), F(1, 7), F(1, 3), F(1, 2), F(5, 7), F(1)):
        theta = (1-weight)*G.A.Q/4 + weight*3*G.A.Q/4
        value = sum(F((G.A.Q-theta)*u+theta*v, G.A.Q*G.A.D5)*lo
                    for (u, v), (lo, hi) in zip(catalog, logs))
        check("continuous-domain affine identity " + str(weight),
              value == (1-weight)*endpoint_lowers[0]+weight*endpoint_lowers[1])
    tiny = G.comparison_projection(F(1, 2*G.COMPARISON_SCALE), F(0))
    check("sub-Q64 positive gain is conservatively rejected", G.comparison_reference(tiny) == 0)
    check("negative gain and equality reject", G.comparison_reference(G.comparison_projection(F(-1), F(0))) == 0
          and G.comparison_reference(G.comparison_projection(F(1), F(1))) == 0)
    check("u128 overflow rejects instead of wrapping",
          refuses(lambda: G.comparison_projection(F(1 << 64), F(0)))
          and refuses(lambda: G.comparison_projection(F(0), F(1 << 64))))
    boundary = [0, 1, (1 << 64)-1, 1 << 64, (1 << 64)+1, G.MAX_U128]
    vectors = []
    for gain in boundary:
        for cost in boundary:
            for valid, complete in ((1, 1), (0, 1), (1, 0), (2, 1), (1, 2)):
                words = [valid, gain >> 64, gain % (1 << 64), cost >> 64, cost % (1 << 64), complete]
                expected = int(valid == complete == 1 and gain > cost)
                check("u128 comparator " + str(len(vectors)), G.comparison_reference(words) == expected)
                vectors.append({"words": words, "expected": expected})
    # Fixed complete retrospective panel. No thresholds or domains selected from outcomes.
    fees = [F(0), F(1, 10000), F(1, 2000), F(1, 1000), F(1, 200)]
    cache, rows = {}, []
    for record in frozen["records"]:
        for fee in fees:
            key = f'{record["shrink_word"]}:{fee}'
            if key not in cache:
                cache[key] = G.bound_domain(catalog, record["shrink_word"], base,
                                           [G.A.Q//4, 3*G.A.Q//4], fee)
            rows.append({"family": record["family"], "replica": record["replica"], "case": key,
                         "old_midpoint_accepted": record["accepted"], "status": "HOLD",
                         "missing": ["independent_risk_evidence", "all_nonfee_costs", "future_uses", "owner_adoption"]})
    check("all 480 old records retained and held", len(rows) == 480 and len(cache) == 270)
    result = {"schema": "hepta.full-cost-risk.reference.r0", "scope": G.SCOPE,
              "checks": checks, "passed": len(checks), "fixtures": [first, equal, twice],
              "full_domain_fixture": whole, "comparator_vectors": vectors, "retrospective_rows": rows,
              "retrospective_unique_cases": cache, "retrospective_positive_lower_count":
              sum(int(r["lower_q128"]) > 0 for r in cache.values()), "new_samples": 0, "new_fits": 0,
              "new_independent_risk_evidence": 0, "HIA_calls": 0, "owner_adoptions": 0,
              "source_sha256": {p.name: hashlib.sha256(p.read_bytes()).hexdigest()
                                 for p in [Path(__file__), Path(G.__file__)]},
              "elapsed_seconds": time.monotonic()-started}
    output.write_bytes(G.canonical(result) + b"\n")
    print(json.dumps({"status": "passed", "checks": len(checks), "old_records_held": len(rows),
                      "unique_full_domain_cases": len(cache), "output_bytes": output.stat().st_size,
                      "sha256": hashlib.sha256(output.read_bytes()).hexdigest()}))


if __name__ == "__main__":
    main(Path(sys.argv[1]))
