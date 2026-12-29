"""Fixed complete-law fixtures, constructed only by an explicit qualification."""
from fractions import Fraction as F
from vector_atoms import Atom, AtomLaw, build_model


def atom(mass, target, bits, factors=None):
    factors = ((F(1, 8), F(3, 4)) if target == 0 else (F(3, 4), F(1, 8))) if factors is None else factors
    return Atom(F(mass), target, tuple(bits), tuple(F(v) for v in factors))


def fixtures():
    small = F(1, 10**80)
    definitions = [
        ("single_law", (AtomLaw("a", (atom(F(1, 3), 0, (0,)), atom(F(2, 3), 1, (1,)))),),
            (F(1),), 1, {}, 3),
        ("same_support_bayes", (
            AtomLaw("a", tuple(atom(p, y, b) for p, y, b in (
                (F(3, 8), 0, (0, 0)), (F(1, 8), 0, (0, 1)),
                (F(1, 8), 1, (1, 0)), (F(3, 8), 1, (1, 1))))),
            AtomLaw("b", tuple(atom(p, y, b) for p, y, b in (
                (F(1, 8), 1, (0, 0)), (F(3, 8), 0, (0, 1)),
                (F(3, 8), 1, (1, 0)), (F(1, 8), 0, (1, 1)))))),
            (F(1, 3), F(2, 3)), 2, {}, 3),
        ("fixed_00_11_support", (
            AtomLaw("a", (atom(1, 0, (0, 0)),)), AtomLaw("b", (atom(1, 1, (1, 1)),))),
            (F(1, 2), F(1, 2)), 2, {}, 3),
        ("zero_nominal_possible", (
            AtomLaw("a", (atom(1, 0, (0, 0)),)), AtomLaw("b", (atom(1, 1, (1, 1)),))),
            (F(1), F(0)), 2, {"stop_work": {(1,): 4, (1, 1): 4}}, 6),
        ("partial_support_three", (
            AtomLaw("a", (atom(F(1, 2), 0, (0, 0)), atom(F(1, 2), 1, (0, 1)))),
            AtomLaw("b", (atom(F(1, 3), 0, (0, 1)), atom(F(2, 3), 1, (1, 1)))),
            AtomLaw("c", (atom(1, 0, (1, 1)),))),
            (F(1, 2), F(1, 3), F(1, 6)), 2, {}, 3),
        ("different_branch_costs", (
            AtomLaw("a", (atom(F(2, 3), 0, (0,)), atom(F(1, 3), 1, (1,)))),
            AtomLaw("b", (atom(F(1, 4), 1, (0,)), atom(F(3, 4), 0, (1,))))),
            (F(1, 2), F(1, 2)), 1, {"factors": (F(1), F(3, 2))}, 2),
        ("rare_positive_support", (
            AtomLaw("a", (atom(1-small, 0, (0,)), atom(small, 1, (1,)))),
            AtomLaw("b", (atom(1, 0, (1,)),))), (F(1), F(0)), 1, {}, 2),
        ("four_fixed_laws", tuple(AtomLaw("l"+str(i), (
            atom(F(i+1, 5), i % 2, (0,)), atom(F(4-i, 5), 1-i % 2, (1,)))) for i in range(4)),
            (F(1, 10), F(2, 10), F(3, 10), F(4, 10)), 1, {}, 2),
        ("depth_four_chain", (AtomLaw("a", (atom(F(1, 3), 0, (0, 0, 0, 0)),
                                               atom(F(2, 3), 1, (0, 0, 0, 0)))),),
            (F(1),), 4, {}, 5),
        ("terminal_mixture", (AtomLaw("a", (atom(1, 0, (), (F(1), F(1))),)),
                                AtomLaw("b", (atom(1, 1, (), (F(1, 8), F(1, 8))),))),
            (F(1, 2), F(1, 2)), 0, {}, 1),
    ]
    return tuple({"name": name, "laws": laws, "model": build_model(laws, weights, depth, **options),
                  "cap": cap} for name, laws, weights, depth, options, cap in definitions)


def semantic_fixtures():
    definitions = [
        ("worst_is_not_per_law", (AtomLaw("a", (atom(1, 0, (), (F(1, 10), F(1, 5))),)),
                                  AtomLaw("b", (atom(1, 1, (), (F(9, 10), F(4, 5))),))),
            (F(1, 2), F(1, 2)), 0, {}, 1),
        ("no_private_actions", (AtomLaw("a", (atom(1, 0, (), (F(1, 4), F(1))),)),
                                AtomLaw("b", (atom(1, 1, (), (F(1), F(1, 4))),))),
            (F(1, 2), F(1, 2)), 0, {}, 1),
        ("carried_risk_replan", (AtomLaw("a", (atom(1, 0, (0,), (F(1, 4), F(1, 8))),)),),
            (F(1),), 1, {"factors": (F(2), F(2)), "ndu_fee": 0.0}, 2),
        ("root_reset_counterexample", (AtomLaw("a", (atom(1, 0, (0,), (F(1, 4), F(1, 2))),)),),
            (F(1),), 1, {"factors": (F(2), F(2)), "ndu_fee": 0.0}, 2),
    ]
    return tuple({"name": name, "laws": laws, "model": build_model(laws, weights, depth, **options),
                  "cap": cap} for name, laws, weights, depth, options, cap in definitions)
