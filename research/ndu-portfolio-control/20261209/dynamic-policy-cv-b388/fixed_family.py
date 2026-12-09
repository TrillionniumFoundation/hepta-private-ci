"""Entire feasible fixed-word family for the declared original service ledger."""

import math


ACTIONS = ("shared", "image", "audio", "video", "text", "verify", "stop")
FEES = {"encode":10, "shared":40, "image":25, "audio":25, "video":25,
        "text":25, "verify":30, "stop":5, "delivery":50}


def words(initial_credits, horizon=3):
    if type(initial_credits) is not int or initial_credits < 65 or type(horizon) is not int or not 0 <= horizon <= 3:
        raise ValueError("The complete fixed family requires its declared budget and horizon")
    found = []

    def visit(prefix, spent, verified):
        found.append({"actions":[*prefix,"stop"], "service_credits":spent+55})
        if len(prefix) == horizon:
            return
        for action in ACTIONS[:-1]:
            if (action == "verify" and verified) or spent+FEES[action]+55 > initial_credits:
                continue
            visit((*prefix,action),spent+FEES[action],action == "verify")

    visit((),10,False)
    return found


def select_complete_fit(rows, initial_credits, registered_case_ids, horizon=3):
    """Select only from complete FIT deliveries; no TEST input or target choice.

    This is an executable finite-family selector, not a claim that its population
    optimum has been estimated accurately. Every candidate receives the same
    registered four-particle cases. Exact tie-breaking follows ACTIONS order.
    """
    candidates = words(initial_credits,horizon)
    expected = {(tuple(candidate["actions"]),case) for candidate in candidates for case in registered_case_ids}
    observed = {}
    if len(set(registered_case_ids)) != len(registered_case_ids) or not registered_case_ids:
        raise ValueError("Incomplete or duplicated predeclared FIT case population")
    for row in rows:
        key = (tuple(row["actions"]),row["case_id"])
        if (key not in expected or key in observed or row["role"] != "FIT"
                or row["complete_particle_paths"] != 4 or row["complete_media_files"] != 16
                or not math.isfinite(row["joint_risk"])):
            raise ValueError("Unknown, duplicate, failed or incomplete fixed-family FIT row")
        observed[key] = float(row["joint_risk"])
    if set(observed) != expected:
        raise ValueError("Selecting a successful subset would weaken the fixed baseline")
    means = [math.fsum(observed[tuple(c["actions"]),case] for case in registered_case_ids)/len(registered_case_ids)
             for c in candidates]
    selected = min(range(len(candidates)),key=lambda i:(means[i],i))
    return {"status":"complete_FIT_selection", "initial_credits":initial_credits,"horizon":horizon,
            "candidate_count":len(candidates),"complete_cases_per_candidate":len(registered_case_ids),
            "selected_actions":candidates[selected]["actions"], "selected_index":selected,
            "all_fit_mean_joint_risks":means,"selection_used_TEST":False,
            "population_optimality_or_confirmed_dynamic_gain_claimed":False}
