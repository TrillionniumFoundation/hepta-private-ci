import ast
import runpy
import tomllib
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class HeptaBuildProfileParityTests(unittest.TestCase):
    def test_generated_binaries_receive_the_library_feature_profile(self):
        # Exercise generated attributes rather than prescribing the expression
        # spelling. Explicit tool profiles may differ; ordinary binaries must
        # still inherit their library's complete feature list.
        recorder = runpy.run_path(
            ROOT / ".github/scripts/test_run_bazel_binary_features.py"
        )["MacroRecorder"]
        targets = recorder(
            {"app": "src/main.rs", "worker": "src/bin/worker.rs"}
        ).generate(crate_features=["server", "transport"])
        self.assertEqual(targets["probe"]["crate_features"], ["server", "transport"])
        for binary in ("app", "worker"):
            with self.subTest(binary=binary):
                self.assertEqual(
                    targets[binary].get("crate_features", []),
                    targets["probe"]["crate_features"],
                )
                self.assertEqual(
                    targets[binary + "-bin-unit-tests-bin"]["crate_features"],
                    targets["probe"]["crate_features"],
                )

    def test_agentd_product_and_qualification_match_actual_cargo_features(self):
        package = ROOT / "codex-rs/hepta-agentd"
        manifest = tomllib.loads((package / "Cargo.toml").read_text(encoding="utf-8"))
        recorder_type = runpy.run_path(
            ROOT / ".github/scripts/test_run_bazel_binary_features.py"
        )["MacroRecorder"]
        recorder = recorder_type(
            {entry["name"]: entry["path"] for entry in manifest["bin"]}, package=package
        )
        scope = recorder.scope | {
            "load": lambda *args: None,
            "exports_files": lambda *args, **kwargs: None,
        }
        build_source = (package / "BUILD.bazel").read_text(encoding="utf-8")
        exec(compile(build_source, str(package / "BUILD.bazel"), "exec"), scope)

        def closure(requested):
            result = set()
            pending = list(requested)
            while pending:
                feature = pending.pop()
                if feature in result or "/" in feature or feature.startswith("dep:"):
                    continue
                self.assertIn(feature, manifest["features"])
                result.add(feature)
                pending.extend(manifest["features"][feature])
            result.discard("default")
            return result

        targets = {name: attrs for name, (_, attrs) in recorder.targets.items()}
        product = closure(["default"])
        self.assertEqual(set(targets["hepta-agentd"]["crate_features"]), product)
        for binary in manifest["bin"]:
            with self.subTest(binary=binary["name"]):
                self.assertEqual(
                    set(targets[binary["name"]].get("crate_features", [])), product
                )
        # Preserve the original profile control for every explicit qualification
        # library, executable, and harness. The current BUILD shares a feature
        # constant, so inspect evaluated attributes instead of AST spelling.
        qualification = closure(["qualification-cognitive-write"])
        # Keep the five original qualification targets exact. Current also
        # declares explicit read-only, desktop, and standalone-operation
        # profiles, each checked against its own Cargo feature closure.
        original_qualification = {
            "hepta-agentd-cognitive-write-qualification-lib",
            "native-memory-daemon-example",
            "hepta-agentd-cognitive-write-qualification-test-bin",
            "hepta-agentd-cognitive-product-qualification-bin",
            "hepta-agentd-cognitive-product-qualification-test-bin",
        }
        current_profiles = {
            "hepta-agentd-cognitive-readonly-product-lib": ([], True),
            "hepta-agentd-cognitive-readonly-product-bin": ([], True),
            "hepta-agentd-cognitive-readonly-product-test-bin": ([], True),
            "hepta-agentd-desktop-objective": (["desktop-objective-ui", "production-cognitive-write"], False),
            "hepta-agentd-desktop-objective-test-lib": (["desktop-objective-ui", "production-cognitive-write"], True),
            "hepta-agentd-desktop-objective-test-bin": (["desktop-objective-ui", "production-cognitive-write"], True),
            "hepta-agentd-standalone-operations-qualification-lib": (["qualification-standalone-operations", "production-cognitive-write"], True),
            "hepta-agentd-standalone-operations-qualification-test-bin": (["qualification-standalone-operations", "production-cognitive-write"], True),
        }
        qualification_targets = []
        for statement in ast.parse(build_source).body:
            if not isinstance(statement, ast.Expr) or not isinstance(
                statement.value, ast.Call
            ):
                continue
            call = statement.value
            if not isinstance(call.func, ast.Name) or call.func.id not in {
                "rust_library",
                "rust_binary",
                "rust_test",
            }:
                continue
            fields = {field.arg: field.value for field in call.keywords}
            name = ast.literal_eval(fields["name"])
            qualification_targets.append(name)
            with self.subTest(qualification=name):
                kind, attributes = recorder.targets[name]
                self.assertEqual(kind, call.func.id)
                expected = qualification if name in original_qualification else closure(current_profiles[name][0])
                self.assertEqual(
                    set(attributes.get("crate_features", [])), expected
                )
                if kind in {"rust_library", "rust_binary"}:
                    expected_testonly = True if name in original_qualification else current_profiles[name][1]
                    self.assertIs(attributes.get("testonly", False), expected_testonly)
        self.assertEqual(set(qualification_targets), original_qualification | set(current_profiles))
        self.assertTrue(qualification_targets)
        self.assertEqual(len(qualification_targets), len(set(qualification_targets)))
        self.assertNotIn("qualification-legacy-learning-write", product)


if __name__ == "__main__":
    unittest.main()
