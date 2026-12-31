"""Test complete validation Run definitions with mocked process/signal operations.

No native preparation, product consumer or real child is imported or executed.
These isolated lifecycle unit tests do not qualify native execution.
"""

import ast
import hashlib
import json
from pathlib import Path
import subprocess
import tempfile
import time
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, call

SOURCE = Path(__file__).resolve().parents[1] / "validate.py"


def isolated_run_type(process_api, signal_api, group_api):
    tree = ast.parse(SOURCE.read_bytes(), filename=str(SOURCE))
    names = ("require", "sha", "Run")
    definitions = [node for node in tree.body
                   if isinstance(node, (ast.FunctionDef, ast.ClassDef))
                   and node.name in names]
    if [node.name for node in definitions] != list(names):
        raise AssertionError("complete validation definitions must be present once")
    namespace = {"__file__": str(SOURCE), "Path": Path, "hashlib": hashlib,
                 "json": json, "time": time, "subprocess": process_api,
                 "signal": signal_api, "os": group_api,
                 "sys": SimpleNamespace(platform="linux"),
                 "platform": SimpleNamespace(machine=lambda: "x86_64")}
    # Use the unchanged complete source definitions, not a reconstructed method.
    exec(compile(ast.Module(body=definitions, type_ignores=[]), str(SOURCE), "exec"), namespace)
    return namespace["Run"]


class StageOwnershipTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory(prefix="hia-stage-unit-")
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.output = self.root / "output"
        self.output.mkdir()
        self.original_mask = frozenset({10})
        self.catchable_handler = lambda *_: None
        self.signals = SimpleNamespace(
            SIGINT=2, SIGTERM=15, SIGKILL=9, SIG_BLOCK=0, SIG_SETMASK=2,
            getsignal=Mock(side_effect=lambda number: self.catchable_handler if number == 2 else 0),
            pthread_sigmask=Mock(return_value=self.original_mask))
        self.process = Mock()
        self.process.pid = 43001
        self.process.returncode = 0
        self.process.wait.return_value = 0
        self.process.poll.return_value = 0
        self.processes = SimpleNamespace(Popen=Mock(return_value=self.process),
                                        run=Mock(return_value=SimpleNamespace(returncode=0)),
                                        TimeoutExpired=subprocess.TimeoutExpired)
        self.groups = SimpleNamespace(killpg=Mock(side_effect=ProcessLookupError("gone")))
        self.run = isolated_run_type(self.processes, self.signals, self.groups)(self.output)
        self.environment = {"HIA_UNIT_MARKER": "unchanged"}

    def stage(self, name="unit", wall=60):
        return self.run.stage(name, ["not-executed-unit-command"], cwd=self.root,
                              env=self.environment, wall_seconds=wall)

    def saved(self):
        return json.loads((self.output / "summary.json").read_bytes())["stages"][-1]

    def assert_saved_failure(self, primary):
        item = self.saved()
        self.assertEqual(item["status"], "failed")
        self.assertEqual(item["primary_error"], primary)
        self.assertEqual(item["error"], primary)
        return item

    def test_completed_group_records_the_exact_owned_handle_and_budget(self):
        item = self.stage()
        self.assertEqual((item["status"], item["returncode"], item["outer_owned_pid"]),
                         ("passed", 0, 43001))
        self.assertTrue(item["outer_group_absent"])
        self.process.wait.assert_called_once_with(timeout=60)
        self.groups.killpg.assert_called_once_with(43001, 0)
        invocation = self.processes.Popen.call_args
        self.assertEqual(invocation.args, (["not-executed-unit-command"],))
        self.assertTrue(invocation.kwargs["start_new_session"])
        self.assertIs(invocation.kwargs["env"], self.environment)
        self.assertEqual(self.environment, {"HIA_UNIT_MARKER": "unchanged"})
        self.assertEqual(item, self.saved())

    def test_only_callable_cancellation_handlers_are_deferred(self):
        self.stage()
        self.assertEqual(self.signals.getsignal.call_args_list, [call(2), call(15)])
        self.assertEqual(self.signals.pthread_sigmask.call_args_list,
                         [call(0, set()), call(0, {2}), call(2, self.original_mask)])
        self.processes.run.assert_not_called()

    def test_child_hook_restores_the_exact_inherited_mask(self):
        self.stage()
        hook = self.processes.Popen.call_args.kwargs["preexec_fn"]
        self.signals.pthread_sigmask.reset_mock()
        hook()
        self.signals.pthread_sigmask.assert_called_once_with(2, self.original_mask)

    def test_native_timeout_kills_once_and_reaps_for_five_seconds(self):
        primary = subprocess.TimeoutExpired("unit", 60)
        self.process.wait.side_effect = [primary, -9]
        self.groups.killpg.side_effect = None
        item = self.stage()
        self.assertTrue(item["timeout"])
        self.assertEqual((item["outer_group_kill_attempts"], item["outer_reap_attempts"]), (1, 1))
        self.groups.killpg.assert_called_once_with(43001, 9)
        self.assertEqual(self.process.wait.call_args_list, [call(timeout=60), call(timeout=5)])
        self.assert_saved_failure(f"TimeoutExpired: {primary}")

    def test_controller_timeout_has_one_cancel_interval_and_no_extra_wait(self):
        primary = subprocess.TimeoutExpired("unit", 125)
        self.process.wait.side_effect = [primary, subprocess.TimeoutExpired("cancel", 5)]
        self.process.poll.return_value = None
        self.groups.killpg.side_effect = None
        item = self.stage(wall=130)
        self.assertEqual((item["outer_cancel_attempts"], item["outer_group_kill_attempts"],
                          item["outer_reap_attempts"]), (1, 1, 1))
        self.assertEqual(self.groups.killpg.call_args_list, [call(43001, 15), call(43001, 9)])
        self.assertEqual(self.process.wait.call_args_list, [call(timeout=125), call(timeout=5)])
        self.assert_saved_failure(f"TimeoutExpired: {primary}")

    def test_exited_controller_still_cleans_its_remaining_process_group(self):
        for wall in (130, 610):
            with self.subTest(wall_seconds=wall):
                self.process.wait.reset_mock()
                self.groups.killpg.reset_mock()
                self.groups.killpg.side_effect = None
                self.stage(name=f"remaining-{wall}", wall=wall)
                item = self.assert_saved_failure(
                    "ValueError: NDU stage retained a live outer process group")
                self.assertEqual((item["outer_cancel_attempts"], item["outer_group_kill_attempts"],
                                  item["outer_reap_attempts"]), (1, 1, 1))
                self.assertEqual(self.groups.killpg.call_args_list,
                                 [call(43001, 0), call(43001, 15), call(43001, 0), call(43001, 9)])
                self.assertEqual(self.process.wait.call_args_list,
                                 [call(timeout=wall - 5), call(timeout=5)])

    def test_finished_controller_with_absent_group_needs_no_kill(self):
        primary = subprocess.TimeoutExpired("unit", 125)
        self.process.wait.side_effect = [primary, 0]

        def group(pid, number):
            if number == 0:
                raise ProcessLookupError("gone")

        self.groups.killpg.side_effect = group
        item = self.stage(wall=130)
        self.assertEqual(item["outer_group_kill_attempts"], 0)
        self.assertEqual(self.process.wait.call_args_list, [call(timeout=125), call(timeout=5)])
        self.assertNotIn(call(43001, 9), self.groups.killpg.call_args_list)
        self.assert_saved_failure(f"TimeoutExpired: {primary}")

    def test_spawn_failure_restores_mask_without_claiming_a_child(self):
        self.processes.Popen.side_effect = OSError("spawn failed")
        self.stage()
        item = self.assert_saved_failure("OSError: spawn failed")
        self.assertNotIn("outer_owned_pid", item)
        self.assertEqual((item["outer_group_kill_attempts"], item["outer_reap_attempts"]), (0, 0))
        self.groups.killpg.assert_not_called()
        self.process.wait.assert_not_called()
        self.assertEqual(self.signals.pthread_sigmask.call_args_list[-1], call(2, self.original_mask))

    def test_cancellation_at_restore_retains_cleanup_ownership(self):
        primary = KeyboardInterrupt("cancel at parent restore")
        restores = 0

        def masks(operation, values):
            nonlocal restores
            if operation == 2:
                restores += 1
                if restores == 1:
                    raise primary
            return self.original_mask

        self.signals.pthread_sigmask.side_effect = masks
        self.groups.killpg.side_effect = None
        self.process.wait.return_value = -9
        with self.assertRaises(KeyboardInterrupt) as caught:
            self.stage()
        self.assertIs(caught.exception, primary)
        self.assertEqual(restores, 2)
        item = self.assert_saved_failure("KeyboardInterrupt: cancel at parent restore")
        self.assertEqual(item["outer_owned_pid"], 43001)
        self.groups.killpg.assert_called_once_with(43001, 9)
        self.process.wait.assert_called_once_with(timeout=5)

    def test_cleanup_failures_do_not_replace_the_original_timeout(self):
        primary = subprocess.TimeoutExpired("unit", 60)
        self.process.wait.side_effect = [primary, RuntimeError("reap failed")]
        self.groups.killpg.side_effect = PermissionError("cleanup refused")
        self.stage()
        item = self.assert_saved_failure(f"TimeoutExpired: {primary}")
        self.assertEqual(item["cleanup_error"], "PermissionError: cleanup refused")
        self.assertEqual(item["reap_error"], "RuntimeError: reap failed")
        self.assertEqual(self.process.wait.call_args_list, [call(timeout=60), call(timeout=5)])

    def test_poll_failure_preserves_primary_and_durable_record(self):
        primary = subprocess.TimeoutExpired("unit", 125)
        self.process.wait.side_effect = [primary, 0]
        self.process.poll.side_effect = RuntimeError("poll failed")
        self.groups.killpg.side_effect = None
        self.stage(wall=130)
        item = self.assert_saved_failure(f"TimeoutExpired: {primary}")
        self.assertEqual(item["cleanup_secondary_error"], "RuntimeError: poll failed")
        self.assertEqual(self.process.wait.call_args_list, [call(timeout=125), call(timeout=5)])

    def test_unbounded_route_preserves_existing_run_behavior(self):
        item = self.stage(wall=None)
        self.assertEqual((item["status"], item["returncode"]), ("passed", 0))
        self.processes.run.assert_called_once()
        self.assertIs(self.processes.run.call_args.kwargs["env"], self.environment)
        self.processes.Popen.assert_not_called()
        self.signals.pthread_sigmask.assert_not_called()
        self.groups.killpg.assert_not_called()

    def test_unadmitted_deadlines_fail_before_any_process_or_signal(self):
        for wall in (True, 59, 61, 131, 611):
            with self.subTest(wall_seconds=wall):
                item = self.stage(name=f"invalid-{wall}", wall=wall)
                self.assertEqual(item["status"], "failed")
                self.assertIn("NDU outer deadline/platform differs", item["error"])
        self.processes.Popen.assert_not_called()
        self.processes.run.assert_not_called()
        self.signals.pthread_sigmask.assert_not_called()
        self.groups.killpg.assert_not_called()


if __name__ == "__main__":
    unittest.main()
