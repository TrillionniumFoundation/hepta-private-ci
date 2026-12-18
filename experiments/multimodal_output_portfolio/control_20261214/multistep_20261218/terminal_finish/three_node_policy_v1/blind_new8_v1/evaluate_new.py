"""Whole-batch utility and empirical CE; every frozen feasible baseline remains."""
from collections import Counter
from decimal import Decimal
import math

from metric_audit import METHOD_COSTS


def evaluate(records, labels, quality, exact_quality, decision_checks, clock, oracle, checks, tolerance):
    order = [(seed,post,condition) for seed in (1011101,1011102,1011103)
             for post in ("mean","sampled") for condition in ("matched","cyclic_shift_1")]
    if [(r["seed"],r["posterior"],r["condition"]) for r in labels] != order:
        raise ValueError("All four conditions and three paired old-noise seeds must remain")
    by_id = {r["path_id"]:r for r in labels}
    if list(by_id) != ["cohort_"+str(i).zfill(3) for i in range(12)]:
        raise ValueError("The post-seal cohort mapping differs")
    def ce(eta, values):
        u = math.fsum(clock.g(eta,r) for r in values)/len(values)
        return u if eta==0 else -math.log1p(-eta*u)/eta
    rows, exact_rows = [], {}
    for record in records:
        path,budget,eta = record["path_id"],record["budget"],record["eta0"]
        method = "finish"+str(record["stop_node"])
        identity = (path,budget,eta)
        possible = {name:cost for name,cost in METHOD_COSTS.items() if cost<=budget}
        constants = {name:clock.outcome(cost,quality[path][name]) for name,cost in possible.items()}
        reference = {name:oracle.whole_return(cost,exact_quality[path][name])
                     for name,cost in possible.items()}
        action_names = [name for name in possible if name.startswith("finish")]
        value, expected = constants[method], reference[method]
        error = max(abs(oracle.dec(constants[name])-reference[name]) for name in possible)
        audit = decision_checks[identity]
        checks.add("policy_return",audit["passed"] and error<=tolerance,path_id=path,
                   budget=budget,eta0=eta,stop_node=record["stop_node"],
                   max_error=max(audit["max_error"],float(error)),near_ties=audit["near_ties"],
                   selected_counterfactual_batch_nfe=METHOD_COSTS[method],selected_return=value,
                   exact_return=str(expected))
        group = by_id[path]["posterior"]+"_"+by_id[path]["condition"]
        rows.append({"path_id":path,"group":group,"seed":by_id[path]["seed"],
                     "budget":budget,"eta0":eta,"stop_node":record["stop_node"],
                     "selected_method":method,"selected_batch_quality":quality[path][method],
                     "counterfactual_batch_nfe":METHOD_COSTS[method],"return":value,
                     "constant_returns":constants,
                     "action_hindsight_return":max(constants[name] for name in action_names),
                     "all_measured_hindsight_return":max(constants.values())})
        exact_rows[identity] = {"return":expected,"constants":reference,
                                "action_hindsight":max(reference[name] for name in action_names),
                                "all_hindsight":max(reference.values())}
    cells = []
    for group in ("mean_matched","mean_cyclic_shift_1","sampled_matched","sampled_cyclic_shift_1"):
        for budget in (2,4,16):
            for eta in (0.0,0.125,1.0,2.0):
                subset = [r for r in rows if (r["group"],r["budget"],r["eta0"])==(group,budget,eta)]
                if len(subset)!=3:
                    raise ValueError("Each empirical CE uses three whole-batch seed returns")
                exact = [exact_rows[(r["path_id"],budget,eta)] for r in subset]
                returns = [r["return"] for r in subset]
                policy_ce = ce(eta,returns)
                reference_ce = oracle.certainty_equivalent(eta,[r["return"] for r in exact])
                constants = {name:ce(eta,[r["constant_returns"][name] for r in subset])
                             for name in subset[0]["constant_returns"]}
                constant_reference = {name:oracle.certainty_equivalent(eta,[r["constants"][name] for r in exact])
                                      for name in constants}
                action_hindsight = ce(eta,[r["action_hindsight_return"] for r in subset])
                all_hindsight = ce(eta,[r["all_measured_hindsight_return"] for r in subset])
                errors = [abs(oracle.dec(policy_ce)-reference_ce)]
                errors.extend(abs(oracle.dec(constants[name])-constant_reference[name]) for name in constants)
                errors.append(abs(oracle.dec(action_hindsight)-oracle.certainty_equivalent(
                    eta,[r["action_hindsight"] for r in exact])))
                errors.append(abs(oracle.dec(all_hindsight)-oracle.certainty_equivalent(
                    eta,[r["all_hindsight"] for r in exact])))
                checks.add("empirical_ce",max(errors)<=tolerance,group=group,budget=budget,
                           eta0=eta,max_error=float(max(errors)),exact_policy_ce=str(reference_ce))
                cells.append({"group":group,"budget":budget,"eta0":eta,
                              "path_ids":[r["path_id"] for r in subset],"policy_returns":returns,
                              "policy_ce":policy_ce,"constant_ce":constants,
                              "policy_minus_constant_ce":{name:policy_ce-v for name,v in constants.items()},
                              "action_hindsight_ce":action_hindsight,"all_measured_hindsight_ce":all_hindsight,
                              "mean_batch_quality":math.fsum(r["selected_batch_quality"] for r in subset)/3,
                              "mean_counterfactual_nfe":math.fsum(r["counterfactual_batch_nfe"] for r in subset)/3,
                              "stop_counts":dict(Counter(str(r["stop_node"]) for r in subset))})
    return {"rows":rows,"cells":cells,"actual_decoder_acquisition_batch_nfe":624,
            "actual_decoder_acquisition_sample_nfe":4992,"selected_path_cost_is_counterfactual":True,
            "acquisition_refund":False,"new_model_calls_by_reader":0,"fit_calls":0,
            "scope":"Sealed held-out fixed-content stress group; no iid claim, online execution or wallclock saving."}
