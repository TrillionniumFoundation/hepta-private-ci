"""Exact, read-only comparison of a hard-floor selector and its energy minimizer.

No array, file, optimizer, candidate, or model I/O occurs in this module.
Numerical inputs are ordinary Fraction objects; outputs contain exact hex ratios.
"""
from fractions import Fraction as F

ZERO, ONE, TWO = F(0), F(1), F(2)
MAX_COLUMNS, MAX_EXPLICIT_LINES, MAX_BITS = 768, 43, 8192


class LimitError(ValueError):
    """A fixed count or rational-representation cap was exceeded."""


def _sequence(value, name, length=None, cap=None):
    if type(value) not in (list, tuple):
        raise ValueError(name + " must be an ordinary list or tuple")
    if length is not None and len(value) != length:
        raise ValueError(name + " has an invalid length")
    if cap is not None and len(value) > cap:
        raise LimitError(name + " exceeds its fixed count cap")
    return value


def _counts():
    return dict.fromkeys((
        "fraction_checks_attempted", "fraction_checks_completed",
        "fraction_arithmetic_attempted", "fraction_arithmetic_completed",
        "maximum_fraction_bits_observed", "maximum_fraction_bits_accepted",
        "principal_minors_attempted", "principal_minors_completed",
        "input_columns", "input_explicit_lines", "energy_lines_completed",
        "hulls_attempted", "hulls_completed", "equal_slope_lines_removed",
        "hull_intersections_attempted", "hull_intersections_completed",
        "hull_lines_popped", "hull_lines_retained", "interior_hull_breakpoints",
        "critical_points_attempted", "critical_points_completed",
        "hull_value_evaluations_attempted", "hull_value_evaluations_completed",
        "positive_witnesses_attempted", "positive_witnesses_completed",
        "columns_completed", "dominated_columns", "violating_columns"), 0)


class _Arithmetic:
    def __init__(self, work):
        self.work = work

    def check(self, value):
        self.work["fraction_checks_attempted"] += 1
        if type(value) is not F:
            raise ValueError("all numerical inputs must be exact Fraction objects")
        bits = max(abs(value.numerator).bit_length(), value.denominator.bit_length())
        self.work["maximum_fraction_bits_observed"] = max(
            bits, self.work["maximum_fraction_bits_observed"])
        if bits > MAX_BITS:
            raise LimitError("Fraction numerator or denominator exceeds 8192 bits")
        self.work["fraction_checks_completed"] += 1
        self.work["maximum_fraction_bits_accepted"] = max(
            bits, self.work["maximum_fraction_bits_accepted"])
        return value

    def operation(self, x, y, symbol):
        self.work["fraction_arithmetic_attempted"] += 1
        if symbol == "+":
            value = x + y
        elif symbol == "-":
            value = x - y
        elif symbol == "*":
            value = x * y
        else:
            if y == ZERO:
                raise ValueError("exact division by zero")
            value = x / y
        value = self.check(value)
        self.work["fraction_arithmetic_completed"] += 1
        return value

    def add(self, x, y):
        return self.operation(x, y, "+")

    def sub(self, x, y):
        return self.operation(x, y, "-")

    def mul(self, x, y):
        return self.operation(x, y, "*")

    def div(self, x, y):
        return self.operation(x, y, "/")

    def total(self, values):
        result = ZERO
        for value in values:
            result = self.add(result, value)
        return result


def _validate(gram, w, columns, left, right, c, a):
    g = tuple(tuple(a.check(x) for x in _sequence(row, "Gram row", 3))
              for row in _sequence(gram, "Gram", 3))
    if any(g[i][j] != g[j][i] for i in range(3) for j in range(3)):
        raise ValueError("Gram must be exactly symmetric")
    minors = []
    for i in range(3):
        a.work["principal_minors_attempted"] += 1
        minors.append(g[i][i])
        a.work["principal_minors_completed"] += 1
    for i, j in ((0, 1), (0, 2), (1, 2)):
        a.work["principal_minors_attempted"] += 1
        minors.append(a.sub(a.mul(g[i][i], g[j][j]), a.mul(g[i][j], g[i][j])))
        a.work["principal_minors_completed"] += 1
    a.work["principal_minors_attempted"] += 1
    det = a.add(a.sub(a.mul(g[0][0], minors[5]), a.mul(g[0][1],
        a.sub(a.mul(g[0][1], g[2][2]), a.mul(g[0][2], g[1][2])))),
        a.mul(g[0][2], a.sub(a.mul(g[0][1], g[1][2]), a.mul(g[0][2], g[1][1]))))
    minors.append(det)
    a.work["principal_minors_completed"] += 1
    if any(x < ZERO for x in minors):
        raise ValueError("Gram must be positive semidefinite")
    w = tuple(a.check(x) for x in _sequence(w, "w", cap=MAX_COLUMNS))
    if not w:
        raise ValueError("at least one column is required")
    a.work["input_columns"] = len(w)
    exact_c = a.total(a.mul(x, x) for x in w)
    if exact_c <= ZERO or (c is not None and a.check(c) != exact_c):
        raise ValueError("c must be positive and equal exact sum(w_j squared)")
    parsed = []
    for lines in _sequence(columns, "columns", len(w)):
        column = []
        for line in _sequence(lines, "explicit lines", cap=MAX_EXPLICIT_LINES):
            column.append(tuple(a.check(x) for x in _sequence(line, "affine line", 2)))
            a.work["input_explicit_lines"] += 1
        parsed.append(tuple(column))
    left, right = a.check(left), a.check(right)
    if not ZERO <= left <= right <= ONE or right == ZERO:
        raise ValueError("domain must satisfy 0 <= left <= right <= 1 and right > 0")
    return g, w, tuple(parsed), left, right, exact_c


def _hull(lines, a):
    a.work["hulls_attempted"] += 1
    best = {ZERO: ZERO}
    for intercept, slope in lines:
        if slope in best:
            a.work["equal_slope_lines_removed"] += 1
        if slope not in best or intercept > best[slope]:
            best[slope] = intercept
    hull, starts = [], []
    for slope, intercept in sorted(best.items()):
        start = None
        while hull:
            a.work["hull_intersections_attempted"] += 1
            start = a.div(a.sub(hull[-1][0], intercept), a.sub(slope, hull[-1][1]))
            a.work["hull_intersections_completed"] += 1
            if len(hull) == 1 or start > starts[-1]:
                break
            hull.pop()
            starts.pop()
            a.work["hull_lines_popped"] += 1
        hull.append((intercept, slope))
        starts.append(start if len(hull) > 1 else None)
    a.work["hull_lines_retained"] += len(hull)
    a.work["hulls_completed"] += 1
    return hull, starts


def _hull_at(hull, starts, point, energy_line, a):
    a.work["hull_value_evaluations_attempted"] += 1
    index = 0
    for i, start in enumerate(starts[1:], 1):
        if start > point:
            break
        index = i
    intercept, slope = hull[index]
    h = a.add(intercept, a.mul(slope, point))
    ell = a.add(energy_line[0], a.mul(energy_line[1], point))
    slack = a.sub(h, ell)
    a.work["hull_value_evaluations_completed"] += 1
    return slack, h, ell, index


def _column(index, lines, energy_line, left, right, gvv, a):
    hull, starts = _hull(lines, a)
    interior = [x for x in starts[1:] if left < x < right]
    a.work["interior_hull_breakpoints"] += len(interior)
    points = [left] + interior + ([right] if left != right else [])
    minimum, at = None, None
    for point in points:
        a.work["critical_points_attempted"] += 1
        slack, _, _, _ = _hull_at(hull, starts, point, energy_line, a)
        a.work["critical_points_completed"] += 1
        if minimum is None or slack < minimum:
            minimum, at = slack, point
    witness = None
    if minimum < ZERO and right > ZERO:
        a.work["positive_witnesses_attempted"] += 1
        point = at
        if point == ZERO:
            _, _, _, active = _hull_at(hull, starts, ZERO, energy_line, a)
            segment_right = min([right] + [x for x in starts[1:] if x > ZERO])
            slope = a.sub(hull[active][1], energy_line[1])
            magnitude = slope if slope >= ZERO else a.sub(ZERO, slope)
            distance = a.div(a.sub(ZERO, minimum), a.mul(TWO, a.add(magnitude, ONE)))
            point = min(a.div(segment_right, TWO), distance)
        slack, h, ell, _ = _hull_at(hull, starts, point, energy_line, a)
        if not left <= point <= right or point <= ZERO or slack >= ZERO:
            raise ArithmeticError("positive violation witness invariant failed")
        witness = {"u": point, "floor": h, "energy_line": ell,
                   "slack": slack, "strict_energy_improvement": a.mul(gvv, a.mul(slack, slack))}
        a.work["positive_witnesses_completed"] += 1
    dominated = minimum >= ZERO
    a.work["columns_completed"] += 1
    a.work["dominated_columns" if dominated else "violating_columns"] += 1
    return {"column": index, "dominated": dominated, "minimum_slack": minimum,
            "minimum_at": at, "critical_point_count": len(points),
            "hull_line_count": len(hull), "positive_violation": witness}


def fraction_record(value):
    if type(value) is not F:
        raise ValueError("exact Fraction required for serialization")
    return {"numerator_hex": hex(value.numerator), "denominator_hex": hex(value.denominator)}


def _jsonable(value):
    if type(value) is F:
        return fraction_record(value)
    if type(value) is dict:
        return {key: _jsonable(item) for key, item in value.items()}
    if type(value) in (list, tuple):
        return [_jsonable(item) for item in value]
    return value


def audit_domination(gram, w, columns, left=ZERO, right=ONE, *, c=None, trace=None):
    """Check all old upper-hull vertices, never just whole-domain endpoints.

    The private vectors in the result must not be published without review.
    The endpoint u=0 is only a continuity test, never a finite-energy point.
    A narrower domain never implies coverage of (0,1]; scope is reported separately.
    """
    if trace is not None and (type(trace) is not dict or trace):
        raise ValueError("trace must be None or an empty ordinary dict")
    target = {} if trace is None else trace
    work = _counts()
    target.update(api="audit_domination", status="running", completed=False,
                  error_type=None, error=None, work=work)
    try:
        a = _Arithmetic(work)
        g, w, columns, left, right, exact_c = _validate(gram, w, columns, left, right, c, a)
        gvv = g[2][2]
        result = {"schema": "hepta.kappa-domination.exact.v1", "c": exact_c,
            "scope": {"left": left, "right": right, "has_positive_u": right > ZERO,
                      "full_positive_domain_covered": left == ZERO and right == ONE},
            "caps": {"columns": MAX_COLUMNS, "explicit_lines": MAX_EXPLICIT_LINES,
                     "fraction_bits": MAX_BITS, "implicit_zero_line": True},
            "gvv_zero_energy_independent": gvv == ZERO,
            "all_energy_lines_dominated": None, "global_minimum_slack": None,
            "minimal_selector_is_joint_optimal_on_domain": True,
            "literal_append_fits_scalar_line_cap": None,
            "needed_append_fits_scalar_line_cap_on_domain": True,
            "energy_lines_private": [], "columns_private": []}
        if gvv == ZERO:
            if g[0][2] != ZERO or g[1][2] != ZERO:
                raise ArithmeticError("PSD zero-norm cross invariant failed")
        else:
            for j, (weight, lines) in enumerate(zip(w, columns)):
                energy_line = (a.div(a.sub(ZERO, a.mul(weight, g[0][2])), gvv),
                               a.div(a.sub(ZERO, a.mul(weight, g[1][2])), gvv))
                work["energy_lines_completed"] += 1
                result["energy_lines_private"].append(energy_line)
                result["columns_private"].append(_column(j, lines, energy_line, left, right, gvv, a))
            records = result["columns_private"]
            dominated = all(item["dominated"] for item in records)
            result.update(all_energy_lines_dominated=dominated,
                global_minimum_slack=min(item["minimum_slack"] for item in records),
                minimal_selector_is_joint_optimal_on_domain=dominated,
                literal_append_fits_scalar_line_cap=all(len(x) < MAX_EXPLICIT_LINES for x in columns),
                needed_append_fits_scalar_line_cap_on_domain=all(
                    len(lines) < MAX_EXPLICIT_LINES or item["dominated"]
                    for lines, item in zip(columns, records)))
        result["work"] = dict(work)
        result = _jsonable(result)
        target["completed"] = True
        return result
    except BaseException as exc:
        target["error_type"], target["error"] = type(exc).__name__, str(exc)
        raise
    finally:
        target["status"] = "completed" if target["completed"] else "failed"
