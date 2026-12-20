"""The predeclared balanced within-seed factorial contrasts."""

import numpy as np


def comparison_rows(p, observations):
    by_seed = {}
    for seed in p["seeds"]:
        scores = {}
        for task in (0, 1):
            for profile in ("raw", "calibrated"):
                for arm in [*p["arms"], "uniform"]:
                    rows = [
                        r
                        for r in observations
                        if r["seed"] == seed
                        and r["task"] == task
                        and r["profile"] == profile
                        and r["arm"] == arm
                    ]
                    if len(rows) != 6:
                        raise ValueError("balanced rho/family coverage differs")
                    scores[f"{task}:{profile}:{arm}"] = {
                        metric: float(np.mean([r[metric] for r in rows]))
                        for metric in ("nll", "brier", "error", "accuracy")
                    }
        by_seed[str(seed)] = scores
    effects = {}
    for task in (0, 1):
        for profile in ("raw", "calibrated"):
            for metric in ("nll", "brier", "error"):
                values = {"regularization": [], "order": [], "interaction": []}
                for arm in p["arms"][:4]:
                    values[arm + "_minus_ordinary"] = []
                    values[arm + "_minus_uniform"] = []
                    if task == 0:
                        values[arm + "_minus_frozen"] = []
                for seed in p["seeds"]:

                    def score(
                        arm,
                        view=by_seed[str(seed)],
                        prefix=f"{task}:{profile}:",
                        metric_name=metric,
                    ):
                        return view[prefix + arm][metric_name]

                    zj, zs, rj, rs = [score(x) for x in p["arms"][:4]]
                    values["regularization"].append(0.5 * ((rj - zj) + (rs - zs)))
                    values["order"].append(0.5 * ((rs - rj) + (zs - zj)))
                    values["interaction"].append((rs - rj) - (zs - zj))
                    for arm in p["arms"][:4]:
                        values[arm + "_minus_ordinary"].append(
                            score(arm) - score("ordinary26")
                        )
                        values[arm + "_minus_uniform"].append(
                            score(arm) - score("uniform")
                        )
                        if task == 0:
                            values[arm + "_minus_frozen"].append(
                                score(arm) - score(arm.split("_")[0] + "_frozen")
                            )
                effects[f"task{task}:{profile}:{metric}"] = {
                    key: {
                        "by_seed": dict(zip(map(str, p["seeds"]), vector, strict=True)),
                        "mean": float(np.mean(vector)),
                        "negative": sum(x < 0 for x in vector),
                        "equal": sum(x == 0 for x in vector),
                        "positive": sum(x > 0 for x in vector),
                    }
                    for key, vector in values.items()
                }
    return {
        "by_seed": by_seed,
        "effects": effects,
        "primary": effects["task1:calibrated:nll"]["regularization"],
        "sampling_unit": "seed",
        "inference": "descriptive fixed comparisons; no p-value search",
    }
