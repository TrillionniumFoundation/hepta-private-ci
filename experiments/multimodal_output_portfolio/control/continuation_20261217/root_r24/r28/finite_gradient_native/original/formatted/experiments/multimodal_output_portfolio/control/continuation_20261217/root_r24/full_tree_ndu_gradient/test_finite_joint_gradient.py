"""Actual-source functional tests only; no new training cohort or encoder run.

The unchanged NeuralMedia class has an explicit sparse analytic fixture.
Original codecs construct complete public media before identity-reference targets.
No historical checkpoint, TRAIN/EVAL packet, model-quality gain or theta-ball
claim is made by these function tests.
"""
import hashlib
import math
from fractions import Fraction
import unittest

import torch
import neural_media_codecs as codec
import neural_media_model as original
import actual_ndu_assessment as ndu
import joint_core as joint
import allocation_interface as interface
import actual_joint_catalogue_adapter as adapter

OBSERVATIONS = []
ARTIFACT_DIR = None
CHECK = None


def configure(directory, check):
    global ARTIFACT_DIR, CHECK
    if ARTIFACT_DIR is not None or not directory.is_absolute() or directory.exists():
        raise ValueError("one fresh private functional artifact directory")
    directory.mkdir(mode=0o700)
    ARTIFACT_DIR, CHECK = directory, check


def pin(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest(),
            "git_blob": hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()}


def save(name, raw):
    CHECK()
    path = ARTIFACT_DIR / name
    if path.parent != ARTIFACT_DIR or len(raw) > 32768:
        raise ValueError("one bounded complete functional media payload")
    with path.open("xb") as stream:
        stream.write(raw)
        stream.flush()
    with path.open("rb") as stream:
        if stream.read(32769) != raw:
            raise ValueError("complete functional payload readback")
    return {"path": name, **pin(raw)}


def fixture_model():
    model = original.NeuralMedia(static=False)
    with torch.no_grad():
        for mode in range(4):
            model.weights["adapter_w"][mode, 0, 4] = 0.25
        for j in range(16):
            model.weights["flow1_w"][j, j] = 0.125
            model.weights["flow1_w"][j, 16 + j // 4] = 0.125
            model.weights["flow2_w"][j, j] = 0.125
        for action in range(5):
            model.weights["policy_w"][action, 4 * (action % 4)] = (action + 1) / 32
            model.weights["policy_b"][action] = (action - 2) / 16
        model.weights["head0_w"][:, 0] = (
            (torch.arange(original.DIMENSIONS[0], dtype=torch.float32) % 7) - 3) / 64
        model.weights["head0_b"].reshape(64, 257)[:, 256] = 0.5
        for mode in (1, 2, 3):
            model.weights[f"head{mode}_w"][:, 4 * mode] = 1 / 16
    embedding = torch.zeros((4, 768), dtype=torch.float32)
    embedding[:, 4] = 1
    embedding.requires_grad_(True)
    return model, embedding, torch.ones(4, dtype=torch.float32)


def parameters(model, embedding):
    return tuple(model.weights[name] for name, _ in original.SHAPES) + (embedding,)


def snapshot(model, embedding):
    raw, layout = model.checkpoint()
    return {"checkpoint": pin(raw), "layout": layout, "embedding": pin(original.tensor_words(embedding)),
            "requires_grad": [value.requires_grad for value in parameters(model, embedding)]}


def full_call(test, model, embedding, mask, remaining, arm):
    actor = {"inputs": test.RAWS_A, "embedding": embedding, "mask": mask}
    try:
        return adapter.full_finite_objective(
            original, codec, joint, interface, model, actor, test.TARGETS,
            test.SUPPORT, adapter.FIXED_FEES, remaining, CHECK, arm)
    except ValueError as error:
        if str(error) == "actual connected parameter/embedding graph is required":
            test.fail("TOTAL_PROBABILITY_GRAPH_DETACHED")
        raise


def independent_weight_cotangents(value, tape, arm):
    """Second-moment local differentiation and a reverse DAG outside proxy_ce."""
    rows = tape["graph_records"]
    by_value = {id(row["value"]): row for row in rows}
    if len(by_value) != len(rows) or rows[-1]["value"] is not value:
        raise ValueError("complete distinct actual conditional node objects")
    adjoint = {id(row["value"]): 0.0 for row in rows}
    adjoint[id(value)] = 1 / 8
    outputs, coefficients = [], []
    for row in reversed(rows):
        CHECK()
        weights = [float(v.detach()) for v in row["weights"]]
        y = [float(v.detach()) for v in row["successor_values"]]
        W = math.fsum(weights)
        p = [w / W for w in weights]
        mu = math.fsum(q * v for q, v in zip(p, y, strict=True))
        second = math.fsum(q * v * v for q, v in zip(p, y, strict=True))
        variance = second - mu * mu
        u = float(row["value"].detach())
        den = 1.0 if arm == "mean" else 1.125 + 3 * u * u / 64
        if arm != "mean" and abs(1.125 * u + u**3 / 64 - (mu - variance / 4)) > 2**-44:
            raise ValueError("independent complete cubic equation")
        B = [v if arm == "mean" else (1 + mu / 2) * v - v * v / 4 for v in y]
        center = math.fsum(q * b for q, b in zip(p, B, strict=True))
        lam = adjoint[id(row["value"])]
        for j, weight in enumerate(row["weights"]):
            outputs.append(weight)
            coefficients.append(weight.new_tensor(lam * (B[j] - center) / (W * den)))
            child = row["successor_values"][j]
            if id(child) in by_value:
                factor = p[j] if arm == "mean" else p[j] * (1 + (mu - y[j]) / 2)
                adjoint[id(child)] += lam * factor / den
    return tuple(outputs), tuple(coefficients)


def compare_complete_gradient(test, budget, arm):
    model, embedding, mask = fixture_model()
    before = snapshot(model, embedding)
    value, tape = full_call(test, model, embedding, mask, budget, arm)
    selected = parameters(model, embedding)
    automatic = torch.autograd.grad(value / 8, selected, retain_graph=True, allow_unused=False)
    weights, cotangents = independent_weight_cotangents(value, tape, arm)
    manual = torch.autograd.grad(weights, selected, grad_outputs=cotangents, allow_unused=False)
    names = [name for name, _ in original.SHAPES] + ["embedding_input"]
    comparisons, group_magnitudes = [], {}
    for name, actual, reference in zip(names, automatic, manual, strict=True):
        CHECK()
        test.assertTrue(bool(torch.isfinite(actual).all() & torch.isfinite(reference).all()))
        error = float((actual - reference).detach().abs().max())
        magnitude = float(actual.detach().abs().max())
        allowance = 2e-7 + 2e-5 * magnitude
        test.assertLessEqual(error, allowance, name + " full shared derivative")
        group = name.rsplit("_", 1)[0] if name != "embedding_input" else name
        group_magnitudes[group] = group_magnitudes.get(group, 0.0) + float(actual.detach().abs().sum())
        comparisons.append({"name": name, "shape": list(actual.shape), "max_absolute_error": error,
                            "max_actual_magnitude": magnitude, "fixed_allowance": allowance,
                            "automatic_full_words": pin(original.tensor_words(actual)),
                            "manual_full_words": pin(original.tensor_words(reference))})
    for group in ("adapter", "flow1", "flow2", "policy", "head0", "head1", "head2", "head3", "embedding_input"):
        test.assertGreater(group_magnitudes[group], 0.0, "actual connected group " + group)
    test.assertEqual(tape["decision_nodes"], 1 if budget == 1 else 9)
    test.assertEqual(tape["joint_edges"], 9 if budget == 1 else 81)
    test.assertEqual(tape["external_root_weight_to_apply_once"], Fraction(1, 8))
    test.assertEqual(snapshot(model, embedding), before)
    test.assertTrue(all(p.grad is None for p in selected))
    OBSERVATIONS.append({"kind": "complete_actual_finite_graph", "remaining": budget, "arm": arm,
                         "objective": float(value.detach()), "external_weight": [1, 8],
                         "decisions": tape["decision_nodes"], "joint_edges": tape["joint_edges"],
                         "terminal_paths": 9 if budget == 1 else 73, "operator_calls": tape["calls"],
                         "parameter_comparisons": comparisons, "group_magnitudes": group_magnitudes,
                         "full_gradient_words_native_hashed": True, "full_gradient_words_copied": False,
                         "model_fixture": before, "parameter_bytes_unchanged": True,
                         "foundation_encoder_calls": 0, "embedding_is_only_an_input_leaf": True})


class CompleteFiniteNDUOperatorTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        CHECK()
        text = b"finite control reference"
        token_a = list(text) + [256] * (64 - len(text))
        token_b = [ord("g")] + list(text[1:]) + [256] * (64 - len(text))
        a, b = [token_a], [token_b]
        for mode in (1, 2, 3):
            divisor, period = (128, 31) if mode == 2 else (256, 17 if mode == 1 else 19)
            shift = 1 / 1024 if mode == 2 else 1 / 256
            values = [(j % period - period // 2) / divisor for j in range(codec.LENGTHS[mode])]
            a.append(values)
            b.append([v + shift for v in values])
        cls.RAWS_A = tuple(codec.emit(mode, a[mode]) for mode in range(4))
        cls.RAWS_B = tuple(codec.emit(mode, b[mode]) for mode in range(4))
        cls.SUPPORT = tuple((cls.RAWS_A, cls.RAWS_B) for _ in range(4))
        prepared, support_bytes = adapter.prepare_public_support(codec, cls.SUPPORT)
        cls.SUPPORT_PINS = tuple(tuple(row["sha256"] for row in rows) for rows in prepared)
        files = []
        for tag, raws in (("a", cls.RAWS_A), ("b", cls.RAWS_B)):
            for mode, extension in enumerate(("txt", "png", "wav", "avi")):
                files.append(save("catalogue_" + tag + "." + extension, raws[mode]))
        OBSERVATIONS.append({"kind": "public_catalogue_frozen_before_reference_targets",
                             "constructor": "pinned synthetic original-codec functional fixture",
                             "target_or_model_arguments_to_constructor": 0, "files": files,
                             "support_bytes": support_bytes, "support_pins": cls.SUPPORT_PINS,
                             "TRAIN_or_EVAL_cohort": False, "historical_checkpoint": False})
        # Declared identity-reference functional targets, only after support freeze.
        cls.TARGETS = tuple(codec.decode(mode, raw) for mode, raw in enumerate(cls.RAWS_A))
        cls.QUALITY = tuple(tuple(codec.quality(mode, codec.decode(mode, raws[mode]), cls.TARGETS[mode])
                                  for mode in range(4)) for raws in (cls.RAWS_A, cls.RAWS_B))
        cls.EXACT_PAYOFFS = tuple(tuple(codec.q32(codec.joint_quality(q) - fee)
                                       for fee in adapter.FIXED_FEES) for q in cls.QUALITY)
        if not all(0 <= v <= (1 << 32) for row in cls.EXACT_PAYOFFS for v in row):
            raise ValueError("whole fixture law outside exact value cube")
        OBSERVATIONS.append({"kind": "identity_reference_targets_created_after_catalogue",
                             "quality": [[[str(q.numerator), str(q.denominator)] for q in row] for row in cls.QUALITY],
                             "actual_payoff_Q32": [[str(v) for v in row] for row in cls.EXACT_PAYOFFS]})

    def test_original_head_innovation_and_actual_operator_dy_dp(self):
        model, embedding, mask = fixture_model()
        h = model.initial(embedding, mask)
        for mode in range(4):
            raw = model.linear(f"head{mode}", h)
            expected = raw.reshape(64, 257) if mode == 0 else torch.tanh(raw)
            self.assertTrue(torch.equal(model.head(h, mode, 0), expected))
            delta = h.new_tensor([(2 * j - 15) / 240 for j in range(16)])
            private = torch.tanh(h + delta)
            raw = model.linear(f"head{mode}", private)
            expected = raw.reshape(64, 257) if mode == 0 else torch.tanh(raw)
            self.assertTrue(torch.equal(model.head(h, mode, 1), expected))
        t = torch.tensor(0.0, dtype=torch.float64, requires_grad=True)
        y = [227 / 512 + t, 355 / 512 - 2 * t]
        p = [0.5 - t, 0.5 + t]
        value = joint.proxy_ce(y, p, "implicit_cubic_q8over9")
        derivative, = torch.autograd.grad(value, (t,))
        self.assertAlmostEqual(float(value.detach()), 0.5, delta=2e-15)
        self.assertAlmostEqual(float(derivative), -40 / 291, delta=2e-14)
        self.assertGreater(abs(float(derivative) - (-104 / 291)), 0.1)
        OBSERVATIONS.append({"kind": "actual_original_head_and_operator", "innovation_zero": "identity private input",
                             "all4_heads_zero_and_plus1_checked": True, "actual_dy_dp": float(derivative),
                             "exact_expected": ["-40", "291"], "missing_dp": ["-104", "291"]})

    def test_preregistered_support_and_budget_gates(self):
        prepared, count = adapter.prepare_public_support(codec, self.SUPPORT)
        self.assertEqual(tuple(tuple(row["sha256"] for row in rows) for rows in prepared), self.SUPPORT_PINS)
        self.assertLessEqual(count, adapter.MAX_SUPPORT_BYTES)
        with self.assertRaisesRegex(ValueError, "distinct observable outcomes"):
            adapter.prepare_public_support(codec, tuple((self.RAWS_A, self.RAWS_A) for _ in range(4)))
        model, embedding, mask = fixture_model()
        actor = {"inputs": self.RAWS_A, "embedding": embedding, "mask": mask}
        with self.assertRaisesRegex(ValueError, "finite one/two decision budget"):
            adapter.full_finite_objective(original, codec, joint, interface, model, actor, self.TARGETS,
                                          self.SUPPORT, adapter.FIXED_FEES, 0, CHECK)
        self.assertTrue(all(0 <= v <= (1 << 32) for row in self.EXACT_PAYOFFS for v in row))
        OBSERVATIONS.append({"kind": "public_support_and_exact_cube", "support_bytes": count,
                             "duplicate_output_rejected": True, "zero_budget_rejected": True})

    def test_complete_one_step_shared_gradient(self):
        for arm in joint.ARMS:
            compare_complete_gradient(self, 1, arm)

    def test_complete_two_step_shared_gradient(self):
        for arm in joint.ARMS:
            compare_complete_gradient(self, 2, arm)

    def test_shared_policy_finite_difference_both_levels(self):
        model, embedding, mask = fixture_model()
        before = snapshot(model, embedding)
        policy = model.weights["policy_b"]
        saved = policy.detach().clone()
        records = []
        try:
            for arm in joint.ARMS:
                value, tape = full_call(self, model, embedding, mask, 2, arm)
                gradient, = torch.autograd.grad(value / 8, (policy,))
                expected = float(gradient[4])
                self.assertGreater(abs(expected), 1e-4, "nonzero same shared STOP parameter at both levels")
                del value, tape, gradient
                for epsilon in (1 / 256, 1 / 1024):
                    values = []
                    for sign in (-1, 1):
                        CHECK()
                        with torch.no_grad():
                            policy.copy_(saved)
                            policy[4] += sign * epsilon
                        other, other_tape = full_call(self, model, embedding, mask, 2, arm)
                        values.append(float(other.detach()) / 8)
                        del other, other_tape
                    estimate = (values[1] - values[0]) / (2 * epsilon)
                    error = abs(estimate - expected)
                    self.assertLessEqual(error, 2e-5, "fixed native centered difference allowance")
                    records.append({"arm": arm, "epsilon": epsilon, "analytic": expected,
                                    "centered_difference": estimate, "absolute_error": error,
                                    "fixed_tolerance": 2e-5})
                with torch.no_grad():
                    policy.copy_(saved)
        finally:
            with torch.no_grad():
                policy.copy_(saved)
        self.assertEqual(snapshot(model, embedding), before)
        self.assertTrue(all(p.grad is None for p in parameters(model, embedding)))
        OBSERVATIONS.append({"kind": "actual_shared_policy_finite_differences", "records": records,
                             "same_parameter_used_at_both_levels": True, "parameter_bytes_restored": True,
                             "uniform_F32_error_bound_claimed": False})


if __name__ == "__main__":
    raise SystemExit("Use the pinned bounded native worker; no standalone unbounded invocation.")
