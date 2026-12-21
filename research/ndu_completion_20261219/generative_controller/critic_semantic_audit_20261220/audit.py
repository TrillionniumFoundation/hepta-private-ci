"""Audit original critics and all frozen decisions against retained real outputs.

No fitting, policy selection, model call, or network access occurs here. Sealed
labels are already published and revealed; this is retrospective diagnostics.
"""
import argparse
import csv
from decimal import Decimal, localcontext
from fractions import Fraction as F
import hashlib
import json
import math
from pathlib import Path
import platform
import sys
import tarfile
import time

HERE = Path(__file__).resolve().parent
CONTROL = HERE.parent
BASE = CONTROL.parent
sys.path.insert(0, str(CONTROL))
from critic_data import SPLITS, admit  # noqa: E402
from critic_inference import decide, dot, features  # noqa: E402
from freeze_decisions import select_action  # noqa: E402
from score_decisions import ce, text_metrics  # noqa: E402

METRICS = ("legacy_byte_edit_quality", "missing_character_accuracy")
RATES = (F(0), F(1, 256), F(1, 64))
VARIANTS = ("cleaned", "known_projected")


def need(condition, message):
    if not condition:
        raise ValueError(message)


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def load(path, identities):
    raw = path.read_bytes()
    identities[str(path.relative_to(BASE))] = {"bytes": len(raw), "sha256": digest(raw)}
    return json.loads(raw)


def write(path, value):
    path.write_text(json.dumps(value, indent=2, sort_keys=True, allow_nan=False) + "\n")


def csv_write(path, rows):
    need(rows, "empty result table")
    with path.open("x", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def mean(values):
    return math.fsum(values) / len(values)


def independent_metrics(candidate, target, damaged):
    """Full edit matrix, independently of the historical rolling-row scorer."""
    need(target.isascii() and len(target) == len(damaged), "target domain")
    known = [i for i, c in enumerate(damaged) if i % 2 == 0 or c.isspace()]
    missing = [i for i in range(len(damaged)) if i not in known]
    need(all(target[i] == damaged[i] for i in known), "known character identity")
    left, right = candidate.encode(), target.encode()
    matrix = [[0] * (len(right) + 1) for _ in range(len(left) + 1)]
    for i in range(len(left) + 1):
        matrix[i][0] = i
    for j in range(len(right) + 1):
        matrix[0][j] = j
    for i in range(1, len(left) + 1):
        for j in range(1, len(right) + 1):
            matrix[i][j] = min(matrix[i - 1][j] + 1, matrix[i][j - 1] + 1,
                               matrix[i - 1][j - 1] + (left[i - 1] != right[j - 1]))
    padded = (candidate + "_" * len(damaged))[:len(damaged)]
    return {
        "legacy_byte_edit_quality": F(1) - F(matrix[-1][-1], max(1, len(left), len(right))) if len(left) <= 63 else F(0),
        "missing_character_accuracy": F(sum(padded[i] == target[i] for i in missing), len(missing)) if missing else F(1),
        "known_character_accuracy": F(sum(padded[i] == target[i] for i in known), len(known)),
        "exact": candidate == target,
    }


def independent_ce(qualities, costs, eta):
    """Direct 90-digit exponentials; compare with anchored historical 80-digit CE."""
    with localcontext() as ctx:
        ctx.prec = 90
        rewards = [q - eta * c for q, c in zip(qualities, costs)]
        moments = [(-Decimal(r.numerator) / Decimal(r.denominator)).exp() for r in rewards]
        result = -(sum(moments) / len(moments)).ln()
        need(abs(result - Decimal(ce(qualities, costs, eta))) <= Decimal("1e-16"), "independent CE disagreement")
        return float(result)


def originals(archive, identities):
    raw = archive.read_bytes()
    identities["original_critic_archive"] = {"bytes": len(raw), "sha256": digest(raw)}
    original_archive = load(CONTROL / "actual_retention_v1/PACKAGE_VERIFICATION.json", identities)
    need((len(raw), digest(raw)) == (original_archive["bytes"], original_archive["sha256"]), "original archive identity")
    retained = load(CONTROL / "actual_retention_v1/PACKAGE_MANIFEST.json", identities)
    with tarfile.open(archive) as tf:
        names = [m.name for m in tf.getmembers()]
        need(len(names) == len(set(names)) and all(m.isfile() for m in tf.getmembers()), "archive member types")
        need(set(names) == {r["path"] for r in retained["files"]} | {"PACKAGE_MANIFEST.json"}, "archive coverage")
        for row in retained["files"]:
            data = tf.extractfile(row["path"]).read()
            need((len(data), digest(data)) == (row["bytes"], row["sha256"]), "original member identity: " + row["path"])
        def item(name):
            return json.loads(tf.extractfile(name).read())
        suite = item("actual_fit_v1/CRITICS.json")
        decisions = item("actual_decisions_v1/TEST_DECISIONS.json")
        weights_fixed = item("actual_fit_v1/CRITICS_FIXED_BEFORE_TEST_SCORING.json")
        decisions_fixed = item("actual_decisions_v1/TEST_DECISIONS_FIXED_BEFORE_SCORING.json")
        need(weights_fixed["critic_sha256"] == decisions_fixed["critics_sha256"], "critic marker identity")
        need(digest(tf.extractfile("actual_fit_v1/CRITICS.json").read()) == weights_fixed["critic_sha256"], "critic bytes")
        need(digest(tf.extractfile("actual_decisions_v1/TEST_DECISIONS.json").read()) == decisions_fixed["decisions_sha256"], "decision bytes")
        for name, sha in suite["source_sha256"].items():
            need(digest((CONTROL / name).read_bytes()) == sha, "critic source changed: " + name)
    need(len(suite["candidates"]) == 36 and len(suite["selected"]) == 12, "critic family coverage")
    need(len(decisions["policies"]) == 23, "frozen policy coverage")
    return suite, decisions


def inspect_predictions(suite, samples, groups):
    rows, primary_cases = [], []
    selected = {s["candidate"] for s in suite["selected"].values()}
    primary = suite["selected"]["ndu/known_projected/eta_1_256"]["candidate"]
    for key, candidate in sorted(suite["candidates"].items()):
        eta, variant, method = F(candidate["eta"]), candidate["variant"], candidate["method"]
        predicted, observed, chosen = {}, {}, {}
        for index, sample in samples.items():
            d = decide(sample["features"], sample["initial_tokens"], candidate["heads"], method, float(eta))
            chosen[index] = d["action"]
            for action, value_key in (("initial", "stop_value"), ("refine", "refine_value")):
                reward = sample[variant, action][METRICS[0]] - (eta * sample["refine_tokens"] if action == "refine" else 0)
                value = d[value_key]
                predicted[index, action] = math.exp(value) if method == "ndu" else value
                observed[index, action] = math.exp(-float(reward)) if method == "ndu" else float(reward)
            if key == primary:
                primary_cases.append({"packet_index": index, "participant": sample["participant"], "split": sample["split"],
                    "action": d["action"], "predicted_log_moment_advantage": d["refine_advantage"],
                    "observed_legacy_refine_gain": float(sample[variant, "refine"][METRICS[0]] - sample[variant, "initial"][METRICS[0]]),
                    "observed_missing_refine_gain": float(sample[variant, "refine"][METRICS[1]] - sample[variant, "initial"][METRICS[1]]),
                    "incremental_token_utility_cost": float(eta * sample["refine_tokens"]),
                    "predicted_initial_moment": predicted[index, "initial"], "observed_initial_moment": observed[index, "initial"],
                    "predicted_refine_moment": predicted[index, "refine"], "observed_refine_moment": observed[index, "refine"]})
        for group, indices in groups.items():
            for action, head in (("initial", "stop"), ("refine", "refine")):
                truth = [observed[i, action] for i in indices]
                pred = [predicted[i, action] for i in indices]
                constant = mean([observed[i, action] for i in SPLITS["train"]])
                row = {"candidate": key, "selected": key in selected, "method": method, "variant": variant,
                       "eta": str(eta), "group": group, "n": len(indices), "action": action,
                       "prediction_mean": mean(pred), "observed_mean": mean(truth),
                       "residual_mean": mean([y - p for y, p in zip(truth, pred)]),
                       "rmse": math.sqrt(mean([(y - p) ** 2 for y, p in zip(truth, pred)])),
                       "train_constant_rmse": math.sqrt(mean([(y - constant) ** 2 for y in truth])),
                       "poisson_deviance": mean([2 * (p - y + y * math.log(y / p)) for y, p in zip(truth, pred)]) if method == "ndu" else "",
                       "selected_refinements": sum(chosen[i] == "refine" for i in indices),
                       "prediction_clipped": sum(abs(dot(samples[i]["features"], candidate["heads"][head]["weights"]) -
                           (math.log(predicted[i, action]) if method == "ndu" else predicted[i, action])) > 1e-12 for i in indices)}
                rows.append(row)
    return rows, primary_cases


def paired_opportunities(samples, groups):
    rows = []
    for variant in VARIANTS:
        for metric in METRICS:
            for eta in RATES:
                for group, indices in groups.items():
                    initial = [samples[i][variant, "initial"][metric] for i in indices]
                    refine = [samples[i][variant, "refine"][metric] for i in indices]
                    cost0 = [samples[i]["initial_tokens"] for i in indices]
                    cost1 = [samples[i]["initial_tokens"] + samples[i]["refine_tokens"] for i in indices]
                    gain = [r - q - eta * samples[i]["refine_tokens"] for i, q, r in zip(indices, initial, refine)]
                    envelope = [max(q - eta * c0, r - eta * c1) for q, r, c0, c1 in zip(initial, refine, cost0, cost1)]
                    stop_ce = independent_ce(initial, cost0, eta)
                    rows.append({"variant": variant, "metric": metric, "eta": str(eta), "group": group, "n": len(indices),
                                 "initial_mean_quality": float(sum(initial) / len(initial)),
                                 "refine_mean_quality": float(sum(refine) / len(refine)),
                                 "positive_realized_net_refine_gain": sum(x > 0 for x in gain),
                                 "equal_realized_net_refine_gain": sum(x == 0 for x in gain),
                                 "negative_realized_net_refine_gain": sum(x < 0 for x in gain),
                                 "initial_ce": stop_ce, "refine_ce": independent_ce(refine, cost1, eta),
                                 "hindsight_envelope_ce": independent_ce(envelope, [0] * len(indices), F(0)),
                                 "hindsight_gain_over_initial": independent_ce(envelope, [0] * len(indices), F(0)) - stop_ce})
    return rows


def inspect_fit_structure(suite, samples):
    """Check intercept stationarity, not a new fit or an error-bound estimate."""
    rows = []
    for key, candidate in sorted(suite["candidates"].items()):
        eta, variant, method = F(candidate["eta"]), candidate["variant"], candidate["method"]
        for action, head in (("initial", "stop"), ("refine", "refine")):
            weights = candidate["heads"][head]["weights"]
            residuals = []
            for i in SPLITS["train"]:
                reward = samples[i][variant, action][METRICS[0]] - (eta * samples[i]["refine_tokens"] if action == "refine" else 0)
                raw = dot(samples[i]["features"], weights)
                predicted = math.exp(raw) if method == "ndu" else raw
                observed = math.exp(-float(reward)) if method == "ndu" else float(reward)
                residuals.append(predicted - observed)
            penalty = float(F(candidate["regularization"])) * weights[0]
            discrepancy = mean(residuals) + penalty
            need(abs(discrepancy) <= 1e-9, "intercept stationarity disagreement")
            rows.append({"candidate": key, "action": action, "mean_raw_prediction_minus_observation": mean(residuals),
                         "negative_lambda_times_intercept": -penalty, "stationarity_residual": discrepancy})
    return {"all_original_heads": rows,
            "constant_training_feature_coordinates": [j for j in range(7) if len({samples[i]["features"][j] for i in SPLITS["train"]}) == 1],
            "original_calibration_selection": suite["selected"],
            "interpretation": "Penalizing the intercept does not enforce empirical moment calibration. Equal policy decisions leave predictive calibration unidentified by policy-value selection.",
            "new_critic_fitted": False}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--originals", type=Path, default=HERE / "original_critic_artifacts.tar.xz")
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=False)
    start, cpu = time.perf_counter(), time.process_time()
    identities = {}
    try:
        suite, frozen = originals(args.originals, identities)
        runtime = BASE / "continuation_runtime/generative_text_cohort_v1"
        values = {k: load(runtime / name, identities) for k, name in (("inputs", "INPUTS.json"), ("outputs", "OUTPUTS.json"),
                  ("runtime", "RUN_MANIFEST.json"), ("fixed", "PREDICTIONS_FIXED_BEFORE_SCORING.json"))}
        packets, indexed = admit(**values, output_sha=digest((runtime / "OUTPUTS.json").read_bytes()))
        for name, key in (("INPUTS.json", "inputs"), ("OUTPUTS.json", "outputs"), ("RUN_MANIFEST.json", "runtime")):
            need(digest((runtime / name).read_bytes()) == suite["input_artifacts"][key]["sha256"], "fitting input identity")
        selection = load(CONTROL / "new_cohort/runtime_v2/selection/SELECTION_MANIFEST.json", identities)
        labels, samples, quality_rows = {}, {}, []
        for split, indices in SPLITS.items():
            name = "TARGETS_" + split + ".json"
            path = BASE / "conditional_bridge_20261219/reproduction/scoring_only" / name
            raw = path.read_bytes()
            expected = next(a for a in selection["artifacts"] if a["name"] == "scoring_only/" + name)
            need((len(raw), digest(raw)) == (expected["bytes"], expected["sha256"]), "label identity")
            label = load(path, identities)
            need(label["experimental_split"] == split and len(label["packets"]) == 32, "label split")
            labels.update({r["packet_index"]: r for r in label["packets"]})
            need({r["packet_index"] for r in label["packets"]} == indices, "label coverage")
        need(len(labels) == 96, "unique full cohort")
        metric_checks = 0
        for i, target in sorted(labels.items()):
            split = next(s for s, indices in SPLITS.items() if i in indices)
            initial, refined = indexed[i, "initial"], indexed[i, "refine"]
            sample = {"participant": target["participant_id"], "split": split,
                      "features": features(packets[i]["damaged_text"], initial),
                      "initial_tokens": initial["output_token_count"], "refine_tokens": refined["output_token_count"]}
            for variant in VARIANTS:
                for action, output in (("initial", initial), ("refine", refined)):
                    measured = independent_metrics(output[variant], target["target_text"], packets[i]["damaged_text"])
                    historical = text_metrics(output[variant], target["target_text"], packets[i]["damaged_text"])
                    need(all(measured[k] == (historical[k] if k == "exact" else F(historical[k])) for k in measured), "metric disagreement")
                    metric_checks += 1
                    sample[variant, action] = measured
                    quality_rows.append({"packet_index": i, "split": split, "participant": sample["participant"], "variant": variant,
                                         "action": action, **{k: str(v) if isinstance(v, F) else v for k, v in measured.items()},
                                         "initial_output_tokens": sample["initial_tokens"], "refine_output_tokens": sample["refine_tokens"]})
            samples[i] = sample
        groups = {"all": list(samples), **{k: sorted(v) for k, v in SPLITS.items()},
                  **{p: [i for i, s in samples.items() if s["participant"] == p] for p in sorted({s["participant"] for s in samples.values()})}}
        prediction_rows, primary_cases = inspect_predictions(suite, samples, groups)
        fit_structure = inspect_fit_structure(suite, samples)
        opportunities = paired_opportunities(samples, groups)
        policy_rows, decision_checks = [], 0
        test_groups = {k: ids for k, ids in groups.items() if set(ids) <= SPLITS["sealed_test"]}
        for name, policy in sorted(frozen["policies"].items()):
            measured, costs = {}, {}
            need({r["packet_index"] for r in policy["rows"]} == SPLITS["sealed_test"] and len(policy["rows"]) == 32, "frozen policy coverage")
            for row in policy["rows"]:
                i, action, variant = row["packet_index"], row["selected_action"], policy["variant"]
                need(row["damaged_text"] == packets[i]["damaged_text"], "decision input")
                if policy["kind"] in ("ndu", "expected_value"):
                    candidate = suite["candidates"][policy["candidate"]]
                    need(policy["candidate"] == suite["selected"][name]["candidate"], "selected candidate identity")
                    d = decide(samples[i]["features"], samples[i]["initial_tokens"], candidate["heads"], candidate["method"], float(F(candidate["eta"])))
                    need(d == row["decision"] and action == d["action"], "critic frozen action mismatch")
                elif name.startswith("rule/"):
                    need(action == select_action(name.split("/")[1], indexed[i, "initial"], packets[i]["damaged_text"]), "rule frozen action mismatch")
                else:
                    need(action == ("copy" if name == "input_copy" else name.split("/")[0].replace("always_", "")), "fixed baseline action")
                text = packets[i]["damaged_text"] if action == "copy" else indexed[i, action][variant]
                need(row["selected_text"] == text and digest(text.encode()) == row["selected_text_sha256"], "frozen selected text")
                tokens = 0 if action == "copy" else samples[i]["initial_tokens"] + (samples[i]["refine_tokens"] if action == "refine" else 0)
                need(tokens == row["trace_cost"]["output_token_count"], "prefix token identity")
                measured[i] = independent_metrics(text, labels[i]["target_text"], packets[i]["damaged_text"])
                costs[i] = tokens
                decision_checks += 1
            for group, indices in test_groups.items():
                for metric in METRICS:
                    for eta in RATES:
                        q = [measured[i][metric] for i in indices]
                        policy_rows.append({"policy": name, "group": group, "n": len(indices), "metric": metric, "eta": str(eta),
                            "mean_quality": float(sum(q) / len(q)), "exact_captions": sum(measured[i]["exact"] for i in indices),
                            "output_tokens": sum(costs[i] for i in indices), "ce": independent_ce(q, [costs[i] for i in indices], eta)})
        for name, rows in (("CRITIC_GROUPS.csv", prediction_rows), ("PAIRED_OPPORTUNITIES.csv", opportunities),
                           ("PRIMARY_CASES.csv", primary_cases), ("CASE_QUALITY.csv", quality_rows), ("FROZEN_POLICY_GROUPS.csv", policy_rows)):
            csv_write(args.out / name, rows)
        write(args.out / "FIT_STRUCTURE.json", fit_structure)
        summary = {"schema": "hepta.ndu.retrospective-critic-semantic-audit-results.v1", "source_commit": "5030a5af",
                   "new_model_calls": 0, "retrained": False, "policies_modified": False, "independent_new_test": False,
                   "original_candidates": len(suite["candidates"]), "selected_families": len(suite["selected"]),
                   "frozen_policies": len(frozen["policies"]), "frozen_decisions_verified": decision_checks,
                   "independent_output_metrics_checked": metric_checks, "actual_retained_calls": len(indexed),
                   "intercept_stationarity_checks": len(fit_structure["all_original_heads"]),
                   "groups": {k: len(v) for k, v in groups.items()}, "actual_batch_cost": frozen["actual_batch"],
                   "primary_candidate": suite["selected"]["ndu/known_projected/eta_1_256"]["candidate"],
                   "primary_predictions": [r for r in prediction_rows if r["candidate"] == suite["selected"]["ndu/known_projected/eta_1_256"]["candidate"]],
                   "primary_opportunities": [r for r in opportunities if r["variant"] == "known_projected" and r["eta"] == "1/256"],
                   "sampled_conditional_law_identified": False, "hindsight_envelope_is_deployable": False,
                   "scope": "Retrospective diagnostics on already revealed 96-caption development data; prefix replay; no foundation-model quality or multimodal claim.",
                   "source_license": "CC BY-NC 4.0; see ../DATA_ATTRIBUTION.md", "input_identities": identities,
                   "analysis_source_sha256": digest(Path(__file__).read_bytes()), "protocol_sha256": digest((HERE / "PROTOCOL.json").read_bytes()),
                   "python": platform.python_version(), "wall_seconds": time.perf_counter() - start, "cpu_seconds": time.process_time() - cpu}
        write(args.out / "SUMMARY.json", summary)
        write(args.out / "OUTPUT_MANIFEST.json", {p.name: {"bytes": p.stat().st_size, "sha256": digest(p.read_bytes())} for p in sorted(args.out.iterdir())})
        print(json.dumps({"completed": True, "contexts": 96, "frozen_decisions_verified": decision_checks, "out": str(args.out)}))
    except Exception as error:
        write(args.out / "FAILURE.json", {"type": type(error).__name__, "message": str(error), "input_identities": identities})
        raise


if __name__ == "__main__":
    main()
