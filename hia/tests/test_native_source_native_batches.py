"""Native-batch protocol and real compiled Cargo gate controls, not native execution."""
import copy
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

HIA = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HIA))
import native_source_batches as B
import native_source_producer as P
import native_source_startup as S
from native_batch_protocol_fixture import fixture
from test_native_source_batches import encoded


class NativeBatchProtocol(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.compiler_dir = tempfile.TemporaryDirectory(prefix="native-batch-cargo-admission-")
        cls.addClassCleanup(cls.compiler_dir.cleanup)
        directory = Path(cls.compiler_dir.name)
        source = directory / "admit.rs"
        source.write_text('#![allow(dead_code)]\ninclude!(' + json.dumps(str(HIA / 'cargo_build.rs')) + ');\n'
            'fn main() { let args: Vec<_> = std::env::args().collect(); '
            'let root=std::path::Path::new(&args[1]);let dir=std::path::Path::new(&args[2]);'
            'let receipt=std::fs::read_to_string(dir.join("producer-receipt.json")).unwrap();'
            'hia_admit_shared_source_startup(root,dir,&receipt,&args[3]);}\n')
        cls.executable = directory / "admit"
        rustc = os.environ.get("RUSTC") or shutil.which("rustc")
        if not rustc:
            raise RuntimeError("the actual Cargo admission control requires rustc")
        subprocess.run([rustc, "--edition=2024", str(source), "-o", str(cls.executable)],
                       check=True, capture_output=True, timeout=60)

    def setUp(self):
        self.fx, self.layout = fixture(self)

    def test_complete_143_keeps_original_package_bounds_and_layout_calls(self):
        self.assertEqual([len(group) for group in self.fx.groups], [128, 15])
        self.assertEqual(self.fx.native_calls_fixture, [list(group) for group in self.fx.groups])
        self.assertEqual(list(self.fx.admit()["objects"]), list(self.fx.sources))
        self.assertNotIn("source_package_sha256", self.fx.receipt)
        self.assertNotIn("source_package_sha256", self.layout.recipe)
        with self.assertRaisesRegex(ValueError, "1..128"):
            P.package(self.fx.sources)

    def test_rust_admits_shared_image_and_rejects_rehashed_replacement(self):
        f = self.fx
        def run():
            return subprocess.run([str(self.executable), str(f.source), str(f.selected), f.compiler_sha],
                capture_output=True, timeout=20)
        observed = run()
        self.assertEqual(observed.returncode, 0, observed.stderr.decode())
        path = f.selected / "execution.elf"
        raw = bytearray(path.read_bytes());raw[180] ^= 1;path.write_bytes(raw)
        record = json.loads((f.selected / "shared-startup.json").read_bytes())
        record["execution_image_sha256"] = f.receipt["execution_image_sha256"] = B.sha(raw)
        raw = encoded(record);(f.selected / "shared-startup.json").write_bytes(raw)
        f.receipt["shared_startup_receipt_sha256"] = B.sha(raw)
        (f.selected / "producer-receipt.json").write_bytes(encoded(f.receipt))
        self.assertNotEqual(run().returncode, 0)
        with self.assertRaisesRegex(ValueError, "execution image"):
            f.admit()

    def test_rehashed_late_child_cannot_replace_shared_startup(self):
        f = self.fx
        leaf = copy.deepcopy(f.leaves[1])
        leaf["shared_startup_receipt_sha256"] = "0" * 64
        f.rehash_leaf(1, leaf)
        with self.assertRaisesRegex(ValueError, "same native startup"):
            f.admit()

    def test_native_batch_cannot_claim_gnu_schema_or_one_root_package(self):
        for field, value in (("schema", B.SCHEMA), ("source_package_sha256", "a" * 64),
                             ("startup_commands", ["as"]), ("runtime_startup_assembler", True)):
            changed = copy.deepcopy(self.fx.receipt);changed[field] = value
            with self.subTest(field=field), self.assertRaises(ValueError):
                self.fx.admit(changed)

    def test_each_observer_status_is_rejected_after_complete_rehash(self):
        f = self.fx
        for index in range(2):
            directory = self.layout.directory / "packages" / f"{index:06d}"
            paths = [directory / "calls/package.receipt.json", directory / "package.json",
                     self.layout.directory / "package.json",
                     f.selected / B.batch_directory(index) / "producer-receipt.json"]
            originals = {path: path.read_bytes() for path in paths}
            original_receipt = copy.deepcopy(f.receipt)
            try:
                invocation = json.loads(paths[0].read_bytes());invocation["abi_status"] = 1
                raw = encoded(invocation);paths[0].write_bytes(raw)
                recipe = json.loads(paths[1].read_bytes());recipe["invocation_sha256"] = B.sha(raw)
                raw = encoded(recipe);paths[1].write_bytes(raw);digest = B.sha(raw)
                aggregate = json.loads(paths[2].read_bytes());aggregate[f"package_{index:06d}_recipe_sha256"] = digest
                raw = encoded(aggregate);paths[2].write_bytes(raw);f.receipt["source_layout_recipe_sha256"] = B.sha(raw)
                leaf = copy.deepcopy(f.leaves[index]);leaf["source_layout_recipe_sha256"] = digest
                f.rehash_leaf(index, leaf)
                with self.subTest(index=index), self.assertRaisesRegex(ValueError, "invocation status"):
                    f.admit()
            finally:
                for path, raw in originals.items():path.write_bytes(raw)
                f.receipt = original_receipt

    def test_native_startup_failure_exposes_no_child_or_component_stage(self):
        output = self.fx.root / "refused-native-startup"
        output.mkdir()
        with mock.patch.object(S, "prepare", side_effect=ValueError("native startup refused")), \
             mock.patch.object(P, "_compile_one") as child:
            with self.assertRaisesRegex(ValueError, "native startup refused"):
                P.compile_components(None, self.fx.compiler, self.fx.sources, output, text_builder=object())
            child.assert_not_called()
        self.assertEqual(list(output.glob("*.o")), [])
        self.assertEqual(json.loads((output / "native-producer/producer-receipt.json").read_bytes())["status"], "failed")

    def test_large_native_layout_without_startup_is_refused_before_any_child(self):
        output = self.fx.root / "refused-layout-without-startup"
        output.mkdir()
        with mock.patch.object(P, "_compile_one") as child, \
             self.assertRaisesRegex(ValueError, "requires the explicit native startup backend"):
            P.compile_components(None, self.fx.compiler, self.fx.sources, output,
                                 source_framer=object())
        child.assert_not_called()
        self.assertEqual(list(output.rglob("*.o")), [])
        self.assertFalse((output / "native-producer/producer-receipt.json").exists())


if __name__ == "__main__":
    unittest.main()
