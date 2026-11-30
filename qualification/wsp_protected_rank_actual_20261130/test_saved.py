"""Manufactured cached-row controls; no checkpoint, forward, graph or DP."""
import hashlib
import io
from pathlib import Path
import tempfile
import unittest
import numpy as np
import rank_saved as S
import rank_witness as R


def pin(raw):
    return dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())


class SavedRowControls(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.hidden = np.zeros((200, 49), dtype="<f8")
        self.hidden[:, -1] = 1.0
        # Distractor non-GEN rows are full rank, but must never become witnesses.
        self.hidden[1:49, :48] = np.eye(48)
        self.graphs = []
        self.pins = {}
        for index in range(32):
            graph = dict(path="graph_"+str(index)+".gz", bytes=7,
                sha256=hashlib.sha256(str(index).encode()).hexdigest())
            self.pins["inputs/"+graph["path"]] = dict(graph)
            self.graphs.append(dict(world_index=62+index, row_start=100+2*index,
                row_end=102+2*index, graph=graph, state_order_sha256="a"*64))
        self.case = dict(model=dict(sha256="b"*64), graphs=self.graphs)
        self.original = dict(fit_ids=[11,23,37,53,71], fits={"11":self.case})
        self.work = {}
        self.budget_checks = 0

    def tearDown(self):
        self.temp.cleanup()

    def seal_hidden(self):
        stream = io.BytesIO()
        np.savez_compressed(stream, H=self.hidden)
        raw = stream.getvalue()
        spec = dict(path="hidden.npz", **pin(raw))
        self.pins["inputs/hidden.npz"] = dict(spec)
        self.case["hidden"] = spec
        (self.root/"hidden.npz").write_bytes(raw)

    def budget(self):
        self.budget_checks += 1

    def audit(self):
        return S.audit(self.original,11,self.root,self.pins,R,self.work,self.budget)

    def test_original_gen_slices_exclude_full_rank_non_gen_prefix(self):
        self.seal_hidden()
        result = self.audit()
        self.assertEqual(result["status"],"INCONCLUSIVE")
        self.assertEqual(result["modular_rank_lower_bound"],1)
        self.assertEqual(result["scanned_rows"],64)
        self.assertEqual(result["witness_rows"][0]["identity"]["hidden_row"],100)
        self.assertGreaterEqual(self.budget_checks,64)
        self.assertEqual(self.work["gen_rows_yielded"],64)

    def test_first_full_gen_witness_stops_and_retains_exact_row_bytes(self):
        self.hidden[101:149,:48] = np.eye(48)
        self.seal_hidden()
        result = self.audit()
        self.assertTrue(result["exact_dyadic_full_column_rank"])
        self.assertEqual(result["scanned_rows"],49)
        self.assertEqual(self.work["gen_rows_yielded"],49)
        selected = result["witness_rows"]
        self.assertEqual([v["identity"]["hidden_row"] for v in selected],list(range(100,149)))
        for row in selected:
            expected = self.hidden[row["identity"]["hidden_row"]].tobytes()
            self.assertEqual(bytes.fromhex(row["row_f64_le_hex"]),expected)
            self.assertEqual(row["row_sha256"],pin(expected)["sha256"])
        self.assertNotEqual(R.determinant([bytes.fromhex(v["row_f64_le_hex"]) for v in selected],49),0)

    def test_overlap_or_changed_complete_archive_refuses_before_rank(self):
        self.seal_hidden()
        self.graphs[1]["row_start"] = 100
        with self.assertRaisesRegex(ValueError,"distinct"):
            self.audit()
        self.assertNotIn("gen_rows_yielded",self.work)
        self.graphs[1]["row_start"] = 102
        target = self.root/"hidden.npz"
        raw = target.read_bytes()
        target.write_bytes(raw[:-1]+bytes([raw[-1]^1]))
        with self.assertRaisesRegex(ValueError,"archive bytes"):
            self.audit()

    def test_bias_and_nonfinite_words_do_not_issue_a_false_certificate(self):
        self.hidden[100,-1] = 0
        self.seal_hidden()
        with self.assertRaisesRegex(ValueError,"bias word"):
            self.audit()
        self.hidden[100,-1] = 1
        self.hidden[100,0] = float("nan")
        self.seal_hidden()
        with self.assertRaisesRegex(ValueError,"finite binary64"):
            self.audit()


if __name__ == "__main__":
    unittest.main()
