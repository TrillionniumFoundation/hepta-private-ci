"""New upload-path unit qualification; synthetic bytes, no real SDK or science.

Opaque boundary archives exercise this transfer method's contract. They are
not evidence of ZIP extraction, a real server, or end-to-end science success.
No original sink/route tests are imported or repeated.
"""
import base64
import copy
import hashlib
import json
import os
from pathlib import Path
import tempfile
import unittest
import hepta_colab as adapter
import stage_phase_receipts as phases

CASE_ROOT = None
CHUNK = 1 << 20
SENTINEL = "raise AssertionError('FUNCTIONAL_FIXTURE_NOT_SCIENCE')\n"


def pattern(n):
    unit = bytes(range(256))
    return (unit * ((n + 255) // 256))[:n]


class Fixture:
    def __init__(self, root, n, *, long_ascii_identity=False):
        self.root = Path(root)
        self.root.mkdir(mode=0o700)
        self.data = pattern(n)
        capture = phases.policy(adapter.__file__)
        identity = {
            "job_id": "11111111-2222-4333-8444-555555555555",
            "endpoint": "e" * (1024 if long_ascii_identity else 32),
            "kernel_id": "k" * (1024 if long_ascii_identity else 36),
            "session_id": "s" * (1024 if long_ascii_identity else 36),
        }
        private = {
            "schema": adapter.private.SCHEMA,
            "router_binding": {"task_id": "chunk-fixture", "intent_sha256": "1" * 64,
                               "account_identity_sha256": "2" * 64},
            "manifest_sha256": "3" * 64,
            "files": [{"name": "fixture.bin", "bytes": 17, "sha256": "4" * 64}],
            "total_bytes": 17,
            "archive": {"bytes": n, "sha256": adapter.sha256(self.data)},
            "process_profile": adapter.private.PROCESS_PROFILE.copy(),
            "protocol_sha256": adapter.sha256(Path(adapter.private.__file__).read_bytes()),
        }
        self.job = identity | {
            "profile_hash": "5" * 64, "code": SENTINEL,
            "code_sha256": adapter.sha256(SENTINEL.encode()),
            "runner_sha256": adapter.sha256(adapter.RUNNER.read_bytes()),
            "artifacts": [adapter.private.ATTESTATION, adapter.private.RESOURCE_ATTESTATION],
            "wall_seconds": 60,
            "private_input": {"contract": private, "phase_capture": capture},
        }
        request = {"profile_hash": self.job["profile_hash"], "code": SENTINEL,
                   "artifacts": self.job["artifacts"], "wall_seconds": 60,
                   "runner_sha256": self.job["runner_sha256"], "adapter_schema": 2,
                   "private_inputs": private, "phase_capture": capture}
        self.job["payload_sha256"] = adapter.sha256(adapter.canonical(request))
        self.payload = identity | {
            "payload_sha256": self.job["payload_sha256"],
            "code_sha256": self.job["code_sha256"], "wall_seconds": 60,
            "artifacts": self.job["artifacts"], "private_inputs": private,
            "remote_dir": "/content/SYNTHETIC_ONLY/" + identity["job_id"],
        }
        _, stage, claim = adapter.private.contract(self.payload)
        self.claim_path = str(stage / "claim.json")
        self.destination = str(stage / "inputs.zip")
        self.files = {self.claim_path: adapter.private.canonical(claim)}
        self.trace, self.puts = [], []
        self.fail_at = None
        self.fail_after_commit = False
        self.corrupt_readback = None
        self.failure = ConnectionError("FIXTURE_MESSAGE_MUST_NOT_ENTER_RECEIPTS")
        self.recorder = phases.for_job(self.job, self.root, adapter.__file__)
        assert isinstance(self.recorder, phases.Recorder)
        # Real constructor authenticates; it is explicitly never called.
        self.provider = adapter.OfficialSDKProvider.__new__(adapter.OfficialSDKProvider)
        self.provider.read_bytes = self.read
        self.provider.contents = self

    def read(self, path):
        self.trace.append(("read", path))
        if path not in self.files:
            raise FileNotFoundError("synthetic_missing")
        raw = bytes(self.files[path])
        if path == self.destination and self.corrupt_readback == "same_length":
            return raw[:-1] + bytes([raw[-1] ^ 1])
        if path == self.destination and self.corrupt_readback == "truncated":
            return raw[:-1]
        return raw

    def _request(self, method, path, params=None, json_data=None):
        assert method == "PUT" and path == self.destination and params is None
        model = json_data
        assert set(model) in ({"name", "path", "type", "format", "content"},
                              {"name", "path", "type", "format", "content", "chunk"})
        assert model["name"] == "inputs.zip" and model["path"] == path
        assert model["type"] == "file" and model["format"] == "base64"
        raw = base64.b64decode(model["content"], validate=True)
        assert 0 < len(raw) <= CHUNK
        item = {"ordinal": len(self.puts) + 1, "chunk": model.get("chunk"),
                "bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}
        self.puts.append(item)
        self.trace.append(("put", item["ordinal"]))
        failed = item["ordinal"] == self.fail_at
        if failed and not self.fail_after_commit:
            raise self.failure
        if item["chunk"] is None or item["chunk"] == 1:
            assert path not in self.files, "fixture forbids overwrite"
            self.files[path] = bytearray(raw)
        else:
            assert path in self.files and isinstance(self.files[path], bytearray)
            expected = -1 if sum(x["bytes"] for x in self.puts) == len(self.data) else item["ordinal"]
            assert item["chunk"] == expected
            self.files[path].extend(raw)
        if failed:
            raise self.failure
        return {"type": "file", "name": "inputs.zip", "path": path, "content": None}

    def invoke(self, data=None, payload=None):
        with phases.bind(self.recorder):
            return self.provider.upload_private_archive(
                self.payload if payload is None else payload,
                self.data if data is None else data)

    def rows(self):
        if not self.recorder.journal.path.exists():
            return []
        return phases.decode_prefix(self.recorder.journal.path.read_bytes(),
                                    self.recorder.journal.binding)


class ChunkPaths(unittest.TestCase):
    def setUp(self):
        assert CASE_ROOT is not None
        self.case_root = Path(tempfile.mkdtemp(prefix=self._testMethodName + "-", dir=CASE_ROOT))
        self.fixtures = []

    def fixture(self, n, **kwargs):
        fx = Fixture(self.case_root / ("fixture-%d" % len(self.fixtures)), n, **kwargs)
        self.fixtures.append(fx)
        return fx

    def tearDown(self):
        for fx in self.fixtures:
            value = {"trace": fx.trace, "puts": fx.puts,
                     "synthetic_only": True, "actual_remote_requests": 0,
                     "declared_archive_bytes": len(fx.data),
                     "declared_archive_sha256": adapter.sha256(fx.data),
                     "retained_fake_files": {name: {"bytes": len(raw), "sha256": adapter.sha256(raw)}
                                             for name, raw in fx.files.items()},
                     "phase_capture_disabled": fx.recorder.disabled}
            with (fx.root / "TRANSFER_TRACE.json").open("x") as stream:
                json.dump(value, stream, sort_keys=True, indent=2)
                stream.write("\n");stream.flush();os.fsync(stream.fileno())

    def completed(self, fx, expected):
        fx.invoke()
        self.assertEqual([x["chunk"] for x in fx.puts], expected)
        self.assertEqual(bytes(fx.files[fx.destination]), fx.data)
        rows = fx.rows()
        self.assertFalse(fx.recorder.disabled)
        self.assertEqual(rows[-1]["phase"], "archive_readback_verify")
        self.assertEqual(rows[-1]["transition"], "RETURN")
        self.assertEqual(sum(r["phase"] == "archive_put" and r["transition"] == "ENTER" for r in rows), len(expected))
        self.assertFalse(any(r["transition"] == "RAISE" for r in rows))
        self.assertEqual(fx.trace[-1], ("read", fx.destination))
        self.assertEqual(sum(x["bytes"] for x in fx.puts), len(fx.data))

    def test_01_small_omits_chunk(self):
        self.completed(self.fixture(953), [None])

    def test_02_exact_one_mib_omits_chunk(self):
        self.completed(self.fixture(CHUNK), [None])

    def test_03_one_mib_plus_one_finalizes_tail(self):
        fx = self.fixture(CHUNK + 1)
        self.completed(fx, [1, -1])
        self.assertEqual([x["bytes"] for x in fx.puts], [CHUNK, 1])

    def test_04_exact_two_mib_has_no_empty_tail(self):
        fx = self.fixture(2 * CHUNK)
        self.completed(fx, [1, -1])
        self.assertEqual([x["bytes"] for x in fx.puts], [CHUNK, CHUNK])

    def test_05_max_archive_and_full_synthetic_phase_budget(self):
        fx = self.fixture(adapter.private.MAX_BUNDLE, long_ascii_identity=True)
        r = fx.recorder
        with phases.bind(r):
            r.observe("local_dispatch_claimed", {"submit_attempts": 1})
            for phase in ("provider_open", "claim_absence_check", "prepare_execute",
                          "prepare_disconnect", "claim_verify", "local_archive_verify"):
                r.call(phase, lambda: None)  # synthetic control event; no wrapper
            r.call("archive_upload", lambda: fx.provider.upload_private_archive(fx.payload, fx.data))
            for phase in ("science_wrapper_execute", "provider_disconnect",
                          "provider_open", "provider_disconnect", "provider_open", "provider_disconnect"):
                r.call(phase, lambda: None)  # synthetic receipt-only marker
            r.observe("child_process_created_observed", {"status_bytes": 1, "status_sha256": "6" * 64,
                                                        "cloud_pid": 1, "cloud_process_group": 1})
            r.observe("terminal_receipt_verified", {"status_bytes": 1, "status_sha256": "7" * 64,
                                                   "state": "failed", "manifest_bytes": 1,
                                                   "manifest_sha256": "8" * 64})
        self.assertEqual([x["chunk"] for x in fx.puts], list(range(1, 9)) + [-1])
        self.assertEqual(bytes(fx.files[fx.destination]), fx.data)
        self.assertEqual(len(fx.rows()), 53)
        self.assertLessEqual(r.journal.path.stat().st_size, phases.MAX_BYTES)
        self.assertFalse(r.disabled)
        self.assertEqual((phases.MAX_RECORDS, phases.MAX_BYTES), (128, 262144))

    def failed_put(self, fx, ordinal):
        fx.fail_at = ordinal
        with self.assertRaises(ConnectionError) as caught:
            fx.invoke()
        self.assertIs(caught.exception, fx.failure)
        self.assertEqual(len(fx.puts), ordinal)
        rows = fx.rows()
        self.assertEqual((rows[-1]["phase"], rows[-1]["transition"]), ("archive_put", "RAISE"))
        self.assertFalse(any(r["phase"] == "archive_readback_verify" for r in rows))
        self.assertFalse(any(r["phase"] in {"science_wrapper_execute", "terminal_receipt_verified"} for r in rows))
        self.assertNotIn("FIXTURE_MESSAGE", fx.recorder.journal.path.read_text())

    def test_06_first_put_failure_is_not_retried(self):
        fx = self.fixture(2 * CHUNK + 1)
        self.failed_put(fx, 1)
        self.assertNotIn(fx.destination, fx.files)

    def test_07_middle_put_failure_retains_only_prefix(self):
        fx = self.fixture(2 * CHUNK + 1)
        self.failed_put(fx, 2)
        self.assertEqual(bytes(fx.files[fx.destination]), fx.data[:CHUNK])

    def test_08_changed_claim_refuses_before_put(self):
        fx = self.fixture(CHUNK + 1)
        claim = json.loads(fx.files[fx.claim_path])
        claim["payload_sha256"] = "9" * 64
        fx.files[fx.claim_path] = adapter.private.canonical(claim)
        with self.assertRaises(adapter.private.PrivateInputError):
            fx.invoke()
        self.assertEqual(fx.puts, [])
        self.assertEqual(fx.rows()[-1]["phase"], "upload_claim_verify")

    def test_09_existing_destination_is_not_overwritten(self):
        fx = self.fixture(CHUNK + 1)
        original = b"retained unknown prefix"
        fx.files[fx.destination] = original
        with self.assertRaises(adapter.IntegrityError):
            fx.invoke()
        self.assertEqual(fx.puts, [])
        self.assertEqual(fx.files[fx.destination], original)

    def test_10_wrong_input_bytes_refuse_before_any_io(self):
        fx = self.fixture(CHUNK + 1)
        bad = fx.data[:-1] + bytes([fx.data[-1] ^ 1])
        with self.assertRaises(adapter.private.PrivateInputError):
            fx.invoke(data=bad)
        self.assertEqual(fx.trace, [])
        self.assertEqual(fx.rows(), [])
        oversized = copy.deepcopy(fx.payload)
        oversized["private_inputs"]["archive"]["bytes"] = adapter.private.MAX_BUNDLE + 1
        with self.assertRaises(adapter.private.PrivateInputError):
            fx.invoke(payload=oversized)
        self.assertEqual(fx.trace, [])
        self.assertEqual((adapter.private.MAX_FILES, adapter.private.MAX_FILE,
                          adapter.private.MAX_TOTAL, adapter.private.MAX_BUNDLE),
                         (16, 4194304, 8388608, 9437184))
        manifest = {"schema": "hepta-private-input-manifest-v1", "owning_task": "chunk-fixture",
                    "is_private": True, "license_name": "fixture-only", "total_bytes": 8388609,
                    "files": [{"name": "f%d.bin" % i, "path": "/SYNTHETIC_ONLY/f%d.bin" % i,
                               "bytes": size, "sha256": "a" * 64}
                              for i, size in enumerate((4194304, 4194304, 1))]}
        with self.assertRaises(adapter.private.PrivateInputError):
            adapter.private.declaration(adapter.private.canonical(manifest), "chunk-fixture")
        self.assertEqual(fx.trace, [])

    def test_11_whole_readback_hash_and_size_remain_required(self):
        fx = self.fixture(CHUNK + 1)
        fx.corrupt_readback = "same_length"
        with self.assertRaises(adapter.private.PrivateInputError):
            fx.invoke()
        self.assertEqual([x["chunk"] for x in fx.puts], [1, -1])
        self.assertEqual((fx.rows()[-1]["phase"], fx.rows()[-1]["transition"]),
                         ("archive_readback_verify", "RAISE"))
        truncated = self.fixture(CHUNK + 1)
        truncated.corrupt_readback = "truncated"
        with self.assertRaises(adapter.private.PrivateInputError):
            truncated.invoke()
        self.assertEqual([x["chunk"] for x in truncated.puts], [1, -1])
        self.assertEqual((truncated.rows()[-1]["phase"], truncated.rows()[-1]["transition"]),
                         ("archive_readback_verify", "RAISE"))

    def test_12_uncertain_final_put_stops_without_probe_or_retry(self):
        fx = self.fixture(2 * CHUNK + 1)
        fx.fail_after_commit = True
        self.failed_put(fx, 3)
        self.assertEqual(bytes(fx.files[fx.destination]), fx.data)
        self.assertEqual(fx.trace[-1], ("put", 3))


CASE_NAMES = tuple(name for name in vars(ChunkPaths) if name.startswith("test_"))
assert len(CASE_NAMES) == 12 and len(set(CASE_NAMES)) == 12
