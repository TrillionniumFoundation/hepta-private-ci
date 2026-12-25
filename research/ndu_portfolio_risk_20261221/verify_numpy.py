"""Independent NumPy checkpoint forwards for the pinned finite 320-leaf model."""

import argparse
import hashlib
import io
import json
from pathlib import Path

import numpy as np

from generation_graph import COSTS, FEE, nested_value, reconstructed_mass
from risk import certainty_equivalent


SOURCE_COMMIT = "6bbb200946fc62dc32f817dbdbb80099738ac5ca"
MODEL_SHA256 = "a03e34fd752d09268cf530a80f60b82b0b8708f0c124023fa389468254cd8891"
SOURCE_HASHES = {
    "data.npz": "1acfc1baaf0c969c411521ea559f0c4526ea7c4b30f273c40efb4dbaec986c47",
    "generator.npz": "5bae5f9a1dcd4b8caf0aa53beb1e92b2308a798dcd771bcf06e44d501fe833ac",
    "actor.npz": "60001b384fc77a3f03dd0178ccf31d37231353089f98b90d0b456fffa8a51c7f",
    "model.py": MODEL_SHA256,
}
GENERATOR_SHAPES = {
    "encoder.0.weight": (32, 128), "encoder.0.bias": (32,),
    "encoder.2.weight": (16, 32), "encoder.2.bias": (16,),
    "text_head.weight": (10, 16), "text_head.bias": (10,),
    "image_head.weight": (64, 16), "image_head.bias": (64,),
    "text_refiner.0.weight": (32, 90), "text_refiner.0.bias": (32,),
    "text_refiner.2.weight": (10, 32), "text_refiner.2.bias": (10,),
    "image_refiner.0.weight": (32, 90), "image_refiner.0.bias": (32,),
    "image_refiner.2.weight": (64, 32), "image_refiner.2.bias": (64,),
}
ACTOR_SHAPES = {
    "standard_weight": (96, 3), "standard_bias": (3,), "mean": (96,),
    "scale": (96,), "weight": (96, 3), "bias": (3,),
}
CRITIC_SHAPES = {
    "network.0.weight": (32, 128), "network.0.bias": (32,),
    "network.2.weight": (1, 32), "network.2.bias": (1,),
}
CORE_METRICS = ("stochastic_ce0", "stochastic_ce5", "greedy_ce0", "greedy_ce5", "stochastic_quality")
TOLERANCE = 5e-12


def read_payload(path, hashes):
    payload = Path(path).read_bytes()
    hashes[str(Path(path))] = hashlib.sha256(payload).hexdigest()
    return payload


def decode_npz(payload):
    try:
        with np.load(io.BytesIO(payload), allow_pickle=False) as archive:
            if len(archive.files) != len(set(archive.files)):
                raise ValueError("Duplicate NPZ keys")
            return {name: archive[name] for name in archive.files}
    except Exception as error:
        raise ValueError("Unreadable numeric NPZ checkpoint") from error


def validate_arrays(arrays, shapes, description):
    if set(arrays) != set(shapes):
        raise ValueError(f"{description} keys do not match the pinned schema")
    converted = {}
    for name, shape in shapes.items():
        value = np.asarray(arrays[name])
        if value.shape != shape or value.dtype.kind != "f" or not np.isfinite(value).all():
            raise ValueError(f"Invalid {description} array: {name}")
        converted[name] = np.array(value, dtype=np.float64, copy=True)
    return converted


def validate_data(data):
    if set(data) != {"x", "target", "label", "id"}:
        raise ValueError("Data keys must be x, target, label, id")
    observed = np.asarray(data["x"])
    if observed.ndim != 2 or observed.shape[1] != 128 or not len(observed):
        raise ValueError("Expected nonempty observed inputs [N,128]")
    count = len(observed)
    result = validate_arrays(
        {name: data[name] for name in ("x", "target")},
        {"x": (count, 128), "target": (count, 64)}, "data",
    )
    if np.any((result["target"] < 0) | (result["target"] > 1)):
        raise ValueError("Digit targets must lie in [0,1]")
    for name in ("label", "id"):
        value = np.asarray(data[name])
        if value.shape != (count,) or value.dtype.kind not in "iu":
            raise ValueError(f"Invalid integer input: {name}")
        if np.any(value < 0) or np.any(value > np.iinfo(np.int64).max):
            raise ValueError(f"Out-of-range integer input: {name}")
        result[name] = value.astype(np.int64, copy=True)
    if np.any(result["label"] >= 10) or len(np.unique(result["id"])) != count:
        raise ValueError("Invalid digit label or duplicated input id")
    return result


def sigmoid(values):
    values = np.asarray(values, dtype=np.float64)
    result = np.empty_like(values)
    positive = values >= 0
    result[positive] = 1 / (1 + np.exp(-values[positive]))
    exponential = np.exp(values[~positive])
    result[~positive] = exponential / (1 + exponential)
    return result


def softmax(scores):
    scores = np.asarray(scores, dtype=np.float64)
    if np.isnan(scores).any() or np.isposinf(scores).any() or not np.isfinite(scores).any(axis=-1).all():
        raise ValueError("Softmax requires at least one finite legal score per row")
    weights = np.exp(scores - np.max(scores, axis=-1, keepdims=True))
    return weights / weights.sum(axis=-1, keepdims=True)


class NumpyModel:
    def __init__(self, generator, actor):
        self.generator = validate_arrays(generator, GENERATOR_SHAPES, "generator")
        self.actor = validate_arrays(actor, ACTOR_SHAPES, "actor")
        if np.any(self.actor["scale"] < 1e-3):
            raise ValueError("Actor scale is below the pinned coordinate floor")
        weight = self.actor["standard_weight"] / self.actor["scale"][:, None]
        bias = self.actor["standard_bias"] - self.actor["mean"] @ weight
        for name, expected in (("weight", weight), ("bias", bias)):
            if not np.allclose(self.actor[name], expected, rtol=0, atol=TOLERANCE):
                raise ValueError(f"Inconsistent redundant actor array: {name}")

    def linear(self, name, values):
        return values @ self.generator[name + ".weight"].T + self.generator[name + ".bias"]

    def mlp(self, name, values):
        return self.linear(name + ".2", np.tanh(self.linear(name + ".0", values)))

    @staticmethod
    def context(hidden, tokens, images):
        expanded = hidden.reshape((len(hidden),) + (1,) * (tokens.ndim - 1) + (16,))
        return np.concatenate(
            (np.broadcast_to(expanded, tokens.shape + (16,)), np.eye(10)[tokens], images), axis=-1
        )

    @staticmethod
    def features(context, probabilities, tokens, used, spent):
        flags = np.array((*used, (18000 - spent) / 18000), dtype=np.float64)
        selected = np.take_along_axis(probabilities, tokens[..., None], axis=-1)
        ordered = np.sort(probabilities, axis=-1)
        confidence = np.stack((ordered[..., -1], ordered[..., -1] - ordered[..., -2]), axis=-1)
        return np.concatenate(
            (context, np.broadcast_to(flags, tokens.shape + (3,)), selected, confidence), axis=-1
        )

    def actions(self, features, legal):
        scores = ((features - self.actor["mean"]) / self.actor["scale"]) @ self.actor["standard_weight"]
        scores = scores + self.actor["standard_bias"]
        return softmax(np.where(np.asarray(legal, dtype=bool), scores, -np.inf))

    def tree(self, inputs):
        if inputs.dtype != np.float64 or inputs.ndim != 2 or inputs.shape[1] != 128:
            raise ValueError("Expected float64 inputs [N,128]")
        if not len(inputs) or not np.isfinite(inputs).all():
            raise ValueError("Observed inputs must be finite and nonempty")
        count = len(inputs)
        hidden = np.tanh(self.mlp("encoder", inputs))
        text_logits = self.linear("text_head", hidden)
        image_logits = self.linear("image_head", hidden)
        token0 = np.broadcast_to(np.arange(10), (count, 10))
        token1 = np.broadcast_to(np.arange(10), (count, 10, 10))
        initial = softmax(text_logits)
        image0 = np.broadcast_to(sigmoid(image_logits)[:, None, :], (count, 10, 64))
        context0 = self.context(hidden, token0, image0)
        after_text = softmax(text_logits[:, None, :] + self.mlp("text_refiner", context0))
        image_i = sigmoid(image_logits[:, None, :] + self.mlp("image_refiner", context0))
        context_i = self.context(hidden, token0, image_i)
        after_image_text = softmax(text_logits[:, None, :] + self.mlp("text_refiner", context_i))
        context_t = self.context(
            hidden, token1, np.broadcast_to(image0[:, :, None, :], (count, 10, 10, 64))
        )
        image_ti = sigmoid(image_logits[:, None, None, :] + self.mlp("image_refiner", context_t))
        features0 = self.features(
            context0, np.broadcast_to(initial[:, None, :], (count, 10, 10)), token0, (0, 0), 5792
        )
        features_t = self.features(
            context_t, np.broadcast_to(after_text[:, :, None, :], (count, 10, 10, 10)),
            token1, (1, 0), 5792 + 288 + 3200,
        )
        features_i = self.features(
            context_i, np.broadcast_to(initial[:, None, :], (count, 10, 10)), token0,
            (0, 1), 5792 + 288 + 4928,
        )
        return dict(
            p0=initial, pt=after_text, pit=after_image_text,
            a0=self.actions(features0, (1, 1, 1)), at=self.actions(features_t, (1, 0, 1)),
            ai=self.actions(features_i, (1, 1, 0)), image0=image0, image_i=image_i,
            image_ti=image_ti, token0=token0, token1=token1,
        )

    @staticmethod
    def quality(law, targets, labels):
        def terminal_quality(images, tokens):
            clean = targets.reshape((len(targets),) + (1,) * (images.ndim - 2) + (64,))
            weights = 1 + 3 * clean
            error = np.sum((images - clean) ** 2 * weights, axis=-1) / weights.sum(axis=-1)
            correct = tokens == labels.reshape((len(labels),) + (1,) * (tokens.ndim - 1))
            return correct.astype(np.float64) * (1 - error)
        parts = (
            terminal_quality(law["image0"], law["token0"]),
            terminal_quality(law["image0"][:, :, None, :], law["token1"]),
            terminal_quality(law["image_ti"], law["token1"]),
            terminal_quality(law["image_i"], law["token0"]),
            terminal_quality(law["image_i"][:, :, None, :], law["token1"]),
        )
        return np.concatenate([part.reshape(len(targets), -1) for part in parts], axis=-1)


def critic_output(critic, inputs):
    hidden = np.tanh(inputs @ critic["network.0.weight"].T + critic["network.0.bias"])
    logits = (hidden @ critic["network.2.weight"].T + critic["network.2.bias"]).reshape(-1)
    return -0.07248 + 1.07248 * sigmoid(logits)


def evaluate(model, data, critic=None):
    data = validate_data(data)
    if isinstance(critic, dict):
        critic = validate_arrays(critic, CRITIC_SHAPES, "critic")
    elif critic is not None and (not np.isscalar(critic) or not np.isfinite(critic)):
        raise ValueError("Invalid fixed initial critic value")
    totals = {name: [] for name in (*CORE_METRICS, "critic_gap")}
    nested_errors = {f"{mode}_ce{gamma}": 0.0 for mode in ("stochastic", "greedy") for gamma in (0, 5)}
    mass_error = 0.0
    for start in range(0, len(data["x"]), 32):
        inputs, targets, labels = (data[name][start:start + 32] for name in ("x", "target", "label"))
        law = model.tree(inputs)
        quality = model.quality(law, targets, labels)
        reward = quality - FEE * COSTS
        for mode in ("stochastic", "greedy"):
            mass = reconstructed_mass(law, mode)
            mass_error = max(mass_error, float(np.max(np.abs(mass.sum(-1) - 1))))
            for gamma in (0, 5):
                name = f"{mode}_ce{gamma}"
                flat = certainty_equivalent(mass, reward, gamma)
                nested = nested_value(law, quality, mode, gamma)
                if not np.isfinite(flat).all() or not np.isfinite(nested).all():
                    raise ValueError("Nonfinite utility")
                nested_errors[name] = max(nested_errors[name], float(np.max(np.abs(flat - nested))))
                totals[name].append(flat)
            if mode == "stochastic":
                totals["stochastic_quality"].append((mass * quality).sum(-1))
                if critic is not None:
                    estimate = critic_output(critic, inputs) if isinstance(critic, dict) else np.full(len(inputs), critic)
                    lower = estimate - (mass * np.expm1(-5 * (reward - estimate[:, None]))).sum(-1) / 5
                    totals["critic_gap"].append(totals["stochastic_ce5"][-1] - lower)
    metrics = {name: float(np.concatenate(values).mean()) if values else None for name, values in totals.items()}
    if any(value is not None and not np.isfinite(value) for value in metrics.values()):
        raise ValueError("Nonfinite aggregate metric")
    return dict(metrics=metrics, flat_nested_max_absolute_error=nested_errors, mass_sum_max_absolute_error=mass_error)


def load_source(source):
    source = Path(source)
    hashes = {}
    manifest = json.loads(read_payload(source / "INPUT_MANIFEST.json", hashes))
    if manifest.get("source_commit") != SOURCE_COMMIT:
        raise ValueError("Source commit is not the pinned model commit")
    payloads = {}
    for name, expected in SOURCE_HASHES.items():
        payload = read_payload(source / name, hashes)
        record = manifest["files"][name]
        if hashes[str(source / name)] != expected or record["sha256"] != expected or record["bytes"] != len(payload):
            raise ValueError(f"Pinned source identity mismatch: {name}")
        payloads[name] = payload
    data = validate_data(decode_npz(payloads["data.npz"]))
    model = NumpyModel(decode_npz(payloads["generator.npz"]), decode_npz(payloads["actor.npz"]))
    return data, model, dict(source=str(source), source_commit=SOURCE_COMMIT, model_sha256=MODEL_SHA256, file_sha256=hashes)


def compare_metrics(computed, recorded):
    comparisons = {}
    for name in (*CORE_METRICS, "critic_gap"):
        if name == "critic_gap" and recorded.get(name) is None:
            continue
        reference = recorded.get(name)
        if isinstance(reference, bool) or not isinstance(reference, (int, float)) or not np.isfinite(reference):
            raise ValueError(f"Missing or nonfinite recorded metric: {name}")
        actual = computed.get(name)
        error = abs(actual - reference) if actual is not None and np.isfinite(actual) else None
        comparisons[name] = dict(recorded=reference, numpy=actual, absolute_error=error,
                                 passed=error is not None and error <= TOLERANCE)
    return comparisons


def verify_training(label, training, data, initial_model, initial_evaluation):
    training = Path(training)
    hashes = {}
    result = json.loads(read_payload(training / "RESULT.json", hashes))
    if result.get("completed") is not True or result.get("training_inputs") != len(data["x"]):
        raise ValueError("Incomplete cohort or different input count")
    if result.get("schema") == "hepta.ndu.selected-risk-training.v1":
        seeds, arms = result["seeds"], ["dense", "selected"]
        if result.get("batch_seeds", seeds) != seeds or result.get("arms", arms) != arms:
            raise ValueError("Conflicting selected-cohort declarations")
    else:
        seeds, arms = result["batch_seeds"], result["arms"]
    if not seeds or not arms or len(set(seeds)) != len(seeds) or len(set(arms)) != len(arms):
        raise ValueError("Empty or duplicate cohort definitions")
    if any(type(seed) is not int or seed < 0 for seed in seeds):
        raise ValueError("Invalid cohort seed")
    if any(not isinstance(arm, str) or not arm or not all(character.isalnum() or character == "_" for character in arm) for arm in arms):
        raise ValueError("Invalid cohort arm")
    expected = {(seed, arm) for seed in seeds for arm in arms}
    observed = [(fit["seed"], fit["arm"]) for fit in result["fits"]]
    if len(observed) != len(expected) or set(observed) != expected:
        raise ValueError("Missing or duplicated cohort fit")
    records = []
    for fit in result["fits"]:
        prefix = f'{fit["seed"]}_{fit["arm"]}'
        paths = {kind: training / f"{prefix}_{kind}.npz" for kind in ("generator", "actor")}
        arrays = {kind: decode_npz(read_payload(path, hashes)) for kind, path in paths.items()}
        model = NumpyModel(arrays["generator"], arrays["actor"])
        for name in ("mean", "scale"):
            if not np.array_equal(model.actor[name], initial_model.actor[name]):
                raise ValueError("Checkpoint changed the fixed actor coordinates")
        critic_path = training / f"{prefix}_critic.npz"
        critic = decode_npz(read_payload(critic_path, hashes)) if critic_path.is_file() else None
        evaluated = evaluate(model, data, critic)
        initial_comparison = compare_metrics(initial_evaluation["metrics"], fit["initial"])
        final_comparison = compare_metrics(evaluated["metrics"], fit["final"])
        critic_status = ("verified" if final_comparison["critic_gap"]["passed"] else "failed_or_missing") if "critic_gap" in final_comparison else "not_recorded"
        diagnostics_passed = max(evaluated["flat_nested_max_absolute_error"].values()) <= TOLERANCE and evaluated["mass_sum_max_absolute_error"] <= TOLERANCE
        passed = diagnostics_passed and all(item["passed"] for item in (*initial_comparison.values(), *final_comparison.values()))
        records.append(dict(seed=fit["seed"], arm=fit["arm"], passed=passed, critic_status=critic_status,
                            initial_comparison=initial_comparison, final_comparison=final_comparison,
                            **evaluated))
    errors = [item["absolute_error"] for record in records
              for comparison in ("initial_comparison", "final_comparison")
              for item in record[comparison].values() if item["absolute_error"] is not None]
    return dict(label=label, training=str(training), passed=all(record["passed"] for record in records),
                fit_count=len(records), max_metric_absolute_error=max(errors, default=0.0),
                file_sha256=hashes, records=records)


def verify(source, training_specs):
    data, initial_model, source_identity = load_source(source)
    initial_value = float(-0.07248 + 1.07248 * sigmoid(np.array(-1.0)))
    initial_evaluation = evaluate(initial_model, data, initial_value)
    cohorts = []
    labels = set()
    for specification in training_specs:
        label, separator, training = specification.partition("=")
        if not separator or not label or not training or label in labels:
            raise ValueError("Training arguments require unique nonempty label=PATH entries")
        labels.add(label)
        cohorts.append(verify_training(label, training, data, initial_model, initial_evaluation))
    if not cohorts:
        raise ValueError("At least one training cohort is required")
    evaluations = [initial_evaluation] + [record for cohort in cohorts for record in cohort["records"]]
    nested_error = max(max(evaluation["flat_nested_max_absolute_error"].values()) for evaluation in evaluations)
    mass_error = max(evaluation["mass_sum_max_absolute_error"] for evaluation in evaluations)
    local_hashes = {name: hashlib.sha256((Path(__file__).parent / name).read_bytes()).hexdigest()
                    for name in ("verify_numpy.py", "generation_graph.py", "risk.py")}
    return dict(
        schema="hepta.ndu.numpy-forward-verification.v1",
        passed=all(cohort["passed"] for cohort in cohorts) and max(nested_error, mass_error) <= TOLERANCE,
        backend="NumPy float64, forward-only; no Torch import or training reproduction",
        evaluation="same frozen training inputs; no holdout or generalization claim",
        shared_helpers=["generation_graph.reconstructed_mass", "generation_graph.nested_value", "risk.certainty_equivalent"],
        unverified=["optimizer states, updates, RNG and gradients", "intermediate calibration checkpoints", "variance diagnostics"],
        initial_critic="constant output implied by zero final weight and bias -1; initial hidden parameters not verified",
        tolerance=TOLERANCE, numpy_version=np.__version__, inputs=len(data["x"]),
        fit_count=sum(cohort["fit_count"] for cohort in cohorts),
        max_metric_absolute_error=max(cohort["max_metric_absolute_error"] for cohort in cohorts),
        flat_nested_max_absolute_error=nested_error, mass_sum_max_absolute_error=mass_error,
        source_identity=source_identity, evaluator_file_sha256=local_hashes,
        initial_evaluation=initial_evaluation, cohorts=cohorts,
    )


def main(arguments=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--training", action="append", required=True, metavar="LABEL=PATH")
    parser.add_argument("--output", type=Path, help="Create a new JSON file exclusively; omit for stdout")
    options = parser.parse_args(arguments)
    if options.output is not None and options.output.exists():
        raise FileExistsError("Refusing to overwrite verification output")
    report = verify(options.source, options.training)
    serialized = json.dumps(report, indent=2, allow_nan=False) + "\n"
    if options.output is None:
        print(serialized, end="")
    else:
        with options.output.open("x", encoding="utf-8") as output:
            output.write(serialized)
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
