"""Host boundary regressions; these fixtures never qualify native products."""
import contextlib
import hashlib
import io
import importlib.util
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))
import fd_build
import build as driver
import native_fd_link_receipt_backend as backend
import native_link_receipt_backend as ordinary
from native_fd_link_receipt_admission import selected

FROZEN = ROOT / "tests/fixtures/native_fd_link_receipt/fd_build_218.py"
FROZEN_SHA256 = "3c103a6ecb55aa6bb4da66c837a50807abe429d007bb96abe294bed9b51de93e"


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def fixture_record(version):
    """Only string-format data, never accepted artifact or compiler evidence."""
    value = {"schema": f"codex.hia.native-build.v{version}", "build_mode": "native-selfhost",
             "toolchain": {"target": "x86_64-unknown-linux-gnu", "revision": "fixture-revision",
                           "platform_components": ["fd_transfer", "fd_sync"]},
             "archive_backend": "native-hia-ar-v1", "object_naming": "native-hia-elf-name-v2",
             "platform_components": {}}
    for key in ("toolchain_lock_sha256", "build_driver_sha256", "cargo_helper_sha256", "compiler_sha256",
                "native_archive_receipt_sha256", "native_elf_naming_receipt_sha256", "native_elf_shared_receipt_sha256"):
        value[key] = sha(("format-fixture:" + key).encode())
    for name in ("fd_transfer", "fd_sync"):
        for key in fd_build.INPUTS:
            record_key = fd_build.record_key(name, key)
            value[record_key] = sha(("format-fixture:" + record_key).encode())
        row = {"source_sha256": sha(("format-fixture:" + name).encode()), "fd_link_abi": {}}
        for key in ("symbol", "policy_symbol", "policy_object", "adapter_object", "archive",
                    "policy_member", "adapter_member"):
            row["fd_link_abi"][key] = name + "_" + key
        for key in ("policy_object_sha256", "policy_text_sha256", "adapter_object_sha256",
                    "adapter_text_sha256", "archive_sha256"):
            row["fd_link_abi"][key] = sha(("format-fixture:" + name + ":" + key).encode())
        for key in ("archive_recipe_sha256", "naming_recipe_sha256", "shared_raw_recipe_sha256",
                    "shared_named_recipe_sha256"):
            row[key] = sha(("format-fixture:" + name + ":" + key).encode())
        value["platform_components"][name] = row
    return value


class FdReceiptHostTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if sha(FROZEN.read_bytes()) != FROZEN_SHA256:
            raise AssertionError("frozen FD writer bytes differ")
        spec = importlib.util.spec_from_file_location("fd_receipt_host_original_218", FROZEN)
        if spec is None or spec.loader is None:
            raise AssertionError("frozen FD writer loader missing")
        cls.original = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(cls.original)

    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory(prefix="hia-fd-receipt-host-")
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        self.original_inputs = {p: p.read_bytes() for p in (FROZEN, Path(fd_build.__file__),
            Path(backend.__file__), Path(ordinary.__file__))}
        self.addCleanup(self.check_original_inputs)

    def check_original_inputs(self):
        for path, raw in self.original_inputs.items():
            self.assertEqual(path.read_bytes(), raw, str(path))

    def pending(self):
        source = self.root / "hia"
        source.mkdir()
        value = json.loads((ROOT / "native_fd_link_receipt.selection.json").read_bytes())
        value.update(qualification_status="pending-native-object-image",
                     kernel_object_sha256=None, kernel_image_sha256=None)
        path = source / "native_fd_link_receipt.selection.json"
        path.write_bytes(backend.rendered(value))
        return source, path, value

    def test_pending_selector_refuses_without_creating_build_output(self):
        source, path, _ = self.pending()
        before = path.read_bytes()
        with self.assertRaisesRegex(ValueError, "pending native B3"):
            backend.check_selection(source, path, json.loads((ROOT / "toolchain.json").read_bytes()))
        self.assertEqual(path.read_bytes(), before)
        self.assertEqual(sorted(p.name for p in source.iterdir()), [path.name])

    def test_actual_cli_pending_and_seed_routes_refuse_before_any_bootstrap(self):
        source, path, _ = self.pending()
        (source / "toolchain.json").write_bytes((ROOT / "toolchain.json").read_bytes())
        for seed, message in ((False, "pending native B3"), (True, "actual native B1/B2/B3")):
            output = self.root / ("seed-output" if seed else "native-output")
            arguments = ["build.py", "--hepta-root", str(self.root / "no-compiler"),
                         "--output", str(output), "--native-fd-link-receipt", str(path)]
            if seed:
                arguments.append("--seed-only")
            stderr = io.StringIO()
            with self.subTest(seed=seed), patch.object(driver, "ROOT", source), patch.object(sys, "argv", arguments):
                with contextlib.redirect_stderr(stderr), self.assertRaises(SystemExit) as error:
                    driver.main()
                self.assertEqual(error.exception.code, 2)
            self.assertIn(message, stderr.getvalue())
            self.assertFalse(output.exists())
        self.assertEqual(sorted(item.name for item in source.iterdir()),
                         ["native_fd_link_receipt.selection.json", "toolchain.json"])

    def test_ready_marker_cannot_admit_null_zero_or_malformed_pins(self):
        _, _, value = self.pending()
        for field in ("kernel_object_sha256", "kernel_image_sha256"):
            for bad in (None, False, 0, "", "0" * 64, "A" * 64, "f" * 63, "g" * 64):
                changed = {**value, "qualification_status": "pinned-native-object-image",
                           "kernel_object_sha256": "f" * 64, "kernel_image_sha256": "e" * 64, field: bad}
                with self.subTest(field=field, bad=bad), self.assertRaisesRegex(ValueError, "actual fixed"):
                    backend.require_ready(changed)
        for bad in (None, {}, [], False):
            with self.subTest(config=bad), self.assertRaises(ValueError):
                backend.require_ready(bad)

    def test_foreign_selector_is_refused_before_pending_or_source_checks(self):
        source, canonical, _ = self.pending()
        foreign = self.root / "foreign.json"
        foreign.write_bytes(canonical.read_bytes() + b" ")
        with self.assertRaisesRegex(ValueError, "exact canonical"):
            backend.check_selection(source, foreign, {})
        self.assertFalse((source / "bootstrap").exists())

    def test_unselected_claims_reject_every_fd_prefix(self):
        self.assertFalse(selected({"status": "built"}))
        for key in ("fd_link_receipt_", "fd_link_receipt_unknown", "fd_link_receipt_source_sha256"):
            with self.subTest(key=key), self.assertRaisesRegex(RuntimeError, "unselected"):
                selected({key: False})
        with self.assertRaisesRegex(RuntimeError, "unknown"):
            selected({"fd_link_receipt_backend": ordinary.MODE})
        self.assertNotEqual(backend.MODE, ordinary.MODE)

    def test_default_writer_matches_whole_original_for_both_profiles_and_six_versions(self):
        old, new = self.root / "original", self.root / "default"
        old.mkdir()
        new.mkdir()
        report_hash = sha(b"format-only build report")
        for version in range(1, 7):
            record = fixture_record(version)
            for name in record["toolchain"]["platform_components"]:
                with self.subTest(version=version, module=name):
                    self.original._write_receipt(old, record, report_hash, name)
                    fd_build._write_receipt(new, record, report_hash, name)
                    raw = (new / (name + ".link")).read_bytes()
                    self.assertEqual(raw, (old / (name + ".link")).read_bytes())
                    self.assertTrue(raw.startswith(f"codex.hia.fd-static-link.v{version}\n".encode()))
                    self.assertTrue(raw.endswith(b"\n"))
                    self.assertNotIn(b"\r", raw)

    def test_selected_writer_forwards_original_order_extensions_and_sync_record_keys(self):
        original_dir, selected_dir = self.root / "oracle", self.root / "selected"
        original_dir.mkdir()
        selected_dir.mkdir()
        calls = []
        class Capture:
            def emit(self, *arguments):
                calls.append(arguments)
        report_hash = sha(b"format-only ordered report")
        for version in range(1, 7):
            record = fixture_record(version)
            calls.clear()
            fd_build.write_receipt(selected_dir, record, report_hash, emitter=Capture())
            self.assertEqual([row[1] for row in calls], ["fd_transfer", "fd_sync"])
            for output, name, actual_version, fields, digest in calls:
                self.original._write_receipt(original_dir, record, report_hash, name)
                raw = (original_dir / (name + ".link")).read_bytes()
                expected = [tuple(line.split("=", 1)) for line in raw.decode("ascii").splitlines()[1:]]
                self.assertEqual(fields, expected)
                self.assertEqual([key for key, _ in fields[:30]], list(fd_build.FIELDS))
                self.assertEqual((output, actual_version, digest), (selected_dir, f"v{version}", report_hash))
                self.assertFalse((selected_dir / (name + ".link")).exists())
                if name == "fd_sync":
                    observed = dict(fields)
                    for key in tuple(fd_build.INPUTS)[4:]:
                        self.assertEqual(observed[key], record[fd_build.record_key(name, key)])
                        self.assertNotEqual(observed[key], record[key])

    def test_emitter_exception_never_falls_back_to_python_receipt_bytes(self):
        directory = self.root / "destination"
        directory.mkdir()
        destination = directory / "fd_transfer.link"
        destination.write_bytes(b"existing receipt guard")
        class Refuse:
            def emit(self, *_arguments):
                raise RuntimeError("owned emitter refusal")
        with self.assertRaisesRegex(RuntimeError, "owned emitter refusal"):
            fd_build._write_receipt(directory, fixture_record(6), sha(b"format report"),
                                    "fd_transfer", emitter=Refuse())
        self.assertEqual(destination.read_bytes(), b"existing receipt guard")

    def engine_fixture(self, transform):
        output = self.root / "output"
        output.mkdir()
        parent = output / "native-fd-link-receipt"
        (parent / "calls").mkdir(parents=True)
        source = self.root / "captured-source"
        source.write_bytes(b"immutable fixture source")
        image = parent / "kernel.image.bin"
        image.write_bytes(b"fixture only: never execute this file")
        report = output / "build.json"
        report.write_bytes(b"format-only report")
        digest = sha(report.read_bytes())
        fields = [("module", "fd_transfer"),
                  *[(f"field_{i}", "value") for i in range(28)],
                  ("build_report_sha256", digest)]
        canonical = ("codex.hia.fd-static-link.v1\n" +
                     "".join(key + "=" + value + "\n" for key, value in fields)).encode()
        engine = backend.NativeFdLinkReceipt.__new__(backend.NativeFdLinkReceipt)
        engine.output, engine.directory, engine.rows, engine.image = output, parent, {}, image
        engine.inputs = {source: source.read_bytes(), image: image.read_bytes()}
        engine.config = {"kernel_image_sha256": sha(image.read_bytes()), "observer_sha256": sha(b"fixture observer")}
        calls = []
        def invoke(_directory, name, _image, raw, **options):
            calls.append((name, options))
            buffer = canonical + b"\xa5" * (backend.CAPACITY - len(canonical))
            result = {"status": "returned", "abi_status": 0, "return_encoding": "zero-extended-u32",
                      "source_unchanged": True, "forbidden_compiler_modules_loaded": [],
                      "input_sha256": sha(raw), "source_sha256": sha(raw), "input_bytes": len(raw),
                      "artifact_sha256": engine.config["kernel_image_sha256"],
                      "image_sha256": engine.config["kernel_image_sha256"],
                      "runner_sha256": engine.config["observer_sha256"], "format": backend.IMAGE_FORMAT,
                      "limits": {"cpu_seconds": 10, "address_bytes": 256 << 20, "core_dumpable": False,
                                 "stack_bytes": 8 << 20, "output_capacity": backend.CAPACITY, "workspace_bytes": 0},
                      "core_u32": len(canonical), "result_u64": len(canonical)}
            result, buffer = transform(result, buffer, source)
            result["output_sha256"] = sha(buffer)
            return result, buffer
        engine.invoke = invoke
        return engine, fields, digest, source, calls

    def test_bad_observer_abi_or_output_tail_is_rejected_before_publication(self):
        def bad_abi(result, buffer, _source):
            return {**result, "abi_status": 1}, buffer
        def bad_tail(result, buffer, _source):
            return result, buffer[:-1] + b"\0"
        for transform, message in ((bad_abi, "observer status"), (bad_tail, "untouched tail")):
            with self.subTest(case=message):
                engine, fields, digest, _source, calls = self.engine_fixture(transform)
                with self.assertRaisesRegex(ValueError, message):
                    engine.emit(engine.output, "fd_transfer", "v1", fields, digest)
                self.assertEqual(len(calls), 1)
                self.assertFalse((engine.output / "fd_transfer.link").exists())
                self.assertFalse((engine.directory / "backend.json").exists())
                # Each fixture has a fresh exclusive root.
                import shutil
                shutil.rmtree(engine.output)
                (self.root / "captured-source").unlink()

    def test_kernel_refusal_preserves_destination_and_captured_inputs(self):
        def invalid(result, _buffer, _source):
            return {**result, "core_u32": 0xffffffff, "result_u64": 0xffffffff,
                    "output_unchanged": True}, b"\xa5" * backend.CAPACITY
        engine, fields, digest, _source, calls = self.engine_fixture(invalid)
        destination = engine.output / "fd_transfer.link"
        destination.write_bytes(b"unchanged destination")
        with self.assertRaisesRegex(ValueError, "kernel refused"):
            engine.emit(engine.output, "fd_transfer", "v1", fields, digest)
        self.assertEqual(destination.read_bytes(), b"unchanged destination")
        self.assertEqual(len(calls), 1)
        engine.unchanged()

    def test_changed_captured_source_is_refused_and_finally_detected(self):
        def mutate(result, buffer, source):
            source.write_bytes(b"changed during owned invocation")
            return result, buffer
        engine, fields, digest, source, calls = self.engine_fixture(mutate)
        before = engine.inputs[source]
        try:
            with self.assertRaisesRegex(ValueError, "captured inputs changed"):
                engine.emit(engine.output, "fd_transfer", "v1", fields, digest)
            with self.assertRaisesRegex(ValueError, "captured inputs changed"):
                engine.unchanged()
            self.assertEqual(len(calls), 1)
            self.assertFalse((engine.output / "fd_transfer.link").exists())
            self.assertFalse((engine.directory / "backend.json").exists())
        finally:
            source.write_bytes(before)
        engine.unchanged()

    def test_finish_rejects_missing_or_reordered_profiles_before_backend_publication(self):
        engine, _fields, digest, _source, _calls = self.engine_fixture(lambda result, buffer, source: (result, buffer))
        for rows in ({"fd_transfer": "fixture"}, {"fd_sync": "fixture", "fd_transfer": "fixture"}):
            engine.rows = rows
            with self.subTest(rows=rows), self.assertRaisesRegex(ValueError, "incomplete or reordered"):
                engine.finish(["fd_transfer", "fd_sync"], digest)
            self.assertFalse((engine.directory / "backend.json").exists())

    def test_original_disposable_observer_limits_are_retained(self):
        self.assertEqual(backend.LIMITS, ordinary.LIMITS)
        self.assertEqual(backend.CAPACITY, 65536)
        self.assertEqual(backend.LIMITS["cpu_seconds"], 10)
        self.assertEqual(backend.LIMITS["wall_seconds"], 20)
        self.assertEqual(backend.LIMITS["workspace_bytes"], 0)


if __name__ == "__main__":
    if sys.flags.optimize:
        raise RuntimeError("FD receipt boundary regressions require Python assertions")
    unittest.main()
