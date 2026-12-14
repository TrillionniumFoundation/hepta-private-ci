#!/usr/bin/env python3
"""Independent finite enumeration/rank checks and exact action-order certificate."""
import argparse
from decimal import Decimal, localcontext
from fractions import Fraction
import hashlib
import itertools
import json
from pathlib import Path
import platform
import time
import coupling_identifiability as model

F = Fraction


def rank_exact(rows):
    a = [[F(v) for v in row] for row in rows]
    rank = 0
    for j in range(len(a[0])):
        pivot = next((i for i in range(rank, len(a)) if a[i][j]), None)
        if pivot is None:
            continue
        a[rank], a[pivot] = a[pivot], a[rank]
        scale = a[rank][j]
        a[rank] = [v / scale for v in a[rank]]
        for i in range(len(a)):
            if i != rank and a[i][j]:
                scale = a[i][j]
                a[i] = [v - scale * w for v, w in zip(a[i], a[rank])]
        rank += 1
    return rank


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def rational_record(value):
    return {"numerator": str(value.numerator), "denominator": str(value.denominator),
            "approximate": float(value)}


def run():
    begin = time.perf_counter()
    states = list(itertools.product(range(2), repeat=4))
    assert tuple(states) == model.STATES
    subsets = [sub for k in range(1, 4) for sub in itertools.combinations(range(4), k)]
    rows = [[1] * 16]
    for sub in subsets:
        for value in itertools.product(range(2), repeat=len(sub)):
            rows.append([int(tuple(s[j] for j in sub) == value) for s in states])
    rank = rank_exact(rows)
    null = [(-1) ** sum(s) for s in states]
    assert rank == 15 and all(sum(x*y for x, y in zip(row, null)) == 0 for row in rows)

    marginal_checks = 0
    values = []
    for eps in (F(-1), F(-1, 2), F(0), F(1, 2), F(1)):
        p = model.law(eps)
        assert sum(p) == 1 and min(p) >= 0
        for sub in subsets:
            for bits in itertools.product(range(2), repeat=len(sub)):
                actual = sum(p[i] for i, s in enumerate(states) if all(s[j] == b for j, b in zip(sub, bits)))
                assert actual == F(1, 2**len(sub))
                assert model.marginal(p, sub)[bits] == actual
                marginal_checks += 1
        q = [[F(1, 10) if bit == 0 else F(9, 10) for bit in s] for s in states]
        mu = [sum(p[i]*q[i][j] for i in range(16)) for j in range(4)]
        cov = [[sum(p[i]*(q[i][j]-mu[j])*(q[i][k]-mu[k]) for i in range(16))
                for k in range(4)] for j in range(4)]
        assert mu == [F(1, 2)] * 4
        assert cov == [[F(4, 25) if j == k else F(0) for k in range(4)] for j in range(4)]
        u = [F(11, 80)*sum(row) + F(9, 20)*row[0]*row[1]*row[2]*row[3] for row in q]
        assert tuple(u) == model.PAYOFFS
        expected = sum(p[i]*u[i] for i in range(16))
        assert expected == F(97, 320) + F(36, 3125)*eps
        values.append({"epsilon": str(eps), "mean_utility": str(expected),
                       "all_high_probability": str(p[-1])})

    even, odd = model.law(1), model.law(-1)
    neutral_fallback = F(97, 320)
    delta = F(36, 3125)
    assert model.utility([F(1, 2)]*4) == neutral_fallback
    assert model.expectation(even, model.PAYOFFS) == neutral_fallback + delta
    assert model.expectation(odd, model.PAYOFFS) == neutral_fallback - delta
    for r in (F(0), F(1, 3), F(1, 2), F(2, 3), F(1)):
        regrets = (delta*(1-r), delta*r)
        assert sum(regrets)/2 == delta/2
        assert max(regrets) >= delta/2
    assert max(delta/2, delta/2) == F(18, 3125)

    risk_fallback = model.utility([F(2, 5)]*4)
    assert risk_fallback == F(1447, 6250)
    even_interval = model.moment_bounds(even, model.PAYOFFS, 8, terms=60)
    odd_interval = model.moment_bounds(odd, model.PAYOFFS, 8, terms=60)
    fallback_interval = model.exp_minus_bounds(8*risk_fallback, terms=60)
    assert even_interval[0] > fallback_interval[1]
    assert odd_interval[1] < fallback_interval[0]
    assert even_interval[0] > odd_interval[1]

    table = []
    precision_error = Decimal(0)
    for eta in (0, 1, 4, 8, 16):
        row = {"eta": eta}
        for name, p in (("even", even), ("independent", model.law(0)), ("odd", odd)):
            c90 = model.certainty_equivalent(p, model.PAYOFFS, eta, 90)
            c110 = model.certainty_equivalent(p, model.PAYOFFS, eta, 110)
            with localcontext() as ctx:
                ctx.prec = 120
                precision_error = max(precision_error, abs(c90-c110))
            row[name] = str(c110)
        worst, value = model.worst_endpoint(eta, precision=110)
        row["static_worst_epsilon"] = worst
        row["static_robust_ce"] = str(value)
        table.append(row)
    assert precision_error < Decimal("1e-85")
    assert table[0]["static_worst_epsilon"] == -1
    assert table[3]["static_worst_epsilon"] == 1

    certificate = {"schema": "four-output-coupling-exact-action-certificate-v1",
       "eta": 8, "terms": 60, "fallback_utility": rational_record(risk_fallback),
       "even_exponential_moment": [rational_record(v) for v in even_interval],
       "odd_exponential_moment": [rational_record(v) for v in odd_interval],
       "fallback_exponential": [rational_record(v) for v in fallback_interval],
       "even_lower_minus_fallback_upper": rational_record(even_interval[0]-fallback_interval[1]),
       "fallback_lower_minus_odd_upper": rational_record(fallback_interval[0]-odd_interval[1]),
       "conclusion": "CE8(even) < fallback < CE8(odd); all inequalities certified by rational enclosures"}
    report = {"schema": "four-output-coupling-identifiability-witness-v1", "complete": True,
       "python": platform.python_version(), "source_sha256": sha(model.__file__),
       "verifier_sha256": sha(__file__), "states": 16, "constraint_rows": len(rows),
       "constraint_rank": rank, "free_coupling_dimensions": 16-rank,
       "proper_subsets": len(subsets), "exact_marginal_entries_checked": marginal_checks,
       "mean_quality": "1/2", "covariance_diagonal": "4/25", "off_diagonal": "0",
       "quality_low": "1/10", "quality_high": "9/10", "family": values,
       "neutral_minimax_expected_regret": str(delta/2), "neutral_regret_decimal": float(delta/2),
       "ce_table": table, "decimal_90_110_max_difference": str(precision_error),
       "risk_fallback_utility": str(risk_fallback),
       "exact_risk_action_reversal_certified": True, "seconds": time.perf_counter()-begin,
       "limits": ["Constructed finite probability model, not measured neural outputs.",
                  "Known synthetic dataset in the repository has full factors; no claim that it is unidentified.",
                  "Partial-modality marginals alone are insufficient absent extra structural assumptions.",
                  "Static coupling ambiguity is not a rectangular dynamic adversary.",
                  "Decimal values are illustrative; action reversal uses exact rational intervals."]}
    return report, certificate


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    out = Path(args.output)
    if out.exists() and any(out.iterdir()):
        raise ValueError("output must be absent or empty")
    out.mkdir(parents=True, exist_ok=True)
    report, certificate = run()
    cert_path = out/"coupling_exact_certificate.json"
    cert_path.write_text(json.dumps(certificate, indent=2, allow_nan=False)+"\n")
    report["certificate_sha256"] = sha(cert_path)
    (out/"coupling_witness.json").write_text(json.dumps(report, indent=2, allow_nan=False)+"\n")
    print(json.dumps(report, allow_nan=False))
