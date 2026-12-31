"""Eight prespecified replica tests with eight-comparison correction."""
import math
import numpy as np


def summarize(records):
    methods, contrasts = {}, {}
    for split in ("test_id", "test_shift"):
        panel = sorted((r for r in records if r["split"] == split), key=lambda r: r["replica"])
        if [r["replica"] for r in panel] != list(range(8)):
            raise ValueError("all eight replicas must be retained")
        methods[split] = {name: {metric: float(np.mean([r["methods"][name][metric] for r in panel]))
                                for metric in ("mse", "action_cost", "hindsight_regret", "nonzero_action_fraction")}
                          for name in panel[0]["methods"]}
        for comparator in ("stem_full", "selected_mode_diff_stateless"):
            for metric, margin in (("mse", .01), ("action_cost", .005)):
                values = np.array([r["methods"][comparator][metric] - r["methods"]["mode_diff"][metric] for r in panel])
                mean, se = float(values.mean()), float(values.std(ddof=1) / np.sqrt(8))
                count = int(np.sum(values > margin))
                p = sum(math.comb(8, k) for k in range(count, 9)) / 256
                contrasts[split + ":" + comparator + ":" + metric] = dict(values=values.tolist(), mean=mean,
                    approximate_95_percent_t_interval=[mean - 2.36462425159 * se, mean + 2.36462425159 * se],
                    above_margin_replicas=count, practical_margin=margin, one_sided_sign_p=p,
                    bonferroni_alpha=.00625, passes=p < .00625 and mean > margin,
                    interpretation="Sign test of per-replica improvement probability, not a population-mean theorem; t interval descriptive")
    return dict(methods=methods, primary_contrasts=contrasts,
                gates_passed=sum(v["passes"] for v in contrasts.values()),
                all_eight_gates_pass=all(v["passes"] for v in contrasts.values()),
                training_replicas=8, test_episodes=2048)
