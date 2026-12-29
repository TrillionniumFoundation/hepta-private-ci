"""Fixed-domain expert selection: a NEW bounded recovery experiment.

Standard-library only. Retains every generated component vector and every trial.
No model training, real user measurement, or reconstruction of lost raw logs.
"""
import argparse
import csv
from datetime import datetime, timezone
from fractions import Fraction
import gzip
import hashlib
import io
import json
import math
from pathlib import Path
import platform
import random
import sys
import time

WEIGHTS = tuple(map(Fraction, ("7/20", "3/10", "1/5", "3/20")))
RISKS = tuple(tuple(map(Fraction, row)) for row in (
    ("1/10", "2/5", "3/5"),
    ("11/20", "3/20", "2/5"),
    ("1/2", "9/20", "1/5"),
    ("1/4", "3/10", "7/20")))
SEEDS = tuple(2026122700 + i for i in range(16))
COUNTS = (8, 32, 128, 512, 2048)
DELTA = Fraction(1, 20)
K, M = len(RISKS), len(RISKS[0])
TRIALS = len(SEEDS) * len(COUNTS)


def write_json(path, value):
    with path.open("x", encoding="utf-8") as stream:
        json.dump(value, stream, sort_keys=True, indent=2, allow_nan=False)
        stream.write("\n")


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def scalar(value):
    return {"exact": str(value), "float": float(value)}


def policy_risk(policy, risks=RISKS, weights=WEIGHTS):
    return sum((p * row[m] for p, row, m in zip(weights, risks, policy)), Fraction(0))


def oracle(risks=RISKS, weights=WEIGHTS):
    selected = tuple(min(range(len(row)), key=lambda m: (row[m], m)) for row in risks)
    conditional = policy_risk(selected, risks, weights)
    global_risks = [sum((p * row[m] for p, row in zip(weights, risks)), Fraction(0))
                    for m in range(len(risks[0]))]
    return selected, conditional, min(global_risks), global_risks


def radius(n, delta, domains=K, experts=M):
    return math.sqrt(math.log(2 * domains * experts / float(delta)) / (2 * n))


def trial(seed, n, counts):
    means = tuple(tuple(Fraction(v, n) for v in row) for row in counts)
    selected = tuple(min(range(M), key=lambda m: (row[m], m)) for row in means)
    empirical_oracle = sum((p * min(row) for p, row in zip(WEIGHTS, means)), Fraction(0))
    empirical_global = min(sum((p * row[m] for p, row in zip(WEIGHTS, means)), Fraction(0))
                           for m in range(M))
    _, true_oracle, true_global, _ = oracle()
    actual = policy_risk(selected)
    excess = actual - true_oracle
    gap_hat = empirical_global - empirical_oracle
    error = max(abs(float(means[k][m] - RISKS[k][m])) for k in range(K) for m in range(M))
    point_e, family_e = radius(n, DELTA), radius(n, DELTA / TRIALS)
    return dict(seed=seed, independent_components_per_domain=n,
        total_components=K*n, full_information_loss_observations=K*n*M,
        sum_losses=[list(row) for row in counts],
        empirical_mean_losses=[[str(v) for v in row] for row in means],
        selected_experts=list(selected), true_risk=scalar(actual),
        conditional_oracle_risk=scalar(true_oracle), best_global_expert_risk=scalar(true_global),
        true_oracle_excess=scalar(excess), empirical_routing_gap=scalar(gap_hat),
        maximum_empirical_mean_error=error, pointwise_delta=float(DELTA),
        pointwise_radius=point_e, pointwise_oracle_excess_bound=min(1.0, 2*point_e),
        familywise_per_trial_delta=float(DELTA/TRIALS), familywise_radius=family_e,
        familywise_oracle_excess_bound=min(1.0, 2*family_e),
        pointwise_uniform_event=error <= point_e, familywise_uniform_event=error <= family_e,
        pointwise_bound_holds=float(excess) <= min(1.0, 2*point_e),
        familywise_bound_holds=float(excess) <= min(1.0, 2*family_e),
        true_router_beats_best_global=actual < true_global,
        empirical_pointwise_sufficient_condition=float(gap_hat) > 2*point_e,
        empirical_familywise_sufficient_condition=float(gap_hat) > 2*family_e)


def generate_trials(output):
    trials = []
    with (output / "raw_component_losses.csv.gz").open("xb") as binary:
        with gzip.GzipFile(filename="", fileobj=binary, mode="wb", mtime=0) as compressed:
            with io.TextIOWrapper(compressed, encoding="utf-8", newline="") as text:
                writer = csv.writer(text, lineterminator="\n")
                writer.writerow(("seed", "domain", "component_index", "loss_expert_0",
                                 "loss_expert_1", "loss_expert_2"))
                for seed in SEEDS:
                    rng = random.Random(seed)
                    prefix_counts = {n: [] for n in COUNTS}
                    for k, probabilities in enumerate(RISKS):
                        sums = [0] * M
                        for index in range(1, max(COUNTS) + 1):
                            values = [int(rng.randrange(p.denominator) < p.numerator)
                                      for p in probabilities]
                            writer.writerow((seed, k, index, *values))
                            sums = [s + value for s, value in zip(sums, values)]
                            if index in prefix_counts:
                                prefix_counts[index].append(tuple(sums))
                    trials.extend(trial(seed, n, prefix_counts[n]) for n in COUNTS)
    write_json(output / "trials.json", trials)
    return trials


def exact_counterexamples():
    p = Fraction(2, 5)
    means = (Fraction(3, 5), Fraction(2, 5))
    copies = []
    for multiplicity in (1, 4, 16, 64, 256, 1024, 10000):
        naive = min(1.0, 2*radius(multiplicity, DELTA, 1, 2))
        violation = p if float(Fraction(1, 5)) > naive else Fraction(0)
        copies.append(dict(claimed_rows=multiplicity, actual_independent_components=1,
            misleading_component_loss_vector=[0, 1], misleading_component_probability=scalar(p),
            selected_expert_on_misleading_component=0, true_excess=scalar(Fraction(1, 5)),
            naive_independence_bound=naive,
            correct_component_bound=min(1.0, 2*radius(1, DELTA, 1, 2)),
            naive_bound_violation_probability=scalar(violation), nominal_delta=float(DELTA)))
    fine = ((Fraction(0), Fraction(1)), (Fraction(1), Fraction(0)))
    weights = (Fraction(1, 2), Fraction(1, 2))
    _, fine_oracle, fine_global, _ = oracle(fine, weights)
    coarse = ((Fraction(1, 2), Fraction(1, 2)),)
    _, coarse_oracle, coarse_global, _ = oracle(coarse, (Fraction(1),))
    curve = []
    for n in range(1, 17):
        wrong = sum((Fraction(math.comb(n, j)) * p**j * (1-p)**(n-j)
                     for j in range((n+1)//2, n+1)), Fraction(0))
        curve.append(dict(n=n, wrong_expert_probability=scalar(wrong),
                          expected_selected_risk=scalar(means[1]+(means[0]-means[1])*wrong)))
    sequences = []
    for bits in ((0,), (1,), (0, 0), (0, 1), (1, 0), (1, 1)):
        vectors = [[0, 1] if b else [1, 0] for b in bits]
        j = sum(bits)
        chosen = 0 if len(bits)-j <= j else 1
        sequences.append(dict(outcomes=list(bits), loss_vectors=vectors,
                              probability=scalar(p**j*(1-p)**(len(bits)-j)),
                              selected_expert=chosen, true_risk=scalar(means[chosen])))
    return dict(schema="hepta.circuit-selection.exact-counterexamples.v1",
        pseudo_duplicates=dict(population_loss_vectors=[
            dict(vector=[0,1], probability=scalar(p)),
            dict(vector=[1,0], probability=scalar(1-p))],
            true_expert_risks=[scalar(v) for v in means], multiplicity_results=copies,
            row_aliases_add_no_independence=True),
        domain_alias=dict(latent_domains=[0,1], observable_domain_for_both="constant",
            probabilities=[str(v) for v in weights],
            fine_risk_matrix=[[str(v) for v in row] for row in fine],
            latent_oracle=scalar(fine_oracle), best_global=scalar(fine_global),
            observable_coarse_risk_matrix=[[str(v) for v in row] for row in coarse],
            observable_oracle=scalar(coarse_oracle), observable_best_global=scalar(coarse_global),
            irreversible_alias_penalty=scalar(coarse_oracle-fine_oracle)),
        finite_sample_nonmonotonicity=dict(tie_rule="lowest fixed expert index",
            population_expert_risks=[scalar(v) for v in means], exact_expectations=curve,
            all_one_and_two_component_outcomes=sequences,
            independent_n1_expected_risk=scalar(Fraction(12,25)),
            independent_n2_expected_risk=scalar(Fraction(66,125)),
            comment="Independent stationary data do not ensure monotonic finite-sample ERM risk; asymptotic consistency under the theorem remains valid."),
        cost_reversal=dict(task_risk_matrix=[["1/10","3/5"],["3/5","1/10"]],
            domain_weights=["1/2","1/2"], conditional_task_risk="1/10",
            best_global_task_risk="7/20", incremental_routing_cost="13/50",
            router_total_risk_plus_cost="9/25", global_total_risk_plus_cost="7/20",
            net_advantage="-1/100", cost_units="same normalized disutility units as task loss"),
        unobserved_domain=dict(domain_weights=["9/10","1/10"], risk_matrix=[["0","0"],["1","0"]],
            new_components_only_in_domain=0, fallback_expert_in_unobserved_domain=0,
            unobserved_probability_mass="1/10", persistent_oracle_excess="1/10"),
        distribution_shift=dict(training_risks=[["0","1"],["1","0"]],
            deployment_risks=[["1","0"],["0","1"]], frozen_selected_experts=[0,1],
            deployment_router_risk="1", deployment_best_global_risk="1/2",
            deployment_conditional_oracle_risk="0"))


def summarize(trials):
    best, ro, rg, global_risks = oracle()
    groups = []
    for n in COUNTS:
        current = [r for r in trials if r["independent_components_per_domain"] == n]
        groups.append(dict(n_per_domain=n, runs=len(current),
            mean_oracle_excess=sum(r["true_oracle_excess"]["float"] for r in current)/len(current),
            maximum_oracle_excess=max(r["true_oracle_excess"]["float"] for r in current),
            pointwise_excess_bound=current[0]["pointwise_oracle_excess_bound"],
            familywise_excess_bound=current[0]["familywise_oracle_excess_bound"],
            best_global_beaten_count=sum(r["true_router_beats_best_global"] for r in current),
            pointwise_empirical_condition_count=sum(r["empirical_pointwise_sufficient_condition"] for r in current),
            familywise_empirical_condition_count=sum(r["empirical_familywise_sufficient_condition"] for r in current)))
    reversals = []
    for seed in SEEDS:
        path = [r for r in trials if r["seed"] == seed]
        for a, b in zip(path, path[1:]):
            if Fraction(b["true_risk"]["exact"]) > Fraction(a["true_risk"]["exact"]):
                reversals.append(dict(seed=seed, from_n=a["independent_components_per_domain"],
                    to_n=b["independent_components_per_domain"], from_risk=a["true_risk"], to_risk=b["true_risk"]))
    return dict(schema="hepta.circuit-selection.synthetic-summary.v1", synthetic_only=True,
        fixed_experts_no_weight_training=True, semantic_representation_learned=False,
        real_user_count=0, native_execution=False, production_selection_authorized=False,
        conditional_oracle_policy=list(best), conditional_oracle_risk=scalar(ro),
        best_global_risk=scalar(rg), conditional_advantage=scalar(rg-ro),
        global_expert_risks=[scalar(v) for v in global_risks],
        generated_components=len(SEEDS)*K*max(COUNTS),
        generated_loss_observations=len(SEEDS)*K*max(COUNTS)*M, trials=len(trials),
        pointwise_nominal_delta=float(DELTA), familywise_delta_for_all_trials=float(DELTA),
        familywise_per_trial_delta=float(DELTA/TRIALS),
        uniform_event_failures=sum(not r["pointwise_uniform_event"] for r in trials),
        familywise_uniform_event_failures=sum(not r["familywise_uniform_event"] for r in trials),
        observed_pointwise_bound_violations=sum(not r["pointwise_bound_holds"] for r in trials),
        observed_familywise_bound_violations=sum(not r["familywise_bound_holds"] for r in trials),
        empirical_pointwise_false_improvement_claims=sum(r["empirical_pointwise_sufficient_condition"] and not r["true_router_beats_best_global"] for r in trials),
        empirical_familywise_false_improvement_claims=sum(r["empirical_familywise_sufficient_condition"] and not r["true_router_beats_best_global"] for r in trials),
        results_by_component_count=groups, realized_nonmonotone_paths=reversals,
        interpretation="Constructive checks under a declared synthetic distribution; not real-user evidence or a proof of probability coverage.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True, help="fresh result directory")
    args = parser.parse_args()
    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=False)
    source = Path(__file__).resolve()
    source_sha = sha(source)
    plan = dict(schema="hepta.circuit-selection.synthetic-plan.v1", frozen_before_sampling=True,
        experiment_identity="mac-recovery-circuit-new-20261227-v1",
        generator_source_sha256=source_sha, seeds=list(SEEDS), counts=list(COUNTS),
        domain_weights=[str(v) for v in WEIGHTS], risk_matrix=[[str(v) for v in row] for row in RISKS],
        domains=K, experts=M, tie_rule="lowest fixed expert index",
        loss="Bernoulli full-information vector per component", nominal_delta=str(DELTA),
        trials=TRIALS, familywise_per_trial_delta=str(DELTA/TRIALS),
        generator="Python random.Random, per seed; integer randrange Bernoulli draws",
        random_generator_is_not_real_user_independence_evidence=True,
        raw_loss_retention="Every maximum-prefix vector retained; all smaller fixed prefixes reconstructible.",
        no_model_training=True, no_native_execution=True, no_real_users=True,
        previous_local_experiment_was_not_run=True,
        lost_local_draft_recreated_as_new_source_not_historical_execution_evidence=True)
    write_json(output / "PLAN.json", plan)
    started, cpu_started = time.perf_counter(), time.process_time()
    utc = datetime.now(timezone.utc).isoformat()
    trials = generate_trials(output)
    write_json(output / "counterexamples.json", exact_counterexamples())
    summary = summarize(trials)
    write_json(output / "SUMMARY.json", summary)
    run = dict(schema="hepta.circuit-selection.run.v1", completed=True, started_utc=utc,
        finished_utc=datetime.now(timezone.utc).isoformat(), argv=[sys.executable, *sys.argv],
        python=platform.python_version(), platform=platform.platform(),
        wall_seconds=time.perf_counter()-started, process_cpu_seconds=time.process_time()-cpu_started,
        source_sha256=source_sha, source_unchanged=source_sha == sha(source),
        generation_not_training=True, raw_components=summary["generated_components"], trials=len(trials))
    write_json(output / "RUN.json", run)
    inventory = {p.name: dict(bytes=p.stat().st_size, sha256=sha(p))
                 for p in sorted(output.iterdir()) if p.is_file()}
    write_json(output / "ARTIFACT_INVENTORY.json",
               dict(schema="hepta.circuit-selection.inventory.v1", self_excluded=True, files=inventory))
    print(json.dumps(dict(output=str(output), oracle=summary["conditional_oracle_risk"],
        best_global=summary["best_global_risk"], observed_bound_violations=summary["observed_pointwise_bound_violations"],
        realized_nonmonotone_paths=len(summary["realized_nonmonotone_paths"]),
        wall_seconds=run["wall_seconds"]), sort_keys=True))


if __name__ == "__main__":
    main()
