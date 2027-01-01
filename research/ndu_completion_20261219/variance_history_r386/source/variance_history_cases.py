"""Fixed synthetic menu. No true-data, model, or provider admission."""
from dataclasses import replace
from fractions import Fraction as F
from variance_history_types import Action, Band, History, Outcome, Problem, Profile, Setup

Z, O = F(0), F(1)


def point(value):
    return Band(value, value)


def stopped(label, value):
    return Action(label, 0, (), point(Z), point(value))


def event(label, child, p, discount=None, cost=None):
    return Outcome(label, child, p, point(O) if discount is None else discount,
                   point(Z) if cost is None else cost, 1)


def problem(name, histories, profile, setup=None):
    return Problem("synthetic-variance-H2:" + name, "frozen-synthetic-epoch",
                   "declared-discrete-clock", "declared-common-tariff",
                   "FULL_OBSERVABLE_HISTORY", 1, "root", histories, profile, setup)


def parent_example(name="P01"):
    action = Action("CONT", 1, (
        event("left", "L", point(F(1, 2))),
        event("right", "R", point(F(1, 2)))), point(Z))
    nodes = {
        "root": History((), 1, Band(F(-1, 4), F(-1, 8)), None, (action,), "CONT"),
        "L": History((("CONT", "left"),), 0, Band(F(-1, 2), F(-1, 4)), None,
                     (stopped("F", F(-1, 2)), stopped("A", F(-1, 4))), "F"),
        "R": History((("CONT", "right"),), 0, point(F(-1, 2)), None,
                     (stopped("F", F(-1, 2)),), "F"),
    }
    return problem(name, nodes, Profile(F(1, 4), O, F(2),
                                       Band(F(-1, 2), F(-1, 4))))


def negative_discount():
    action = Action("C", 1, (event("o", "T", point(O),
                                 Band(F(1, 2), O)),), point(Z))
    nodes = {
        "root": History((), 1, Band(F(-1, 2), F(-1, 4)), None,
                        (stopped("F", F(-1, 2)), action), "F"),
        "T": History((("C", "o"),), 0, point(-O), point(-O), (), None),
    }
    return problem("P04", nodes, Profile(F(1, 4), O, F(2), Band(-O, F(-1, 2))))


def probability_case(name, unequal):
    low, high = (F(-3, 4), Z) if unequal else (F(-1, 2), F(-1, 2))
    baseline = F(-3, 10) if unequal else F(-3, 8)
    domain = Band(F(-1, 2), Z) if unequal else Band(F(-3, 8), F(-1, 4))
    action = Action("C", 1, (
        event("low", "L", Band(F(1, 4), F(3, 4)),
              cost=point(F(1, 4) if unequal else Z)),
        event("high", "R", Band(F(1, 4), F(3, 4)))), point(Z))
    nodes = {
        "root": History((), 1, domain, None, (stopped("F", baseline), action), "F"),
        "L": History((("C", "low"),), 0, point(low), point(low), (), None),
        "R": History((("C", "high"),), 0, point(high), point(high), (), None),
    }
    return problem(name, nodes, Profile(F(1, 4), O, F(2), Band(-O, Z)))


def uncertain_parent():
    base = parent_example("P05")
    old = base.histories["root"].actions[0]
    action = replace(old, outcomes=tuple(
        replace(o, probability=Band(F(1, 4), F(3, 4)),
                discount=Band(F(1, 2), O)) for o in old.outcomes))
    nodes = dict(base.histories)
    nodes["root"] = replace(nodes["root"], actions=(action,),
                            domain=Band(F(-1, 4), F(-1, 16)))
    return replace(base, histories=nodes,
                   profile=replace(base.profile, payoff=Band(F(-1, 2), F(-1, 8))))


def idle_example():
    action = Action("WAIT", 1, (event("o", "T", point(O)),), point(Z))
    nodes = {
        "root": History((), 1, Band(-O, F(-1, 2)), None,
                        (stopped("F", -O), action), "F"),
        "T": History((("WAIT", "o"),), 0, point(-O), point(-O), (), None),
    }
    return problem("P10", nodes, Profile(F(1, 4), O, F(2), point(-O)))


def normal_cases():
    base = parent_example()
    return (
        ("P01", base, F(15, 256), "CONT"),
        ("P02", replace(parent_example("P02"), profile=replace(base.profile, beta=F(4))),
         Z, "CONT"),
        ("P03", replace(parent_example("P03"), profile=replace(base.profile, beta=Z)),
         F(1, 16), "CONT"),
        ("P04", negative_discount(), Z, "F"),
        ("P05", uncertain_parent(), F(29, 2048), "CONT"),
        ("P06", probability_case("P06", True), Z, "F"),
        ("P07", replace(parent_example("P07"),
                        setup=Setup(Band(F(2), F(3)), point(Z))),
         F(15, 256), "CONT"),
        ("P08", replace(parent_example("P08"),
                        setup=Setup(point(F(2)), point(F(1, 16)))),
         F(15, 256), "CONT"),
        ("P09", replace(parent_example("P09"), profile=replace(base.profile, delta=F(4))),
         F(15, 256), "CONT"),
        ("P10", idle_example(), F(1, 2), "WAIT"),
    )


def change_root(example, action=None, domain=None):
    nodes = dict(example.histories)
    old = nodes["root"]
    nodes["root"] = replace(old, actions=old.actions if action is None else (action,),
                            domain=old.domain if domain is None else domain)
    return replace(example, histories=nodes)


def refusal_cases():
    base = parent_example("R")
    profile = base.profile
    root_action = base.histories["root"].actions[0]
    bad_mass = replace(root_action, outcomes=tuple(
        replace(o, probability=point(F(3, 4))) for o in root_action.outcomes))
    bad_payoff = replace(root_action, outcomes=(
        replace(root_action.outcomes[0], cost=point(F(1, 4))),
        root_action.outcomes[1]))
    bad_history = dict(base.histories)
    bad_history["L"] = replace(bad_history["L"], prefix=(("CONT", "hidden"),))
    bad_baseline = dict(base.histories)
    bad_baseline["L"] = replace(bad_baseline["L"], baseline="MISSING")
    return (
        ("R01", replace(base, profile=replace(profile, beta=F(17, 4))),
         "global monotone payoff span exceeded"),
        ("R02", replace(base, profile=replace(profile, delta=Z)),
         "delta must be positive"),
        ("R03", replace(base, profile=replace(profile, slope=Z)),
         "affine H slope must be positive"),
        ("R04", replace(base, profile=replace(profile, beta=-O)),
         "beta must be nonnegative"),
        ("R05", change_root(base, action=bad_mass),
         "probability box has no unit-mass law"),
        ("R06", change_root(base, action=bad_payoff),
         "declared continuation payoff outside global box"),
        ("R07", change_root(base, domain=Band(F(-1, 4), F(-1, 5))),
         "action image outside declared domain"),
        ("R08", replace(base, histories=bad_history),
         "full history child identity mismatch"),
        ("R09", replace(base, histories=bad_baseline),
         "baseline action missing"),
        ("R10", replace(base, profile=replace(profile, sqrt_bits=True)),
         "integer square-root precision in 0..128"),
    )
