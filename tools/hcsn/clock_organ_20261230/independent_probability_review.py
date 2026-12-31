"""Independent record-only arithmetic review. No model imports or sample generation."""
import argparse
from collections import defaultdict
import hashlib
import json
import math
from pathlib import Path

PROTOCOL_COMMIT = "8085f98a61193c461fbe61a5786c77d794d374f8"
TOL = 1e-10
METHODS = ("hcsn_fast", "hcsn_slow", "uniform", "hcsn_mix", "hcsn_equal",
           "ewma_fast", "ewma_slow", "ewma_mix", "ewma_equal", "unknown_bayes",
           "last", "majority")
HYPOTHESES = [(p, h) for p in (.6, .75, .9) for h in (0., .02, .1, .3)]
REVIEWED_SOURCES = {
    "model.py": "8b1412f6ad9de1c63eaf61ded07ab0e4e0d06fbb045865c326e036b47e9d49f6",
    "qualify.py": "e3dd407838a1e896f4bde7dfd46445931f116d3cad0e54b5d0711c65406bc5a3",
    "PROTOCOL_ZH.md": "6a680a19f42d73c9054124db1c353ce5cd72385be009c8533276bf7c194d5d72",
    "PRE_RUN_REVIEW_ZH.md": "dec0e896797e498baf324447165906fd7a1dd8cc896f7b51c4d73e0c0296df9b",
}


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def reject_constant(value):
    raise ValueError("nonfinite JSON constant: " + value)


def decode(raw):
    return json.loads(raw, parse_constant=reject_constant)


def sigmoid(value):
    if value >= 0:
        return 1 / (1 + math.exp(-value))
    term = math.exp(value)
    return term / (1 + term)


def mapped(value):
    return .01 + .98 * sigmoid(4 * value)


def loss(probability, observation):
    if not (math.isfinite(probability) and 0 < probability < 1):
        raise ValueError("nonfinite or boundary forecast")
    return -math.log(probability) if observation == 1 else -math.log1p(-probability)


def posterior(cumulative_losses):
    smallest = min(cumulative_losses)
    terms = [math.exp(smallest - value) for value in cumulative_losses]
    total = math.fsum(terms)
    return [term / total for term in terms]


def mix_loss(cumulative_losses):
    smallest = min(cumulative_losses)
    return smallest + math.log(len(cumulative_losses)) - math.log(
        math.fsum(math.exp(smallest - value) for value in cumulative_losses))


class Review:
    def __init__(self):
        self.check_count, self.hmm_scalar_updates = 0, 0
        self.errors, self.maximum_residual = [], {}

    def check(self, condition, label):
        self.check_count += 1
        if not condition and len(self.errors) < 1000:
            self.errors.append(label)

    def near(self, actual, expected, category, where, total=False):
        delta = abs(float(actual) - float(expected))
        limit = max(TOL, 5e-14 * max(abs(actual), abs(expected))) if total else TOL
        record = self.maximum_residual.setdefault(category, dict(value=0., where=""))
        if delta > record["value"]:
            record.update(value=delta, where=where)
        self.check(math.isfinite(delta) and delta <= limit,
                   f"{where}: {category} actual={actual} expected={expected} delta={delta}")

    def vector(self, actual, expected, category, where):
        self.check(len(actual) == len(expected), where + ": vector length")
        for index, (a, e) in enumerate(zip(actual, expected)):
            self.near(a, e, category, f"{where}[{index}]")


def blank_bins():
    return [dict(count=0, probability_parts=[], outcome=0) for _ in range(10)]


def bins_finished(bins):
    return [dict(count=b["count"], sum_probability=math.fsum(b["probability_parts"]),
                 sum_outcome=b["outcome"]) for b in bins]


def hmm_forecast(log_odds, cumulative_losses, index):
    """Reconstruct the fixed HMM bank using only recorded observations."""
    priors, predictions = [], []
    for value, (p, hazard) in zip(log_odds, HYPOTHESES):
        prior = value
        if index and hazard:
            positive = hazard + (1 - 2 * hazard) * sigmoid(value)
            prior = math.log(positive) - math.log1p(-positive)
        priors.append(prior)
        predictions.append((1 - p) + (2 * p - 1) * sigmoid(prior))
    return priors, predictions, math.fsum(
        w * p for w, p in zip(posterior(cumulative_losses), predictions))


def episode(row, review):
    spec, result, observations = row["scenario"], row["result"], row["observations"]
    n = len(observations)
    label = f"{spec['name']}/{row['pair']}/{row['mirror']}"
    review.check(n == spec["n"] == result["observations"] == len(result["transcript"]),
                 label + ": observation lengths")
    parts = {name: [] for name in METHODS}
    brier = {name: [] for name in METHODS}
    correct = {name: 0 for name in METHODS}
    bins = {name: blank_bins() for name in METHODS}
    hypothesis_parts = [[] for _ in HYPOTHESES]
    log_odds, previous, running_sum = [0.] * 12, 0., 0.
    for index, (observation, entry) in enumerate(zip(observations, result["transcript"])):
        forecast, observed = entry["forecast"], entry["observed"]
        where = f"{label}/t{index}"
        review.check(observation in (-1, 1) and observed["observation"] == observation,
                     where + ": stored observation")
        review.check(forecast["index"] == index and
                     set(forecast["core_cursors_before"].values()) == {index},
                     where + ": pre-observation frontier")
        probabilities = forecast["probabilities"]
        review.check(set(probabilities) == set(METHODS), where + ": predictor names")
        expected = dict(uniform=.5, last=mapped(previous),
                        majority=mapped(running_sum / index if index else 0.))
        for prefix, margin_field in (("hcsn", "hcsn_margins_before"),
                                     ("ewma", "ewma_scalars_before")):
            margins = forecast[margin_field]
            review.check(len(margins) == 2, where + ": old margin length")
            names = (prefix + "_fast", prefix + "_slow", "uniform")
            weights_before = posterior([math.fsum(parts[name]) for name in names])
            ps = [mapped(margins[0]), mapped(margins[1]), .5]
            review.vector(forecast[prefix + "_weights_before"], weights_before,
                          "gate_weights_before", where + "/" + prefix)
            expected.update({names[0]: ps[0], names[1]: ps[1],
                             prefix + "_equal": math.fsum(ps) / 3,
                             prefix + "_mix": math.fsum(w * p for w, p in zip(weights_before, ps))})
        prior, components, expected["unknown_bayes"] = hmm_forecast(
            log_odds, [math.fsum(values) for values in hypothesis_parts], index)
        for name in METHODS:
            p = probabilities[name]
            review.near(p, expected[name], "prequential_probability", where + "/" + name)
            value = loss(p, observation)
            review.near(observed["losses"][name], value, "recorded_step_loss", where + "/" + name)
            parts[name].append(value)
            outcome = (observation + 1) / 2
            brier[name].append((p - outcome) ** 2)
            correct[name] += (1 if p > .5 else -1) == observation
            slot = bins[name][min(9, int(10 * p))]
            slot["count"] += 1
            slot["probability_parts"].append(p)
            slot["outcome"] += outcome
        for prefix in ("hcsn", "ewma"):
            names = (prefix + "_fast", prefix + "_slow", "uniform")
            review.vector(observed[prefix + "_weights_after"],
                          posterior([math.fsum(parts[name]) for name in names]),
                          "gate_weights_after", where + "/" + prefix)
        for j, ((p, hazard), predicted) in enumerate(zip(HYPOTHESES, components)):
            hypothesis_parts[j].append(loss(predicted, observation))
            log_odds[j] = prior[j] + observation * math.log(p / (1 - p))
            review.hmm_scalar_updates += 1
        previous, running_sum = observation, running_sum + observation
    totals = {name: math.fsum(values) for name, values in parts.items()}
    brier_totals = {name: math.fsum(values) for name, values in brier.items()}
    finished_bins = {name: bins_finished(values) for name, values in bins.items()}
    for name in METHODS:
        review.near(result["losses"][name], totals[name], "episode_log_loss", label + "/" + name)
        review.near(result["brier_sum"][name], brier_totals[name], "episode_brier", label + "/" + name)
        review.check(result["next_observation_correct"][name] == correct[name], label + ": prediction count")
        for index, (actual, expected) in enumerate(zip(result["calibration_bins"][name], finished_bins[name])):
            for field in expected:
                review.near(actual[field], expected[field], "episode_calibration_bins", f"{label}/{name}/{index}/{field}")
    terminal = result["terminal"]
    components = {prefix: [totals[prefix + "_fast"], totals[prefix + "_slow"], totals["uniform"]]
                  for prefix in ("hcsn", "ewma")}
    components["unknown_bayes"] = [math.fsum(values) for values in hypothesis_parts]
    identities, regrets = {}, {}
    for prefix, values in components.items():
        method = prefix + "_mix" if prefix != "unknown_bayes" else prefix
        identities[prefix] = totals[method] - mix_loss(values)
        regrets[prefix] = totals[method] - min(values)
        review.check(abs(identities[prefix]) <= TOL, label + ": mixture identity " + prefix)
        review.check(-TOL <= regrets[prefix] <= math.log(len(values)) + TOL,
                     label + ": fixed-expert regret " + prefix)
        review.near(result["mixture_identity_residual"][prefix], identities[prefix],
                    "claimed_identity_residual", label + "/" + prefix)
        review.near(result["regret"][prefix], regrets[prefix], "claimed_regret", label + "/" + prefix)
        tp = "bayes" if prefix == "unknown_bayes" else prefix
        field = "bayes_component_losses" if prefix == "unknown_bayes" else prefix + "_expert_losses"
        review.vector(terminal[field], values, "terminal_component_losses", label + "/" + prefix)
        review.vector(terminal[tp + "_weights"], posterior(values),
                      "terminal_posterior_weights", label + "/" + prefix)
        review.near(terminal[tp + "_internal_mixture_loss"], totals[method],
                    "internal_mixture_loss", label + "/" + prefix)
    review.vector(terminal["bayes_log_odds"], log_odds, "independent_hmm_log_odds", label)
    return dict(events=n, losses=totals, brier=brier_totals, correct=correct,
                bins=finished_bins, identities=identities, regrets=regrets)


def aggregate(rows):
    events = sum(row["events"] for row in rows)
    table = {}
    for name in METHODS:
        loss_sum = math.fsum(row["losses"][name] for row in rows)
        brier_sum = math.fsum(row["brier"][name] for row in rows)
        correct = sum(row["correct"][name] for row in rows)
        bins = [dict(count=sum(row["bins"][name][i]["count"] for row in rows),
                     sum_probability=math.fsum(row["bins"][name][i]["sum_probability"] for row in rows),
                     sum_outcome=sum(row["bins"][name][i]["sum_outcome"] for row in rows)) for i in range(10)]
        table[name] = dict(episodes=len(rows), observed_events=events,
            sum_log_loss=loss_sum, sum_brier=brier_sum, next_observation_correct=correct,
            mean_log_loss_per_observation=loss_sum/events, mean_brier=brier_sum/events,
            next_observation_accuracy=correct/events, calibration_bins=bins,
            bin_absolute_calibration_error=math.fsum(abs(b["sum_probability"]-b["sum_outcome"])
                                                     for b in bins)/events)
    return table


def run(directory):
    review = Review()
    qualification_path = directory/"QUALIFICATION.json"
    qualification_raw = qualification_path.read_bytes()
    qualification = decode(qualification_raw)
    review.check(qualification["protocol_commit"] == PROTOCOL_COMMIT, "preregistered protocol commit")
    review.check(len(qualification["episode_files"]) == 24, "24 raw episode files")
    groups, paired = defaultdict(list), defaultdict(dict)
    inputs, episode_rows = {}, []
    for manifest in qualification["episode_files"]:
        name = manifest["path"]
        if Path(name).name != name:
            raise ValueError("episode file must be a direct child of the result directory")
        file_hash, lines = hashlib.sha256(), 0
        with (directory/name).open("rb") as stream:
            for raw in stream:
                file_hash.update(raw)
                row = decode(raw)
                calculated = episode(row, review)
                spec = row["scenario"]
                for group in ("all", spec["name"], spec["kind"], "N_" + str(spec["n"])):
                    groups[group].append(calculated)
                key = (spec["name"], row["pair"])
                review.check(row["mirror"] not in paired[key], f"duplicate mirror: {key}")
                paired[key][row["mirror"]] = dict(metrics=calculated,
                    observations=row["observations"], truth=row["truth_for_evaluation"],
                    nuisance_hash=row["nuisance_hash"], seed=row["seed"])
                episode_rows.append(dict(scenario=spec["name"], pair=row["pair"], mirror=row["mirror"],
                                         identities=calculated["identities"], regrets=calculated["regrets"]))
                lines += 1
        inputs[name] = dict(sha256=file_hash.hexdigest(), lines=lines)
        review.check(inputs[name]["sha256"] == manifest["sha256"] and lines == manifest["lines"],
                     name + ": raw file identity/line count")
    review.check(len(groups["all"]) == 768, "768 episodes")
    review.check(sum(row["events"] for row in groups["all"]) == 49152, "49152 recorded observations")
    review.check(len(paired) == 384, "384 mirror pairs")
    review.check(len(groups["N_32"]) == len(groups["N_96"]) == 384, "384 episodes per length")
    recomputed = {group: aggregate(rows) for group, rows in groups.items()}
    for group, table in recomputed.items():
        for method, values in table.items():
            original = qualification["tables"][group][method]
            for field, expected in values.items():
                if field == "calibration_bins":
                    for i, (a, e) in enumerate(zip(original[field], expected)):
                        for subfield in e:
                            review.near(a[subfield], e[subfield], "aggregate_bins",
                                        f"{group}/{method}/{i}/{subfield}", total=True)
                else:
                    review.near(original[field], expected, "aggregate_" + field,
                                f"{group}/{method}", total=True)
    claimed_pairs = {(p["scenario"], p["pair"]): p for p in qualification["paired_results"]}
    review.check(set(claimed_pairs) == set(paired), "pair key coverage")
    pair_results = []
    for key in sorted(paired):
        mirrors = paired[key]
        review.check(set(mirrors) == {-1, 1}, f"{key}: mirror signs")
        plus, minus = mirrors[1], mirrors[-1]
        review.check(plus["seed"] == minus["seed"] and plus["nuisance_hash"] == minus["nuisance_hash"],
                     f"{key}: shared seed/nuisance identity")
        for field in ("observations", "truth"):
            review.check(len(plus[field]) == len(minus[field]) and
                         all(a == -b for a, b in zip(plus[field], minus[field])), f"{key}: mirrored {field}")
        pair_table = aggregate([plus["metrics"], minus["metrics"]])
        means = {name: pair_table[name]["mean_log_loss_per_observation"] for name in METHODS}
        for name, value in means.items():
            review.near(claimed_pairs[key]["mean_log_loss_per_observation"][name], value,
                        "paired_mean_log_loss", f"{key}/{name}")
        for field, reference in (("hcsn_mix_minus_ewma_mix_log_loss", "ewma_mix"),
                                 ("hcsn_mix_minus_fast_log_loss", "hcsn_fast")):
            review.near(claimed_pairs[key][field], means["hcsn_mix"] - means[reference],
                        "paired_log_loss_difference", str(key))
        pair_results.append(dict(scenario=key[0], pair=key[1],
            observations=pair_table["uniform"]["observed_events"], mean_log_loss=means,
            mean_brier={name: pair_table[name]["mean_brier"] for name in METHODS},
            next_observation_accuracy={name: pair_table[name]["next_observation_accuracy"] for name in METHODS}))
    maximum_identity = {name: max(abs(row["identities"][name]) for row in episode_rows)
                        for name in ("hcsn", "ewma", "unknown_bayes")}
    maximum_regret = {name: max(row["regrets"][name] for row in episode_rows)
                      for name in maximum_identity}
    for name in maximum_identity:
        review.near(qualification["maximum_mixture_identity_residual"][name], maximum_identity[name],
                    "maximum_identity_residual", name)
        review.near(qualification["maximum_episode_regret"][name], maximum_regret[name],
                    "maximum_episode_regret", name)
    return dict(schema="hepta.clock-organ.independent-record-arithmetic.v1", passed=not review.errors,
        scope="Existing record probabilities and observations only; no project/model imports, Stem calls or new samples.",
        result_directory=str(directory), qualification_sha256=digest(qualification_raw),
        protocol_commit=qualification["protocol_commit"], reviewed_source_sha256=REVIEWED_SOURCES,
        recompute_script_sha256=digest(Path(__file__).read_bytes()),
        episode_files=inputs, episodes=len(episode_rows), mirror_pairs=len(pair_results),
        observed_events=sum(row["events"] for row in groups["all"]),
        model_forward_calls=0, new_samples_generated=0,
        independent_hmm_scalar_updates=review.hmm_scalar_updates,
        check_count=review.check_count, errors=review.errors, maximum_comparison_residual=review.maximum_residual,
        maximum_absolute_identity_residual=maximum_identity, maximum_episode_regret=maximum_regret,
        diagnostic_tolerance=TOL, aggregate_comparison="abs <= max(1e-10, 5e-14 * magnitude); fsum vs sequential totals",
        tables=recomputed, paired_results=pair_results, episode_identity_results=episode_rows,
        limitations=["Stored HCSN margins and EWMA scalar states were not regenerated; only their declared probability maps are checked.",
            "The 12 HMM predictions were reconstructed independently from the existing observations with scalar standard-library arithmetic.",
            "All strict model inputs, NPZ identities, execution counts, terminal classification and cold-replay state are covered by a separate reviewer.",
            "This does not turn finite F64 residual checks into an IEEE-wide proof, latent-accuracy guarantee or persistent weight learning."])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--results", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists():
        raise FileExistsError("independent review output already exists")
    report = run(args.results.resolve())
    with args.output.open("x") as stream:
        json.dump(report, stream, indent=2, sort_keys=True, allow_nan=False)
        stream.write("\n")
    print(json.dumps({key: report[key] for key in ("passed", "episodes", "mirror_pairs", "observed_events",
        "check_count", "maximum_absolute_identity_residual", "maximum_episode_regret", "errors")}))
    if not report["passed"]:
        raise SystemExit(1)
