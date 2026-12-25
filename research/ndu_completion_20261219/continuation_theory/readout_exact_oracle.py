"""Independent exact two-feature ridge and high-precision gap identities.

Only synthetic fixed rational data; no production solver or model import.
Quadratic arithmetic is exact. Decimal logarithms are not outward intervals.
"""

import hashlib
import json
from decimal import Decimal, localcontext
from fractions import Fraction as F
from pathlib import Path


LAMBDA = F(1, 10)


def fixtures():
    blocks = [(0, ((F(1), F(0)), (F(0), F(1))), (F(2), F(1)), F(4)),
              (0, ((F(0), F(1)), (F(1), F(0))), (F(0), F(1)), F(4)),
              (1, ((F(1, 3),), (F(-2, 3),)), (F(1), F(1)), F(4)),
              (2, ((F(-1, 2),), (F(1, 4),)), (F(1), F(1)), F(4)),
              (3, ((F(3, 5),), (F(2, 5),)), (F(1), F(1)), F(4))]
    features = {"full_rank": ((F(1), F(1, 4)), (F(1), F(-1, 2))),
                "rank_one": ((F(1), F(1)), (F(2), F(2)))}
    distributions = {
        "uniform": ((F(1, 8),)*4, (F(1, 8),)*4),
        "asymmetric": ((F(3, 8), F(3, 16), F(3, 32), F(3, 32)), (F(1, 16),)*4),
        "zero_task_row": ((F(1, 4),)*4, (F(0),)*4)}
    return [(feature_name+"/"+law_name, x, blocks, theta)
            for feature_name, x in features.items()
            for law_name, theta in distributions.items()]


def coefficients(theta):
    assert sum(sum(row) for row in theta) == 1 and min(min(row) for row in theta) >= 0
    alpha = [sum(row) for row in theta]
    c = [[alpha[i]/8+theta[i][m]/2 for m in range(4)] for i in range(2)]
    assert [sum(row) for row in c] == alpha
    assert all(c[i][m] >= alpha[i]/8 for i in range(2) for m in range(4))
    return alpha, c


def inverse2(a):
    determinant = a[0][0]*a[1][1]-a[0][1]*a[1][0]
    assert determinant > 0
    return [[a[1][1]/determinant, -a[0][1]/determinant],
            [-a[1][0]/determinant, a[0][0]/determinant]]


def systems(x, blocks, c):
    result = []
    for mode, y, weights, scale in blocks:
        d = [c[i][mode]*weights[i] for i in range(2)]
        a = [[sum(d[i]*x[i][p]*x[i][q] for i in range(2))
              + (LAMBDA if p == q else 0) for q in range(2)] for p in range(2)]
        b = [[sum(d[i]*x[i][p]*y[i][j] for i in range(2))
              for j in range(len(y[0]))] for p in range(2)]
        inverse = inverse2(a)
        w = [[sum(inverse[p][q]*b[q][j] for q in range(2))
              for j in range(len(y[0]))] for p in range(2)]
        assert all(sum(a[p][q]*w[q][j] for q in range(2)) == b[p][j]
                   for p in range(2) for j in range(len(y[0])))
        result.append((a, b, w, scale))
    return result


def losses(x, blocks, matrices):
    ell, regularizer = [[F(0) for _ in range(4)] for _ in range(2)], F(0)
    for (mode, y, weights, scale), w in zip(blocks, matrices):
        for i in range(2):
            ell[i][mode] += weights[i]/scale*sum(
                (sum(x[i][p]*w[p][j] for p in range(2))-y[i][j])**2
                for j in range(len(y[0])))
        regularizer += LAMBDA/scale*sum(v*v for row in w for v in row)
    return ell, regularizer


def qvalue(ell, regularizer, c):
    return sum(c[i][m]*ell[i][m] for i in range(2) for m in range(4))+regularizer


def decimal(q):
    return Decimal(q.numerator)/Decimal(q.denominator)


def pair(q):
    return [str(q.numerator), str(q.denominator)]


def check(name, x, blocks, theta):
    alpha, c = coefficients(theta)
    solved = systems(x, blocks, c)
    optimum = [entry[2] for entry in solved]
    ell0, regularizer0 = losses(x, blocks, optimum)
    qmin = qvalue(ell0, regularizer0, c)
    rows = []
    for perturbed in (False, True):
        matrices = [[[v+(F((-1)**(p+j), 97) if perturbed else 0)
                       for j, v in enumerate(row)] for p, row in enumerate(w)] for w in optimum]
        ell, regularizer = losses(x, blocks, matrices)
        inner_gap = qvalue(ell, regularizer, c)-qmin
        residual_identity, residual_bound = F(0), F(0)
        for (a, b, _, scale), w in zip(solved, matrices):
            residual = [[sum(a[p][q]*w[q][j] for q in range(2))-b[p][j]
                         for j in range(len(w[0]))] for p in range(2)]
            inverse = inverse2(a)
            residual_identity += sum(residual[p][j]*inverse[p][q]*residual[q][j]
                                     for p in range(2) for q in range(2)
                                     for j in range(len(w[0])))/scale
            residual_bound += sum(v*v for row in residual for v in row)/(LAMBDA*scale)
        assert inner_gap == residual_identity and 0 <= inner_gap <= residual_bound
        coupled = [sum(row)/8+max(row)/2 for row in ell]
        with localcontext() as context:
            context.prec = 90
            exponentials = [decimal(loss).exp() for loss in coupled]
            total = sum(exponentials)
            primal = (total/2).ln()+decimal(regularizer)
            entropy = sum(decimal(a)*(2*decimal(a)).ln() for a in alpha if a)
            dual = decimal(qmin)-entropy
            task_gap = sum(decimal(a)*(decimal(a)/(exponentials[i]/total)).ln()
                           for i, a in enumerate(alpha) if a)
            modality_gap = sum(alpha[i]*max(ell[i])-sum(theta[i][m]*ell[i][m]
                               for m in range(4)) for i in range(2))/2
            identity_error = abs(primal-dual-task_gap-decimal(modality_gap)-decimal(inner_gap))
            assert identity_error < Decimal('1e-80')
            assert primal >= dual and task_gap >= 0 and modality_gap >= 0
            conservative_dual = decimal(qvalue(ell, regularizer, c)-residual_bound)-entropy
            assert conservative_dual <= dual
            rows.append({"perturbed_inner": perturbed, "primal": str(primal), "dual": str(dual),
                         "gap": str(primal-dual), "task_kl_gap": str(task_gap),
                         "modality_gap_exact": pair(modality_gap), "inner_gap_exact": pair(inner_gap),
                         "residual_bound_exact": pair(residual_bound),
                         "decomposition_decimal_error": str(identity_error)})
    return {"fixture": name, "theta": [[pair(v) for v in row] for row in theta],
            "losses_at_exact_inner": [[pair(v) for v in row] for row in ell0],
            "regularizer_exact": pair(regularizer0), "inner_minimum_exact": pair(qmin),
            "exact_readouts": [[[pair(v) for v in row] for row in w] for w in optimum],
            "checks": rows}


def run():
    records = [check(*fixture) for fixture in fixtures()]
    return {"passed": True, "source_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
            "scope": "Six rational synthetic fixtures; no EPIC inputs, targets, outputs, or production solver imports",
            "exact_quadratic_systems": 30, "gap_decompositions": 12,
            "residual_identity_checks": 12, "precision_decimal_digits": 90,
            "transcendental_outward_intervals": False, "records": records}


if __name__ == '__main__':
    result = run()
    output = Path(__file__).with_name('readout_exact_oracle_results.json')
    output.write_text(json.dumps(result, indent=2, sort_keys=True)+'\n')
    print(json.dumps({"passed": result['passed'], "fixtures": len(result['records']),
                      "exact_systems": result['exact_quadratic_systems'], "output": str(output)}))
