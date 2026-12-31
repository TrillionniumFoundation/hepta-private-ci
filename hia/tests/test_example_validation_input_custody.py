"""Regression coverage for the shared native helper's input-reset boundary."""
from pathlib import Path
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_example_validation_abi as gate


class NativeInputCustodyTests(unittest.TestCase):
    def setUp(self):
        self.library = Path("/native")
        self.arguments = SimpleNamespace(build_profile="current-locked")
        self.report = {"inputs": {"/tool/rustc": "a" * 64, "/tool/python": "b" * 64}}

    def test_prior_tools_and_full_native_inputs_survive_shared_reset(self):
        def original_helper(library, source, profile, report):
            self.assertEqual(library, self.library / "network_host.so")
            self.assertEqual(source, gate.ROOT / "hia/network_host.hepta")
            self.assertEqual(profile, "current-locked")
            report["inputs"] = {"/native/example_validation.so": "c" * 64,
                                "/tool/rustc": "a" * 64}
            report["native_build"] = {"profile": profile, "module_count": 166}
            report["compiler_sha256"] = "d" * 64

        with patch.object(gate, "native_inputs", original_helper):
            gate.admit_native_build(self.library, self.arguments, self.report)
        self.assertEqual(self.report["inputs"], {
            "/tool/rustc": "a" * 64, "/tool/python": "b" * 64,
            "/native/example_validation.so": "c" * 64,
        })
        self.assertEqual(self.report["native_build"], {
            "profile": "current-locked", "module_count": 166,
        })
        self.assertEqual(self.report["compiler_sha256"], "d" * 64)

    def test_partial_native_inputs_survive_original_admission_failure(self):
        failure = RuntimeError("original native admission failed")

        def original_helper(library, source, profile, report):
            report["inputs"] = {"/native/build.json": "c" * 64}
            raise failure

        with patch.object(gate, "native_inputs", original_helper):
            with self.assertRaises(RuntimeError) as caught:
                gate.admit_native_build(self.library, self.arguments, self.report)
        self.assertIs(caught.exception, failure)
        self.assertEqual(self.report["inputs"], {
            "/tool/rustc": "a" * 64, "/tool/python": "b" * 64,
            "/native/build.json": "c" * 64,
        })
        self.assertNotIn("native_build", self.report)

    def test_conflicting_identity_rejected_without_replacing_prior_pin(self):
        def original_helper(library, source, profile, report):
            report["inputs"] = {"/tool/rustc": "e" * 64, "/native/build.json": "c" * 64}

        with patch.object(gate, "native_inputs", original_helper):
            with self.assertRaisesRegex(AssertionError, "conflicting native input identities"):
                gate.admit_native_build(self.library, self.arguments, self.report)
        self.assertEqual(self.report["inputs"], {
            "/tool/rustc": "a" * 64, "/tool/python": "b" * 64,
            "/native/build.json": "c" * 64,
        })


if __name__ == "__main__":
    unittest.main()
