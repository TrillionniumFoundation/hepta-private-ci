"""Controls for frozen calibration arithmetic and artifact identity; no model data."""
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import calibrate
import router_support as support

class CalibrationControls(unittest.TestCase):
    def setUp(self):
        raw = [
            (0, 0, 6, -3), (5, 0, 5, -1), (7, 4, 4, 0),
            (6, 6, 5, 2), (2, 1, 2, 2),
        ]
        self.rows = [dict(index=i, actual=a, parent=p, child=c,
            route_margin_q24=str(m)) for i, (a, p, c, m) in enumerate(raw)]
        self.events = [dict(actual=r["actual"], parent=r["parent"], child=r["child"],
            margin=int(r["route_margin_q24"])) for r in self.rows]

    def test_sweep_ties_nonmonotonic_parent_and_unchanged_accuracy_boundary(self):
        intervals = calibrate.intervals(self.events)
        self.assertEqual(len(intervals), 5)
        self.assertTrue(any(i["lower"] == 0 for i in intervals))
        for threshold in [-support.Q, *range(-6, 7), support.Q]:
            matched = [i for i in intervals if (i["lower"] is None or i["lower"] <= threshold)
                and (i["upper"] is None or threshold <= i["upper"])]
            self.assertEqual(len(matched), 1)
            # Independent direct branch evaluation, without project().
            selected = [dict(r, predicted=r["child"] if int(r["route_margin_q24"]) > threshold
                else r["parent"]) for r in self.rows]
            direct = support.score(selected)
            for key in ("old_regressions", "old_correct", "new_correct"):
                self.assertEqual(matched[0][key], direct[key])
        before = support.project(self.rows, -1, "intact")
        after = support.project(self.rows, 0, "intact")
        self.assertEqual(support.score(before), support.score(after))
        self.assertNotEqual(before[2]["child_selected"], after[2]["child_selected"])
        self.assertEqual(before[2]["predicted"], after[2]["predicted"])

    def test_negative_floor_ranking_and_odd_mismatch(self):
        self.assertEqual((-605030 + -477854) // 2, -541442)
        self.assertEqual((-8 + -3) // 2, -6)
        common = dict(new_correct=50, old_correct=96, lower=-8, upper=-3)
        candidates = [dict(common, width=6, candidate="1/full"),
            dict(common, width=7, candidate="10/full"),
            dict(common, width=7, candidate="0.1/full"),
            dict(common, new_correct=49, width=100, candidate="0.01/full")]
        self.assertEqual(sorted(candidates, key=calibrate.ranking)[0]["candidate"], "0.1/full")
        mismatch = support.project(self.rows, 0, "mismatch")
        for i, row in enumerate(mismatch):
            self.assertEqual(row["route_margin_q24"], self.rows[(i+2)%5]["route_margin_q24"])
            self.assertEqual((row["parent"], row["child"]),
                (self.rows[i]["parent"], self.rows[i]["child"]))
        with self.assertRaises(ValueError):
            support.project(self.rows, support.Q+1, "intact")
        with self.assertRaises(ValueError):
            support.project(self.rows, True, "intact")

    def test_binary_model_and_input_changes_before_and_during_invocation(self):
        for fault in ("before-binary", "during-binary", "before-model", "during-model",
                      "before-input", "during-input"):
            with self.subTest(fault=fault), tempfile.TemporaryDirectory() as directory:
                root = Path(directory)
                binary, data = root/"fixture", root/"input.json"
                binary.write_bytes(b"controlled fixture bytes, never executed")
                digest = support.binary_identity(binary)
                input_digest = support.save(data, dict(rows=[dict(index=0, label=0, pixels=[0]*64)]))
                files = {k:root/(k+".json") for k in ("parent","child","router","encoder")}
                pins = {k:support.save(path, dict(fixture=1)) for k,path in files.items()}
                target = binary if fault.endswith("binary") else files["parent"] if fault.endswith("model") else data
                reason = "executable changed" if fault.endswith("binary") else "model artifact changed" if fault.endswith("model") else "native input changed"
                def mutate(*args):
                    target.write_bytes(b'{"changed":true}\n')
                    return 0
                if fault.startswith("before"):
                    mutate()
                # No program is executed: the hook injects a precise identity fault.
                with patch.object(support, "native_child", side_effect=mutate) as child:
                    with self.assertRaisesRegex(ValueError, reason):
                        support.invoke(root, "changed", binary, data, files,
                            "full", -1, "intact", digest, model_sha256=pins, input_sha256=input_digest)
                    self.assertEqual(child.call_count, 0 if fault.startswith("before") else 1)
                link = root/"link"
                link.symlink_to(binary)
                with self.assertRaisesRegex(ValueError, "regular native"):
                    support.binary_identity(link)

    def test_manifest_completeness_and_strict_json(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            support.save(root / "a.json", dict(value=1))
            support.seal(root)
            digest = support.sha((root/"MANIFEST.json").read_bytes())
            self.assertEqual(support.manifest(root, digest)["entries"], 1)
            (root/"unlisted").write_bytes(b"x")
            with self.assertRaisesRegex(ValueError, "complete execution"):
                support.manifest(root, digest)
            (root/"unlisted").unlink()
            (root/"a.json").write_bytes(b'{"value":2}\n')
            with self.assertRaisesRegex(ValueError, "manifest entry"):
                support.manifest(root, digest)
        with self.assertRaisesRegex(ValueError, "duplicate"):
            json.loads('{"x":1,"x":2}', object_pairs_hook=support.pairs)

if __name__ == "__main__":
    unittest.main()
