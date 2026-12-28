"""Exercise coverage joins against independent, real immutable Git fixtures."""

import contextlib
import hashlib
import io
import json
from pathlib import Path
import subprocess
import tempfile
import unittest

from hepta_module_registry import _main, compare_registry
from hepta_workspace_coverage import workspace_coverage


class WorkspaceCoverageTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.git("init", "-q")
        self.git("config", "maintenance.auto", "false")
        self.git("config", "gc.auto", "0")
        self.write(
            "codex-rs/Cargo.toml",
            """[workspace]
members = ["domain", "client", "bridge"]
exclude = ["support"]
[workspace.dependencies]
codex-bridge = { path = "bridge" }
""",
        )
        for folder, name in (
            ("domain", "codex-hepta-domain"),
            ("client", "codex-client"),
            ("bridge", "codex-bridge"),
            ("auto", "codex-auto"),
            ("support", "codex-support"),
            ("domain/fuzz", "codex-hepta-fuzz"),
        ):
            self.write(
                f"codex-rs/{folder}/Cargo.toml",
                f'''[package]
name = "{name}"
version = "0.1.0"
[features]
hia-native = []
''',
            )
            self.write(
                f"codex-rs/{folder}/src/lib.rs", "// source input, not executed\n"
            )
        self.append(
            "codex-rs/domain/fuzz/Cargo.toml", '\n[workspace]\nmembers = ["."]\n'
        )
        self.write(
            "codex-rs/domain/Cargo.toml",
            """[package]
name = "codex-hepta-domain"
version = "0.1.0"
[features]
default = ["normal"]
normal = ["hia-native"]
hia-native = ["dep:codex-bridge", "codex-bridge/alpha"]
[dependencies]
codex-bridge = { workspace = true, optional = true }
auto-alias = { package = "codex-auto", path = "../auto" }
[dev-dependencies]
codex-support = { path = "../support" }
""",
        )
        self.append("codex-rs/bridge/Cargo.toml", 'alpha = ["hia-native"]\n')
        self.write(
            "codex-rs/bridge/build.rs",
            """fn main() {
if std::env::var_os("CARGO_FEATURE_ALPHA").is_some() { link_native("alpha"); }
panic!("inventory must never execute build scripts");
}
""",
        )
        self.write("codex-rs/client/build.rs", 'fn main() { link_native("beta"); }\n')
        self.json(
            "docs/modules/MODULES.json",
            {
                "modules": [
                    {
                        "id": "demo.domain",
                        "owner": "declared-owner",
                        "rootBindings": [{"path": "codex-rs/domain"}],
                    },
                    {
                        "id": "demo.other",
                        "rootBindings": [{"path": "canonical/client"}],
                    },
                ]
            },
        )
        self.bindings = [
            {"packagePath": "codex-rs/domain", "module": "demo.domain"},
            {"packagePath": "codex-rs/domain/fuzz", "module": "demo.domain"},
        ]
        self.save_bindings()
        self.json(
            "canonical/client/BINDING.json",
            {
                "schema_version": 1,
                "module": "demo.other",
                "declared_root": "canonical/client",
                "implementation_root": "codex-rs/client",
                "binding_mode": "canonical_alias",
                "duplicate_cargo_package_created": False,
                "model_authority": False,
                "provider_authority": False,
                "source_evidence_paths": ["codex-rs/auto/src/lib.rs"],
            },
        )
        self.json(
            "hia/toolchain.json",
            {
                "schema": "codex.hia.toolchain.v1",
                "revision": "a" * 40,
                "target": "x86_64-unknown-linux-gnu",
                "modules": ["alpha", "beta", "frozen"],
            },
        )
        roles = []
        for name, owner in (("alpha", "bridge"), ("beta", "client"), ("frozen", None)):
            source = f"fixture {name}\n"
            self.write(f"hia/{name}.hepta", source)
            roles.append(
                {
                    "module": name,
                    "hia_source": f"hia/{name}.hepta",
                    "source_sha256": hashlib.sha256(source.encode()).hexdigest(),
                    "entry_profile": "borrowed-buffers-u32-v1",
                    "role": "current_opt_in_production"
                    if owner
                    else "retained_oracle_only",
                    "production_link_sites": [f"codex-rs/{owner}/build.rs"]
                    if owner
                    else [],
                }
            )
        roles[0].update(
            consumer_packages=[
                {"package": "codex-hepta-domain", "path": "codex-rs/domain"}
            ],
            api_link_only_packages=[
                {"package": "codex-client", "path": "codex-rs/client"}
            ],
            product_runtime_caller_evidence={
                "status": "OPEN",
                "observed_external_production_runtime_traces": 0,
            },
        )
        self.json(
            "hia/joint_module_roles.json",
            {"schema": "codex.hia.joint-module-roles.v1", "modules": roles},
        )
        self.write(
            "hia/validate.py", 'raise RuntimeError("never execute historical code")\n'
        )
        self.revision = self.commit()

    def git(self, *args):
        return subprocess.check_output(
            ["git", "-C", str(self.root), *args], text=True
        ).strip()

    def write(self, relative, text):
        path = self.root / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)

    def append(self, relative, text):
        path = self.root / relative
        path.write_text(path.read_text() + text)

    def json(self, relative, value):
        self.write(relative, json.dumps(value))

    def save_bindings(self):
        self.json(
            "docs/modules/CARGO_BINDINGS.json",
            {
                "schema": "hepta.cargo-module-binding.v1",
                "bindings": self.bindings,
            },
        )

    def commit(self):
        self.git("add", ".")
        self.git(
            "-c",
            "user.name=coverage fixture",
            "-c",
            "user.email=fixture@example.invalid",
            "commit",
            "-qm",
            "independent coverage inputs",
        )
        return self.git("rev-parse", "HEAD")

    def test_workspace_and_native_selection_are_distinct_from_ownership(self):
        report = workspace_coverage(self.root, self.revision)
        self.assertEqual(
            report["summary"],
            {
                "canonicalModules": 2,
                "workspaceMembers": 4,
                "explicitMembers": 3,
                "automaticMembers": 1,
                "explicitlyBoundMembers": 1,
                "unboundMembers": 3,
                "explicitBoundMembers": 1,
                "explicitUnboundMembers": 2,
                "unresolvedBindingMembers": 0,
                "nativeConsumerMembers": 2,
                "nativeLinkOwnerMembers": 2,
                "declaresNativeFeature": 4,
                "localDefaultEnablesNative": 1,
            },
        )
        rows = {r["package"]: r for r in report["packages"]}
        self.assertEqual(
            rows["codex-client"]["canonicalBinding"],
            {"status": "unbound", "modules": []},
        )
        self.assertEqual(
            rows["codex-client"]["sourceEvidence"],
            [{"module": "demo.other", "path": "codex-rs/client"}],
        )
        self.assertEqual(rows["codex-client"]["hia"]["consumerModules"], ["beta"])
        self.assertEqual(rows["codex-client"]["hia"]["apiLinkOnlyModules"], ["alpha"])
        self.assertEqual(rows["codex-auto"]["membership"], "automatic")
        self.assertEqual(rows["codex-auto"]["hia"]["consumerModules"], [])
        self.assertEqual(
            rows["codex-hepta-domain"]["qualification"],
            {
                "status": "unknown",
                "installedRuntime": "unknown",
                "oldLanguageRetirement": "unknown",
            },
        )
        self.assertEqual(
            report["bindingsOutsideWorkspace"],
            [{"path": "codex-rs/domain/fuzz", "modules": ["demo.domain"]}],
        )
        self.assertEqual(
            report["dependencyGraph"]["nonMemberOwners"],
            [{"path": "codex-rs/support", "package": "codex-support"}],
        )
        self.assertIn(
            {
                "dependency": "codex-support",
                "consumer": "codex-hepta-domain",
                "testOnly": True,
            },
            report["dependencyGraph"]["edges"],
        )
        evidence = report["nativeSelection"]["runtimeCallerEvidence"]
        self.assertEqual(
            evidence[0]["evidence"],
            {"status": "OPEN", "observed_external_production_runtime_traces": 0},
        )
        self.assertEqual(evidence[1]["evidence"], {"status": "unknown"})
        self.assertEqual(compare_registry(self.root)["boundCrateCount"], 2)
        self.assertEqual(compare_registry(self.root)["status"], "aligned")

    def test_exact_inputs_ignore_dirty_worktree_and_are_reproducible(self):
        expected = workspace_coverage(self.root, self.revision)
        self.write("codex-rs/Cargo.toml", "invalid dirty worktree\n")
        self.write("hia/joint_module_roles.json", "invalid dirty worktree\n")
        self.write("codex-rs/untracked/build.rs", 'link_native("foreign");')
        self.assertEqual(workspace_coverage(self.root, self.revision), expected)
        for item in expected["inputs"]:
            payload = subprocess.check_output(
                [
                    "git",
                    "-C",
                    str(self.root),
                    "show",
                    self.revision + ":" + item["path"],
                ]
            )
            self.assertEqual(item["sha256"], hashlib.sha256(payload).hexdigest())
        self.assertFalse(
            any(r["path"] == "hia/validate.py" for r in expected["inputs"])
        )

    def test_unknown_and_ambiguous_bindings_never_count_as_bound(self):
        self.bindings[0]["module"] = "unknown.module"
        self.bindings += [
            {"packagePath": "codex-rs/client", "module": name}
            for name in ("demo.domain", "demo.other")
        ]
        self.save_bindings()
        report = workspace_coverage(self.root, self.commit())
        self.assertEqual(report["summary"]["explicitlyBoundMembers"], 0)
        self.assertEqual(report["summary"]["unresolvedBindingMembers"], 2)

    def test_absent_explicit_registry_does_not_promote_source_roots_to_owners(self):
        (self.root / "docs/modules/CARGO_BINDINGS.json").unlink()
        report = workspace_coverage(self.root, self.commit())
        self.assertEqual(report["summary"]["explicitlyBoundMembers"], 0)
        self.assertEqual(report["summary"]["unboundMembers"], 4)

    def test_native_source_and_route_drift_fail_admission(self):
        self.write("hia/alpha.hepta", "unbound changed source\n")
        with self.assertRaisesRegex(ValueError, "source hash differs"):
            workspace_coverage(self.root, self.commit())
        self.write("hia/alpha.hepta", "fixture alpha\n")
        path = self.root / "codex-rs/domain/Cargo.toml"
        path.write_text(path.read_text().replace(', "codex-bridge/alpha"', ""))
        with self.assertRaisesRegex(ValueError, "does not enable its native domain"):
            workspace_coverage(self.root, self.commit())

    def test_missing_hia_is_unknown_and_partial_manifest_is_invalid(self):
        (self.root / "hia/toolchain.json").unlink()
        with self.assertRaisesRegex(ValueError, "incomplete HIA"):
            workspace_coverage(self.root, self.commit())
        (self.root / "hia/joint_module_roles.json").unlink()
        report = workspace_coverage(self.root, self.commit())
        self.assertEqual(report["nativeSelection"]["status"], "unknown")
        self.assertIsNone(report["summary"]["localDefaultEnablesNative"])

    def test_symlink_input_and_nested_alias_are_rejected(self):
        source = self.root / "hia/alpha.hepta"
        source.unlink()
        source.symlink_to("beta.hepta")
        with self.assertRaisesRegex(ValueError, "symlink inventory input"):
            workspace_coverage(self.root, self.commit())
        source.unlink()
        source.write_text("fixture alpha\n")
        self.write("codex-rs/client/BINDING.json", "{}")
        with self.assertRaisesRegex(ValueError, "nested source alias"):
            workspace_coverage(self.root, self.commit())
        (self.root / "codex-rs/client/BINDING.json").unlink()
        for path, key in (
            ("docs/modules/MODULES.json", "rootBindings"),
            ("canonical/client/BINDING.json", "implementation_root"),
        ):
            original = (self.root / path).read_text()
            value = json.loads(original)
            if key == "rootBindings":
                value["modules"][1][key] = [{"path": "codex-rs/client/src/lib.rs"}]
            else:
                value[key] = "codex-rs/client/src/lib.rs"
            self.json(path, value)
            with self.assertRaisesRegex(ValueError, "source root is not a directory"):
                workspace_coverage(self.root, self.commit())
            self.write(path, original)

    def test_cli_preserves_required_gate_and_keeps_inventory_non_strict(self):
        for extra, expected in (
            (["--strict"], compare_registry(self.root)),
            (
                ["--workspace-coverage", self.revision],
                workspace_coverage(self.root, self.revision),
            ),
        ):
            output = io.StringIO()
            with contextlib.redirect_stdout(output):
                result = _main(["--root", str(self.root), *extra])
            self.assertEqual((result, json.loads(output.getvalue())), (0, expected))
        self.bindings.pop(0)
        self.save_bindings()
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(_main(["--root", str(self.root), "--strict"]), 1)
        with (
            contextlib.redirect_stderr(io.StringIO()),
            self.assertRaises(SystemExit) as raised,
        ):
            _main(
                [
                    "--root",
                    str(self.root),
                    "--strict",
                    "--workspace-coverage",
                    self.revision,
                ]
            )
        self.assertEqual(raised.exception.code, 2)
        for revision in ("", "HEAD", "a" * 40, self.git("rev-parse", "HEAD^{tree}")):
            with (
                self.subTest(revision=revision),
                contextlib.redirect_stderr(io.StringIO()),
            ):
                self.assertEqual(
                    _main(["--root", str(self.root), "--workspace-coverage", revision]),
                    2,
                )


if __name__ == "__main__":
    unittest.main()
