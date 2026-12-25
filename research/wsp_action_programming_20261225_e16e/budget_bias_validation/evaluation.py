import numpy as np
from fractions import Fraction

def evaluate(cases, parameters, reference, output, counts, save):
    labels = ["e6", "zero159", *parameters]
    frozen_actions = []
    for case in cases:
        actions = {"e6": case["e6_actions"], "zero159": case["zero_actions"]}
        for label, delta in parameters.items():
            selected = bytearray(len(case["keys"]))
            for position in range(len(selected)):
                selected[position], _ = reference["policy"].action(np, case["parent"][position], 0.0,
                    case["features"][position], case["posterior"][position], case["masks"][position], "direct159", delta)
                counts["original_F64_residual_forwards"] += 1
            actions[label] = bytes(selected)
        pin = save(output / "actions" / (case["name"] + ".json.gz"),
                   {"name": case["name"], "actions": {key: value.hex() for key, value in actions.items()}})
        frozen_actions.append((actions, pin))
    save(output / "ALL_ACTIONS_BEFORE_INDEPENDENT_PMFS.json", {"complete": True, "actions": [value[1] for value in frozen_actions],
         "independent_used_for_selection": False})
    pools = {law: {label: {} for label in labels} for law in ("learned", "independent")}
    call_totals = {law: {label: Fraction() for label in labels} for law in pools}
    pmf_pins = []
    for case, (actions, _) in zip(cases, frozen_actions, strict=True):
        recorded = {"name": case["name"], "laws": {}}
        for law_name in pools:
            law = case["law"] if law_name == "learned" else reference["original"].parse_law(
                case["world"]["raw_laws"][law_name], case["world"]["states"], case["world"]["masks"])
            rebound = reference["risk"].rebind(law, case["keys"], case["augmented"]["index"])
            for learned_row, selected_row in zip(case["edges"], rebound, strict=True):
                for action in (1, 2, 3):
                    assert (learned_row[action] is None) == (selected_row[action] is None)
                    if learned_row[action] is not None:
                        assert [(child, fee) for _, child, fee in learned_row[action]] == [(child, fee) for _, child, fee in selected_row[action]]
            posterior = [Fraction(value) for value in case["world"]["raw_laws"][law_name]["posterior"]]
            cache, recorded["laws"][law_name] = {}, {}
            for label, action in actions.items():
                if action not in cache:
                    cache[action] = reference["risk"].policy_pmf(law, posterior, case["augmented"], action, counts)
                distribution = cache[action]
                for reward, mass in distribution["payoff"].items():
                    pools[law_name][label][reward] = pools[law_name][label].get(reward, Fraction()) + mass / len(cases)
                call_totals[law_name][label] += distribution["calls"] / len(cases)
                recorded["laws"][law_name][label] = {"payoff": [[str(value), str(mass)] for value, mass in sorted(distribution["payoff"].items())],
                    **{key: str(distribution[key]) for key in ("mean", "calls", "fees", "completion")}}
        pmf_pins.append(save(output / "pmfs" / (case["name"] + ".json.gz"), recorded))
    save(output / "ALL_PMFS.json", {"complete": True, "records": pmf_pins})
    metrics = {law: {label: reference["summary"].metrics(pool, call_totals[law][label], reference["eta"])
                     for label, pool in selected.items()} for law, selected in pools.items()}
    def budget(candidate, baseline):
        return {"mean": candidate["mean"] >= baseline["mean"], "risk": candidate["pooled_CVaR95"] <= baseline["pooled_CVaR95"],
                "calls": candidate["calls"] <= baseline["calls"], "NDU_strict": candidate["J"] > baseline["J"]}
    return {"metrics": {law: {label: reference["summary"].display(value) for label, value in selected.items()} for law, selected in metrics.items()},
            "budgets": {law: {baseline: {label: budget(value, selected[baseline]) for label, value in selected.items()}
                              for baseline in ("e6", "zero159")} for law, selected in metrics.items()},
            "labels": labels}

