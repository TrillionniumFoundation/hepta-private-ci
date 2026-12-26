"""Exact, finite synthetic qualification; never reads a model or calls a solver."""
import hashlib
import itertools
import json
import os
from pathlib import Path
import resource
import signal
import sys
import time
from fractions import Fraction as Q


def solve(matrix, rhs):
    n = len(rhs)
    a = [list(row) + [b] for row, b in zip(matrix, rhs)]
    for col in range(n):
        pivot = next((i for i in range(col, n) if a[i][col]), None)
        if pivot is None:
            return None
        a[col], a[pivot] = a[pivot], a[col]
        divisor = a[col][col]
        a[col] = [v / divisor for v in a[col]]
        for i in range(n):
            if i != col:
                factor = a[i][col]
                a[i] = [v - factor * w for v, w in zip(a[i], a[col])]
    return tuple(row[-1] for row in a)


def dot(a, b):
    return sum((u * v for u, v in zip(a, b)), Q(0))


def vertices(coverage, calls, rho, budget):
    n = len(coverage)
    constraints = [(tuple(Q(i == j) for i in range(n)), Q(0)) for j in range(n)]
    constraints += [(coverage, rho), (calls, budget)]
    out = set()
    for active in itertools.combinations(constraints, n - 1):
        x = solve([(Q(1),) * n] + [r for r, b in active], [Q(1)] + [b for r, b in active])
        if x is not None and min(x) >= 0 and dot(x, coverage) >= rho and dot(x, calls) <= budget:
            out.add(x)
    return sorted(out)


def mixture(actions, x):
    out = {}
    for w, action in zip(x, actions):
        for r, p, complete in action:
            out[r] = out.get(r, Q(0)) + w * p
    assert sum(out.values()) == 1
    return {r: p for r, p in out.items() if p}


def tail(pmf, alpha):
    remaining = 1 - alpha
    total = Q(0)
    for reward in sorted(pmf):
        take = min(remaining, pmf[reward])
        total -= take * reward
        remaining -= take
        if remaining == 0:
            break
    assert remaining == 0
    return total / (1 - alpha)


def hinge(pmf, alpha, eta):
    return eta + sum(p * max(-r - eta, Q(0)) for r, p in pmf.items()) / (1 - alpha)


def action(rewards):
    return tuple((Q(r), Q(p), Q(q)) for r, p, q in rewards)


STOP = action([('0', '1', '0')])
SAFE = action([('1/4', '3/4', '1'), ('-1/4', '1/4', '1')])
RISK = action([('1', '3/4', '1'), ('-2', '1/4', '1')])
DEFER = action([('3/8', '7/8', '1'), ('-1/4', '1/8', '1')])
PARTIAL = action([('1', '1/4', '1'), ('-1/4', '1/4', '1'), ('0', '1/2', '0')])
FAMILIES = [('three_actions', (STOP, SAFE, RISK), (Q(1),) * 3),
            ('budgeted', (STOP, SAFE, RISK, DEFER), (Q(1), Q(1), Q(1), Q(2))),
            ('partial_completion', (STOP, SAFE, DEFER, PARTIAL), (Q(1), Q(1), Q(2), Q(3, 2)))]


def main():
    resource.setrlimit(resource.RLIMIT_CPU, (5, 6))
    resource.setrlimit(resource.RLIMIT_AS, (128 << 20, 128 << 20))
    resource.setrlimit(resource.RLIMIT_FSIZE, (2 << 20, 2 << 20))
    signal.alarm(8)
    start_cpu, start_wall = time.process_time(), time.monotonic()
    output = Path(sys.argv[1])
    output.mkdir(exist_ok=False)
    protocol = json.loads(Path(sys.argv[2]).read_text())
    own = Path(__file__).read_bytes()
    assert hashlib.sha256(own).hexdigest() == protocol['source_sha256']
    assert protocol['schema'] == 'coverage-ndu-finite-qualification-v1'
    rows, checks, grid_checks = [], 0, 0
    for name, actions, calls in FAMILIES:
        assert all(sum(p for r, p, q in a) == 1 for a in actions)
        cov = tuple(sum(p * q for r, p, q in a) for a in actions)
        knots = sorted({-r for a in actions for r, p, q in a})
        for rho, budget in itertools.product(map(Q, ['0', '1/2', '1']), map(Q, ['3/4', '1', '2'])):
            points = vertices(cov, calls, rho, budget)
            for alpha, kappa, price in itertools.product(map(Q, ['1/2', '3/4']), map(Q, ['0', '1/4', '1']), map(Q, ['0', '1/100'])):
                record = dict(family=name, rho=str(rho), budget=str(budget), alpha=str(alpha), kappa=str(kappa), price=str(price), vertices=len(points))
                if not points:
                    assert budget < 1
                    record['status'] = 'infeasible'
                    rows.append(record)
                    continue
                direct, by_knot = {}, {eta: [] for eta in knots}
                for x in points:
                    pmf = mixture(actions, x)
                    er = sum(r * p for r, p in pmf.items())
                    risk = tail(pmf, alpha)
                    assert risk == min(hinge(pmf, alpha, eta) for eta in knots)
                    value = er - kappa * risk - price * dot(x, calls)
                    direct[x] = value
                    for eta in knots:
                        by_knot[eta].append(er - kappa * hinge(pmf, alpha, eta) - price * dot(x, calls))
                    checks += 1
                best = max(direct.values())
                assert best == max(max(v) for v in by_knot.values())
                winners = [x for x, v in direct.items() if v == best]
                record.update(status='feasible', optimal=str(best), optimizers=[[str(v) for v in x] for x in winners])
                if alpha == Q(3, 4) and kappa == 1 and price == 0:
                    for nums in itertools.product(range(5), repeat=len(actions) - 1):
                        last = 4 - sum(nums)
                        if last < 0:
                            continue
                        x = tuple(Q(i, 4) for i in nums + (last,))
                        if dot(x, cov) >= rho and dot(x, calls) <= budget:
                            pmf = mixture(actions, x)
                            value = sum(r * p for r, p in pmf.items()) - tail(pmf, alpha)
                            assert value <= best
                            grid_checks += 1
                rows.append(record)

    assert len(rows) == 324
    assert sum(r['status'] == 'infeasible' for r in rows) == 108
    example = [r for r in rows if r['family'] == 'three_actions' and r['rho'] == '1/2' and r['budget'] == '1' and r['alpha'] == '3/4' and r['kappa'] == '1' and r['price'] == '0']
    assert len(example) == 1 and example[0]['optimal'] == '-1/16'
    assert example[0]['optimizers'] == [['1/2', '1/2', '0']]
    pooled = {Q(-1): Q(1, 2), Q(1): Q(1, 2)}
    assert tail(pooled, Q(3, 4)) == 1
    assert (tail({Q(-1): Q(1)}, Q(3, 4)) + tail({Q(1): Q(1)}, Q(3, 4))) / 2 == 0
    # Two actions: STOP=(R=0,K=1), DONE=(R=1,K=2), B=3/2.
    # x is DONE probability. Feasible x <= 1/2, so J(x)=x there.
    constrained_value = Q(1, 2)
    dual_prices = [Q(0), Q(2), Q(4)]
    swapped_values = [max(v / 2, 2 - v / 2) for v in dual_prices]
    assert min(swapped_values) == 1 > constrained_value
    # General dual is max(nu/2, 2-nu/2), minimized exactly at nu=2.
    result = dict(schema='coverage-ndu-exact-result-v1', completed=True, scenarios=len(rows), infeasible=108,
                  point_hinge_checks=checks, rational_grid_checks=grid_checks, rows=rows,
                  pooled_tail_example={'pooled':'1', 'mean_conditional':'0'},
                  minimax_counterexample={'primal':'1/2', 'swapped_dual':'1', 'optimal_dual_price':'2'},
                  model_calls=0, optimizer_calls=0, gradient_steps=0, real_checkpoint_quality_claim=False,
                  source_sha256=hashlib.sha256(own).hexdigest(),
                  protocol_sha256=hashlib.sha256(Path(sys.argv[2]).read_bytes()).hexdigest(),
                  cpu_seconds=time.process_time()-start_cpu, wall_seconds=time.monotonic()-start_wall)
    data=(json.dumps(result, ensure_ascii=False, indent=2)+'\n').encode()
    with (output/'RESULT.json').open('xb') as f:
        f.write(data)
        f.flush()
        os.fsync(f.fileno())
    print(json.dumps({'completed':True, 'bytes':len(data), 'sha256':hashlib.sha256(data).hexdigest(),
                      'scenarios':len(rows), 'point_hinge_checks':checks, 'grid_checks':grid_checks}))


if __name__ == '__main__':
    main()
