"""Independent exact primal/dual/Farkas/ray checks against original LP rows."""
from fractions import Fraction as F

from exact_simplex import Problem


def need(condition, message):
    if not condition:
        raise ValueError(message)


def vector(value, length, nonnegative=False):
    need(type(value) is tuple and len(value) == length
         and all(type(v) is F and (not nonnegative or v >= 0) for v in value),
         "Complete exact witness vector")


def dot(a, b):
    need(len(a) == len(b), "Complete exact dot product")
    return sum((x * y for x, y in zip(a, b)), F(0))


def transpose(matrix, y):
    return tuple(sum((row[j] * v for row, v in zip(matrix, y)), F(0))
                 for j in range(len(matrix[0])))


def primal(problem, x):
    vector(x, len(problem.objective), True)
    need(all(dot(row, x) == b for row, b in zip(problem.matrix, problem.rhs)),
         "All original equality rows hold exactly")


def verify(problem, result):
    need(type(problem) is Problem and type(result) is dict, "Explicit original problem and result")
    status = result.get("status")
    if status == "resource_limit":
        need(result.get("mathematical_feasibility_or_optimality_claimed") is False,
             "A resource limit has no mathematical conclusion")
        return {"status": status, "proof_available": False}
    if status == "optimal":
        x, y = result["primal"], result["dual"]
        primal(problem, x)
        vector(y, len(problem.rhs))
        products = transpose(problem.matrix, y)
        need(all(v <= c for v, c in zip(products, problem.objective)),
             "Every original dual inequality holds exactly")
        objective, bound = dot(problem.objective, x), dot(problem.rhs, y)
        need(objective == bound and result["objective"] == objective, "Exact zero primal-dual gap")
        return {"status": status, "proof_available": True, "objective": objective,
                "primal_dual_gap": F(0), "all_original_rows_and_columns_checked": True}
    if status == "infeasible":
        y = result["farkas"]
        vector(y, len(problem.rhs))
        need(all(v >= 0 for v in transpose(problem.matrix, y)), "Original A^T y is nonnegative")
        contradiction = dot(problem.rhs, y)
        need(contradiction < 0, "Original b^T y is strictly negative")
        return {"status": status, "proof_available": True, "contradiction": contradiction,
                "all_original_rows_and_columns_checked": True}
    if status == "unbounded":
        x, ray = result["primal"], result["ray"]
        primal(problem, x)
        vector(ray, len(problem.objective), True)
        need(all(dot(row, ray) == 0 for row in problem.matrix), "Feasible nonnegative recession ray")
        descent = dot(problem.objective, ray)
        need(descent < 0, "Strictly improving objective direction")
        return {"status": status, "proof_available": True, "ray_objective_slope": descent,
                "all_original_rows_and_columns_checked": True}
    raise ValueError("Unknown mathematical status")
