"""Exercise the real caller boundary against the current training-stage sources."""

import tempfile
import unittest
from pathlib import Path

from verify_hepta_callers import (
    VerificationFailure,
    _boundary_rows,
    _load_manifest,
    _strip_cfg_test_items,
    _strip_rust_non_code,
    _verify_boundary,
)


ROOT = Path(__file__).resolve().parents[1]
BOUNDARY_ID = "cell_q24_original_training_batch_binding"
CALLER = "codex-rs/hepta-agentd/src/cell_q24_profile_training_stage.rs"
PARENT = "codex-rs/hepta-agentd/src/cell_q24_training_stage.rs"


class TrainingBatchGuardTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.boundary = next(
            boundary
            for boundary in _boundary_rows(_load_manifest(ROOT / "CALLERS.toml"))
            if boundary.identifier == BOUNDARY_ID
        )
        cls.sources = {
            relative: (ROOT / relative).read_text(encoding="utf-8")
            for relative in (cls.boundary.definition_path, PARENT, CALLER)
        }

    def verify_caller(self, caller):
        sources = {**self.sources, CALLER: caller}
        with tempfile.TemporaryDirectory(prefix="training-batch-guard-") as directory:
            root = Path(directory)
            for relative, code in sources.items():
                path = root / relative
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(code, encoding="utf-8")
            index = {
                relative: _strip_cfg_test_items(_strip_rust_non_code(code))
                for relative, code in sources.items()
            }
            return _verify_boundary(
                root,
                self.boundary,
                index,
                (),
                raw_source_index=sources,
            )

    def test_current_training_and_readback_guard_satisfy_the_real_boundary(self):
        result = self.verify_caller(self.sources[CALLER])
        self.assertEqual(result["productCallers"], [CALLER])

    def test_removing_real_batch_guards_is_rejected(self):
        guard = "        self.training.require_profiled_batch(batch)?;\n"
        caller = self.sources[CALLER]
        self.assertEqual(caller.count(guard), 2)
        with self.assertRaisesRegex(VerificationFailure, "caller set mismatch"):
            self.verify_caller(caller.replace(guard, ""))

    def test_a_different_material_batch_is_rejected(self):
        producer = "source.material.batch()"
        caller = self.sources[CALLER]
        self.assertEqual(caller.count(producer), 2)
        with self.assertRaises(VerificationFailure) as raised:
            self.verify_caller(
                caller.replace(producer, "source.other_material.batch()")
            )
        self.assertIn(
            "lacks guard marker 'source.material.batch()'",
            str(raised.exception),
        )


if __name__ == "__main__":
    unittest.main()
