"""Control regressions only: no original Reset worker or main is executed."""

import hashlib
import os
from pathlib import Path
import py_compile
import sys
import tempfile
import types
import unittest
from unittest import mock


ROOT = Path(__file__).resolve().parent
postcontrol = types.ModuleType("reviewed_postcontrol_tests_target")
postcontrol.__file__ = str(ROOT / "postcontrol.py")
exec(compile((ROOT / "postcontrol.py").read_bytes(), postcontrol.__file__, "exec"),
     postcontrol.__dict__)

# Read from the preserved SUPERVISOR.json, 6498 bytes, SHA256
# f84ce7037b34acbeec8738d8a2665dfe34140757f4780302a2dfb7485fa5618d.
ACTUAL_ROOT = Path("/home/qian-qi/.local/state/hcsn-moving-boundary-reset-kernel-qualification-20261204-v1")
ACTUAL_COMMAND = [
    "/home/qian-qi/.venvs/rocm10/bin/python", "-B", "-u",
    str(ACTUAL_ROOT / "candidate_v1/reset_worker.py"),
    "--plan", str(ACTUAL_ROOT / "PLAN_v1.json"),
    "--plan-sha256", "235a00b3b3d3d45195c81549edcd4d128124da06eb4fab1cc9ba98cb9371b447",
    "--manifest-sha256", "6dbdd9e61dc509bc900dbc7e8db4b3021e08feaf54bbace13d9a6a8ec1eda624",
    "--output", str(ACTUAL_ROOT / "run_v1/worker"),
    "--deadline-monotonic", "407732.550679039",
    "--cooperative-deadline-monotonic", "407762.550679039",
]


def pin(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


class PostcontrolTests(unittest.TestCase):
    def command(self, command):
        # The recorded interpreter is asserted literally; no worker is launched.
        proxy = types.SimpleNamespace(executable=ACTUAL_COMMAND[0])
        with mock.patch.object(postcontrol, "sys", proxy):
            return postcontrol.validate_historical_command({"command": command}, ACTUAL_ROOT)

    def test_actual_pinned_worker_argv_and_historical_clock(self):
        self.assertEqual(self.command(list(ACTUAL_COMMAND)), 407612.550679039)

    def test_wrong_argv_identity_length_and_flags_refuse(self):
        variants = [ACTUAL_COMMAND[:-1], ACTUAL_COMMAND + ["extra"], tuple(ACTUAL_COMMAND)]
        for index in (0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 14):
            changed = list(ACTUAL_COMMAND)
            changed[index] = "different"
            variants.append(changed)
        for command in variants:
            with self.subTest(command=command), self.assertRaises(ValueError):
                self.command(command)

    def test_nonfinite_or_inconsistent_clock_refuses(self):
        for index, value in ((13, "nan"), (13, "inf"), (13, "-inf"),
                             (15, "nan"), (15, "inf"), (15, "-inf"),
                             (13, "120"), (15, "407762.550679040")):
            changed = list(ACTUAL_COMMAND)
            changed[index] = value
            with self.subTest(index=index, value=value), self.assertRaises(ValueError):
                self.command(changed)

    def source(self, directory, raw=b"ANSWER = 42\nif __name__ == '__main__':\n    raise RuntimeError('MAIN_EXECUTED')\n"):
        path = Path(directory) / "definition.py"
        path.write_bytes(raw)
        path.chmod(0o600)
        return path, raw

    def load(self, path, expected):
        name = "verified_module_" + self._testMethodName
        self.addCleanup(sys.modules.pop, name, None)
        return postcontrol.load_verified_module(name, path, expected)

    def test_verified_definition_load_does_not_execute_main(self):
        with tempfile.TemporaryDirectory() as directory:
            path, raw = self.source(directory)
            module = self.load(path, pin(raw))
            self.assertEqual(module.ANSWER, 42)
            self.assertNotEqual(module.__name__, "__main__")
            self.assertEqual(module.__file__, str(path))

    def test_loader_ignores_a_timestamp_valid_stale_pyc(self):
        with tempfile.TemporaryDirectory() as directory:
            good = b"ANSWER = 42\nif __name__ == '__main__':\n    raise RuntimeError('MAIN_EXECUTED')\n"
            bad = b"raise RuntimeError('STALE_PYC_EXECUTED')\n"
            size = max(len(good), len(bad)) + 8
            good = good.ljust(size, b" ")
            bad = bad.ljust(size, b" ")
            path, _ = self.source(directory, bad)
            before = path.stat()
            py_compile.compile(str(path), doraise=True,
                               invalidation_mode=py_compile.PycInvalidationMode.TIMESTAMP)
            path.write_bytes(good)
            os.utime(path, ns=(before.st_atime_ns, before.st_mtime_ns))
            self.assertEqual(path.stat().st_size, size)
            module = self.load(path, pin(good))
            self.assertEqual(module.ANSWER, 42)

    def test_wrong_source_hash_or_size_refuses_before_execution(self):
        with tempfile.TemporaryDirectory() as directory:
            path, raw = self.source(directory)
            for expected in ({"bytes": len(raw), "sha256": "0" * 64},
                             {"bytes": len(raw) + 1, "sha256": pin(raw)["sha256"]}):
                with self.subTest(expected=expected), self.assertRaises(ValueError):
                    self.load(path, expected)

    def test_symlink_hardlink_and_public_mode_refuse(self):
        with tempfile.TemporaryDirectory() as directory:
            path, raw = self.source(directory)
            alias = Path(directory) / "alias.py"
            alias.symlink_to(path)
            with self.assertRaises(ValueError):
                self.load(alias, pin(raw))
            alias.unlink()
            os.link(path, alias)
            with self.assertRaises(ValueError):
                self.load(path, pin(raw))
            alias.unlink()
            path.chmod(0o644)
            with self.assertRaises(ValueError):
                self.load(path, pin(raw))

    def test_actual_descriptor_replacement_with_identical_bytes_refuses(self):
        with tempfile.TemporaryDirectory() as directory:
            path, raw = self.source(directory)
            replacement = Path(directory) / "replacement.py"
            replacement.write_bytes(raw)
            replacement.chmod(0o600)
            original_open = os.open
            swapped = []
            def replace_then_open(selected, flags, *args, **kwargs):
                if Path(selected) == path and not swapped:
                    os.replace(replacement, path)
                    swapped.append(True)
                return original_open(selected, flags, *args, **kwargs)
            with mock.patch.object(postcontrol.os, "open", side_effect=replace_then_open):
                with self.assertRaisesRegex(ValueError, "actual source descriptor identity changed"):
                    self.load(path, pin(raw))
            self.assertEqual(swapped, [True])


if __name__ == "__main__":
    unittest.main(verbosity=2)
