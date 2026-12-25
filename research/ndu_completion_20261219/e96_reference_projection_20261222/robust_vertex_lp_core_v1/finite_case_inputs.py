"""Nine predeclared rational geometries; no case or solver executes on import."""
from fractions import Fraction as F
from vertex_lp_fields import D, N, HARD, ORDER
from vertex_lp_work import ZERO, need

NAMES = ("one_axis", "infinity_not_l1", "hard_wall", "zero_root_row",
         "opposite_roots", "strict_open_supremum", "do_not_add_mean_zero",
         "last_hard_row_matters", "nondyadic_optimum")


def vector(*items):
    need(len(items) <= D, "finite_fixture_width")
    return tuple(F(v) for v in items) + (ZERO,)*(D-len(items))


def case(name):
    need(name in NAMES, "predeclared_finite_case")
    zero, e1, e2 = vector(), vector(1), vector(0,1)
    hard, roots, g = [zero]*HARD, [e1]*N, e1
    expected = {"uniform_root":F(1), "strict_root_feasibility":F(1),
                "primary_strict":True, "positive_margin":True}
    if name == "infinity_not_l1":
        g = vector(1,1)
        roots = [g]*N
        expected.update(uniform_root=F(2),strict_root_feasibility=F(2),
                        point_l1_is_not_constrained=True)
    elif name in ("hard_wall","last_hard_row_matters"):
        hard[0 if name == "hard_wall" else HARD-1] = e1
        expected.update(uniform_root=ZERO,strict_root_feasibility=ZERO,
                        primary_strict=False,positive_margin=False)
    elif name == "zero_root_row":
        roots[0] = zero
        expected.update(strict_root_feasibility=ZERO,primary_strict=False,
                        positive_margin=False)
    elif name == "opposite_roots":
        roots, g = [e1]*(N//2)+[vector(-1)]*(N//2), zero
        expected.update(uniform_root=ZERO,strict_root_feasibility=ZERO,
                        primary_strict=False,positive_margin=False)
    elif name == "strict_open_supremum":
        hard = [vector(1,1,-1)]*HARD
        roots = [e1]*(N//2)+[e2]*(N//2)
        g = vector(F(3,4),F(1,4))
        expected.update(uniform_root=F(3,4),strict_root_feasibility=F(1,2),
                        primary_strict=False,strict_root_uniform_maximum_attained=False)
    elif name == "do_not_add_mean_zero":
        hard[:N] = [vector(F(1,512),-1)]*(N//2)+[vector(F(-1,512),-1)]*(N//2)
        roots, g = [e2]*N, e2
        expected["forbidden_added_mean_equality_would_destroy_the_witness"] = True
    elif name == "nondyadic_optimum":
        hard[0] = vector(3,-1)
        expected.update(uniform_root=F(1,3),strict_root_feasibility=F(1,3))
    return {"seed":7103,"identifiers":tuple(range(N)),"coordinate_order":ORDER,
            "g":g,"H":tuple(hard),"R":tuple(roots)}, expected
