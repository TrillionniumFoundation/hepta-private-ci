"""Prepared analytic NNQP/Dykstra microcases. No model, tensors, targets or training."""
import hashlib
import json
import math
import time
from fractions import Fraction as F

HELPER_SHA256 = "78031cfa17bab1aa9904e489abf26035cf717ec03f84734c2551a6d4ba97ba23"

def nonnegative_two_block(g11, g12, g22, r1, r2, old1, old2):
    """Finite SPD NNQP candidates. None is numerical degeneracy, not infeasibility."""
    if not all(math.isfinite(v) for v in (g11, g12, g22, r1, r2, old1, old2)):
        return None
    if min(g11, g22) <= 0 or min(old1, old2) < 0:
        return None
    d1, d2 = math.sqrt(g11), math.sqrt(g22)
    rho = g12 / (d1*d2)
    determinant = (1-rho)*(1+rho)
    if not math.isfinite(determinant) or determinant <= 2**-40:
        return None
    candidates = [(old1, old2, "unchanged"), (0.0, 0.0, "origin"),
                  (max(0.0, r1/g11), 0.0, "first_edge"),
                  (0.0, max(0.0, r2/g22), "second_edge")]
    q1, q2 = r1/d1, r2/d2
    a1 = (q1-rho*q2)/(determinant*d1)
    a2 = (q2-rho*q1)/(determinant*d2)
    if min(a1, a2) >= 0 and math.isfinite(a1) and math.isfinite(a2):
        candidates.append((a1, a2, "interior"))
    scored = []
    for order, (a1, a2, label) in enumerate(candidates):
        terms = (0.5*g11*a1*a1, g12*a1*a2, 0.5*g22*a2*a2, -r1*a1, -r2*a2)
        if not all(math.isfinite(v) for v in terms):
            continue
        try:
            score = math.fsum(terms)
        except (OverflowError, ValueError):
            continue
        if math.isfinite(score):
            scored.append((score, order, a1, a2, label))
    if not scored:
        return None
    _score, _order, a1, a2, label = min(scored)
    return a1, a2, label, len(scored)


def need(ok, label):
    if not ok:
        raise ValueError(label)


def run():
    started, cpu = time.monotonic(), time.process_time()
    rows = []
    cases = [
        ("orthogonal_interior", (2, 0, 2, 2, 4), (F(1), F(2))),
        ("opposite_near_parallel", (1, -1, F(17,16), F(1,16), F(1,16)),
         (F(33,16), F(2))),
        ("first_edge", (1, F(-1,2), 1, 1, -2), (F(1), F(0))),
        ("second_edge", (1, F(-1,2), 1, -2, 1), (F(0), F(1))),
        ("origin", (1, F(-1,2), 1, -1, -2), (F(0), F(0))),
    ]
    for name, values, expected in cases:
        need(time.monotonic()-started < 8 and time.process_time()-cpu < 4, "microcase budget")
        g11, g12, g22, r1, r2 = map(F, values)
        a1, a2 = expected
        k1, k2 = g11*a1+g12*a2-r1, g12*a1+g22*a2-r2
        need(g11*g22-g12*g12 > 0 and min(a1,a2,k1,k2) >= 0, name+" exact KKT")
        need(a1*k1 == a2*k2 == 0, name+" exact complementary slackness")
        result = nonnegative_two_block(*map(float, values), 0.0, 0.0)
        need(result is not None and all(abs(result[i]-float(expected[i])) <= 2**-30
                                       for i in (0,1)), name+" numerical candidate")
        rows.append({"case":name,"expected":[str(a1),str(a2)],"branch":result[2]})
    # Removing old multipliers is essential: the same absolute block optimum must return.
    g11, g12, g22, b1, b2 = F(1), F(-1), F(17,16), F(1,16), F(1,16)
    old1, old2 = F(1), F(2)
    oldx = (old1-old2, old2/4)
    deficits = (b1-oldx[0], b2+oldx[0]-oldx[1]/4)
    rhs = (deficits[0]+g11*old1+g12*old2, deficits[1]+g12*old1+g22*old2)
    need(rhs == (b1,b2), "old block removed exactly")
    solved = nonnegative_two_block(float(g11),float(g12),float(g22),
                                   float(rhs[0]),float(rhs[1]),float(old1),float(old2))
    need(solved is not None and abs(solved[0]-33/16) <= 2**-30
         and abs(solved[1]-2) <= 2**-30, "persistent absolute multipliers")
    x = (F(33,16)-2, F(2)/4)
    need(x[0] == b1 and -x[0]+x[1]/4 == b2, "both opposite margins")
    rows.append({"case":"old_multiplier_removal","x":[str(v) for v in x]})
    # An active single constraint must be revisited even with a negative deficit.
    old_lam, old_x, a, b = F(2), F(2), F(1), F(1)
    gradient = b-a*old_x
    priority = abs(gradient) if old_lam > 0 else max(F(0), gradient)
    new_lam = max(F(0), old_lam+gradient/(a*a))
    new_x = old_x+(new_lam-old_lam)*a
    need(priority == 1 and gradient == -1 and (new_lam,new_x) == (F(1),F(1)),
         "active nonpair multiplier decreases despite satisfied primal constraint")
    rows.append({"case":"active_nonpair_negative_gradient","old_lambda":"2",
                 "new_lambda":"1","x":"1","priority":"1"})
    # Box example has empty intersection; it checks the invariant, never feasibility.
    lam, v, x = F(3,4), F(1,4), F(1,2)
    need(x == lam-v, "first box residual")
    new_lam = lam+(F(3,4)-x)
    y = x+v+new_lam-lam
    new_x = min(F(1,2),max(F(-1),y))
    new_v = y-new_x
    need((new_lam,new_x,new_v) == (F(1),F(1,2),F(1,2))
         and new_x == new_lam-new_v, "persistent box residual after repeated update")
    rows.append({"case":"box_residual_memory","feasibility_claimed":False})
    # A singular compatible face and a singular contradiction both return numerical unknown.
    for rhs in ((1,-1),(1,1)):
        need(nonnegative_two_block(1.0,-1.0,1.0,*map(float,rhs),0.0,0.0) is None,
             "singular block does not imply unique minimum or infeasibility")
    near = -(1-2**-45)
    need(nonnegative_two_block(1.0,near,1.0,1.0,1.0,0.0,0.0) is None,
         "fixed numerical degeneracy gate")
    need(nonnegative_two_block(float("nan"),0.0,1.0,1.0,1.0,0.0,0.0) is None,
         "nonfinite numerical input")
    need(nonnegative_two_block(1.0,0.0,1.0,1.0,1.0,-1.0,0.0) is None,
         "nonnegative multiplier domain")
    rows.append({"case":"singular_and_invalid_domain","unknown_not_infeasible":True})
    need(time.monotonic()-started < 8 and time.process_time()-cpu < 4, "shared microcase budget")
    print(json.dumps({"schema":"hepta.hildreth-block.analytic-microcases.v1",
        "helper_sha256":HELPER_SHA256,"passed":True,"records":rows,
        "model_forwards":0,"scientific_training":False,"candidate_global_feasibility_claimed":False,
        "elapsed_wall_seconds":time.monotonic()-started,"elapsed_CPU_seconds":time.process_time()-cpu},
        sort_keys=True,separators=(",",":")))


if __name__ == "__main__":
    run()
