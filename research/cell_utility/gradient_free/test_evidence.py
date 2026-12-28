"""Offline consistency checks for committed score summaries and linked input digests."""
from hashlib import sha256
import json
from pathlib import Path
import unittest


import hybrid as h
from . import clinc, exchange_study, g5, g6, owner_study, study2, study3, study4
from . import study_central_idf, study_stream

ROOT = Path(__file__).parent


def read(name):
    return json.loads((ROOT/(name+".json")).read_bytes())


def by_seed(data):
    return {int(k): v for k, v in data["results"].items()}


class Evidence(unittest.TestCase):
    def test_linked_digests(self):
        for record in ROOT.glob("*.json"):
            body = read(record.stem)
            files = body.get("sources", body.get("identity", {}).get("code", {})
                             if isinstance(body.get("identity"), dict) else {})
            for name, expected in files.items():
                with self.subTest(record=record.name, file=name):
                    self.assertEqual(name, Path(name).name)
                    source = ROOT/name
                    if not source.exists():
                        source = ROOT.parent/name
                    self.assertEqual(sha256(source.read_bytes()).hexdigest(), expected)
        for child, key, parent in (
            ("clinc_results", "receipt", "clinc_freeze"),
            ("representation_results", "parent", "class_stream_results"),
            ("retention_audit_results", "parent", "class_stream_results"),
            ("sparse_stream_results", "baseline_digest", "sparse_full_results"),
        ):
            self.assertEqual(read(child)[key], sha256(clinc.canonical(read(parent))).hexdigest())
        self.assertEqual(read("retention_audit_results")["source"],
                         sha256((ROOT/"retention_audit.py").read_bytes()).hexdigest())

    def test_every_gated_choice_from_its_training_trace(self):
        baseline = read("inner")
        for gen, choice in ((2, study2.gate), (3, study3.gate), (4, study4.gate),
                            (5, lambda rows, base: exchange_study.gate(rows, base, g5.VARIANTS)),
                            (6, lambda rows, base: exchange_study.gate(rows, base, g6.VARIANTS))):
            trial = read(f"inner{gen}")
            gate = choice(by_seed(trial), baseline)
            self.assertEqual(gate, trial["summary"])
            if gen == 2:
                self.assertFalse(gate["passes"])
            else:
                replay = read(f"g{gen}_results")
                self.assertEqual(gate, replay["selection"])
                self.assertEqual(trial["sources"], replay["sources"])

    def test_every_outer_time_and_miss(self):
        for gen in (1, 3, 4, 5, 6):
            data = read(f"g{gen}_results")
            results = by_seed(data)
            self.assertEqual(tuple(results), h.SEEDS)
            for name, expected in data["summary"].items():
                self.assertEqual(h.summary(results, name), expected)
                for arms in results.values():
                    row = arms[name]
                    self.assertEqual(tuple(r["step"] for r in row["trace"]), h.CHECKPOINTS)
                    for k, target in h.TARGETS.items():
                        self.assertEqual(h.first(row["trace"], target), row["first"][k])

    def test_held_out_and_incremental_checks(self):
        original = read("clinc_results")
        self.assertEqual(original["decision"], clinc.decision(original["novel"]))
        stream = read("class_stream_results")
        self.assertEqual(stream["decision"], study_stream.decision(stream["summary"]))
        for key in ("info", "rls"):
            for point, reference in zip(stream["exact"][key], stream["exact"]["history"], strict=True):
                self.assertLess(point["score_max_abs"], 1e-7)
                self.assertEqual(point["mismatched"], 0)
                self.assertEqual(point["groups"], reference["groups"])
        sparse = read("sparse_stream_results")
        for paths in sparse["stream"].values():
            for name, path in paths.items():
                for point in path:
                    self.assertEqual(point["checks"]["mismatched"], 0)
                    self.assertLess(point["checks"]["score_max_abs"], 1e-7)
                if name == "cosine":
                    self.assertTrue(all(p["checks"]["cosine_change"] < 1e-12 for p in path[1:]))

    def test_factor_decomposition_and_communication_totals(self):
        effects = read("representation_results")["analysis"]["effects"]
        for section in effects.values():
            self.assertAlmostEqual(section["projection"]+section["vocabulary_after_p"], section["refreshed"])
            for terms in section["decomposition"].values():
                self.assertAlmostEqual(terms["feature"]+terms["model"], terms["total"])
        for item in read("owner_results")["experiments"].values():
            self.assertEqual(owner_study.budgets(item["stages"]), item["budgets"])
            for part in item["stages"].values():
                for totals in part["methods"].values():
                    t = totals["traffic"]
                    self.assertEqual(t, owner_study.traffic(t["messages"]))
        proxy = read("central_idf_results")
        self.assertEqual(study_central_idf.compare(proxy["results"]), proxy["summary"])
        for result in proxy["results"].values():
            self.assertEqual(result["quality"]["analytical"]["wrong"], 0)
            self.assertEqual(result["quality"]["direct_changed"], 0)
            self.assertLess(result["quality"]["direct_score_error"], 1e-7)
