"""Exact finite linear boundary-control qualification; no LLM is trained."""

from fractions import Fraction as F
import hashlib
import itertools
import json
from pathlib import Path
import platform
import sys
import time


def matrix(rows):
    return [[F(x) for x in row] for row in rows]


def transpose(a):
    return [list(row) for row in zip(*a)]


def matmul(a, b):
    return [[sum((x * y for x, y in zip(row, col)), F(0))
             for col in zip(*b)] for row in a]


def action(a, x):
    return [sum((v * w for v, w in zip(row, x)), F(0)) for row in a]


def add(a, b):
    return [[x + y for x, y in zip(ar, br)] for ar, br in zip(a, b)]


def eye(n):
    return [[F(i == j) for j in range(n)] for i in range(n)]


def solve(a, b):
    """Exact row reduction, with free variables set to zero; None if infeasible."""
    aug = [list(row) + [value] for row, value in zip(a, b)]
    rows, cols = len(a), len(a[0])
    pivot_row, pivots = 0, []
    for col in range(cols):
        found = next((i for i in range(pivot_row, rows) if aug[i][col]), None)
        if found is None:
            continue
        aug[pivot_row], aug[found] = aug[found], aug[pivot_row]
        divisor = aug[pivot_row][col]
        aug[pivot_row] = [v / divisor for v in aug[pivot_row]]
        for i in range(rows):
            if i != pivot_row and aug[i][col]:
                factor = aug[i][col]
                aug[i] = [x - factor * y for x, y in zip(aug[i], aug[pivot_row])]
        pivots.append(col)
        pivot_row += 1
        if pivot_row == rows:
            break
    if any(all(v == 0 for v in row[:cols]) and row[-1] != 0 for row in aug):
        return None
    result = [F(0) for _ in range(cols)]
    for i, col in enumerate(pivots):
        result[col] = aug[i][-1]
    return result


def ldlt_solve(a, b):
    """Independent exact positive-definite factorization for the soft dual."""
    n = len(a)
    lower, diagonal = eye(n), [F(0)] * n
    for j in range(n):
        diagonal[j] = a[j][j] - sum(lower[j][k] ** 2 * diagonal[k] for k in range(j))
        if diagonal[j] <= 0:
            raise ValueError("not positive definite")
        for i in range(j + 1, n):
            lower[i][j] = (a[i][j] - sum(lower[i][k] * lower[j][k] * diagonal[k]
                                       for k in range(j))) / diagonal[j]
    y = [F(0)] * n
    for i in range(n):
        y[i] = b[i] - sum(lower[i][j] * y[j] for j in range(i))
    x = [y[i] / diagonal[i] for i in range(n)]
    for i in reversed(range(n)):
        x[i] -= sum(lower[j][i] * x[j] for j in range(i + 1, n))
    return x


def rollout(problem, controls):
    x = list(problem["initial"])
    offset = 0
    for a, b in zip(problem["a"], problem["b"]):
        width = len(b[0])
        free, forced = action(a, x), action(b, controls[offset:offset + width])
        x = [f + u for f, u in zip(free, forced)]
        offset += width
    return x, action(problem["c"], x)


def design(problem):
    propagator = eye(len(problem["initial"]))
    blocks = []
    for a, b in reversed(list(zip(problem["a"], problem["b"]))):
        blocks.append(matmul(matmul(problem["c"], propagator), b))
        propagator = matmul(propagator, a)
    blocks.reverse()
    return [sum((block[row] for block in blocks), []) for row in range(len(problem["c"]))]


def gram(k, costs, slots=None):
    if slots is None:
        slots = range(len(costs))
    return [[sum((k[i][s] * k[j][s] / costs[s] for s in slots), F(0))
             for j in range(len(k))] for i in range(len(k))]


def recover(k, costs, multiplier):
    return [value / cost for value, cost in zip(action(transpose(k), multiplier), costs)]


def adjoint_residual(problem, controls, multiplier):
    p = [-v for v in action(transpose(problem["c"]), multiplier)]
    offset = len(controls)
    residuals = []
    for a, b in reversed(list(zip(problem["a"], problem["b"]))):
        width = len(b[0])
        offset -= width
        contribution = action(transpose(b), p)
        residuals += [problem["costs"][offset+i] * controls[offset+i] + contribution[i]
                      for i in range(width)]
        p = action(transpose(a), p)
    return residuals


def fixtures():
    a = [matrix([[1, 0, "1/2"], [0, 1, 0], [0, 0, "1/2"]]),
         matrix([[1, "1/4", "1/2"], [0, 1, "1/3"], [0, 0, "2/3"]]),
         matrix([[1, 0, "1/2"], ["1/5", 1, 0], [0, 0, "3/4"]])]
    b = [matrix([[0, 0], [0, 1], [1, 0]]),
         matrix([[0, 1], [1, 0], [0, "1/2"]]),
         matrix([[1, 0], [0, 1], [0, 0]])]
    shared = dict(a=a, b=b, initial=[F(1), F(-1), F(1, 2)], costs=list(map(F, range(2, 8))))
    result = []
    for name, c, target in [
        ("coupled_memory_parameters", [[1, 0, 0], [0, 1, 0]], ["3/2", "-2/3"]),
        ("coupled_memory_observed", [[0, 0, 1], [1, -1, 0]], ["1/3", "5/4"]),
    ]:
        result.append(dict(shared, name=name, c=matrix(c), residual=list(map(F, target)),
                           sigma=matrix([[2, "1/3"], ["1/3", 1]]), hard_feasible=True))
    for last, feasible in [(2, True), (3, False)]:
        result.append(dict(name=f"rank_deficient_{feasible}", a=[eye(2), eye(2)],
                           b=[matrix([[1], [0]]), matrix([[2], [0]])],
                           c=matrix([[1, 0], [2, 0]]), initial=[F(2), F(3)],
                           costs=[F(2), F(3)], residual=[F(1), F(last)],
                           sigma=eye(2), hard_feasible=feasible))
    for target, feasible in [(0, True), (1, False)]:
        result.append(dict(name=f"zero_channel_{feasible}", a=[matrix([["1/2"]])],
                           b=[matrix([[0]])], c=eye(1), initial=[F(2)], costs=[F(3)],
                           residual=[F(target)], sigma=eye(1), hard_feasible=feasible))
    return result


def qualify(problem):
    k, costs, target = design(problem), problem["costs"], problem["residual"]
    n, m = len(costs), len(k)
    _, free = rollout(problem, [F(0)] * n)
    columns = []
    for j in range(n):
        unit = [F(i == j) for i in range(n)]
        _, observed = rollout(problem, unit)
        columns.append([x-y for x, y in zip(observed, free)])
    assert k == transpose(columns)
    g = gram(k, costs)
    partitions = [list(range(0, n, 2)), list(range(1, n, 2))]
    pieces = [gram(k, costs, part) for part in partitions]
    for order in itertools.permutations(range(2)):
        assert add(pieces[order[0]], pieces[order[1]]) == g
    multiplier = solve(g, target)
    assert (multiplier is not None) == problem["hard_feasible"]
    hard = dict(feasible=multiplier is not None)
    if multiplier is not None:
        u = recover(k, costs, multiplier)
        # A distinct, full KKT system provides the reference control.
        kkt = [[F(costs[i] if i == j else 0) for j in range(n)] + list(transpose(k)[i])
               for i in range(n)] + [list(row) + [F(0)] * m for row in k]
        oracle = solve(kkt, [F(0)] * n + target)
        assert oracle is not None and oracle[:n] == u
        state, observed = rollout(problem, u)
        assert observed == [x+y for x, y in zip(free, target)]
        assert not any(adjoint_residual(problem, u, multiplier))
        energy = sum(r*x*x for r, x in zip(costs, u)) / 2
        assert energy == sum(x*y for x, y in zip(target, multiplier)) / 2
        unit = [F(i == 0) for i in range(n)]
        projection_multiplier = solve(g, action(k, unit))
        projection = recover(k, costs, projection_multiplier)
        null = [x-y for x, y in zip(unit, projection)]
        assert not any(action(k, null))
        excess = sum(r*(x+v)**2 for r, x, v in zip(costs, u, null)) / 2 - energy
        assert excess == sum(r*v*v for r, v in zip(costs, null)) / 2
        hard.update(control=u, state=state, output=observed, energy=energy,
                    null_direction=null, null_energy_excess=excess,
                    original_kkt_exact=True, adjoint_exact=True)
    soft_multiplier = ldlt_solve(add(g, problem["sigma"]), target)
    u = recover(k, costs, soft_multiplier)
    sigma_inv_k = transpose([solve(problem["sigma"], column) for column in transpose(k)])
    primal_hessian = add([[F(costs[i] if i == j else 0) for j in range(n)] for i in range(n)],
                        matmul(transpose(k), sigma_inv_k))
    primal_rhs = action(transpose(k), solve(problem["sigma"], target))
    assert solve(primal_hessian, primal_rhs) == u
    assert not any(adjoint_residual(problem, u, soft_multiplier))
    _, output = rollout(problem, u)
    residual = [x-y-z for x, y, z in zip(output, free, target)]
    assert residual == [-x for x in action(problem["sigma"], soft_multiplier)]
    return dict(name=problem["name"], source=problem, design=k, gram=g, free_output=free,
                hard=hard, soft=dict(control=u, output=output, residual=residual,
                                    original_hessian_exact=True, adjoint_exact=True),
                raw_rollout_design_exact=True, cell_merge_orders=2)


def main():
    if not __debug__:
        raise RuntimeError("qualification requires assertions; run without -O")
    started, cpu = time.perf_counter(), time.process_time()
    cases = [qualify(p) for p in fixtures()]
    p = fixtures()[0]
    naive = [sum((matmul(p["c"], b)[row] for b in p["b"]), []) for row in range(2)]
    naive_u = recover(naive, p["costs"], solve(gram(naive, p["costs"]), p["residual"]))
    _, actual = rollout(p, naive_u)
    _, free = rollout(p, [F(0)] * len(p["costs"]))
    defect = [x-y-z for x, y, z in zip(actual, free, p["residual"])]
    assert any(defect)
    result = dict(schema="hepta-coupled-boundary-exact-v1", passed=True, cases=cases,
                  counts=dict(problems=6, hard_feasible=4, hard_infeasible=2,
                              soft_solves=6, cell_merge_orders=12),
                  omitted_downstream_propagation=dict(control=naive_u, terminal_defect=defect),
                  scope="Known finite linear systems, exact rational algebra; no LLM, stochastic solver, WAN, or speedup experiment.",
                  execution=dict(python=sys.version, platform=platform.platform(),
                                 cpu_seconds=time.process_time()-cpu,
                                 wall_seconds=time.perf_counter()-started,
                                 source_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest()))
    output = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("reachability_results.json")
    output.write_text(json.dumps(result, default=str, indent=2, sort_keys=True)+"\n")
    print(json.dumps({"passed":result["passed"],"counts":result["counts"],
                      "execution":result["execution"]},indent=2))


if __name__ == "__main__":
    main()
