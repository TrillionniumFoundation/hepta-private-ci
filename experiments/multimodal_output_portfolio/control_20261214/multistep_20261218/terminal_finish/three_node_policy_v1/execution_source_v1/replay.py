"""Causal replay; returned NFE are counterfactual selected-path costs."""
from observables import array_sha
from policy import decide
from policy_math import EVALUATION_BUDGETS, EVALUATION_RISKS, clock


def rollout(observe, context, noise, budget, eta0, head0, head1):
    node, spent, eta, decisions = 0, 0, float(eta0), []
    while True:
        state = observe(node)
        row = decide(node, state, context, noise, budget - spent, eta, head0, head1)
        row.update(state_sha256=array_sha(state), context_sha256=array_sha(context),
                   initial_noise_sha256=array_sha(noise), prefix_spent=spent,
                   physical_work_executed_by_replay=0)
        decisions.append(row)
        cost = row["new_batch_nfe"]
        if spent + cost > budget:
            raise AssertionError("The selected physical path overspends")
        spent += cost
        eta *= clock(cost)[0]
        if row["action"] == "finish":
            if spent != 2 * node + 2:
                raise AssertionError("Prefix plus actual FINISH costs differ")
            return {"budget": budget, "eta0": eta0, "stop_node": node,
                    "counterfactual_batch_nfe": spent, "terminal_eta": eta,
                    "decisions": decisions, "model_calls": 0}
        node = row["next_node"]


def all_decisions(episodes, head0, head1):
    rows = []
    for episode in episodes:
        for budget in EVALUATION_BUDGETS:
            for eta in EVALUATION_RISKS:
                row = rollout(lambda node: episode["states"][node],
                              episode["context"], episode["noise"], budget, eta, head0, head1)
                rows.append({"cohort": episode["key"], **row})
    return rows
