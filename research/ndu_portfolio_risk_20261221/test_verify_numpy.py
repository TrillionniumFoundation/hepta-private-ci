import contextlib
import hashlib
import io
import json
import math
from pathlib import Path
import unittest
from unittest.mock import mock_open, patch

import numpy as np

import verify_numpy as evaluator


def fixture(seed=17, count=2, zero=False):
    random = np.random.default_rng(seed)
    generator = {
        name: np.zeros(shape) if zero else random.normal(0, 0.025, shape)
        for name, shape in evaluator.GENERATOR_SHAPES.items()
    }
    actor = {
        "standard_weight": np.zeros((96, 3)) if zero else random.normal(0, 0.025, (96, 3)),
        "standard_bias": np.zeros(3) if zero else random.normal(0, 0.04, 3),
        "mean": np.zeros(96) if zero else random.normal(0, 0.02, 96),
        "scale": np.ones(96) if zero else random.uniform(0.3, 1.3, 96),
    }
    actor["weight"] = actor["standard_weight"] / actor["scale"][:, None]
    actor["bias"] = actor["standard_bias"] - actor["mean"] @ actor["weight"]
    data = {
        "x": random.uniform(0, 1, (count, 128)),
        "target": np.zeros((count, 64)) if zero else random.uniform(0, 1, (count, 64)),
        "label": (np.arange(count, dtype=np.int64) * 3 + 1) % 10,
        "id": np.arange(count, dtype=np.int64),
    }
    critic = {name: random.normal(0, 0.02, shape) for name, shape in evaluator.CRITIC_SHAPES.items()}
    return generator, actor, data, critic


def npz_payload(arrays):
    stream = io.BytesIO()
    np.savez_compressed(stream, **arrays)
    return stream.getvalue()


def scalar_reference(generator, actor, observed, target, label, greedy):
    def linear(name, values):
        return generator[name + ".weight"] @ values + generator[name + ".bias"]

    def network(name, values):
        return linear(name + ".2", np.tanh(linear(name + ".0", values)))

    def probability(scores):
        maximum = max(scores)
        weights = [math.exp(float(score) - maximum) for score in scores]
        return np.array(weights) / math.fsum(weights)

    def image(logits):
        return np.array([1 / (1 + math.exp(-float(value))) for value in logits])

    def actions(context, probabilities, token, used, spent, legal):
        ordered = sorted(probabilities)
        features = np.concatenate((
            context, [*used, (18000 - spent) / 18000], [probabilities[token]],
            [ordered[-1], ordered[-1] - ordered[-2]],
        ))
        scores = ((features - actor["mean"]) / actor["scale"]) @ actor["standard_weight"] + actor["standard_bias"]
        legal_indices = [index for index, permitted in enumerate(legal) if permitted]
        probabilities = np.zeros(3)
        probabilities[legal_indices] = probability(scores[legal_indices])
        if greedy:
            probabilities = np.eye(3)[int(np.argmax(probabilities))]
        return probabilities

    def quality(image_value, token):
        if token != label:
            return 0.0
        weights = 1 + 3 * target
        return 1 - math.fsum(float(weight * error ** 2) for weight, error in zip(weights, image_value - target)) / math.fsum(weights)

    hidden = np.tanh(network("encoder", observed))
    text_logits = linear("text_head", hidden)
    image_logits = linear("image_head", hidden)
    initial = probability(text_logits)
    image0 = image(image_logits)
    masses = {name: [] for name in ("STOP", "T", "TI", "I", "IT")}
    qualities = {name: [] for name in masses}
    for initial_token in range(10):
        context0 = np.concatenate((hidden, np.eye(10)[initial_token], image0))
        after_text = probability(text_logits + network("text_refiner", context0))
        image_i = image(image_logits + network("image_refiner", context0))
        context_i = np.concatenate((hidden, np.eye(10)[initial_token], image_i))
        after_image_text = probability(text_logits + network("text_refiner", context_i))
        first_action = actions(context0, initial, initial_token, (0, 0), 5792, (1, 1, 1))
        image_action = actions(context_i, initial, initial_token, (0, 1), 11008, (1, 1, 0))
        masses["STOP"].append(initial[initial_token] * first_action[0])
        qualities["STOP"].append(quality(image0, initial_token))
        masses["I"].append(initial[initial_token] * first_action[2] * image_action[0])
        qualities["I"].append(quality(image_i, initial_token))
        for refined_token in range(10):
            context_t = np.concatenate((hidden, np.eye(10)[refined_token], image0))
            text_action = actions(context_t, after_text, refined_token, (1, 0), 9280, (1, 0, 1))
            image_ti = image(image_logits + network("image_refiner", context_t))
            text_mass = initial[initial_token] * first_action[1] * after_text[refined_token]
            masses["T"].append(text_mass * text_action[0])
            masses["TI"].append(text_mass * text_action[2])
            masses["IT"].append(initial[initial_token] * first_action[2] * image_action[1] * after_image_text[refined_token])
            qualities["T"].append(quality(image0, refined_token))
            qualities["TI"].append(quality(image_ti, refined_token))
            qualities["IT"].append(quality(image_i, refined_token))
    return np.concatenate(list(masses.values())), np.concatenate(list(qualities.values()))


class NumpyCheckpointTests(unittest.TestCase):
    def test_zero_weights_match_analytic_route_utilities_and_greedy_ties(self):
        generator, actor, data, critic = fixture(zero=True)
        model = evaluator.NumpyModel(generator, actor)
        law = model.tree(data["x"])
        mass = evaluator.reconstructed_mass(law, "stochastic")
        route_probabilities = np.array([1 / 3, 1 / 6, 1 / 6, 1 / 6, 1 / 6])
        widths = (10, 100, 100, 10, 100)
        expected_mass = np.concatenate([
            np.full(width, probability / width)
            for width, probability in zip(widths, route_probabilities)
        ])
        np.testing.assert_allclose(mass, np.broadcast_to(expected_mass, mass.shape), atol=2e-15, rtol=0)
        np.testing.assert_array_equal(law["at"][..., 1], 0)
        np.testing.assert_array_equal(law["ai"][..., 2], 0)
        report = evaluator.evaluate(model, data)
        costs = np.array([6080, 9568, 14496, 11296, 14496], dtype=np.float64)
        quality_factor = 0.9 + 0.1 * math.exp(-5 * 0.75)
        expected_ce0 = 0.075 - 5e-6 * float(route_probabilities @ costs)
        expected_ce5 = -math.log(quality_factor * float(route_probabilities @ np.exp(5 * 5e-6 * costs))) / 5
        self.assertAlmostEqual(report["metrics"]["stochastic_quality"], 0.075, places=14)
        self.assertAlmostEqual(report["metrics"]["stochastic_ce0"], expected_ce0, places=14)
        self.assertAlmostEqual(report["metrics"]["stochastic_ce5"], expected_ce5, places=14)
        self.assertAlmostEqual(report["metrics"]["greedy_ce0"], 0.075 - 5e-6 * 6080, places=14)
        self.assertAlmostEqual(report["metrics"]["greedy_ce5"], -math.log(quality_factor) / 5 - 5e-6 * 6080, places=14)
        self.assertLess(max(report["flat_nested_max_absolute_error"].values()), 2e-13)
        self.assertIsNone(report["metrics"]["critic_gap"])

    def test_small_random_weights_match_independent_scalar_path_enumeration(self):
        generator, actor, data, critic = fixture()
        model = evaluator.NumpyModel(generator, actor)
        law = model.tree(data["x"])
        quality = model.quality(law, data["target"], data["label"])
        for mode in ("stochastic", "greedy"):
            masses = evaluator.reconstructed_mass(law, mode)
            for position in range(len(data["x"])):
                with self.subTest(mode=mode, position=position):
                    reference_mass, reference_quality = scalar_reference(
                        generator, actor, data["x"][position], data["target"][position],
                        int(data["label"][position]), mode == "greedy",
                    )
                    np.testing.assert_allclose(masses[position], reference_mass, atol=2e-13, rtol=2e-13)
                    np.testing.assert_allclose(quality[position], reference_quality, atol=2e-13, rtol=2e-13)
        report = evaluator.evaluate(model, data)
        self.assertLess(max(report["flat_nested_max_absolute_error"].values()), 2e-13)

    def test_softmax_masks_underflow_and_coordinate_floor_are_not_clamped(self):
        probabilities = evaluator.softmax(np.array([[1000.0, 999.0, -np.inf], [0.0, -800.0, -np.inf]]))
        np.testing.assert_allclose(probabilities[0], [1 / (1 + math.exp(-1)), 1 / (1 + math.exp(1)), 0], atol=2e-15)
        np.testing.assert_array_equal(probabilities[1], [1, 0, 0])
        with self.assertRaises(ValueError):
            evaluator.softmax(np.array([[-np.inf, -np.inf]]))
        generator, actor, data, critic = fixture(zero=True)
        actor["scale"][:] = 1e-3
        evaluator.NumpyModel(generator, actor)
        actor["scale"][0] = np.nextafter(1e-3, 0)
        with self.assertRaises(ValueError):
            evaluator.NumpyModel(generator, actor)

    def test_critic_forward_and_gap_match_scalar_formula_and_entropic_identity(self):
        generator, actor, data, critic = fixture()
        model = evaluator.NumpyModel(generator, actor)
        law = model.tree(data["x"])
        mass = evaluator.reconstructed_mass(law, "stochastic")
        reward = model.quality(law, data["target"], data["label"]) - 5e-6 * evaluator.COSTS
        estimates = []
        gaps = []
        for position, observed in enumerate(data["x"]):
            hidden = np.array([
                math.tanh(math.fsum(float(weight * feature) for weight, feature in zip(row, observed)) + bias)
                for row, bias in zip(critic["network.0.weight"], critic["network.0.bias"])
            ])
            logit = math.fsum(float(weight * activation) for weight, activation in zip(critic["network.2.weight"][0], hidden)) + critic["network.2.bias"][0]
            estimate = -0.07248 + 1.07248 / (1 + math.exp(-logit))
            utility = -math.log(math.fsum(float(probability * math.exp(-5 * value)) for probability, value in zip(mass[position], reward[position]))) / 5
            delta = estimate - utility
            estimates.append(estimate)
            gaps.append((math.expm1(5 * delta) - 5 * delta) / 5)
        np.testing.assert_allclose(evaluator.critic_output(critic, data["x"]), estimates, atol=2e-15, rtol=0)
        report = evaluator.evaluate(model, data, critic)
        self.assertAlmostEqual(report["metrics"]["critic_gap"], float(np.mean(gaps)), places=13)

    def test_invalid_data_and_parameter_arrays_are_rejected(self):
        generator, actor, data, critic = fixture()
        mutations = (
            ("missing", lambda arrays: arrays.pop("text_head.bias")),
            ("extra", lambda arrays: arrays.update(extra=np.zeros(1))),
            ("shape", lambda arrays: arrays.update({"text_head.bias": np.zeros(9)})),
            ("integer", lambda arrays: arrays.update({"text_head.bias": np.zeros(10, dtype=np.int64)})),
            ("nan", lambda arrays: arrays["text_head.bias"].__setitem__(0, np.nan)),
            ("infinite", lambda arrays: arrays["text_head.bias"].__setitem__(0, np.inf)),
        )
        for description, mutate in mutations:
            with self.subTest(generator=description):
                changed = {name: value.copy() for name, value in generator.items()}
                mutate(changed)
                with self.assertRaises(ValueError):
                    evaluator.NumpyModel(changed, actor)
        changed_actor = {name: value.copy() for name, value in actor.items()}
        changed_actor["weight"][0, 0] += 0.01
        with self.assertRaises(ValueError):
            evaluator.NumpyModel(generator, changed_actor)
        data_mutations = (
            lambda arrays: arrays.update(x=np.zeros((2, 127))),
            lambda arrays: arrays["x"].__setitem__((0, 0), np.nan),
            lambda arrays: arrays["target"].__setitem__((0, 0), 1.1),
            lambda arrays: arrays["label"].__setitem__(0, 10),
            lambda arrays: arrays["id"].__setitem__(1, arrays["id"][0]),
            lambda arrays: arrays.update(label=np.array([1.0, 2.0])),
        )
        for mutation_index, mutate in enumerate(data_mutations):
            with self.subTest(data=mutation_index):
                changed = {name: value.copy() for name, value in data.items()}
                mutate(changed)
                with self.assertRaises(ValueError):
                    evaluator.validate_data(changed)
        bad_critic = dict(critic, **{"network.2.weight": np.zeros((2, 32))})
        with self.assertRaises(ValueError):
            evaluator.evaluate(evaluator.NumpyModel(generator, actor), data, bad_critic)

    def test_npz_loading_rejects_pickle_and_malformed_checkpoints(self):
        generator, actor, data, critic = fixture()
        restored = evaluator.decode_npz(npz_payload(generator))
        for name, expected in generator.items():
            np.testing.assert_array_equal(restored[name], expected)
        with self.assertRaises(ValueError):
            evaluator.decode_npz(npz_payload({"object": np.array([{"unsafe": True}], dtype=object)}))
        for payload in (b"", b"not an npz", npz_payload(generator)[:30]):
            with self.subTest(length=len(payload)):
                with self.assertRaises(ValueError):
                    evaluator.decode_npz(payload)

    def test_cohort_comparisons_fail_on_metric_drift_missing_critic_and_duplicate_fit(self):
        generator, actor, data, critic = fixture()
        initial_model = evaluator.NumpyModel(generator, actor)
        initial = evaluator.evaluate(initial_model, data, 0.2)
        final = evaluator.evaluate(initial_model, data, critic)
        fit = dict(seed=4103, arm="toy", initial=dict(initial["metrics"]), final=dict(final["metrics"]))
        result = dict(completed=True, training_inputs=len(data["x"]), batch_seeds=[4103], arms=["toy"], fits=[fit])
        training = Path("/virtual/training")
        files = {
            training / "4103_toy_generator.npz": npz_payload(generator),
            training / "4103_toy_actor.npz": npz_payload(actor),
            training / "4103_toy_critic.npz": npz_payload(critic),
        }

        def verify():
            files[training / "RESULT.json"] = json.dumps(result).encode()
            with patch.object(Path, "read_bytes", autospec=True, side_effect=lambda path: files[path]):
                with patch.object(Path, "is_file", autospec=True, side_effect=lambda path: path in files):
                    return evaluator.verify_training("toy", training, data, initial_model, initial)

        passed = verify()
        self.assertTrue(passed["passed"])
        self.assertEqual(passed["records"][0]["critic_status"], "verified")
        self.assertEqual(len(passed["file_sha256"]), 4)
        self.assertEqual(passed["file_sha256"][str(training / "4103_toy_actor.npz")], hashlib.sha256(files[training / "4103_toy_actor.npz"]).hexdigest())
        fit["final"]["stochastic_ce5"] += 1e-6
        self.assertFalse(verify()["passed"])
        fit["final"]["stochastic_ce5"] -= 1e-6
        fit["initial"]["greedy_ce0"] += 1e-6
        self.assertFalse(verify()["passed"])
        fit["initial"]["greedy_ce0"] -= 1e-6
        files.pop(training / "4103_toy_critic.npz")
        missing = verify()
        self.assertFalse(missing["passed"])
        self.assertEqual(missing["records"][0]["critic_status"], "failed_or_missing")
        self.assertIsNone(missing["records"][0]["final_comparison"]["critic_gap"]["absolute_error"])
        result["fits"].append(dict(fit))
        with self.assertRaises(ValueError):
            verify()
        for value in (None, float("nan"), float("inf"), True):
            changed = dict(final["metrics"], stochastic_ce0=value)
            with self.assertRaises(ValueError):
                evaluator.compare_metrics(final["metrics"], changed)

    def test_selected_schema_requires_both_backends_and_consistent_seed_inventory(self):
        generator, actor, data, critic = fixture()
        initial_model = evaluator.NumpyModel(generator, actor)
        evaluation = evaluator.evaluate(initial_model, data)
        training = Path("/virtual/selected")
        result = dict(schema="hepta.ndu.selected-risk-training.v1", completed=True,
                      training_inputs=len(data["x"]), seeds=[4103], fits=[
                          dict(seed=4103, arm=arm, initial=evaluation["metrics"], final=evaluation["metrics"])
                          for arm in ("dense", "selected")])
        files = {training / f"4103_{arm}_{kind}.npz": npz_payload(arrays)
                 for arm in ("dense", "selected") for kind, arrays in (("generator", generator), ("actor", actor))}

        def verify():
            files[training / "RESULT.json"] = json.dumps(result).encode()
            with patch.object(Path, "read_bytes", autospec=True, side_effect=lambda path: files[path]):
                with patch.object(Path, "is_file", autospec=True, side_effect=lambda path: path in files):
                    return evaluator.verify_training("selected", training, data, initial_model, evaluation)

        report = verify()
        self.assertTrue(report["passed"])
        self.assertEqual(report["fit_count"], 2)
        result["batch_seeds"] = [5207]
        with self.assertRaises(ValueError):
            verify()
        result.pop("batch_seeds")
        result["fits"].pop()
        with self.assertRaises(ValueError):
            verify()

    def test_source_identity_checks_payload_hashes_and_commit_without_execution(self):
        generator, actor, data, critic = fixture()
        source = Path("/virtual/source")
        payloads = {
            "data.npz": npz_payload(data), "generator.npz": npz_payload(generator),
            "actor.npz": npz_payload(actor), "model.py": b"not executed\n",
        }
        hashes = {name: hashlib.sha256(payload).hexdigest() for name, payload in payloads.items()}
        manifest = dict(source_commit=evaluator.SOURCE_COMMIT, files={
            name: dict(bytes=len(payload), sha256=hashes[name]) for name, payload in payloads.items()
        })

        def read(path):
            if path.name == "INPUT_MANIFEST.json":
                return json.dumps(manifest).encode()
            return payloads[path.name]

        with patch.dict(evaluator.SOURCE_HASHES, hashes, clear=True):
            with patch.object(Path, "read_bytes", autospec=True, side_effect=read):
                restored, model, identity = evaluator.load_source(source)
                np.testing.assert_array_equal(restored["x"], data["x"])
                self.assertEqual(len(identity["file_sha256"]), 5)
                payloads["actor.npz"] += b"tampered"
                with self.assertRaises(ValueError):
                    evaluator.load_source(source)
                payloads["actor.npz"] = payloads["actor.npz"][:-8]
                manifest["source_commit"] = "wrong commit"
                with self.assertRaises(ValueError):
                    evaluator.load_source(source)

    def test_cli_stdout_exit_status_and_exclusive_output_creation(self):
        report = dict(passed=True, fit_count=1)
        with patch.object(evaluator, "verify", return_value=report):
            output = io.StringIO()
            with contextlib.redirect_stdout(output):
                self.assertEqual(evaluator.main(["--source", "/source", "--training", "toy=/training"]), 0)
            self.assertEqual(json.loads(output.getvalue()), report)
            with patch.object(Path, "exists", return_value=True):
                with self.assertRaises(FileExistsError):
                    evaluator.main(["--source", "/source", "--training", "toy=/training", "--output", "/already.json"])
            handle = mock_open()
            with patch.object(Path, "exists", return_value=False), patch.object(Path, "open", handle):
                self.assertEqual(evaluator.main(["--source", "/source", "--training", "toy=/training", "--output", "/new.json"]), 0)
            handle.assert_called_once_with("x", encoding="utf-8")
        with patch.object(evaluator, "verify", return_value=dict(passed=False)), contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(evaluator.main(["--source", "/source", "--training", "toy=/training"]), 1)


if __name__ == "__main__":
    unittest.main()
