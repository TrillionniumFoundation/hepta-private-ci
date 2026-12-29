"""Independent Decimal coupled-policy roots, with exact linear cross-checks."""
from decimal import Decimal, localcontext
from fractions import Fraction
import itertools
import json

POLICIES = list(itertools.product(range(2), repeat=4))
PRECISION = 100
ROOT_TOLERANCE = Decimal("1e-80")
COMPARISON_ALLOWANCE = Decimal("1e-65")


def dyadic(value):
    return Decimal.from_float(float(value))


def maximum(values):
    return max(map(abs, values))


def linear_solve(matrix, rhs):
    """Four-by-four partial-pivot elimination in the caller's numeric domain."""
    rows = [list(row) + [value] for row, value in zip(matrix, rhs)]
    for column in range(len(rows)):
        pivot = max(range(column, len(rows)), key=lambda i: abs(rows[i][column]))
        rows[column], rows[pivot] = rows[pivot], rows[column]
        assert rows[column][column] != 0
        divisor = rows[column][column]
        rows[column] = [entry/divisor for entry in rows[column]]
        for i in range(len(rows)):
            if i != column:
                scale = rows[i][column]
                rows[i] = [a-scale*b for a, b in zip(rows[i], rows[column])]
    return [row[-1] for row in rows]


def equation(values, parameters, probability, rewards):
    dt, rho, lam, beta, _, _ = parameters
    residual, jacobian = [], []
    for state, (law, reward) in enumerate(zip(probability, rewards)):
        mean = sum(p*v for p, v in zip(law, values))
        centered = [value-mean for value in values]
        variance = sum(p*v*v for p, v in zip(law, centered))
        scale = (1+variance/dt).sqrt()
        positive, negative = values[state].exp(), (-values[state]).exp()
        log_cosh = ((positive+negative)/2).ln()
        residual.append((1+dt*rho)*values[state]+dt*lam*log_cosh-mean
                        +beta*variance/(scale+1)-dt*reward)
        row = [-p+beta*p*v/scale for p, v in zip(law, centered)]
        row[state] += 1+dt*rho+dt*lam*(positive-negative)/(positive+negative)
        jacobian.append(row)
    return residual, jacobian


def policy_data(model, policy):
    p = [[Decimal(n)/sum(model["counts"][s][a]) for n in model["counts"][s][a]]
         for s, a in enumerate(policy)]
    r = [dyadic(model["rewards"][s][a]) for s, a in enumerate(policy)]
    return [dyadic(v) for v in model["parameters"]], p, r


def coupled_root(model, policy, initial):
    parameters, probability, rewards = policy_data(model, policy)
    bound = parameters[4]
    values = [initial]*4
    for iteration in range(41):
        residual, jacobian = equation(values, parameters, probability, rewards)
        norm = maximum(residual)
        if norm <= ROOT_TOLERANCE:
            assert all(-bound <= value <= 0 for value in values)
            return values, dict(iterations=iteration, residual_max=str(norm),
                                equation_residual=list(map(str, residual)))
        assert iteration < 40, "Decimal Newton iteration bound"
        step = linear_solve(jacobian, residual)
        accepted = False
        for backtrack in range(25):
            scale = Decimal(2)**(-backtrack)
            candidate = [min(Decimal(0), max(-bound, value-scale*change))
                         for value, change in zip(values, step)]
            if all(-bound <= value <= 0 for value in candidate):
                next_residual, _ = equation(candidate, parameters, probability, rewards)
                if maximum(next_residual) < norm:
                    values, accepted = candidate, True
                    break
        assert accepted, "Decimal Newton line search failed"
    raise AssertionError("unreachable iteration bound")


def exact_linear_policy(model, policy):
    dt, rho, lam, beta, _, _ = [Fraction.from_float(float(v)) for v in model["parameters"]]
    assert lam == 0 and beta == 0
    laws = [[Fraction(n, sum(model["counts"][s][a])) for n in model["counts"][s][a]]
            for s, a in enumerate(policy)]
    matrix = [[(1+dt*rho if i == j else Fraction(0))-laws[i][j] for j in range(4)]
              for i in range(4)]
    rhs = [dt*Fraction.from_float(model["rewards"][s][a]) for s, a in enumerate(policy)]
    values = linear_solve(matrix, rhs)
    assert all(sum(a*v for a, v in zip(row, values)) == target for row, target in zip(matrix, rhs))
    return values


def all_policy_roots(model, output):
    roots, records = [], []
    with localcontext() as context:
        context.prec = PRECISION
        for policy_id, policy in enumerate(POLICIES):
            pair = []
            for initial in [Decimal(0), -dyadic(model["parameters"][4])/2]:
                values, detail = coupled_root(model, policy, initial)
                record = dict(model_id=model["id"], policy_id=policy_id, policy=policy,
                              initial=str(initial), values=list(map(str, values)), **detail)
                with (output/"DECIMAL_ROOTS.partial.jsonl").open("a") as handle:
                    handle.write(json.dumps(record)+"\n")
                records.append(record)
                pair.append(values)
            assert maximum([a-b for a, b in zip(*pair)]) <= COMPARISON_ALLOWANCE
            if model["parameters"][2] == 0 and model["parameters"][3] == 0:
                exact = exact_linear_policy(model, policy)
                converted = [Decimal(v.numerator)/v.denominator for v in exact]
                assert maximum([a-b for a, b in zip(pair[0], converted)]) <= COMPARISON_ALLOWANCE
                records[-1]["exact_linear_values"] = [str(v) for v in exact]
                records[-1]["exact_linear_equation_zero"] = True
            roots.append(pair[0])
    return roots, records


def action_root(model, values, state, action):
    with localcontext() as context:
        context.prec = PRECISION
        dt, rho, lam, beta, bound, _ = map(dyadic, model["parameters"])
        counts = model["counts"][state][action]
        law = [Decimal(n)/sum(counts) for n in counts]
        mean = sum(p*v for p, v in zip(law, values))
        variance = sum(p*(v-mean)**2 for p, v in zip(law, values))
        rhs = mean-beta*variance/((1+variance/dt).sqrt()+1)+dt*dyadic(model["rewards"][state][action])
        if rhs == 0:
            return Decimal(0)
        lo, hi = -bound, Decimal(0)
        for _ in range(300):
            mid = (lo+hi)/2
            residual = (1+dt*rho)*mid+dt*lam*((mid.exp()+(-mid).exp())/2).ln()-rhs
            if residual < 0:
                lo = mid
            else:
                hi = mid
        return (lo+hi)/2
