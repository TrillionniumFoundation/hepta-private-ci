"""Keep root and opt-in public namespace inventories independently complete."""

import tempfile
from pathlib import Path
import unittest
from unittest.mock import patch

import test_hepta_implementation_maps as fixtures

maps = fixtures.maps


class NamespaceInventoryTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name).resolve()
        self.source = self.root / "owner" / "src"
        self.source.mkdir(parents=True)
        patcher = patch.object(maps, "ROOT", self.root)
        patcher.start()
        self.addCleanup(patcher.stop)

    def write(self, name, text):
        path = self.source / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")

    def test_namespace_does_not_change_or_hide_the_root_inventory(self):
        self.write("lib.rs", "pub fn publish() {}\npub mod checkpointed;\n")
        self.write(
            "checkpointed.rs",
            "pub fn publish() {}\npub fn validated() {}\nfn private() {}\n",
        )
        self.assertEqual(maps.public_rust_functions("owner"), {"publish"})
        self.assertEqual(
            maps.public_rust_functions("owner", "checkpointed"),
            {"publish", "validated"},
        )

    def test_literal_public_namespace_path_uses_original_reexport_rules(self):
        self.write(
            "lib.rs",
            '#[path = "opt_in.rs"]\npub mod checkpointed;\n',
        )
        self.write(
            "opt_in.rs",
            '#[path = "implementation.rs"]\nmod inner;\n'
            "pub use inner::run as publish;\npub use inner::Record;\n",
        )
        self.write(
            "implementation.rs",
            "pub fn run() {}\npub struct Record;\nimpl Record { pub fn method() {} }\n",
        )
        self.assertEqual(
            maps.public_rust_functions("owner", "checkpointed"), {"publish"}
        )

    def test_private_restricted_and_duplicate_namespace_declarations_are_rejected(self):
        self.write("checkpointed.rs", "pub fn publish() {}\n")
        for declarations in (
            "mod checkpointed;",
            "pub(crate) mod checkpointed;",
            "pub(super) mod checkpointed;",
            "pub mod checkpointed; pub mod checkpointed;",
        ):
            with self.subTest(declarations=declarations):
                self.write("lib.rs", declarations + "\n")
                with self.assertRaisesRegex(ValueError, "unique public Rust module"):
                    maps.public_rust_functions("owner", "checkpointed")

    def test_namespace_paths_cannot_escape_or_use_ambiguous_source_attributes(self):
        self.write("first.rs", "pub fn publish() {}\n")
        self.write("second.rs", "pub fn publish() {}\n")
        self.write(
            "lib.rs",
            '#[path = "first.rs"]\n#[path = "second.rs"]\npub mod checkpointed;\n',
        )
        with self.assertRaisesRegex(ValueError, "ambiguous Rust module path"):
            maps.public_rust_functions("owner", "checkpointed")
        for namespace in ("", "checkpointed::nested", "../checkpointed", 7):
            with self.subTest(namespace=namespace):
                with self.assertRaisesRegex(
                    ValueError, "invalid public function namespace"
                ):
                    maps.public_rust_functions("owner", namespace)


class NamespaceQualificationTests(unittest.TestCase):
    def prepare(self, extra_source=""):
        fixture = fixtures.SourceIdentityTests()
        fixture.setUp()
        self.addCleanup(fixture.doCleanups)
        fixture.write(
            "src/alpha/src/checkpointed.rs", "pub fn publish() {}\n" + extra_source
        )
        fixture.closed_public_inventory(
            "pub fn calculate() {}\npub mod checkpointed;\n"
        )
        fixture.rows["alpha"]["operations"].append(
            {
                "operation": "checkpointed_publish",
                "nativeSymbol": "publish",
                "nativeNamespace": "checkpointed",
                "sourcePath": "src/alpha/src/checkpointed.rs",
                "tests": [],
                "delegatedCallees": [],
            }
        )
        fixture.change_maps()
        return fixture

    def test_complete_root_and_namespace_pass_original_qualification(self):
        fixture = self.prepare()
        fixture.verify()

    def test_omitted_namespace_function_fails_original_qualification(self):
        fixture = self.prepare("pub fn omitted() {}\n")
        with self.assertRaisesRegex(
            SystemExit, "inventory differs in checkpointed: missing=\\['omitted'\\]"
        ):
            fixture.verify()

    def test_namespace_mapping_cannot_replace_a_required_root_mapping(self):
        fixture = self.prepare("pub fn calculate() {}\n")
        fixture.rows["alpha"]["operations"][0]["nativeNamespace"] = "checkpointed"
        fixture.change_maps()
        with self.assertRaisesRegex(
            SystemExit, "inventory differs: missing=\\['calculate'\\]"
        ):
            fixture.verify()

    def test_absent_and_malformed_namespace_mappings_fail_qualification(self):
        fixture = self.prepare()
        for namespace in ("missing", None, "", 7):
            with self.subTest(namespace=namespace):
                fixture.rows["alpha"]["operations"][-1]["nativeNamespace"] = namespace
                fixture.change_maps()
                with self.assertRaises(SystemExit):
                    fixture.verify()


if __name__ == "__main__":
    unittest.main()
