"""Keep file-level Rust test cfg out of the privileged production caller set."""

import importlib.util
from pathlib import Path
import sys
import unittest


SPEC = importlib.util.spec_from_file_location(
    "hepta_callers_inner_cfg_target",
    Path(__file__).with_name("verify_hepta_callers.py"),
)
CALLERS = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = CALLERS
SPEC.loader.exec_module(CALLERS)


class InnerCfgCallerTests(unittest.TestCase):
    def scan(self, source):
        return CALLERS._strip_cfg_test_items(CALLERS._strip_rust_non_code(source))

    def test_file_level_test_cfg_preserves_lines_and_removes_product_calls(self):
        source = "#![cfg(test)]\nfn fixture() { operations.attach(host); }\n"
        actual = self.scan(source)
        self.assertEqual(actual.strip(), "")
        self.assertEqual(len(actual), len(source))
        self.assertEqual(actual.count("\n"), source.count("\n"))

    def test_previous_inner_attributes_and_documentation_do_not_hide_test_cfg(self):
        source = (
            "//! qualification fixture\n"
            "#![allow(dead_code)]\n#![cfg(all(test, unix))]\n"
            "fn fixture() { operations.attach(host); }\n"
        )
        self.assertEqual(self.scan(source).strip(), "")

    def test_production_cfg_alternatives_keep_the_original_call(self):
        for expression in ("any(test, unix)", "not(test)", "unix"):
            with self.subTest(expression=expression):
                source = (
                    f"#![cfg({expression})]\nfn run() {{ operations.attach(host); }}"
                )
                self.assertIn("operations.attach(host)", self.scan(source))

    def test_later_inner_attribute_cannot_hide_an_earlier_production_item(self):
        source = "fn run() { operations.attach(host); }\n#![cfg(test)]\n"
        self.assertIn("operations.attach(host)", self.scan(source))

    def test_nested_inner_attribute_cannot_hide_an_outer_production_item(self):
        source = (
            "mod fixture { #![cfg(test)] fn test_only() {} }\n"
            "fn run() { operations.attach(host); }\n"
        )
        self.assertIn("operations.attach(host)", self.scan(source))

    def test_comments_and_strings_cannot_manufacture_file_level_cfg(self):
        source = (
            "// #![cfg(test)]\n"
            'const TEXT: &str = "#![cfg(test)]";\n'
            "fn run() { operations.attach(host); }\n"
        )
        self.assertIn("operations.attach(host)", self.scan(source))

    def test_unbalanced_leading_inner_attribute_is_rejected(self):
        with self.assertRaisesRegex(CALLERS.VerificationFailure, "inner attribute"):
            self.scan("#![cfg(test)\nfn fixture() { operations.attach(host); }")


if __name__ == "__main__":
    unittest.main()
