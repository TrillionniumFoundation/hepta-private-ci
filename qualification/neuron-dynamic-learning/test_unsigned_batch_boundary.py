"""Source visibility guard for unsigned research batch entry points.

Native Rust compilation/test/Clippy remains mandatory. This regression preserves
the original two boundary cases at the stronger current test-only module fence.
"""

from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[2]
HOST = ROOT / "codex-rs" / "hepta-infer-worker-host" / "src"


class UnsignedWorkerBoundary(unittest.TestCase):
    def test_no_public_unsigned_batch_dispatch_or_reference_driver(self) -> None:
        owner = (HOST / "model_worker.rs").read_text(encoding="utf-8")
        batch = (HOST / "model_worker_batch.rs").read_text(encoding="utf-8")

        # Both modules are absent from production builds. Private test-only
        # modules also contain otherwise public implementation-local types.
        for module, source in (
            ("batch", "model_worker_batch.rs"),
            ("gated_cpu", "model_worker_gated.rs"),
        ):
            self.assertIn(
                f'#[cfg(test)]\n#[path = "{source}"]\nmod {module};',
                owner,
            )
            self.assertNotIn(f"pub mod {module};", owner)

        for name in (
            "NeuronFeatureBatchDriver",
            "NeuronFeatureBatchItemObservationV2",
        ):
            self.assertIn(f"#[cfg(test)]\npub(crate) use batch::{name};", owner)
            self.assertNotIn(f"pub use batch::{name};", owner)
        self.assertNotRegex(owner, r"(?m)^pub(?:\([^)]*\))?\s+use\s+gated_cpu::")

        for signature in (
            "trait NeuronFeatureBatchDriver",
            "fn run_neuron_features_batch(",
            "fn run_neuron_features_batch_receipts(",
        ):
            self.assertIn(f"pub(crate) {signature}", batch)
            self.assertNotIn(f"pub {signature}", batch)

    def test_v2_physical_execution_is_private_and_v1_abi_unchanged(self) -> None:
        owner = (HOST / "model_worker.rs").read_text(encoding="utf-8")
        shared = (HOST / "model_worker_shared_v2.rs").read_text(encoding="utf-8")
        self.assertIn("#[cfg(test)]\nimpl<D: ModelDriver> InferenceWorker<D> {", shared)
        self.assertIn("pub(crate) fn run_shared_neuron_features_batch_v2(", shared)
        self.assertNotIn("pub fn run_shared_neuron_features_batch_v2(", shared)
        self.assertIn("pub fn run_neuron_features(", owner)
        self.assertIn("pub fn run_neuron_features_receipt(", owner)


if __name__ == "__main__":
    unittest.main()
