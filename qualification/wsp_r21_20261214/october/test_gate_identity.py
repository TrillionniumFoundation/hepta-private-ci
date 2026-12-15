"""Independent identity regressions; only pinned code or manufactured data are read.

Set WSP_TERNARY_ROOT to the qualified runtime examples/wsp20/ternary directory.
The integration fixtures are shared with scan_audit/collector_postfix_probe.py.
WSP_GATE_FIXTURE_ROOT may name that helper's completed manufactured fixture; a
private copy is used, with fresh collector/gate identity for this synthetic test.
No live quote, account, checkpoint, or held-out market file is used.
"""

from contextlib import contextmanager
import copy
import importlib.util
import json
import os
from pathlib import Path
import shutil
import sys
import tempfile
import types
import unittest
from unittest.mock import patch

import numpy as np

import collect
import stage_gate

HERE = Path(__file__).resolve().parent


def qualified_runtime():
    setting = os.environ.get("WSP_TERNARY_ROOT")
    if not setting:
        raise unittest.SkipTest("set WSP_TERNARY_ROOT for native identity qualification")
    root = Path(setting).resolve(strict=True)
    stage_gate.verify_runtime_files(root)
    return root


@contextmanager
def cached_parent_module(name, runtime):
    """Same path, different in-memory object: a pathname is not a loaded-code pin."""
    module = types.ModuleType(name)
    module.__file__ = str(runtime / (name + ".py"))
    module.parent_only_sentinel = os.getpid()
    def forbidden(*args, **kwargs):
        raise AssertionError("parent's cached module must never execute in a verifier")
    module.library = forbidden
    module.search = forbidden
    module.float_metrics = forbidden
    with patch.dict(sys.modules):
        sys.modules.pop("native", None)
        sys.modules.pop("oracle", None)
        sys.modules[name] = module
        yield module


class NativeLoaderIdentityTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.runtime = qualified_runtime()

    def test_same_path_cached_module_is_rejected_before_import(self):
        for name in ("native", "oracle"):
            with self.subTest(module=name), cached_parent_module(name, self.runtime):
                with patch("stage_gate.importlib.util.spec_from_file_location") as importer:
                    with self.assertRaisesRegex(ValueError, "fresh process, not cached modules"):
                        stage_gate.load_runtime(self.runtime)
                    importer.assert_not_called()

    def test_changed_source_or_shared_object_stops_before_worker(self):
        lock = json.loads((HERE / "runtime_lock.json").read_text())
        self.assertEqual(len(lock["files"]), 14)
        with tempfile.TemporaryDirectory(prefix="wsp-gate-identity-") as directory:
            root = Path(directory)
            for name in lock["files"]:
                destination = root / name
                destination.parent.mkdir(parents=True, exist_ok=True)
                destination.write_bytes((self.runtime / name).read_bytes())
            self.assertEqual(stage_gate.verify_runtime_files(root), root.resolve())
            for name in ("native.py", "target/ternary.so", "target/build.json"):
                with self.subTest(file=name):
                    path = root / name
                    original = path.read_bytes()
                    changed = bytearray(original)
                    changed[-1] ^= 1
                    path.write_bytes(changed)
                    try:
                        with patch("stage_gate.subprocess.run") as process:
                            with self.assertRaisesRegex(ValueError, "source or build differs"):
                                stage_gate.verify_native(root, "fit", root / "unused-fit.json",
                                                         root / "unused-data", root / "unused-comparison")
                            process.assert_not_called()
                    finally:
                        path.write_bytes(original)
            self.assertEqual(stage_gate.verify_runtime_files(root), root.resolve())


def fixture_module():
    path = HERE.parent / "scan_audit" / "collector_postfix_probe.py"
    if not path.is_file():
        raise unittest.SkipTest("shared synthetic BI5 fixture is unavailable")
    spec = importlib.util.spec_from_file_location("identity_synthetic_bi5_fixture", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def hydrate_fixture(module, root, runtime):
    """Reuse manufactured bytes, never rewriting another worker's fixture."""
    fixture = module.SyntheticOctoberFixture(root, runtime)
    records = [json.loads((root / ("stage" + str(stage) + ".json")).read_bytes())
               for stage in (0, 1)]
    for record in records:
        for day in record["days"]:
            for hour in day["hours"]:
                number = int(Path(hour["path"]).name[:2])
                manufactured = module.hour_body(day["day"], number)
                if (hour["sha256"] != stage_gate.sha(manufactured)
                        or hour["bytes"] != len(manufactured)):
                    raise ValueError("identity tests require manufactured BI5 receipts")
    fixture.fit = json.loads((root / "ci_fit.json").read_bytes())
    fixture.legacy = {"stage": 0, "decoder": collect.DECODER_SHA, "days": []}
    for row in records[0]["days"]:
        day = row["day"]
        with np.load(root / f"{day:02}.npz", allow_pickle=False) as archive:
            panels = {clock: {name: archive[clock + "_" + name]
                              for name in stage_gate.input_guard.FIELDS}
                      for clock in stage_gate.input_guard.CLOCKS}
        clocks = {}
        for clock, panel in panels.items():
            clocks[clock] = stage_gate.input_guard.validate_panel(panel, day, clock)
            clocks[clock]["invalid"] = row["audit"]["panels"][clock]["invalid"]
        fixture.legacy["days"].append({key: row[key] for key in ("day", "npz_sha256", "hours")}
                                      | {"clocks": clocks})
    # Only manufactured fixtures are rebased. The current test is a new artificial
    # history; this is never a migration path for an exposed real study. It avoids
    # re-encoding and refitting identical toy inputs after collector-only fixes.
    attempt_path = root / "stage1.attempt.json"
    attempt = json.loads(attempt_path.read_bytes())
    attempt["collector_sha256"] = stage_gate.sha((HERE / "collect.py").read_bytes())
    attempt["gate_sha256"] = stage_gate.sha((HERE / "stage_gate.py").read_bytes())
    attempt_body = stage_gate.canonical(attempt)
    attempt_path.write_bytes(attempt_body)
    receipt = records[1]
    receipt["attempt_sha256"] = stage_gate.sha(attempt_body)
    (root / "stage1.json").write_bytes(stage_gate.canonical(receipt))
    fixture.write_freeze(2)
    return fixture


class FirstExposureAndProcessTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.runtime = qualified_runtime()
        cls.temporary = tempfile.TemporaryDirectory(prefix="wsp-identity-bi5-")
        cls.addClassCleanup(cls.temporary.cleanup)
        root = Path(cls.temporary.name) / "data"
        module = fixture_module()
        shared = os.environ.get("WSP_GATE_FIXTURE_ROOT")
        if shared:
            shutil.copytree(Path(shared).resolve(strict=True), root)
            cls.fixture = hydrate_fixture(module, root, cls.runtime)
        else:
            cls.fixture = module.SyntheticOctoberFixture(root, cls.runtime).build_fit().build_choice()
        cls.baseline = cls.fixture.verify(2)
        if len(cls.baseline["prior_data_sha256"]) != 12:
            raise AssertionError("manufactured baseline did not verify all twelve earlier dates")
        if any((root / f"{day:02}.npz").exists() for day in stage_gate.STAGES[2]):
            raise AssertionError("identity fixture must not create final dates")

    def test_consistent_but_other_fit_or_code_attempt_never_opens_final_stage(self):
        fixture = self.fixture
        root = fixture.root
        attempt_path = root / "stage1.attempt.json"
        receipt_path = root / "stage1.json"
        freeze_path = fixture.freeze(2)
        originals = {path: path.read_bytes() for path in (attempt_path, receipt_path, freeze_path)}
        attempt = json.loads(originals[attempt_path])
        receipt = json.loads(originals[receipt_path])
        expected_binding = {
            "native_receipt_sha256": stage_gate.sha(fixture.runtime_fit.read_bytes()),
            "runtime_lock_sha256": stage_gate.RUNTIME_LOCK_SHA256,
            "published_fit_sha256": stage_gate.sha((root / "ci_fit.json").read_bytes()),
            "prior_data_sha256": {
                f"{day:02}.npz": stage_gate.sha((root / f"{day:02}.npz").read_bytes())
                for day in stage_gate.input_guard.FIT_DAYS},
            "decoder_sha256": stage_gate.sha(collect.DECODER.read_bytes()),
            "collector_sha256": stage_gate.sha((HERE / "collect.py").read_bytes()),
            "gate_sha256": stage_gate.sha((HERE / "stage_gate.py").read_bytes()),
        }
        for field, expected in expected_binding.items():
            self.assertEqual(attempt[field], expected)
        changes = {
            "native_receipt_sha256": "1" * 64,
            "runtime_lock_sha256": "2" * 64,
            "published_fit_sha256": "3" * 64,
            "prior_data_sha256": {**attempt["prior_data_sha256"], "05.npz": "4" * 64},
            "decoder_sha256": "5" * 64,
            "collector_sha256": "6" * 64,
            "gate_sha256": "7" * 64,
        }
        try:
            for field, replacement in changes.items():
                with self.subTest(identity=field):
                    self.assertNotEqual(attempt[field], replacement)
                    altered_attempt = copy.deepcopy(attempt)
                    altered_attempt[field] = replacement
                    attempt_body = stage_gate.canonical(altered_attempt)
                    attempt_path.write_bytes(attempt_body)
                    altered_receipt = copy.deepcopy(receipt)
                    altered_receipt["attempt_sha256"] = stage_gate.sha(attempt_body)
                    receipt_path.write_bytes(stage_gate.canonical(altered_receipt))
                    fixture.write_freeze(2)
                    self.assertEqual(altered_receipt["attempt_sha256"],
                                     stage_gate.sha(attempt_path.read_bytes()))
                    bound = json.loads(freeze_path.read_bytes())["artifacts"]["stage1_receipt"]
                    self.assertEqual(bound["sha256"], stage_gate.sha(receipt_path.read_bytes()))
                    with fixture.installed(), patch("collect.fetch_one") as fetch, \
                            patch("stage_gate.verify_native") as native:
                        with self.assertRaisesRegex(ValueError, "another fit or code identity"):
                            collect.run(root, 2, freeze_path)
                        fetch.assert_not_called()
                        native.assert_not_called()
                    self.assertFalse((root / "stage2.attempt.json").exists())
                    self.assertFalse((root / "stage2.json").exists())
                    self.assertFalse(any((root / f"{day:02}.npz").exists()
                                         for day in stage_gate.STAGES[2]))
        finally:
            for path, body in originals.items():
                path.write_bytes(body)

    def test_native_worker_recomputes_fit_with_poisoned_parent_module_cache(self):
        fixture = self.fixture
        real_run = stage_gate.subprocess.run
        commands = []
        def execute_real_worker(args, **kwargs):
            commands.append(list(args))
            return real_run(args, **kwargs)
        with cached_parent_module("native", self.runtime) as poison:
            with patch("stage_gate.subprocess.run", side_effect=execute_real_worker):
                proof = stage_gate.verify_native(self.runtime, "fit", fixture.runtime_fit,
                                                 fixture.root, fixture.comparison)
            self.assertIs(sys.modules["native"], poison)
        self.assertTrue(proof["verified"])
        self.assertEqual(proof["phase"], "fit")
        self.assertEqual(proof["receipt_sha256"], stage_gate.sha(fixture.runtime_fit.read_bytes()))
        self.assertEqual(proof["data_sha256"], {
            f"{day:02}.npz": stage_gate.sha((fixture.root / f"{day:02}.npz").read_bytes())
            for day in stage_gate.input_guard.FIT_DAYS})
        self.assertEqual(len(commands), 1)
        self.assertEqual(commands[0][:4], [sys.executable, "-B",
                         str(Path(stage_gate.__file__).resolve()), "--native-worker"])


if __name__ == "__main__":
    unittest.main()
