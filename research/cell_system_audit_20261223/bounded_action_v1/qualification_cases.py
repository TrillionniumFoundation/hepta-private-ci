"""Pinned finite cases and invalid-input coverage; no measured task stream."""
from fractions import Fraction as F
from itertools import product
from research.cell_system_audit_20261223.finite_future_v1.finite_future import (
    BudgetExceeded, COST, Edge, HOLD, Memory, Model, RESET, WRITE, loss, transition,
)
from research.cell_system_audit_20261223.moment_future_v1.moment_future import MomentBelief, TagMoments
from research.cell_system_audit_20261223.moment_future_v1.qualify_moment import fixtures, posterior

def cases(prior_protocol):
    originals = list(fixtures())
    result = [(row, h, COST, F(1), F(1)) for row in originals for h in (0, 1, 2)]
    pairs = prior_protocol["baseline_plan"]["extra_cost_discount_pairs_on_first_fixture_at_h2"]
    result += [(originals[0], 2, F(c), F(d), F(1)) for c, d in pairs]
    rare = prior_protocol["rare_visible_fixture"]
    epsilon = F(rare["epsilon"])
    probabilities = {"1-epsilon": 1-epsilon, "epsilon/2": epsilon/2}
    events = dict(HOLD=HOLD, WRITE=WRITE, RESET=RESET)
    model = Model(tuple(Edge(e["source"], e["target"], events[e["event"]], e["payload"],
                             e["observation"], probabilities[e["probability"]])
                        for e in rare["edges"]), rare["payload_scale"])
    full = posterior(tuple((r["tag"], Memory(r["first"], r["latest"], r["valid"]), F(r["probability"]))
                           for r in rare["belief"]))
    row = ("rare_visible_merged_events", model, full, Memory(**rare["actual"]), rare["current_payload"])
    result += [(row, h, F(rare["cost"]), F(rare["discount"]), F(rare["root_mass"]))
               for h in rare["horizons"]]
    return result

def stage_cap(require):
    memories = [Memory()] + [Memory(a, b, True) for a, b in product((-1, 0, 1), repeat=2)]
    count, worst, tight = 0, F(0), False
    for actual, ideal, action, payload, cost in product(memories, memories, range(3), (-1, 0, 1), (F(0), F(1))):
        after, calls = transition(actual, action, payload)
        measured = loss(after, ideal, 1) + cost * calls / 5
        require(0 <= measured <= F(4, 5) + cost, "literal tight stage bound")
        count += 1
        worst = max(worst, measured)
        tight |= measured == F(4, 5) + cost
    require(tight, "stage bound attained")
    return dict(cases=count, maximum=str(worst), attained=tight)

def reject(plan, kwargs, expected_labels, require):
    simple = Model((Edge(0, 0, HOLD, 0, 0, F(1)),), 2)
    wide = MomentBelief(2, (TagMoments(0, (F(1), F(1), F(1, 1 << 4095), F(1), F(1), F(0), F(1))),))
    changes = [
        ("model_type", dict(model=None)), ("belief_type", dict(belief=kwargs["belief"].rows)),
        ("memory_type", dict(memory=None)),
        ("scale_contract", dict(model=Model((Edge(0, 0, HOLD, 0, 0, F(1)),), 1))),
        ("missing_tag", dict(model=simple)), ("boolean_horizon", dict(future_steps=True)),
        ("horizon_above_bound", dict(future_steps=3)), ("payload_out_of_range", dict(payload=3)),
        ("memory_out_of_range", dict(memory=Memory(3, 0, True))),
        ("mass_float", dict(root_mass=0.5)), ("mass_negative", dict(root_mass=F(-1))),
        ("epsilon_float", dict(epsilon=0.1)), ("epsilon_above_one", dict(epsilon=F(2))),
        ("discount_above_one", dict(discount=F(2))), ("negative_cost", dict(cost=F(-1))),
        ("negative_expansions", dict(max_expansions=-1)), ("boolean_expansions", dict(max_expansions=True)),
        ("zero_nodes", dict(max_nodes=0)), ("work_exhausted", dict(max_work=1)),
        ("computed_bits_exhausted", dict(model=simple, belief=wide, memory=Memory(), payload=0, root_mass=F(1, 2))),
        ("stop_flag_type", dict(stop_when_decided=1)),
    ]
    require([label for label, _ in changes] == expected_labels, "frozen rejection sequence")
    before, records = repr((kwargs, wide)), []
    for label, update in changes:
        try:
            plan(**dict(kwargs, **update))
        except ValueError as error:
            if label.endswith("exhausted"):
                require(isinstance(error, BudgetExceeded), "explicit resource failure")
            records.append(dict(case=label, exception=type(error).__name__, message=str(error), returned_action=False))
        else:
            raise AssertionError("unexpected accepted input: " + label)
    require(before == repr((kwargs, wide)), "rejected inputs remain unchanged")
    return records
