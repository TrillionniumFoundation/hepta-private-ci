"""Source-only decoding/storage/lifecycle controls; no pretrained model or tokenizer."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
import numpy as np
from greedy_core import greedy_decode, logits_metrics, exact_update_norm_squared, verify_patch, construct_patch
from greedy_io import array_record, sha, verify_roster, write_json
from run_greedy_replay import NativeEvaluator


def scores(token, width=6):
    x = np.full(width, -2, dtype=np.float32)
    x[token] = 2
    return x


class ReplayControls(unittest.TestCase):
    def test_prescribed_score_patch_with_repeated_target_row(self):
        h = np.eye(8, dtype=np.float32)[[2, 3, 4]]
        p = np.eye(8, dtype=np.float32)[[0, 1]]
        head = np.zeros((6, 8), dtype=np.float32)
        counts = {"protection_svd_calls": 0, "target_svd_calls": 0, "f64_full_vocab_reference_batches": 0}
        patch, details = construct_patch(h, p, head, [1, 2, 1], counts)
        new = verify_patch(patch, {"arrays": {k: array_record(v) for k, v in patch.items()}}, head)
        self.assertEqual(patch["row_ids"].tolist(), [1, 2])
        self.assertTrue(np.array_equal(p @ new.T, np.zeros((2, 6), np.float32)))
        self.assertTrue(all(logits_metrics(row, target)["margin_at_least_one"]
                            for row, target in zip(h @ new.T, [1, 2, 1])))
        self.assertEqual(counts, {"protection_svd_calls": 1, "target_svd_calls": 1, "f64_full_vocab_reference_batches": 1})

    def test_generated_tokens_are_fed_back(self):
        seen = []
        def predict(prefix, step, wanted):
            seen.append(prefix)
            return {"logits": scores([4, 4, 0][step]), "call_id": step+1}
        r = greedy_decode(predict, [3], [1, 2, 0], 0)
        self.assertEqual(seen, [[3], [3, 4], [3, 4, 4]])
        self.assertEqual(r["generated_ids"], [4, 4, 0])
        self.assertFalse(r["exact_sequence_including_eos"])

    def test_repeated_token_complete_sequence(self):
        target = [1, 1, 0]
        r = greedy_decode(lambda p, s, t: {"logits": scores(target[s]), "call_id": s+1}, [3], target, 0)
        self.assertTrue(r["exact_sequence_including_eos"])
        self.assertEqual(r["forward_calls"], 3)

    def test_early_eos_is_not_success(self):
        r = greedy_decode(lambda p, s, t: {"logits": scores(0), "call_id": 1}, [3], [1, 2, 0], 0)
        self.assertEqual(r["generated_ids"], [0])
        self.assertFalse(r["exact_sequence_including_eos"])

    def test_missing_eos_is_not_success(self):
        r = greedy_decode(lambda p, s, t: {"logits": scores(1), "call_id": s+1}, [3], [1, 1, 0], 0)
        self.assertFalse(r["stopped_on_eos"])
        self.assertEqual(r["forward_calls"], 3)
        self.assertFalse(r["exact_sequence_including_eos"])

    def test_tie_fails_actual_margin_gate(self):
        self.assertFalse(logits_metrics(np.zeros(6, dtype=np.float32), 1)["margin_at_least_one"])

    def test_f32_storage_can_erase_f64_edit(self):
        old = np.array([[1e8, -1e8]], dtype=np.float32)
        new = (old.astype(np.float64) + np.array([[1., 0.]])).astype(np.float32)
        self.assertEqual(exact_update_norm_squared(old, new), 0)
        self.assertFalse(logits_metrics(np.array([0, new.sum(dtype=np.float32)], dtype=np.float32), 1)["margin_at_least_one"])

    def test_patch_roundtrip_and_tamper(self):
        old = np.arange(12, dtype=np.float32).reshape(6, 2)
        patch = {"row_ids": np.array([1, 4], dtype=np.int64),
                 "rows": np.array([[2., 3.], [4., 5.]], dtype=np.float32),
                 "original_rows": old[[1, 4]].copy()}
        manifest = {"arrays": {k: array_record(v) for k, v in patch.items()}}
        with tempfile.TemporaryDirectory() as d:
            path = Path(d)/"patch.npz"; np.savez(path, **patch)
            with np.load(path, allow_pickle=False) as a:
                loaded = {k: a[k].copy() for k in a.files}
            final = verify_patch(loaded, manifest, old)
            self.assertTrue(np.array_equal(final[[0, 2, 3, 5]], old[[0, 2, 3, 5]]))
            loaded["rows"][0, 0] += 1
            with self.assertRaises(ValueError):
                verify_patch(loaded, manifest, old)

    def test_wrong_prior_rejected_even_with_updated_patch_hash(self):
        old = np.zeros((3, 2), dtype=np.float32)
        p = {"row_ids": np.array([1], dtype=np.int64), "rows": np.ones((1, 2), dtype=np.float32),
             "original_rows": np.ones((1, 2), dtype=np.float32)}
        with self.assertRaises(ValueError):
            verify_patch(p, {"arrays": {k: array_record(v) for k, v in p.items()}}, old)

    def test_exclusive_receipts_and_roster_tamper(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d); f = root/"source.py"; f.write_text("x=1\n")
            m = {"files": [{"path": f.name, "bytes": f.stat().st_size, "sha256": sha(f)}]}
            verify_roster(root, m, [f.name]); f.write_text("x=2\n")
            with self.assertRaises(ValueError):
                verify_roster(root, m, [f.name])
            write_json(root/"receipt.json", {"original": True})
            with self.assertRaises(FileExistsError):
                write_json(root/"receipt.json", {"original": False})

    def test_cleanup_failure_still_flushes_partial_arrays(self):
        class Handle:
            def remove(self):
                raise RuntimeError("injected removal failure")
        class Head:
            def register_forward_pre_hook(self, hook):
                return Handle()
        class Model:
            def get_output_embeddings(self):
                return Head()
        with tempfile.TemporaryDirectory() as d:
            ev = NativeEvaluator(Model(), None, np, Path(d), 1, 64, [1])
            ev.pending["parent_target"] = [(1, np.zeros(128, np.float32), np.zeros(50304, np.float32))]
            with self.assertRaises(ValueError):
                ev.close()
            self.assertTrue((Path(d)/"PARENT_TARGET.npz").is_file())
            self.assertEqual(ev.cleanup_details[0]["step"], "remove_hook")

    def test_identity_failure_writes_zero_forward_receipt(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d); stub = root/"stub.json"; stub.write_text("{}\n")
            source = Path(__file__).parent/"run_greedy_replay.py"
            out = root/"out"
            cmd = [sys.executable, str(source), "--cache", str(root), "--prepared", str(root),
                   "--assets-manifest", str(stub), "--source-manifest", str(stub),
                   "--protocol", str(stub), "--out", str(out),
                   "--protocol-sha256", "0"*64, "--source-sha256", "0"*64]
            run = subprocess.run(cmd, capture_output=True, text=True, timeout=15)
            self.assertEqual(run.returncode, 1, run.stderr)
            result = json.loads((out/"RESULTS.json").read_text())
            self.assertFalse(result["completed"])
            self.assertFalse(result["checkpoint_weights_read"])
            self.assertEqual(result["forward_counts"]["attempted"], 0)
            self.assertTrue((out/"OUTPUT_MANIFEST.json").is_file())


if __name__ == "__main__":
    unittest.main()
