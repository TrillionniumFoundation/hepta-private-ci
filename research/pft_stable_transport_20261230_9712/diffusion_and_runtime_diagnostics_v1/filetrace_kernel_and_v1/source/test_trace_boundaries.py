"""Eight new synthetic groups only. No SDK/auth/plan/strace subprocess."""
import importlib.util
import json
from pathlib import Path
import signal
import unittest
from unittest import mock


def local_module(name, filename):
    path = Path(__file__).resolve().parent / filename
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


f = local_module("boundary_trace_filter", "trace_filter.py")
c = local_module("boundary_owned_children", "owned_children.py")
ROOTS = (("sdk_site", "/fixed/site/"), ("stdlib_dynload", "/fixed/lib/lib-dynload/"),
         ("stdlib", "/fixed/lib/"))


def wire(path, errno="ENOENT", prefix=b"1234 "):
    encoded = "".join("\\x%02x" % b for b in path.encode("ascii")).encode()
    return prefix + b'openat(AT_FDCWD, "' + encoded + b'", O_RDONLY) = -1 ' + errno.encode() + b" (omitted)\n"


class Boundaries(unittest.TestCase):
    def test_01_module_forms(self):
        cases = (
            ("/fixed/site/pkg/a.py", ("sdk_site", "pkg.a")),
            ("/fixed/site/pkg/__init__.py", ("sdk_site", "pkg")),
            ("/fixed/site/_cffi_backend.cpython-314-x86_64-linux-gnu.so",
             ("sdk_site", "_cffi_backend")),
            ("/fixed/site/pkg/__pycache__/a.cpython-314.opt-1.pyc",
             ("sdk_site", "pkg.a")),
            ("/fixed/lib/lib-dynload/_ssl.cpython-314-x86_64-linux-gnu.so",
             ("stdlib_dynload", "_ssl")),
        )
        roots = tuple(sorted(ROOTS, key=lambda x: -len(x[1])))
        for path, expected in cases:
            with self.subTest(path=path):
                self.assertEqual(f.module_candidate(path, roots), expected)

    def test_02_paths_are_not_public(self):
        rows = ("/private/secret.py", "/fixed/site/pkg/../token.py",
                "/fixed/site/pkg/file.json", "/fixed/site//secret.py",
                "/fixed/site/pkg/x-y.py", "/fixed/site/" + "a" * 193 + ".py")
        stream = f.TraceFilter(ROOTS)
        for path in rows:
            stream.feed(wire(path))
        stream.finish()
        value = stream.public()
        self.assertEqual(value["candidates"], [])
        self.assertEqual(value["work"]["nonmodule_or_outside_scope"], len(rows))
        encoded = json.dumps(value)
        self.assertNotIn("/private", encoded)
        self.assertNotIn("secret.py", encoded)
        self.assertIsNone(value["actual_missing_module"])

    def test_03_fragmentation_and_finish(self):
        stream = f.TraceFilter(ROOTS)
        data = wire("/fixed/site/pkg/a.py", prefix=b"[pid 42] ") + b"partial"
        for k in range(0, len(data), 3):
            stream.feed(data[k:k + 3])
        stream.finish()
        stream.finish()
        value = stream.public()
        self.assertEqual(value["work"]["final_partial_line_bytes"], 7)
        self.assertEqual(value["candidates"][0]["module"], "pkg.a")
        self.assertEqual(value["candidates"][0]["errno"], "ENOENT")
        self.assertEqual(value["work"]["candidate_attempts"], 1)
        with self.assertRaises(f.Rejected):
            stream.feed(b"")
        skipped = f.TraceFilter(ROOTS)
        skipped.feed(b'42 <... openat resumed>) = -1 ENOENT (omitted)\n')
        skipped.finish()
        self.assertEqual(skipped.public()["candidates"], [])
        self.assertEqual(skipped.public()["work"]["parse_skipped"], 1)

    def test_04_hard_stream_bounds(self):
        stream = f.TraceFilter(ROOTS)
        stream.feed(b"x" * f.LINE_LIMIT)
        with self.assertRaises(f.Rejected):
            stream.feed(b"x")
        total = f.TraceFilter(ROOTS)
        block = (b"x" * 1023 + b"\n") * 64
        for _ in range(f.TRACE_LIMIT // len(block)):
            total.feed(block)
        self.assertEqual(total.work["bytes_observed"], f.TRACE_LIMIT)
        with self.assertRaises(f.Rejected):
            total.feed(b"\n")
        self.assertEqual(total.work["bytes_observed"], f.TRACE_LIMIT + 1)

    def test_05_candidate_budget(self):
        stream = f.TraceFilter(ROOTS)
        for i in range(f.CANDIDATE_LIMIT):
            stream.feed(wire("/fixed/site/module%d.py" % i))
        self.assertEqual(len(stream.rows), f.CANDIDATE_LIMIT)
        with self.assertRaises(f.Rejected):
            stream.feed(wire("/fixed/site/overflow.py"))
        self.assertEqual(stream.work["candidate_attempts"], f.CANDIDATE_LIMIT + 1)
        self.assertEqual(stream.work["candidate_events"], f.CANDIDATE_LIMIT)

    def test_06_strict_normal_projection(self):
        diagnostic = {"schema": "hepta.readiness.failure.v1", "provider": "colab",
                      "stage": "backend_construction", "kind": "dependency_missing"}
        raw = {"ok": False, "error": {"code": "NO_READY_ACCOUNT", "details":
               {"private_ignored_field": "DO_NOT_EMIT_FIXTURE",
                "items": [{"readiness_failure": diagnostic}]}}}
        value = f.plan_projection(json.dumps(raw).encode())
        self.assertEqual(value["readiness_failures"], [diagnostic])
        self.assertEqual(value["error_code"], "NO_READY_ACCOUNT")
        self.assertNotIn("DO_NOT_EMIT_FIXTURE", json.dumps(value))
        bad = dict(diagnostic, missing_module="NOT_A_PUBLIC_FIELD")
        with self.assertRaises(f.Rejected):
            f.plan_projection(json.dumps({"value": bad}).encode())
        with self.assertRaises(f.Rejected):
            f.plan_projection(b'{"ok":false,"ok":true}')
        with self.assertRaises(f.Rejected):
            f.plan_projection(b'{"value":NaN}')

    def test_07_only_owned_stable_pidfd(self):
        owned = c.OwnedChildren()
        with mock.patch.object(owned, "child_identity", return_value=None), \
             mock.patch.object(c.os, "pidfd_open") as opened:
            owned.signal_child(987654, signal.SIGTERM)
            opened.assert_not_called()
        with mock.patch.object(owned, "child_identity", side_effect=[7, 8]), \
             mock.patch.object(c.os, "pidfd_open", return_value=333), \
             mock.patch.object(c.os, "close"), \
             mock.patch.object(c.signal, "pidfd_send_signal") as sent:
            with self.assertRaises(c.CleanupFailure):
                owned.signal_child(987654, signal.SIGTERM)
            sent.assert_not_called()
        with mock.patch.object(owned, "child_identity", return_value=9), \
             mock.patch.object(c.os, "pidfd_open", return_value=333), \
             mock.patch.object(c.os, "close"), \
             mock.patch.object(c.signal, "pidfd_send_signal") as sent:
            owned.signal_child(987654, signal.SIGTERM)
            owned.signal_child(987654, signal.SIGTERM)
            self.assertEqual(sent.call_count, 1)
        self.assertEqual(owned.work["signals_attempted"], 1)
        self.assertEqual(owned.work["signals_sent"], 1)

    def test_08_cleanup_completed_vs_unknown(self):
        owned = c.OwnedChildren()
        owned.enabled = True
        with mock.patch.object(owned, "settled", side_effect=[False, True]), \
             mock.patch.object(owned, "children", return_value=[987654]), \
             mock.patch.object(owned, "signal_child") as sent, \
             mock.patch.object(c.time, "sleep"):
            owned.cleanup()
            sent.assert_called_once_with(987654, signal.SIGTERM)
        self.assertTrue(owned.public()["cleanup_completed"])
        self.assertFalse(owned.public()["terminal_unknown"])
        other = c.OwnedChildren()
        other.enabled = True
        with mock.patch.object(other, "settled",
                               side_effect=c.CleanupFailure("proc_metadata_limit")):
            other.cleanup()
        self.assertFalse(other.public()["cleanup_completed"])
        self.assertTrue(other.public()["terminal_unknown"])
        self.assertEqual(other.public()["errors"], ["proc_metadata_limit"])


if __name__ == "__main__":
    unittest.main()
