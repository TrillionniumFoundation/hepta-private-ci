"""Exact, optimizer-independent bound for a ball-constrained hinge QP.

f(x) = ridge*||x||^2/2 + sum_i weight_i*[b_i-a_i.x]_+^2/2.
For y >= 0, tau >= 0, k = ridge+tau:
D(y,tau) = b.y - sum_i y_i^2/(2*weight_i)
           - ||A.T y||^2/(2*k) - tau*radius_squared/2.

The gap is a sum of nonnegative Fenchel, stationarity and ball terms. This
checks that identity by rational arithmetic, rather than assuming convergence
of any optimizer. These are small constructed problems, not fitted models.
"""
from fractions import Fraction as F
from itertools import product
import hashlib
import json
import os
from pathlib import Path
import resource
import signal
import sys
import time


def dot(a, b):
    return sum((x*y for x, y in zip(a, b)), F(0))


def norm2(x):
    return dot(x, x)


def check(a, b, weight, ridge, radius_squared, x, y, tau):
    assert len(a) == len(b) == len(weight) == len(y)
    assert all(len(row) == len(x) for row in a)
    assert ridge > 0 and all(w > 0 for w in weight)
    assert tau >= 0 and all(v >= 0 for v in y)
    assert norm2(x) <= radius_squared
    residual = [bi-dot(row, x) for row, bi in zip(a, b)]
    hinge = [max(z, F(0)) for z in residual]
    primal = ridge*norm2(x)/2 + sum((w*h*h/2 for w,h in zip(weight,hinge)), F(0))
    aty = [sum((row[j]*yi for row,yi in zip(a,y)), F(0)) for j in range(len(x))]
    dual = dot(b,y)-sum((yi*yi/(2*w) for yi,w in zip(y,weight)), F(0))
    dual -= norm2(aty)/(2*(ridge+tau)) + tau*radius_squared/2
    fenchel = [w*h*h/2-yi*z+yi*yi/(2*w)
               for w,h,yi,z in zip(weight,hinge,y,residual)]
    stationarity = (ridge+tau)/2 * norm2([xi-si/(ridge+tau) for xi,si in zip(x,aty)])
    complementarity = tau*(radius_squared-norm2(x))/2
    assert all(t >= 0 for t in fenchel)
    assert stationarity >= 0 and complementarity >= 0
    assert primal-dual == sum(fenchel,F(0))+stationarity+complementarity
    assert primal >= dual
    return dict(primal=str(primal),dual=str(dual),gap=str(primal-dual),
                fenchel_sum=str(sum(fenchel,F(0))),stationarity=str(stationarity),
                ball_complementarity=str(complementarity))


def main():
    cpu, wall = time.process_time(), time.perf_counter()
    resource.setrlimit(resource.RLIMIT_CPU,(8,9))
    resource.setrlimit(resource.RLIMIT_AS,(256*1024*1024,)*2)
    resource.setrlimit(resource.RLIMIT_FSIZE,(1024*1024,)*2)
    signal.alarm(15)
    affinity = sorted(os.sched_getaffinity(0)) if hasattr(os,'sched_getaffinity') else None
    if affinity is not None:
        os.sched_setaffinity(0,{affinity[0]})
    a = [(F(1),F(0)),(F(0),F(1)),(F(1),F(-1))]
    b, weights, ridge, r2 = (F(1,2),F(-1,4),F(1)),(F(1,4),F(1,2),F(1,4)),F(1,8),F(1)
    checked, feasible_x = 0, 0
    for x in product((F(-1),F(-1,2),F(0),F(1,2),F(1)),repeat=2):
        if norm2(x)>r2:
            continue
        feasible_x += 1
        for y in product((F(0),F(1,4),F(1,2),F(1)),repeat=3):
            for tau in (F(0),F(1,4),F(1),F(4)):
                check(a,b,weights,ridge,r2,x,y,tau)
                checked += 1
    interior = check([(F(1),)],[F(1)],[F(1)],F(1),F(1),[F(1,2)],[F(1,2)],F(0))
    boundary = check([(F(1),)],[F(1)],[F(1)],F(1),F(1,16),[F(1,4)],[F(3,4)],F(2))
    opposed = check([(F(1),),(F(-1),)],[F(1),F(1)],[F(1,2),F(1,2)],F(1,4),F(1),[F(0)],[F(1,2),F(1,2)],F(0))
    assert all(row['gap']=='0' for row in (interior,boundary,opposed))
    output = dict(schema='hepta-hinge-ball-dual-exact-v1',
        source_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        exhaustive_primal_dual_pairs=checked,feasible_primal_grid_points=feasible_x,
        exact_tight_examples=dict(interior=interior,ball_boundary=boundary,opposed_rows=opposed),
        new_checkpoints=0,new_worlds=0,optimizer_calls=0,
        limits=dict(cpu_seconds=[8,9],address_space_bytes=256*1024*1024,
                    file_bytes=1024*1024,wall_alarm_seconds=15,cpu_affinity_count=1 if affinity else None),
        cpu_seconds=time.process_time()-cpu,wall_seconds=time.perf_counter()-wall,
        max_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
        python=sys.version,result='PASS',
        scope='exact finite mathematical qualification, not a model quality result')
    print(json.dumps(output,indent=2))


if __name__ == '__main__':
    main()
