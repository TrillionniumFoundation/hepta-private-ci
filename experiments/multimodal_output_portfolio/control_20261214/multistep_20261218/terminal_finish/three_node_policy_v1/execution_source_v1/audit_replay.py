"""Independent selected histories and grouped empirical CE from full raw counterfactuals."""
from decimal import Decimal
import hashlib
import json
import math

import direct_oracle as oracle


def read(path):
    return json.loads(path.read_text())


def inspect(output, observations, qualities, policy, check, tolerance):
    decisions = read(output / "DEVELOPMENT_DECISIONS.json")
    evaluation = read(output / "DEVELOPMENT_EVALUATION.json")
    indexed = {(r["cohort"], r["budget"], r["eta0"]): r for r in evaluation["rows"]}
    if len(decisions) != 144 or len(indexed) != 144 or len(evaluation["cells"]) != 48:
        raise ValueError("The complete replay grid is required")
    expected_order = [(key, b, eta) for key in observations
                      for b in (2, 4, 16) for eta in (0.0, 0.125, 1.0, 2.0)]
    costs, returns, near_ties = {0: 2, 1: 4, 7: 16}, {}, 0
    for record, identity in zip(decisions, expected_order, strict=True):
        key, budget, eta0 = identity
        good = (record["cohort"], record["budget"], record["eta0"]) == identity
        row, obs, q = indexed[identity], observations[key], qualities[key]
        expected_node, spent, eta, stopped, errors = 0, 0, eta0, False, []
        for decision in record["decisions"]:
            node = decision["node"]
            good &= not stopped and node == expected_node and decision["prefix_spent"] == spent
            good &= decision["remaining"] == budget-spent and decision["physical_work_executed_by_replay"] == 0
            errors.append(abs(oracle.dec(decision["eta"]) - oracle.dec(eta)))
            good &= decision["state_sha256"] == hashlib.sha256(obs["states"][node].tobytes()).hexdigest()
            good &= decision["context_sha256"] == hashlib.sha256(obs["context"].tobytes()).hexdigest()
            good &= decision["initial_noise_sha256"] == hashlib.sha256(obs["noise"].tobytes()).hexdigest()
            errors.extend(abs(oracle.dec(a)-b) for a,b in zip(decision["statistics"], obs["statistics"][node], strict=True))
            if node == 7:
                expected_action = "finish"
                good &= decision["scores"] is None
            else:
                head = policy["head0"] if node == 0 else policy["head1"]
                raw, projected = oracle.value_scores(obs["statistics"][node], eta, head)
                detail = decision["scores"]
                column = (2 if budget-spent >= 16 else 1) if node == 0 else 1
                allowed = budget-spent >= (4 if node == 0 else 14)
                expected_action = "continue" if allowed and projected[column] > projected[0] else "finish"
                stored_action = ("continue" if allowed and detail["projected"][column] > detail["projected"][0]
                                 else "finish")
                near = expected_action != decision["action"] and abs(projected[column]-projected[0]) <= 2*tolerance
                near_ties += int(near)
                good &= stored_action == decision["action"] and (expected_action == decision["action"] or near)
                good &= detail["continue_column"] == column and detail["continue_feasible"] == allowed
                errors.extend(abs(oracle.dec(a)-b) for a,b in zip(detail["raw"]+detail["projected"], raw+projected, strict=True))
            if node == 7:
                good &= decision["action"] == expected_action
            increment = 2 if decision["action"] == "finish" or node == 0 else 12
            good &= decision["new_batch_nfe"] == increment and spent+increment <= budget
            spent += increment
            eta *= math.exp(-math.log(2)*increment/32)
            if decision["action"] == "finish":
                stopped = True
                good &= node == record["stop_node"]
            else:
                expected_node = 1 if node == 0 else 7
                good &= decision["next_node"] == expected_node
        step = record["stop_node"]
        good &= stopped and spent == costs[step] == record["counterfactual_batch_nfe"]
        good &= row["stop_node"] == step and row["counterfactual_batch_nfe"] == spent and record["model_calls"] == 0
        errors.append(abs(oracle.dec(record["terminal_eta"])-oracle.dec(eta)))
        true_return = oracle.whole_return(spent, q[step])
        returns[identity] = true_return
        errors.extend((abs(oracle.dec(row["return"])-true_return),
                       abs(oracle.dec(row["selected_batch_quality"])-q[step])))
        fixed = {str(k): oracle.whole_return(c, q[k]) for k,c in costs.items() if c <= budget}
        good &= set(row["constant_returns"]) == set(fixed)
        errors.extend(abs(oracle.dec(row["constant_returns"][k])-v) for k,v in fixed.items())
        errors.append(abs(oracle.dec(row["hindsight_upper_return"])-max(fixed.values())))
        check("policy_return", good and max(errors) <= tolerance,
              {"cohort":key,"budget":budget,"eta0":eta0,"stop_node":step,
               "max_error":float(max(errors)),"counterfactual_nfe":spent})
    groups = list(dict.fromkeys(k.split("_",1)[1].removesuffix("_steps25") for k in observations))
    cells = [(group,b,eta) for group in groups for b in (2,4,16) for eta in (0.0,0.125,1.0,2.0)]
    for cell, identity in zip(evaluation["cells"], cells, strict=True):
        group,budget,eta = identity
        keys = [k for k in observations if k.split("_",1)[1].removesuffix("_steps25")==group]
        good = (cell["group"],cell["budget"],cell["eta0"]) == identity and cell["cohorts"] == keys
        values = [returns[(k,budget,eta)] for k in keys]
        errors = [abs(oracle.dec(a)-b) for a,b in zip(cell["policy_returns"],values,strict=True)]
        errors.append(abs(oracle.dec(cell["policy_ce"])-oracle.certainty_equivalent(eta,values)))
        chosen = [indexed[(k,budget,eta)] for k in keys]
        expected_quality = sum((qualities[k][r["stop_node"]] for k,r in zip(keys,chosen,strict=True)),Decimal(0))/3
        expected_cost = Decimal(sum(r["counterfactual_batch_nfe"] for r in chosen))/3
        errors.extend((abs(oracle.dec(cell["mean_batch_quality"])-expected_quality),
                       abs(oracle.dec(cell["mean_counterfactual_nfe"])-expected_cost)))
        stop_counts = {str(step):sum(r["stop_node"]==step for r in chosen) for step in (0,1,7)}
        good &= cell["stop_counts"] == {k:v for k,v in stop_counts.items() if v}
        feasible = {str(k):c for k,c in costs.items() if c<=budget}
        good &= set(cell["constant_ce"]) == set(feasible)
        for step,cost in feasible.items():
            fixed = [oracle.whole_return(cost,qualities[k][int(step)]) for k in keys]
            errors.append(abs(oracle.dec(cell["constant_ce"][step])-oracle.certainty_equivalent(eta,fixed)))
        hindsight = [max(oracle.whole_return(c,qualities[k][int(step)]) for step,c in feasible.items())
                     for k in keys]
        errors.append(abs(oracle.dec(cell["hindsight_ce"])-oracle.certainty_equivalent(eta,hindsight)))
        check("empirical_ce",good and max(errors)<=tolerance,
              {"group":group,"budget":budget,"eta0":eta,"max_error":float(max(errors))})
    return {"near_ties":near_ties,"policy_returns_checked":144,"empirical_cells_checked":48}
