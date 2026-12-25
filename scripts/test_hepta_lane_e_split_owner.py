"""Original owner/type/module relationships for split Lane E declarations."""

from pathlib import Path
import tempfile
import unittest

from hepta_lane_e_source import declared_inherent_owner_source

SYMBOL = "codex_hepta_learning_ledger::LedgerWriter::append_unlearning"
PARENT = (
    'pub struct LedgerWriter;\n#[path = "production_unlearning.rs"]\nmod unlearning;\n'
)
CHILD = "use super::*;\nimpl LedgerWriter { pub fn append_unlearning(&mut self) {} }\n"


class SplitOwnerDeclarationTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.root = Path(self.directory.name)
        base = self.root / "codex-rs/demo/src"
        base.mkdir(parents=True)
        self.owner = base / "production.rs"
        self.source = base / "production_unlearning.rs"
        self.owner.write_text(PARENT, encoding="utf-8")
        self.source.write_text(CHILD, encoding="utf-8")

    def resolve(self):
        return declared_inherent_owner_source(
            self.source, self.owner, self.root, SYMBOL
        )

    def test_real_registered_owner_retains_both_exact_sources(self):
        self.assertEqual(self.resolve(), PARENT + "\n" + CHILD)
        self.source.write_text(
            CHILD.replace("super::*", "super::LedgerWriter"), encoding="utf-8"
        )
        self.assertEqual(
            self.resolve(),
            PARENT + "\n" + CHILD.replace("super::*", "super::LedgerWriter"),
        )

    def test_missing_wrong_conditional_or_nested_module_is_rejected(self):
        for parent in (
            "pub struct LedgerWriter;\nmod unlearning;\n",
            PARENT.replace("production_unlearning.rs", "different.rs"),
            PARENT.replace("#[path", "#[cfg(any())]\n#[path"),
            "pub struct LedgerWriter;\nmod hidden {" + PARENT.split("\n", 1)[1] + "}\n",
            "pub struct LedgerWriter;\n// "
            + PARENT.split("\n", 1)[1].replace("\n", "\n// "),
        ):
            with self.subTest(parent=parent):
                self.owner.write_text(parent, encoding="utf-8")
                self.assertIsNone(self.resolve())

    def test_owner_must_be_a_real_unconditional_type(self):
        for parent in (
            PARENT.replace("pub struct LedgerWriter;", "// pub struct LedgerWriter;"),
            PARENT.replace(
                "pub struct LedgerWriter;", "#[cfg(any())] pub struct LedgerWriter;"
            ),
            PARENT.replace(
                "pub struct LedgerWriter;", 'const FAKE: &str = "struct LedgerWriter;";'
            ),
            PARENT.replace("pub struct LedgerWriter;", "pub struct Other;"),
        ):
            with self.subTest(parent=parent):
                self.owner.write_text(parent, encoding="utf-8")
                self.assertIsNone(self.resolve())

    def test_public_method_must_be_inside_the_same_unconditional_inherent_impl(self):
        for child in (
            "use super::*; fn append_unlearning() {} impl LedgerWriter {}",
            CHILD.replace("impl LedgerWriter", "impl Other"),
            CHILD.replace("impl LedgerWriter", "#[cfg(any())] impl LedgerWriter"),
            CHILD.replace("pub fn", "fn"),
            CHILD.replace("impl LedgerWriter", "impl Trait for LedgerWriter"),
            CHILD.replace("pub fn", "#[cfg(any())] pub fn"),
        ):
            with self.subTest(child=child):
                self.source.write_text(child, encoding="utf-8")
                self.assertIsNone(self.resolve())

    def test_import_must_bind_the_actual_parent_type_without_shadowing(self):
        for child in (
            CHILD.replace("use super::*;", ""),
            CHILD.replace("use super::*;", "use other::LedgerWriter;"),
            CHILD.replace("use super::*;", "use super::*; use other::*;"),
            CHILD.replace("use super::*;", "use super::*; struct LedgerWriter;"),
            CHILD.replace("use super::*;", "use super::*; type LedgerWriter = Other;"),
            CHILD.replace("use super::*;", "#[cfg(any())] use super::*;"),
        ):
            with self.subTest(child=child):
                self.source.write_text(child, encoding="utf-8")
                self.assertIsNone(self.resolve())

    def test_cross_directory_cross_crate_and_same_file_paths_are_rejected(self):
        elsewhere = self.root / "codex-rs/other/src"
        elsewhere.mkdir(parents=True)
        foreign = elsewhere / self.owner.name
        foreign.write_text(PARENT, encoding="utf-8")
        self.assertIsNone(
            declared_inherent_owner_source(self.source, foreign, self.root, SYMBOL)
        )
        self.assertIsNone(
            declared_inherent_owner_source(self.owner, self.owner, self.root, SYMBOL)
        )
        self.assertIsNone(
            declared_inherent_owner_source(
                self.source, self.owner, self.root / "unrelated", SYMBOL
            )
        )

    def test_unknown_or_unclosed_syntax_cannot_establish_binding(self):
        for child in (CHILD + "/*", CHILD + "\nimpl", "#![allow(dead_code)]\n" + CHILD):
            with self.subTest(child=child):
                self.source.write_text(child, encoding="utf-8")
                self.assertIsNone(self.resolve())

    def test_comments_and_strings_cannot_forge_import_or_method(self):
        for child in (
            "// use super::*;\nimpl LedgerWriter { pub fn append_unlearning() {} }",
            'const FAKE: &str = "use super::*;"; impl LedgerWriter { pub fn append_unlearning() {} }',
            'use super::*; impl LedgerWriter { const FAKE: &str = "fn append_unlearning() {}"; }',
            "use super::*; impl LedgerWriter { /* pub fn append_unlearning() {} */ }",
        ):
            with self.subTest(child=child):
                self.source.write_text(child, encoding="utf-8")
                self.assertIsNone(self.resolve())

    def test_ambiguous_types_modules_or_methods_are_rejected(self):
        for parent, child in (
            (PARENT + "struct LedgerWriter;\n", CHILD),
            (PARENT + '#[path = "production_unlearning.rs"] mod duplicate;\n', CHILD),
            (PARENT, CHILD + "impl LedgerWriter { pub fn append_unlearning() {} }\n"),
        ):
            with self.subTest(parent=parent, child=child):
                self.owner.write_text(parent, encoding="utf-8")
                self.source.write_text(child, encoding="utf-8")
                self.assertIsNone(self.resolve())


if __name__ == "__main__":
    unittest.main()
