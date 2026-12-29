"""Offline fixed-policy value comparison; never supplied to the dispatcher."""
import math

from baselines import BASELINE_NAMES
from contract import (HORIZON, KINDS, NATIVE_MAX_OPERATIONS, NATIVE_OPERATION_TICKS,
    SETUP_TICKS, TICKS_PER_CU, digest, legal_actions, objective, profile_words,
    slot_fee_ticks, terminal_loss_ticks)

POLICY_NAMES = ("native_ndu", *BASELINE_NAMES)


def build(mac_budget, reports):
    """One setup layer followed by nine separately observed 36-slot paths."""
    if [row["policy"] for row in reports] != list(POLICY_NAMES):
        raise ValueError("all nine prespecified policy reports are required")
    if any(not row["passed"] or row["mac_budget"] != mac_budget for row in reports):
        raise ValueError("a failed execution is not silently replaced by a synthetic audit path")
    bindings = reports[0]["graph_bindings"].copy()
    if bindings["objective_digest"] != digest(objective(mac_budget)):
        raise ValueError("offline audit objective changed")
    if any(row["graph_bindings"] != bindings for row in reports):
        raise ValueError("policy values do not share one immutable model/objective")
    width = len(reports)
    nodes = [dict(id=0, layer=0, terminal_value_ticks=None, phase="offline_setup_comparison")]
    paths = []
    for report in reports:
        rows = report["slots"]
        if len(rows) != HORIZON:
            raise ValueError("fixed-policy audit requires the entire common horizon")
        progress, path = (0, 0, 0), [(0, 0, 0)]
        for slot, row in enumerate(rows):
            legal = dict(legal_actions(slot, progress, mac_budget))
            if (row["slot"] != slot or row["action"] not in legal
                    or row["fee_ticks"] != slot_fee_ticks(row["action"],progress)):
                raise ValueError("observed action does not match the frozen quotient")
            progress = legal[row["action"]]
            if row["progress_after"] != list(progress):
                raise ValueError("actual phase transition differs from the audit edge")
            path.append(progress)
        if report["final_progress"] != list(progress):
            raise ValueError("actual terminal progress differs from audit path")
        paths.append(path)
    for time_index in range(HORIZON+1):
        for policy_index, report in enumerate(reports):
            state = 1 + time_index*width + policy_index
            progress = paths[policy_index][time_index]
            nodes.append(dict(id=state, layer=time_index+1, policy=report["policy"],
                source_run_id=report["run_id"], progress=list(progress),
                terminal_value_ticks=-terminal_loss_ticks(progress) if time_index == HORIZON else None))
    actions = []
    for index, report in enumerate(reports):
        work = report["deployment_completed_operations"]
        if type(work) is not int or not 0 <= work <= NATIVE_MAX_OPERATIONS:
            raise ValueError("unknown or inadmissible deployment work")
        if report["policy"] != "native_ndu" and work != 0:
            raise ValueError("baseline paid native work that it did not execute")
        setup = SETUP_TICKS + NATIVE_OPERATION_TICKS*work
        if report["setup_fee_ticks"] != setup:
            raise ValueError("post-hoc setup price change")
        actions.append(dict(state_id=0, local_index=index, count=1, fee_ticks=setup,
            next_state_id=1+index, action=report["policy"]))
    for time_index in range(HORIZON):
        for index, report in enumerate(reports):
            state = 1 + time_index*width + index
            actions.append(dict(state_id=state, local_index=0, count=1,
                fee_ticks=report["slots"][time_index]["fee_ticks"],
                next_state_id=state+width, action=report["slots"][time_index]["action"]))
    bindings["state_map_digest"] = digest(nodes)
    graph = dict(schema="hepta.holding-completion-fixed-policy-value-audit.v1", bindings=bindings,
        layer_count=HORIZON+2, initial_state_id=0, profile_words=profile_words(),
        ticks_per_cu=TICKS_PER_CU, mac_budget=mac_budget, nodes=nodes, actions=actions,
        policy_names=list(POLICY_NAMES), deployment_actions_already_committed=True,
        setup_uses_only_final_deployment_work=True, audit_work_included_in_deployment_fee=False,
        used_for_selection_or_training=False)
    graph["semantic_graph_digest"] = digest(graph)
    return graph


def summarize(graph, result, reports):
    rows = [row for row in result["actions"] if row["state_id"] == 0]
    if len(rows) != len(POLICY_NAMES):
        raise ValueError("incomplete fixed-policy audit")
    values = {name:row["interval"] for name, row in zip(POLICY_NAMES, rows)}
    generation = result["states"][1]["optimal"]
    original = reports[0]["native_policy_interval"]
    if generation[0] > original[1] or original[0] > generation[1]:
        raise ValueError("native selected policy disagrees with its actual execution-chain value")
    comparisons = []
    for name in BASELINE_NAMES:
        lower = math.nextafter(values["native_ndu"][0]-values[name][1], -math.inf)
        upper = math.nextafter(values["native_ndu"][1]-values[name][0], math.inf)
        comparisons.append(dict(baseline=name, native_minus_baseline_interval=[lower,upper],
                                native_strictly_better=lower > 0, baseline_strictly_better=upper < 0))
    generation_values = {name:result["states"][1+index]["policy"]
                         for index,name in enumerate(POLICY_NAMES)}
    return dict(schema="hepta.holding-completion-offline-value-comparison.v1", mac_budget=graph["mac_budget"],
        full_values_in_declared_cu=values, comparisons=comparisons,
        generation_values_in_declared_cu=generation_values,
        setup_fee_ticks={row["policy"]:row["setup_fee_ticks"] for row in reports},
        holding_is_declared_preference_not_natural_quality=True,
        audit_completed_operations=result["completed_operations"], audit_cost_is_experimental=True,
        setup_included_once=True, physical_cost_included_once=True,
        statistical_or_semantic_quality_claim=False, stochastic_risk_diversification_claim=False,
        audited_after_all_policy_runs=True)
