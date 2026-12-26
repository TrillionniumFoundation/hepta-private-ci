"""Exercise the independent reader against the original POSIX Chain V2 producer."""
from fractions import Fraction as Q
import importlib
from pathlib import Path
import random
import sqlite3
import sys
import tempfile
import unittest

from family_replay import audit, digest, inventory, wire

PINS = {
    "scripts/dev_clustered_usefulness.py": "264d9268b13783e9ee3ad4e3d66ed309f84121b4a954988ed2692e001d4db40c",
    "scripts/dev_retained_panel_ledger.py": "806f7a3997b87493db975aecd86449ab0be793b4c6a13a4208e6346c0f80c949",
    "scripts/ci/ci_observation.py": "389154c792fd3c734621278fb4188e9863ff599efb0c9b863316f540a94eab4a",
    "formal/pon-nakamoto-v1/bounded_process.py": "d6bface86c51b1942c561b19f530104522b08efd94439356ca1e3c8b291caeb4",
}
CAP = Q(1, 20)


def h(value):
    return digest(value.encode())


class Integration(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.base = Path(temp.name).resolve()
        self.roots = [self.create("first"), self.create("second")]
        self.family, _ = inventory(self.roots, CAP)

    def create(self, name, alpha=CAP / 2, scope="family", allocation=None):
        root = self.base / name
        producer.create_mixture_namespace(root, dict(
            schema=producer.ALLOCATION_SCHEMA, declared_owner_scope_sha256=h(scope),
            allocation_id_sha256=h(allocation or name), alpha=wire(alpha)))
        return root

    def record(self, index, label, outcomes, maximum=64):
        db = producer.MixtureEvidenceLedger(self.roots[index] / "ledger.sqlite3")
        try:
            tid = db.reserve(producer.MixtureTerms(
                h("parent"), h(label), h("distribution"), h("cost"),
                cost_weight=Q(1, 10), net_margin=Q(1, 100),
                minimum_clusters=4, maximum_clusters=maximum))
            for j, outcome in enumerate(outcomes):
                cid = h(f"cluster-{index}-{label}-{j}")
                member = h(f"panel-{label}-{j}")
                db.commit_cluster(tid, cid, (member,))
                if outcome is None:
                    break
                row = producer.Measurement(
                    member, producer.Interval(outcome, outcome), producer.Interval(0, Q(1, 10)),
                    producer.Interval(0, 0), producer.Interval(Q(1, 10), Q(1, 4)))
                obs = db.complete_cluster(tid, cid, (row,))
                if obs["conditional_status"] != "open":
                    break
            return db.observation(tid)
        finally:
            db.close()

    def read(self):
        return audit(self.roots, CAP, self.family)

    def test_independent_replay(self):
        crossed = self.record(0, "strong", [1] * 64)
        self.record(0, "retained", [Q(1, 2), None])
        self.record(1, "weak", [0] * 4, maximum=4)
        before = [(r / "ledger.sqlite3").read_bytes() for r in self.roots]
        result = self.read()
        self.assertEqual(result, audit(self.roots[::-1], CAP, self.family))
        self.assertEqual(before, [(r / "ledger.sqlite3").read_bytes() for r in self.roots])
        trials = [t for o in result["observations"] for t in o["trials"]]
        self.assertEqual(sorted(t["conditional_status"] for t in trials),
                         ["crossed", "exhausted", "open"])
        self.assertEqual(sum(t["pending"] for t in trials), 1)
        self.assertEqual(result["clusters"], crossed["first_crossing"] + 6)
        self.assertEqual(result["members"], result["clusters"])
        self.assertFalse(result["useful_work_authorized"] or result["settlement_authorized"])

    def test_variable_members_and_fractional_scores(self):
        rng = random.Random(127)
        db = producer.MixtureEvidenceLedger(self.roots[0] / "ledger.sqlite3")
        try:
            tid = db.reserve(producer.MixtureTerms(h("p"), h("c"), h("s"), h("l"),
                                                   minimum_clusters=128, maximum_clusters=128))
            for j in range(128):
                cid = h(str(j))
                ids = tuple(h(f"{j}-{i}") for i in range(1 + j % 4))
                db.commit_cluster(tid, cid, ids)
                values = []
                for member in ids:
                    spans = [producer.Interval(*sorted(Q(rng.randrange(63), 62) for _ in range(2)))
                             for _ in range(4)]
                    values.append(producer.Measurement(member, *spans))
                db.complete_cluster(tid, cid, tuple(values))
        finally:
            db.close()
        result = self.read()
        self.assertEqual((result["members"], result["clusters"]), (320, 128))

    def test_refuse_two_individually_valid_overlapping_panels(self):
        for i in range(2):
            self.assertEqual(self.record(i, "shared", [1])["closed_clusters"], 1)
        with self.assertRaisesRegex(ValueError, "repeat member"):
            self.read()

    def test_refuse_pending_exposure(self):
        self.record(0, "shared", [None])
        self.record(1, "shared", [1])
        with self.assertRaisesRegex(ValueError, "repeat member"):
            self.read()

    def test_refuse_overallocated_family(self):
        extra = self.create("extra")
        with self.assertRaisesRegex(ValueError, "family overspend"):
            inventory(self.roots + [extra], CAP)

    def test_refuse_duplicate_allocation(self):
        extra = self.create("duplicate", allocation="first")
        with self.assertRaisesRegex(ValueError, "allocation duplicate"):
            inventory([self.roots[0], extra], CAP)

    def test_refuse_mixed_scope(self):
        extra = self.create("extra", scope="other")
        with self.assertRaisesRegex(ValueError, "mixed risk scopes"):
            inventory([self.roots[0], extra], CAP)

    def test_refuse_dropped_namespace(self):
        with self.assertRaisesRegex(ValueError, "family membership"):
            audit(self.roots[:1], CAP, self.family)

    def test_compare_retained_checkpoint(self):
        previous = self.read()["checkpoint_sha256"]
        self.assertTrue(audit(self.roots, CAP, self.family, previous)["checkpoint_compared"])
        self.record(0, "advance", [1])
        with self.assertRaisesRegex(ValueError, "checkpoint changed"):
            audit(self.roots, CAP, self.family, previous)

    def test_recompute_all_derived_totals(self):
        self.record(0, "diagnostic", [1, 0])
        sql = [
            ("UPDATE trials SET status='crossed'", "trial result"),
            ("UPDATE mixture_state SET score_sum='[\"0\",\"1\"]'", "component state"),
            ("UPDATE clusters SET lower_bound='[\"1\",\"1\"]'", "cluster interval"),
            ("UPDATE budget SET next_trial=3", "ledger budget"),
            ("DELETE FROM members", "member assignment"),
            ("UPDATE trials SET alpha='[\"1\",\"2\"]'", "trial alpha"),
        ]
        path = self.roots[0] / "ledger.sqlite3"
        original = path.read_bytes()
        for mutation, reason in sql:
            with self.subTest(mutation=mutation):
                db = sqlite3.connect(path)
                try:
                    db.execute(mutation)
                    db.commit()
                finally:
                    db.close()
                with self.assertRaisesRegex(ValueError, reason):
                    self.read()
                path.write_bytes(original)


def chain_source(source):
    source = Path(source).resolve(strict=True)
    for name, expected in PINS.items():
        if digest((source / name).read_bytes()) != expected:
            raise SystemExit(f"source mismatch in {name}")
    sys.path.insert(0, str(source / "scripts"))
    return importlib.import_module("dev_retained_panel_ledger")


if __name__ == "__main__":
    if len(sys.argv) < 2:
        raise SystemExit("usage: python -B verify_chain.py /path/to/Trillionnium-Chain")
    producer = chain_source(sys.argv.pop(1))
    unittest.main(verbosity=2)
