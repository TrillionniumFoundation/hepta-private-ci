"""Declared input checks only: these tests never run a producer or a tool."""

import hashlib
import importlib.util
import json
from pathlib import Path
import tempfile
import unittest


SOURCE = Path(__file__).resolve().parents[1] / "bazel_native_action.py"
SPEC = importlib.util.spec_from_file_location("bazel_native_action", SOURCE)
ACTION = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(ACTION)


class DeclaredToolInputTests(unittest.TestCase):
    def fixture(self, root):
        roles = {name: "supplied/bin/" + name for name in ("python", "git", "ld", "as", "ar", "objcopy")}
        files = {}
        for name, relative in roles.items():
            raw = ("unexecuted input for " + name + "\n").encode()
            path = root / relative
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(raw)
            path.chmod(0o755)
            files[relative] = {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest(), "mode": 0o755}
        runtime = "supplied/lib/runtime-data.txt"
        path = root / runtime
        path.parent.mkdir(parents=True)
        raw = b"runtime input, never imported\n"
        path.write_bytes(raw)
        path.chmod(0o644)
        files[runtime] = {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest(), "mode": 0o644}
        manifest = {"schema": "codex.hia.bazel-caller-tool-identities.v1",
                    "registration_mode": "caller-supplied-transition-v1", "roles": roles, "files": files}
        relative_manifest = "supplied/identities.json"
        (root / relative_manifest).write_text(json.dumps(manifest) + "\n")
        plan = {"tools": roles, "tool_inputs": sorted(files), "tool_identity_manifest": relative_manifest}
        return plan, manifest, runtime

    def test_complete_declared_runtime_is_checked_again_after_use(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            plan, manifest, runtime = self.fixture(root)
            captured = ACTION.validate_tool_identities(root, plan)
            self.assertEqual(set(captured), set(manifest["files"]) | {plan["tool_identity_manifest"]})
            ACTION.verify_inputs(root, captured)
            (root / runtime).write_bytes(b"changed after admission\n")
            with self.assertRaisesRegex(ValueError, "input changed"):
                ACTION.verify_inputs(root, captured)

    def test_six_correct_executables_do_not_excuse_an_unbound_runtime(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            plan, manifest, runtime = self.fixture(root)
            del manifest["files"][runtime]
            (root / plan["tool_identity_manifest"]).write_text(json.dumps(manifest) + "\n")
            with self.assertRaisesRegex(ValueError, "exactly all declared runtime files"):
                ACTION.validate_tool_identities(root, plan)

    def test_role_substitution_and_changed_tool_bytes_are_rejected(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            plan, manifest, _ = self.fixture(root)
            manifest["roles"] = {**manifest["roles"], "ld": plan["tools"]["as"]}
            (root / plan["tool_identity_manifest"]).write_text(json.dumps(manifest) + "\n")
            with self.assertRaisesRegex(ValueError, "roles differ"):
                ACTION.validate_tool_identities(root, plan)
            manifest["roles"] = dict(plan["tools"])
            (root / plan["tool_identity_manifest"]).write_text(json.dumps(manifest) + "\n")
            (root / plan["tools"]["ld"]).write_bytes(b"different executable bytes\n")
            with self.assertRaisesRegex(ValueError, "differs from its fixed identity"):
                ACTION.validate_tool_identities(root, plan)

    def test_private_command_directory_contains_only_exact_supplied_links(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            plan, _, _ = self.fixture(root)
            tools = {role: root / path for role, path in plan["tools"].items()}
            work = root / "private"
            work.mkdir()
            directory = ACTION.declared_command_directory(work, tools)
            self.assertEqual({path.name for path in directory.iterdir()}, {"git", "ld", "as", "ar", "objcopy"})
            for path in directory.iterdir():
                self.assertTrue(path.is_symlink())
                self.assertEqual(path.resolve(), tools[path.name].resolve())
            self.assertFalse((directory / "sh").exists())


if __name__ == "__main__":
    unittest.main()
