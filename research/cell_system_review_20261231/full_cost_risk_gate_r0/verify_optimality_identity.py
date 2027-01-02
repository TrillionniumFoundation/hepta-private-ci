"""Finite-tree Bayes anchor identities and explicit quantization/fee counterexamples."""
from fractions import Fraction as F
import hashlib
import json
from pathlib import Path
import sys
import time

import full_cost_gate as G


def interval_expectation(ratios, probabilities):
    intervals = [G.L.log_ratio(r.numerator, r.denominator) for r in ratios]
    return G.L.weighted_sum(intervals, [(p.numerator, p.denominator) for p in probabilities])


def round_action(z):
    target = z * G.A.ACTION_Q
    lower = target // 1
    selected = min((lower, lower+1), key=lambda k: (abs(target-k), k % 2))
    return F(selected, G.A.ACTION_Q)


def log_gain(q, candidate, baseline, fee):
    ratios = [(1+y*candidate-fee*abs(candidate))/(1+y*baseline-fee*abs(baseline))
              for y in (-1, 1)]
    return interval_expectation(ratios, [1-q, q])


def fee_optimum(q, fee):
    signal = 2*q-1
    if fee >= abs(signal):
        return F(0)
    return (signal-(fee if signal > 0 else -fee))/(1-fee*fee)


def main(output):
    if output.exists():
        raise FileExistsError("preserve prior numerical results")
    start = time.monotonic()
    root = Path(__file__).resolve().parent
    protocol = json.loads((root / "OPTIMALITY_PROTOCOL_R0.json").read_bytes())
    for name, pin in protocol["sources"].items():
        assert hashlib.sha256((root/name).read_bytes()).hexdigest() == pin
    raw = (G.ROOT / "q16_action_r2/value_bridge/FROZEN_LEARNING_INPUTS_R0.json").read_bytes()
    assert hashlib.sha256(raw).hexdigest() == protocol["frozen_input_sha256"]
    frozen = json.loads(raw)
    catalog, base = tuple(map(tuple, frozen["catalog"])), G.A.Q // 2
    words = sorted({base} | {r["shrink_word"] for r in frozen["records"]})
    checks = []

    def check(name, condition):
        checks.append({"name": name, "passed": bool(condition)})
        if not condition:
            raise AssertionError(name)

    def law(word):
        return [F((G.A.Q-word)*u+word*v, G.A.Q*G.A.D5) for u, v in catalog]

    def condition(distribution, depth, prefix):
        indices = [i for i in range(32) if i >> (5-depth) == prefix]
        mass = sum((distribution[i] for i in indices), F(0))
        plus = sum((distribution[i] for i in indices if i >> (4-depth) & 1), F(0))
        return mass, plus/mass

    truth = law(base)
    baseline_wealth, _ = G.wealth(catalog, base, F(0))
    qbase = [w/32 for w in baseline_wealth]
    check("Q16 baseline defines an exactly normalized positive tree law", sum(qbase) == 1 and min(qbase) > 0)
    regret = interval_expectation([p/q for p, q in zip(truth, qbase)], truth)
    check("actual baseline rounding regret has a nonnegative enclosure", regret[1] >= 0)
    min_probability = min(min(condition(qbase, d, p)[1], 1-condition(qbase, d, p)[1])
                          for d in range(5) for p in range(1 << d))
    chi_bound = F(5, 16*G.A.ACTION_Q**2) / (min_probability*(1-min_probability))
    check("actual Q16 regret is enclosed by the uniform chi-square bound", F(regret[1], G.L.SCALE) <= chi_bound)
    records, path_identities = [], 0
    for word in words:
        proposal = law(word)
        candidate_wealth, _ = G.wealth(catalog, word, F(0))
        qcandidate = [w/32 for w in candidate_wealth]
        check("Q16 candidate law normalizes " + str(word), sum(qcandidate) == 1)
        for history in range(32):
            likelihood_ratio = F(1)
            for depth in range(5):
                prefix = history >> (5-depth)
                _, p = condition(truth, depth, prefix)
                _, q = condition(proposal, depth, prefix)
                likelihood_ratio *= q/p if history >> (4-depth) & 1 else (1-q)/(1-p)
            check("finite-tree likelihood identity " + str(path_identities),
                  likelihood_ratio == proposal[history]/truth[history])
            path_identities += 1
        ideal_gain = interval_expectation([q/p for p, q in zip(truth, proposal)], truth)
        candidate_regret = interval_expectation([p/q for p, q in zip(truth, qcandidate)], truth)
        actual_gain = interval_expectation([q/b for q, b in zip(qcandidate, qbase)], truth)
        check("ideal baseline admits no positive gain at its law " + str(word), ideal_gain[1] <= 0)
        check("quantized gain bounded by baseline regret minus candidate regret " + str(word),
              actual_gain[0] <= regret[1]-candidate_regret[0]
              and regret[0]-candidate_regret[1] <= actual_gain[1])
        check("Q16 tree conditionals equal independent RNE policy " + str(word),
              all(condition(qcandidate, depth, prefix)[1]
                  == (1+round_action(2*condition(proposal, depth, prefix)[1]-1))/2
                  for depth in range(5) for prefix in range(1 << depth)))
        records.append({"word": word, "ideal_gain_q128": list(map(str, ideal_gain)),
                        "candidate_Q16_regret_q128": list(map(str, candidate_regret)),
                        "actual_Q16_gain_q128": list(map(str, actual_gain))})
    # Actual Q16 lattice tie: nearest-even chooses upper, but log utility prefers lower.
    q = F(196611, 262144)
    baseline, candidate = F(32770, 65536), F(32769, 65536)
    quantized_counterexample = log_gain(q, candidate, baseline, F(0))
    check("RNE Q16 is not always the log-optimal Q16 action",
          round_action(2*q-1) == baseline and quantized_counterexample[0] > 0)
    # The zero-fee optimal action is not the positive-fee optimal action.
    q, fee = F(3, 4), F(1, 4)
    exact_fee_action = fee_optimum(q, fee)
    fee_action = round_action(exact_fee_action)
    fee_counterexample = log_gain(q, fee_action, 2*q-1, fee)
    check("fee-aware Q16 candidate beats the old zero-fee baseline at its true law",
          exact_fee_action == F(4, 15) and fee_counterexample[0] > 0)
    fee_rows = []
    for q in (F(1, 8), F(1, 4), F(1, 2), F(3, 4), F(7, 8)):
        for fee in (F(0), F(1, 4), F(1, 2), F(1)):
            optimum = fee_optimum(q, fee)
            for action in (F(-3, 4), F(-1, 2), F(-1, 4), F(0), F(1, 4), F(1, 2), F(3, 4)):
                if min(1+y*action-fee*abs(action) for y in (-1, 1)) <= 0:
                    continue
                bounds = log_gain(q, action, optimum, fee)
                check("concave fee optimum finite comparison " + str(len(fee_rows)), bounds[1] <= 0)
                fee_rows.append({"q": G.encoded(q), "fee": G.encoded(fee), "action": G.encoded(action),
                                 "optimum": G.encoded(optimum), "gain_q128": list(map(str, bounds))})
    result = {"schema": "hepta.bayes-anchor.finite-tree.r0", "checks": checks,
              "checks_passed": len(checks), "source_sha256": protocol["sources"],
              "exact_path_identities": path_identities, "parameter_values": len(words),
              "baseline_Q16_regret_q128": list(map(str, regret)),
              "baseline_minimum_conditional_probability": G.encoded(min_probability),
              "uniform_chi_square_bound": G.encoded(chi_bound), "catalog_results": records,
              "Q16_counterexample": {"q": [196611, 262144], "baseline": [32770, 65536],
                  "candidate": [32769, 65536], "gain_q128": list(map(str, quantized_counterexample))},
              "fee_counterexample": {"q": [3, 4], "fee": [1, 4], "candidate": G.encoded(fee_action),
                  "baseline": [1, 2], "gain_q128": list(map(str, fee_counterexample))},
              "fee_comparisons": fee_rows, "new_random_samples": 0, "new_fits": 0,
              "new_independent_risk_evidence": 0, "HIA_calls": 0, "owner_adoptions": 0,
              "elapsed_seconds": time.monotonic()-start,
              "scope": "finite conditional identities and counterexamples, not a universal NDU or RSI impossibility theorem"}
    for name, pin in protocol["sources"].items():
        assert hashlib.sha256((root/name).read_bytes()).hexdigest() == pin
    output.write_bytes(G.canonical(result)+b"\n")
    print(json.dumps({"status": "passed", "checks": len(checks), "path_identities": path_identities,
                      "Q16_counterexample_positive": quantized_counterexample[0] > 0,
                      "fee_counterexample_positive": fee_counterexample[0] > 0,
                      "bytes": output.stat().st_size, "sha256": hashlib.sha256(output.read_bytes()).hexdigest()}))


if __name__ == "__main__":
    main(Path(sys.argv[1]))
