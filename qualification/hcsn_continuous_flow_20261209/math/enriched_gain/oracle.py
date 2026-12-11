"""Independent full-space formulation. Exact interpolation includes n equality rows."""
from itertools import combinations

import mpmath as mp

from hx_direct_gain_edit.oracle_qp import solve_full_kkt


def reference(H, B, y, lam, epsilon):
    if lam is not None:
        r = solve_full_kkt(H, B, y, lam, epsilon, digits=80)
        systems = r['all_active_systems']
        assert len(systems) == 7 and not any('exception' in s for s in systems)
        residual = max(r[k] for k in ('primal_violation', 'dual_violation',
                                      'stationarity_scaled', 'complementarity_scaled'))
        return r['theta'], r['objective'], residual, r['active_constraints']
    rows = [h+b for h, b in zip(H, B)]
    D = mp.matrix(rows)
    target = mp.matrix(y)
    n, k = D.rows, D.cols
    limits = [-mp.mpf(epsilon), -mp.mpf(epsilon), 1-mp.mpf(epsilon)]
    A = mp.zeros(3, k)
    A[0, k-2] = A[1, k-1] = -1
    A[2, k-2] = A[2, k-1] = 1
    winners = []
    for size in range(3):
        for active in combinations(range(3), size):
            C = mp.matrix(rows + [[A[i, j] for j in range(k)] for i in active])
            b = mp.matrix(y+[limits[i] for i in active])
            K = mp.zeros(k+n+size)
            K[:k, :k] = mp.eye(k)
            K[k:, :k] = C
            K[:k, k:] = C.T
            rhs = mp.matrix([0]*k+list(b))
            sol = mp.lu_solve(K, rhs)
            theta = mp.matrix(list(sol)[:k])
            dual = list(sol)[k+n:]
            violation = max([mp.norm(K*sol-rhs, mp.inf), mp.norm(D*theta-target, mp.inf)]
                            + [v-lim for v, lim in zip(A*theta, limits)]
                            + [-d for d in dual])
            if violation <= mp.mpf('1e-55'):
                winners.append((list(theta), mp.fdot(theta, theta)/2, violation, list(active)))
    if not winners:
        raise ArithmeticError('No admissible full equality-KKT solution')
    return min(winners, key=lambda row: row[1])
