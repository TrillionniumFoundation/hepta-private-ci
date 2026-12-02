"""Offline actual resource and identity controls; no provider or model calls."""
from dataclasses import asdict
import contextlib
import hashlib
import importlib.util
from importlib.machinery import SourceFileLoader
import io
import json
from pathlib import Path
import sys
import tempfile
import unittest

import hepta_colab as adapter
import remote_runner as runner
import resource_profiles as resources
import account_launcher
import manage_colab
import test_resource_profiles as original_controls

ROOT = Path(__file__).resolve().parent


def load_original(name):
    loader = SourceFileLoader("original_" + name, str(ROOT / (name + ".py.original")))
    spec = importlib.util.spec_from_loader(loader.name, loader)
    module = importlib.util.module_from_spec(spec)
    sys.modules[loader.name] = module
    loader.exec_module(module)
    return module


old_adapter = load_original("hepta_colab")
old_resources = load_original("resource_profiles")


def profile(name):
    return adapter.Profile(name="fixture", session_name="session", state_file="/tmp/no-cloud-state.json",
                           endpoint="endpoint", kernel_id="kernel", session_id="client",
                           expected_account_email="owner@example.invalid", **resources.contract(name)["limits"])


class IdentityControls(unittest.TestCase):
    def test_legacy_contracts_exact_and_old_profiles_exact(self):
        for name in old_resources.NAMES:
            self.assertEqual(resources.contract(name), old_resources.contract(name))
            p = profile(name)
            q = old_adapter.Profile(**p.binding_dict())
            self.assertEqual(adapter.canonical(p.binding_dict()), old_adapter.canonical(asdict(q)))
            self.assertEqual(p.fingerprint, q.fingerprint)
            self.assertNotIn("max_working_file_bytes", p.binding_dict())
            self.assertNotIn("max_total_artifact_bytes", p.binding_dict())

    def test_new_closed_profile_is_distinct(self):
        p = profile(resources.WORKING_2G)
        self.assertEqual(p.max_working_file_bytes, 2 << 30)
        self.assertEqual(p.max_total_artifact_bytes, 128 << 20)
        self.assertNotEqual(p.fingerprint, profile(resources.RESEARCH).fingerprint)
        self.assertEqual(resources.contract(resources.WORKING_2G)["schema"], "hepta-colab-resource-v2")

    def test_arbitrary_file_limits_and_wrong_limits_refused(self):
        base = profile(resources.RESEARCH).binding_dict()
        for value in (True, 0, -1, 128 << 20, (2 << 30) + 1, float(2 << 30), "2147483648"):
            with self.subTest(value=value), self.assertRaises(adapter.IntegrityError):
                adapter.Profile(**base, max_working_file_bytes=value,
                                max_total_artifact_bytes=128 << 20)
        for value in (None, True, 0, -1, 32 << 20, (128 << 20) + 1, float(128 << 20), "134217728"):
            with self.subTest(total=value), self.assertRaises(adapter.IntegrityError):
                adapter.Profile(**base, max_working_file_bytes=2 << 30,
                                max_total_artifact_bytes=value)
        with self.assertRaises(adapter.IntegrityError):
            adapter.Profile(**base, max_total_artifact_bytes=128 << 20)
        for name, value in (("max_wall_seconds", 600), ("max_artifact_bytes", 32 << 20), ("max_output_bytes", 1 << 20)):
            with self.subTest(field=name), self.assertRaises(adapter.IntegrityError):
                adapter.Profile(**(base | {name: value}), max_working_file_bytes=2 << 30,
                                max_total_artifact_bytes=128 << 20)

    def test_old_contract_cannot_adopt_new_file_cap(self):
        record = {"intent": {"resource_profile": resources.RESEARCH},
                  "resource_contract": resources.contract(resources.RESEARCH),
                  "bound_resource_contract_sha256": resources.contract(resources.RESEARCH)["sha256"]}
        with self.assertRaises(resources.ResourceProfileError):
            resources.verify_profile(record, profile(resources.WORKING_2G))

    def test_new_contract_requires_exact_profile_and_bound_digest(self):
        contract = resources.contract(resources.WORKING_2G)
        record = {"intent": {"resource_profile": resources.WORKING_2G}, "resource_contract": contract,
                  "bound_resource_contract_sha256": contract["sha256"]}
        self.assertEqual(resources.verify_profile(record, profile(resources.WORKING_2G)), contract)
        with self.assertRaises(resources.ResourceProfileError):
            resources.verify_profile(record | {"bound_resource_contract_sha256": "0" * 64}, profile(resources.WORKING_2G))
        with self.assertRaises(resources.ResourceProfileError):
            resources.verify_profile(record, profile(resources.RESEARCH))

    def test_ledger_same_key_resource_change_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            ledger = adapter.Ledger(tmp)
            before = ledger.submit(profile(resources.RESEARCH), "same-key", "print('metadata')")
            with self.assertRaises(adapter.Conflict):
                ledger.submit(profile(resources.WORKING_2G), "same-key", "print('metadata')")
            self.assertEqual(ledger.get(before["job_id"])["submit_attempts"], 0)


class ActualRunnerControls(unittest.TestCase):
    def payload(self, root, code, *, working=True, artifacts=("result.json",)):
        data = {"job_id": "offline-working-file", "payload_sha256": "a" * 64,
                "endpoint": "fixture", "kernel_id": "kernel", "session_id": "client", "remote_dir": str(root),
                "code": code, "code_sha256": hashlib.sha256(code.encode()).hexdigest(), "artifacts": list(artifacts),
                "wall_seconds": 10, "max_artifact_bytes": 128 << 20, "max_output_bytes": 8 << 20}
        if working:
            data["max_working_file_bytes"] = 2 << 30
            data["max_total_artifact_bytes"] = 128 << 20
        return data

    def execute(self, root, code, **kwargs):
        with contextlib.redirect_stdout(io.StringIO()):
            runner._hepta_main(self.payload(root, code, **kwargs))
        return json.loads((root / "status.json").read_text()), json.loads((root / "artifacts.json").read_text())

    def test_invalid_new_contract_refused_before_any_remote_claim(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "never-created"
            good = self.payload(root, "pass")
            for field, value in (("max_working_file_bytes", True), ("max_working_file_bytes", (2 << 30) + 1),
                                 ("max_working_file_bytes", 128 << 20), ("max_artifact_bytes", 32 << 20),
                                 ("max_total_artifact_bytes", None), ("max_total_artifact_bytes", True),
                                 ("max_total_artifact_bytes", (128 << 20) + 1),
                                 ("max_output_bytes", 1 << 20), ("wall_seconds", 3601)):
                with self.subTest(field=field, value=value), self.assertRaises(ValueError):
                    runner._hepta_main(good | {field: value})
                self.assertFalse(root.exists())
            for missing in ("max_working_file_bytes", "max_total_artifact_bytes"):
                incomplete = {k: v for k, v in good.items() if k != missing}
                with self.subTest(missing=missing), self.assertRaises(ValueError):
                    runner._hepta_main(incomplete)
                self.assertFalse(root.exists())

    def test_new_mode_actual_sparse_file_above_old_cap_with_small_artifact(self):
        code = "import json,resource\nwith open('input-like.bin','xb') as f:\n f.seek(128<<20);f.write(b'x')\nwith open('result.json','x') as f:json.dump({'limits':list(resource.getrlimit(resource.RLIMIT_FSIZE))},f)\n"
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "positive"
            status, manifest = self.execute(root, code)
            self.assertEqual(status["state"], "succeeded")
            self.assertTrue(status["cloud_execution_stopped"])
            self.assertEqual(json.loads((root / "work/result.json").read_text())["limits"], [2 << 30, 2 << 30])
            self.assertEqual((root / "work/input-like.bin").stat().st_size, (128 << 20) + 1)
            self.assertNotIn("input-like.bin", manifest["entries"])

    def test_old_mode_retains_actual_128m_hard_cap(self):
        code = "with open('too-large.bin','xb') as f:\n f.seek(128<<20);f.write(b'x')\n"
        with tempfile.TemporaryDirectory() as tmp:
            status, _ = self.execute(Path(tmp) / "legacy", code, working=False, artifacts=())
            self.assertEqual(status["state"], "failed")
            self.assertTrue(status["cloud_execution_stopped"])

    def test_new_mode_preserves_artifact_size_rejection(self):
        code = "with open('oversized.bin','xb') as f:\n f.seek(128<<20);f.write(b'x')\n"
        with tempfile.TemporaryDirectory() as tmp:
            status, manifest = self.execute(Path(tmp) / "artifact", code, artifacts=("oversized.bin",))
            self.assertEqual(status["state"], "failed")
            self.assertEqual(status["reason"], "artifact_contract_failed")
            self.assertTrue(status["cloud_execution_stopped"])
            self.assertNotIn("oversized.bin", manifest["entries"])

    def test_new_mode_retains_actual_2g_hard_cap(self):
        code = "with open('over-working-limit.bin','xb') as f:\n f.seek(2<<30);f.write(b'x')\n"
        with tempfile.TemporaryDirectory() as tmp:
            status, _ = self.execute(Path(tmp) / "cap", code, artifacts=())
            self.assertEqual(status["state"], "failed")
            self.assertTrue(status["cloud_execution_stopped"])

    def test_new_mode_rejects_declared_aggregate_above_128m(self):
        code = "for name in ('a.bin','b.bin'):\n with open(name,'xb') as f:\n  f.seek((65<<20)-1);f.write(b'x')\n"
        with tempfile.TemporaryDirectory() as tmp:
            status, manifest = self.execute(Path(tmp) / "aggregate", code, artifacts=("a.bin", "b.bin"))
            self.assertEqual(status["state"], "failed")
            self.assertEqual(status["reason"], "artifact_contract_failed")
            self.assertTrue(status["cloud_execution_stopped"])
            self.assertEqual(manifest["entries"]["a.bin"]["size"], 65 << 20)
            self.assertNotIn("b.bin", manifest["entries"])

    def test_new_mode_rejects_oversized_stdout_and_stderr_after_short_exit(self):
        for fd, name in ((1, "stdout"), (2, "stderr")):
            code = "import os\nremaining=(8<<20)+1\nwhile remaining:\n remaining-=os.write(" + str(fd) + ", b'x'*min(65536,remaining))\n"
            with self.subTest(stream=name), tempfile.TemporaryDirectory() as tmp:
                status, manifest = self.execute(Path(tmp) / name, code, artifacts=())
                self.assertEqual(status["state"], "failed")
                self.assertEqual(status["reason"], "output_size_limit")
                self.assertTrue(status["cloud_execution_stopped"])
                self.assertGreater(manifest["entries"][name]["size"], 8 << 20)


class NewAdmissionControls(unittest.TestCase):
    def test_actual_provisioning_records_new_contract_before_single_effect(self):
        f = original_controls.ResourceContractTests(methodName="runTest")
        f.setUp()
        try:
            receipt = f.manager.create("resource-case", "cpu", resource_profile=resources.WORKING_2G)
            self.assertEqual(f.backend.contract_before_assign, resources.contract(resources.WORKING_2G))
            self.assertEqual(receipt["resource_contract"], resources.contract(resources.WORKING_2G))
            f.manager.create("resource-case", "cpu", resource_profile=resources.WORKING_2G)
            with self.assertRaises(manage_colab.BootstrapError):
                f.manager.create("resource-case", "cpu", resource_profile=resources.RESEARCH)
            self.assertEqual(f.backend.calls, 1)
        finally:
            f.tearDown()

    def test_actual_bind_and_scoped_admission_cannot_remove_new_limit(self):
        f = original_controls.BoundResourceTests(methodName="runTest")
        f.setUp()
        try:
            state = f.b.c.f
            record = state.journal.load(state.key)
            record.update(intent={"kind": "gpu", "accelerator": "T4", "shape": "standard",
                                  "resource_profile": resources.WORKING_2G},
                          resource_contract=resources.contract(resources.WORKING_2G))
            state.journal.save(record)
            receipt = f.b.bind()
            bound = adapter.Profile.load(f.b.profile_path)
            self.assertEqual(bound.max_working_file_bytes, 2 << 30)
            self.assertEqual(bound.max_total_artifact_bytes, 128 << 20)
            self.assertEqual(receipt["bound_resource_contract_sha256"], resources.contract(resources.WORKING_2G)["sha256"])
            self.assertEqual(account_launcher.scoped_profile(state.entry, "account-a", state.key, "run", ["submit"])[0], f.b.profile_path)
            downgraded = adapter.Profile(**(bound.binding_dict() | {"max_working_file_bytes": None,
                                                                  "max_total_artifact_bytes": None}))
            manage_colab.private_write(Path(f.b.profile_path), downgraded.binding_dict())
            record = state.journal.load(state.key)
            record["profile_hash"] = downgraded.fingerprint
            state.journal.save(record)
            with self.assertRaises(resources.ResourceProfileError):
                account_launcher.scoped_profile(state.entry, "account-a", state.key, "run", ["submit"])
        finally:
            f.tearDown()


if __name__ == "__main__":
    unittest.main()
