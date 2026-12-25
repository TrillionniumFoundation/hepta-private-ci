"""Uniform-root envelopes from every saved conditional CE; no external gradient or model."""
from fractions import Fraction
from interval_math import BITS, COUNTS, Interval, ZERO, exp, ce

ROWS, ID_BASE = 2007, 3000000
SEEDS = (7103, 8207, 9301)
METRICS = ("quality", "reward", "correct", "pixel_error", "macs")
SELECTED = {7103: 4, 8207: 5, 9301: 4}


def need(value, message):
    if not value:
        raise ValueError(message)


def read_ci(row):
    need(type(row) is dict and set(row) == {"lo", "hi", "denominator_power"}
         and type(row["denominator_power"]) is int and row["denominator_power"] == BITS == 160,
         "saved_160_bit_interval")
    values = []
    for key in ("lo", "hi"):
        text = row[key]
        need(type(text) is str and 0 < len(text) <= 64, "bounded_interval_integer")
        value = int(text)
        need(str(value) == text and abs(value).bit_length() <= 192, "canonical_interval_integer")
        values.append(value)
    return Interval(*values)


class RootFold:
    def __init__(self, seed):
        need(type(seed) is int and seed in SEEDS, "fixed_seed")
        self.seed, self.rows = seed, 0
        self.moments = {"baseline": ZERO, "candidate": ZERO}
        self.conditional = {"baseline": ZERO, "candidate": ZERO}
        self.conditional_gain = ZERO

    def add(self, row, checkpoint):
        checkpoint()
        need(set(row) == {"seed", "input_index", "identifier", "risk_parameter", "baseline_CE",
                          "candidate_CE", "conditional_CE_gain", "scope"}
             and type(row["seed"]) is int and row["seed"] == self.seed
             and type(row["input_index"]) is int and row["input_index"] == self.rows < ROWS
             and type(row["identifier"]) is int and row["identifier"] == ID_BASE + self.rows
             and type(row["risk_parameter"]) is int and row["risk_parameter"] == 5,
             "all_2007_saved_rows_in_source_order")
        values = {r: read_ci(row[r + "_CE"]) for r in ("baseline", "candidate")}
        gain = values["candidate"] - values["baseline"]
        need(gain == read_ci(row["conditional_CE_gain"]), "paired_conditional_interval_identity")
        moments = {}
        for role in ("baseline", "candidate"):
            checkpoint()
            moments[role] = exp(values[role].times(-5))
            self.moments[role] = self.moments[role] + moments[role]
            self.conditional[role] = self.conditional[role] + values[role]
            checkpoint()
        self.conditional_gain = self.conditional_gain + gain
        self.rows += 1
        return dict(seed=self.seed, input_index=row["input_index"], identifier=row["identifier"],
                    baseline_moment_enclosure=moments["baseline"].record(),
                    candidate_moment_enclosure=moments["candidate"].record(),
                    context_probability={"numerator": 1, "denominator": ROWS})

    def finish(self, checkpoint):
        need(self.rows == ROWS, "complete_root_domain")
        root, moment = {}, {}
        for role in ("baseline", "candidate"):
            checkpoint()
            moment[role] = self.moments[role].over(ROWS)
            root[role] = ce(moment[role])
            checkpoint()
        return dict(seed=self.seed, rows=ROWS,
                    baseline_root_CE=root["baseline"].record(), candidate_root_CE=root["candidate"].record(),
                    root_CE_gain=(root["candidate"] - root["baseline"]).record(),
                    baseline_root_moment_enclosure=moment["baseline"].record(),
                    candidate_root_moment_enclosure=moment["candidate"].record(),
                    mean_baseline_conditional_CE=self.conditional["baseline"].over(ROWS).record(),
                    mean_candidate_conditional_CE=self.conditional["candidate"].over(ROWS).record(),
                    mean_conditional_CE_gain=self.conditional_gain.over(ROWS).record())


class Fractions:
    def __init__(self):
        self.checked, self.maximum_bits = 0, 0

    def check(self, value):
        self.checked += 1
        need(self.checked <= 20, "summary_fraction_return_cap")
        bits = max(abs(value.numerator).bit_length(), value.denominator.bit_length())
        need(bits <= 16384, "summary_fraction_bit_cap")
        self.maximum_bits = max(bits, self.maximum_bits)
        return value

    def read(self, row):
        need(type(row) is dict and set(row) == {"numerator_hex", "denominator_hex"}, "saved_fraction_shape")
        values = []
        for key in ("numerator_hex", "denominator_hex"):
            word = row[key]
            need(type(word) is str and 0 < len(word) <= 4100, "bounded_fraction_word")
            value = int(word, 16)
            need(hex(value) == word and abs(value).bit_length() <= 16384, "canonical_fraction_word")
            values.append(value)
        need(values[1] > 0, "positive_fraction_denominator")
        return self.check(Fraction(*values))


def classify(root, summary):
    seed = root["seed"]
    need(type(seed) is int and seed in SEEDS and summary["seed"] == seed
         and root["rows"] == summary["rows"] == ROWS
         and summary["input_ids"] == list(range(ID_BASE, ID_BASE + ROWS))
         and summary["schema"] == "hepta.usps.frozen-candidate-summary.v1"
         and summary["evaluation_role"] == "fixed_external_distribution_retest"
         and summary["official_test_domain_previously_exposed"] is True
         and summary["real_holdout_qualified"] is False
         and summary["candidate_fit_on_this_domain"] is False
         and summary["acceptance_scope"] == "legacy_mean_conditional_CE_quality_pixel",
         "same_complete_external_summary")
    for field in ("mean_baseline_conditional_CE", "mean_candidate_conditional_CE", "mean_conditional_CE_gain"):
        need(root[field] == summary[field], "all_saved_conditional_CE_rows_refolded:" + field)
    arithmetic = Fractions()
    mean = {}
    for field in ("mean_before", "mean_after", "mean_delta"):
        need(set(summary[field]) == set(METRICS), "complete_saved_mean_metrics")
        mean[field] = {key: arithmetic.read(summary[field][key]) for key in METRICS}
    for key in METRICS:
        need(arithmetic.check(mean["mean_after"][key] - mean["mean_before"][key])
             == mean["mean_delta"][key], "exact_mean_delta:" + key)
    gain = read_ci(root["root_CE_gain"])
    need(read_ci(root["candidate_root_CE"]) - read_ci(root["baseline_root_CE"]) == gain,
         "paired_root_interval_identity")
    legacy = dict(mean_quality_nondecrease=mean["mean_delta"]["quality"] >= 0,
                  mean_pixel_error_nonincrease=mean["mean_delta"]["pixel_error"] <= 0,
                  mean_conditional_net_CE_strict_increase=read_ci(root["mean_conditional_CE_gain"]).lo > 0)
    need(summary["independent_acceptance_checks"] == legacy
         and all(type(v) is bool for v in summary["independent_acceptance_checks"].values())
         and summary["accepted_for_fixed_usps_domain"] is all(legacy.values()), "legacy_gates_preserved")
    root_gate = True if gain.lo > 0 else (False if gain.hi <= 0 else None)
    checks = dict(root_net_CE_strict_increase=root_gate,
                  mean_quality_nondecrease=mean["mean_delta"]["quality"] >= 0,
                  mean_pixel_error_nonincrease=mean["mean_delta"]["pixel_error"] <= 0,
                  mean_path_MAC_nonincrease=mean["mean_delta"]["macs"] <= 0)
    status = ("accepted" if all(v is True for v in checks.values()) else
              ("rejected" if any(v is False for v in checks.values()) else "unresolved_root_interval"))
    return dict(schema="hepta.usps.strict-candidate.uniform-root-classification.v1", seed=seed,
                source_training_selected_k=SELECTED[seed], root=root, mean_delta=summary["mean_delta"],
                checks=checks, status=status, accepted_for_fixed_usps_root_domain=status == "accepted",
                legacy_mean_conditional_acceptance=summary["accepted_for_fixed_usps_domain"],
                all_original_negative_rows_retained_in_summary=True,
                negative_counts=summary["negative_counts"], source_summary_scope=summary["acceptance_scope"],
                context_probability={"numerator": 1, "denominator": ROWS},
                direct_moment_rounding_graph_claimed=False, external_Armijo_evaluated=False,
                external_gradient_calls=0, external_candidate_selection=False,
                production_adopted=False, population_improvement_proven=False,
                evaluation_role="fixed_external_distribution_retest",
                official_test_domain_previously_exposed=True, real_holdout_qualified=False,
                exact_summary_fraction_checks=arithmetic.checked,
                maximum_summary_fraction_bits=arithmetic.maximum_bits)


def execute(streams, summaries, append, checkpoint):
    """Caller binds actual completed evaluation/H/files and bounded IO before this kernel."""
    need(set(streams) == set(summaries) == {str(s) for s in SEEDS}, "all_fixed_candidates_present")
    before, result = dict(COUNTS), {}
    for seed in SEEDS:
        fold = RootFold(seed)
        for row in streams[str(seed)]:
            append(str(seed) + "/ROOT_MOMENTS.jsonl.gz", fold.add(row, checkpoint))
        result[str(seed)] = classify(fold.finish(checkpoint), summaries[str(seed)])
    work = {k: v - before.get(k, 0) for k, v in COUNTS.items()}
    need(work.get("exp_interval_calls") == 12042 and work.get("CE_interval_calls") == 6
         and sum(work.values()) <= 3000000, "bounded_complete_root_interval_work")
    checkpoint()
    return dict(schema="hepta.usps.fixed-three.root-analysis.v1", complete=True, candidates=result,
                interval_primitive_work=work, primitive_counter_sum_limit=3000000,
                new_models=0, new_probability_laws=0, new_gradients=0, new_LP_solves=0,
                fixed_candidates_all_evaluated=True, external_Armijo_evaluated=False,
                rounding_scope="Outward enclosure reconstructed from saved conditional CE; no direct-moment equality claim.")
