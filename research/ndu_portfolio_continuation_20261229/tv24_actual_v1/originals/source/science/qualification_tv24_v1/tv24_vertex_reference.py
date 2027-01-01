"""Independent complete small-support TV-polytope vertex/CDF reference.

No production import and no clipped-CDF formula. Linear CDF extrema are taken
over a complete active-constraint enumeration, never nonlinear F at vertices.
"""
from fractions import Fraction
from itertools import combinations

__all__ = ["vertex_cdf_reference"]


def _solve(active, constraints, dimension, work, check):
    matrix = [[Fraction(value) for value in constraints[index]["coefficients"]]
              + [constraints[index]["bound"]] for index in active]
    current = work["partial_group"]
    current.update(matrix=matrix, rank=0, pivot_column=None, singular_at=None)
    for column in range(dimension):
        current["pivot_column"] = column
        work["pivot_attempts"] += 1
        check("pivot")
        rank = current["rank"]
        pivot = next((row for row in range(rank, dimension)
                      if matrix[row][column] != 0), None)
        if pivot is None:
            if current["singular_at"] is None:
                current["singular_at"] = column
            continue
        matrix[rank], matrix[pivot] = matrix[pivot], matrix[rank]
        divisor = matrix[rank][column]
        matrix[rank] = [value / divisor for value in matrix[rank]]
        for row in range(dimension):
            if row != rank:
                factor = matrix[row][column]
                matrix[row] = [matrix[row][item] - factor * matrix[rank][item]
                               for item in range(dimension + 1)]
                work["eliminated_rows"] += 1
        current["rank"] += 1
    if current["rank"] != dimension:
        return None
    return tuple(matrix[index][-1] for index in range(dimension))


def vertex_cdf_reference(counts, values, radius, *, work, checkpoint, emit):
    """Enumerate <=816 active sets, retaining every exact candidate or singular matrix."""
    if type(work) is not dict or work:
        raise TypeError("fresh caller-owned reference work")
    work.update(schema="hepta.tv24.vertex-reference.work.v1", entered=1,
        stage="entry", checkpoints_attempted=0, constraints=[], order=None,
        groups_attempted=0, groups_completed=0, pivot_attempts=0, eliminated_rows=0,
        constraint_evaluations=0, feasible_groups=0, vertices=[], partial_group=None,
        pending_records=[], batches_emitted=0, cdf_prefixes_completed=0,
        minimum_cdf=[], maximum_cdf=[], completed=False)

    def check(stage):
        work["stage"] = stage
        work["checkpoints_attempted"] += 1
        checkpoint()

    def flush():
        if work["pending_records"]:
            check("emit")
            emit(tuple(work["pending_records"]))
            work["batches_emitted"] += 1
            work["pending_records"].clear()

    try:
        if not callable(checkpoint) or not callable(emit):
            raise TypeError("reference checkpoint and original-retention callbacks")
        check("admission")
        if (type(counts) is not tuple or not 1 <= len(counts) <= 4
                or type(values) is not tuple or len(values) != len(counts)
                or any(type(count) is not int or not 0 <= count <= (1 << 40)
                       for count in counts)
                or not 0 < sum(counts) <= (1 << 40)
                or type(radius) is not Fraction or not 0 <= radius <= 1
                or max(radius.numerator.bit_length(), radius.denominator.bit_length()) > 64
                or any(type(value) is not Fraction
                       or max(abs(value.numerator).bit_length(),
                              value.denominator.bit_length()) > 4096 for value in values)):
            raise ValueError("bounded exact small-support reference input")
        size, dimension = len(counts), len(counts) - 1
        center = tuple(Fraction(count, sum(counts)) for count in counts)
        constraints = work["constraints"]
        for index in range(size):
            if index < dimension:
                coefficients = tuple(-int(item == index) for item in range(dimension))
                bound = Fraction(0)
            else:
                coefficients, bound = (1,) * dimension, Fraction(1)
            constraints.append(dict(kind="nonnegative", index=index,
                coefficients=coefficients, bound=bound))
        for mask in range(1, (1 << size) - 1):
            last = int(bool(mask & (1 << dimension)))
            coefficients = tuple(int(bool(mask & (1 << index))) - last
                                 for index in range(dimension))
            bound = sum((center[index] for index in range(size)
                         if mask & (1 << index)), Fraction(0)) + radius - last
            constraints.append(dict(kind="subset", mask=mask,
                coefficients=coefficients, bound=bound))
        order = tuple(sorted(range(size), key=lambda index: (values[index], index)))
        work["order"] = order
        seen = set()
        for active in combinations(range(len(constraints)), dimension):
            if work["groups_attempted"] >= 816:
                raise RuntimeError("fixed small-support active-set cap")
            current = dict(active_indices=active, solution=None, violations=())
            work["partial_group"] = current
            work["groups_attempted"] += 1
            check("active_group")
            solution = _solve(active, constraints, dimension, work, check)
            if solution is None:
                record = dict(active_indices=active, rank=current["rank"],
                    singular_at=current["singular_at"],
                    partial_matrix=tuple(tuple(row) for row in current["matrix"]),
                    solution=None, feasible=None, violations=())
            else:
                law = solution + (1 - sum(solution, Fraction(0)),)
                current["solution"] = law
                violations = []
                current["violations"] = violations
                for index, constraint in enumerate(constraints):
                    left = sum((coefficient * value for coefficient, value in
                                zip(constraint["coefficients"], solution)), Fraction(0))
                    work["constraint_evaluations"] += 1
                    if left > constraint["bound"]:
                        violations.append((index, left))
                feasible = not violations
                record = dict(active_indices=active, rank=dimension, singular_at=None,
                    partial_matrix=None, solution=law, feasible=feasible,
                    violations=tuple(violations))
                if feasible:
                    work["feasible_groups"] += 1
                    if law not in seen:
                        if len(work["vertices"]) >= {1: 1, 2: 2, 3: 9, 4: 32}[size]:
                            raise RuntimeError("complete-polytope vertex storage bound")
                        seen.add(law)
                        work["vertices"].append(law)
            work["pending_records"].append(record)
            work["groups_completed"] += 1
            if len(work["pending_records"]) == 64:
                flush()
        flush()
        if not work["vertices"]:
            raise AssertionError("nonempty bounded TV polytope has an enumerated vertex")
        for prefix in range(1, size + 1):
            check("cdf_linear_extrema")
            values_at_vertices = [sum((law[index] for index in order[:prefix]), Fraction(0))
                                  for law in work["vertices"]]
            work["minimum_cdf"].append(min(values_at_vertices))
            work["maximum_cdf"].append(max(values_at_vertices))
            work["cdf_prefixes_completed"] += 1
        result = dict(schema="hepta.tv24.vertex-cdf-reference.v1",
            order=order, minimum_cdf=tuple(work["minimum_cdf"]),
            maximum_cdf=tuple(work["maximum_cdf"]),
            vertex_count=len(work["vertices"]), constraints=len(constraints),
            active_sets=work["groups_completed"], every_active_set_recorded=True,
            full_vertices_are_in_caller_work=True, nonlinear_F_evaluated=False,
            linear_prefix_extrema_only=True)
        check("return")
        work["completed"] = True
        return result
    except BaseException as error:
        try:
            error.ndu_tv_reference_work = work
        except BaseException:
            pass
        raise
