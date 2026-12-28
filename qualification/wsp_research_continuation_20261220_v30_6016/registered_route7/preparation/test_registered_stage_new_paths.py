"""SOURCE-ONLY registered-route cases. All accounts, jobs and SDKs are fixtures.

No old 15/7/6/11 test module is imported. Historical/current runner source is
read and hashed; neither runner is imported or executed by the resolver.
"""
from dataclasses import asdict
import functools
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import shutil
import sqlite3
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest import mock
import hepta_colab as current_adapter
import manage_colab as manager
import stage_control
import stage_observation

PREPARATION = Path(__file__).resolve().parent
CASE_ROOT = None
COUNTER = 0
SOURCE_SENTINEL = "raise RuntimeError('SYNTHETIC_ROUTE_SOURCE_MUST_NOT_EXECUTE')\n"


def load_alias(name, path):
    specification = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(specification)
    sys.modules[name] = module
    specification.loader.exec_module(module)
    return module


def private_bytes(path, data):
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    with path.open("xb") as stream:
        stream.write(data)
    path.chmod(0o600)


def private_json(path, value):
    private_bytes(path, current_adapter.canonical(value))


class RouteFixture:
    def __init__(self, root):
        global COUNTER
        COUNTER += 1
        self.prefix = "route_fixture_" + str(COUNTER)
        self.root = Path(root)
        self.root.mkdir(mode=0o700)
        self.home = self.root / "synthetic-home"
        self.control = self.root / "current-control"
        self.old_release = self.root / "retained-old"
        self.new_release = self.root / "current-job"
        self.account = self.home / "account-state"
        self.bootstrap = self.account / "bootstrap"
        self.email = "registered-route@example.invalid"
        self.provider_calls, self.reads = [], []
        self.remote = {}
        self.job = {}
        for folder in (self.home, self.control, self.old_release, self.new_release,
                       self.account, self.bootstrap):
            folder.mkdir(mode=0o700, parents=True, exist_ok=True)
        for path in sorted((PREPARATION / "source").glob("*.py")):
            private_bytes(self.control / path.name, path.read_bytes())
        names = {"account_launcher.py", "authorize_colab.py", "colab_private_protocol.py",
                 "hepta_colab.py", "launch_authorization.py", "manage_colab.py",
                 "remote_runner.py", "resource_profiles.py"}
        for name in sorted(names):
            private_bytes(self.old_release / name, (PREPARATION / "base" / name).read_bytes())
            private_bytes(self.new_release / name, (PREPARATION / "source" / name).read_bytes())
        private_bytes(self.new_release / "stage_phase_receipts.py",
                      (PREPARATION / "source/stage_phase_receipts.py").read_bytes())
        self.python = self.root / "synthetic-python-never-executed"
        private_bytes(self.python, b"SYNTHETIC INTERPRETER IDENTITY; NEVER EXECUTED\n")
        self.python.chmod(0o700)
        self.router = load_alias(self.prefix + "_router", self.control / "release_dispatcher.py")
        with mock.patch.dict(sys.modules, {"release_dispatcher": self.router}):
            self.resolver = load_alias(self.prefix + "_resolver", self.control / "stage_registered_runner.py")
        self.old_adapter = load_alias(self.prefix + "_old_adapter", PREPARATION / "base/hepta_colab.py")
        self.create_job("old", self.old_adapter)
        self.create_job("new", current_adapter)

        account_config = {"schema": 1, "accounts": {"fixture": {
            "state_dir": str(self.account), "profile": self.job["old"]["profile_path"],
            "email": self.email, "keyring_service": "synthetic-keyring-never-used",
            "chrome_profile": "synthetic-browser-never-used"}}}
        self.account_config_path = self.home / ".config/hepta-colab/accounts.json"
        self.registry_path = self.home / ".config/hepta-colab/release-map.json"
        private_json(self.account_config_path, account_config)
        old = self.release_record(self.old_release)
        new = self.release_record(self.new_release)
        control = self.release_record(self.control)
        control.update(schema="hepta-colab-control-release-v1", label="fixture-control",
                       base_job_release="fixture-new",
                       base_job_release_sha256=self.router._identity_digest("hepta.colab.job-release.v1", new))
        control["sha256"] = self.router._identity_digest("hepta.colab.control-closure.v1", control)
        self.registry = {"schema": 2, "job_registry": {"schema": 1, "current": "fixture-new",
            "releases": {"fixture-old": old, "fixture-new": new}}, "control": control}
        private_json(self.registry_path, self.registry)

        fixture = self
        class ReadonlyProvider:
            def __init__(self, profile):
                fixture.provider_calls.append(profile.fingerprint)
            def read_bytes(self, path):
                fixture.reads.append(path)
                if path not in fixture.remote:
                    raise FileNotFoundError("synthetic_absence")
                return fixture.remote[path]
            def close(self):
                return None
            def execute(self, *args):
                raise AssertionError("no runner or scientific execution in route tests")
        # Explicit fixture module view: actual reviewed function implementations,
        # and the complete registered copies of their source paths. No live SDK.
        self.adapter = SimpleNamespace(
            __file__=str(self.control / "hepta_colab.py"),
            Profile=current_adapter.Profile, Ledger=current_adapter.Ledger,
            RUNNER=self.control / "remote_runner.py", sha256=current_adapter.sha256,
            identity=current_adapter.identity, canonical=current_adapter.canonical,
            read_only_ledger=current_adapter.read_only_ledger,
            AdapterError=current_adapter.AdapterError, OfficialSDKProvider=ReadonlyProvider,
            private=SimpleNamespace(__file__=str(self.control / "colab_private_protocol.py"),
                                    contract=current_adapter.private.contract))

    def release_record(self, directory):
        files = {path.name: hashlib.sha256(path.read_bytes()).hexdigest()
                 for path in sorted(directory.glob("*.py"))}
        return {"directory": str(directory), "python": str(self.python),
                "python_sha256": hashlib.sha256(self.python.read_bytes()).hexdigest(),
                "runner_sha256": files["remote_runner.py"], "files": files}

    def create_job(self, label, adapter):
        key = "synthetic-route-" + label
        key_hash = hashlib.sha256(key.encode()).hexdigest()
        profile_path = self.account / "profiles" / (key_hash + ".json")
        profile = adapter.Profile(name="synthetic-" + label, session_name="synthetic-session-" + label,
            state_file=str(self.bootstrap / "credentials/sessions.json"), endpoint="synthetic-endpoint-" + label,
            kernel_id="synthetic-kernel-" + label, session_id="synthetic-id-" + label,
            expected_account_email=self.email)
        private_json(profile_path, asdict(profile))
        provisioning = {"schema": 1, "key": key, "account_email": self.email,
            "phase": "bound", "profile_path": str(profile_path), "profile_hash": profile.fingerprint,
            "endpoint": profile.endpoint, "kernel_id": profile.kernel_id,
            "client_session_id": profile.session_id, "session_name": profile.session_name,
            "intent": {}, "resource_contract": manager.resources.contract()}
        private_json(self.bootstrap / "provisioning" / (key_hash + ".json"), provisioning)
        input_path = self.root / (label + "-fixture.bin")
        data = b"synthetic registered-route private bytes\n"
        private_bytes(input_path, data)
        manifest = {"schema": "hepta-private-input-manifest-v1", "owning_task": key,
            "is_private": True, "license_name": "fixture-only", "total_bytes": len(data),
            "files": [{"name": "fixture.bin", "path": str(input_path), "bytes": len(data),
                       "sha256": adapter.sha256(data)}]}
        manifest_path = self.root / (label + "-manifest.json")
        raw = adapter.canonical(manifest)
        private_bytes(manifest_path, raw)
        binding = {"task_id": key, "intent_sha256": ("a" if label == "old" else "b") * 64,
                   "account_identity_sha256": adapter.sha256(("colab:" + self.email).encode())}
        declaration, _ = adapter.private.snapshot(manifest_path, adapter.sha256(raw), binding)
        context_path = self.root / (label + "-context.json")
        private_json(context_path, declaration)
        ledger = adapter.Ledger(self.account / "jobs")
        engine = adapter.Engine(profile, ledger, provider_factory=lambda _p: (_ for _ in ()).throw(
            AssertionError("source/job setup may not construct a provider")))
        record = engine.submit(key, SOURCE_SENTINEL,
            [adapter.private.ATTESTATION, adapter.private.RESOURCE_ATTESTATION], 60,
            private_manifest=manifest_path, private_context=context_path)
        assert ledger.claim(record["job_id"])
        ledger.problem(record["job_id"], "SyntheticOriginalUnknown")
        decoded = ledger.get(record["job_id"])
        payload = adapter.identity(decoded) | {"private_inputs": decoded["private_input"]["contract"],
            "remote_dir": decoded["remote_dir"], "code_sha256": decoded["code_sha256"],
            "wall_seconds": 60, "artifacts": decoded["artifacts"]}
        _, stage, claim = adapter.private.contract(payload)
        self.remote[str(stage / "claim.json")] = adapter.private.canonical(claim)
        self.remote[str(stage / "inputs.zip")] = Path(decoded["private_input"]["archive_path"]).read_bytes()
        self.job[label] = {"job_id": record["job_id"], "key": key, "profile": profile,
                           "profile_path": str(profile_path), "decoded": decoded}

    def resolve(self, label):
        return self.resolver.resolve_for_stage(self.adapter, self.account / "jobs", self.email,
            self.job[label]["job_id"], home=self.home)

    def inspect(self, label):
        item = self.job[label]
        return stage_control.inspect_account_stage(str(self.bootstrap), self.email,
            item["key"], item["job_id"], manager=manager, adapter=self.adapter,
            registered_resolver=functools.partial(self.resolver.resolve_for_stage, home=self.home))

    def state_snapshot(self):
        files = {path.relative_to(self.home).as_posix(): hashlib.sha256(path.read_bytes()).hexdigest()
                 for path in sorted(self.home.rglob("*")) if path.is_file()
                 and not path.name.endswith((".sqlite3-wal", ".sqlite3-shm", ".sqlite3-journal"))}
        database = sqlite3.connect((self.account / "jobs/jobs.sqlite3").as_uri() + "?mode=ro", uri=True)
        try:
            database.row_factory = sqlite3.Row
            rows = {table: [dict(row) for row in database.execute("SELECT * FROM " + table + " ORDER BY 1")]
                    for table in ("jobs", "events")}
        finally:
            database.close()
        return {"files_excluding_sqlite_auxiliary_cache": files, "complete_job_and_event_rows": rows}

    def rewrite_registry(self):
        self.registry_path.write_bytes(current_adapter.canonical(self.registry))


class RegisteredStageNewPaths(unittest.TestCase):
    def setUp(self):
        assert CASE_ROOT is not None
        self.temporary = tempfile.TemporaryDirectory(prefix=self._testMethodName + "-", dir=CASE_ROOT)
        self.addCleanup(self.temporary.cleanup)
        self.fx = RouteFixture(Path(self.temporary.name) / "fixture")

    def test_01_original_registered_runner_passes_unchanged_observer_guard(self):
        before = self.fx.state_snapshot()
        old = self.fx.job["old"]
        self.assertNotIn("phase_capture", old["decoded"]["private_input"])
        # The old strict observer with the current runner must still refuse.
        with self.assertRaises(ValueError) as rejected:
            stage_observation.inspect_original_job(old["profile"], self.fx.account / "jobs",
                old["job_id"], adapter=self.fx.adapter)
        self.assertEqual(str(rejected.exception), "runner_changed_after_submission")
        self.assertFalse(self.fx.provider_calls)
        answer = self.fx.inspect("old")
        binding = answer["original_registered_release_binding"]
        self.assertEqual(binding["selected_original_release"], "fixture-old")
        self.assertTrue(binding["cross_version"])
        self.assertEqual(answer["read_calls_attempted"], 4)
        self.assertEqual([o["observation"] for o in answer["objects"]],
                         ["PRESENT_MATCH", "PRESENT_MATCH", "ABSENT_THIS_READ", "ABSENT_THIS_READ"])
        self.assertEqual(answer["local_state_at_snapshot"], "unknown")
        self.assertFalse(answer["scientific_dispatch_authorized"])
        self.assertFalse(answer["terminal_job_transition"])
        self.assertFalse(answer["release_authorized"])
        self.assertEqual(len(self.fx.provider_calls), 1)
        self.assertEqual(self.fx.state_snapshot(), before)
        self.assertFalse(list((self.fx.account / "jobs").glob("*.stage-receipts-v1.jsonl")))

    def test_02_current_registered_runner_uses_same_strict_readonly_path(self):
        before = self.fx.state_snapshot()
        view, binding = self.fx.resolve("new")
        self.assertEqual(view.RUNNER, self.fx.new_release / "remote_runner.py")
        self.assertFalse(binding["cross_version"])
        self.assertFalse(hasattr(view, "Engine"))
        self.assertFalse(callable(view.Ledger))
        self.assertFalse(hasattr(view.Ledger, "submit"))
        answer = self.fx.inspect("new")
        self.assertEqual(answer["original_registered_release_binding"]["selected_original_release"], "fixture-new")
        self.assertEqual(answer["read_calls_attempted"], 4)
        self.assertEqual(self.fx.state_snapshot(), before)
        self.assertFalse(list((self.fx.account / "jobs").glob("*.stage-receipts-v1.jsonl")))

    def test_03_unregistered_original_runner_is_not_replaced_by_current(self):
        del self.fx.registry["job_registry"]["releases"]["fixture-old"]
        self.fx.rewrite_registry()
        before = self.fx.state_snapshot()
        with self.assertRaises(self.fx.resolver.RegisteredStageError) as denied:
            self.fx.resolve("old")
        self.assertEqual(denied.exception.code, "STAGE_REGISTERED_ORIGINAL_RUNNER_UNKNOWN")
        self.assertFalse(self.fx.provider_calls)
        self.assertFalse(self.fx.reads)
        self.assertEqual(self.fx.state_snapshot(), before)

    def test_04_original_full_closure_change_refuses_before_provider(self):
        path = self.fx.old_release / "manage_colab.py"
        path.write_bytes(path.read_bytes() + b"\n# synthetic unregistered byte change\n")
        before = self.fx.state_snapshot()
        with self.assertRaises(self.fx.resolver.RegisteredStageError) as denied:
            self.fx.resolve("old")
        self.assertEqual(denied.exception.code, "STAGE_DISPATCH_RELEASE_HASH_MISMATCH")
        self.assertFalse(self.fx.provider_calls)
        self.assertFalse(self.fx.reads)
        self.assertEqual(self.fx.state_snapshot(), before)

    def test_05_account_binding_mismatch_refuses_before_any_provider(self):
        config = json.loads(self.fx.account_config_path.read_text())
        config["accounts"]["fixture"]["email"] = "different-synthetic@example.invalid"
        self.fx.account_config_path.write_bytes(current_adapter.canonical(config))
        before = self.fx.state_snapshot()
        with self.assertRaises(self.fx.resolver.RegisteredStageError) as denied:
            self.fx.resolve("old")
        self.assertEqual(denied.exception.code, "STAGE_REGISTERED_ACCOUNT_BINDING_MISMATCH")
        self.assertFalse(self.fx.provider_calls)
        self.assertEqual(self.fx.state_snapshot(), before)

    def test_06_registered_but_unreviewed_adapter_abi_is_refused(self):
        path = self.fx.old_release / "hepta_colab.py"
        path.write_bytes(path.read_bytes() + b"\n# synthetic new ABI has not been reviewed\n")
        self.fx.registry["job_registry"]["releases"]["fixture-old"]["files"]["hepta_colab.py"] = hashlib.sha256(path.read_bytes()).hexdigest()
        self.fx.rewrite_registry()
        with self.assertRaises(self.fx.resolver.RegisteredStageError) as denied:
            self.fx.resolve("old")
        self.assertEqual(denied.exception.code, "STAGE_REGISTERED_READONLY_ABI_UNSUPPORTED")
        self.assertFalse(self.fx.provider_calls)
        self.assertFalse(self.fx.reads)

    def test_07_config_change_during_normal_verification_refuses_without_retry(self):
        native_verify = self.fx.router._verify_release
        calls = []
        def verify_then_change_control_observation(release):
            native_verify(release)  # every original guard still executes
            calls.append(release["directory"])
            if release["directory"] == str(self.fx.old_release):
                self.fx.registry_path.write_bytes(self.fx.registry_path.read_bytes() + b"\n")
        with mock.patch.object(self.fx.router, "_verify_release", verify_then_change_control_observation):
            with self.assertRaises(self.fx.resolver.RegisteredStageError) as denied:
                self.fx.resolve("old")
        self.assertEqual(denied.exception.code, "STAGE_REGISTERED_CONFIG_CHANGED")
        self.assertEqual(calls, [str(self.fx.control), str(self.fx.old_release)])
        self.assertFalse(self.fx.provider_calls)
        self.assertFalse(self.fx.reads)


CASES = (
    "test_01_original_registered_runner_passes_unchanged_observer_guard",
    "test_02_current_registered_runner_uses_same_strict_readonly_path",
    "test_03_unregistered_original_runner_is_not_replaced_by_current",
    "test_04_original_full_closure_change_refuses_before_provider",
    "test_05_account_binding_mismatch_refuses_before_any_provider",
    "test_06_registered_but_unreviewed_adapter_abi_is_refused",
    "test_07_config_change_during_normal_verification_refuses_without_retry",
)
