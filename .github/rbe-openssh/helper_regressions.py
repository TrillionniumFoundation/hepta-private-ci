#!/usr/bin/python3
"""Offline helper regressions only: no image, registry or original product test."""

import importlib
import io
import json
from pathlib import Path
import signal
import subprocess
import sys
import tarfile
import tempfile
import time
from types import SimpleNamespace
import unittest
from unittest.mock import patch
import hashlib

SOURCE = Path(sys.argv.pop(1)).resolve(strict=True)
sys.path.insert(0, str(SOURCE))
common = importlib.import_module("common")
builder = importlib.import_module("build_image")
publisher = importlib.import_module("publish_image")
WANTED = (
    "usr/local/lib/hepta-rbe-openssh/image_prepare.py",
    "usr/local/share/hepta-rbe-openssh/install.json",
    "usr/local/share/hepta-rbe-openssh/tool-test.json",
    "usr/local/lib/hepta-rbe-openssh/tool_supply.py",
    "usr/bin/ssh-keygen",
)


def layer(root, items):
    data = io.BytesIO()
    with tarfile.open(fileobj=data, mode="w") as archive:
        for name, kind, raw in items:
            item = tarfile.TarInfo(name)
            item.uid = item.gid = 0
            item.mode = 0o444
            if kind == "symlink":
                item.type = tarfile.SYMTYPE
                item.linkname = "elsewhere"
                archive.addfile(item)
            elif kind == "directory":
                item.type = tarfile.DIRTYPE
                item.mode = 0o755
                archive.addfile(item)
            else:
                item.size = len(raw)
                archive.addfile(item, io.BytesIO(raw))
    raw = data.getvalue()
    digest = hashlib.sha256(raw).hexdigest()
    target = root / "blobs/sha256" / digest
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(raw)
    return {
        "digest": "sha256:" + digest,
        "size": len(raw),
        "mediaType": "application/vnd.oci.image.layer.v1.tar",
    }


class OverlayTests(unittest.TestCase):
    def run_layers(self, upper):
        with tempfile.TemporaryDirectory(prefix="rbe-helper-overlay-") as temporary:
            root = Path(temporary)
            original = layer(
                root, [(name, "file", b"old:" + name.encode()) for name in WANTED]
            )
            changed = layer(root, upper)
            return builder.retained_files(root, {"layers": [original, changed]})

    def test_root_opaque_hides_all_lower_receipts(self):
        with self.assertRaises(RuntimeError):
            self.run_layers([(".wh..wh..opq", "file", b"")])

    def test_file_or_symlink_ancestor_hides_lower_receipts(self):
        for kind in ("file", "symlink"):
            with self.subTest(kind=kind), self.assertRaises(RuntimeError):
                self.run_layers(
                    [("usr/local/share/hepta-rbe-openssh", kind, b"blocker")]
                )

    def test_opaque_whiteout_does_not_hide_same_layer_replacements(self):
        upper = [(name, "file", b"new:" + name.encode()) for name in WANTED[1:]]
        upper.append(("usr/local/share/hepta-rbe-openssh/.wh..wh..opq", "file", b""))
        actual = self.run_layers(upper)
        self.assertEqual(actual[WANTED[0]][0], b"old:" + WANTED[0].encode())
        for name in WANTED[1:]:
            self.assertEqual(actual[name][0], b"new:" + name.encode())

    def test_individual_whiteout_still_rejects_missing_receipt(self):
        with self.assertRaises(RuntimeError):
            self.run_layers(
                [("usr/local/share/hepta-rbe-openssh/.wh.install.json", "file", b"")]
            )

    def test_regular_replacement_remains_valid(self):
        actual = self.run_layers([(WANTED[1], "file", b"new-install")])
        self.assertEqual(actual[WANTED[1]][0], b"new-install")
        self.assertEqual(actual[WANTED[0]][0], b"old:" + WANTED[0].encode())


class NoNetworkRegistry(publisher.Registry):
    def __init__(self, location, upload_uuid=None):
        self.prefix = "/v2/" + common.REGISTRY_REPOSITORY + "/"
        self.location, self.calls = location, []
        self.upload_uuid = upload_uuid
        self.evidence = SimpleNamespace(state={})

    def request(self, method, path, *, body=None, headers=None):
        self.calls.append((method, path))
        if method == "HEAD":
            return 404, {}, b""
        if method == "POST":
            response_headers = {"location": self.location}
            if self.upload_uuid is not None:
                response_headers["docker-upload-uuid"] = self.upload_uuid
            return 202, response_headers, b""
        if method == "PUT":
            self.test_digest = "sha256:" + common.sha_file(body)
            return 201, {"docker-content-digest": self.test_digest}, b""
        raise AssertionError("unexpected offline request")


class LocationTests(unittest.TestCase):
    def exercise(self, location, upload_uuid=None, *, registry=None):
        if registry is None:
            registry = NoNetworkRegistry(location, upload_uuid)
        with tempfile.TemporaryDirectory(prefix="rbe-helper-location-") as temporary:
            root = Path(temporary)
            raw = b"content-addressed offline test blob"
            digest = hashlib.sha256(raw).hexdigest()
            target = root / "blobs/sha256" / digest
            target.parent.mkdir(parents=True)
            target.write_bytes(raw)
            descriptor = {"digest": "sha256:" + digest, "size": len(raw)}
            registry.blob(descriptor, root)
        return registry

    def test_literal_parent_location_is_rejected_before_put(self):
        prefix = "/v2/" + common.REGISTRY_REPOSITORY + "/blobs/uploads/"
        with self.assertRaises(RuntimeError):
            self.exercise(prefix + "a/../b")

    def test_valid_absolute_and_root_relative_upload_locations(self):
        path = (
            "/v2/"
            + common.REGISTRY_REPOSITORY
            + "/blobs/uploads/owned-id?_state=opaque"
        )
        for location in (path, "https://ghcr.io" + path):
            with self.subTest(location=location):
                registry = self.exercise(location)
                self.assertEqual(
                    [method for method, _ in registry.calls], ["HEAD", "POST", "PUT"]
                )
                self.assertTrue(
                    registry.calls[-1][1].startswith(path + "&digest=sha256%3A")
                )

    def reject_before_put(self, location, upload_uuid=None):
        registry = NoNetworkRegistry(location, upload_uuid)
        with self.assertRaises((RuntimeError, ValueError)):
            self.exercise(location, registry=registry)
        self.assertEqual([method for method, _ in registry.calls], ["HEAD", "POST"])

    def test_ghcr_singular_upload_locations_are_bound_to_one_session(self):
        prefix = "/v2/" + common.REGISTRY_REPOSITORY + "/blobs/upload/"
        for session in ("owned-id", "7d8507d3-d549-4fad-9113-aaea462eeb23"):
            path = prefix + session
            for location in (path, "https://ghcr.io" + path):
                with self.subTest(location=location):
                    registry = self.exercise(location, session)
                    self.assertEqual(
                        [method for method, _ in registry.calls],
                        ["HEAD", "POST", "PUT"],
                    )
                    self.assertTrue(registry.calls[-1][1].startswith(path + "?digest="))

    def test_upload_query_bytes_and_order_are_preserved(self):
        query = "_state=A%2fb+C%20D&z=&_state=second%2Fvalue&opaque=%FF&flag"
        for route in ("uploads", "upload"):
            path = "/v2/" + common.REGISTRY_REPOSITORY + "/blobs/" + route + "/owned-id"
            with self.subTest(route=route):
                registry = self.exercise(path + "?" + query, "owned-id")
                self.assertTrue(
                    registry.calls[-1][1].startswith(
                        path + "?" + query + "&digest=sha256%3A"
                    )
                )
                self.assertEqual(registry.calls[-1][1].count("&digest="), 1)

    def test_upload_location_rejects_foreign_origins_credentials_and_ports(self):
        path = "/v2/" + common.REGISTRY_REPOSITORY + "/blobs/upload/owned-id"
        for origin in (
            "http://ghcr.io",
            "https://other.example",
            "https://ghcr.io.other.example",
            "https://user@ghcr.io",
            "https://user:password@ghcr.io",
            "https://ghcr.io:443",
            "https://ghcr.io:444",
            "//other.example",
        ):
            with self.subTest(origin=origin):
                self.reject_before_put(origin + path, "owned-id")

    def test_upload_location_rejects_other_repositories_and_path_suffixes(self):
        prefix = "/v2/" + common.REGISTRY_REPOSITORY
        for path in (
            "/v2/another/repository/blobs/upload/owned-id",
            prefix + "-other/blobs/upload/owned-id",
            prefix + "/manifests/owned-id",
            prefix + "/blobs/upload/owned-id/other",
            prefix + "/blobs/upload/owned-id/",
            prefix + "/blobs/uploads/",
            prefix + "/blobs/upload/",
        ):
            with self.subTest(path=path):
                self.reject_before_put(path, "owned-id")

    def test_upload_location_binds_optional_uuid_header(self):
        path = "/v2/" + common.REGISTRY_REPOSITORY + "/blobs/upload/owned-id"
        for supplied in (None, "owned-id"):
            with self.subTest(supplied=supplied):
                registry = self.exercise(path, supplied)
                observation = registry.evidence.state["registry_upload_locations"][-1]
                self.assertTrue(observation["validated"])
                self.assertEqual(
                    observation["upload_uuid_header_present"], supplied is not None
                )
        for supplied in ("", "other-id", "owned-id/other", "owned%2Did"):
            with self.subTest(supplied=supplied):
                self.reject_before_put(path, supplied)
        for session in (".", "..", "id/other", "x" * 257):
            with self.subTest(session=session):
                self.reject_before_put(path.removesuffix("owned-id") + session, session)

    def test_upload_location_rejects_encoded_and_noncanonical_paths(self):
        prefix = "/v2/" + common.REGISTRY_REPOSITORY + "/blobs/upload/"
        for suffix in (
            "%2Fowned-id",
            "%2fowned-id",
            "%2E/owned-id",
            "%2e%2e/owned-id",
            "%252fowned-id",
            "a/../owned-id",
            "./owned-id",
            "/owned-id",
            "owned-id\\other",
            "owned-id#fragment",
        ):
            with self.subTest(suffix=suffix):
                self.reject_before_put(prefix + suffix, "owned-id")

    def test_upload_location_rejects_prebound_digest_and_invalid_query_keys(self):
        prefix = "/v2/" + common.REGISTRY_REPOSITORY + "/blobs/upload/owned-id?"
        for query in (
            "digest=sha256%3Aalready-bound",
            "digest=",
            "di%67est=value",
            "%64igest=value",
            "Digest=value",
            "a=1&digest=value&b=2",
            "digest=one&digest=two",
            "%ff=value",
        ):
            with self.subTest(query=query):
                self.reject_before_put(prefix + query, "owned-id")

    def test_upload_location_diagnostics_do_not_retain_opaque_query_values(self):
        session = "fixture-sensitive-upload-session"
        query = "_state=fixture-sensitive-query%2f+%20&empty="
        path = "/v2/" + common.REGISTRY_REPOSITORY + "/blobs/upload/" + session
        registry = self.exercise("https://ghcr.io" + path + "?" + query, session)
        observation = registry.evidence.state["registry_upload_locations"][-1]
        rendered = json.dumps(observation)
        self.assertNotIn(session, rendered)
        self.assertNotIn("fixture-sensitive-query", rendered)
        self.assertNotIn(query, rendered)
        self.assertEqual(observation["upload_route"], "blobs/upload/")
        self.assertEqual(
            observation["upload_session_sha256"],
            hashlib.sha256(session.encode()).hexdigest(),
        )
        self.assertEqual(
            observation["query_sha256"], hashlib.sha256(query.encode()).hexdigest()
        )
        self.assertTrue(observation["same_https_registry"])
        self.assertTrue(observation["upload_uuid_header_matches"])
        self.assertTrue(observation["server_query_preserved_verbatim"])


class FakeChild:
    pid = 12345
    returncode = None

    def __init__(self):
        self.waits = []

    def poll(self):
        return None

    def wait(self, timeout=None):
        self.waits.append(timeout)
        if timeout is None:
            raise RuntimeError(
                "offline harness caught an unbounded wait; no process was launched"
            )
        raise subprocess.TimeoutExpired(["offline-owned-child"], timeout)


class DeadlineTests(unittest.TestCase):
    def test_interrupted_child_uses_only_remaining_hard_deadline(self):
        with tempfile.TemporaryDirectory(prefix="rbe-helper-wait-") as temporary:
            evidence = object.__new__(common.Evidence)
            evidence.root = Path(temporary)
            evidence.logs, evidence.state = [], {"status": "in-progress"}
            evidence.deadline = time.monotonic() + 31
            child = FakeChild()
            with (
                patch.object(common.subprocess, "Popen", return_value=child),
                patch.object(common.os, "killpg"),
                patch.object(common.signal, "setitimer"),
            ):
                with self.assertRaises(Exception):
                    evidence.command(["offline-owned-child"])
            self.assertEqual(len(child.waits), 2)
            self.assertTrue(
                all(value is not None and 0 < value <= 31 for value in child.waits)
            )
            self.assertTrue(evidence.state["terminal_unknown"])
            self.assertFalse(evidence.logs[0]["terminal_confirmed"])
            self.assertFalse(evidence.logs[0]["capture_complete"])

    def test_unknown_terminal_cannot_write_qualified_receipt(self):
        with tempfile.TemporaryDirectory(prefix="rbe-helper-terminal-") as temporary:
            evidence = object.__new__(common.Evidence)
            evidence.root, evidence.mode = Path(temporary), "build"
            evidence.logs = []
            evidence.started = time.monotonic()
            evidence.deadline = evidence.started + 1200
            evidence.state = {
                "status": "image-only-qualified",
                "terminal_unknown": True,
            }
            with patch.object(common.signal, "setitimer"):
                with self.assertRaises(RuntimeError):
                    evidence.finish()
            receipt = json.loads((evidence.root / "receipt.json").read_text())
            self.assertEqual(receipt["status"], "failed-not-qualified")


if __name__ == "__main__":
    unittest.main(verbosity=2)
