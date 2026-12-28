"""Frozen exact equivalence cases, rare visible aggregation, and rejections."""

from fractions import Fraction as F
import time

from research.cell_system_audit_20261223.finite_future_v1.finite_future import (
    BudgetExceeded, COST, Edge, HOLD, MAX_BITS, Memory, Model, RESET, WRITE,
    plan as full_plan,
)
from research.cell_system_audit_20261223.moment_future_v1.moment_future import (
    MomentBelief, TagMoments, from_belief, plan as conditional_plan,
)
from research.cell_system_audit_20261223.moment_future_v1.qualify_moment import fixtures, posterior
from research.cell_system_audit_20261223.unnormalized_moment_v1.unnormalized_moment import plan


def timed(function, *args, **kwargs):
    wall, cpu = time.perf_counter_ns(), time.process_time_ns()
    value = function(*args, **kwargs)
    return value, dict(wall_ns=time.perf_counter_ns() - wall, cpu_ns=time.process_time_ns() - cpu)


def require(condition, message):
    if not condition:
        raise AssertionError(message)


def run(protocol, prior, report):
    cases = list(fixtures())
    original = repr(cases)
    expected_names = protocol["baseline_plan"]["fixtures"]
    require([row[0] for row in cases] == expected_names, "unchanged fixture order")
    bases = [(row, horizon, COST, F(1)) for row in cases for horizon in (0, 1, 2)]
    bases += [(cases[0], 2, F(cost), F(discount)) for cost, discount in
              protocol["baseline_plan"]["extra_cost_discount_pairs_on_first_fixture_at_h2"]]
    require(prior["status"] == "PASS" and len(bases) == len(prior["cases"]) == 22, "22 pinned baselines")
    records, references = report["cases"], report["reference_runs"]

    def reference(row, horizon, cost, discount, old=None):
        name, model, full, actual, payload = row
        moments = from_belief(full, model.payload_scale)
        before = repr((model, full, moments, actual))
        exact, full_time = timed(full_plan, model, full, actual, payload,
                                 future_steps=horizon, cost=cost, discount=discount)
        conditional, moment_time = timed(conditional_plan, model, moments, actual, payload,
                                         future_steps=horizon, cost=cost, discount=discount)
        require(exact.costs == conditional.costs and exact.action == conditional.action,
                "full posterior and conditional moments agree")
        if old is not None:
            require((old["case"], old["future_steps"], old["cost"], old["discount"])
                    == (name, horizon, str(cost), str(discount)), "prior case identity")
            require(exact.costs == tuple(F(value) for value in old["exact_costs"])
                    and exact.action == old["action"], "pinned prior qualification equality")
        require(before == repr((model, full, moments, actual)), "reference input unchanged")
        references.append(dict(case=name, future_steps=horizon, cost=str(cost), discount=str(discount),
                               costs=[str(v) for v in exact.costs], action=exact.action,
                               full_cost=full_time, conditional_cost=moment_time,
                               full_counters=dict(exact.counters), conditional_counters=dict(conditional.counters)))
        return moments, exact

    def compare(row, moments, expected, horizon, cost, discount, mass, group):
        name, model, _, actual, payload = row
        before = repr((model, moments, actual))
        measured, elapsed = timed(plan, model, moments, actual, payload, future_steps=horizon,
                                  cost=cost, discount=discount, root_mass=mass)
        require(before == repr((model, moments, actual)), "unnormalized input unchanged")
        wanted = tuple(mass * value for value in expected.costs) if mass else (F(0),) * 3
        require(measured.costs == wanted, "exact mass-weighted root costs")
        require(measured.action == (expected.action if mass else HOLD), "positive scale preserves choice; zero ties HOLD")
        stats = dict(measured.counters)
        require(stats["conditional_moment_divisions"] == 0, "no conditional branch divisions")
        require(stats["peak_checked_scalar_bits"] <= MAX_BITS and stats["peak_tag_rows"] <= 8
                and stats["peak_live_moment_scalars"] == 7 * stats["peak_live_tag_rows"], "logical counters")
        if not mass:
            require(stats["decision_nodes"] == 1 and stats["latent_edge_visits"] == 0, "zero measure fast path")
        records.append(dict(group=group, case=name, future_steps=horizon, root_mass=str(mass),
                            cost=str(cost), discount=str(discount), costs=[str(v) for v in measured.costs],
                            expected_costs=[str(v) for v in wanted], action=measured.action,
                            expected_action=expected.action if mass else HOLD, counters=stats, execution_cost=elapsed))

    for (row, horizon, cost, discount), old in zip(bases, prior["cases"], strict=True):
        moments, expected = reference(row, horizon, cost, discount, old)
        for mass in protocol["positive_masses"]:
            compare(row, moments, expected, horizon, cost, discount, F(mass), "positive_scaled")
    require(len(records) == 88, "four positive masses over 22 cases")

    rare = protocol["rare_visible_fixture"]
    epsilon = F(rare["epsilon"])
    probabilities = {"1-epsilon": 1 - epsilon, "epsilon/2": epsilon / 2}
    actions = dict(HOLD=HOLD, WRITE=WRITE, RESET=RESET)
    model = Model(tuple(Edge(e["source"], e["target"], actions[e["event"]], e["payload"],
                             e["observation"], probabilities[e["probability"]]) for e in rare["edges"]), rare["payload_scale"])
    full = posterior(tuple((r["tag"], Memory(r["first"], r["latest"], r["valid"]), F(r["probability"]))
                           for r in rare["belief"]))
    actual = Memory(**rare["actual"])
    rare_row = ("rare_visible_merged_events", model, full, actual, rare["current_payload"])
    mass, cost, discount = F(rare["root_mass"]), F(rare["cost"]), F(rare["discount"])
    require(epsilon == F(1, 1 << 80) and mass == F(1, 17), "predeclared rare values")
    for horizon in rare["horizons"]:
        moments, expected = reference(rare_row, horizon, cost, discount)
        compare(rare_row, moments, expected, horizon, cost, discount, mass, "rare_visible")
    report["rare_branch"] = dict(conditional_probability=str(epsilon), root_mass=str(mass),
                                 original_child_mass=str(mass * epsilon), merged_hidden_events=["WRITE", "RESET"])

    row = cases[0]
    moments = from_belief(row[2], row[1].payload_scale)
    for horizon in protocol["zero_mass_plan"]["horizons"]:
        # Zero measure has directly specified costs, without a normalized posterior.
        compare(row, moments, None, horizon, F("1/10"), F(1), F(0), "zero_mass")
    require(len(references) == 25 and len(records) == 94, "fixed reference/value counts")
    report["rejection_details"] = []
    rejected = rejections(row, moments, report["rejection_details"])
    require(rejected == protocol["rejections"], "fixed rejection order and coverage")
    require(repr(cases) == original, "all original fixture inputs unchanged")
    report.update(status="PASS", value_cases=94, root_action_cost_checks=282, positive_scaled_cases=88,
                  positive_scaled_cost_checks=264, rare_cases=3, zero_mass_cases=3, rejection_cases=rejected,
                  rejection_count=len(rejected),
                  full_reference_calls=25, conditional_reference_calls=25, input_mutations=0,
                  maximum_exact_cost_error="0", action_disagreements=0,
                  conditional_moment_divisions=0,
                  equivalent_reference_normalization_sites=sum(r["counters"]["equivalent_reference_normalization_sites"] for r in records),
                  peak_checked_scalar_bits=max(r["counters"]["peak_checked_scalar_bits"] for r in records),
                  peak_live_moment_scalars=max(r["counters"]["peak_live_moment_scalars"] for r in records),
                  resource_scope="Logical normalization sites, retained moment scalars, and checked bits only; not CPU divide instructions, total process RAM, or a hard wall bound")


def rejections(row, moments, details):
    _, model, _, actual, payload = row
    simple = Model((Edge(0, 0, HOLD, 0, 0, F(1)),), 2)
    wide = MomentBelief(2, (TagMoments(0, (F(1), F(1), F(1, 1 << 4095), F(1), F(1), F(0), F(1))),))
    before = repr((row, moments, wide))
    def call(**changes):
        return plan(**dict(dict(model=model, belief=moments, memory=actual, payload=payload), **changes))
    invalid = [
        ("mass_float", lambda: call(root_mass=0.5)),
        ("mass_negative", lambda: call(root_mass=F(-1, 2))),
        ("mass_above_one", lambda: call(root_mass=F(2))),
        ("mass_input_bit_bound", lambda: call(root_mass=F(1, 1 << 4096))),
        ("model_type", lambda: call(model=None)),
        ("belief_type", lambda: call(belief=moments.rows)),
        ("scale_contract", lambda: call(model=Model((Edge(0, 0, HOLD, 0, 0, F(1)),), 1))),
        ("missing_tag_kernel", lambda: call(model=simple)),
        ("horizon", lambda: call(future_steps=3)),
        ("payload", lambda: call(payload=3)),
        ("actual_memory_bound", lambda: call(memory=Memory(3, 0, True))),
        ("discount", lambda: call(discount=F(2))),
        ("cost", lambda: call(cost=F(-1))),
        ("node_budget", lambda: call(future_steps=2, max_nodes=1)),
        ("work_budget", lambda: call(max_work=1)),
        ("computed_bits_budget", lambda: call(model=simple, belief=wide, memory=Memory(), payload=0, root_mass=F(1, 2))),
        ("node_budget_input", lambda: call(max_nodes=0)),
        ("boolean_horizon", lambda: call(future_steps=True)),
    ]
    rejected = []
    for label, operation in invalid:
        try:
            operation()
        except ValueError as error:
            if label in ("node_budget", "work_budget", "computed_bits_budget"):
                require(isinstance(error, BudgetExceeded), "explicit computed-budget exception")
            rejected.append(label)
            details.append(dict(case=label, exception=type(error).__name__, message=str(error), returned_action=False))
        else:
            raise AssertionError("expected rejection: " + label)
    require(before == repr((row, moments, wide)), "rejections preserve input state")
    return rejected
