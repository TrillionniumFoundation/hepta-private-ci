"""Post-replay finite randomization sensitivity. No retraining or trajectory access."""
from collections import Counter
from fractions import Fraction
from itertools import product
import json
from math import comb
from pathlib import Path

from stream_owner import require
from .summary import summary


def strata(histogram,groups):
    return [sum(histogram.get(g+suffix,0) for g in groups)
            for suffix in ("--","S-","-D","SD")]


def pick_s(values):
    neither,left,right,both = values
    n = sum(values)
    require(n <= 280,"fixed fold maximum")
    # With at most 280 entries, unequal smoothed fractions differ by > 1/Q.
    weights = [[comb(k,i) for i in range(k+1)] for k in values]
    wins = 0
    for a,b,c,d in product(*(range(k+1) for k in values)):
        ns = a+b+c+d
        ss = b+d
        sd = right-c+both-d
        if (ss+1)*(n-ns+2) >= (sd+1)*(ns+2):
            wins += weights[0][a]*weights[1][b]*weights[2][c]*weights[3][d]
    return Fraction(wins,2**n)


def expected_effect(training, test):
    pieces = {}
    expected = Fraction(0)
    oracle, fixed_s, fixed_d = 0,0,0
    by_policy = Counter()
    for g in "EP":
        _,s,d,_ = strata(test,g)
        p = pick_s(strata(training,g))
        expected += p*s+(1-p)*d
        oracle += max(s,d)
        fixed_s += s
        fixed_d += d
        pieces[g] = dict(s_only=s,d_only=d,prob_s=float(p))
        for policy in ("SS","SD","DS","DD"):
            by_policy[policy] += s if policy["EP".index(g)]=="S" else d
    p0 = pick_s(strata(training,"EP"))
    advantage = expected-(p0*fixed_s+(1-p0)*fixed_d)
    return dict(by_feedback=pieces,fixed_s_probability=float(p0),unique_hits=by_policy,
                table_advantage=oracle-max(fixed_s,fixed_d),
                expected_delta=float(advantage),rational=[advantage.numerator,advantage.denominator])


def review(records):
    report = summary(records)
    sensitivity = []
    expectation = Fraction(0)
    for record, part in zip(records["folds"],report["folds"],strict=True):
        result = expected_effect(record["training_audit"]["opportunities"],
                                 record["service"]["audit"]["opportunities"])
        values = result["unique_hits"]
        for policy in values:
            row = record["service"]["results"][policy]
            require(row["tasks"]["early"]-part["stats"]["student"]["early"] ==
                    values[policy]-values[part["learned"]],"counterfactual mismatch")
        expectation += Fraction(*result["rational"])
        sensitivity.append(result)
    return dict(by_source=sensitivity, expected_saved=float(expectation),
                expected_bytes=float(105*expectation),
                expected_service_net=float(105*expectation-report["fees"]["transfer"]))


if __name__=="__main__":
    print(json.dumps(review(json.loads((Path(__file__).parent/"results.json").read_text())),
                     indent=2,sort_keys=True))
