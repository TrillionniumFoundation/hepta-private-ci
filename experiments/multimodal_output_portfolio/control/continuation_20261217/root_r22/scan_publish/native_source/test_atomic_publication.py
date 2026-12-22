"""Actual frozen save/reader function tests; no model imports or execution."""

import ast
import hashlib
import json
import os
from pathlib import Path
import threading
import time
import unittest

SOURCE_NAMES = (
    "cloud_body.py",
    "cpu_body.py",
    "reduced_cpu_body.py",
    "run_public_scan_bp.py",
    "run_public_scan_bp_cpu.py",
    "run_reduced_scan_bp_cpu.py",
)


def read_pinned(item):
    raw = Path(item["local_path"]).read_bytes()
    if len(raw) != item["bytes"]:
        raise ValueError("source byte length mismatch")
    if hashlib.sha256(raw).hexdigest() != item["sha256"]:
        raise ValueError("source SHA-256 mismatch")
    identity = hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()
    if identity != item["git_blob"]:
        raise ValueError("source Git identity mismatch")
    return raw.decode("utf-8")


def writer_namespace(source, root):
    module = ast.parse(source)
    definitions = [
        node for node in module.body
        if isinstance(node, ast.FunctionDef) and node.name in ("json_bytes", "pin", "save")
    ]
    if [node.name for node in definitions] != ["json_bytes", "pin", "save"]:
        raise ValueError("actual writer definitions changed")
    if any(node.decorator_list for node in definitions):
        raise ValueError("unexpected writer decorator")
    selected = ast.Module(body=definitions, type_ignores=[])
    namespace = {"EVIDENCE": root, "os": os, "json": json, "hashlib": hashlib}
    exec(compile(selected, "<pinned actual writer definitions>", "exec"), namespace)
    return namespace


def reader_function(source, root, check):
    module = ast.parse(source)
    mains = [node for node in module.body if isinstance(node, ast.FunctionDef) and node.name == "main"]
    if len(mains) != 1:
        raise ValueError("actual reader main changed")
    loops = [
        node for node in mains[0].body
        if isinstance(node, ast.For) and isinstance(node.target, ast.Name) and node.target.id == "family"
    ]
    if len(loops) != 1:
        raise ValueError("actual reader family loop changed")
    expected = ast.parse(
        "path = FIT / 'families' / (family + '.json')\n"
        "while not path.is_file():\n"
        "    check()\n"
        "    time.sleep(1)\n"
        "frozen = path.read_bytes()\n"
        "selected = json.loads(frozen)['selected']\n"
    )
    prefix = loops[0].body[:4]
    actual = ast.Module(body=prefix, type_ignores=[])
    if ast.dump(actual, include_attributes=False) != ast.dump(expected, include_attributes=False):
        raise ValueError("actual reader wait/read/parse prefix changed")
    wrapper = ast.parse("def read_family(family):\n    return frozen, selected\n")
    wrapper.body[0].body = prefix + wrapper.body[0].body
    ast.fix_missing_locations(wrapper)
    namespace = {"FIT": root, "check": check, "time": time, "json": json}
    exec(compile(wrapper, "<pinned actual reader prefix>", "exec"), namespace)
    return namespace["read_family"]


class AtomicPublicationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        manifest = json.loads(Path(os.environ["SCAN_PUBLISH_TEST_MANIFEST"]).read_bytes())
        if manifest["schema"] != "hepta.scan.publish-test-input.v1":
            raise ValueError("test manifest schema")
        source_rows = manifest["sources"]
        if sorted(Path(row["path"]).name for row in source_rows) != sorted(SOURCE_NAMES):
            raise ValueError("exact six actual writer sources required")
        cls.sources = [(row, read_pinned(row)) for row in source_rows]
        cls.reader_source = read_pinned(manifest["reader"])
        cls.fixture_root = Path(os.environ["SCAN_PUBLISH_TEST_FIXTURES"])
        cls.fixture_root.mkdir(mode=0o700, exist_ok=False)
        cls.receipt_path = Path(os.environ["SCAN_PUBLISH_TEST_RECEIPT"])
        cls.observations = []
        cls.value = {"selected": {"name": "base", "child_params_sha256": "synthetic-unit-fixture"}}

    @classmethod
    def tearDownClass(cls):
        receipt = {
            "schema": "hepta.scan.publish-function-observations.v1",
            "actual_source_count": len(cls.sources),
            "observations": cls.observations,
            "model_imports": 0,
            "model_executions": 0,
            "sources_executed": "Only three pinned writer definitions and four unchanged reader statements",
        }
        with cls.receipt_path.open("xb") as stream:
            stream.write((json.dumps(receipt, indent=2, sort_keys=True, allow_nan=False) + "\n").encode())
            stream.flush()
            os.fsync(stream.fileno())

    def fixture(self, index):
        root = self.fixture_root / (self._testMethodName + "_" + str(index))
        root.mkdir(mode=0o700)
        return root

    def test_serial_roundtrip(self):
        for index, (row, source) in enumerate(self.sources):
            with self.subTest(source=row["path"]):
                root = self.fixture(index)
                namespace = writer_namespace(source, root)
                result = namespace["save"]("families/seq_grad_full.json", self.value)
                frozen, selected = reader_function(self.reader_source, root, lambda: None)("seq_grad_full")
                self.assertEqual(selected, self.value["selected"])
                self.assertEqual(json.loads(frozen), self.value)
                self.assertEqual(result, {"bytes": len(frozen), "sha256": hashlib.sha256(frozen).hexdigest()})
                self.observations.append({"case": "serial", "source": row["path"], "bytes": len(frozen)})

    def test_existing_target_is_never_replaced(self):
        for index, (row, source) in enumerate(self.sources):
            with self.subTest(source=row["path"]):
                root = self.fixture(index)
                namespace = writer_namespace(source, root)
                path = root / "families" / "seq_grad_full.json"
                path.parent.mkdir()
                original = b'{"selected":{"name":"original"}}\n'
                path.write_bytes(original)
                with self.assertRaises(FileExistsError):
                    namespace["save"]("families/seq_grad_full.json", self.value)
                self.assertEqual(path.read_bytes(), original)
                self.observations.append({"case": "existing_target", "source": row["path"], "unchanged": True})

    def test_reader_never_observes_unpublished_json(self):
        for index, (row, source) in enumerate(self.sources):
            with self.subTest(source=row["path"]):
                root = self.fixture(index)
                namespace = writer_namespace(source, root)
                original_encoder = namespace["json_bytes"]
                writer_entered = threading.Event()
                writer_release = threading.Event()
                reader_observed = threading.Event()
                reader_waited = threading.Event()
                writer_errors, reader_errors, read_values = [], [], []
                deadline = time.monotonic() + 12.0

                def blocked_encoder(value):
                    writer_entered.set()
                    if not writer_release.wait(5.0):
                        raise TimeoutError("unit writer barrier was not released")
                    return original_encoder(value)

                def writer():
                    try:
                        namespace["save"]("families/seq_grad_full.json", self.value)
                    except BaseException as error:
                        writer_errors.append(error)

                def check():
                    reader_waited.set()
                    reader_observed.set()
                    if time.monotonic() > deadline:
                        raise TimeoutError("unit actual reader deadline")

                def reader():
                    try:
                        read_values.append(reader_function(self.reader_source, root, check)("seq_grad_full"))
                    except BaseException as error:
                        reader_errors.append(error)
                    finally:
                        reader_observed.set()

                namespace["json_bytes"] = blocked_encoder
                writer_thread = threading.Thread(target=writer, daemon=True)
                reader_thread = threading.Thread(target=reader, daemon=True)
                writer_thread.start()
                reader_started = False
                try:
                    if not writer_entered.wait(5.0):
                        raise RuntimeError("unit writer never reached actual encoder call")
                    reader_thread.start()
                    reader_started = True
                    if not reader_observed.wait(5.0):
                        raise RuntimeError("unit reader made no bounded observation")
                    path = root / "families" / "seq_grad_full.json"
                    early_exists = path.is_file()
                    early = path.read_bytes() if early_exists else None
                    early_waited = reader_waited.is_set()
                finally:
                    writer_release.set()
                    writer_thread.join(5.0)
                    if reader_started:
                        reader_thread.join(5.0)
                if writer_thread.is_alive() or (reader_started and reader_thread.is_alive()):
                    raise RuntimeError("unit worker thread did not terminate")
                if writer_errors:
                    raise RuntimeError("actual writer failed: " + repr(writer_errors[0]))
                observation = {
                    "case": "concurrent",
                    "source": row["path"],
                    "early_final_exists": early_exists,
                    "early_final_bytes": None if early is None else len(early),
                    "early_final_sha256": None if early is None else hashlib.sha256(early).hexdigest(),
                    "actual_reader_waited_before_release": early_waited,
                    "actual_reader_error": None if not reader_errors else type(reader_errors[0]).__name__,
                    "threads_joined": True,
                }
                self.observations.append(observation)
                if reader_errors:
                    error = reader_errors[0]
                    if not isinstance(error, json.JSONDecodeError) or early != b"" or not early_exists:
                        raise RuntimeError("unexpected reader failure: " + repr(error))
                    self.fail("SCAN-PUBLISH-01 actual reader decoded empty final name before writer publication")
                self.assertFalse(early_exists, "SCAN-PUBLISH-01 final name became visible before encoding completed")
                self.assertTrue(early_waited)
                self.assertEqual(len(read_values), 1)
                frozen, selected = read_values[0]
                self.assertEqual(selected, self.value["selected"])
                self.assertEqual(json.loads(frozen), self.value)


if __name__ == "__main__":
    unittest.main()
