"""Run the predeclared small residual-circuit experiment once."""
import hashlib
import json
from pathlib import Path
import time

import run_experiment as primary
import numpy as np

ROOT = Path(__file__).resolve().parent
LAMBDA = 4.0
SENDER_MARGIN = 0.05
THRESHOLDS = (0.0, 0.05, 0.10, 0.20)
MESSAGE_COST = 0.0025
WIDTH = 240


def margin(scores):
    largest = np.partition(scores, -2, axis=-1)[..., -2:]
    return np.max(largest, axis=-1) - np.min(largest, axis=-1)


def messages(features, local_heads):
    scores = np.stack([features @ head for head in local_heads], axis=1)
    margins = margin(scores)
    top = np.argmax(scores, axis=-1)
    bank = np.zeros_like(scores)
    confidence = np.minimum(1.0, margins) * (margins >= SENDER_MARGIN)
    bank[np.arange(len(features))[:, None], np.arange(4)[None, :], top] = confidence
    return bank, margins


def wire(bank, margins, edges, mode):
    allowed = np.zeros((len(bank), 4), dtype=bool)
    if mode == "dense_budget":
        chosen = np.argsort(-margins, axis=1, kind="stable")[:, :2]
        allowed[np.arange(len(bank))[:, None], chosen] = True
    elif edges:
        allowed[:, list(edges)] = True
    output = (bank * allowed[:, :, None]).reshape(len(bank), WIDTH)
    assert np.max(message_counts(output), initial=0) <= 2
    return output


def message_counts(features):
    return np.count_nonzero(np.any(features.reshape(len(features), 4, 60) != 0, axis=2), axis=1)


def decide(base_scores, wire_features, receiver, threshold):
    candidate = base_scores + wire_features @ receiver
    counts = message_counts(wire_features)
    used = (counts > 0) & (margin(candidate) >= threshold)
    return np.where(used[:, None], candidate, base_scores), counts, used


def summary(scores, labels, counts, used):
    prediction = np.argmax(scores, axis=1)
    accuracy = float(np.mean(prediction == labels))
    return {
        "n": len(labels), "correct": int(np.sum(prediction == labels)), "accuracy": accuracy,
        "mse": float(np.mean((scores - np.eye(60)[labels])**2)),
        "mean_messages": float(np.mean(counts)), "maximum_messages": int(np.max(counts, initial=0)),
        "receiver_use_rate": float(np.mean(used)), "fallback_rate": float(np.mean(~used)),
        "utility": accuracy - MESSAGE_COST * float(np.mean(counts)),
    }


def public(model):
    return {key: value for key, value in model.items() if key != "receiver"}


def main():
    start = time.perf_counter_ns()
    fixture = ROOT / "massive_fixture.npz"
    provenance = json.loads((ROOT / "fixture_provenance.json").read_text())
    assert hashlib.sha256(fixture.read_bytes()).hexdigest() == provenance["fixture_sha256"]
    with np.load(fixture, allow_pickle=False) as archive:
        data = {key: archive[key] for key in archive.files}
    train = np.flatnonzero((data["split"] == 0) & (data["support"] != 0))
    dev = np.flatnonzero(data["split"] == 1)
    test = np.flatnonzero((data["split"] == 2) & ~data["repeated"])
    assert (len(train), len(dev), len(test)) == (114, 472, 2318)

    def observations(indices):
        return np.column_stack([
            np.rint(data["features_int8"][indices].astype(float) / 31 * primary.Q24).astype(np.int64),
            np.full(len(indices), primary.Q24, dtype=np.int64)])

    train_q = observations(train)
    train_x, dev_x = train_q / primary.Q24, observations(dev) / primary.Q24
    train_y = np.eye(60)[data["labels"][train]]
    yq = np.rint(train_y * primary.Q24).astype(np.int64)
    gram, rhs = primary.exact_moments(train_q, yq)
    base = primary.solve(gram, rhs)
    shards = [np.flatnonzero(data["language"][train] == j) for j in range(4)]
    local_heads = [primary.solve(*primary.exact_moments(train_q[part], yq[part])) for part in shards]
    train_base, dev_base = train_x @ base, dev_x @ base
    train_residual = train_y - train_base
    train_bank, train_margins = messages(train_x, local_heads)
    dev_bank, dev_margins = messages(dev_x, local_heads)
    base_preparation_ns = time.perf_counter_ns() - start
    fits = []

    def fit(edges, mode):
        edges = tuple(sorted(edges))
        tick = time.perf_counter_ns()
        train_z = wire(train_bank, train_margins, edges, mode)
        matrix = train_z.T @ train_z + LAMBDA * np.eye(WIDTH)
        right = train_z.T @ train_residual
        receiver = np.linalg.solve(matrix, right)
        objective = float(np.sum((train_residual - train_z @ receiver)**2) + LAMBDA * np.sum(receiver**2))
        assert objective <= float(np.sum(train_residual**2)) + 1e-10
        equation_error = float(np.max(abs(matrix @ receiver - right)) / max(1.0, float(np.max(abs(right)))))
        fit_ns = time.perf_counter_ns() - tick
        tick = time.perf_counter_ns()
        dev_z = wire(dev_bank, dev_margins, edges, mode)
        trials = []
        for threshold in THRESHOLDS:
            scores, counts, used = decide(dev_base, dev_z, receiver, threshold)
            trials.append({"threshold": threshold, **summary(scores, data["labels"][dev], counts, used)})
        chosen = min(range(len(trials)), key=lambda j: (-trials[j]["utility"], trials[j]["threshold"]))
        model = {
            "edges": list(edges), "mode": mode, "receiver": receiver,
            "receiver_sha256": hashlib.sha256(receiver.astype("<f8").tobytes()).hexdigest(),
            "threshold": THRESHOLDS[chosen], "dev": trials[chosen], "dev_trials": trials,
            "training_residual_objective": objective, "normal_equation_error": equation_error,
            "active_training_columns": int(np.count_nonzero(np.any(train_z != 0, axis=0))),
            "fit_elapsed_ns": fit_ns, "calibration_elapsed_ns": time.perf_counter_ns() - tick,
        }
        fits.append(public(model))
        return model

    empty_scores = summary(dev_base, data["labels"][dev], np.zeros(len(dev), dtype=int), np.zeros(len(dev), dtype=bool))
    empty = {
        "edges": [], "mode": "static", "receiver": np.zeros((WIDTH, 60)), "threshold": 0.0,
        "receiver_sha256": hashlib.sha256(np.zeros((WIDTH, 60), dtype="<f8").tobytes()).hexdigest(),
        "dev": empty_scores,
    }
    growth = empty
    rounds = []
    for number in range(2):
        candidates = [fit(growth["edges"] + [j], "static") for j in range(4) if j not in growth["edges"]]
        best = min(candidates, key=lambda item: (-item["dev"]["utility"], item["edges"]))
        change = best["dev"]["utility"] - growth["dev"]["utility"]
        accepted = change >= 1 / len(dev)
        rounds.append({"round": number + 1, "chosen_edges": best["edges"], "utility_gain": change,
                       "acceptance_threshold": 1 / len(dev), "accepted": accepted})
        if not accepted:
            break
        growth = best

    dense = fit([0, 1, 2, 3], "dense_budget")
    random_edges = np.random.default_rng(41).choice(4, 2, replace=False).tolist()
    random_graph = fit(random_edges, "static")
    chosen = {"base": empty, "growth": growth, "dense_budget": dense, "random_edges": random_graph}
    calibration = {
        "scope": "development-only selection, frozen before test metric computation",
        "protocol_sha256": hashlib.sha256((ROOT / "CIRCUIT_PROTOCOL.md").read_bytes()).hexdigest(),
        "fixture_sha256": provenance["fixture_sha256"],
        "chosen": {key: public(model) for key, model in chosen.items()}, "rounds": rounds, "fits": fits,
    }
    out = ROOT / "results"
    primary.save(out / "circuit_calibration.json", calibration)
    decision_manifest = {
        name: {key: model[key] for key in ("edges", "mode", "threshold", "receiver_sha256")}
        for name, model in chosen.items()
    }
    decision_digest = primary.digest(decision_manifest)

    # No subsequent model selection occurs. Test data is scored in this final stage only.
    evaluation_start = time.perf_counter_ns()
    test_x = observations(test) / primary.Q24
    test_base = test_x @ base
    test_bank, test_margins = messages(test_x, local_heads)
    test_truth = data["labels"][test]
    configurations = {name: (model, wire(test_bank, test_margins, model["edges"], model["mode"]))
                      for name, model in chosen.items()}
    shuffled = configurations["growth"][1].reshape(len(test), 4, 60).copy()
    random = np.random.default_rng(73)
    for sender in growth["edges"]:
        shuffled[:, sender] = shuffled[random.permutation(len(test)), sender]
    configurations["growth_shuffled_messages"] = (growth, shuffled.reshape(len(test), WIDTH))
    dense_z = configurations["dense_budget"][1]
    configurations["dense_shuffled_messages"] = (
        dense, dense_z[np.random.default_rng(73).permutation(len(test))])

    evaluated, predictions = {}, {}
    for name, (model, features) in configurations.items():
        scores, counts, used = decide(test_base, features, model["receiver"], model["threshold"])
        assert np.max(counts, initial=0) <= 2
        predicted = np.argmax(scores, axis=1)
        predictions[name] = predicted
        measured = summary(scores, test_truth, counts, used)
        measured["prediction_sha256"] = hashlib.sha256(predicted.astype("<i8").tobytes()).hexdigest()
        measured["language"] = {
            str(locale): summary(scores[mask], test_truth[mask], counts[mask], used[mask])
            for j, locale in enumerate(data["locales"])
            if np.any(mask := data["language"][test] == j)
        }
        evaluated[name] = measured
    evaluation_ns = time.perf_counter_ns() - evaluation_start

    model_path = out / "circuit_models.npz"
    np.savez_compressed(model_path, base=base, local_heads=np.stack(local_heads),
                        growth_receiver=growth["receiver"], dense_receiver=dense["receiver"],
                        random_receiver=random_graph["receiver"],
                        test_source_id=data["source_id"][test], test_language=data["language"][test],
                        test_truth=test_truth, **{"prediction_" + name: value for name, value in predictions.items()})
    report = {
        "scope": "executed offline residual-circuit experiment; fixed public observations",
        "protocol_sha256": calibration["protocol_sha256"], "fixture_sha256": provenance["fixture_sha256"],
        "runner_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "calibration_sha256": hashlib.sha256((out / "circuit_calibration.json").read_bytes()).hexdigest(),
        "model_artifact_sha256": hashlib.sha256(model_path.read_bytes()).hexdigest(),
        "frozen_decisions_sha256": decision_digest, "decision_manifest": decision_manifest,
        "counts": {"train": len(train), "dev": len(dev), "test": len(test)},
        "lambda": LAMBDA, "sender_margin": SENDER_MARGIN, "cost_per_message": MESSAGE_COST,
        "message_budget": 2, "allocated_receiver_parameters": WIDTH * 60,
        "effective_capacity_note": "dense can use four distinct blocks; static graphs at most two",
        "growth_rounds": rounds, "calibration_fit_count": len(fits),
        "calibration_fit_ns": sum(item["fit_elapsed_ns"] for item in fits),
        "threshold_selection_ns": sum(item["calibration_elapsed_ns"] for item in fits),
        "base_preparation_ns": base_preparation_ns, "test_evaluation_ns": evaluation_ns,
        "total_process_elapsed_ns": time.perf_counter_ns() - start, "test": evaluated,
    }
    primary.save(out / "circuit_growth.json", report)
    print(json.dumps({"growth_edges": growth["edges"], "test": {
        name: {key: values[key] for key in ("correct", "n", "accuracy", "mean_messages", "fallback_rate")}
        for name, values in evaluated.items()}}))


if __name__ == "__main__":
    main()
