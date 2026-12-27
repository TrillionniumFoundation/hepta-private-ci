"""Exact endpoint ambiguity for a fixed linear readout and a norm prior.

This research diagnostic uses rational arithmetic. It neither authenticates
observations nor implements a native training endpoint. No noisy, nonlinear,
or token-only observations are silently treated as exact linear targets.
"""

from fractions import Fraction


def rational(value):
    if isinstance(value, bool) or not isinstance(value, (int, Fraction)):
        raise TypeError("use an integer or Fraction, not a float or bool")
    return Fraction(value)


def dot(left, right):
    if len(left) != len(right):
        raise ValueError("inner-product dimension mismatch")
    return sum((a * b for a, b in zip(left, right)), Fraction())


def _solve(matrix, rhs):
    """Exact elimination for a nonsingular square matrix and one RHS."""
    n = len(matrix)
    work = [list(matrix[i]) + [rhs[i]] for i in range(n)]
    for j in range(n):
        pivot = next((i for i in range(j, n) if work[i][j]), None)
        if pivot is None:
            raise ArithmeticError("dependent selected feature basis")
        work[j], work[pivot] = work[pivot], work[j]
        scale = work[j][j]
        work[j] = [v / scale for v in work[j]]
        for i in range(j + 1, n):
            factor = work[i][j]
            if factor:
                work[i] = [a - factor * b for a, b in zip(work[i], work[j])]
    result = [Fraction() for _ in range(n)]
    for i in range(n - 1, -1, -1):
        result[i] = work[i][-1] - dot(work[i][i + 1:n], result[i + 1:])
    return result


class ExactEndpointSet:
    """All W satisfying W h_i=t_i and ||W-prior||_F^2 <= budget_squared.

    The feature vectors are rows; the weight matrix has one row per output.
    The center is the unique minimum-change interpolant. For a query h, the
    exact attainable output set is a Euclidean ball with center center @ h
    and squared radius free_budget_squared * ||projection_null(h)||^2.
    """

    def __init__(self, feature_rows, target_rows, prior, budget_squared):
        self.prior = [[rational(v) for v in row] for row in prior]
        if not self.prior or not self.prior[0]:
            raise ValueError("at least one feature and one output are required")
        self.outputs, self.width = len(self.prior), len(self.prior[0])
        if any(len(row) != self.width for row in self.prior):
            raise ValueError("ragged prior")
        self.features = [[rational(v) for v in row] for row in feature_rows]
        self.targets = [[rational(v) for v in row] for row in target_rows]
        if len(self.features) != len(self.targets):
            raise ValueError("feature/target row count mismatch")
        if any(len(row) != self.width for row in self.features):
            raise ValueError("feature width mismatch")
        if any(len(row) != self.outputs for row in self.targets):
            raise ValueError("target width mismatch")
        self.budget_squared = rational(budget_squared)
        if self.budget_squared < 0:
            raise ValueError("negative squared norm budget")

        # Incremental echelon rows select an exact independent feature basis.
        selected, echelon = [], []
        for index, row in enumerate(self.features):
            reduced = row[:]
            for pivot, basis in echelon:
                factor = reduced[pivot]
                reduced = [a - factor * b for a, b in zip(reduced, basis)]
            pivot = next((j for j, value in enumerate(reduced) if value), None)
            if pivot is not None:
                scale = reduced[pivot]
                echelon.append((pivot, [v / scale for v in reduced]))
                selected.append(index)
        self.basis = [self.features[i] for i in selected]
        self.rank = len(self.basis)
        self.gram = [[dot(a, b) for b in self.basis] for a in self.basis]
        self.delta = []
        for a in range(self.outputs):
            residual = [self.targets[i][a] - dot(self.prior[a], self.features[i])
                        for i in selected]
            coefficients = _solve(self.gram, residual)
            self.delta.append([
                sum((coefficients[k] * self.basis[k][j] for k in range(self.rank)),
                    Fraction()) for j in range(self.width)])
        self.center = [[a + b for a, b in zip(p, d)]
                       for p, d in zip(self.prior, self.delta)]
        if any(dot(self.center[a], h) != target[a]
               for h, target in zip(self.features, self.targets)
               for a in range(self.outputs)):
            raise ValueError("inconsistent exact endpoint observations")
        self.minimum_norm_squared = sum((dot(row, row) for row in self.delta), Fraction())
        self.free_budget_squared = self.budget_squared - self.minimum_norm_squared
        if self.free_budget_squared < 0:
            raise ValueError("no interpolant satisfies the declared norm budget")

    def null_projection(self, query):
        h = [rational(v) for v in query]
        if len(h) != self.width:
            raise ValueError("query width mismatch")
        coefficients = _solve(self.gram, [dot(v, h) for v in self.basis])
        return [h[j] - sum((coefficients[k] * self.basis[k][j]
                            for k in range(self.rank)), Fraction())
                for j in range(self.width)]

    def query(self, query):
        h = [rational(v) for v in query]
        z = self.null_projection(h)
        squared_distance = dot(z, z)
        return {"center": [dot(row, h) for row in self.center],
                "squared_distance_to_observed_span": squared_distance,
                "radius_squared": self.free_budget_squared * squared_distance,
                "null_projection": z}

    def rational_counterpair(self, query):
        """Return two rational feasible weights when this query is ambiguous.

        These need not attain the irrational boundary radius. Their exact
        inequality and common observations demonstrate actual ambiguity.
        """
        answer = self.query(query)
        z, norm = answer["null_projection"], answer["squared_distance_to_observed_span"]
        free = self.free_budget_squared
        if norm == 0 or free == 0:
            return None
        scale = min(Fraction(1), free / norm)
        change = [scale * value for value in z]
        plus, minus = [row[:] for row in self.center], [row[:] for row in self.center]
        plus[0] = [a + b for a, b in zip(plus[0], change)]
        minus[0] = [a - b for a, b in zip(minus[0], change)]
        return {"plus": plus, "minus": minus,
                "separation_first_output": 2 * scale * norm,
                "extra_norm_squared": scale * scale * norm}
