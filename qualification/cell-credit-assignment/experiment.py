"""Frozen synthetic candidate-credit study; no production or RSI authority."""

import argparse
from dataclasses import asdict
import hashlib
import json
from pathlib import Path
import platform
import time

import numpy as np

from scorer import Candidate, Observation, fit


ENVIRONMENTS = ("aligned", "context_reversal", "hidden")
SEEDS = (17041, 17053, 17077, 17093, 17107, 17123,
         17137, 17159, 17167, 17183, 17203, 17209)
TRAIN_ROWS, CONFIRMATION_ROWS, RIDGE, ALPHA = 512, 8192, 1.0, 0.05
ARMS = (("parent", None, False), ("raw_positional", "positional", False),
        ("symmetrized_positional", "positional", True),
        ("shared_linear", "shared_linear", False),
        ("shared_context", "shared_context", False),
        ("monolithic_context", "monolithic_context", False))


def encoded(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":"),
                       allow_nan=False) + "\n").encode()


def sha(data):
    return hashlib.sha256(data).hexdigest()


def write_json(path, value):
    data = encoded(value)
    with path.open("xb") as stream:
        stream.write(data)
    return sha(data)


def clock():
    return time.perf_counter(), time.process_time()


def elapsed(start):
    now = clock()
    return {"wall_seconds": now[0] - start[0], "cpu_seconds": now[1] - start[1]}


def protocol_manifest():
    root = Path(__file__).resolve().parent
    names = ("experiment.py", "scorer.py", "test_scorer.py", "PROTOCOL.md")
    return {
        "schema": "hepta.candidate-credit-protocol.v1",
        "source_sha256": {name: sha((root / name).read_bytes()) for name in names},
        "environments": list(ENVIRONMENTS), "seeds": list(SEEDS),
        "training_rows": TRAIN_ROWS, "confirmation_rows": CONFIRMATION_ROWS,
        "ridge": RIDGE, "familywise_alpha": ALPHA,
        "formal_contrast": "shared_context minus symmetrized_positional success",
        "registered_conditions": len(ENVIRONMENTS) * len(SEEDS),
    }


def generate(seed, environment, phase, count):
    """Purpose streams: features, identities, logging, latent, outcomes.

    Phase zero generates only the logged candidate's training outcome. Phase
    one generates simulated potential outcomes for frozen-policy evaluation.
    """
    if environment not in ENVIRONMENTS or phase not in (0, 1):
        raise ValueError("unregistered generation condition")
    streams = [np.random.default_rng(child) for child in np.random.SeedSequence(
        [seed, ENVIRONMENTS.index(environment), phase]).spawn(5)]
    risk = streams[0].random((count, 2))
    context = streams[0].integers(0, 3, size=count)
    random_ids = streams[1].integers(0, 2**64, size=(count, 2), dtype=np.uint64)
    identities = np.array([f"{int(item):016x}" for item in random_ids.flat]).reshape(count, 2)
    if np.any(identities[:, 0] == identities[:, 1]):
        raise RuntimeError("physical candidate identity collision")
    probability = risk.copy()
    latent_flip = np.zeros(count, dtype=np.bool_)
    if environment == "context_reversal":
        probability[context == 1] = 1.0 - risk[context == 1]
        probability[context == 2] = 0.25 + 0.5 * risk[context == 2]
    elif environment == "hidden":
        latent_flip = streams[3].integers(0, 2, size=count).astype(np.bool_)
        probability = np.where(latent_flip[:, None], 1.0 - risk, risk)
    visible_probability = (np.full_like(risk, 0.5) if environment == "hidden"
                           else probability.copy())
    batch = {"risk": risk, "context": context, "identities": identities,
             "visible_probability": visible_probability, "latent_flip": latent_flip}
    if phase == 0:
        chosen = streams[2].integers(0, 2, size=count)
        batch["chosen"] = chosen
        batch["failure"] = (streams[4].random(count)
                            < probability[np.arange(count), chosen]).astype(np.float64)
    else:
        batch["failure"] = (streams[4].random((count, 2)) < probability).astype(np.bool_)
    return batch


def observations(batch, environment, seed):
    result = []
    for index, context in enumerate(batch["context"]):
        pair = tuple(Candidate(str(identity), float(risk)) for identity, risk in zip(
            batch["identities"][index], batch["risk"][index], strict=True))
        result.append(Observation(f"{environment}:{seed}:train:{index}", int(context),
                                  pair, pair[int(batch["chosen"][index])].identity,
                                  float(batch["failure"][index]), 0.5))
    return result


def fit_monolithic(rows):
    """Independent augmented least-squares solution of the six-feature model."""
    matrix = np.zeros((len(rows), 6), dtype=np.float64)
    target = np.array([row.failure for row in rows], dtype=np.float64)
    for index, row in enumerate(rows):
        chosen = next(item for item in row.candidates if item.identity == row.chosen)
        matrix[index, row.context] = chosen.risk
        matrix[index, 3 + row.context] = 1.0
    prior = np.array([1.0, 1.0, 1.0, 0.0, 0.0, 0.0])
    augmented = np.vstack((matrix, np.sqrt(RIDGE) * np.eye(6)))
    augmented_target = np.concatenate((target, np.sqrt(RIDGE) * prior))
    weights = np.linalg.lstsq(augmented, augmented_target, rcond=None)[0][None, :]
    if not np.isfinite(weights).all():
        raise ValueError("nonfinite monolithic fit")
    return {"mode": "shared_context", "weights": weights, "observations": len(rows),
            "observed_rows_per_head": [len(rows)], "fitted_coefficients": 6}


def batch_scores(model, context, risk, symmetrize=False):
    if model is None:
        return risk.copy()
    weights = model["weights"]
    if model["mode"] == "positional":
        indicator = (context[:, None] == np.arange(3)).astype(np.float64)
        features = np.column_stack((risk, risk[:, 0] - risk[:, 1], indicator,
                                    np.ones(len(context))))
        values = features @ weights.T
        if symmetrize:
            reversed_features = np.column_stack((risk[:, ::-1], risk[:, 1] - risk[:, 0],
                                                 indicator, np.ones(len(context))))
            values = (values + (reversed_features @ weights.T)[:, ::-1]) / 2.0
    elif model["mode"] == "shared_linear":
        values = risk * weights[0, 0] + weights[0, 1]
    elif model["mode"] == "shared_context":
        values = risk * weights[0, context, None] + weights[0, 3 + context, None]
    else:
        raise ValueError("unknown model")
    if not np.isfinite(values).all():
        raise ValueError("nonfinite batch scores")
    return values


def decisions(identities, values):
    return ((values[:, 1] < values[:, 0]) | ((values[:, 1] == values[:, 0])
            & (identities[:, 1] < identities[:, 0]))).astype(np.int64)


def prepare_case(output, environment, seed):
    start = clock()
    root = output / environment / str(seed)
    root.mkdir(parents=True, exist_ok=False)
    rows = observations(generate(seed, environment, 0, TRAIN_ROWS), environment, seed)
    log = b"".join(encoded(asdict(row)) for row in rows)
    with (root / "training.jsonl").open("xb") as stream:
        stream.write(log)
    models, fits = {}, {}
    for mode in ("positional", "shared_linear", "shared_context", "monolithic_context"):
        fit_start = clock()
        models[mode] = (fit_monolithic(rows) if mode == "monolithic_context"
                        else fit(rows, mode, ridge=RIDGE))
        fits[mode] = elapsed(fit_start)
    difference = float(np.max(np.abs(models["shared_context"]["weights"]
                                     - models["monolithic_context"]["weights"])))
    if difference >= 1e-11 or np.shares_memory(models["shared_context"]["weights"],
                                              models["monolithic_context"]["weights"]):
        raise RuntimeError("independent same-hypothesis fit check failed")
    records = {}
    for name, model in models.items():
        model["weights"].setflags(write=False)
        records[name] = dict(model, weights=model["weights"].tolist(),
                             weights_f64le_sha256=sha(model["weights"].astype("<f8").tobytes()),
                             fit_cost=fits[name])
    frozen = {"environment": environment, "seed": seed, "training_sha256": sha(log),
              "training_rows": len(rows), "models": records,
              "shared_monolithic_max_weight_difference": difference,
              "preparation_cost": elapsed(start)}
    freeze_hash = write_json(root / "MODEL_FREEZE.json", frozen)
    return {"root": root, "environment": environment, "seed": seed,
            "models": models, "freeze": frozen, "freeze_sha256": freeze_hash}


def evaluate_case(case):
    start = clock()
    batch = generate(case["seed"], case["environment"], 1, CONFIRMATION_ROWS)
    archive = case["root"] / "confirmation.npz"
    with archive.open("xb") as stream:
        np.savez_compressed(stream, **batch)
    indices = np.arange(CONFIRMATION_ROWS)
    results, successes, choices = {}, {}, {}
    for name, model_name, symmetric in ARMS:
        arm_start = clock()
        model = case["models"].get(model_name)
        scores = batch_scores(model, batch["context"], batch["risk"], symmetric)
        choice = decisions(batch["identities"], scores)
        reversed_scores = batch_scores(model, batch["context"], batch["risk"][:, ::-1], symmetric)
        reversed_choice = decisions(batch["identities"][:, ::-1], reversed_scores)
        violations = int(np.sum(choice != 1 - reversed_choice))
        success = ~batch["failure"][indices, choice]
        regret = (batch["visible_probability"][indices, choice]
                  - batch["visible_probability"].min(axis=1))
        successes[name], choices[name] = success, choice
        results[name] = {"successes": int(np.sum(success)), "rows": CONFIRMATION_ROWS,
                         "success_rate": float(np.mean(success)),
                         "swap_decision_violations": violations,
                         "swap_violation_rate": violations / CONFIRMATION_ROWS,
                         "swap_score_max_abs_difference": float(np.max(np.abs(
                             scores - reversed_scores[:, ::-1]))),
                         "mean_visible_expected_regret": float(np.mean(regret)),
                         "fitted_coefficients": 0 if model is None else model["fitted_coefficients"],
                         "fit_reference": model_name, "evaluation_cost": elapsed(arm_start)}
    mismatches = int(np.sum(choices["shared_context"] != choices["monolithic_context"]))
    if mismatches:
        raise RuntimeError("same-hypothesis control produced different physical actions")
    delta = successes["shared_context"].astype(np.int8) - successes["symmetrized_positional"].astype(np.int8)
    radius = float(np.sqrt(2 * np.log(len(ENVIRONMENTS) * len(SEEDS) / ALPHA) / CONFIRMATION_ROWS))
    estimate = float(np.mean(delta))
    result = {"environment": case["environment"], "seed": case["seed"],
              "model_freeze_sha256": case["freeze_sha256"],
              "training_sha256": case["freeze"]["training_sha256"],
              "confirmation_sha256": sha(archive.read_bytes()), "arms": results,
              "shared_monolithic_action_mismatches": mismatches,
              "formal_contrast": {"success_difference": estimate, "paired_sum": int(delta.sum()),
                                  "hoeffding_radius": radius, "simultaneous_lower_bound": estimate - radius,
                                  "positive_lower_bound": estimate - radius > 0},
              "evaluation_cost": elapsed(start)}
    write_json(case["root"] / "RESULT.json", result)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--protocol-only", action="store_true")
    parser.add_argument("--frozen-manifest", type=Path)
    args = parser.parse_args()
    manifest = protocol_manifest()
    if not args.protocol_only:
        if args.frozen_manifest is None:
            parser.error("execution requires --frozen-manifest from a prior protocol-only run")
        if json.loads(args.frozen_manifest.read_text()) != manifest:
            parser.error("current source or protocol differs from the frozen manifest")
    start = clock()
    args.output.mkdir(parents=True, exist_ok=False)
    manifest_hash = write_json(args.output / "PROTOCOL_MANIFEST.json", manifest)
    if args.protocol_only:
        print(json.dumps({"status": "protocol_only", "manifest_sha256": manifest_hash,
                          "training_generated": False, "confirmation_generated": False}))
        return
    cases = [prepare_case(args.output, environment, seed)
             for environment in ENVIRONMENTS for seed in SEEDS]
    write_json(args.output / "ALL_MODELS_FROZEN.json", {
        "protocol_manifest_sha256": manifest_hash,
        "cases": [{"environment": case["environment"], "seed": case["seed"],
                   "model_freeze_sha256": case["freeze_sha256"]} for case in cases]})
    results = [evaluate_case(case) for case in cases]
    summary = {"schema": "hepta.candidate-credit-results.v1",
               "protocol_manifest_sha256": manifest_hash, "cases": results,
               "python": platform.python_version(), "numpy": np.__version__,
               "run_cost": elapsed(start), "general_rsi_demonstrated": False,
               "production_adoption": False, "independent_real_world_sources": 0,
               "parameter_or_full_cost_matched": False}
    write_json(args.output / "SUMMARY.json", summary)
    print(json.dumps({"status": "completed", "conditions": len(results),
                      "positive_lower_bounds": sum(row["formal_contrast"]["positive_lower_bound"]
                                                   for row in results)}))


if __name__ == "__main__":
    main()
