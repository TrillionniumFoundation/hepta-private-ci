"""Exactly 2007 paired rows per seed; separate mean conditional CE and quality gates."""
from fractions import Fraction as F
from interval_math import ZERO
from exact_law import fraction_hex
from forward_ledger import need

ROWS, ID_BASE = 2007, 3000000
METRICS = ("quality", "reward", "correct", "pixel_error", "macs")
NEGATIVE = ("CE_upper_negative", "CE_lower_nonpositive", "quality_decreases", "reward_decreases",
            "MAC_increases", "correctness_decreases", "pixel_error_increases")


class Summary:
    def __init__(self, seed):
        need(seed in (7103, 8207, 9301), "fixed_seed")
        self.seed, self.rows, self.ids = seed, 0, []
        self.gain, self.CE_before, self.CE_after = ZERO, ZERO, ZERO
        self.before = {k: F(0) for k in METRICS}
        self.after = {k: F(0) for k in METRICS}
        self.delta = {k: F(0) for k in METRICS}
        self.negative = {k: [] for k in NEGATIVE}

    def add(self, index, identifier, pair, before_CE, after_CE):
        need(type(index) is int and index == self.rows and index < ROWS
             and type(identifier) is int and identifier == ID_BASE + index, "all_usps_source_rows_in_order")
        gain = after_CE - before_CE
        need(gain.record() == pair["gain"].record(), "paired_actual_endpoint_intervals")
        self.ids.append(identifier)
        self.rows += 1
        self.gain = self.gain + gain
        self.CE_before, self.CE_after = self.CE_before + before_CE, self.CE_after + after_CE
        for k in METRICS:
            self.before[k] += pair["before"][k]
            self.after[k] += pair["after"][k]
            self.delta[k] += pair["delta"][k]
        flags = pair["record"]["negative_or_unresolved"]
        need(set(flags) == set(NEGATIVE) and all(type(v) is bool for v in flags.values()), "all_negative_flags")
        for key, flag in flags.items():
            if flag:
                self.negative[key].append(dict(input_index=index, identifier=identifier))
        return dict(seed=self.seed, input_index=index, identifier=identifier, risk_parameter=5,
                    baseline_CE=before_CE.record(), candidate_CE=after_CE.record(),
                    conditional_CE_gain=gain.record(),
                    scope="Actual conditional endpoint intervals; retained for a separate uniform-root aggregation.")

    def finish(self):
        need(self.rows == ROWS and self.ids == list(range(ID_BASE, ID_BASE + ROWS)), "complete_2007_row_domain")
        before, after, delta = ({k: v / ROWS for k, v in table.items()}
                                for table in (self.before, self.after, self.delta))
        need(all(after[k] - before[k] == delta[k] for k in METRICS), "exact_paired_mean_identity")
        gain = self.gain.over(ROWS)
        checks = dict(mean_quality_nondecrease=delta["quality"] >= 0,
                      mean_pixel_error_nonincrease=delta["pixel_error"] <= 0,
                      mean_conditional_net_CE_strict_increase=gain.lo > 0)
        return dict(schema="hepta.usps.frozen-candidate-summary.v1", seed=self.seed, rows=ROWS,
            input_ids=list(self.ids), mean_conditional_CE_gain=gain.record(),
            mean_baseline_conditional_CE=self.CE_before.over(ROWS).record(),
            mean_candidate_conditional_CE=self.CE_after.over(ROWS).record(),
            mean_before={k: fraction_hex(v) for k, v in before.items()},
            mean_after={k: fraction_hex(v) for k, v in after.items()},
            mean_delta={k: fraction_hex(v) for k, v in delta.items()},
            independent_acceptance_checks=checks, accepted_for_fixed_usps_domain=all(checks.values()),
            negative_counts={k: len(v) for k, v in self.negative.items()}, negative_rows=self.negative,
            pointwise_quality_nondecrease=not self.negative["quality_decreases"],
            uniform_root_CE_not_inferred_from_conditional_mean=True,
            candidate_fit_on_this_domain=False, population_improvement_proven=False, production_adopted=False,
            evaluation_role="fixed_external_distribution_retest", official_test_domain_previously_exposed=True,
            real_holdout_qualified=False, acceptance_scope="legacy_mean_conditional_CE_quality_pixel",
            root_objective_acceptance_requires_separate_aggregation=True)
