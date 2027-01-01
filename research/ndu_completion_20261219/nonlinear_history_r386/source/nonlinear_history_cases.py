"""Proposed fixed16 integration recipes; no execution or physical request."""
from dataclasses import replace
from fractions import Fraction as F

from variance_history_types import Action, Band, History, Outcome, Profile as AffineProfile
from r381_general_h_bridge import DECLARED_TARGET, HSpec, SOURCE_TARGET, original_spec
from nonlinear_history_types import NonlinearProblem, NonlinearProfile, NonlinearSetup

Z, O = F(0), F(1)


def point(x):
    return Band(x, x)


def stop(label, value):
    return Action(label, 0, (), point(Z), point(value))


def event(label, child, probability):
    return Outcome(label, child, point(probability), point(O), point(Z), 1)


def problem(name, nodes, profile, setup=None, horizon=1):
    return NonlinearProblem(
        "synthetic-nonlinear-history:" + name, "frozen-synthetic-epoch",
        "declared-common-discrete-clock", "declared-common-cost-model",
        "FULL_OBSERVABLE_HISTORY", horizon, "root", nodes, profile, setup)


def affine_parent(name, beta=F(1, 4)):
    action = Action("CONT", 1, (event("left", "L", F(1, 2)),
                               event("right", "R", F(1, 2))), point(Z))
    nodes = {
        "root": History((), 1, Band(F(-1, 4), F(-1, 8)), None, (action,), "CONT"),
        "L": History((("CONT", "left"),), 0, Band(F(-1, 2), F(-1, 4)), None,
                     (stop("F", F(-1, 2)), stop("A", F(-1, 4))), "F"),
        "R": History((("CONT", "right"),), 0, point(F(-1, 2)), None,
                     (stop("F", F(-1, 2)),), "F"),
    }
    h = HSpec(DECLARED_TARGET, F(2), Z, F(-8), O)
    return problem(name, nodes, NonlinearProfile(beta, O, Band(F(-1, 2), F(-1, 4)), h))


def constant_law(name, negative_b=False):
    probability = Band(F(1, 4), F(3, 4))
    discount = Band(F(1, 2), O) if negative_b else point(O)
    outcomes = tuple(Outcome("o"+str(i), "T"+str(i), probability,
                             discount, point(Z), 1) for i in range(2))
    action = Action("C", 1, outcomes, point(Z))
    nodes = {"root": History((), 1, Band(F(-2), Z), None,
                              (stop("F", -O), action), "F")}
    for i in range(2):
        nodes["T"+str(i)] = History((("C", "o"+str(i)),), 0,
                                   point(-O), point(-O), (), None)
    h = (HSpec(DECLARED_TARGET, F(3, 2), F(-1, 4), F(-8), O) if negative_b else
         original_spec(SOURCE_TARGET, F(-8), O))
    payoff = Band(-O, F(-1, 2)) if negative_b else point(-O)
    return problem(name, nodes, NonlinearProfile(F(1, 4), O, payoff, h))


def negative_setup():
    nodes = {"root": History((), 0, point(Z), None, (stop("F", Z),), "F")}
    h = HSpec(DECLARED_TARGET, F(2), O, F(-4), O)
    setup = NonlinearSetup(point(Z), point(F(2)), point(Z), Band(F(-4), Z))
    return problem("N07", nodes, NonlinearProfile(F(1, 4), O, Band(-O, Z), h),
                   setup=setup, horizon=0)


def large_rhs():
    denominators = ((1 << 202)-1, (1 << 202)+1, (1 << 200)+1)
    outcomes = tuple(event("o"+str(i), "T"+str(i), F(1, 3)) for i in range(3))
    action = Action("C", 1, outcomes, point(Z))
    nodes = {"root": History((), 1, Band(-O, Z), None, (action,), "C")}
    for i, denominator in enumerate(denominators):
        value = F(-1, denominator)
        nodes["T"+str(i)] = History((("C", "o"+str(i)),), 0,
                                   point(value), point(value), (), None)
    h = HSpec(DECLARED_TARGET, F(2), Z, F(-4), O)
    return problem("N08", nodes, NonlinearProfile(Z, O, Band(-O, Z), h))


def normal_cases():
    common = NonlinearSetup(Band(F(2), F(3)), point(Z), point(Z), Band(F(-8), Z))
    extra = NonlinearSetup(point(F(2)), point(F(1, 8)), point(Z), Band(F(-8), Z))
    return (
        dict(id="N01", problem=affine_parent("N01"), exact_gain=F(15, 256),
             selected_root="CONT", h_public_calls=4, isqrt_calls=1),
        dict(id="N02", problem=affine_parent("N02", F(4)), exact_gain=Z,
             selected_root="CONT", h_public_calls=4, isqrt_calls=1),
        dict(id="N03", problem=constant_law("N03"), gain_strictly_above=F(1, 128),
             selected_root="C", h_public_calls=4, isqrt_calls=0),
        dict(id="N04", problem=constant_law("N04", True), gain_strictly_above=F(1, 4),
             selected_root="C", exact_slopes=(F(3, 2), F(7, 4)),
             h_public_calls=4, isqrt_calls=2),
        dict(id="N05", problem=replace(constant_law("N05"), setup=common),
             selected_root="C", common_setup_positive=True,
             h_public_calls=8, isqrt_calls=0),
        dict(id="N06", problem=replace(constant_law("N06"), setup=extra),
             selected_root="C", extra_fee_proves_worse=True,
             h_public_calls=8, isqrt_calls=0),
        dict(id="N07", problem=negative_setup(), exact_gain=Z,
             exact_net_band=Band(F(-2), -O), selected_root="F",
             h_public_calls=4, isqrt_calls=0),
        dict(id="N08", problem=large_rhs(), exact_gain=Z, selected_root="C",
             exact_root_band=Band(F(-1, 1 << 129), Z), exact_mean_denominator_bits=606,
             h_public_calls=4, isqrt_calls=0),
    )


def refusal_cases():
    base = affine_parent("REFUSAL")
    source = constant_law("REFUSAL")
    narrow_nodes = dict(source.histories)
    root = narrow_nodes["root"]
    narrow_nodes["root"] = replace(root, domain=Band(F(-1, 2), Z),
                                  actions=(stop("F", F(-1, 4)), root.actions[1]))
    wrong_history = dict(base.histories)
    wrong_history["L"] = replace(wrong_history["L"], prefix=(("CONT", "unseen"),))
    wrong_original = replace(source.profile.h, a=source.profile.h.a+F(1, 1 << 52))
    setup = negative_setup()
    return (
        dict(id="X01", problem=replace(base, profile=replace(base.profile, beta=F(17, 4))),
             error="global monotone payoff span exceeded", h_public_calls=0),
        dict(id="X02", problem=replace(base, profile=replace(
            base.profile, h=HSpec(DECLARED_TARGET, O, O, F(-8), O))),
             error="H strict global positive slope", h_public_calls=0),
        dict(id="X03", problem=replace(source, histories=narrow_nodes),
             error="whole-action H root domain not certified", h_public_calls=2),
        dict(id="X04", problem=replace(base, profile=replace(base.profile, rhs_grid_bits=True)),
             error="rhs_grid_bits: bounded integer precision", h_public_calls=0),
        dict(id="X05", problem=replace(setup, setup=replace(
            setup.setup, domain=Band(F(-1, 2), Z))),
             error="whole-action H root domain not certified", h_public_calls=2),
        dict(id="X06", problem=replace(base, histories=wrong_history),
             error="full history child identity mismatch", h_public_calls=0),
        dict(id="X07", problem=replace(source, profile=replace(source.profile, h=wrong_original)),
             error="original nonlinear H coefficient mismatch", h_public_calls=0),
        dict(id="X08", problem=replace(base, profile=AffineProfile(
            F(1, 4), O, F(2), Band(F(-1, 2), F(-1, 4)))),
             error="NonlinearProfile required", h_public_calls=0),
    )
