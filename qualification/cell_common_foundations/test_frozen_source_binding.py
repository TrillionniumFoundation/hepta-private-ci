"""Keep the PR5343 reference separate from the current HCSN implementation."""

from pathlib import Path
import unittest

from qualification.cell_common_foundations.temporal import (
    FrozenTemporalKernel,
    verify_hcsn_source,
)
from qualification.hcsn_differentiable.frozen_pr5343_v1.network import (
    ContinuousSpikingNetwork as ReferenceNetwork,
)
from qualification.hcsn_differentiable.network import (
    ContinuousSpikingNetwork as CurrentNetwork,
)


class FrozenSourceBindingTests(unittest.TestCase):
    def test_original_source_guard_rejects_current_implementation_as_pr5343(self):
        current = Path(__file__).resolve().parents[1] / "hcsn_differentiable"
        with self.assertRaisesRegex(ValueError, "differs"):
            verify_hcsn_source(current)

    def test_reference_consumer_constructs_the_separate_fixed_source_class(self):
        kernel = FrozenTemporalKernel("hcsn", 13)
        self.assertIs(kernel.model.__class__, ReferenceNetwork)
        self.assertIsNot(kernel.model.__class__, CurrentNetwork)
        self.assertEqual(
            kernel.source["commit"],
            "bb048cb811c2b755b7e54e97d24c63ec7ec8d1b7",
        )


if __name__ == "__main__":
    unittest.main()
