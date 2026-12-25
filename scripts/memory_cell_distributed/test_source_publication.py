"""The source-root adapter keeps the network publication contract explicit."""

from pathlib import Path
import tempfile
import unittest

from network_fences import Fences
from source_bound_authority import SourceBoundAuthority


class SourcePublicationBoundaryTests(unittest.TestCase):
    def setUp(self):
        self.frontier = dict(scope="scope-a", epoch=1, revoked=[])
        self.placement = dict(
            scope="scope-a",
            cell_id="memory",
            node_id="worker-a",
            generation=0,
            manifest_sha256="a" * 64,
            roots=["b" * 64],
        )
        self.snapshot = dict(frontier=self.frontier, placement=self.placement)
        self.source_calls = []

        class Cut:
            def snapshot(inner, scope, cell):
                return self.snapshot

        def source(*_args, **_kwargs):
            self.source_calls.append("read")
            return dict(
                frontier=self.frontier,
                admissible_roots=["b" * 64],
                snapshot_sha256="c" * 64,
            )

        self.bound = SourceBoundAuthority(Cut(), "https://source:443", None, rpc=source)

    def test_source_roots_do_not_claim_current_parameter_publication(self):
        result = self.bound.snapshot("scope-a", "memory")
        self.assertEqual(result["publication"], "withdrawal_only")
        self.assertEqual(result["placement"], self.placement)
        self.assertEqual(set(self.snapshot), {"frontier", "placement"})
        with tempfile.TemporaryDirectory() as temporary:
            view, assigned = Fences(Path(temporary) / "fences.sqlite").observe(
                "scope-a", "memory", result
            )
            self.assertEqual(view.epoch, 1)
            self.assertEqual(assigned, self.placement)

    def test_extra_quorum_publication_cannot_claim_a_current_binding(self):
        self.snapshot["publication"] = "current"
        with self.assertRaises(ValueError):
            self.bound.snapshot("scope-a", "memory")
        self.assertEqual(self.source_calls, [])


if __name__ == "__main__":
    unittest.main()
