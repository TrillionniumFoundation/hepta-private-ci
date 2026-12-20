"""Local admission/mocked transport checks. No provider, model or cache solve."""

import ast
import contextlib
import copy
import errno
import io
import json
import os
from pathlib import Path
import signal
import tempfile
import time
import types
import unittest
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
AUDIT = Path(os.environ.get("PFT_V7_AUDIT_ROOT", str(HERE.parents[4] / "audit")))


def module(name):
    result = types.ModuleType("test_" + name)
    result.__file__ = str(HERE / (name + ".py"))
    exec(compile(Path(result.__file__).read_bytes(), result.__file__, "exec"), result.__dict__)
    return result


CORE, FINAL, CHAIN, HISTORY = (module(n) for n in
    ("supervise", "finalize_registration", "continuous_chain", "v7_history"))
TEMPLATE = json.loads((HERE / "PROTOCOL.template.json").read_bytes())
CONFIG = json.loads((HERE / "CHAIN_PROTOCOL.json").read_bytes())


def fixture_pair(template):
    email = "synthetic@example.invalid"
    old = {"profile_hash": "a" * 64, "endpoint": "synthetic-old-endpoint",
           "kernel_id": "synthetic-old-kernel", "session_id": "synthetic-old-client"}
    history = {"cpu_v2_account_sha256": CORE.sha(email.encode()),
        "v6": {"original_binding": old, "stop_sha256": "b" * 64, "cancellation_sha256": "c" * 64},
        "v6_spec": {"provision_key": "pft-ce-ray-53fa14228509-cloud-v2"}}
    cpu = {"accelerator": "NONE", "shape": "STANDARD", "variant": "DEFAULT"}
    created = {"key": template["provision_key"], "phase": "runtime_ready", "account_email": email,
        "endpoint": "synthetic-new-endpoint", "client_session_id": "synthetic-new-client",
        "session_name": "synthetic-session", "notebook_hash": "synthetic-notebook",
        "created_at": "2026-12-19T00:00:00+00:00", "owned_runtime": True,
        "owned_kernel": False, "runtime_submit_attempts": 1, "kernel_submit_attempts": 0,
        "requested_spec": cpu, "actual_spec": cpu,
        "resource_contract": template["registered_cpu"]["resource_contract"]}
    bound = {**created, "phase": "bound", "owned_kernel": True, "kernel_submit_attempts": 1,
        "jobs_ledger_initialized_before_kernel": True, "profile_hash": "d" * 64,
        "kernel_id": "synthetic-new-kernel", "server_session_id": "different-server-session",
        "bound_resource_contract_sha256": created["resource_contract"]["sha256"]}
    argv = CONFIG["management_argv"]
    def outer(kind, data):
        return {"argv": argv[kind], "returncode": 0, "stderr": "", "timeout": False,
                "stdout": CORE.canonical(data).decode(), "wall_seconds": 0.001,
                "scientific_execution_requested": False, "synthetic_fixture_only": True}
    return history, outer("create", created), outer("bind", bound)


@contextlib.contextmanager
def fixture_directory():
    with tempfile.TemporaryDirectory(prefix="pft_v7_fixture_") as temporary:
        base = Path(temporary).resolve()
        source, chain_root, science_out = base / "source", base / "chain", base / "science"
        source.mkdir()
        template, config = copy.deepcopy(TEMPLATE), copy.deepcopy(CONFIG)
        template["registered_output"] = str(science_out)
        template["task_root"] = str(base)
        template["chain_registration"]["root"] = str(chain_root)
        template["chain_registration"]["record_path"] = str(chain_root / "REGISTRATION.json")
        for name in ("create", "bind"):
            template["registered_cpu"][name]["path"] = str(chain_root / (name.upper() + "_RESULT.json"))
        config.update(root=str(chain_root), source_root=str(source), scientific_output=str(science_out))
        for name in CHAIN.STATIC_FILES:
            destination = source / name
            destination.parent.mkdir(parents=True, exist_ok=True)
            raw = (HERE / name).read_bytes()
            if name == "PROTOCOL.template.json": raw = FINAL.render(template)
            if name == "CHAIN_PROTOCOL.json": raw = FINAL.render(config)
            destination.write_bytes(raw)
        manifest = {"schema": "pft.physical-ce.continuous-static-freeze.v1",
                    "files": {n: CORE.sha((source / n).read_bytes()) for n in sorted(CHAIN.STATIC_FILES)}}
        static_raw = CORE.canonical(manifest)
        (source / "TRANSPORT_STATIC_FREEZE.json").write_bytes(static_raw)
        yield source, chain_root, template, config, static_raw


class Base(unittest.TestCase):
    def setUp(self):
        CORE.PENDING_SIGNAL, CORE.PENDING_SIGNAL_COUNT = None, 0
        self.handlers = {s: signal.getsignal(s) for s in (signal.SIGTERM, signal.SIGINT, signal.SIGHUP)}

    def tearDown(self):
        CORE.PENDING_SIGNAL, CORE.PENDING_SIGNAL_COUNT = None, 0
        for s, handler in self.handlers.items(): signal.signal(s, handler)


class RegistrationTests(Base):
    def test_exact_eight_fields_and_client_session(self):
        history, create, bind = fixture_pair(TEMPLATE)
        raw, result, _ = FINAL.make_protocol(CORE, FINAL.render(TEMPLATE),
            CORE.canonical(create), CORE.canonical(bind), history)
        self.assertEqual(set(FINAL.changed_fields(TEMPLATE, result)), set(FINAL.DYNAMIC_PATHS))
        self.assertEqual(result["registered_cpu"]["binding"]["session_id"], "synthetic-new-client")
        self.assertLess(len(raw), 32768)

    def test_partial_reused_wrong_account_and_wrong_key_create_rejected(self):
        for change in ({"phase": "allocation_unknown"}, {"owned_runtime": False},
                       {"runtime_submit_attempts": 0}, {"account_email": "other@example.invalid"},
                       {"key": "another-key"}):
            history, create, _ = fixture_pair(TEMPLATE)
            data = json.loads(create["stdout"]); data.update(change); create["stdout"] = CORE.canonical(data).decode()
            with self.subTest(change=change), self.assertRaises(CORE.Stopped):
                FINAL.verify_create(CORE, TEMPLATE, create, history)

    def test_incomplete_bind_and_old_binding_rejected(self):
        for change in ({"phase": "kernel_unknown"}, {"owned_kernel": False},
                       {"kernel_id": "synthetic-old-kernel"}, {"client_session_id": "different-server-session"}):
            history, create, bind = fixture_pair(TEMPLATE)
            data = json.loads(bind["stdout"]); data.update(change); bind["stdout"] = CORE.canonical(data).decode()
            with self.subTest(change=change), self.assertRaises(CORE.Stopped):
                FINAL.make_protocol(CORE, FINAL.render(TEMPLATE), CORE.canonical(create), CORE.canonical(bind), history)

    def test_finalization_readback_and_second_call_refusal(self):
        with fixture_directory() as (source, root, template, config, static_raw):
            root.mkdir(); history, create, bind = fixture_pair(template)
            for name, data in (("CREATE", create), ("BIND", bind)):
                (root / (name + "_RESULT.json")).write_bytes(CORE.canonical(data))
            record = FINAL.finalize(CORE, source, static_raw, CORE.sha(static_raw), history)
            checked, _ = FINAL.verify_finalized(CORE, source, static_raw, CORE.sha(static_raw), history)
            self.assertEqual(record, checked)
            with self.assertRaisesRegex(CORE.Stopped, "already_exists"):
                FINAL.finalize(CORE, source, static_raw, CORE.sha(static_raw), history)

    def test_half_written_or_source_drift_never_resumed(self):
        for mode in ("half", "source"):
            with self.subTest(mode=mode), fixture_directory() as (source, root, template, config, static_raw):
                root.mkdir(); history, create, bind = fixture_pair(template)
                for name, data in (("CREATE", create), ("BIND", bind)):
                    (root / (name + "_RESULT.json")).write_bytes(CORE.canonical(data))
                target = source / ("PROTOCOL.json" if mode == "half" else "verified_entry.py")
                target.write_bytes(b"SYNTHETIC_PARTIAL_OR_CHANGED\n")
                with self.assertRaises(CORE.Stopped):
                    FINAL.finalize(CORE, source, static_raw, CORE.sha(static_raw), history)
                self.assertFalse((root / "REGISTRATION.json").exists())


class FakeRunner:
    """Only local synthetic receipt files; never creates a process or provider."""
    mode = "success"
    def __init__(self, root, ledger, bounds, deadline):
        self.root, self.receipts, self.last_receipt, self.calls = root, [], None, []
        (root / "commands").mkdir()

    def run(self, stage, argv, context, wall, memory, cpu):
        self.calls.append(stage)
        _, create, bind = fixture_pair(TEMPLATE)
        outer = copy.deepcopy(create if stage == "manage_create" else bind)
        record = json.loads(outer["stdout"])
        if self.mode == "partial" and stage == "manage_create": record["phase"] = "allocation_unknown"
        if self.mode == "reused" and stage == "manage_create": record["owned_runtime"] = False
        folder = self.root / "commands" / stage; folder.mkdir()
        (folder / "stdout.bin").write_bytes(CORE.canonical(record)); (folder / "stderr.bin").write_bytes(b"")
        unknown = self.mode == "unknown" or (self.mode == "bind_unknown" and stage == "manage_bind")
        receipt = {"stage": stage, "argv": argv, "cwd": str(folder), "returncode": None if unknown else 0,
            "reason": "timeout" if unknown else None, "state": "unknown" if unknown else "succeeded",
            "cost": {"wall_seconds": 0.001}, "synthetic_fixture_only": True,
            "stdout": CORE.file_record(folder / "stdout.bin", 32768),
            "stderr": CORE.file_record(folder / "stderr.bin", 32768)}
        (folder / "RECEIPT.json").write_bytes(CORE.canonical(receipt))
        self.receipts.append(receipt); self.last_receipt = receipt
        if unknown: raise CORE.Stopped("synthetic_command_unknown")
        if self.mode == "signal" and stage == "manage_create": CORE.request_stop(signal.SIGTERM, None)
        return record, receipt


class ChainTests(Base):
    def make_chain(self, source, root, template, config, static_raw, mode):
        runner = type("ModeRunner", (FakeRunner,), {"mode": mode})
        chain = CHAIN.Chain(CORE, FINAL, source, static_raw, CORE.sha(static_raw), config, template, runner)
        chain.history = fixture_pair(template)[0]
        chain.preflight = lambda: None
        chain.source_check = lambda: CORE.require_running()
        chain.runtime_sources = lambda: {}
        chain.plan = lambda argv, runtime: {"synthetic_only": True}
        chain.account_and_absence = lambda: {"synthetic_absence": True}
        return chain

    def test_absence_requires_actual_enoent_not_existing_or_permission_error(self):
        with fixture_directory() as values:
            chain = self.make_chain(*values, "success")
            state = values[0].parent / "state"
            (state / "bootstrap" / "provisioning").mkdir(mode=0o700, parents=True)
            (state / "profiles").mkdir(mode=0o700)
            config_path = values[0].parent / "accounts.json"
            config_path.write_bytes(CORE.canonical({"accounts": {"qiqian": {
                "email": "synthetic@example.invalid", "state_dir": str(state)}}}))
            chain.config.update(account_config_path=str(config_path), account_state_directory=str(state))
            result = CHAIN.Chain.account_and_absence(chain)
            self.assertEqual([p["observed_errno"] for p in result["absence_proofs"]], ["ENOENT", "ENOENT"])
            self.assertFalse(result["bootstrap_lock_held_by_preflight"])
            target = Path(result["absence_proofs"][0]["path"])
            target.write_bytes(b"SYNTHETIC_EXISTING_REQUEST")
            with self.assertRaises(CORE.Stopped): CHAIN.Chain.account_and_absence(chain)
            target.unlink()
            original_stat = os.stat
            def denied(*args, **kwargs):
                if kwargs.get("dir_fd") is not None:
                    raise PermissionError(errno.EACCES, "synthetic access denied")
                return original_stat(*args, **kwargs)
            with patch.object(CHAIN.os, "stat", denied), self.assertRaises(PermissionError):
                CHAIN.Chain.account_and_absence(chain)

    def test_create_failure_unknown_or_signal_never_binds(self):
        for mode in ("partial", "reused", "unknown", "signal"):
            CORE.PENDING_SIGNAL, CORE.PENDING_SIGNAL_COUNT = None, 0
            with self.subTest(mode=mode), fixture_directory() as values:
                chain = self.make_chain(*values, mode)
                self.assertEqual(chain.execute(), 2)
                self.assertEqual(chain.runner.calls, ["manage_create"])
                stopped = json.loads((chain.root / "STOPPED.json").read_bytes())
                self.assertFalse(stopped["automatic_retry"])
                self.assertEqual(stopped["original_identity"]["provision_key"], TEMPLATE["provision_key"])
                self.assertFalse((chain.root / "REGISTRATION.json").exists())

    def test_bind_unknown_never_handoffs(self):
        with fixture_directory() as values:
            chain = self.make_chain(*values, "bind_unknown")
            self.assertEqual(chain.execute(), 2)
            self.assertEqual(chain.runner.calls, ["manage_create", "manage_bind"])
            self.assertFalse((chain.root / "REGISTRATION.json").exists())
            self.assertEqual(chain.identity["endpoint"], "synthetic-new-endpoint")

    def test_preflight_failure_has_zero_management(self):
        with fixture_directory() as values:
            chain = self.make_chain(*values, "success")
            chain.preflight = lambda: CORE.need(False, "synthetic_preflight_rejection")
            self.assertEqual(chain.execute(), 2)
            self.assertEqual(chain.runner.calls, [])

    def test_handoff_same_core_clock_and_terminal_scope(self):
        with fixture_directory() as values:
            chain = self.make_chain(*values, "success")
            called = []
            def science(args, chain_clock=None):
                called.append((id(CORE), chain_clock, CORE.PENDING_SIGNAL))
                pairs = dict(zip(args[::2], args[1::2])); out = Path(pairs["--out"]); out.mkdir()
                result = {"status": "completed", "run_id": pairs["--run-id"],
                    "transport_freeze_sha256": pairs["--transport-freeze-sha256"],
                    "science_freeze_sha256": CORE.SCIENCE_SHA,
                    "cost": {"known_successful_cloud_jobs": 1}, "synthetic_fixture_only": True}
                (out / "COMPLETED.json").write_bytes(CORE.canonical(result))
                return 0
            with patch.object(CORE, "main", science): self.assertEqual(chain.execute(), 0)
            self.assertEqual(chain.runner.calls, ["manage_create", "manage_bind"])
            self.assertEqual(called[0][0], id(CORE)); self.assertIsNone(called[0][2])
            self.assertEqual(called[0][1]["chain_deadline"], chain.deadline)

    def test_actual_main_delivers_chain_clock_to_supervisor(self):
        with tempfile.TemporaryDirectory(prefix="pft_v7_clock_") as tmp:
            root = Path(tmp).resolve(); protocol = copy.deepcopy(TEMPLATE); protocol["task_root"] = str(root)
            clock = {"science_started": time.monotonic(), "science_cpu_started": time.process_time(),
                     "chain_deadline": time.monotonic() + 10}
            calls = []
            class Supervisor:
                def __init__(self, *args, **kwargs): calls.append(kwargs)
                def execute(self): return 0
            with patch.object(CORE, "Supervisor", Supervisor), \
                    patch.object(CORE, "verify_manifest", return_value={}), \
                    patch.object(CORE, "regular_bytes", return_value=CORE.canonical(protocol)), \
                    contextlib.redirect_stdout(io.StringIO()):
                result = CORE.main(["--science-root", str(root), "--out", str(root / "out"),
                    "--run-id", "SYNTHETIC_CLOCK", "--transport-freeze-sha256", "a" * 64], chain_clock=clock)
            self.assertEqual(result, 0); self.assertIs(calls[0]["chain_clock"], clock)

    def test_existing_lifecycle_ast_unchanged(self):
        old = ast.parse((HERE / "version_history/v6/supervise.py").read_bytes())
        new = ast.parse((HERE / "supervise.py").read_bytes())
        for name in ("request_stop", "require_running", "group_observation_while_leader_held",
                     "peek_child_exit", "finish_owned_child", "CommandRunner"):
            left = next(n for n in old.body if isinstance(n, (ast.FunctionDef, ast.ClassDef)) and n.name == name)
            right = next(n for n in new.body if isinstance(n, (ast.FunctionDef, ast.ClassDef)) and n.name == name)
            self.assertEqual(ast.dump(left, include_attributes=False), ast.dump(right, include_attributes=False))


@unittest.skipUnless((AUDIT / "physical_v6_complete_actual").exists(), "actual archived receipts unavailable")
class ActualHistoryTests(Base):
    def test_full_original_history_and_nonzero_attempt_counterexample(self):
        original = CORE.regular_bytes
        remote = TEMPLATE["task_root"] + "/"
        def mapped(path, limit):
            text = str(path)
            if text.startswith(remote):
                relative = text[len(remote):]
                for folder in ("physical_v6_complete_actual", "physical_v5_actual", "physical_v4_actual"):
                    target = AUDIT / folder / relative
                    if target.is_file(): return original(target, limit)
                names = {"COLAB_CPU_V2_CREATE_RESULT.json": "COLAB_CPU_V2_CREATE_RESULT.private.json",
                         "COLAB_CPU_V2_BIND_RESULT.json": "COLAB_CPU_V2_BIND_RESULT.private.json"}
                return original(AUDIT / names.get(relative, relative), limit)
            return original(path, limit)
        with patch.object(CORE, "regular_bytes", mapped):
            history = CORE.load_registration_history(TEMPLATE, CORE.sha((HERE / "v7_history.py").read_bytes()))
        self.assertEqual([history[k]["ledger_events"] for k in ("v4", "v5", "v6")], [49, 15, 52])
        raw, prior = copy.deepcopy(history["evidence"]), copy.deepcopy(history["v6_spec"])
        name = prior["cancellation_file"]; outer = CORE.parse_json(raw[name]); value = json.loads(outer["stdout"])
        value["submit_attempts"] = 1; outer["stdout"] = CORE.canonical(value).decode(); raw[name] = CORE.canonical(outer)
        prior["files"][name] = {"bytes": len(raw[name]), "sha256": CORE.sha(raw[name])}
        with self.assertRaises(CORE.Stopped):
            HISTORY.verify_retired_v6_predecessor(CORE, raw, prior, history["v6_protocol"],
                                                  history["v4"], history["cpu_v2"], history["v5"])


if __name__ == "__main__":
    unittest.main()
