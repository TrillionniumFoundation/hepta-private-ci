"""All retained-training rows, independent quality and NDU acceptance, and every negative row."""
from fractions import Fraction as F
from interval_math import ZERO
from exact_law import fraction_hex
from forward_ledger import need

METRICS = ("quality", "reward", "correct", "pixel_error", "macs")


class SeedSummary:
    def __init__(self, seed):
        need(seed in (7103, 8207, 9301), "fixed_seed")
        self.seed, self.rows, self.ids = seed, 0, []
        self.gain = ZERO
        self.before = {k: F(0) for k in METRICS}
        self.after = {k: F(0) for k in METRICS}
        self.delta = {k: F(0) for k in METRICS}
        self.negative = {k: [] for k in ("CE_upper_negative", "CE_lower_nonpositive",
            "quality_decreases", "reward_decreases", "MAC_increases",
            "correctness_decreases", "pixel_error_increases")}

    def add(self, index, identifier, pair):
        need(type(index) is int and index == self.rows and index < 512
             and type(identifier) is int and identifier not in self.ids, "complete_input_order")
        self.ids.append(identifier)
        self.rows += 1
        self.gain = self.gain + pair["gain"]
        for k in METRICS:
            self.before[k] += pair["before"][k]
            self.after[k] += pair["after"][k]
            self.delta[k] += pair["delta"][k]
        for k, flag in pair["record"]["negative_or_unresolved"].items():
            need(k in self.negative and type(flag) is bool, "negative_flag_shape")
            if flag:
                self.negative[k].append(dict(input_index=index, identifier=identifier))

    def finish(self):
        need(self.rows == 512 and len(self.ids) == len(set(self.ids)) == 512, "all_training_rows")
        before = {k: v / 512 for k, v in self.before.items()}
        after = {k: v / 512 for k, v in self.after.items()}
        delta = {k: v / 512 for k, v in self.delta.items()}
        need(all(after[k] - before[k] == delta[k] for k in METRICS), "exact_mean_identity")
        gain = self.gain.over(512)
        checks = dict(mean_quality_nondecrease=delta["quality"] >= 0,
                      mean_pixel_error_nonincrease=delta["pixel_error"] <= 0,
                      mean_conditional_net_CE_strict_increase=gain.lo > 0)
        return dict(schema="hepta.image-bias.training-domain-summary.v1", seed=self.seed,
            rows=self.rows, input_ids=list(self.ids), mean_conditional_CE_gain=gain.record(),
            mean_before={k: fraction_hex(v) for k, v in before.items()},
            mean_after={k: fraction_hex(v) for k, v in after.items()},
            mean_delta={k: fraction_hex(v) for k, v in delta.items()},
            independent_acceptance_checks=checks,
            accepted_for_retained_training_domain=all(checks.values()),
            negative_counts={k: len(v) for k, v in self.negative.items()}, negative_rows=self.negative,
            pointwise_quality_nondecrease=not self.negative["quality_decreases"],
            real_holdout_qualified=False, production_adopted=False,
            scope="Direct new/old actual endpoint intervals; no inherited V3 lower bound.")
