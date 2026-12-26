"""Aggregate consistency. No host, SDK or native process is needed."""
import json
from itertools import combinations
from pathlib import Path
import unittest

HERE = Path(__file__).parent


def read(name):
    return json.loads((HERE/name).read_text())


class Review(unittest.TestCase):
    def test_leaves(self):
        supplement = read("analytic.json")
        main = read("results.json")["dimensions"]
        for n, worlds, size, classes, depth in ((5, 60, 15, 42, 6), (6, 120, 41, 120, 8)):
            # Independent action signatures by sets, not by the optimizer's bitsets.
            inputs = [set(x) for k in range(3, n) for x in combinations(range(n), k)]
            signatures = {
                tuple(b ^ int(len(set(m)&x) in toggle) for x in inputs)
                for m in combinations(range(n), 3) for b in (0, 1)
                for toggle in ((1, 2, 3), (1,), (1, 3))}
            self.assertEqual((len(inputs), len(signatures)), (size, classes))
            data = main[str(n)]
            proof, runs = data["certificate"], data["runs"]
            theory = supplement[str(n)]
            self.assertEqual(proof["depth"], depth)
            for limit, record in proof["limits"].items():
                for key in ("mean_tree", "worst_tree"):
                    tree = record[key]
                    leaves = tree["leaves"]
                    self.assertEqual(sum(r*t for d, c, r, t in leaves), worlds)
                    self.assertEqual(sum((r-1)*t for d, c, r, t in leaves), tree["errors"])
                    self.assertEqual(sum(d*r*t for d, c, r, t in leaves), tree["demos"])
                    self.assertEqual(sum(c*r*t for d, c, r, t in leaves), tree["reads"])
                    self.assertEqual(max(c for d, c, r, t in leaves), tree["worst"])
                    self.assertLessEqual(max(d for d, c, r, t in leaves), int(limit))
                    self.assertEqual(tree["errors"], record["value"]["errors"])
                self.assertEqual(record["mean_tree"]["reads"], record["value"]["reads"])
                self.assertEqual(record["worst_tree"]["worst"], record["value"]["minimax"])
            for label, row in runs.items():
                summary = row["lesson"]
                self.assertEqual(summary["worlds"], worlds)
                self.assertEqual(row["statistics"]["teacher_processes"], summary["demos"])
                self.assertEqual(row["publish"]["edits"], worlds)
                self.assertEqual(row["native_"+label]["support_errors"], 0)
                self.assertEqual(row["native_"+label]["query_n"], worlds*size)
                for arm in ([label, "hand", "majority", "frozen"] if label == "seven" else [label]):
                    self.assertEqual(row[arm]["done"], worlds*size)
                    self.assertEqual(row[arm]["reads"], worlds*size+row[arm]["errors"])
                    budget = str(depth if label == "exact" else 7)
                    lower = theory["limits"][budget]
                    self.assertGreaterEqual(row[arm]["errors"], lower["action"]["errors"])
                    self.assertGreaterEqual(row[arm]["reads"]+summary["reads"], lower["joint"]["total"])
                if label in ("seven", "exact"):
                    limit = "7" if label == "seven" else str(depth)
                    expected = proof["limits"][limit]["mean_tree"]
                    self.assertEqual(summary["wrong_state"], expected["errors"])
                    self.assertEqual(summary["reads"], expected["reads"])
                    self.assertEqual(summary["demos"], expected["demos"])
                    self.assertEqual(summary["worst_reads"], expected["worst"])
            self.assertEqual(runs["seven"]["hand"]["reads"], runs["seven"]["seven"]["reads"])
            self.assertEqual(runs["old"]["old"]["errors"], (worlds//3)*(2**(n-3)-1))
            self.assertEqual(runs["exact"]["exact"]["errors"], 0)

    def test_action(self):
        from .action import analyze
        all_results = read("analytic.json")
        for n in (5, 6):
            saved, result = all_results[str(n)], analyze(n)
            self.assertEqual(saved["limits"], result["limits"])
            self.assertEqual(saved["impossible_below"], result["impossible_below"])
            self.assertEqual(saved["nodes"], result["nodes"])


if __name__ == "__main__":
    unittest.main()
