"""DRAFT post-seal saved-prediction evaluation; no model or RNG calls.

The future owner, not an input boolean, must enforce complete prediction
publication before granting this component its bound evaluation-only inputs.
This is an exploratory terminal classification payoff, not financial NDU.
"""
from fractions import Fraction
import math

from representation_lifts import ARM_ORDER
from prediction_panel import FIELD_ORDER

CANONICAL = ("ORIGINAL_JOINT_MARGINAL", "GAUSSIAN_JOINT_MARGINAL", "LAST_OBSERVATION")
MARGINALS = CANONICAL[:2]
FAMILIES = ("markov_iid", "markov_high_hazard")
CONTRAST_ARMS = (
    ("ORIGINAL_INDEPENDENT", "ORIGINAL_JOINT", "remove_original_association"),
    ("GAUSSIAN_MARGINAL_ONLY", "ORIGINAL_INDEPENDENT", "replace_sign_marginal"),
    ("GAUSSIAN_INDEPENDENT", "GAUSSIAN_MARGINAL_ONLY", "replace_hypothesis_mass"),
    ("GAUSSIAN_JOINT_PUSHFORWARD", "GAUSSIAN_INDEPENDENT", "restore_gaussian_association"),
    ("GAUSSIAN_JOINT_PUSHFORWARD", "ORIGINAL_JOINT", "complete_fixed_bridge"),
)


def need(ok, message):
    if not ok:
        raise ValueError(message)


def rational(value):
    need(type(value) is dict and set(value) == {"numerator", "denominator"}, "exact probability identity")
    need(all(type(x) is str and 1 <= len(x) <= 8192 for x in value.values()), "bounded integers")
    p = Fraction(int(value["numerator"]), int(value["denominator"]))
    need(0 < p < 1, "interior normalized marginal")
    return p


def wire(value):
    return dict(numerator=str(value.numerator), denominator=str(value.denominator))


def evaluate_predictions(rows, targets, evaluation_metadata, *, ledger, guard, write_row):
    need(type(ledger) is dict and ledger == {}, "fresh evaluation ledger")
    ledger.update(started=True, completed=False, label_rows_entered=0, evaluation_rows_written=0,
                  payoff_assignments_completed=0, proper_score_rows_completed=0,
                  math_log_entered=0, math_log_completed=0, paired_comparisons_completed=0)
    need(type(rows) is tuple and len(rows) == 64 and type(targets) is tuple and len(targets) == 64
         and type(evaluation_metadata) is tuple and len(evaluation_metadata) == 64, "complete sealed panel")
    methods = tuple(field+"::"+arm for field in FIELD_ORDER for arm in ARM_ORDER)+CANONICAL
    correct = {name:[] for name in methods}
    proper = {name:dict(brier=[], nll=[]) for name in MARGINALS}
    for flow, (row, truth, meta) in enumerate(zip(rows, targets, evaluation_metadata)):
        guard()
        ledger["label_rows_entered"] += 1
        need(type(truth) is int and truth in (-1, 1), "original terminal label")
        need(type(row) is dict and row.get("schema") == "hepta.representation48.prediction-row.v1"
             and type(row.get("flow")) is int and row["flow"] == flow
             and row.get("label_access") is False, "ordered prediction rows")
        family_index, local = divmod(flow, 32)
        pair, position = divmod(local, 2)
        need(type(meta) is dict and type(meta.get("flow")) is int and meta["flow"] == flow
             and type(meta.get("family_index")) is int and meta["family_index"] == family_index
             and meta.get("family") == FAMILIES[family_index]
             and type(meta.get("pair")) is int and meta["pair"] == pair
             and type(meta.get("mirror")) is int and meta["mirror"] == (1, -1)[position], "pair roles")
        if position:
            need(truth == -targets[flow-1], "terminal dependent mirror")
        need(set(row["scores"]) == set(FIELD_ORDER)
             and set(row["canonical_actions"]) == set(CANONICAL)
             and set(row["canonical_probabilities"]) == set(MARGINALS), "fixed method inventory")
        for field in FIELD_ORDER:
            need(set(row["scores"][field]) == set(ARM_ORDER), "all five arms")
            for arm in ARM_ORDER:
                value = row["scores"][field][arm]
                action = value["action"]
                score = float.fromhex(value["actual_score_hex"])
                need(math.isfinite(score) and type(action) is int
                     and action == (1 if score > 0 else -1), "unchanged strict readout action")
                correct[field+"::"+arm].append(int(action == truth))
                ledger["payoff_assignments_completed"] += 1
        for name in CANONICAL:
            action = row["canonical_actions"][name]
            need(type(action) is int and action in (-1, 1), "canonical action")
            correct[name].append(int(action == truth))
            ledger["payoff_assignments_completed"] += 1
        for name in MARGINALS:
            p = rational(row["canonical_probabilities"][name])
            need(row["canonical_actions"][name] == (1 if p > Fraction(1, 2) else -1), "marginal action")
            probability_of_truth = p if truth == 1 else 1-p
            as_float = float(probability_of_truth)
            need(0 < as_float <= 1, "no probability clipping")
            guard()
            ledger["math_log_entered"] += 1
            nll = -math.log(as_float)
            ledger["math_log_completed"] += 1
            need(math.isfinite(nll), "finite terminal NLL")
            proper[name]["nll"].append(nll)
            proper[name]["brier"].append((p-int(truth == 1))**2)
            ledger["proper_score_rows_completed"] += 1
        # Explicit durable raw evaluation table; no new model/readout/statistic call.
        # The complete prediction seal is enforced by the bound worker before entry.
        evaluation_row = dict(schema="hepta.representation48.evaluation-row.v1",
            flow=flow, terminal_label=truth, evaluation_metadata=dict(meta),
            payoffs={name:correct[name][-1] for name in methods},
            proper_scores={name:dict(brier_exact=wire(proper[name]["brier"][-1]),
                nll_hex=proper[name]["nll"][-1].hex()) for name in MARGINALS},
            payoff_definition="one terminal correct-state payoff; zero other costs",
            prediction_flow=flow, new_blind_holdout=False)
        guard()
        write_row(evaluation_row)
        ledger["evaluation_rows_written"] += 1
    comparison_specs = [(field+"::"+a, field+"::"+b, role)
                        for field in FIELD_ORDER for a, b, role in CONTRAST_ARMS]
    comparison_specs += [
        ("hcsn_nonnegative_residual::"+arm, "hcsn_parent::"+arm, "same_design_primary_vs_parent")
        for arm in ARM_ORDER]
    comparison_specs += [
        ("ewma_nonnegative_residual::"+arm, "ewma_parent::"+arm, "same_design_primary_vs_parent")
        for arm in ARM_ORDER]
    comparison_specs += [("GAUSSIAN_JOINT_MARGINAL", "ORIGINAL_JOINT_MARGINAL", "canonical_current_Z"),
                         ("ORIGINAL_JOINT_MARGINAL", "LAST_OBSERVATION", "old_marginal_vs_last"),
                         ("GAUSSIAN_JOINT_MARGINAL", "LAST_OBSERVATION", "gaussian_marginal_vs_last")]
    need(len(comparison_specs) == 43 and len(set((a, b) for a, b, _ in comparison_specs)) == 43,
         "all predeclared method contrasts")
    results = {}
    for group, family in enumerate(FAMILIES):
        guard()
        start, end = 32*group, 32*(group+1)
        result = dict(independent_seed_pairs=16, dependent_flows=32, methods={}, comparisons={},
                      proper_scores={}, confidence_intervals_computed=False, significance_claim=False)
        for method in methods:
            successes = sum(correct[method][start:end])
            mean = Fraction(successes, 32)
            result["methods"][method] = dict(correct=successes, flows=32, mean_G=wire(mean),
                second_moment_G=wire(mean), variance_G=wire(mean-mean*mean),
                G_definition="one terminal correct-state payoff: 1 correct, 0 wrong; zero other costs",
                population_moments_claimed=False)
        for name in MARGINALS:
            brier = sum(proper[name]["brier"][start:end], Fraction(0))/32
            result["proper_scores"][name] = dict(terminal_brier_exact=wire(brier),
                terminal_nll_mean=math.fsum(proper[name]["nll"][start:end])/32,
                nll_float_scope="math.log of once-rounded exact marginal probability; not original PRED metric byte parity")
        for first, second, role in comparison_specs:
            a, b = correct[first][start:end], correct[second][start:end]
            pair_numerators = [a[2*k]+a[2*k+1]-b[2*k]-b[2*k+1] for k in range(16)]
            repairs = sum(x == 1 and y == 0 for x, y in zip(a, b))
            regressions = sum(x == 0 and y == 1 for x, y in zip(a, b))
            need(sum(pair_numerators) == repairs-regressions, "paired descriptive identity")
            result["comparisons"][first+"__vs__"+second] = dict(role=role,
                repairs=repairs, regressions=regressions, paired_delta_numerators=pair_numerators,
                each_pair_denominator=2, mean_delta=wire(Fraction(repairs-regressions, 32)))
            ledger["paired_comparisons_completed"] += 1
        results[family] = result
    need((ledger["label_rows_entered"], ledger["payoff_assignments_completed"],
          ledger["proper_score_rows_completed"], ledger["math_log_entered"],
          ledger["math_log_completed"], ledger["paired_comparisons_completed"])
         == (64, 2112, 128, 128, 128, 86), "complete evaluation counts")
    need(ledger["evaluation_rows_written"] == 64, "complete durable evaluation rows")
    ledger["completed"] = True
    return dict(schema="hepta.representation48.terminal-evaluation.v1", exploratory=True,
                new_blind_holdout=False, methods=methods, families=results, counters=ledger,
                parametric_empirical_NDU="F(beta,Delta)=m-beta*Delta*(sqrt(1+(m-m*m)/Delta)-1)",
                beta_or_delta_selected=False, numerical_NDU_evaluations=0,
                financial_or_stop_control_claim=False, quality_adoption=False,
                random_calls=0, model_calls=0, field_updates=0)
