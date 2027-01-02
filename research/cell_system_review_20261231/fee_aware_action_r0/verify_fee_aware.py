"""Frozen 55 x 31 x 5 fee correction panel, with complete finite-tree diagnostics."""
from fractions import Fraction as F
import hashlib
import json
from pathlib import Path
import sys
import time

import fee_aware_action as C
G = C.G


def main(output):
    if output.exists():
        raise FileExistsError("preserve original execution")
    start, root = time.monotonic(), Path(__file__).resolve().parent
    protocol = json.loads((root / "PROTOCOL_R0.json").read_bytes())
    for name, sha in protocol["source_sha256"].items():
        assert hashlib.sha256((root/name).read_bytes()).hexdigest() == sha
    raw = (G.ROOT / "q16_action_r2/value_bridge/FROZEN_LEARNING_INPUTS_R0.json").read_bytes()
    assert hashlib.sha256(raw).hexdigest() == protocol["frozen_input_sha256"]
    frozen = json.loads(raw)
    catalog, base = tuple(map(tuple, frozen["catalog"])), G.A.Q//2
    words = sorted({base} | {r["shrink_word"] for r in frozen["records"]})
    fees = list(map(lambda x: F(*x), protocol["fees"]))
    checks, decisions, policies, paths = [], [], {}, {}

    def check(name, condition):
        checks.append({"name": name, "passed": bool(condition)})
        if not condition:
            raise AssertionError(name)

    def law(word):
        return [F((G.A.Q-word)*u+word*v, G.A.Q*G.A.D5) for u, v in catalog]

    def score(ratios, distribution):
        intervals = [G.L.log_ratio(x.numerator, x.denominator) for x in ratios]
        return G.L.weighted_sum(intervals, [(p.numerator, p.denominator) for p in distribution]), intervals

    def wealth(actions, fee):
        values = []
        for history in range(32):
            value = F(1)
            for depth in range(5):
                word = actions[depth, history >> (5-depth)]
                factor = C.multiplier(word, 1 if history >> (4-depth) & 1 else -1, fee)
                assert factor > 0
                value *= factor
            values.append(value)
        return values

    old = {}
    for word in words:
        original = {}
        for depth in range(5):
            for prefix in range(1 << depth):
                old_result = G.A.evaluate(catalog, word, depth, prefix)
                assert old_result["status"] == G.A.OUTPUT_BYTES
                original[depth, prefix] = int(old_result["quantized_action"]*C.K)
        old[word] = original
        for fee in fees:
            selected, local_intervals, local_weights = {}, [], []
            for depth in range(5):
                for prefix in range(1 << depth):
                    masses = [p for i, p in enumerate(law(word)) if i >> (5-depth) == prefix]
                    mass = sum(masses, F(0))
                    half = len(masses)//2
                    q = sum(masses[half:], F(0))/mass
                    decision = C.select_q16(q, fee, original[depth, prefix])
                    selected[depth, prefix] = decision["selected_action_word"]
                    local_intervals.append(tuple(map(int, decision["model_gain_q128"])))
                    local_weights.append((mass.numerator, mass.denominator))
                    decisions.append({"model_word": word, "depth": depth, "prefix": prefix, **decision})
            key = f"{word}:{fee}"
            policies[key] = selected
            new_path, old_path = wealth(selected, fee), wealth(original, fee)
            local = G.L.weighted_sum(local_intervals, local_weights)
            direct, _ = score([a/b for a, b in zip(new_path, old_path)], law(word))
            check("local to full-path interval consistency " + key,
                  local[0] <= direct[1] and direct[0] <= local[1] and local[0] >= 0)
            paths[key] = {"model_word": word, "fee": G.encoded(fee),
                          "new_wealth": list(map(G.encoded, new_path)), "old_wealth": list(map(G.encoded, old_path)),
                          "local_model_gain_q128": list(map(str, local)),
                          "full_path_model_gain_q128": list(map(str, direct))}
    comparisons = {}
    for key, record in paths.items():
        fee = F(*map(int, record["fee"]))
        base_path = paths[f"{base}:{fee}"]
        candidate = list(map(lambda v: F(*map(int, v)), record["new_wealth"]))
        comparisons[key] = {}
        for name, baseline in [("same_model_old_RNE", record["old_wealth"]),
                               ("old_global_baseline", base_path["old_wealth"]),
                               ("fee_aware_global_baseline", base_path["new_wealth"])]:
            ratios = [c/F(*map(int, b)) for c, b in zip(candidate, baseline)]
            anchor, intervals = score(ratios, law(base))
            endpoints = [G.L.weighted_sum(intervals, [(p.numerator, p.denominator) for p in law(w)])
                         for w in (G.A.Q//4, 3*G.A.Q//4)]
            comparisons[key][name] = {"endpoints_q128": [list(map(str, x)) for x in endpoints],
                "minimum_lower_q128": str(min(x[0] for x in endpoints)),
                "minimum_upper_q128": str(min(x[1] for x in endpoints)), "base_law_gain_q128": list(map(str, anchor))}
    check("fixed complete panel retained", len(words) == 55 and len(decisions) == 8525 and len(paths) == 275)
    check("every conditional model bound nonnegative", all(int(d["model_gain_q128"][0]) >= 0 for d in decisions))
    matched_baseline_proved = all(d["proved_discrete_optimum_under_declared_law"]
                                 for d in decisions if d["model_word"] == base)
    if matched_baseline_proved:
        check("fee-matched optimal anchor prevents positive base-law gain",
              all(int(r["fee_aware_global_baseline"]["base_law_gain_q128"][1]) <= 0
                  for r in comparisons.values()))
    # Previously proved counterexamples are behavioral regressions, not new training data.
    quantization = C.select_q16(F(196611, 262144), F(0), 32770)
    check("log-optimal lattice comparison repairs the RNE counterexample", quantization["selected_action_word"] == 32769)
    with_fee = C.select_q16(F(3, 4), F(1, 4), C.K//2)
    check("fee-aware selection improves the old zero-fee policy", int(with_fee["model_gain_q128"][0]) > 0)
    zero = C.select_q16(F(1, 2), F(1, 200), 0)
    check("zero signal retains zero cost exposure", zero["selected_action_word"] == 0)
    # Choose a rational midpoint of interval log-odds: true indifference is unresolved at Q128.
    left, right = 32769, 32770
    a = G.L.log_ratio(C.K+right, C.K+left)
    b = G.L.log_ratio(C.K-right, C.K-left)
    q = F(-sum(b), sum(a)-sum(b))
    ambiguous = C.select_q16(q, F(0), right)
    check("unresolved neighbor comparison explicitly retains baseline",
          ambiguous["status"] == "ambiguous_neighbors_retain_baseline" and ambiguous["selected_action_word"] == right)
    refusals = 0
    for q, fee, old_word in [(F(0), F(0), 0), (F(1), F(0), 0), (0.5, F(0), 0),
                              (F(1, 2), F(-1), 0), (F(1, 2), F(2), 0),
                              (F(3, 4), F(1), C.K//2), (F(1, 2), F(0), True)]:
        try:
            C.select_q16(q, fee, old_word)
        except ValueError:
            refusals += 1
    check("seven malformed or infeasible inputs refused", refusals == 7)
    statuses = {s: sum(d["status"] == s for d in decisions) for s in sorted({d["status"] for d in decisions})}
    summary = {}
    for name in ("same_model_old_RNE", "old_global_baseline", "fee_aware_global_baseline"):
        rows = [row[name] for row in comparisons.values()]
        summary[name] = {"positive_full_domain_lower": sum(int(r["minimum_lower_q128"]) > 0 for r in rows),
                         "negative_full_domain_upper": sum(int(r["minimum_upper_q128"]) < 0 for r in rows),
                         "base_law_positive_lower": sum(int(r["base_law_gain_q128"][0]) > 0 for r in rows)}
    result = {"schema": "hepta.fee-aware-Q16.diagnostic.r0", "checks": checks, "checks_passed": len(checks),
              "source_sha256": protocol["source_sha256"], "decisions": decisions, "policy_paths": paths,
              "full_domain_comparisons": comparisons, "status_counts": statuses, "summary": summary,
              "matched_baseline_proved_discrete_optimal": matched_baseline_proved,
              "counterexample_regressions": [quantization, with_fee, zero, ambiguous],
              "old_record_mapping": [{"family": r["family"], "replica": r["replica"], "word": r["shrink_word"],
                                      "old_accepted": r["accepted"]} for r in frozen["records"]],
              "nonfee_costs_measured": False, "new_samples": 0, "new_fits": 0,
              "new_independent_risk_evidence": 0, "HIA_calls": 0, "owner_adoptions": 0,
              "elapsed_seconds": time.monotonic()-start,
              "scope": "fixed D5 declared-law fee correction; no true-NDU or all-risk deployment claim"}
    for name, sha in protocol["source_sha256"].items():
        assert hashlib.sha256((root/name).read_bytes()).hexdigest() == sha
    output.write_bytes(G.canonical(result)+b"\n")
    print(json.dumps({"status": "passed", "checks": len(checks), "decisions": len(decisions),
                      "policies": len(paths), "status_counts": statuses, "summary": summary,
                      "bytes": output.stat().st_size, "sha256": hashlib.sha256(output.read_bytes()).hexdigest()}))


if __name__ == "__main__":
    main(Path(sys.argv[1]))
