"""Exercise the real source-owner boundary against the generated Source enum."""

import re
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
BOUNDARY_ID = "cell_q24_original_source_receipt_create"
CRATE_ROOT = "codex-rs/hepta-agentd/src/lib.rs"
PROFILE = "codex-rs/hepta-agentd/src/cell_q24_profile_dataset.rs"
OWNER = "codex-rs/hepta-agentd/src/cell_q24_source_receipt_owner.rs"
OWNER_FILES = "codex-rs/hepta-agentd/src/cell_q24_source_owner_files.rs"
PROTO = "codex-rs/config/src/thread_config/proto/codex.thread_config.v1.rs"
CARGO = "codex-rs/hepta-agentd/Cargo.toml"
PRIVATE_ALIAS = "FileWitnessSourceOwner"
REJECTION = f"{BOUNDARY_ID}: unsupported local authority type shadowing"


class SourceOwnerAliasBoundaryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.boundary = next(
            boundary
            for boundary in _boundary_rows(_load_manifest(ROOT / "CALLERS.toml"))
            if boundary.identifier == BOUNDARY_ID
        )
        if not cls.boundary.receiver_nominal:
            raise AssertionError("the real nominal boundary must remain enabled")
        if cls.boundary.product_callers:
            raise AssertionError("the real boundary must retain its empty product set")
        cls.sources = {
            relative: (ROOT / relative).read_text(encoding="utf-8")
            for relative in sorted(
                (
                    CRATE_ROOT,
                    PROFILE,
                    cls.boundary.definition_path,
                    OWNER,
                    OWNER_FILES,
                    PROTO,
                )
            )
        }
        cls.cargo = (ROOT / CARGO).read_text(encoding="utf-8")

    def verify_sources(self, sources):
        with tempfile.TemporaryDirectory(
            prefix="source-owner-alias-boundary-"
        ) as directory:
            root = Path(directory)
            for relative, code in {**sources, CARGO: self.cargo}.items():
                path = root / relative
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(code, encoding="utf-8")
            index = {
                relative: _strip_cfg_test_items(_strip_rust_non_code(code))
                for relative, code in sorted(sources.items())
            }
            return _verify_boundary(
                root,
                self.boundary,
                index,
                (),
                raw_source_index=sources,
            )

    def test_private_owner_alias_does_not_capture_generated_source_enum(self):
        self.assertIn("pub enum Source {", self.sources[PROTO])
        self.assertIn(
            f"type {PRIVATE_ALIAS} = "
            "OriginalCellQ24SourceReceiptOwnerV1<FileAnchorWitnessStore>;",
            self.sources[OWNER_FILES],
        )
        result = self.verify_sources(self.sources)
        self.assertEqual(result["productCallers"], [])

    def test_original_broad_alias_reproduces_nominal_rejection(self):
        current = self.sources[OWNER_FILES]
        broad_alias = re.sub(rf"\b{PRIVATE_ALIAS}\b", "Source", current)
        self.assertNotEqual(broad_alias, current)
        with self.assertRaisesRegex(VerificationFailure, re.escape(REJECTION)):
            self.verify_sources({**self.sources, OWNER_FILES: broad_alias})

    def test_local_authority_shadowing_still_fails_closed(self):
        local_shadow = (
            "fn local_authority_shadow() {\n"
            "    struct OriginalCellQ24SourceReceiptOwnerV1;\n"
            "}\n"
        )
        with self.assertRaisesRegex(VerificationFailure, re.escape(REJECTION)):
            self.verify_sources(
                {
                    **self.sources,
                    "codex-rs/hepta-agentd/src/local_authority_shadow.rs": local_shadow,
                }
            )


if __name__ == "__main__":
    unittest.main()
