"""Synthetic contract checks only: no corpus, candidate, tokenizer or model read."""
import hashlib
import importlib.util
import json
import math
from pathlib import Path
import time
import unittest
import numpy as np

HERE = Path(__file__).resolve().parent
EVIDENCE = HERE/"../fresh64/evidence.py"
assert hashlib.sha256(EVIDENCE.read_bytes()).hexdigest() == "fd763c9b1579130461dd55d111d02ef28b9485eb58710b7877a611a16116950d"
spec = importlib.util.spec_from_file_location("frozen_evidence_check", EVIDENCE)
evidence = importlib.util.module_from_spec(spec)
spec.loader.exec_module(evidence)
spec = importlib.util.spec_from_file_location("new_preparation_check", HERE/"preparation.py")
preparation = importlib.util.module_from_spec(spec)
spec.loader.exec_module(preparation)


class Contract(unittest.TestCase):
    def test_cached_acceptance_binds_one_update_and_parent(self):
        update = np.zeros((128, 28), dtype=np.float64)
        identity = evidence.array_record(update)
        parent = "a"*64
        manifest = {"candidates": [{"update_array_sha256": identity["sha256"]}]}
        fields = dict(all_cached_joint_gates_passed=True, update_array=identity,
                      parent_statistics_sha256=parent, next64_tokenization_or_evaluation_used=False)
        self.assertEqual(preparation.fit_identity({"actual_admission": fields}, manifest, parent), identity)
        for key, value in (("all_cached_joint_gates_passed", False),
                           ("parent_statistics_sha256", "b"*64),
                           ("next64_tokenization_or_evaluation_used", True)):
            with self.subTest(field=key), self.assertRaises(ValueError):
                preparation.fit_identity({"actual_admission": dict(fields, **{key: value})}, manifest, parent)
        with self.assertRaises(ValueError):
            preparation.fit_identity({"some_other_success": True}, manifest, parent)
        with self.assertRaises(ValueError):
            preparation.fit_identity({"actual_admission": fields},
                                     {"candidates": [{"update_array_sha256": "0"*64}]}, parent)

    def test_full_vocabulary_with_frozen_labels_and_original_id_ties(self):
        old = np.array([[0, 0, 0, -1, -2, -3, -4, 0, 0],
                        [1, -2, 1, -1, 0, -3, -4, -1, 0],
                        [-3, 0, -2, -1, -2, -3, -4, 1, 0],
                        [2, 2, -1, -2, 0, -3, -4, -2, 0]], dtype=np.float32)
        writable = np.array([2, 7], dtype=np.int64)
        labels = np.array([8, 2, 7, 0], dtype=np.int64)
        hidden = np.eye(4, dtype=np.float32)
        update = np.array([[-2, -3], [1, 0], [0, 2], [0, 0]], dtype=np.float64)
        actual = old.copy()
        actual[:, writable] += update.astype(np.float32)
        stats, _ = evidence.parent_statistics(hidden, old, labels, writable)
        self.assertTrue(np.array_equal(stats["label_logits"], old[np.arange(4), labels]))
        cache = {"x_hidden": hidden, "x_writable_logits": old[:, writable],
                 "x_frozen_logsumexp": stats["frozen_logmass"],
                 "x_log_partition": stats["log_partition"], "x_labels": labels}
        predicted = evidence.cache_prediction(cache, "x", update, actual, old, writable)
        measured = evidence.panel_metrics(old, actual, labels)
        changes, divergences = [], []
        def independent_logp(row):
            values = [float(x) for x in row]
            maximum = max(values)
            denominator = maximum+math.log(math.fsum(math.exp(x-maximum) for x in values))
            return [x-denominator for x in values]
        for index, (before, after, label) in enumerate(zip(old, actual, labels)):
            lp, lq = independent_logp(before), independent_logp(after)
            changes.append(lp[int(label)]-lq[int(label)])
            divergences.append(math.fsum(math.exp(p)*(p-q) for p, q in zip(lp, lq)))
            self.assertEqual(measured["candidate_top1"][index],
                             min(range(9), key=lambda token: (-float(after[token]), token)))
        np.testing.assert_allclose(predicted["predicted_nll_changes"], changes, atol=2e-14, rtol=0)
        np.testing.assert_allclose(predicted["predicted_forward_kl"], divergences, atol=2e-14, rtol=0)
        np.testing.assert_allclose(measured["nll_changes"], changes, atol=2e-14, rtol=0)
        self.assertEqual(measured["candidate_top1"][0], 0)
        encoded, record = evidence.compact_actual(old, actual, writable)
        self.assertTrue(record["exact_reconstruction"])
        self.assertEqual(set(encoded), {"writable_logits"})
        changed_frozen = actual.copy()
        changed_frozen[0, 1] += np.float32(.125)
        encoded, record = evidence.compact_actual(old, changed_frozen, writable)
        self.assertFalse(record["exact_reconstruction"])
        self.assertEqual(set(encoded), {"full_logits"})


if __name__ == "__main__":
    started = time.perf_counter_ns()
    outcome = unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.loadTestsFromTestCase(Contract))
    receipt = dict(schema="pft.direct-nll.next64.synthetic-contract.v1", passed=outcome.wasSuccessful(),
        tests_run=outcome.testsRun, failures=len(outcome.failures), errors=len(outcome.errors),
        elapsed_nanoseconds=time.perf_counter_ns()-started, model_calls=0,
        new_corpus_reads=0, next64_tokenizations=0, actual_candidate_reads=0,
        sources={p.name: hashlib.sha256(p.read_bytes()).hexdigest()
                 for p in (HERE/"run_actual.py", HERE/"preparation.py", Path(__file__), EVIDENCE)})
    with (HERE/"TEST_RECEIPT.json").open("x") as stream:
        json.dump(receipt, stream, indent=2)
        stream.write("\n")
    raise SystemExit(0 if outcome.wasSuccessful() else 1)
