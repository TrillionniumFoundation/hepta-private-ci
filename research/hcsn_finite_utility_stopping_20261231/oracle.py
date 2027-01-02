"""Independent finite-utility qualification reference; no candidate import.

Dense all-policy systems and exact affine reuse are limited to frozen cases.
Matrices, right-hand sides and solutions must be retained by the caller.
"""
from fractions import Fraction


def text(x):
    return f"{x.numerator}/{x.denominator}"


def bounded(x):
    if max(abs(x.numerator).bit_length(), x.denominator.bit_length()) > 8192:
        raise ValueError("independent reference rational budget")
    return x


def serial(value):
    if isinstance(value, Fraction):
        return text(value)
    if isinstance(value, dict):
        return {str(k): serial(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [serial(v) for v in value]
    return value


def solve_dense(matrix, rhs, emit, label):
    n = len(rhs)
    if not 1 <= n <= 5 or any(len(row) != n for row in matrix):
        raise ValueError("independent dense system extent")
    work = [list(row) + [v] for row, v in zip(matrix, rhs)]
    emit("reference_enter", serial(dict(label=label, matrix=matrix, rhs=rhs)))
    try:
        for col in range(n):
            pivot = next((r for r in range(col, n) if work[r][col]), None)
            if pivot is None:
                raise ValueError("singular proper-policy system")
            work[col], work[pivot] = work[pivot], work[col]
            scale = work[col][col]
            work[col] = [bounded(v / scale) for v in work[col]]
            for r in range(n):
                if r == col:
                    continue
                factor = work[r][col]
                work[r] = [bounded(a - bounded(factor * b))
                           for a, b in zip(work[r], work[col])]
        solution = [row[-1] for row in work]
        emit("reference_return", serial(dict(label=label, solution=solution)))
        residuals = [sum((a * x for a, x in zip(row, solution)), Fraction(0)) - b
                     for row, b in zip(matrix, rhs)]
        if any(residuals):
            raise AssertionError("independent exact residual")
        emit("reference_complete", serial(dict(label=label, residuals=residuals)))
        return solution
    except BaseException as error:
        try:
            emit("reference_failure", serial(dict(label=label, work=work, error=repr(error))))
        except BaseException as retention_error:
            error.add_note("reference failure retention also failed: " + repr(retention_error))
        raise


def belief(b, p, index):
    if b in (0, 1):
        return b
    odds = bounded(b / (1 - b) * (p / (1 - p)) ** index)
    return bounded(odds / (1 + odds))


def utilities(case):
    rows = [tuple(Fraction(x) for x in row) for row in case["u"]]
    if not 1 <= len(rows) <= 16 or any(len(row) != 2 for row in rows):
        raise ValueError("independent utility extent")
    return rows


def terminal(case, q):
    return tuple(bounded(q * u0 + (1 - q) * u1) for u0, u1 in utilities(case))


def gap(case, q):
    rows = utilities(case)
    perfect = q * max(row[0] for row in rows) + (1 - q) * max(row[1] for row in rows)
    return bounded(perfect - max(terminal(case, q)))


def verify_envelope(case):
    """Check level-set endpoints; empty cases use all affine-envelope knots."""
    c = Fraction(case["c"])
    if case["envelope"]:
        low, high = (Fraction(x) for x in case["envelope"])
        if not (0 < low < high < 1 and gap(case, low) == c
                and gap(case, high) == c and gap(case, (low + high) / 2) > c):
            raise AssertionError("independent continuation level set")
        return low, high
    rows, knots = utilities(case), {Fraction(0), Fraction(1)}
    for u0, u1 in rows:
        for v0, v1 in rows:
            slope = u0 - u1 - v0 + v1
            if slope:
                q = bounded((v1 - u1) / slope)
                if 0 <= q <= 1:
                    knots.add(q)
    if any(gap(case, q) > c for q in knots):
        raise AssertionError("independent nonempty envelope")
    return None


def frozen_orbit(case):
    b, p, c = (Fraction(case[name]) for name in ("b", "p", "c"))
    if not (0 <= b <= 1 and Fraction(1, 2) < p < 1 and c > 0):
        raise ValueError("reference task domain")
    envelope = verify_envelope(case)
    if case["interior"]:
        low, high = case["interior"]
        indices = list(range(low, high + 1))
        if not 1 <= len(indices) <= 5 or envelope is None:
            raise ValueError("reference internal extent")
        if not all(gap(case, belief(b, p, k)) > c for k in indices):
            raise AssertionError("predeclared complete internal interval")
        if not (belief(b, p, low - 1) <= envelope[0]
                and belief(b, p, high + 1) >= envelope[1]):
            raise AssertionError("predeclared external boundary")
        saved = sorted({0, *range(low - 1, high + 2)})
    elif b in (0, 1) or envelope is None:
        indices, saved = [], [0]
    else:
        if not (case.get("saved") == [0, 1] and b <= envelope[0]
                and belief(b, p, 1) >= envelope[1]):
            raise AssertionError("empty internal orbit must straddle full envelope")
        indices, saved = [], [0, 1]
    if len(saved) != case["rows"]:
        raise AssertionError("frozen stored row count")
    return b, p, c, indices, saved


def system(case, mask, indices):
    b, p, c = (Fraction(case[name]) for name in ("b", "p", "c"))
    n = len(indices)
    matrix = [[Fraction(int(i == j)) for j in range(n)] for i in range(n)]
    rhs = []
    for i, k in enumerate(indices):
        q = belief(b, p, k)
        if not mask & (1 << i):
            rhs.append(max(terminal(case, q)))
            continue
        probability, value = q * p + (1 - q) * (1 - p), -c
        for child, weight in ((k - 1, 1 - probability), (k + 1, probability)):
            if child in indices:
                matrix[i][indices.index(child)] -= weight
            else:
                value += weight * max(terminal(case, belief(b, p, child)))
        rhs.append(bounded(value))
    return matrix, rhs


def readout_rows(case, values):
    b, p, c, indices, saved = frozen_orbit(case)
    position = {k: i for i, k in enumerate(saved)}
    rows = []
    for k in saved:
        q = belief(b, p, k)
        prob, continuation = q * p + (1 - q) * (1 - p), -c
        for child, weight in ((k - 1, 1 - prob), (k + 1, prob)):
            child_belief = belief(b, p, child)
            continuation += weight * values.get(child, max(terminal(case, child_belief)))
        stops = terminal(case, q)
        weights = (*stops, bounded(continuation))
        value, action = max(weights), weights.index(max(weights))
        expected = values[k] if k in values else max(stops)
        if value != expected:
            raise AssertionError("independent all-action Bellman equality")
        rows.append(dict(index=k, belief_h0=q, weights=weights, value=value,
                         action=action, children=[position[k - 1], position[k + 1]]
                         if action == len(stops) else [-1, -1]))
    return rows


def enumerate_orbit(case, emit):
    b, p, c, indices, saved = frozen_orbit(case)
    if case.get("parent"):
        raise ValueError("affine case must use retained reference, not another solve")
    values = {k: max(terminal(case, belief(b, p, k))) for k in indices}
    records = []
    for mask in range(1 << len(indices)) if indices else ():
        matrix, rhs = system(case, mask, indices)
        solution = solve_dense(matrix, rhs, emit, dict(case=case["name"], mask=mask))
        records.append(dict(mask=mask, matrix=matrix, rhs=rhs, solution=solution))
        for k, value in zip(indices, solution):
            values[k] = max(values[k], value)
    if len(records) != case["new_reference_systems"]:
        raise AssertionError("frozen independent reference solve count")
    return dict(case=case["name"], indices=indices, records=records, values=values,
                rows=readout_rows(case, values), new_solves=len(records))


def reuse_affine(case, retained, parent_case, emit):
    b, p, c, indices, saved = frozen_orbit(case)
    ob, op, oc, old_indices, old_saved = frozen_orbit(parent_case)
    scale = Fraction(case["scale"])
    offsets = tuple(Fraction(x) for x in case["offsets"])
    if not (scale > 0 and (b, p) == (ob, op) and c == scale * oc
            and indices == old_indices and saved == old_saved):
        raise AssertionError("affine orbit and cost binding")
    expected_utilities = [tuple(scale * x + offsets[h] for h, x in enumerate(row))
                          for row in utilities(parent_case)]
    if utilities(case) != expected_utilities or retained["case"] != case["parent"]:
        raise AssertionError("affine terminal utility binding")
    def offset(k):
        q = belief(b, p, k)
        return q * offsets[0] + (1 - q) * offsets[1]
    records = []
    for original in retained["records"]:
        mask = original["mask"]
        matrix, rhs = system(case, mask, indices)
        solution = [bounded(scale * x + offset(k))
                    for k, x in zip(indices, original["solution"])]
        record = dict(case=case["name"], parent=parent_case["name"], mask=mask,
                      matrix=matrix, rhs=rhs, transformed_solution=solution,
                      new_solves=0)
        emit("reference_affine_reuse_before_check", serial(record))
        residuals = [sum((a * x for a, x in zip(row, solution)), Fraction(0)) - y
                     for row, y in zip(matrix, rhs)]
        if matrix != original["matrix"] or any(residuals):
            raise AssertionError("retained policy transform exact residual")
        emit("reference_affine_reuse_checked", serial(dict(case=case["name"],
                   mask=mask, residuals=residuals, new_solves=0)))
        records.append(dict(mask=mask, matrix=matrix, rhs=rhs, solution=solution))
    if len(records) != case["reuse_systems"] or len(records) != 8:
        raise AssertionError("complete eight retained policies required")
    values = {k: bounded(scale * retained["values"][k] + offset(k)) for k in indices}
    return dict(case=case["name"], indices=indices, records=records, values=values,
                rows=readout_rows(case, values), new_solves=0,
                retained_policy_residual_checks=len(records))
