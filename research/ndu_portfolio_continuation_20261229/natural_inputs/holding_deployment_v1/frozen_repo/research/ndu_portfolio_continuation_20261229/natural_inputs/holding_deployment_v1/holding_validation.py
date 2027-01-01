"""Independent exact fee and observed-order checks; no model or native calls."""
from fractions import Fraction as F

import frozen_contract as parent
from contract import HOLDING_PROFILE, cost_schema, digest, objective


def _independent_weights():
    delta, rho = F.from_float(parent.PROFILE["delta"]), F.from_float(parent.PROFILE["rho"])
    rows = []
    for kind, maximum in zip(parent.KINDS, parent.MAX_PROGRESS):
        row = []
        for position in range(maximum):
            action = parent.next_action(kind, position)
            cost = sum(a*b for a, b in zip(parent.NEXT_COST[action], parent.RESOURCE_PRICE_TICKS))
            value = delta*rho*cost
            row.append((action, cost, -((-value.numerator)//value.denominator)+256))
        rows.append(row)
    return rows


def _holding(rows, progress):
    return sum(sum(weight for _, _, weight in row[position:])
               for row, position in zip(rows, progress))


def validate_holding_run(report, execution):
    if not report["passed"]:
        return dict(passed=False, incomplete_execution=True, comparable_successful_value=False)
    rows = _independent_weights()
    expected_weights = {kind:[entry[2] for entry in row] for kind, row in zip(parent.KINDS, rows)}
    if expected_weights != HOLDING_PROFILE["weights"]:
        raise ValueError("independent exact holding weights differ from deployment")
    graph = execution.graph
    expected = dict(objective_digest=digest(objective(execution.budget)),
                    cost_schema_digest=digest(cost_schema()))
    if (any(graph["bindings"][key] != value for key, value in expected.items())
            or expected["objective_digest"] == digest(parent.objective(execution.budget))
            or expected["cost_schema_digest"] == digest(parent.cost_schema())):
        raise ValueError("new holding objective is unbound or aliases its parent")
    for edge in graph["actions"]:
        progress = tuple(graph["nodes"][edge["state_id"]]["progress"])
        expected_fee = parent.slot_fee_ticks(edge["action"]) + _holding(rows, progress)
        if edge["fee_ticks"] != expected_fee:
            raise ValueError("native graph did not receive the exact new holding fee")
    delta, rho = F.from_float(parent.PROFILE["delta"]), F.from_float(parent.PROFILE["rho"])
    A, scale = 1+delta*rho, parent.TICKS_PER_CU
    smallest_margin = min(F(weight)-delta*rho*cost for row in rows for _, cost, weight in row)
    global_gain_lower = smallest_margin/(scale*A**parent.HORIZON)
    cap = F.from_float(parent.POLICY_GAP_CU)
    if global_gain_lower <= cap:
        raise ValueError("new potential lacks its predeclared strict control-loss margin")
    progress, fees, holdings, incremental, inversions = (0, 0, 0), [], [], [], []
    observed_slots = report["slots"]
    for slot, item in enumerate(observed_slots):
        action = item["action"]
        legal = dict(parent.legal_actions(slot, progress, execution.budget))
        holding = _holding(rows, progress)
        fee = parent.slot_fee_ticks(action)+holding
        if (item["slot"] != slot or item["progress_before"] != list(progress)
                or action not in legal or item["progress_after"] != list(legal[action])
                or item["fee_ticks"] != fee):
            raise ValueError("actual dispatch trace differs from exact start-state holding charge")
        fees.append(fee)
        holdings.append(holding)
        incremental.append(fee-holding-parent.DISPATCH_TICKS)
        if action == "wait" and slot+1 < len(observed_slots):
            next_action = observed_slots[slot+1]["action"]
            if next_action != "wait":
                if next_action not in legal:
                    raise ValueError("observed WAIT-action pair was not legally swappable")
                after_action = legal[next_action]
                after_wait = dict(parent.legal_actions(slot+1, after_action, execution.budget))
                if after_wait.get("wait") != after_action:
                    raise ValueError("early action cannot preserve its following idle slot")
                cost = parent.slot_fee_ticks(next_action)-parent.DISPATCH_TICKS
                lower = (F(holding-_holding(rows, after_action))-delta*rho*cost)/(scale*A**(slot+2))
                inversions.append(dict(slot=slot, action=next_action,
                    initial_gain_lower_exact=str(lower), exceeds_fixed_control_gate=lower > cap))
        progress = legal[action]
    native = report["policy"] == "native_ndu"
    gap = None if not native else F.from_float(report["native_gap_upper"])
    passed = not native or (gap <= cap and not inversions)
    return dict(passed=passed, holding_objective_bound=True, graph_edges_checked=len(graph["actions"]),
        independent_phase_weights=expected_weights, observed_slots=len(observed_slots),
        start_state_holding_ticks=holdings, slot_fee_ticks=fees,
        summed_holding_ticks=sum(holdings), summed_incremental_resource_fee_ticks=sum(incremental),
        summed_dispatch_ticks=len(fees)*parent.DISPATCH_TICKS,
        fee_sums_are_diagnostics_not_the_recursive_objective=True,
        adjacent_wait_action_pairs=inversions, no_wait_before_later_service=not inversions,
        fixed_global_gain_lower_exact=str(global_gain_lower), fixed_control_gate_exact=str(cap),
        actual_native_gap_exact=None if gap is None else str(gap),
        exclusion_applies_to_native_generation_value_only=True,
        complete_setup_value_requires_separate_offline_audit=True,
        holding_is_not_a_physical_cost_or_semantic_quality_measure=True)
