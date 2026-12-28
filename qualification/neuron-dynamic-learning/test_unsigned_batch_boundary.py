"""Source guards for managed unsigned execution and test-only reference paths.

Public backend traits remain extension interfaces. They are not permission to
call the managed Worker, and this static test is not a native authorization test.
"""

from pathlib import Path
import re
import unittest

ROOT = Path(__file__).resolve().parents[2]
HOST = ROOT / "codex-rs" / "hepta-infer-worker-host" / "src"


class UnsignedWorkerBoundary(unittest.TestCase):
    def test_no_public_unsigned_batch_dispatch_or_reference_driver(self) -> None:
        owner = (HOST / "model_worker.rs").read_text(encoding="utf-8")
        batch = (HOST / "model_worker_batch.rs").read_text(encoding="utf-8")
        shared = (HOST / "model_worker_shared_v2.rs").read_text(encoding="utf-8")
        for module, filename in (
            ("gated_cpu", "model_worker_gated.rs"),
            ("stem_shadow", "model_worker_stem_shadow.rs"),
        ):
            self.assertRegex(
                owner,
                rf"#\[cfg\(test\)\]\s*#\[path = \"{re.escape(filename)}\"\]\s*mod {module};",
            )
            self.assertNotRegex(owner, rf"\bpub(?:\(crate\))?\s+mod\s+{module}\b")
            self.assertNotRegex(owner, rf"\bpub\s+use\s+{module}::")

        # Keep current public backend extension contracts. Managed physical
        # dispatch is separate and remains inaccessible to external callers.
        for export in (
            "batch::NeuronFeatureBatchDriver;",
            "batch::NeuronFeatureBatchItemObservationV2;",
        ):
            self.assertIn(f"pub use {export}", owner)
        for signature in (
            "fn run_neuron_features_batch(",
            "fn run_neuron_features_batch_receipts(",
        ):
            self.assertIn(f"pub(crate) {signature}", batch)
            self.assertNotIn(f"pub {signature}", batch)
        self.assertRegex(
            shared,
            r"#\[cfg\(test\)\]\s*pub\(crate\) trait NeuronSharedFeatureBatchDriverV2:",
        )
        self.assertIn("pub(crate) fn run_shared_neuron_features_batch_v2(", shared)
        self.assertNotIn("pub fn run_shared_neuron_features_batch_v2(", shared)

    def test_physical_execution_stays_private_and_signed_owner_is_retained(
        self,
    ) -> None:
        owner = (HOST / "model_worker.rs").read_text(encoding="utf-8")
        signed = (HOST / "batched_neuron.rs").read_text(encoding="utf-8")
        execute = (HOST / "batched_neuron_execute.rs").read_text(encoding="utf-8")
        self.assertRegex(
            owner, r"#\[cfg\(test\)\]\s*pub\(crate\) fn run_neuron_features\("
        )
        for name in ("run", "run_neuron_features", "run_neuron_features_receipt"):
            self.assertIn(f"pub(crate) fn {name}(", owner)
            self.assertNotRegex(owner, rf"\bpub fn {name}\(")
        self.assertIn("pub struct AuthenticatedNeuronMicrobatchWorkerV1", signed)
        self.assertIn("pub fn new_batched(", signed)
        self.assertIn("FinalUseAuthority::with_verified_effect(", signed)
        self.assertIn(".claim_batch(&entries)", execute)
        self.assertIn("FinalUseAuthority::with_verified_effect_batch(", execute)
        self.assertLess(
            execute.index(".claim_batch(&entries)"),
            execute.index("FinalUseAuthority::with_verified_effect_batch("),
        )


if __name__ == "__main__":
    unittest.main()
