"""Training-replica inference; episodes and timesteps are not extra replicas."""
import math
import numpy as np


def paired_summary(values, margin):
    values = np.asarray(values, dtype=float)
    if values.shape != (8,) or not np.isfinite(values).all():
        raise ValueError("exactly eight complete independent training replicas required")
    mean, sd = float(values.mean()), float(values.std(ddof=1))
    se = sd / np.sqrt(8)
    successes = int(np.sum(values > margin))
    pvalue = sum(math.comb(8, k) for k in range(successes, 9)) / 256
    return dict(values=values.tolist(), mean=mean, sd=sd, standard_error=se,
                approximate_95_percent_t_interval=[mean - 2.36462425159 * se, mean + 2.36462425159 * se],
                practical_margin=margin, above_margin_replicas=successes, one_sided_sign_p=pvalue,
                bonferroni_alpha=.0125, passes=pvalue < .0125 and mean > margin,
                approximate_normal_80_percent_detectable_excess=(2.241402728 + .841621234) * se,
                power_if_per_replica_success_probability_point9=.9 ** 8,
                interpretation="Exact sign test concerns probability of replica improvement beyond margin, not a proof about the population mean. Approximate intervals and detectable effect are descriptive.")


def summarize_replicas(records):
    summaries, contrasts = {}, {}
    for split in ("test_id", "test_shift"):
        selected = sorted((r for r in records if r["split"] == split), key=lambda r: r["replica"])
        if [r["replica"] for r in selected] != list(range(8)):
            raise ValueError("missing, duplicate or selected-away replica")
        summaries[split] = {
            method: {metric: float(np.mean([r["methods"][method][metric] for r in selected]))
                     for metric in ("mse", "action_cost", "hindsight_regret", "nonzero_action_fraction")}
            for method in selected[0]["methods"]}
        for metric, margin in (("mse", .01), ("action_cost", .005)):
            contrasts[split + ":" + metric] = paired_summary([
                r["methods"]["selected_stateless"][metric] - r["methods"]["stem_full"][metric]
                for r in selected], margin)
    return dict(methods=summaries, primary_contrasts=contrasts,
                all_four_gates_pass=all(v["passes"] for v in contrasts.values()),
                independent_training_replicas=8, test_episodes=2048)
