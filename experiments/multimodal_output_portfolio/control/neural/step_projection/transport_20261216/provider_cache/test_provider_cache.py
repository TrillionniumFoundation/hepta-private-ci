#!/usr/bin/env python3
"""Deterministic synthetic protocol fixtures; no provider run or source execution."""
import argparse
import hashlib
import io
import json
from pathlib import Path
import platform
import tempfile
import time
import unittest
import zipfile

import multipart_core as c
import verify_provider_cache as v

WRAPPER = None


def digest(data):
    return hashlib.sha256(data).hexdigest()


def encoded(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":")).encode()


class Fixture:
    def __init__(self, root, wrapper=None):
        self.root, self.cache = root, root / "cache"
        self.cache.mkdir()
        self.identity = {"job_id": "11111111-1111-4111-8111-111111111111", "payload_sha256": "2"*64,
                         "endpoint": "fixture-endpoint", "kernel_id": "fixture-kernel", "session_id": "fixture-session"}
        self.members, records = [], []
        bodies = [("cloud_step_projection_bundle.py", WRAPPER if wrapper is None else wrapper),
                  ("outputs/step_projection/fixture.txt", b"opaque fixture; never executed\n"),
                  ("logs/empty.txt", b"")]
        for i, (path, body) in enumerate(bodies):
            member = f"chunks/{i:05d}/0000000000.bin"
            self.members.append((member, body))
            records.append({"path": path, "bytes": len(body), "sha256": digest(body), "chunks": [{
                "artifact": c.PARTS[0], "member": member, "offset": 0, "bytes": len(body), "sha256": digest(body)}]})
        self.parts, self.part_bytes = [], {}
        for name in c.PARTS:
            self.part_bytes[name] = self.make_zip(self.members if name == c.PARTS[0] else [])
            raw = self.part_bytes[name]
            self.parts.append({"path": name, "bytes": len(raw), "sha256": digest(raw),
                               "chunk_count": len(self.members) if name == c.PARTS[0] else 0})
        self.index = {"schema": "hepta-multipart-artifacts-v1", "request_id": c.SCIENCE_ID,
            "artifacts": self.parts, "part_bytes_strictly_below": 30*1024*1024,
            "existing_provider_per_file_cap": 32*1024*1024, "collection_bound": c.CAP,
            "file_count": len(records), "unpacked_bytes": sum(r["bytes"] for r in records), "files": records}
        self.delivery = {"schema": "hepta-step-projection-delivery-v1", "request_id": c.SCIENCE_ID,
            "commit": c.COMMIT, "wrapper_sha256": c.SOURCE_SHA, "scientific_complete": True,
            "complete": True, "transport_complete": True, "scientific_source_reexecuted": False,
            "expected_parts": c.PARTS, "expected_index": c.INDEX, "artifact": {"artifacts": self.parts}}
        self.manifest = {**self.identity, "entries": {}, "errors": []}
        self.terminal = {**self.identity, "state": "succeeded", "exit_code": 0,
                         "execution_started": True, "cloud_execution_stopped": True, "cloud_process_group_alive": False}
        self.execute = {"ok": True, "result": {"schema": "hepta-compute-job-v1", "request_id": "offline-fixture",
            "provider": "colab", "adapter_job_id": self.identity["job_id"],
            "intent": {"source_sha256": c.SOURCE_SHA, "accelerator": "T4", "timeout": 600, "artifacts": c.NAMES},
            "receipts": {"submit_local": {**self.identity, "code_sha256": c.SOURCE_SHA}}}}
        self.refresh()

    @staticmethod
    def make_zip(members, compression=zipfile.ZIP_STORED):
        stream = io.BytesIO()
        with zipfile.ZipFile(stream, "w", compression=compression) as bundle:
            for name, body in members:
                bundle.writestr(name, body)
        return stream.getvalue()

    def refresh(self):
        raw_index = encoded(self.index)
        self.delivery["artifact"]["index"] = {"path": c.INDEX, "bytes": len(raw_index), "sha256": digest(raw_index)}
        data = {**self.part_bytes, c.INDEX: raw_index, c.DELIVERY: encoded(self.delivery),
                "stdout": b"fixture stdout\n", "stderr": b""}
        self.manifest["entries"] = {}
        for name, raw in data.items():
            checksum = digest(raw)
            (self.cache / checksum).write_bytes(raw)
            suffix = name+".bin" if name in ("stdout", "stderr") else "work/"+name
            self.manifest["entries"][name] = {"size": len(raw), "sha256": checksum,
                "remote_path": "/content/hepta_jobs/"+self.identity["job_id"]+"/"+suffix}
        self.snapshot()

    def snapshot(self):
        self.paths, self.hashes = {}, {}
        manifest_raw = encoded(self.manifest)
        self.terminal.update(artifact_manifest_sha256=digest(manifest_raw), artifact_manifest_size=len(manifest_raw))
        for role, value in (("manifest", self.manifest), ("terminal", self.terminal), ("execute", self.execute)):
            raw = encoded(value)
            self.paths[role] = self.root / (role+".json")
            self.paths[role].write_bytes(raw)
            self.hashes[role] = digest(raw)

    def run(self):
        return v.verify(self.cache, self.root/"decoded", self.paths["manifest"], self.hashes["manifest"],
                        self.paths["terminal"], self.hashes["terminal"], self.paths["execute"], self.hashes["execute"],
                        "offline-fixture")


class Tests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.fx = Fixture(self.root)

    def rejects(self, message=None):
        with self.assertRaises(c.IntegrityError) as caught:
            self.fx.run()
        if message:
            self.assertIn(message, str(caught.exception))
        report = json.loads((self.root/"decoded"/v.REPORT).read_text())
        self.assertIs(report["integrity_complete"], False)
        self.assertIs(report["router_collection_verified"], False)
        return report

    def test_valid_round_trip_source_and_empty_chunk(self):
        result = self.fx.run()
        self.assertTrue(result["integrity_complete"])
        self.assertEqual(result["provider_file_count"], 21)
        self.assertEqual(result["artifact_count"], 19)
        self.assertFalse(result["router_collection_verified"])
        self.assertFalse(result["runtime_release_verified"])
        self.assertEqual((self.root/"decoded/cloud_step_projection_bundle.py").read_bytes(), WRAPPER)
        self.assertEqual((self.root/"decoded/logs/empty.txt").read_bytes(), b"")

    def test_three_external_anchors(self):
        for role in ("manifest", "terminal", "execute"):
            child = self.root / role
            child.mkdir()
            fx = Fixture(child)
            fx.hashes[role] = "0"*64
            with self.assertRaisesRegex(c.IntegrityError, "external evidence anchor"):
                fx.run()

    def test_payload_identity_is_not_source_hash(self):
        self.assertNotEqual(self.fx.identity["payload_sha256"], c.SOURCE_SHA)
        self.fx.manifest["payload_sha256"] = "3"*64
        self.fx.snapshot()
        self.rejects("provider identity")

    def test_source_contract(self):
        self.fx.execute["result"]["receipts"]["submit_local"]["code_sha256"] = "0"*64
        self.fx.snapshot()
        self.rejects("submitted source")

    def test_terminal_manifest_size(self):
        self.fx.terminal["artifact_manifest_size"] = 1
        raw = encoded(self.fx.terminal)
        self.fx.paths["terminal"].write_bytes(raw)
        self.fx.hashes["terminal"] = digest(raw)
        self.rejects("terminal manifest binding")

    def test_remote_path(self):
        self.fx.manifest["entries"]["stdout"]["remote_path"] += "/../escape"
        self.fx.snapshot()
        self.rejects("remote path")

    def test_missing_data_preserves_two_logs(self):
        for name in c.NAMES:
            (self.fx.cache/self.fx.manifest["entries"][name]["sha256"]).unlink(missing_ok=True)
        report = self.rejects("cache incomplete")
        self.assertEqual(len(report["missing_provider_files"]), 19)
        self.assertEqual(len(report["available_provider_files"]), 2)

    def test_exact_provider_set(self):
        del self.fx.manifest["entries"]["stderr"]
        self.fx.snapshot()
        self.rejects("provider file set")

    def test_part_corruption(self):
        path = self.fx.cache/self.fx.manifest["entries"][c.PARTS[0]]["sha256"]
        path.write_bytes(path.read_bytes()+b"tampered")
        self.rejects("CAS file hash or size")

    def test_path_offset_duplicate_and_boolean(self):
        mutations = (("path", "outputs/../../escape"), ("offset", 1), ("duplicate", None), ("boolean", None))
        for label, value in mutations:
            child = self.root/label
            child.mkdir()
            fx = Fixture(child)
            if label == "path":
                fx.index["files"][1]["path"] = value
            elif label == "offset":
                fx.index["files"][1]["chunks"][0]["offset"] = value
            elif label == "duplicate":
                fx.index["files"][1]["path"] = fx.index["files"][0]["path"]
            else:
                fx.delivery["scientific_complete"] = "false"
            fx.refresh()
            with self.assertRaises(c.IntegrityError):
                fx.run()

    def test_false_file_hash_retains_partial(self):
        self.fx.index["files"][1]["sha256"] = "0"*64
        self.fx.refresh()
        self.rejects("file bytes mismatch")
        self.assertTrue((self.root/"decoded/.partials/00001.part").is_file())

    def test_reconstructed_source_identity(self):
        child = self.root/"wrong_source"
        child.mkdir()
        fx = Fixture(child, wrapper=b"wrong source, never executed")
        with self.assertRaisesRegex(c.IntegrityError, "wrapper source"):
            fx.run()

    def test_zip_compression_and_unindexed_member(self):
        for label in ("compression", "unindexed"):
            child = self.root/label
            child.mkdir()
            fx = Fixture(child)
            members = fx.members+([("unused.bin", b"x")] if label == "unindexed" else [])
            raw = fx.make_zip(members, zipfile.ZIP_DEFLATED if label == "compression" else zipfile.ZIP_STORED)
            fx.part_bytes[c.PARTS[0]] = raw
            fx.parts[0].update(bytes=len(raw), sha256=digest(raw))
            fx.refresh()
            with self.assertRaises(c.IntegrityError):
                fx.run()

    def test_scientific_failure_stays_distinct(self):
        self.fx.delivery.update(scientific_complete=False, complete=False)
        self.fx.refresh()
        result = self.fx.run()
        self.assertTrue(result["integrity_complete"])
        self.assertFalse(result["scientific_complete_reported"])

    def test_input_races_are_fail_closed(self):
        for role in ("metadata", "terminal"):
            child = self.root/role
            child.mkdir()
            fx = Fixture(child)
            original, changed = c.file_hash, False
            target = fx.cache/fx.manifest["entries"][c.INDEX]["sha256"] if role == "metadata" else fx.paths["terminal"]
            def racing(path, cap, *, keep=False):
                nonlocal changed
                value = original(path, cap, keep=keep)
                if Path(path) == target and keep and not changed:
                    changed = True
                    Path(path).write_bytes(Path(path).read_bytes()+b" ")
                return value
            c.file_hash = racing
            try:
                with self.assertRaisesRegex(c.IntegrityError, "retained"):
                    fx.run()
                self.assertFalse(json.loads((child/"decoded"/v.REPORT).read_text())["integrity_complete"])
            finally:
                c.file_hash = original

    def test_aggregate_bound_without_allocating_large_files(self):
        for path in self.fx.cache.iterdir():
            path.unlink()
        for name, row in self.fx.manifest["entries"].items():
            row["size"] = 30*1024*1024-1 if name in c.PARTS else 1024*1024
        self.fx.snapshot()
        self.rejects("aggregate provider")

    def test_no_symlink(self):
        path = self.fx.cache/self.fx.manifest["entries"]["stdout"]["sha256"]
        path.unlink()
        path.symlink_to(self.fx.paths["manifest"])
        self.rejects("symlink")

    def test_existing_output_is_preserved(self):
        output = self.root/"decoded"
        output.mkdir()
        (output/"sentinel").write_text("keep")
        with self.assertRaises(c.IntegrityError):
            self.fx.run()
        self.assertEqual((output/"sentinel").read_text(), "keep")

    def test_duplicate_json_key(self):
        with self.assertRaises(c.IntegrityError):
            c.json_bytes(b'{"a":1,"a":2}')


def main():
    global WRAPPER
    parser = argparse.ArgumentParser()
    parser.add_argument("--wrapper-source", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    WRAPPER = args.wrapper_source.read_bytes()
    if digest(WRAPPER) != c.SOURCE_SHA:
        raise ValueError("fixture requires exact frozen source bytes, never executed")
    started = time.perf_counter()
    stream = io.StringIO()
    result = unittest.TextTestRunner(stream=stream, verbosity=2).run(unittest.defaultTestLoader.loadTestsFromTestCase(Tests))
    files = (Path(__file__), Path(c.__file__), Path(v.__file__), args.wrapper_source)
    report = {"scope": "synthetic provider protocol engineering fixtures", "status": "passed" if result.wasSuccessful() else "failed",
              "python": platform.python_version(), "tests_run": result.testsRun, "failures": len(result.failures),
              "errors": len(result.errors), "science_runs": 0, "recovered_real_provider_artifacts": False,
              "wrapper_source_executed": False, "wall_seconds": time.perf_counter()-started,
              "source_sha256": {str(p): digest(p.read_bytes()) for p in files}, "unittest_output": stream.getvalue()}
    args.output.write_text(json.dumps(report, indent=2)+"\n", encoding="utf-8")
    print(json.dumps({k: val for k, val in report.items() if k not in ("source_sha256", "unittest_output")}))
    if not result.wasSuccessful():
        print(stream.getvalue())
    return 0 if result.wasSuccessful() else 1


if __name__ == "__main__":
    raise SystemExit(main())

