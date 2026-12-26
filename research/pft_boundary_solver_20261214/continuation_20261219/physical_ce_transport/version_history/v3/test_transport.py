"""Local synthetic transport checks only: no CLI, remote runtime, real TRAIN or model."""

import copy
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import tempfile
import time
import types
import unittest
from unittest.mock import patch
import uuid

import supervise as t

PROTOCOL = json.loads((t.HERE / "PROTOCOL.json").read_text())
SCIENCE = t.HERE.parent / "physical_ce_owners"


def cloud_fixture(code=b"print('synthetic')\n"):
    binding = {"profile_hash": "a" * 64, "endpoint": "SYNTHETIC_ENDPOINT",
               "kernel_id": "SYNTHETIC_KERNEL", "session_id": "SYNTHETIC_SESSION"}
    job = str(uuid.UUID("aabbccdd-1122-3344-5566-778899aabbcc"))
    submitted_raw = {"job_id": job, "payload_sha256": t.expected_payload(binding, code,
        PROTOCOL["runtime_source_sha256"]["remote_runner.py"]), "code_sha256": t.sha(code),
        "endpoint": binding["endpoint"], "kernel_id": binding["kernel_id"],
        "session_id": binding["session_id"], "remote_dir": "/synthetic/jobs/" + job,
        "state": "queued", "submit_attempts": 0, "cloud_receipt": None,
        "cloud_execution_stopped": False, "error_code": None, "cancel_requested_at": None,
        "private_inputs": None}
    submitted = t.verify_submit(submitted_raw, binding, code,
                                PROTOCOL["runtime_source_sha256"]["remote_runner.py"])
    raw = b'{"synthetic_only":true}\n'
    entries = {
        "stdout": {"remote_path": submitted["remote_dir"] + "/stdout.bin", "sha256": t.sha(b""), "size": 0},
        "stderr": {"remote_path": submitted["remote_dir"] + "/stderr.bin", "sha256": t.sha(b""), "size": 0},
        "OWNER_RESPONSE.json": {"remote_path": submitted["remote_dir"] + "/work/OWNER_RESPONSE.json",
                                "sha256": t.sha(raw), "size": len(raw)}}
    manifest_raw = t.runtime_canonical({**{k: submitted[k] for k in t.IDENTITY_FIELDS},
                                       "entries": entries, "errors": []})
    receipt = {**{k: submitted[k] for k in t.IDENTITY_FIELDS}, "state": "succeeded",
               "execution_started": True, "exit_code": 0, "cloud_execution_stopped": True,
               "cloud_process_group_alive": False, "cloud_pid": 123, "cloud_process_group": 123,
               "started_at": 100.0, "finished_at": 100.25,
               "artifact_manifest_sha256": t.sha(manifest_raw), "artifact_manifest_size": len(manifest_raw)}
    success = {**submitted, "state": "succeeded", "submit_attempts": 1,
               "cloud_observation": "fresh", "refresh_error": None, "error_code": None,
               "cancel_requested_at": None, "cloud_execution_stopped": True,
               "cloud_receipt": receipt, "artifacts": entries, "private_inputs": None}
    absent = {**binding, "idempotency_key": "SYNTHETIC_NEW_KEY", "found": False,
              "ledger_present": True, "absence_verified": True, "job": None}
    return binding, submitted_raw, submitted, success, raw, absent


class ContractTests(unittest.TestCase):
    def test_nonprivate_adapter_branch_is_explicit_and_required(self):
        binding, submitted_raw, submitted, success, raw, absent = cloud_fixture()
        for value in ({}, {"schema": "PRIVATE_UNREGISTERED"}):
            with self.subTest(value=value), self.assertRaisesRegex(t.Stopped, "private_input_branch"):
                t.verify_submit({**submitted_raw, "private_inputs": value}, binding,
                    b"print('synthetic')\n", PROTOCOL["runtime_source_sha256"]["remote_runner.py"])
            with self.subTest(value=value), self.assertRaisesRegex(t.Stopped, "private_input_branch"):
                t.verify_success({**success, "private_inputs": value}, submitted)
        missing = dict(submitted_raw)
        missing.pop("private_inputs")
        with self.assertRaisesRegex(t.Stopped, "private_input_branch"):
            t.verify_submit(missing, binding, b"print('synthetic')\n",
                            PROTOCOL["runtime_source_sha256"]["remote_runner.py"])

    def test_exact_runtime_payload_normalization_and_absence(self):
        binding, submitted_raw, submitted, success, raw, absent = cloud_fixture()
        self.assertEqual(t.verify_absence(absent, "SYNTHETIC_NEW_KEY"), binding)
        self.assertEqual(t.verify_success(success, submitted)["sha256"], t.sha(raw))
        independent = json.dumps({"profile_hash": binding["profile_hash"],
            "code": "print('synthetic')\n", "artifacts": ["OWNER_RESPONSE.json"],
            "wall_seconds": 120, "runner_sha256": PROTOCOL["runtime_source_sha256"]["remote_runner.py"],
            "adapter_schema": 1}, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode()
        self.assertEqual(submitted_raw["payload_sha256"], hashlib.sha256(independent).hexdigest())
        for key, value in (("found", True), ("ledger_present", False), ("absence_verified", False),
                           ("idempotency_key", "OTHER"), ("job", {"state": "queued"})):
            with self.subTest(key=key), self.assertRaises(t.Stopped):
                t.verify_absence({**absent, key: value}, "SYNTHETIC_NEW_KEY")
        with self.assertRaisesRegex(t.Stopped, "binding_changed"):
            t.verify_absence(absent, "SYNTHETIC_NEW_KEY", {**binding, "kernel_id": "CHANGED"})

    def test_unknown_zero_exit_and_identity_rejections(self):
        binding, submitted_raw, submitted, success, raw, absent = cloud_fixture()
        changes = [("state", "unknown"), ("state", "running"), ("state", "failed"),
                   ("cloud_observation", "retained"), ("refresh_error", "TimeoutError"),
                   ("cloud_execution_stopped", False), ("submit_attempts", 0),
                   ("submit_attempts", 2), ("job_id", str(uuid.uuid4())),
                   ("kernel_id", "CHANGED"), ("session_id", "CHANGED"),
                   ("code_sha256", "0" * 64), ("payload_sha256", "0" * 64)]
        for key, value in changes:
            with self.subTest(key=key, value=value), self.assertRaises(t.Stopped):
                t.verify_success({**success, key: value}, submitted)
        for key, value in (("execution_started", False), ("exit_code", True), ("exit_code", 1),
                           ("cloud_process_group_alive", True), ("cloud_execution_stopped", False),
                           ("job_id", "WRONG"), ("artifact_manifest_sha256", "0" * 64),
                           ("artifact_manifest_size", 0), ("finished_at", 90)):
            altered = copy.deepcopy(success)
            altered["cloud_receipt"][key] = value
            with self.subTest(receipt_key=key), self.assertRaises(t.Stopped):
                t.verify_success(altered, submitted)
        altered = copy.deepcopy(success)
        altered["artifacts"]["OWNER_RESPONSE.json"]["remote_path"] += ".other"
        with self.assertRaises(t.Stopped):
            t.verify_success(altered, submitted)
        for key, value in (("state", "succeeded"), ("submit_attempts", 1),
                           ("code_sha256", "0" * 64), ("payload_sha256", "0" * 64),
                           ("kernel_id", "OTHER")):
            with self.subTest(submit_key=key), self.assertRaises(t.Stopped):
                t.verify_submit({**submitted_raw, key: value}, binding, b"print('synthetic')\n",
                                PROTOCOL["runtime_source_sha256"]["remote_runner.py"])

    def test_fetch_requires_terminal_artifact_byte_identity(self):
        _, _, submitted, success, raw, _ = cloud_fixture()
        entry = t.verify_success(success, submitted)
        destination = Path("/SYNTHETIC_ONLY/OWNER_RESPONSE.json")
        fetched = {"verified": True, "job_id": submitted["job_id"], "artifact": "OWNER_RESPONSE.json",
                   "path": str(destination), "sha256": entry["sha256"], "size": entry["size"]}
        t.verify_fetch(fetched, submitted, entry, destination, raw)
        for key, value in (("verified", False), ("job_id", "OTHER"), ("path", "/OTHER"),
                           ("artifact", "stderr"), ("size", 0), ("sha256", "0" * 64)):
            with self.subTest(key=key), self.assertRaises(t.Stopped):
                t.verify_fetch({**fetched, key: value}, submitted, entry, destination, raw)
        with self.assertRaises(t.Stopped):
            t.verify_fetch(fetched, submitted, entry, destination, raw[:-1])

    def test_duplicate_json_and_nonfinite_refused(self):
        for raw in (b'{"state":"succeeded","state":"unknown"}', b'{"value":NaN}', b'[]',
                    b'{"state":"succeeded"}\n{"state":"unknown"}'):
            with self.subTest(raw=raw), self.assertRaises((t.Stopped, ValueError)):
                t.parse_json(raw)

    def test_wrapper_preserves_exact_frozen_body_and_cap(self):
        base = b"print('SYNTHETIC ONLY')\n"
        wrapped = t.colab_resource_wrapper(base)
        self.assertTrue(wrapped.endswith(base))
        self.assertIn(b"RLIMIT_AS,(1073741824,1073741824)", wrapped)
        self.assertIn(b"RLIMIT_CPU,(120,120)", wrapped)
        with self.assertRaisesRegex(t.Stopped, "source_exceeds_cap"):
            t.colab_resource_wrapper(b"x" * 262144)


class LocalExecutionTests(unittest.TestCase):
    def install_pending_signal_handlers(self):
        old_handlers = {sig: signal.getsignal(sig) for sig in (signal.SIGTERM, signal.SIGINT, signal.SIGHUP)}
        old_pending, old_count = t.PENDING_SIGNAL, t.PENDING_SIGNAL_COUNT
        t.PENDING_SIGNAL, t.PENDING_SIGNAL_COUNT = None, 0
        for sig in old_handlers:
            signal.signal(sig, t.request_stop)
        def restore():
            for sig, handler in old_handlers.items():
                signal.signal(sig, handler)
            t.PENDING_SIGNAL, t.PENDING_SIGNAL_COUNT = old_pending, old_count
        self.addCleanup(restore)

    def setup_runner(self, temporary):
        root = Path(temporary)
        ledger = t.Ledger(root, time.monotonic())
        runner = t.CommandRunner(root, ledger, PROTOCOL["bounds"], time.monotonic() + 30)
        return root, ledger, runner

    def test_fresh_pid_no_shell_cost_raw_hash_and_ledger_chain(self):
        with tempfile.TemporaryDirectory() as temporary:
            root, ledger, runner = self.setup_runner(temporary)
            value, receipt = runner.run("synthetic", [sys.executable, "-I", "-B", "-c",
                "import json,os;print(json.dumps({'pid':os.getpid(),'thread':os.environ['OPENBLAS_NUM_THREADS']}))"],
                {"synthetic_only": True}, 5, 1073741824, 5)
            self.assertEqual(value["pid"], receipt["pid"])
            self.assertNotEqual(receipt["pid"], os.getpid())
            self.assertEqual(value["thread"], "1")
            self.assertFalse(receipt["shell"])
            self.assertEqual(receipt["returncode"], 0)
            self.assertTrue(receipt["local_process_group_stopped"])
            self.assertGreater(receipt["cost"]["peak_rss_bytes"], 0)
            self.assertGreaterEqual(receipt["cost"]["cpu_user_seconds"], 0)
            self.assertEqual(receipt["stdout"]["sha256"], t.sha(Path(receipt["stdout"]["path"]).read_bytes()))
            previous = None
            for index, raw in enumerate((root / "LEDGER.jsonl").read_bytes().splitlines(keepends=True)):
                entry = json.loads(raw)
                self.assertEqual(entry["sequence"], index)
                self.assertEqual(entry["previous_sha256"], previous)
                previous = t.sha(raw)
            self.assertEqual(previous, ledger.previous)

    def test_timeout_retained_once_and_no_automatic_second_process(self):
        with tempfile.TemporaryDirectory() as temporary:
            root, ledger, runner = self.setup_runner(temporary)
            with self.assertRaisesRegex(t.Stopped, "command_failed"):
                runner.run("synthetic_timeout", [sys.executable, "-I", "-B", "-c",
                    "import time;print('{\"started\":true}',flush=True);time.sleep(30)"],
                    {"synthetic_only": True}, 0.12, 1073741824, 2)
            self.assertEqual(len(runner.receipts), 1)
            receipt = runner.receipts[0]
            self.assertEqual(receipt["reason"], "timeout")
            self.assertTrue(receipt["local_process_group_stopped"])
            self.assertLess(receipt["cost"]["wall_seconds"], 5)
            self.assertIn(b'"started"', Path(receipt["stdout"]["path"]).read_bytes())
            self.assertTrue(receipt["lifecycle"]["leader_reaped"])
            self.assertFalse(receipt["lifecycle"]["group_before_reap"]["running"])

    def test_nonzero_and_malformed_stdout_keep_raw_receipts(self):
        for code in ("import sys;print('{\"error\":\"synthetic\"}');sys.exit(2)", "print('not json')"):
            with self.subTest(code=code), tempfile.TemporaryDirectory() as temporary:
                root, ledger, runner = self.setup_runner(temporary)
                with self.assertRaises((t.Stopped, ValueError)):
                    runner.run("synthetic_bad", [sys.executable, "-I", "-B", "-c", code],
                               {"synthetic_only": True}, 5, 1073741824, 5)
                self.assertEqual(len(runner.receipts), 1)
                self.assertTrue(Path(runner.last_receipt["stdout"]["path"]).is_file())
                self.assertTrue((root / "commands" / runner.last_receipt["call_id"] / "RECEIPT.json").is_file())

    def test_waitid_keeps_zombie_leader_reserved_until_last_group_observation(self):
        with tempfile.TemporaryDirectory() as temporary:
            root, ledger, runner = self.setup_runner(temporary)
            original_wait4, original_waitid = os.wait4, os.waitid
            original_observe = t.group_observation_while_leader_held
            calls, reaped = [], [False]
            def observe(pid):
                self.assertFalse(reaped[0], "numeric PGID observation after reaping")
                calls.append(("group", pid))
                return original_observe(pid)
            def final_wait4(pid, options):
                self.assertFalse(reaped[0])
                still_waitable = original_waitid(os.P_PID, pid, os.WEXITED | os.WNOHANG | os.WNOWAIT)
                self.assertIsNotNone(still_waitable)
                self.assertEqual(still_waitable.si_pid, pid)
                state = Path('/proc/%d/stat' % pid).read_text().rsplit(')', 1)[1].split()[0]
                self.assertEqual(state, "Z")
                calls.append(("reap", pid))
                result = original_wait4(pid, options)
                reaped[0] = result[0] == pid
                return result
            with patch.object(t, "group_observation_while_leader_held", observe), patch.object(os, "wait4", final_wait4):
                _, receipt = runner.run("synthetic_held_leader", [sys.executable, "-I", "-B", "-c", "print('{\"ok\":true}')"],
                                        {"synthetic_only": True}, 5, 1073741824, 5)
            self.assertTrue(reaped[0])
            self.assertEqual(calls[-1], ("reap", receipt["pid"]))
            self.assertEqual(sum(kind == "reap" for kind, _ in calls), 1)
            self.assertTrue(receipt["lifecycle"]["leader_reaped"])
            self.assertEqual(receipt["lifecycle"]["signals_sent"], [])

    def test_repeated_signals_during_cleanup_preserve_kill_and_receipt(self):
        self.install_pending_signal_handlers()
        with tempfile.TemporaryDirectory() as temporary:
            root, ledger, runner = self.setup_runner(temporary)
            stdout = root / "commands" / "0000_synthetic_signal_cleanup" / "stdout.bin"
            original_peek, original_killpg = t.peek_child_exit, os.killpg
            injected = [False]
            def peek(pid):
                result = original_peek(pid)
                if not injected[0] and stdout.exists() and stdout.stat().st_size:
                    injected[0] = True
                    os.kill(os.getpid(), signal.SIGTERM)
                return result
            def signal_group(pid, sig):
                if sig == signal.SIGTERM:
                    os.kill(os.getpid(), signal.SIGINT)
                elif sig == signal.SIGKILL:
                    os.kill(os.getpid(), signal.SIGHUP)
                return original_killpg(pid, sig)
            child = "import signal,time;signal.signal(signal.SIGTERM,signal.SIG_IGN);print('{\"ready\":true}',flush=True);time.sleep(30)"
            with patch.object(t, "peek_child_exit", peek), patch.object(os, "killpg", signal_group):
                with self.assertRaisesRegex(t.Stopped, "command_failed"):
                    runner.run("synthetic_signal_cleanup", [sys.executable, "-I", "-B", "-c", child],
                               {"synthetic_only": True}, 10, 1073741824, 10)
            receipt = runner.last_receipt
            self.assertEqual(receipt["reason"], "supervisor_signal_15")
            self.assertEqual(receipt["lifecycle"]["signals_sent"], [signal.SIGTERM, signal.SIGKILL])
            self.assertTrue(receipt["local_process_group_stopped"])
            self.assertTrue(receipt["lifecycle"]["leader_reaped"])
            self.assertGreaterEqual(receipt["signal_handler_observations"], 3)
            self.assertLess(receipt["cost"]["wall_seconds"], 6)
            self.assertEqual(len(runner.receipts), 1)
            self.assertTrue((Path(receipt["cwd"]) / "RECEIPT.json").is_file())

    def test_signals_during_receipt_fsync_are_deferred_until_after_persistence(self):
        self.install_pending_signal_handlers()
        with tempfile.TemporaryDirectory() as temporary:
            root, ledger, runner = self.setup_runner(temporary)
            original_write, original_fsync = t.write_new, os.fsync
            armed, injected = [False], [False]
            def write(path, raw):
                if Path(path).name == "RECEIPT.json":
                    armed[0] = True
                return original_write(path, raw)
            def fsync(fd):
                if armed[0] and not injected[0]:
                    injected[0] = True
                    os.kill(os.getpid(), signal.SIGTERM)
                    os.kill(os.getpid(), signal.SIGINT)
                return original_fsync(fd)
            with patch.object(t, "write_new", write), patch.object(os, "fsync", fsync):
                with self.assertRaisesRegex(t.Stopped, "supervisor_signal_requested"):
                    runner.run("synthetic_signal_fsync", [sys.executable, "-I", "-B", "-c", "print('{\"ok\":true}')"],
                               {"synthetic_only": True}, 5, 1073741824, 5)
            self.assertTrue(injected[0])
            receipt = runner.last_receipt
            self.assertEqual(receipt["state"], "succeeded")
            self.assertTrue((Path(receipt["cwd"]) / "RECEIPT.json").is_file())
            events = [json.loads(line) for line in (root / "LEDGER.jsonl").read_text().splitlines()]
            self.assertEqual(events[-1]["kind"], "stop_signal_observed")
            self.assertEqual(events[-1]["data"]["pending_signal"], signal.SIGTERM)
            self.assertFalse((Path(receipt["cwd"]) / "PARSED_STDOUT.json").exists())

    def test_lost_leader_reservation_never_signals_or_observes_numeric_group(self):
        class NoLongerOwned:
            pid = 99999999
        with patch.object(os, "killpg", side_effect=AssertionError("unexpected signal")), \
             patch.object(os, "wait4", side_effect=AssertionError("unexpected reap")), \
             patch.object(t, "group_observation_while_leader_held", side_effect=AssertionError("unexpected observation")):
            result = t.finish_owned_child(NoLongerOwned(), False)
        self.assertFalse(result["local_process_group_stopped"])
        self.assertFalse(result["leader_reaped"])
        self.assertEqual(result["signals_sent"], [])

    def test_guard_rejects_changed_source_before_any_scientific_execution(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            science = root / "science"
            science.mkdir()
            for name in (*t.SCIENCE_FILES, "SOURCE_FREEZE.json"):
                (science / name).write_bytes((SCIENCE / name).read_bytes())
            sentinel = root / "UNTRUSTED_SOURCE_RAN"
            original = (science / "coordinator.py").read_bytes()
            (science / "coordinator.py").write_bytes(
                ("from pathlib import Path\nPath(" + repr(str(sentinel)) + ").write_text('bad')\n").encode() + original)
            guard = t.HERE / "verified_entry.py"
            argv = t.bootstrap_argv(sys.executable, guard, t.sha(guard.read_bytes()),
                ["--source-root", str(science), "--source-freeze-sha256", t.SCIENCE_SHA,
                 "--script", "coordinator.py", "--", "--help"])
            result = subprocess.run(argv, capture_output=True, timeout=10, check=False)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn(b"scientific_source_changed", result.stderr)
            self.assertFalse(sentinel.exists())
            (science / "coordinator.py").write_bytes(original)
            target = science / "wire.py"
            saved = root / "wire.py"
            target.rename(saved)
            target.symlink_to(saved)
            result = subprocess.run(argv, capture_output=True, timeout=10, check=False)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn(b"source_path_not_absolute_regular", result.stderr)

    def test_bootstrap_checks_its_entry_before_import(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            source = root / "entry.py"
            sentinel = root / "RAN"
            source.write_text("from pathlib import Path\nPath(" + repr(str(sentinel)) + ").write_text('bad')\n")
            result = subprocess.run(t.bootstrap_argv(sys.executable, source, "0" * 64, []),
                                    capture_output=True, timeout=10, check=False)
            self.assertNotEqual(result.returncode, 0)
            self.assertFalse(sentinel.exists())

    def test_existing_output_refuses_before_any_execution(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            (root / "STARTED.json").write_bytes(b"ORIGINAL")
            argv = ["supervise.py", "--science-root", str(SCIENCE), "--out", str(root),
                    "--run-id", "SYNTHETIC_ONLY", "--transport-freeze-sha256", "a" * 64]
            with patch.object(sys, "argv", argv), self.assertRaises(FileExistsError):
                t.main()
            self.assertEqual((root / "STARTED.json").read_bytes(), b"ORIGINAL")

    def test_unchanged_embedded_owner_runs_under_real_local_resource_prefix(self):
        import types
        import numpy as np
        manifest = t.verify_manifest(SCIENCE, t.SCIENCE_SHA, "SOURCE_FREEZE.json",
                                     t.SCIENCE_FILES, "pft.physical-ce.source-freeze.v1")
        modules = {}
        with patch.dict(sys.modules, {}):
            for name in ("wire", "prepare_problem", "build_colab_task"):
                module = types.ModuleType(name)
                module.__file__ = str(SCIENCE / (name + ".py"))
                sys.modules[name] = module
                exec(compile((SCIENCE / (name + ".py")).read_bytes(), module.__file__, "exec"), module.__dict__)
                modules[name] = module
            rng = np.random.default_rng(47)
            n, m, d, v = 6, 4, 3, 7
            classes, labels = np.array([0, 2, 5]), np.array([0, 2, 5, 0, 2, 5])
            h, p, z = rng.normal(size=(n, d)), rng.normal(size=(m, d)), rng.normal(size=(n, v))
            lse = modules["prepare_problem"].lse
            normalizer = lse(z)
            outside = np.array([1, 3, 4, 6])
            training = {"hidden": h, "protected_hidden": p, "class_logits": z[:, classes],
                "rest_logsumexp": lse(z[:, outside]), "own_logits": z[np.arange(n), labels],
                "parent_nll": normalizer - z[np.arange(n), labels], "labels": labels, "classes": classes,
                "parent_gradient": h.T @ (np.exp(z[:, classes] - normalizer[:, None]) - (labels[:, None] == classes)) / n}
            synthetic = {"id": "SYNTHETIC_ONLY", "rho": 0.1, "beta": 0.4,
                "gap_tolerance": 1e-12, "max_iterations": 64,
                "training": {"sha256": "f" * 64, "dimensions": {"vocabulary": v}}}
            profile = {"id": "SYNTHETIC_ONLY", "training_rows": n, "protection_rows": m, "classes": 3}
            problem, packets = modules["prepare_problem"].make_problem(training, profile, synthetic,
                                                                        t.SCIENCE_SHA, manifest["files"])
            request = {"schema": "pft.physical-ce.request.v1", "run_id": "SYNTHETIC_ONLY", "round": 0,
                "alpha_hex": float(0).hex(), "problem_sha256": t.sha(t.canonical(problem)),
                "context_sha256": problem["context_sha256"], "source_freeze_sha256": t.SCIENCE_SHA,
                "packets": problem["packets"]}
            parts = {name: (SCIENCE / name).read_text() for name in ("wire.py", "owner_worker.py")}
            base, built = modules["build_colab_task"].build(packets[1], t.canonical(request), 1, manifest, parts)
        wrapped = t.colab_resource_wrapper(base)
        with tempfile.TemporaryDirectory() as temporary:
            root, ledger, runner = self.setup_runner(temporary)
            source = root / "SYNTHETIC_COLAB_TASK.py"
            source.write_bytes(wrapped)
            value, receipt = runner.run("synthetic_embedded_owner", [sys.executable, "-I", "-B", str(source)],
                                       {"synthetic_only": True}, 15, 1073741824, 120)
            self.assertTrue(value["complete"])
            raw = (Path(receipt["cwd"]) / "OWNER_RESPONSE.json").read_bytes()
            reply = json.loads(raw)
            self.assertEqual(reply["launch_source_sha256"], t.sha(wrapped))
            self.assertEqual(reply["launch_source_bytes"], len(wrapped))
            self.assertEqual(reply["request_sha256"], t.sha(t.canonical(request)))
            self.assertEqual(value["response_sha256"], t.sha(raw))
            self.assertEqual(reply["owner"], 1)


def load_controller():
    # The test compiles the same pinned bytes; it never imports an unverified
    # path or calls the real packet preparation or a real owner process.
    manifest = t.verify_manifest(SCIENCE, t.SCIENCE_SHA, "SOURCE_FREEZE.json",
                                t.SCIENCE_FILES, "pft.physical-ce.source-freeze.v1")
    import types
    wire = types.ModuleType("wire")
    wire.__file__ = str(SCIENCE / "wire.py")
    exec(compile((SCIENCE / "wire.py").read_bytes(), wire.__file__, "exec"), wire.__dict__)
    with patch.dict(sys.modules, {"wire": wire}):
        controller = types.ModuleType("synthetic_controller")
        controller.__file__ = str(SCIENCE / "coordinator.py")
        exec(compile((SCIENCE / "coordinator.py").read_bytes(), controller.__file__, "exec"), controller.__dict__)
    return controller


class FlowSupervisor(t.Supervisor):
    """Drive a synthetic quadratic with fresh fake owner signs, never a cloud."""

    def __init__(self, root, optimum, stop_cloud=False):
        class EmptyRunner:
            receipts = []
            last_receipt = None
        super().__init__(root, SCIENCE, copy.deepcopy(PROTOCOL), {"files": {}}, "a" * 64,
                         "SYNTHETIC_ONLY", runner=EmptyRunner())
        self.optimum, self.stop_cloud = optimum, stop_cloud
        self.history, self.local_calls, self.cloud_calls, self.requested = [], [], [], []
        self.controller = load_controller()
        self.core = {"direction_squared": 1.0, "gap_tolerance": 1e-12, "max_iterations": 64}
        self.problem = {"packets": {"0": {"sha256": "a" * 64, "bytes": 1},
                                    "1": {"sha256": "b" * 64, "bytes": 1}}}
        self.problem_sha = "c" * 64

    def emit(self):
        step = self.controller.next_step(self.history, self.core)
        if step["complete"]:
            t.write_new(self.root / "controller" / "RESULT.json",
                        t.canonical({"synthetic_only": True, "solution": step}))
            return {"complete": True, "next": step}
        index, alpha = len(self.history), step["alpha"]
        self.requested.append(alpha)
        request = {"round": index, "run_id": self.run_id, "alpha_hex": alpha.hex(),
                   "problem_sha256": self.problem_sha, "packets": self.problem["packets"]}
        raw = t.canonical(request)
        t.write_new(self.root / "controller" / ("round_%03d_request.json" % index), raw)
        return {"complete": False, "next": {"round": index, "waiting_owner": 0,
                "alpha_hex": alpha.hex(), "request_sha256": t.sha(raw)}}

    def prepare(self):
        (self.root / "controller").mkdir()
        return self.emit()

    def local_owner(self, folder, request_path, request_raw, index):
        self.local_calls.append((index, t.sha(request_raw)))
        return {"complete": False, "next": {"round": index, "waiting_owner": 1,
                                           "request_sha256": t.sha(request_raw)}}

    def cloud_owner(self, folder, request_path, request_raw, index):
        self.cloud_calls.append((index, t.sha(request_raw)))
        self.current_identity = {"round": index, "owner": 1,
                                 "idempotency_key": "SYNTHETIC_ORIGINAL_KEY", "job_id": "SYNTHETIC_ORIGINAL_JOB"}
        self.original_keys.append("SYNTHETIC_ORIGINAL_KEY_%d" % index)
        if self.stop_cloud:
            raise t.Stopped("cloud_success_not_proven")
        alpha = float.fromhex(json.loads(request_raw)["alpha_hex"])
        self.history.append({"alpha_hex": alpha.hex(), "value": (alpha - self.optimum) ** 2 / 2,
                             "derivative": alpha - self.optimum, "curvature_lower": 1.0})
        return self.emit()


class BootstrapAndPredecessorTests(unittest.TestCase):
    def synthetic_supervisor(self, root):
        protocol = copy.deepcopy(PROTOCOL)
        release = root / "release"
        release.mkdir()
        for name in ("account_launcher.py", "hepta_colab.py", "remote_runner.py",
                     "resource_profiles.py", "colab_private_protocol.py"):
            body = ("# synthetic fixture only: " + name + "\n").encode()
            (release / name).write_bytes(body)
            protocol["runtime_source_sha256"][name] = t.sha(body)
        wrapper, interpreter, dispatcher = root / "original-wrapper", root / "system-python", root / "dispatcher.py"
        wrapper.write_bytes(b"#!/bin/sh\n# SYNTHETIC NEVER EXECUTED\nexit 99\n")
        interpreter.write_bytes(b"SYNTHETIC EXECUTABLE IDENTITY ONLY")
        wrapper.chmod(0o700)
        interpreter.chmod(0o700)
        sdk_python = str(root / "sdk-python")
        dispatcher.write_text(
            "import types\nclass DispatchError(Exception): pass\n"
            "def make_plan(args):\n"
            "    return types.SimpleNamespace(home=" + repr(os.environ.get("HOME")) +
            ", release='synthetic-release', reason='verified_key_absent', command=[" +
            repr(sdk_python) + ", '-I', '-B', '-X', 'pycache_prefix=/dev/null', " +
            repr(str(release / "account_launcher.py")) + ", *args])\n")
        protocol["runtime_bootstrap"] = {
            name: {"path": str(path), "sha256": t.sha(path.read_bytes())}
            for name, path in (("wrapper", wrapper), ("interpreter", interpreter), ("dispatcher", dispatcher))}
        protocol["runtime_source_sha256"]["release_dispatcher.py"] = t.sha(dispatcher.read_bytes())
        protocol.update(colab_cli=str(wrapper), local_python=str(interpreter),
                        runtime_release="synthetic-release", runtime_release_root=str(release))
        class FakeRunner:
            def __init__(self):
                self.calls, self.receipts, self.last_receipt = [], [], None
                self.after = None
            def run(self, *args):
                self.calls.append(args)
                if self.after:
                    self.after()
                return {"synthetic_only": True}, {"synthetic_only": True}
        runner = FakeRunner()
        supervisor = t.Supervisor(root, SCIENCE, protocol, {}, "a" * 64, "SYNTHETIC_ONLY", runner)
        supervisor.sources = lambda: {}
        return supervisor, runner

    def test_pinned_shell_wrapper_is_executed_and_plan_is_only_admission(self):
        with tempfile.TemporaryDirectory() as temporary:
            supervisor, runner = self.synthetic_supervisor(Path(temporary))
            value, receipt = supervisor.cloud_call("colab_inspect_key", ["inspect-key", "--key", "SYNTHETIC_NEW"])
            self.assertTrue(value["synthetic_only"])
            self.assertEqual(len(runner.calls), 1)
            call = runner.calls[0]
            self.assertEqual(call[1][0], supervisor.protocol["colab_cli"])
            self.assertNotEqual(call[1][0], call[2]["planned_effective_argv"][0])
            self.assertEqual(set(call[2]["bootstrap_chain"]), {"wrapper", "interpreter", "dispatcher"})
            self.assertEqual(len(call[2]["reviewed_contract_sources"]), 5)
            self.assertEqual(call[1][-3:], ["inspect-key", "--key", "SYNTHETIC_NEW"])

    def test_each_bootstrap_identity_is_checked_before_a_command(self):
        for identity in ("wrapper", "interpreter", "dispatcher"):
            with self.subTest(identity=identity), tempfile.TemporaryDirectory() as temporary:
                supervisor, runner = self.synthetic_supervisor(Path(temporary))
                path = Path(supervisor.protocol["runtime_bootstrap"][identity]["path"])
                path.write_bytes(path.read_bytes() + b"\nchanged")
                with self.assertRaisesRegex(t.Stopped, "bootstrap_" + identity + "_hash_mismatch"):
                    supervisor.cloud_call("colab_inspect_key", ["inspect-key", "--key", "SYNTHETIC_NEW"])
                self.assertEqual(runner.calls, [])

    def test_bootstrap_symlink_is_not_resolved_around_the_gate(self):
        with tempfile.TemporaryDirectory() as temporary:
            supervisor, runner = self.synthetic_supervisor(Path(temporary))
            path = Path(supervisor.protocol["colab_cli"])
            original = path.with_suffix(".saved")
            path.rename(original)
            path.symlink_to(original)
            with self.assertRaisesRegex(t.Stopped, "unsafe_path"):
                supervisor.cli_source()
            self.assertEqual(runner.calls, [])

    def test_wrong_release_or_new_dependency_fails_without_command(self):
        for change in ("release", "dependency"):
            with self.subTest(change=change), tempfile.TemporaryDirectory() as temporary:
                supervisor, runner = self.synthetic_supervisor(Path(temporary))
                if change == "release":
                    supervisor.protocol["runtime_release"] = "WRONG_RELEASE"
                else:
                    Path(supervisor.protocol["runtime_release_root"], "resource_profiles.py").write_bytes(b"changed")
                with self.assertRaises(t.Stopped):
                    supervisor.cloud_call("colab_inspect_key", ["inspect-key", "--key", "SYNTHETIC_NEW"])
                self.assertEqual(runner.calls, [])

    def test_private_flags_are_rejected_and_after_command_drift_is_not_retried(self):
        with tempfile.TemporaryDirectory() as temporary:
            supervisor, runner = self.synthetic_supervisor(Path(temporary))
            with self.assertRaisesRegex(t.Stopped, "unregistered_colab_command_branch"):
                supervisor.cloud_call("colab_submit", ["submit", "--private-input-context=/unregistered"])
            self.assertEqual(runner.calls, [])
            path = Path(supervisor.protocol["colab_cli"])
            runner.after = lambda: path.write_bytes(path.read_bytes() + b"# changed\n")
            with self.assertRaisesRegex(t.Stopped, "bootstrap_wrapper_hash_mismatch"):
                supervisor.cloud_call("colab_inspect_key", ["inspect-key", "--key", "SYNTHETIC_NEW"])
            self.assertEqual(len(runner.calls), 1)

    def predecessor(self, local_commands=0, original_keys=None):
        stopped = {"status": "stopped", "run_id": "SYNTHETIC_PRIOR",
                   "reason": "installed_dispatcher_differs_from_reviewed_contract",
                   "original_identity": {}, "original_keys": original_keys or [],
                   "last_command_receipt": None,
                   "cost": {"local_commands": local_commands, "known_successful_cloud_jobs": 0}}
        data = [{"run_id": "SYNTHETIC_PRIOR", "transport_freeze_sha256": "b" * 64,
                 "scientific_freeze_sha256": t.SCIENCE_SHA}, {}, stopped]
        previous, lines = None, []
        for index, kind in enumerate(("supervisor_started", "initial_deployment_attached", "session_stopped")):
            raw = t.canonical({"sequence": index, "kind": kind, "data": data[index],
                               "previous_sha256": previous})
            lines.append(raw)
            previous = t.sha(raw)
        stop_raw = t.canonical({**stopped, "last_ledger_event_sha256": previous})
        ledger_raw = b"".join(lines)
        pin = {"run_id": "SYNTHETIC_PRIOR", "transport_freeze_sha256": "b" * 64,
               "stop_sha256": t.sha(stop_raw), "ledger_sha256": t.sha(ledger_raw)}
        return stop_raw, ledger_raw, pin

    def test_predecessor_hash_chain_and_zero_execution_are_required(self):
        stop_raw, ledger_raw, pin = self.predecessor()
        self.assertEqual(t.verify_zero_command_predecessor(stop_raw, ledger_raw, pin)["local_commands"], 0)
        for cost, keys in ((1, []), (0, ["ORIGINAL_UNKNOWN_KEY"])):
            with self.subTest(cost=cost, keys=keys), self.assertRaisesRegex(t.Stopped, "absence_not_proven"):
                t.verify_zero_command_predecessor(*self.predecessor(cost, keys))
        with self.assertRaisesRegex(t.Stopped, "hash_mismatch"):
            t.verify_zero_command_predecessor(stop_raw + b" ", ledger_raw, pin)
        altered = ledger_raw.replace(b'"sequence":1', b'"sequence":9')
        with self.assertRaisesRegex(t.Stopped, "chain_mismatch"):
            t.verify_zero_command_predecessor(stop_raw, altered, {**pin, "ledger_sha256": t.sha(altered)})


class FlowTests(unittest.TestCase):
    def test_real_controller_feedback_drives_new_alpha_not_input_solution(self):
        paths = []
        for optimum in (0.3, 0.7):
            with tempfile.TemporaryDirectory() as temporary:
                supervisor = FlowSupervisor(Path(temporary), optimum)
                self.assertEqual(supervisor.execute(), 0)
                self.assertEqual(supervisor.local_calls, supervisor.cloud_calls)
                self.assertEqual(len(supervisor.local_calls), len(supervisor.history))
                self.assertGreater(len(supervisor.history), 3)
                paths.append(supervisor.requested)
                result = json.loads((Path(temporary) / "COMPLETED.json").read_text())
                self.assertLessEqual(result["solution"]["gap_upper_diagnostic"], 1e-12)
                self.assertFalse(result["known_alpha_supplied"])
        self.assertEqual(paths[0][:4], [0.0, 1.0, 0.5, 0.25])
        self.assertEqual(paths[1][:4], [0.0, 1.0, 0.5, 0.75])

    def test_unknown_stops_original_identity_without_next_owner_or_key(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            supervisor = FlowSupervisor(root, 0.3, stop_cloud=True)
            self.assertEqual(supervisor.execute(), 2)
            stopped = json.loads((root / "STOPPED.json").read_text())
            self.assertEqual(stopped["original_identity"]["job_id"], "SYNTHETIC_ORIGINAL_JOB")
            self.assertEqual(len(supervisor.original_keys), 1)
            self.assertEqual(len(supervisor.local_calls), 1)
            self.assertEqual(len(supervisor.cloud_calls), 1)
            self.assertEqual(supervisor.requested, [0.0])
            self.assertFalse((root / "COMPLETED.json").exists())
            self.assertFalse(stopped["automatic_retry"])


if __name__ == "__main__":
    unittest.main()
