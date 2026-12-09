"""Exact finite-horizon proper-distribution control and a resource-constraint example."""
from fractions import Fraction as F
import json


def dot(left, right):
    return sum((x*y for x, y in zip(left, right, strict=True)), F(0))


def mix(a, b, t):
    return tuple(x + t*(y-x) for x, y in zip(a, b, strict=True))


def diff(a, b):
    return tuple(x-y for x, y in zip(a, b, strict=True))


def q(p, target):
    return (5 - 2*dot(p, target) + dot(p, p))/6


def vertex(index):
    return tuple(F(int(j == index)) for j in range(3))


def backward(linear_cost):
    # On "advance" a fair realized prefix z is public. Direct STOP emits class 0.
    laws = ((vertex(0), vertex(1)), (vertex(1), vertex(2)))
    next_action = tuple(min(range(2), key=lambda a: dot(linear_cost, arm[a])) for arm in laws)
    observed = mix(laws[0][next_action[0]], laws[1][next_action[1]], F(1, 2))
    choose_advance = dot(linear_cost, observed) < linear_cost[0]
    return observed if choose_advance else vertex(0), ["advance", *next_action] if choose_advance else ["stop"]


def main():
    target = (F(1,8), F(3,4), F(1,8))
    open_laws = [mix(vertex(0), vertex(1), F(1,2)), mix(vertex(1), vertex(2), F(1,2))]
    initial = mix(*open_laws, F(1,2))
    pure = [mix(vertex(i), vertex(j), F(1,2)) for i in (0,1) for j in (1,2)] + [vertex(0)]
    current = initial
    trace = []
    for step in range(2):
        gradient = tuple(x/3 for x in diff(current, target))
        best, policy = backward(gradient)
        assert dot(best, gradient) == min(dot(x, gradient) for x in pure)
        gap = dot(gradient, diff(current, best))
        distance = dot(diff(best, current), diff(best, current))
        eta = min(F(1), 3*gap/distance) if distance else F(0)
        trace.append(dict(step=step, law=current, q=q(current, target), H=1/q(current, target),
                          gap=gap, oracle_policy=policy, eta=eta))
        current = mix(current, best, eta)
    assert current == target and q(current,target)==F(47,64) and q(initial,target)==F(3,4)
    assert trace[0]["eta"]==F(1,2) and trace[-1]["gap"]==0
    assert min(q(p,target) for p in pure)==F(3,4)
    cap_rows = []
    for j in range(17):
        cap = F(j,16)
        paid = min(cap,F(1,2))
        efficient = mix(initial,vertex(1),paid)
        optimum = F(47,64)+max(F(0),F(1,4)-cap/2)**2/4
        assert q(efficient,target)==optimum
        # If lookup uses expected budget, the supporting oracle must price it.
        cap_rows.append(dict(cap=cap,used=paid,terminal_law=efficient,q=optimum,H=1/optimum))
    honest = F(3,4)
    collusive = F(2,3)
    assert collusive < honest
    print(json.dumps({"kernel":"three-class equality","target":target, "trace":trace,
                      "open_loop_optimum_q":q(initial,target),"pure_feedback_optimum_q":min(q(p,target) for p in pure),
                      "budget_curve":cap_rows,"uniform_binary_independent_q":honest,
                      "unavailable_shared_anti_correlated_q":collusive}, default=str, sort_keys=True, indent=2))


if __name__ == "__main__":
    main()
