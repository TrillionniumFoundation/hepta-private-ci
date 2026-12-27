"""Frozen qualification of fixed-HOLD costs and the bounded interval adapter.

Only declared tiny references are evaluated. No native/owner, D/E, training or
general partially observed planning is performed. Run without Python -O.
"""
import argparse
from collections import defaultdict
import dataclasses
from datetime import datetime, timezone
from fractions import Fraction as F
import gzip
import hashlib
import importlib
from itertools import product
import json
from pathlib import Path
import platform
import sys
import time
import traceback

HERE = Path(__file__).resolve().parent
AUDIT = HERE.parent
PACKAGE = "research.cell_system_audit_20261223."
DISCOUNTS = (F(0), F(1, 2), F(9, 10), F(99, 100))
COST = F(41943, 4194304)
COSTS = (F(0), COST, F(1))
MASSES = (F(1), F(1, 17), F(1, 1 << 60))
NEAR = (F(1, 1 << 20), F((1 << 20)-1, 1 << 20))
EXPANSIONS = (0, 1, 4, 13)
EPSILONS = (F(1, 100), F(1))
WORKS = (128, 256, 512, 2048, 1000000)
SOURCES = ("hold_policy.py", "hold_discounted.py", "qualification_cases.py",
           "qualify.py", "PROTOCOL.json", "THEORY_ZH.md", "REFERENCE_PINS.json")
CONTEXT = ("model", "belief", "memory", "payload", "future_steps",
           "discount", "cost", "root_mass")
HOLD_CONTEXT = ("model", "belief", "memory", "payload", "discount", "cost", "root_mass")


def require(ok, message):
    if not ok:
        raise AssertionError(message)


def encode(value):
    if type(value) is F:
        return str(value)
    if dataclasses.is_dataclass(value):
        return encode(dataclasses.asdict(value))
    if isinstance(value, dict):
        return {str(key): encode(item) for key, item in value.items()}
    if isinstance(value, (tuple, list)):
        return [encode(item) for item in value]
    return value


def hashes(root, names):
    result = {}
    for name in names:
        data = (root/name).read_bytes()
        result[name] = dict(bytes=len(data), sha256=hashlib.sha256(data).hexdigest())
    return result


def write_json(path, value):
    path.write_text(json.dumps(encode(value), sort_keys=True, indent=2) + "\n",
                    encoding="utf-8")


def import_checked(name, expected):
    module = importlib.import_module(PACKAGE + name)
    require(Path(module.__file__).resolve() == expected.resolve(), "bound imported source path")
    return module


def inspect_decision(result, truth, params):
    mass, gamma, epsilon = (params[key] for key in ("root_mass", "discount", "epsilon"))
    require(result.positive_mass == bool(mass), "formal measure status")
    if not mass:
        require(result.status == "formal_zero" and result.action == result.candidate == 0
                and result.lower == result.upper == (F(0),)*3
                and result.candidate_gap_upper == 0
                and result.normalized_regret_upper is None
                and result.repeated_regret_upper is None, "zero measure issues no real action")
        return
    for lower, actual, upper in zip(result.lower, truth["costs"], result.upper, strict=True):
        require(lower <= mass*actual <= upper, "independent infinite optimum containment")
    candidate = min(range(3), key=result.upper.__getitem__)
    gap = result.upper[candidate] - min(result.lower)
    exact = all(result.upper[candidate] < result.lower[b] if b < candidate
                else result.upper[candidate] <= result.lower[b]
                for b in range(3) if b != candidate)
    require(result.candidate == candidate and result.candidate_gap_upper == gap, "new candidate/gap")
    regret = truth["costs"][candidate] - min(truth["costs"])
    require(0 <= regret <= result.normalized_regret_upper, "actual diagnostic candidate regret")
    if exact:
        require(result.status == "exact_action" and result.action == candidate == truth["action"]
                and result.normalized_regret_upper == 0, "strict tie optimum identity")
    elif epsilon and gap <= epsilon*mass:
        require(result.status == "epsilon_action" and result.action == candidate
                and result.normalized_regret_upper <= epsilon, "epsilon certificate")
    else:
        require(result.status == "unresolved" and result.action is None, "no uncertified action")
    if not exact:
        require(result.normalized_regret_upper == gap/mass, "normalized raw-mass gap")
    require(result.repeated_regret_upper == result.normalized_regret_upper/(1-gamma),
            "conditional recurring diagnostic")


def inspect_hold(result, truth, params, counts):
    mass = params["root_mass"]
    tags = tuple(sorted({edge.source for edge in params["model"].edges}))
    require(result.semantic_context == tuple(params[key] for key in HOLD_CONTEXT),
            "complete fixed-policy context")
    expected = {tag: tuple(mass*x for x in truth["occupancy"].get(tag, (F(0),)*7))
                for tag in tags}
    actual = {row.tag: row.values for row in result.occupancy}
    require(tuple(row.tag for row in result.occupancy) == tags, "all declared tags retained")
    require(actual == expected, "every independent full-state discounted moment")
    require(result.costs == tuple(mass*x for x in truth["costs"]), "three exact fixed-policy costs")
    require(result.positive_mass == bool(mass), "fixed-policy formal measure")
    stats = dict(result.counters)
    require(stats["work_units"] <= params["max_work"]
            and stats["peak_checked_scalar_bits"] <= 4096, "fixed-policy logical/bit bounds")
    require(stats["declared_tags"] == len(tags) and stats["output_moment_scalars"] == 7*len(tags),
            "descriptive dimension counters")
    require((stats["linear_systems"], stats["right_hand_sides"]) == ((3, 6) if mass else (0, 0)),
            "three systems and six RHS, or formal zero")
    require(stats["coefficient_matrix_cells"] == (6*len(tags)**2 if mass else 0),
            "descriptive coefficient matrix cells")
    require(sum((row.values[0] for row in result.occupancy), F(0)) == mass/(1-params["discount"]),
            "discounted total mass")
    counts["hold_cost_equalities"] += 3
    counts["hold_moment_equalities"] += 7*len(tags)
    if any(row.values[2] < 0 or row.values[5] < 0 for row in result.occupancy):
        counts["negative_mean_outputs"] += 1


def inspect_generic(result, truth, params):
    require(result.semantic_context == tuple(params[key] for key in CONTEXT), "generic context")
    stats, finite = dict(result.counters), dict(result.finite.counters)
    require(stats["total_work_units"] == stats["adapter_work_units"] + stats["finite_work_units"]
            and stats["finite_work_units"] == finite["work_units"], "retained generic work ledger")
    require(stats["total_work_units"] <= params["max_work"]
            and stats["post_reserved_units"] == 40 and stats["post_used_units"] <= 20,
            "generic logical completion budget")
    require(finite["allocated_nodes"] <= params["max_nodes"]
            and len(result.finite.expanded_order) == finite["expansions"] <= params["max_expansions"],
            "finite storage/expansion bounds")
    factor = params["root_mass"]*params["discount"]**(params["future_steps"]+1)/(1-params["discount"])
    require(result.tail_lower == factor*2*params["cost"]/5
            and result.tail_upper == factor*(F(4, 5)+params["cost"]), "original geometric tails")
    inspect_decision(result, truth, params)


def inspect_adapter(result, truth, params, counts):
    require(result.semantic_context == tuple(params[key] for key in CONTEXT), "adapter context")
    stats, hs, gs = dict(result.counters), dict(result.hold.counters), dict(result.generic.counters)
    require(stats["post_reserved_units"] == 64, "frozen HOLD completion reservation")
    require(stats["hold_work_units"] == hs["work_units"]
            and stats["generic_work_units"] == gs["total_work_units"]
            and stats["generic_budget"] == params["max_work"]-64-hs["work_units"],
            "same budget after actual HOLD work")
    require(stats["total_work_units"] == hs["work_units"]+gs["total_work_units"]+stats["post_work_units"]
            and stats["total_work_units"] <= params["max_work"], "one combined logical ledger")
    hp = {key: params[key] for key in HOLD_CONTEXT}
    hp["max_work"] = params["max_work"]-64
    inspect_hold(result.hold, truth["hold"], hp, counts)
    gp = dict(params, epsilon=F(0), max_work=stats["generic_budget"])
    inspect_generic(result.generic, truth, gp)
    require(result.lower == result.generic.lower
            and result.upper == tuple(min(a, b) for a, b in zip(
                result.generic.upper, result.hold.costs, strict=True)), "same-subcall upper minimum")
    inspect_decision(result, truth, params)
    expected_post = 0 if not params["root_mass"] else (18 if result.status == "exact_action" else 21)
    require(stats["post_work_units"] == expected_post
            and stats["peak_checked_scalar_bits"] <= 4096, "observed post-work and bit checkpoints")
    counts["post_work_" + str(expected_post)] += 1
    counts["adapter_status_" + result.status] += 1


def qualify(modules, record, counts, progress, protocol):
    hp, adapter, small, old, generic, finite, moment = modules
    require(finite.COST == COST, "pinned exact default cost")
    mechanisms, old_fixtures = small.cases(), old.fixtures()
    require(len(mechanisms) == 6 and len(old_fixtures) == 4, "frozen reference families")
    constants = dict(discounts=DISCOUNTS, costs=COSTS, masses=MASSES, near_discounts=NEAR,
                     expansions=EXPANSIONS, epsilons=EPSILONS, total_work_budgets=WORKS)
    require(encode(constants) == protocol["constants"], "frozen execution grid constants")
    require([case["name"] for case in mechanisms] == protocol["hold_cases"]
            and [fixture[0] for fixture in old_fixtures] == protocol["optimum_fixtures"],
            "frozen named reference cases")
    references, truths, full = {}, {}, {}

    def active(kind, **fields):
        progress["active"] = dict(kind=kind, **fields)
        progress.pop("last_returned", None)

    def hold_reference(case, gamma, cost, group, index):
        active("hold_oracle", group=group, fixture=index, discount=gamma, cost=cost)
        started = time.perf_counter_ns()
        truth = small.fixed_hold_reference(case, gamma, cost)
        require(1 <= truth["full_states"] <= 48, "literal reference state cap")
        record(dict(kind="hold_oracle", group=group, fixture=index, discount=gamma,
                    cost=cost, result=truth, reference_wall_ns=time.perf_counter_ns()-started))
        counts["hold_oracle_cases"] += 1
        counts["max_full_reference_states"] = max(counts["max_full_reference_states"], truth["full_states"])
        return truth

    def hold_call(case, gamma, cost, mass, truth, group, index):
        params = {key: case[key] for key in ("model", "belief", "memory", "payload")}
        params.update(discount=gamma, cost=cost, root_mass=mass, max_work=1000000)
        active("hold_evaluation", group=group, fixture=index, params=params)
        started = time.perf_counter_ns()
        result = hp.evaluate(**params)
        progress["last_returned"] = result
        elapsed = time.perf_counter_ns()-started
        inspect_hold(result, truth, params, counts)
        rows = {row.tag: row.values for row in result.occupancy}
        if case["name"] == "initially_absent_reachable_tags":
            require(rows[7] == (F(0),)*7, "unreachable declared class stays zero")
            if gamma and mass:
                require(rows[1][0] > 0 and rows[2][0] > 0, "initially absent reachable tags retained")
        if case["name"] == "unreachable_declared_classes":
            require(rows[1] == rows[3] == (F(0),)*7, "two unreachable classes stay zero")
        if case["name"] == "eight_signed_cycle_tags":
            require(len(rows) == 8, "all eight declared tags")
        record(dict(kind="hold_evaluation", group=group, fixture=index,
                    params=params, result=result, plan_wall_ns=elapsed))
        counts["hold_calls"] += 1
        counts["hold_" + group + "_calls"] += 1
        return result

    for fi, gi, ci in product(range(6), range(4), range(3)):
        case, gamma, cost = mechanisms[fi], DISCOUNTS[gi], COSTS[ci]
        truth = hold_reference(case, gamma, cost, "grid", fi)
        references[fi, gi, ci] = truth
        unit = None
        for mass in (*MASSES, F(0)):
            result = hold_call(case, gamma, cost, mass, truth, "grid", fi)
            if unit is None:
                unit = result
            else:
                require(result.costs == tuple(mass*x for x in unit.costs)
                        and tuple(row.values for row in result.occupancy) ==
                        tuple(tuple(mass*x for x in row.values) for row in unit.occupancy),
                        "fixed-policy mass homogeneity including zero")
                counts["hold_mass_comparisons"] += 1
    for fi, gamma in product(range(6), NEAR):
        truth = hold_reference(mechanisms[fi], gamma, COST, "near", fi)
        hold_call(mechanisms[fi], gamma, COST, F(1), truth, "near", fi)
    for fi, case in enumerate(mechanisms):
        changed = dict(case)
        changed["model"] = finite.Model(tuple(dataclasses.replace(
            edge, observation=(edge.observation+7) % 16) for edge in reversed(case["model"].edges)),
            case["model"].payload_scale)
        original_truth = references[fi, 2, 1]
        changed_truth = hold_reference(changed, DISCOUNTS[2], COST, "variant", fi)
        require(changed_truth["costs"] == original_truth["costs"]
                and changed_truth["occupancy"] == original_truth["occupancy"],
                "independent reference ignores observation relabel/order")
        before = hold_call(case, DISCOUNTS[2], COST, F(1), original_truth, "variant", fi)
        after = hold_call(changed, DISCOUNTS[2], COST, F(1), changed_truth, "variant", fi)
        require((before.costs, before.occupancy) == (after.costs, after.occupancy),
                "fixed policy invariant to visible rename/edge order")
        record(dict(kind="hold_variant_pair", fixture=fi, original=before, transformed=after))
        counts["hold_variant_pairs"] += 1

    for fi, gi, ci in product(range(4), range(4), range(3)):
        fixture, gamma, cost = old_fixtures[fi], DISCOUNTS[gi], COSTS[ci]
        active("optimum_oracle", fixture=fi, discount=gamma, cost=cost)
        truth = old.oracle(fixture, gamma, cost)
        require(truth["states"] == (2, 3, 2, 4)[fi]
                and truth["stationary_policies"] == 3**truth["states"], "old bounded oracle domain")
        _, actual, payload, atoms = fixture
        hold_costs = []
        for action in range(3):
            after, calls = old.literal_next(actual, action, payload)
            same, stage = old.literal_stage(after, 0, payload, atoms, cost)
            require(same == after, "literal fixed HOLD actual state")
            hold_costs.append(stage/(1-gamma)+cost*F(calls-2, 5))
        raw_moments = [F(0)]*7
        for state, probability in atoms:
            sample = (1, int(state[2]), state[0], state[0]**2,
                      int(state[2]), state[1], state[1]**2)
            for coordinate, value in enumerate(sample):
                raw_moments[coordinate] += probability*value
        row = tuple(value/(1-gamma) for value in raw_moments)
        truth["hold"] = dict(costs=tuple(hold_costs), occupancy={0: row})
        truths[fi, gi, ci] = truth
        record(dict(kind="optimum_oracle", fixture=fi, discount=gamma, cost=cost, result=truth))
        counts["optimum_oracle_cases"] += 1
        counts["stationary_policies"] += truth["stationary_policies"]

    def adapter_call(group, fi, gi, ci, horizon, mass, expansions, epsilon=F(0), nodes=100000):
        params = old.inputs(old_fixtures[fi])
        params.update(future_steps=horizon, discount=DISCOUNTS[gi], cost=COSTS[ci],
                      root_mass=mass, epsilon=epsilon, max_expansions=expansions,
                      max_nodes=nodes, max_work=1000000)
        active("adapter", group=group, fixture=fi, params=params)
        started = time.perf_counter_ns()
        result = adapter.plan(**params)
        progress["last_returned"] = result
        elapsed = time.perf_counter_ns()-started
        inspect_adapter(result, truths[fi, gi, ci], params, counts)
        record(dict(kind="adapter", group=group, fixture=fi, params=params,
                    result=result, plan_wall_ns=elapsed))
        counts["adapter_calls"] += 1
        counts["adapter_" + group + "_calls"] += 1
        return result

    for fi, gi, ci, horizon in product(range(4), range(4), range(3), range(3)):
        unit = {}
        for mi, mass in enumerate(MASSES):
            previous = None
            for expansions in EXPANSIONS:
                value = adapter_call("prefix", fi, gi, ci, horizon, mass, expansions)
                if previous is not None:
                    require(all(a <= b for a, b in zip(previous.lower, value.lower, strict=True))
                            and all(a >= b for a, b in zip(previous.upper, value.upper, strict=True)),
                            "same-context expansion-prefix intervals")
                    before_order = previous.generic.finite.expanded_order
                    require(value.generic.finite.expanded_order[:len(before_order)] == before_order,
                            "finite expansion prefix")
                    counts["prefix_comparisons"] += 1
                if mi == 0:
                    unit[expansions] = value
                else:
                    base = unit[expansions]
                    require(value.lower == tuple(mass*x for x in base.lower)
                            and value.upper == tuple(mass*x for x in base.upper)
                            and value.candidate_gap_upper == mass*base.candidate_gap_upper,
                            "adapter raw-mass homogeneity")
                    require((value.status, value.action, value.candidate, value.normalized_regret_upper,
                             value.repeated_regret_upper, value.generic.finite.expanded_order) ==
                            (base.status, base.action, base.candidate, base.normalized_regret_upper,
                             base.repeated_regret_upper, base.generic.finite.expanded_order),
                            "same positive-mass decisions and path")
                    counts["mass_comparisons"] += 1
                if expansions == 13:
                    require(value.generic.finite.lower == value.generic.finite.upper,
                            "small finite tree completely expanded")
                    full[fi, gi, ci, mi, horizon] = value
                previous = value
    for fi, gi, ci, mi in product(range(4), range(4), range(3), range(3)):
        for horizon in (1, 2):
            before, after = full[fi, gi, ci, mi, horizon-1], full[fi, gi, ci, mi, horizon]
            require(all(a <= b for a, b in zip(before.lower, after.lower, strict=True))
                    and all(a >= b for a, b in zip(before.upper, after.upper, strict=True)),
                    "fully expanded horizon nesting with same HOLD cap")
            counts["horizon_comparisons"] += 1
    for fi, gi, ci, horizon, mass, epsilon in product(
            range(4), range(4), range(3), range(3), MASSES, EPSILONS):
        adapter_call("epsilon", fi, gi, ci, horizon, mass, 13, epsilon)
    for fi, gi, ci, horizon in product(range(4), range(4), range(3), range(3)):
        adapter_call("zero", fi, gi, ci, horizon, F(0), 13)
    for mass, nodes in product(MASSES, (1, 2, 4, 12)):
        value = adapter_call("storage", 3, 1, 2, 2, mass, 13, nodes=nodes)
        require(value.generic.finite.stop_reason == "storage_limit", "declared storage bound")

    for fi, work in product(range(4), WORKS):
        params = old.inputs(old_fixtures[fi])
        params.update(future_steps=2, discount=F(99, 100), cost=COST, root_mass=F(1),
                      epsilon=F(0), max_expansions=13, max_nodes=100000, max_work=work)
        attempts = []
        for label, function in (("generic", generic.plan), ("hold", adapter.plan)):
            active("equal_budget", fixture=fi, implementation=label, params=params)
            started = time.perf_counter_ns()
            try:
                value = function(**params)
            except finite.BudgetExceeded as error:
                item = dict(implementation=label, outcome="BudgetExceeded",
                            exception_type=type(error).__name__, exception=str(error))
                counts["equal_budget_" + label + "_rejections"] += 1
            else:
                progress["last_returned"] = value
                if label == "generic":
                    inspect_generic(value, truths[fi, 3, 1], params)
                else:
                    inspect_adapter(value, truths[fi, 3, 1], params, counts)
                item = dict(implementation=label, outcome="returned", result=value)
                counts["equal_budget_" + label + "_returns"] += 1
            item["plan_wall_ns"] = time.perf_counter_ns()-started
            attempts.append(item)
            counts["equal_budget_attempts"] += 1
        record(dict(kind="equal_budget_pair", fixture=fi, params=params, attempts=attempts,
                    comparison_scope="observed returns/rejections; no dominance/speedup assertion"))
        counts["equal_budget_pairs"] += 1

    rejection_base = {key: mechanisms[0][key] for key in ("model", "belief", "memory", "payload")}
    rejection_base.update(discount=F(1, 2), cost=COST, root_mass=F(1), max_work=1000000)
    empty_values = (F(1),) + (F(0),)*6
    hold_specs = (
        ("gamma_one", {"discount": F(1)}, "ValueError"),
        ("gamma_one_zero_cost", {"discount": F(1), "cost": F(0)}, "ValueError"),
        ("gamma_one_zero_mass", {"discount": F(1), "root_mass": F(0)}, "ValueError"),
        ("gamma_float", {"discount": 0.5}, "ValueError"),
        ("gamma_negative", {"discount": F(-1, 2)}, "ValueError"),
        ("gamma_above_one", {"discount": F(2)}, "ValueError"),
        ("cost_float", {"cost": 0.1}, "ValueError"),
        ("cost_negative", {"cost": F(-1)}, "ValueError"),
        ("cost_above_one", {"cost": F(2)}, "ValueError"),
        ("mass_negative", {"root_mass": F(-1)}, "ValueError"),
        ("mass_above_one", {"root_mass": F(2)}, "ValueError"),
        ("mass_float", {"root_mass": 0.5}, "ValueError"),
        ("payload_boolean", {"payload": True}, "ValueError"),
        ("payload_outside_scale", {"payload": 3}, "ValueError"),
        ("memory_outside_scale", {"memory": finite.Memory(3, 0, True)}, "ValueError"),
        ("belief_scale_mismatch", {"belief": moment.MomentBelief(
            1, (moment.TagMoments(0, empty_values),))}, "ValueError"),
        ("belief_tag_absent", {"belief": moment.MomentBelief(
            2, (moment.TagMoments(6, empty_values),))}, "ValueError"),
        ("work_zero", {"max_work": 0}, "ValueError"),
        ("work_boolean", {"max_work": True}, "ValueError"),
        ("work_one", {"max_work": 1}, "BudgetExceeded"),
        ("work_above_limit", {"max_work": 1000001}, "ValueError"),
        ("input_bits", {"root_mass": F(1, 1 << 4096)}, "ValueError"),
        ("derived_coefficient_bits", {"discount": F(1, 1 << 4095)}, "BudgetExceeded"),
        ("near_one_derived_bits", {"discount": F((1 << 4095)-1, 1 << 4095)}, "BudgetExceeded"),
    )
    adapter_specs = (
        ("gamma_one_zero_mass", {"discount": F(1), "root_mass": F(0)}, "ValueError"),
        ("horizon_boolean", {"future_steps": True}, "ValueError"),
        ("horizon_above_two", {"future_steps": 3}, "ValueError"),
        ("epsilon_float", {"epsilon": 0.1}, "ValueError"),
        ("epsilon_negative", {"epsilon": F(-1)}, "ValueError"),
        ("epsilon_above_one", {"epsilon": F(2)}, "ValueError"),
        ("expansions_boolean", {"max_expansions": True}, "ValueError"),
        ("expansions_negative", {"max_expansions": -1}, "ValueError"),
        ("nodes_zero", {"max_nodes": 0}, "ValueError"),
        ("nodes_boolean", {"max_nodes": True}, "ValueError"),
        ("work_reserve_only", {"max_work": 64}, "BudgetExceeded"),
        ("work_one_after_reserve", {"max_work": 65}, "BudgetExceeded"),
        ("derived_bits", {"discount": F(1, 1 << 4095)}, "BudgetExceeded"),
    )
    planned_names = ["hold." + name for name, _, _ in hold_specs]
    planned_names += ["adapter." + name for name, _, _ in adapter_specs]
    require(planned_names == protocol["rejection_names"], "frozen rejection roster")
    for target, specs, function in (("hold", hold_specs, hp.evaluate),
                                   ("adapter", adapter_specs, adapter.plan)):
        for name, mutation, expected_type in specs:
            params = dict(rejection_base)
            if target == "adapter":
                params = old.inputs(old_fixtures[0])
                params.update(future_steps=2, discount=F(1, 2), cost=COST, root_mass=F(1),
                              epsilon=F(0), max_expansions=13, max_nodes=100000, max_work=1000000)
            params.update(mutation)
            active("rejection", target=target, name=name, params=params)
            try:
                unexpected = function(**params)
            except (ValueError, ArithmeticError) as error:
                require(type(error).__name__ == expected_type, "exact rejection class: " + target + "." + name)
                record(dict(kind="rejection", target=target, name=name, params=params,
                            exception_type=type(error).__name__, exception=str(error)))
            else:
                progress["last_returned"] = unexpected
                raise AssertionError("invalid/budgeted request returned: " + target + "." + name)
            counts["rejection_cases"] += 1
    require(counts["negative_mean_outputs"] > 0, "negative moments actually exercised")
    for key, expected in protocol["expected_completed_counts"].items():
        require(counts[key] == expected, "frozen completed count: " + key)
    progress["active"] = None
    progress.pop("last_returned", None)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=False)
    started = time.perf_counter_ns()
    counts, progress = defaultdict(int), {"active": "source validation"}
    result = dict(status="FAIL", schema="hepta.hold-policy-tail.qualification.v1",
                  started_utc=datetime.now(timezone.utc).isoformat(),
                  python=sys.version, platform=platform.platform(), optimize=sys.flags.optimize,
                  native_calls=0, owner_calls=0, new_D_E_reads=0, new_training=0,
                  speedup_claim=False)
    write_json(output/"START.json", result)
    source_before = reference_before = None
    pins = {}
    failure = None
    try:
        require(not sys.flags.optimize, "qualification requires Python assertions enabled, no -O")
        protocol = json.loads((HERE/"PROTOCOL.json").read_text(encoding="utf-8"))
        pins = json.loads((HERE/"REFERENCE_PINS.json").read_text(encoding="utf-8"))["files"]
        require(protocol["source_files"] == list(SOURCES), "frozen source roster")
        source_before, reference_before = hashes(HERE, SOURCES), hashes(AUDIT, pins)
        write_json(output/"PROTOCOL_AT_START.json", protocol)
        write_json(output/"SOURCE_MANIFEST_AT_START.json", source_before)
        write_json(output/"SOURCE_AT_START.json", {name: (HERE/name).read_text(encoding="utf-8")
                                                   for name in SOURCES})
        write_json(output/"REFERENCES_AT_START.json", reference_before)
        require(reference_before == pins, "all frozen dependency byte identities")
        sys.path.insert(0, str(HERE.parents[2]))
        modules = (
            import_checked("hold_policy_tail_v1.hold_policy", HERE/"hold_policy.py"),
            import_checked("hold_policy_tail_v1.hold_discounted", HERE/"hold_discounted.py"),
            import_checked("hold_policy_tail_v1.qualification_cases", HERE/"qualification_cases.py"),
            import_checked("discounted_tail_v1.qualification_cases", AUDIT/"discounted_tail_v1/qualification_cases.py"),
            import_checked("discounted_tail_v1.discounted_tail", AUDIT/"discounted_tail_v1/discounted_tail.py"),
            import_checked("finite_future_v1.finite_future", AUDIT/"finite_future_v1/finite_future.py"),
            import_checked("moment_future_v1.moment_future", AUDIT/"moment_future_v1/moment_future.py"),
        )
        with gzip.open(output/"CASE_RECORDS.jsonl.gz", "xt", encoding="utf-8") as records:
            def record(value):
                row = dict(sequence=counts["record_rows"], **value)
                records.write(json.dumps(encode(row), sort_keys=True, separators=(",", ":")) + "\n")
                records.flush()
                counts["record_rows"] += 1
                write_json(output/"PROGRESS.json", dict(counts=counts, progress=progress))
            try:
                qualify(modules, record, counts, progress, protocol)
            except Exception:
                record(dict(kind="qualification_failure", active=progress.get("active"),
                            last_returned=progress.get("last_returned"), traceback=traceback.format_exc()))
                raise
        result["status"] = "PASS"
    except Exception:
        failure = traceback.format_exc()
    finally:
        try:
            source_after = hashes(HERE, SOURCES)
            reference_after = hashes(AUDIT, pins)
            write_json(output/"SOURCE_AT_END.json", source_after)
            write_json(output/"REFERENCES_AT_END.json", reference_after)
            require(source_before is not None and source_after == source_before, "source changed during qualification")
            require(reference_before is not None and reference_after == reference_before == pins,
                    "dependency changed during qualification")
            result["source_unchanged"] = result["references_unchanged"] = True
        except Exception:
            integrity_error = traceback.format_exc()
            failure = (failure + "\n" if failure else "") + integrity_error
        if failure:
            result["status"] = "FAIL"
            result["traceback"] = failure
        result.update(counts=dict(counts), progress=progress,
                      wall_ns=time.perf_counter_ns()-started,
                      finished_utc=datetime.now(timezone.utc).isoformat())
        artifact = output/"CASE_RECORDS.jsonl.gz"
        if artifact.exists():
            result["records"] = hashes(output, (artifact.name,))[artifact.name]
        write_json(output/"PROGRESS.json", dict(counts=counts, progress=progress))
        write_json(output/"RESULT.json", result)
    print(json.dumps(encode(result), sort_keys=True))
    return 0 if result["status"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
