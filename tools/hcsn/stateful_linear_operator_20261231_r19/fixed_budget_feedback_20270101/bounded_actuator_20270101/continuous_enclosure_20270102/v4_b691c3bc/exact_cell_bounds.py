"""Exact rational cell bounds for a specified continuous bounded feedback.
No PDE solve, sampling certificate, or automatic claim about a complete grid.
Power rows are local time powers; columns are local space powers on [0,1]^2.
"""
from fractions import Fraction
from math import comb, isfinite


def rational(value):
    if type(value) not in (int, float, str, Fraction):
        raise ValueError("builtin scalar or Fraction required")
    if type(value) is float and not isfinite(value):
        raise ValueError("finite scalar required")
    return Fraction(value)


def polynomial(rows):
    if not isinstance(rows, (list, tuple)) or not rows:
        raise ValueError("nonempty rectangular power coefficients required")
    width = len(rows[0])
    if not width or len(rows) > 9 or width > 9 or any(len(row) != width for row in rows):
        raise ValueError("rectangular degree at most eight per axis required")
    return {(i, j): rational(value) for i, row in enumerate(rows)
            for j, value in enumerate(row) if rational(value)}


def _add(*terms):
    result = {}
    for term in terms:
        for key, value in term.items():
            result[key] = result.get(key, Fraction(0)) + value
    return {key: value for key, value in result.items() if value}


def _scale(poly, value):
    return {key: coefficient*value for key, coefficient in poly.items()
            if coefficient*value}


def _multiply(left, right):
    result = {}
    for (i, j), a in left.items():
        for (k, ell), b in right.items():
            key = i+k, j+ell
            result[key] = result.get(key, Fraction(0)) + a*b
    return {key: value for key, value in result.items() if value}


def _derivative(poly, axis, scale):
    result = {}
    for powers, value in poly.items():
        degree = powers[axis]
        if degree:
            lowered = list(powers)
            lowered[axis] -= 1
            result[tuple(lowered)] = value*degree/scale
    return result


def _dense(poly):
    m = max((i for i, _ in poly), default=0)
    n = max((j for _, j in poly), default=0)
    return [[poly.get((i, j), Fraction(0)) for j in range(n+1)] for i in range(m+1)]


def hermite_cell(jets, duration, width):
    """jets[time_corner][space_corner] is [f, f_s, f_x, f_sx].
    Shared full jets, not just shared node values/slopes, provide C1 traces.
    """
    dt, dx = rational(duration), rational(width)
    if dt <= 0 or dx <= 0 or len(jets) != 2 or any(len(row) != 2 for row in jets):
        raise ValueError("positive widths and two by two node jets required")
    value_basis = ([1, 0, -3, 2], [0, 0, 3, -2])
    slope_basis = ([0, 1, -2, 1], [0, 0, -1, 1])
    result = {}
    for a in range(2):
        for b in range(2):
            if len(jets[a][b]) != 4:
                raise ValueError("complete four-component node jet required")
            f, fs, fx, fsx = map(rational, jets[a][b])
            for coefficient, temporal, spatial in (
                (f, value_basis[a], value_basis[b]),
                (dt*fs, slope_basis[a], value_basis[b]),
                (dx*fx, value_basis[a], slope_basis[b]),
                (dt*dx*fsx, slope_basis[a], slope_basis[b])):
                term = {(i, j): coefficient*t*x
                        for i, t in enumerate(temporal)
                        for j, x in enumerate(spatial) if coefficient*t*x}
                result = _add(result, term)
    return _dense(result)


def _bernstein(poly):
    m = max((i for i, _ in poly), default=0)
    n = max((j for _, j in poly), default=0)
    return [[sum((a*Fraction(comb(i, k), comb(m, k))
                  *Fraction(comb(j, ell), comb(n, ell))
                  for (k, ell), a in poly.items() if k <= i and ell <= j),
                 Fraction(0))
             for j in range(n+1)] for i in range(m+1)]


def _range(matrix):
    flat = [value for row in matrix for value in row]
    return min(flat), max(flat)


def _split_line(line):
    levels = [line]
    while len(levels[-1]) > 1:
        previous = levels[-1]
        levels.append([(a+b)/2 for a, b in zip(previous, previous[1:])])
    return [row[0] for row in levels], [row[-1] for row in reversed(levels)]


def _split_matrix(matrix, axis):
    if axis == 1:
        pairs = [_split_line(row) for row in matrix]
        return [pair[0] for pair in pairs], [pair[1] for pair in pairs]
    columns = [[row[j] for row in matrix] for j in range(len(matrix[0]))]
    pairs = [_split_line(column) for column in columns]
    return ([[pair[0][i] for pair in pairs] for i in range(len(matrix))],
            [[pair[1][i] for pair in pairs] for i in range(len(matrix))])


def _trace(poly, axis, endpoint):
    trace = {}
    for powers, value in poly.items():
        remaining = powers[1-axis]
        coefficient = value if endpoint else (value if powers[axis] == 0 else 0)
        trace[remaining] = trace.get(remaining, Fraction(0)) + coefficient
    return {degree: value for degree, value in trace.items() if value}


def join_report(left, right, axis, left_scale, right_scale):
    """Exact full-edge continuity and first normal derivative check.
    Spatial first derivative equality eliminates interface local-time terms.
    """
    if axis not in (0, 1):
        raise ValueError("axis 0=time or 1=space required")
    a, b = rational(left_scale), rational(right_scale)
    if a <= 0 or b <= 0:
        raise ValueError("positive cell scales required")
    left, right = polynomial(left), polynomial(right)
    value_match = _trace(left, axis, 1) == _trace(right, axis, 0)
    derivative_match = (_trace(_derivative(left, axis, a), axis, 1)
                        == _trace(_derivative(right, axis, b), axis, 0))
    return dict(value_match=value_match, first_derivative_match=derivative_match,
                passed=value_match and derivative_match)


def certify_cell(value, risk, energy, *, duration, width, beta, diffusion,
                 temperature, bound, policy=None, max_depth=0,
                 target_width="0", max_nodes=4095):
    """Cover the entire cell with exact Bernstein residual bounds.
    policy=None means clip(-2D*V_x/lambda); otherwise policy is the specified
    power polynomial and must have an admitted Bernstein amplitude hull.
    Does not verify other cells, boundary traces, or the initial corner strip.
    """
    dt, dx, beta, diffusion, lam, bound = map(
        rational, (duration, width, beta, diffusion, temperature, bound))
    if dt <= 0 or dx <= 0 or diffusion <= 0 or lam <= 0 or bound < 0:
        raise ValueError("positive widths,D,lambda and nonnegative U required")
    if (type(max_depth) is not int or not 0 <= max_depth <= 12
            or type(max_nodes) is not int or not 1 <= max_nodes <= 4095):
        raise ValueError("bounded integer subdivision budget required")
    target = rational(target_width)
    if target < 0:
        raise ValueError("nonnegative target width required")
    v, q, e = map(polynomial, (value, risk, energy))
    r = lam/(4*diffusion)
    p = _derivative(v, 1, dx)

    def passive_residual(field):
        first = _derivative(field, 1, dx)
        return _add(_derivative(field, 0, dt), _scale(first, beta),
                    _scale(_derivative(first, 1, dx), -diffusion))

    av, aq, ae = map(passive_residual, (v, q, e))
    qx, ex = _derivative(q, 1, dx), _derivative(e, 1, dx)
    given = polynomial(policy) if policy is not None else None
    if given is not None:
        lower, upper = _range(_bernstein(given))
        if lower < -bound or upper > bound:
            raise ValueError("specified policy amplitude not certified by its hull")
    branches = {"plus_U": {(0, 0): bound},
                "minus_U": {(0, 0): -bound},
                "interior": _scale(p, -1/(2*r))}
    if not bound:
        branches = {"zero": {}}
    matrices = {"gradient": _bernstein(p)}
    for name, optimum in branches.items():
        actual = optimum if given is None else given
        hamiltonian = _add(_multiply(optimum, p),
                           _scale(_multiply(optimum, optimum), r))
        running = _scale(_multiply(actual, actual), r)
        fields = dict(
            value_residual=_add(av, _scale(hamiltonian, -1)),
            risk_residual=_add(aq, _scale(_multiply(actual, qx), -1)),
            energy_residual=_add(ae, _scale(_multiply(actual, ex), -1), _scale(running, -1)),
            policy_advantage=_add(_multiply(actual, p), running, _scale(hamiltonian, -1)))
        for label, field in fields.items():
            matrices[name+":"+label] = _bernstein(field)
    names = ("value_residual", "risk_residual", "energy_residual", "policy_advantage")
    pending = [(matrices, (Fraction(0), Fraction(1), Fraction(0), Fraction(1)), 0)]
    leaves, visited, budget_limited = [], 0, False
    threshold = 2*r*bound
    while pending:
        data, box, depth = pending.pop()
        visited += 1
        lower, upper = _range(data["gradient"])
        active = (["zero"] if not bound else
                  (["plus_U"] if lower <= -threshold else [])
                  + (["minus_U"] if upper >= threshold else [])
                  + (["interior"] if lower <= threshold and upper >= -threshold else []))
        bounds = {}
        for name in names:
            intervals = [_range(data[branch+":"+name]) for branch in active]
            lo, hi = min(a for a, _ in intervals), max(b for _, b in intervals)
            if name == "policy_advantage":
                lo = max(Fraction(0), lo)
                if hi < lo:
                    raise ArithmeticError("advantage enclosure inconsistent")
            bounds[name] = [lo, hi]
        widest = max(hi-lo for lo, hi in bounds.values())
        needs_split = depth < max_depth and (len(active) > 1 or widest > target)
        if needs_split and visited+len(pending)+2 <= max_nodes:
            axis = depth % 2
            split = {key: _split_matrix(matrix, axis) for key, matrix in data.items()}
            t0, t1, x0, x1 = box
            middle = ((t0+t1)/2 if axis == 0 else (x0+x1)/2)
            boxes = ((t0, middle, x0, x1), (middle, t1, x0, x1)) if axis == 0 else (
                     (t0, t1, x0, middle), (t0, t1, middle, x1))
            for side in (1, 0):
                pending.append(({key: pair[side] for key, pair in split.items()},
                                boxes[side], depth+1))
        else:
            budget_limited = budget_limited or needs_split
            leaves.append(dict(box=box, depth=depth, branches=active,
                               gradient=[lower, upper], bounds=bounds))
    coverage = sum(((leaf["box"][1]-leaf["box"][0])
                    *(leaf["box"][3]-leaf["box"][2]) for leaf in leaves), Fraction(0))
    if coverage != 1:
        raise ArithmeticError("cell coverage is incomplete")
    hull = {name: [min(leaf["bounds"][name][0] for leaf in leaves),
                   max(leaf["bounds"][name][1] for leaf in leaves)] for name in names}
    return dict(hull=hull, leaves=leaves, visited_nodes=visited,
                coverage_area=coverage, budget_limited=budget_limited,
                policy_kind="gradient_clip" if given is None else "specified_polynomial",
                arithmetic="exact Fraction; continuous cell hull, not sampled extrema")
