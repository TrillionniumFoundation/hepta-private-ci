"""Real Git checkout regressions for current native source observations."""

import json
import tempfile
import unittest
from copy import deepcopy
from pathlib import Path

import native_source_bindings as bindings


class QualifiedEntrypointTests(unittest.TestCase):
    def exists(self, source, symbol):
        return bindings.entrypoint_exists(Path("source.rs"), source.encode(), symbol)

    def test_inherent_and_generic_owners_bind_their_methods(self):
        self.assertTrue(
            self.exists("impl Owner { pub fn act(&self) {} }", "Owner::act")
        )
        self.assertTrue(
            self.exists(
                "impl<T: Bound> Owner<T> { pub(crate) async fn act(&self) {} }",
                "Owner::act",
            )
        )
        self.assertTrue(
            self.exists(
                "impl<T> Owner<T> where T: Bound { pub fn act<U>(&self, _: U) {} }",
                "Owner::act",
            )
        )

    def test_another_owner_or_nested_helper_does_not_supply_the_method(self):
        self.assertFalse(
            self.exists("struct Owner; impl Other { fn act() {} }", "Owner::act")
        )
        self.assertFalse(
            self.exists("impl Owner { fn wrapper() { fn act() {} } }", "Owner::act")
        )
        self.assertFalse(
            self.exists("impl Trait for Owner { fn act() {} }", "Trait::act")
        )

    def test_comments_and_literals_cannot_forge_an_impl(self):
        fragments = [
            "// impl Owner { fn act() {} }\n",
            "/* outer /* inner */ impl Owner { fn act() {} } */",
            'const TEXT: &str = r##"quoted " impl Owner { fn act() {} }"##;',
            'const TEXT: &str = "impl Owner { fn act() {} }";',
        ]
        for source in fragments:
            with self.subTest(source=source):
                self.assertFalse(self.exists(source, "Owner::act"))
                self.assertNotIn(
                    "act", bindings.identifiers(Path("source.rs"), source.encode())
                )

    def test_literal_braces_do_not_change_method_ownership(self):
        source = """impl Owner {
            fn first(&self) { let _ = '}'; let _ = "}"; let _ = r#"}"#; }
            fn act(&self) {}
        }"""
        self.assertTrue(self.exists(source, "Owner::act"))
        self.assertFalse(self.exists(source, "Other::act"))

    def test_combined_or_malformed_names_are_not_entrypoints(self):
        for symbol in (
            "first / second",
            "Owner::",
            "Owner::act::extra",
            "Owner::missing",
        ):
            with self.subTest(symbol=symbol):
                self.assertFalse(self.exists("impl Owner { fn act() {} }", symbol))

    def test_unterminated_noncode_is_rejected(self):
        for source in (
            "/* impl Owner { fn act() {} }",
            'r#"impl Owner { fn act() {} }',
        ):
            with self.subTest(source=source):
                with self.assertRaises(bindings.BindingError):
                    self.exists(source, "Owner::act")

    def test_unexpanded_macro_definitions_cannot_supply_an_impl(self):
        sources = [
            "macro_rules! unused { () => { impl Owner { fn act() {} } }; }",
            "macro_rules! unused ( () => { impl Owner { fn act() {} } }; );",
            "macro unused($value:tt) { impl Owner { fn act() {} } }",
            "macro unused { () => { impl Owner { fn act() {} } } }",
        ]
        for source in sources:
            with self.subTest(source=source):
                self.assertFalse(self.exists(source, "Owner::act"))

    def test_discarded_macro_token_trees_cannot_supply_declarations(self):
        for opening, closing in (("(", ")"), ("[", "]"), ("{", "}")):
            call = f"crate::discard!{opening}impl Owner {{ fn act() {{}} }}{closing};"
            inside = f"impl Owner {{ discard!{opening}fn act() {{}}{closing}; }}"
            for source in (call, inside):
                with self.subTest(source=source):
                    self.assertFalse(self.exists(source, "Owner::act"))
        self.assertFalse(
            self.exists(
                "#[discard(impl Owner { fn act() {} })] struct Other;", "Owner::act"
            )
        )

    def test_real_methods_remain_visible_next_to_macro_tokens(self):
        source = """macro_rules! unused { () => { impl Other { fn act() {} } }; }
        crate::discard!([({ impl Other { fn act() {} } })]);
        impl Owner {
            r#discard!(fn hidden() { let _ = "})]"; /* ) */ });
            #[allow(unused)] pub fn act(&self) { another!({ [()] }); }
        }"""
        self.assertTrue(self.exists(source, "Owner::act"))
        self.assertFalse(self.exists(source, "Owner::hidden"))
        self.assertFalse(self.exists(source, "Other::act"))

    def test_unbalanced_macro_token_trees_are_rejected(self):
        for source in (
            "discard!(impl Owner { fn act() {} }",
            "discard!([)]); impl Owner { fn act() {} }",
            "macro_rules! unused { () => { impl Owner { fn act() {} } };",
            "macro unused($value:tt); impl Owner { fn act() {} }",
        ):
            with self.subTest(source=source):
                with self.assertRaises(bindings.BindingError):
                    self.exists(source, "Owner::act")


class CurrentNativeBindingTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        self.source = self.root / "native/demo/lib.rs"
        self.source.parent.mkdir(parents=True)
        self.source.write_text("pub struct Demo;\n", encoding="utf-8")
        self.registry = self.root / "docs/modules/SOURCE_BINDINGS.json"
        self.registry.parent.mkdir(parents=True)
        self.registry.write_text(
            json.dumps(
                {
                    "bindings": [
                        {"module": "demo", "declaredRoots": ["native/demo"]},
                    ]
                }
            ),
            encoding="utf-8",
        )
        other = self.root / "native/other/lib.rs"
        other.parent.mkdir(parents=True)
        other.write_text("pub struct Demo;\n", encoding="utf-8")
        bindings.git(self.root, "init", "-q")
        self.commit()
        self.rows = [
            {
                "module": "demo",
                "path": "native/demo/lib.rs",
                "blobSha": bindings.git_blob(self.source.read_bytes()),
                "exports": ["Demo"],
            }
        ]

    def commit(self):
        bindings.git(self.root, "add", ".")
        bindings.git(
            self.root,
            "-c",
            "user.name=Binding Test",
            "-c",
            "user.email=binding-test@example.invalid",
            "commit",
            "-qm",
            "fixture",
        )

    def observe(self):
        return bindings.observe_native_bindings(self.root, self.rows, ["demo"])

    def test_committed_implementation_evolves_without_rewriting_history(self):
        first = self.observe()
        self.source.write_text(
            "pub struct Demo { pub revision: u64 }\n", encoding="utf-8"
        )
        self.commit()
        current = self.observe()
        self.assertNotEqual(current["sourceSha"], first["sourceSha"])
        self.assertNotEqual(current["sourceTree"], first["sourceTree"])
        self.assertEqual(
            current["sourceSha"],
            bindings.git(self.root, "rev-parse", "HEAD").decode().strip(),
        )
        self.assertEqual(
            current["observations"],
            [
                {
                    **self.rows[0],
                    "blobSha": bindings.git_blob(self.source.read_bytes()),
                    "historicalBlobSha": self.rows[0]["blobSha"],
                }
            ],
        )
        self.assertNotEqual(
            current["observations"][0]["blobSha"], self.rows[0]["blobSha"]
        )
        self.assertFalse(current["productExecutionProved"])

    def test_uncommitted_or_staged_source_is_not_attributed_to_head(self):
        self.source.write_text(
            "pub struct Demo { pub changed: bool }\n", encoding="utf-8"
        )
        with self.assertRaisesRegex(bindings.BindingError, "uncommitted native source"):
            self.observe()
        bindings.git(self.root, "add", "native/demo/lib.rs")
        with self.assertRaisesRegex(bindings.BindingError, "uncommitted native source"):
            self.observe()

    def test_removed_export_cannot_survive_only_as_a_comment_or_string(self):
        self.source.write_text(
            '// pub struct Demo;\npub const TEXT: &str = "Demo";\n', encoding="utf-8"
        )
        self.commit()
        with self.assertRaisesRegex(bindings.BindingError, "missing native symbols"):
            self.observe()

    def test_registered_owner_and_committed_ownership_are_required(self):
        wrong = deepcopy(self.rows)
        wrong[0]["path"] = "native/other/lib.rs"
        with self.assertRaisesRegex(
            bindings.BindingError, "outside declared module roots"
        ):
            bindings.observe_native_bindings(self.root, wrong, ["demo"])
        self.registry.write_text('{"bindings": []}', encoding="utf-8")
        with self.assertRaisesRegex(
            bindings.BindingError, "uncommitted module ownership"
        ):
            self.observe()
