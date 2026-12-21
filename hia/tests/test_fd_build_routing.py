"""Exercise builder routing with real ELF files and a synthetic compiler callback.

The callbacks below are explicit orchestration fixtures, not HIA qualification.
The production builder still checks actual symbols, adapter shape, machine text
and archive members; full native compiler/ABI gates remain separate.
"""
import hashlib
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
from types import SimpleNamespace
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import build as builder
import fd_build


HIA = Path(__file__).resolve().parents[1]


def run(arguments):
    return subprocess.run(arguments, check=True, capture_output=True, timeout=60)


class NamingFixture:
    def __init__(self, transfer_object):
        self.transfer_object = transfer_object
        self.remainders = self
        self.calls = []
        self.fail_object = False

    def emit(self, module, output, original, symbol, profile):
        self.calls.append(("policy", module))
        run(["objcopy", "--redefine-sym=f0=" + symbol, str(original), str(output)])
        return "1" * 64

    def emit_fd_object(self, output):
        self.calls.append(("object", output.name))
        if self.fail_object:
            raise ValueError("controlled selected emitter failure")
        output.write_bytes(self.transfer_object.read_bytes())
        return "2" * 64

    def emit_fd_adapter(self, original, output):
        self.calls.append(("adapter", output.name))
        run(["objcopy", "--redefine-sym=hia_fd_transfer_v1=codex_hia_fd_transfer",
             "--redefine-sym=hia_fd_transfer_policy_v1=codex_hia_fd_transfer_policy_v1",
             str(original), str(output)])
        return "3" * 64


class FdBuildRoutingTests(unittest.TestCase):
    def setUp(self):
        for name in ("as", "ld", "ar", "objcopy", "nm"):
            self.assertIsNotNone(shutil.which(name), name + " is required")
        temporary = tempfile.TemporaryDirectory(prefix="hia-fd-routing-")
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        assembly = self.root / "policy.S"
        assembly.write_text('.text\n.globl f0\n.hidden f0\n.type f0,@function\n'
                            'f0:\n xor %eax,%eax\n ret\n.size f0,.-f0\n'
                            '.section .note.GNU-stack,"",@progbits\n')
        self.policy = self.root / "policy.o"
        run(["as", "--64", str(assembly), "-o", str(self.policy)])
        self.transfer = self.root / "transfer.o"
        run(["as", "--64", str(HIA / "fd_transfer_syscalls.S"), "-o", str(self.transfer)])

    def symbols(self, raw, format_name, machine):
        self.assertEqual((format_name, machine), ("ELF64", 62))
        path = self.root / "inspect.o"
        path.write_bytes(raw)
        rows = run(["nm", "-g", "--format=posix", str(path)]).stdout.decode().splitlines()
        return {kind: frozenset(row.split()[0] for row in rows
                               if (row.split()[1] == "U") == (kind == "undefined"))
                for kind in ("defined", "undefined")}

    def build(self, module, selected):
        output = self.root / (module + ("-selected" if selected else "-ordinary"))
        output.mkdir()
        naming = NamingFixture(self.transfer) if selected else None
        program = {"functions": [{"name": "f0", "params": [{"type": t} for t in
                    ("readbuf", "mutbuf", "mutbuf")], "returns": ["u32"]}]}
        checked = SimpleNamespace(as_dict=lambda: program, sha256="0" * 64)

        def compile_stage(directory, name, compiler, source, output_extension):
            path = directory / (name + output_extension)
            path.write_bytes(self.policy.read_bytes())
            return path, {"fixture": "GNU-assembled policy; not HIA compiler evidence"}

        def invoke():
            return fd_build.build(
                HIA, output, Path(sys.executable), b"synthetic routing fixture", checked,
                compile_stage, lambda raw: {"fixture_sha256": hashlib.sha256(raw).hexdigest()},
                self.symbols, lambda source, program: source, builder.text_section,
                naming_builder=naming, module=module)

        return output, naming, invoke

    def compare_products(self, ordinary, selected, module):
        for name in (module + ".adapter.o", "libcodex_hia_" + module + ".a"):
            self.assertEqual((ordinary / name).read_bytes(), (selected / name).read_bytes())

    def test_transfer_retains_selected_object_and_adapter_emission(self):
        ordinary, _, first = self.build("fd_transfer", False)
        first()
        selected, naming, second = self.build("fd_transfer", True)
        result = second()
        self.compare_products(ordinary, selected, "fd_transfer")
        self.assertEqual([call[0] for call in naming.calls], ["policy", "object", "adapter"])
        self.assertEqual(result["adapter_object_recipe_sha256"], "2" * 64)
        self.assertEqual(result["adapter_naming_recipe_sha256"], "3" * 64)
        self.assertTrue(all(command[0] not in ("as", "objcopy")
                            for command in result["fd_link_abi"]["platform_commands"]))

    def test_sync_retains_its_own_final_symbol_adapter(self):
        ordinary, _, first = self.build("fd_sync", False)
        first()
        selected, naming, second = self.build("fd_sync", True)
        result = second()
        self.compare_products(ordinary, selected, "fd_sync")
        self.assertEqual(naming.calls, [("policy", "fd_sync")])
        self.assertNotIn("adapter_object_recipe_sha256", result)
        self.assertNotIn("adapter_naming_recipe_sha256", result)
        commands = result["fd_link_abi"]["platform_commands"]
        self.assertEqual([row[2] for row in commands if row[0] == "as"],
                         [str(HIA / "fd_sync_syscalls.S")])
        self.assertEqual(result["fd_link_abi"]["adapter_naming"], "source-symbols-v1")

    def test_selected_transfer_failure_cannot_fall_back_to_assembler(self):
        output, naming, invoke = self.build("fd_transfer", True)
        naming.fail_object = True
        with self.assertRaisesRegex(ValueError, "controlled selected emitter failure"):
            invoke()
        self.assertEqual([call[0] for call in naming.calls], ["policy", "object"])
        self.assertFalse((output / "fd_transfer.adapter.raw.o").exists())
        self.assertFalse((output / "libcodex_hia_fd_transfer.a").exists())


if __name__ == "__main__":
    unittest.main()
