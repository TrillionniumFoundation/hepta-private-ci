"""Independent high-precision objective, derivatives and convex solution."""

from fractions import Fraction
import mpmath as mp


def number(value):
    if isinstance(value, Fraction):
        return mp.mpf(value.numerator) / value.denominator
    if isinstance(value, float):
        n, d = value.as_integer_ratio()
        return mp.mpf(n) / d
    return mp.mpf(value)


def validate_inputs(rows, kind):
    risks = (
        (Fraction(0),)
        if kind == "neutral"
        else tuple(Fraction(2 * j + 1, 32) for j in range(32))
    )
    degree = 0 if kind == "neutral" else 3
    if kind not in ("neutral", "entropic"):
        raise ValueError("Independent profile name")
    laws = (
        ((Fraction(1), Fraction(1, 2)),),
        ((Fraction(1, 2), Fraction(-1)), (Fraction(1, 2), Fraction(5, 2))),
    )
    expected = []
    for eta in risks:
        for action, law in enumerate(laws):
            phi = [Fraction(0)] * (2 * (degree + 1))
            for j in range(degree + 1):
                phi[action * (degree + 1) + j] = (eta / 2) ** j
            for p, outcome in law:
                expected.append(
                    (eta, p / (2 * len(risks)), tuple(phi), outcome, action, action + 1)
                )
    if len(rows) != len(expected):
        raise ValueError("Independent row count differs")
    for row, exp in zip(rows, expected):
        got = (
            Fraction.from_float(row.eta),
            row.weight,
            tuple(Fraction.from_float(x) for x in row.phi),
            Fraction.from_float(row.outcome),
            row.action,
            row.physical_cost,
        )
        if got != exp:
            raise ValueError("Independent complete input law or exact feature differs")


def scalar_loss(eta, prediction, outcome):
    difference = prediction - outcome
    if eta == 0:
        return difference * difference / 2
    z = eta * difference
    return (mp.expm1(z) - z) / (eta * eta)


def scalar_reference(eta, prediction, outcome):
    eta, prediction, outcome = map(number, (eta, prediction, outcome))
    fn = lambda value: scalar_loss(eta, value, outcome)
    return fn(prediction), mp.diff(fn, prediction), mp.diff(fn, prediction, 2)


def packed(rows):
    return tuple(
        (
            number(row.eta),
            number(row.weight),
            tuple(number(x) for x in row.phi),
            number(row.outcome),
        )
        for row in rows
    )


def objective(coefficients, data, ridge):
    # Never lower precision here: mp.diff raises its own working precision.
    value = mp.fsum(
        weight
        * scalar_loss(eta, mp.fsum(c * x for c, x in zip(coefficients, phi)), outcome)
        for eta, weight, phi, outcome in data
    )
    return value + ridge * mp.fsum(c * c for c in coefficients) / 2


def derivatives(coefficients, data, ridge):
    coefficients = tuple(number(c) for c in coefficients)
    n = len(coefficients)

    def one(index, value):
        trial = list(coefficients)
        trial[index] = value
        return objective(trial, data, ridge)

    gradient = [mp.diff(lambda value: one(j, value), coefficients[j]) for j in range(n)]
    hessian = [[mp.mpf(0) for _ in range(n)] for _ in range(n)]
    for j in range(n):
        for k in range(j, n):
            if j == k:
                entry = mp.diff(lambda value: one(j, value), coefficients[j], 2)
            else:

                def two(x, y):
                    trial = list(coefficients)
                    trial[j], trial[k] = x, y
                    return objective(trial, data, ridge)

                entry = mp.diff(
                    lambda x: mp.diff(lambda y: two(x, y), coefficients[k]),
                    coefficients[j],
                )
            hessian[j][k] = hessian[k][j] = entry
    return objective(coefficients, data, ridge), gradient, hessian


def minimizer(rows, ridge, kind):
    ridge_fraction = Fraction.from_float(float(ridge))
    if kind == "neutral":
        solution = []
        for action in (0, 1):
            selected = [row for row in rows if row.action == action]
            mass = sum((row.weight for row in selected), Fraction(0))
            rhs = sum(
                (row.weight * Fraction.from_float(row.outcome) for row in selected),
                Fraction(0),
            )
            solution.append(number(rhs / (mass + ridge_fraction)))
        return tuple(solution), {"method": "exact_fraction_neutral_solution"}
    if kind != "entropic":
        raise ValueError("Independent solver profile")
    all_data, result, residuals = packed(rows), [], []
    for action in (0, 1):
        start = 4 * action
        data = tuple(
            (eta, weight, phi[start : start + 4], outcome)
            for (eta, weight, phi, outcome), row in zip(all_data, rows)
            if row.action == action
        )

        def equations(*coefficients):
            def one(j, value):
                trial = list(coefficients)
                trial[j] = value
                return objective(trial, data, number(ridge_fraction))

            return tuple(
                mp.diff(lambda value: one(j, value), coefficients[j]) for j in range(4)
            )

        root = mp.findroot(
            equations, (0, 0, 0, 0), tol=mp.mpf("1e-45"), maxsteps=50, verify=True
        )
        coefficients = tuple(root[j] for j in range(4))
        residual = mp.sqrt(mp.fsum(value * value for value in equations(*coefficients)))
        if residual > mp.mpf("1e-40"):
            raise ValueError("Independent convex root residual exceeds fixed gate")
        result.extend(coefficients)
        residuals.append(str(residual))
    return tuple(result), {
        "method": "mp_findroot_of_independently_differentiated_objective",
        "initial_coefficients": "all zero",
        "block_residuals": residuals,
    }


def true_ce(eta, action):
    eta = number(eta)
    if action == 0:
        return mp.mpf(1) / 2
    if action != 1:
        raise ValueError("Independent action index")
    if eta == 0:
        return mp.mpf(3) / 4
    return -mp.log((mp.exp(eta) + mp.exp(-mp.mpf(5) * eta / 2)) / 2) / eta
