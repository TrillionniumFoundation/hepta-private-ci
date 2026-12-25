"""Regressions for observed collection faults; all network calls are mocked."""

import concurrent.futures
import json
from pathlib import Path
import tempfile
import threading
import types
import unittest
from unittest.mock import patch
import urllib.error

import collect
import stage_gate


class StageGateTests(unittest.TestCase):
    def test_arbitrary_freeze_and_empty_prior_never_reach_network(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / "unrelated.txt"
            source.write_bytes(b"unrelated")
            (root / "stage0.json").write_bytes(b"{}")
            freeze = root / "freeze.json"
            freeze.write_text(json.dumps({"next_stage": 1, "artifacts": [
                {"path": str(source), "sha256": collect.sha(source.read_bytes())}]}))
            with patch("collect.fetch_one") as fetch:
                with self.assertRaisesRegex(ValueError, "freeze schema"):
                    collect.run(root, 1, freeze)
                fetch.assert_not_called()
            with self.assertRaisesRegex(ValueError, "not complete"):
                stage_gate.verify_receipt(root, 0, None)

    def test_completed_stage_refuses_before_fetch_or_decode(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "stage0.json").write_bytes(b"{}")
            with patch("collect.fetch_one") as fetch, patch("collect.load_decoder") as decoder:
                with self.assertRaisesRegex(ValueError, "already exists"):
                    collect.run(root, 0, None)
                fetch.assert_not_called()
                decoder.assert_not_called()
            self.assertFalse(list(root.glob("*.incomplete*")))

    def test_shared_rate_refusal_stops_later_origin_attempts(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            stop, lock = threading.Event(), threading.Lock()
            refused = threading.Event()
            seen = []
            def response(request, **unused):
                seen.append(request.full_url)
                if "05h_ticks" in request.full_url:
                    refused.set()
                    raise urllib.error.HTTPError(request.full_url, 429, "limit", {}, None)
                raise AssertionError("no further request may follow the recorded refusal")
            with patch("collect.urllib.request.urlopen", side_effect=response):
                with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
                    first = pool.submit(collect.fetch_one, root, 5, 5, None, stop, None, lock)
                    self.assertTrue(refused.wait(2))
                    second = pool.submit(collect.fetch_one, root, 5, 6, None, stop, None, lock)
                    self.assertFalse(first.result()["complete"])
                    self.assertFalse(second.result()["complete"])
            self.assertEqual(len(seen), 1)

    def test_failed_publication_leaves_no_partial_destination(self):
        with tempfile.TemporaryDirectory() as directory:
            root, body = Path(directory), b"complete payload"
            path = root / "hour.bi5"
            with patch("stage_gate.os.link", side_effect=OSError("injected publication failure")):
                with self.assertRaises(OSError):
                    stage_gate.publish_new(path, body)
            self.assertEqual(list(root.iterdir()), [])
            stage_gate.publish_new(path, body)
            with self.assertRaises(FileExistsError):
                stage_gate.publish_new(path, b"replacement")
            self.assertEqual(path.read_bytes(), body)

    def test_truncated_cached_hour_is_rejected_without_network(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            path = root / "2026/09/05/05h_ticks.bi5"
            path.parent.mkdir(parents=True)
            path.write_bytes(b"trunc")
            with patch("collect.urllib.request.urlopen") as call:
                with self.assertRaises((ValueError, EOFError, collect.load_decoder().lzma.LZMAError)):
                    collect.fetch_one(root, 5, 5, None)
                call.assert_not_called()
            self.assertEqual(path.read_bytes(), b"trunc")

    def test_retry_retains_first_exposure_identity(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            proof = {"freeze_sha256": "a" * 64, "prior_data_sha256": {"05.npz": "b" * 64},
                     "native_receipt_sha256": "d" * 64, "published_fit_sha256": "e" * 64}
            first = stage_gate.begin_attempt(root, 1, proof, collect.DECODER_SHA)
            self.assertEqual(first, stage_gate.begin_attempt(root, 1, proof, collect.DECODER_SHA))
            with self.assertRaisesRegex(ValueError, "previously exposed"):
                stage_gate.begin_attempt(root, 1, {**proof, "freeze_sha256": "c" * 64}, collect.DECODER_SHA)

    def test_freeze_swap_after_validation_is_not_rehashed_as_verified(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            prior, native = root / "stage0.json", root / "native-fit.json"
            prior.write_bytes(b"{}")
            native.write_bytes(b"{}")
            ci = stage_gate.input_guard.PRIOR / "october/fit.json"
            paths = {"stage0_receipt": prior, "runtime_fit": native, "ci_fit": ci}
            document = {"schema": stage_gate.SCHEMA, "next_stage": 1, "runtime_root": str(root),
                        "artifacts": {role: {"path": str(path), "sha256": collect.sha(path.read_bytes())}
                                      for role, path in paths.items()}}
            freeze = root / "freeze.json"
            freeze.write_bytes(stage_gate.canonical(document))
            data = {"05.npz": "a" * 64}
            def verified(*unused):
                freeze.write_bytes(b'{"changed":true}')
                return {"verified": True, "receipt_sha256": collect.sha(native.read_bytes()),
                        "data_sha256": data}
            with patch("stage_gate.input_guard.load_verified_fit", return_value=(
                    {"raw_hour_sha256_verified": True}, [], None)), patch(
                    "stage_gate.verify_receipt", return_value={"receipt_sha256": collect.sha(prior.read_bytes()),
                                                              "data_sha256": data}), patch(
                    "stage_gate.verify_native", side_effect=verified):
                with self.assertRaisesRegex(ValueError, "freeze changed"):
                    stage_gate.verify_freeze(freeze, 1, root, None)

    def test_fetch_and_decoding_must_observe_same_hour_bytes(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            hours = {str(h): {"sha256": "b" * 64, "bytes": 17} for h in range(5, 16)}
            decoder = types.SimpleNamespace(build=lambda *args: ({}, {"hours": hours, "missing_hours": []}))
            def fetch(root, day, hour, *unused):
                return {"path": f"2026/09/{day:02}/{hour:02}h_ticks.bi5", "sha256": "a" * 64,
                        "bytes": 17, "complete": True}
            with patch("collect.STAGES", ([5], [15], [21])), patch(
                    "collect.fetch_one", side_effect=fetch), patch("collect.load_decoder", return_value=decoder):
                with self.assertRaisesRegex(ValueError, "between collection and decoding"):
                    collect.run(root, 0, None)
            self.assertFalse((root / "stage0.json").exists())

    def test_retry_after_survives_a_new_request_event(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            error = urllib.error.HTTPError("https://www.dukascopy.com/", 429, "limit",
                                           {"Retry-After": "120"}, None)
            with patch("collect.time.time", return_value=1000.), patch(
                    "collect.urllib.request.urlopen", side_effect=error) as request:
                first = collect.fetch_one(root, 5, 5, None, threading.Event())
                self.assertEqual(request.call_count, 1)
                self.assertFalse(first["complete"])
            with patch("collect.time.time", return_value=1061.), patch(
                    "collect.urllib.request.urlopen") as request:
                second = collect.fetch_one(root, 5, 5, None, threading.Event())
                self.assertFalse(second["complete"])
                self.assertEqual(second["errors"][0]["error"], "SourceCooldown")
                request.assert_not_called()
            with patch("collect.time.time", return_value=1120.):
                collect.respect_source_cooldown(root)

    def test_probe_exception_retains_attempt_and_failure_reason(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            with patch("collect.fetch_one", side_effect=ValueError("changed published bytes")):
                with self.assertRaisesRegex(ValueError, "changed published bytes"):
                    collect.run(root, 0, None)
            failures = list(root.glob("stage0.incomplete.*.json"))
            self.assertEqual(len(failures), 1)
            result = json.loads(failures[0].read_bytes())
            self.assertEqual(result["message"], "changed published bytes")
            self.assertEqual(result["attempt_sha256"], collect.sha((root / "stage0.attempt.json").read_bytes()))
            self.assertFalse((root / "stage0.json").exists())


if __name__ == "__main__":
    unittest.main()
