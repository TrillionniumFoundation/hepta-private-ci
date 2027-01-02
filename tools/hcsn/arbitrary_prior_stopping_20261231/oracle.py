"""Independent exhaustive dense Fraction reference for frozen N<=7 cases.

Does not import the candidate, its grid, its solver or its loader. The caller
durably records emit events; no observation or native call is made.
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
    if not 1 <= n <= 7 or any(len(row) != n for row in matrix):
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


def frozen_orbit(case):
    b, p, c = (Fraction(case[name]) for name in ("b", "p", "c"))
    if not (0 <= b <= 1 and Fraction(1, 2) < p < 1 and c > 0):
        raise ValueError("reference task domain")
    interval = case["interior"]
    if interval:
        low, high = interval
        indices = list(range(low, high + 1))
        if not 1 <= len(indices) <= 7:
            raise ValueError("reference internal extent")
        if not all(c < belief(b, p, k) < 1 - c for k in indices):
            raise AssertionError("predeclared internal interval")
        if not (belief(b, p, low - 1) <= c and belief(b, p, high + 1) >= 1 - c):
            raise AssertionError("predeclared complete orbit boundary")
        saved = sorted({0, *range(low - 1, high + 2)})
    elif b in (0, 1) or c >= Fraction(1, 2):
        indices, saved = [], [0]
    else:
        if not (b <= c and belief(b, p, 1) >= 1 - c):
            raise AssertionError("predeclared empty interior adjacent gap")
        indices, saved = [], [0, 1]
    if len(saved) != case["expected_rows"]:
        raise AssertionError("predeclared saved row count")
    return b, p, c, indices, saved


def enumerate_orbit(case, emit):
    b, p, c, indices, saved = frozen_orbit(case)
    n = len(indices)
    if case.get("reference_reuse"):
        raise ValueError("shifted case must consume retained reference; no repeat solve")
    policies = []
    values = {k: max(belief(b, p, k), 1 - belief(b, p, k)) for k in indices}
    for mask in range(1 << n) if n else ():
        matrix = [[Fraction(int(i == j)) for j in range(n)] for i in range(n)]
        rhs = []
        for i, k in enumerate(indices):
            q = belief(b, p, k)
            if not mask & (1 << i):
                rhs.append(max(q, 1 - q))
                continue
            probability = q * p + (1 - q) * (1 - p)
            value = -c
            for child, weight in ((k - 1, 1 - probability), (k + 1, probability)):
                if child in indices:
                    matrix[i][indices.index(child)] -= weight
                else:
                    child_belief = belief(b, p, child)
                    value += weight * max(child_belief, 1 - child_belief)
            rhs.append(bounded(value))
        solution = solve_dense(matrix, rhs, emit, dict(case=case["name"], policy_mask=mask))
        policies.append(tuple(solution))
        for k, value in zip(indices, solution):
            values[k] = max(values[k], value)
    return dict(case=case["name"], indices=indices, policies=policies,
                values=values, rows=readout_rows(case, values), new_solves=len(policies))


def readout_rows(case, values):
    b, p, c, indices, saved = frozen_orbit(case)
    position = {k: i for i, k in enumerate(saved)}
    rows = []
    for k in saved:
        q = belief(b, p, k)
        prob = q * p + (1 - q) * (1 - p)
        continuation = -c
        for child, weight in ((k - 1, 1 - prob), (k + 1, prob)):
            child_belief = belief(b, p, child)
            continuation += weight * values.get(child, max(child_belief, 1 - child_belief))
        weights = (q, 1 - q, bounded(continuation))
        value, action = max(weights), weights.index(max(weights))
        expected = values[k] if k in values else max(q, 1 - q)
        if value != expected:
            raise AssertionError("exhaustive reference Bellman equality")
        rows.append(dict(index=k, belief_h0=q, weights=weights, value=value, action=action,
                         children=[position[k - 1], position[k + 1]] if action == 2 else [-1, -1]))
    return rows


def reuse_shifted(case, retained, original_case, emit):
    b, p, c, indices, saved = frozen_orbit(case)
    old_b, old_p, old_c, old_indices, old_saved = frozen_orbit(original_case)
    if (p, c) != (old_p, old_c) or [k + 1 for k in indices] != old_indices:
        raise ValueError("exact reference orbit translation required")
    if [k + 1 for k in saved] != old_saved or any(
            belief(b, p, k) != belief(old_b, p, k + 1) for k in saved):
        raise ValueError("complete belief and saved-row bijection")
    if retained["case"] != original_case["name"] or len(retained["policies"]) != 128:
        raise ValueError("complete retained first-orbit reference required")
    values = {k: retained["values"][k + 1] for k in indices}
    rows = readout_rows(case, values)
    emit("reference_reuse", dict(case=case["name"], source=retained["case"],
                                  index_translation=1, retained_systems=128,
                                  new_solves=0, initial_old_index=1))
    return dict(case=case["name"], indices=indices, policies=retained["policies"],
                values=values, rows=rows, new_solves=0)
