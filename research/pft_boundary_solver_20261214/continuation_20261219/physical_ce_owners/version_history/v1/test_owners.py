"""Synthetic-only checks; no remote owner, real cache, model or final split."""

import copy
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

import numpy as np
from scipy.special import logsumexp

from wire import HERE, canonical, digest, regular_bytes, write_new
from owner_worker import evaluate, packet_arrays, scalar_sums
from prepare_problem import make_problem, validate_training
from coordinator import advance, aggregate, make_request, next_step, validate_response, validate_transport
from build_colab_task import build

THREADS = {name: "1" for name in ("OMP_NUM_THREADS", "MKL_NUM_THREADS", "OPENBLAS_NUM_THREADS")}
SOURCES = {name: digest((HERE / name).read_bytes()) for name in ("wire.py", "owner_worker.py")}


def fixture(reduced=False, seed=202612190):
    rng = np.random.default_rng(seed)
    n, m, d, v = 13, 7, 4, 11
    classes = np.array([0, 2, 5, 7, 10], dtype=np.int64)
    labels = classes[np.arange(n) % len(classes)]
    h, p, z = rng.normal(size=(n, d)), rng.normal(size=(m, d)), rng.normal(size=(n, v))
    outside = np.ones(v, dtype=bool)
    outside[classes] = False
    normalizer = logsumexp(z, axis=1)
    training = {"hidden": h, "protected_hidden": p, "class_logits": z[:, classes],
        "rest_logsumexp": logsumexp(z[:, outside], axis=1), "maximum_logits": z.max(axis=1),
        "own_logits": z[np.arange(n), labels], "parent_nll": normalizer - z[np.arange(n), labels],
        "classes": classes, "labels": labels,
        "parent_gradient": h.T @ (np.exp(z[:, classes] - normalizer[:, None]) - (labels[:, None] == classes)) / n}
    dimensions = dict(training_rows=n, protection_rows=m, features=d, classes=len(classes), vocabulary=v)
    protocol = {"id": "synthetic-only", "training": {"sha256": "a" * 64, "dimensions": dimensions},
                "rho": 0.1, "beta": 0.4, "gap_tolerance": 1e-12, "max_iterations": 64}
    profile = {"id": "synthetic-reduced" if reduced else "synthetic-full",
               "training_rows": 9 if reduced else n, "protection_rows": 5 if reduced else m,
               "classes": 3 if reduced else len(classes)}
    manifest, packets = make_problem(validate_training(training, dimensions), profile, protocol, "b" * 64, SOURCES)
    return manifest, packets, training, z


def request(manifest, index, alpha):
    run = {"run_id": "SYNTHETIC_ONLY", "problem_sha256": digest(canonical(manifest))}
    return canonical(make_request(run, manifest, index, alpha))


def responses(manifest, packets, index, alpha):
    raw = request(manifest, index, alpha)
    with patch.dict(os.environ, THREADS):
        replies = [evaluate(packet, raw, SOURCES) for packet in packets]
    for owner, reply in enumerate(replies):
        reply["runtime"]["node_identity_sha256"] = digest(("SYNTHETIC_NODE_" + str(owner)).encode())
        reply["launch_source_bytes"] = (HERE / "owner_worker.py").stat().st_size
    return raw, replies


class OwnerTests(unittest.TestCase):
    def test_full_vocabulary_direct_oracle_and_unequal_normalization(self):
        for reduced in (False, True):
            manifest, packets, data, z0 = fixture(reduced)
            core = manifest["context"]
            arrays, _ = packet_arrays(packets[0])
            direction, classes = arrays["direction"], arrays["classes"]
            n, m, beta, ridge = core["training_rows"], core["protection_rows"], core["beta"], core["ridge"]
            h, p, labels = data["hidden"][:n], data["protected_hidden"][:m], data["labels"][:n]
            slope = np.zeros((n, z0.shape[1]))
            slope[:, classes] = h @ direction
            for alpha in (0.0, 0.125, 0.73, 1.0):
                _, replies = responses(manifest, packets, 0, alpha)
                actual = aggregate(replies, core)
                z = z0[:n] + alpha * slope
                norm = logsumexp(z, axis=1)
                probs = np.exp(z - norm[:, None])
                mean = np.sum(probs * slope, axis=1)
                qnorm = ridge * np.sum(direction ** 2) + beta * np.sum((p @ direction) ** 2) / m
                expected = [float(np.mean(norm - z[np.arange(n), labels]) + 0.5 * alpha ** 2 * qnorm),
                    float(np.mean(mean - slope[np.arange(n), labels]) + alpha * qnorm),
                    float(np.mean(np.sum(probs * (slope - mean[:, None]) ** 2, axis=1)) + qnorm)]
                np.testing.assert_allclose([actual[k] for k in ("value", "derivative", "curvature")],
                                           expected, rtol=2e-12, atol=2e-12)
            _, replies = responses(manifest, packets, 0, 0.0)
            wrong = np.mean([r["sums"]["ce_value_sum"] / r["sums"]["training_rows"] for r in replies])
            self.assertGreater(abs(wrong - aggregate(replies, core)["value"]), 1e-4)
            with self.assertRaisesRegex(ValueError, "distinct"):
                aggregate([replies[0], replies[0]], core)

    def test_fresh_adaptive_solver_matches_pinned_reference(self):
        manifest, packets, _, _ = fixture(True)
        history = []
        while True:
            step = next_step(history, manifest["context"])
            if step["complete"]:
                break
            _, reply = responses(manifest, packets, len(history), step["alpha"])
            history.append(aggregate(reply, manifest["context"]))
        self.assertTrue(step["numerical_converged"])
        self.assertGreater(len(history), 3)
        source_path = HERE.parent / "ce_ray/ce_ray.py"
        self.assertEqual(digest(source_path.read_bytes()), "7b3e1add59ba2c88106da8586b6564cd080934ae13fbd81b7e07a9d9e2cc9a32")
        spec = importlib.util.spec_from_file_location("owner_test_reference", source_path)
        reference = importlib.util.module_from_spec(spec)
        sys.modules[spec.name] = reference
        spec.loader.exec_module(reference)
        cells = []
        for packet in packets:
            arrays, _ = packet_arrays(packet)
            ray = reference.Ray(arrays["direction"], arrays["classes"])
            cells.append(reference.RayCell.from_compressed(ray, arrays["hidden"], arrays["class_logits"],
                arrays["rest_logsumexp"], arrays["own_logits"], arrays["labels"], arrays["protected_hidden"],
                manifest["context"]["vocabulary"]))
        core = manifest["context"]
        expected = reference.minimize_ray(reference.RayObjective(cells, core["beta"], core["ridge"]),
                                          x_tolerance=0, gap_tolerance=core["gap_tolerance"], max_iterations=64)
        self.assertLess(abs(step["alpha"] - expected.alpha), 2e-7)
        self.assertLess(abs(step["value"] - expected.value), 2e-11)
        changed = copy.deepcopy(history[:3])
        changed[2]["alpha_hex"] = float(0.375).hex()
        with self.assertRaisesRegex(ValueError, "prior owner"):
            next_step(changed, core)

    def test_parent_oracle_and_stale_response_refusals(self):
        manifest, packets, _, _ = fixture()
        arrays, _ = packet_arrays(packets[0])
        arrays["parent_nll"][0] += 0.01
        arrays["parent_nll"][1] -= 0.01
        with self.assertRaisesRegex(ValueError, "per-example"):
            scalar_sums(arrays, 0.0)
        raw, reply = responses(manifest, packets, 0, 0.0)
        stale = copy.deepcopy(reply[0])
        stale["request_sha256"] = "0" * 64
        with self.assertRaisesRegex(ValueError, "binding"):
            validate_response(stale, raw, manifest, 0)
        with self.assertRaisesRegex(ValueError, "identity"):
            validate_response(reply[1], raw, manifest, 0)

    def test_transport_unknown_refused_and_prefix_waits_for_both_owners(self):
        manifest, packets, _, _ = fixture()
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            run = {"run_id": "SYNTHETIC_ONLY", "problem_sha256": digest(canonical(manifest)),
                   "owners": {"0": "rog", "1": "x230"}, "started_unix_seconds": 0}
            for _ in range(66):
                state = advance(root, run, manifest)
                if "solution" in state:
                    self.assertTrue(state["solution"]["numerical_converged"])
                    self.assertFalse(state["distributed_speedup_claim"])
                    break
                index = state["round"]
                raw, replies = responses(manifest, packets, index, float.fromhex(state["alpha_hex"]))
                for owner, reply in enumerate(replies):
                    body = canonical(reply)
                    evidence = {"request_call": {"synthetic_fixture": True, "round": index, "owner": owner},
                                "status_result": {"synthetic_fixture": True, "state": "succeeded"},
                                "read_result": {"synthetic_fixture": True, "response_sha256": digest(body)}}
                    receipt = {"schema": "pft.physical-ce.transport.v1", "owner": owner,
                        "origin": run["owners"][str(owner)], "execution_id": "SYNTHETIC_JOB",
                        "execution_state": "succeeded", "unknown_replayed": False,
                        "request_sha256": digest(raw), "response_sha256": digest(body),
                        "evidence_sha256": digest(canonical(evidence)),
                        "submitted_source_sha256": reply["launch_source_sha256"],
                        "submitted_source_bytes": reply["launch_source_bytes"],
                        "application_input_bytes": len(canonical(evidence["request_call"])),
                        "application_response_bytes": len(body), "roundtrip_wall_seconds": 0.01}
                    with self.assertRaisesRegex(ValueError, "successful"):
                        validate_transport(dict(receipt, execution_state="unknown"), evidence, raw, body,
                                           run["owners"][str(owner)], owner)
                    prefix = root / ("round_%03d_owner_%d" % (index, owner))
                    for suffix, value in (("_response.json", body), ("_transport.json", canonical(receipt)),
                                          ("_evidence.json", canonical(evidence))):
                        write_new(Path(str(prefix) + suffix), value)
                    if owner == 0:
                        pending = advance(root, run, manifest)
                        self.assertEqual((pending["round"], pending["waiting_owner"]), (index, 1))
            else:
                self.fail("synthetic adaptive solve did not terminate")

    def test_embedded_colab_program_executes_only_synthetic_packet_and_enforces_cap(self):
        manifest, packets, _, _ = fixture(True)
        raw = request(manifest, 0, 0.0)
        parts = {name: (HERE / name).read_text() for name in SOURCES}
        source = {"files": SOURCES}
        code, receipt = build(packets[1], raw, 1, source, parts)
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            task = root / "task.py"
            write_new(task, code)
            completed = subprocess.run([sys.executable, "-B", str(task)], cwd=root, capture_output=True,
                                       text=True, timeout=20, check=False)
            self.assertEqual(completed.returncode, 0, completed.stderr)
            result = json.loads((root / "OWNER_RESPONSE.json").read_text())
            self.assertEqual(result["launch_source_sha256"], receipt["source_sha256"])
            self.assertEqual(result["launch_source_bytes"], len(code))
            self.assertEqual((result["owner"], result["round"]), (1, 0))
        oversized = b"x" * 262144
        changed = json.loads(raw)
        changed["packets"]["1"] = {"sha256": digest(oversized), "bytes": len(oversized)}
        with self.assertRaisesRegex(ValueError, "source cap"):
            build(oversized, canonical(changed), 1, source, parts)


if __name__ == "__main__":
    unittest.main()
