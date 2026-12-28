"""Exercise FD build routing; synthetic controller objects are not native evidence."""

from copy import deepcopy
from pathlib import Path
import subprocess
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import fd_build


class FdBuildRoutingTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory(prefix="fd-routing-control-")
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name) / "source"
        self.output = Path(temporary.name) / "output"
        self.root.mkdir()
        self.output.mkdir()
        for name in fd_build.INPUTS.values():
            (self.root / name).write_bytes(("controller input: " + name).encode())
        self.obj = self.output / "fd_transfer.o"
        self.obj.write_bytes(b"raw-policy-object")
        self.core = {
            "functions": [{"name": "f0", "params": [
                {"type": "readbuf"}, {"type": "mutbuf"}, {"type": "mutbuf"},
            ], "returns": ["u32"]}],
            "exports": [],
        }
        self.checked = SimpleNamespace(as_dict=lambda: self.core, sha256="core-fixture")
        self.compiler = self.root / "selected-native-compiler"
        self.compile_stage = Mock(return_value=(self.obj, {"fixture": "compilation"}))
        self.object_source = Mock(return_value=b"lowered-policy-fixture")
        self.inspect_object = Mock(return_value={"fixture": "object-inventory"})
        self.symbols = {
            b"named-policy-object": {
                "defined": frozenset([fd_build.POLICY]), "undefined": frozenset(),
            },
            b"named-adapter-object": {
                "defined": frozenset([fd_build.ENTRY]), "undefined": frozenset([fd_build.POLICY]),
            },
        }
        self.texts = {
            b"raw-policy-object": b"policy-code",
            b"named-policy-object": b"policy-code",
            b"raw-adapter-object": b"adapter-code",
            b"named-adapter-object": b"adapter-code",
        }
        self.member_inventory = {
            "adapter.o/": b"named-adapter-object", "policy.o/": b"named-policy-object",
        }
        self.trace = []
        self.commands = []
        self.archive_builder = SimpleNamespace(emit=Mock(side_effect=self.emit_archive))
        self.naming_builder = SimpleNamespace(
            emit=Mock(side_effect=self.emit_policy),
            remainders=SimpleNamespace(emit_fd_adapter=Mock(side_effect=self.emit_adapter)),
        )

    def emit_policy(self, module, target, source, symbol, profile):
        self.trace.append("selected-policy-naming")
        self.assertEqual((module, source, symbol, profile), (
            "fd_transfer", self.obj, fd_build.POLICY, "borrowed-buffers-u32-v1",
        ))
        target.write_bytes(b"named-policy-object")
        return "policy-recipe-fixture"

    def emit_adapter(self, source, target):
        self.trace.append("selected-adapter-naming")
        self.assertEqual(source.read_bytes(), b"raw-adapter-object")
        target.write_bytes(b"named-adapter-object")
        return "adapter-recipe-fixture"

    def emit_archive(self, module, target, parts, profile):
        self.trace.append("selected-archive")
        self.assertEqual((module, parts, profile), (
            "fd_transfer", [b"named-adapter-object", b"named-policy-object"], "fd",
        ))
        target.write_bytes(b"archive-fixture")
        return "archive-recipe-fixture"

    def run_command(self, command, **options):
        self.assertEqual(options, {"check": True, "capture_output": True, "timeout": 60})
        self.commands.append(command)
        self.trace.append(command[0])
        if command[0] == "objcopy":
            source, target = map(Path, command[-2:])
            data = {
                b"raw-policy-object": b"named-policy-object",
                b"raw-adapter-object": b"named-adapter-object",
            }[source.read_bytes()]
            target.write_bytes(data)
        elif command[0] == "as":
            Path(command[command.index("-o") + 1]).write_bytes(b"raw-adapter-object")
        elif command[0] == "ld":
            Path(command[command.index("-o") + 1]).write_bytes(b"library-fixture")
        elif command[:2] == ["ar", "crsD"]:
            self.assertEqual([Path(p).read_bytes() for p in command[3:]], [
                b"named-adapter-object", b"named-policy-object",
            ])
            Path(command[2]).write_bytes(b"archive-fixture")
        else:
            self.fail("unexpected platform command: " + repr(command))
        return subprocess.CompletedProcess(command, 0, b"", b"")

    def build(self, *, archive=False, naming=False, compiler=True):
        def inspect_symbols(raw, format_name, machine):
            self.assertEqual((format_name, machine), ("ELF64", 62))
            return self.symbols[raw]

        with patch.object(fd_build.subprocess, "run", side_effect=self.run_command), \
                patch.object(fd_build, "adapter_text", side_effect=self.texts.__getitem__), \
                patch.object(fd_build, "members", return_value=self.member_inventory):
            return fd_build.build(
                self.root, self.output, self.compiler if compiler else None,
                b"source-fixture", self.checked, self.compile_stage, self.inspect_object,
                inspect_symbols, self.object_source, self.texts.__getitem__,
                archive_builder=self.archive_builder if archive else None,
                naming_builder=self.naming_builder if naming else None,
            )

    def test_capture_preserves_every_declared_input(self):
        captured = fd_build.capture(self.root, {
            "platform_components": ["fd_transfer"], "fd_transfer_profile": fd_build.PROFILE,
        })
        self.assertEqual(captured, {
            self.root / name: (self.root / name).read_bytes()
            for name in fd_build.INPUTS.values()
        })
        self.assertEqual(fd_build.capture(self.root / "absent", {}), {})

    def test_capture_rejects_unknown_repeated_or_wrong_profile(self):
        for inventory in (["unknown"], ["fd_transfer", "fd_transfer"], ["fd_transfer", "unknown"]):
            with self.subTest(inventory=inventory), self.assertRaisesRegex(ValueError, "inventory"):
                fd_build.capture(self.root, {"platform_components": inventory})
        for profile in (None, "borrowed-buffers-u32-v1"):
            with self.subTest(profile=profile), self.assertRaisesRegex(ValueError, "profile"):
                fd_build.capture(self.root, {
                    "platform_components": ["fd_transfer"], "fd_transfer_profile": profile,
                })

    def test_native_compiler_is_required_before_building(self):
        with self.assertRaisesRegex(ValueError, "actual native compiler"):
            self.build(compiler=False)
        self.compile_stage.assert_not_called()
        self.assertEqual(self.trace, [])

    def test_closed_borrowed_entry_is_required(self):
        original = deepcopy(self.core)
        mutations = (
            lambda core: core["functions"][0].update(name="other"),
            lambda core: core["functions"][0]["params"][0].update(type="u64"),
            lambda core: core["functions"][0].update(returns=["u64"]),
            lambda core: core.update(exports=["f0"]),
        )
        for mutate in mutations:
            self.core = deepcopy(original)
            mutate(self.core)
            with self.subTest(core=self.core), self.assertRaisesRegex(ValueError, "closed borrowed-buffer"):
                self.build()
        self.compile_stage.assert_not_called()
        self.assertEqual(self.trace, [])

    def assert_route(self, *, archive, naming):
        result = self.build(archive=archive, naming=naming)
        tools = [command[0] for command in self.commands]
        self.assertEqual(tools.count("objcopy"), 0 if naming else 2)
        self.assertEqual(tools.count("ar"), 0 if archive else 1)
        self.assertEqual(tools.count("as"), 1)
        self.assertEqual(tools.count("ld"), 2)
        self.assertEqual(self.archive_builder.emit.call_count, int(archive))
        self.assertEqual(self.naming_builder.emit.call_count, int(naming))
        self.assertEqual(self.naming_builder.remainders.emit_fd_adapter.call_count, int(naming))
        self.compile_stage.assert_called_once_with(
            self.output, "fd_transfer", self.compiler, b"lowered-policy-fixture", output_extension=".o",
        )
        if naming:
            self.assertLess(self.trace.index("as"), self.trace.index("selected-adapter-naming"))
            self.assertEqual(result["naming_recipe_sha256"], "policy-recipe-fixture")
            self.assertEqual(result["adapter_naming_recipe_sha256"], "adapter-recipe-fixture")
        else:
            self.assertNotIn("naming_recipe_sha256", result)
            self.assertNotIn("adapter_naming_recipe_sha256", result)
        if archive:
            self.assertEqual(result["archive_recipe_sha256"], "archive-recipe-fixture")
            named_link = self.commands[-1]
            self.assertIn("--undefined=" + fd_build.ENTRY, named_link)
            self.assertIn(str(self.output / ("lib" + fd_build.ENTRY + ".a")), named_link)
            self.assertLess(self.trace.index("selected-archive"), len(self.trace) - 1)
        else:
            self.assertNotIn("archive_recipe_sha256", result)
        self.assertEqual(result["fd_link_abi"]["platform_commands"], [
            command for command in self.commands if command[0] != "ar"
        ])
        self.assertEqual(result["build_status"], "built_not_yet_behaviorally_verified")
        self.assertEqual(result["fd_link_abi"]["maximum_syscalls_per_step"], 1)

    def test_default_build_routes_through_gnu_tools(self):
        self.assert_route(archive=False, naming=False)

    def test_selected_archive_is_used_without_gnu_archive_fallback(self):
        self.assert_route(archive=True, naming=False)

    def test_selected_naming_covers_policy_and_adapter(self):
        self.assert_route(archive=False, naming=True)

    def test_both_selected_builders_route_without_gnu_fallback(self):
        self.assert_route(archive=True, naming=True)

    def test_selected_policy_failure_cannot_fall_back(self):
        self.naming_builder.emit.side_effect = RuntimeError("policy refused")
        with self.assertRaisesRegex(RuntimeError, "policy refused"):
            self.build(archive=True, naming=True)
        self.assertEqual(self.commands, [])
        self.archive_builder.emit.assert_not_called()

    def test_selected_adapter_failure_cannot_fall_back(self):
        self.naming_builder.remainders.emit_fd_adapter.side_effect = RuntimeError("adapter refused")
        with self.assertRaisesRegex(RuntimeError, "adapter refused"):
            self.build(archive=True, naming=True)
        self.assertEqual([command[0] for command in self.commands], ["as"])
        self.archive_builder.emit.assert_not_called()

    def test_selected_archive_failure_cannot_fall_back(self):
        self.archive_builder.emit.side_effect = RuntimeError("archive refused")
        with self.assertRaisesRegex(RuntimeError, "archive refused"):
            self.build(archive=True, naming=True)
        self.assertEqual([command[0] for command in self.commands], ["as", "ld"])

    def test_policy_exports_remain_closed(self):
        self.symbols[b"named-policy-object"]["defined"] |= {"unexpected"}
        with self.assertRaisesRegex(ValueError, "policy has unexpected exports/imports"):
            self.build(archive=True, naming=True)
        self.archive_builder.emit.assert_not_called()

    def test_adapter_import_remains_the_selected_policy(self):
        self.symbols[b"named-adapter-object"]["undefined"] = frozenset(["other-policy"])
        with self.assertRaisesRegex(ValueError, "adapter has unexpected exports/imports"):
            self.build(archive=True, naming=True)
        self.archive_builder.emit.assert_not_called()

    def test_policy_renaming_cannot_change_instructions(self):
        self.texts[b"named-policy-object"] = b"changed-policy-code"
        with self.assertRaisesRegex(ValueError, "policy renaming changed HIA instructions"):
            self.build(archive=True, naming=True)
        self.archive_builder.emit.assert_not_called()

    def test_adapter_renaming_cannot_change_instructions(self):
        self.texts[b"named-adapter-object"] = b"changed-adapter-code"
        with self.assertRaisesRegex(ValueError, "adapter renaming changed platform instructions"):
            self.build(archive=True, naming=True)
        self.archive_builder.emit.assert_not_called()

    def test_selected_archive_cannot_drop_a_member(self):
        del self.member_inventory["adapter.o/"]
        with self.assertRaisesRegex(ValueError, "FD archive members differ"):
            self.build(archive=True, naming=True)


if __name__ == "__main__":
    unittest.main()
