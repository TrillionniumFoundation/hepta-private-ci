"""Source-only exact row constructor; no file/model/LP execution entry point."""
from fractions import Fraction

N = 512
D = 96
EPSILON = Fraction(1, 512)
ETA = Fraction(5)
HARD_NAMES = ("negative_quality_delta", "pixel_delta", "MAC_delta")
PRIMITIVE_REQUESTS_COMPLETE = 887874


def require(condition, label):
    if not condition:
        raise ValueError(label)


def exact(value):
    require(type(value) is Fraction, "exact Fraction input required")
    return value


def matrix(value):
    require(type(value) is list and len(value) == N, "matrix rows")
    for row in value:
        require(type(row) is list and len(row) == D, "matrix width")
        for item in row:
            exact(item)


def mean_row(rows, arithmetic):
    total = [Fraction(0) for _ in range(D)]
    for row in rows:
        for j in range(D):
            total[j] = arithmetic.add(total[j], row[j])
    return [arithmetic.div(x, Fraction(N)) for x in total]


def mixed_row(mean, row, arithmetic):
    return [
        arithmetic.div(
            arithmetic.add(arithmetic.mul(Fraction(511), a), b),
            Fraction(512),
        )
        for a, b in zip(mean, row)
    ]


def iter_vertex_rows(identifiers, hard_derivatives, moments,
                     moment_derivatives, arithmetic):
    """Yield one uniform-root objective and 2048 finite vertex constraints.

    arithmetic.add/mul/div/neg must enforce the caller's declared input,
    returned-value, bit, count and time bounds. It must raise on any cap.
    A partial iteration is incomplete; it is never a feasibility result.
    All inputs must remain immutable throughout iteration.
    No gradient, model, integer-q+ or bridge truth is inferred here.
    """
    require(type(identifiers) is list and len(identifiers) == N, "ids length")
    require(all(type(x) is int for x in identifiers), "ids type")
    require(len(set(identifiers)) == N, "ids unique")
    require(type(hard_derivatives) is dict
            and set(hard_derivatives) == set(HARD_NAMES), "hard names")
    for name in HARD_NAMES:
        matrix(hard_derivatives[name])
    matrix(moment_derivatives)
    require(type(moments) is list and len(moments) == N, "moments length")
    require(all(exact(x) > 0 for x in moments), "moments positive")
    mean_m = Fraction(0)
    for value in moments:
        mean_m = arithmetic.add(mean_m, value)
    mean_m = arithmetic.div(mean_m, Fraction(N))
    mean_dm = mean_row(moment_derivatives, arithmetic)
    den = arithmetic.mul(ETA, mean_m)
    objective = [arithmetic.div(arithmetic.neg(x), den) for x in mean_dm]
    yield {"kind": "uniform_root_objective", "coefficients": objective}
    for name in HARD_NAMES:
        mean = mean_row(hard_derivatives[name], arithmetic)
        for i, row in enumerate(hard_derivatives[name]):
            yield {
                "kind": "hard_constraint", "metric": name,
                "input_index": i, "identifier": identifiers[i],
                "relation": "<=0",
                "coefficients": mixed_row(mean, row, arithmetic),
            }
    for i, row in enumerate(moment_derivatives):
        m = arithmetic.div(
            arithmetic.add(arithmetic.mul(Fraction(511), mean_m), moments[i]),
            Fraction(512),
        )
        den = arithmetic.mul(ETA, m)
        dm = mixed_row(mean_dm, row, arithmetic)
        yield {
            "kind": "root_improvement_constraint",
            "input_index": i, "identifier": identifiers[i],
            "relation": ">0",
            "coefficients": [
                arithmetic.div(arithmetic.neg(x), den) for x in dm
            ],
        }
