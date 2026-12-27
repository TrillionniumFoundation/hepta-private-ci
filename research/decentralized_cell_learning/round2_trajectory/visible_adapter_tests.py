"""Functional importer tests against real tool executions and tampered traces."""
import copy
import hashlib
import json
from pathlib import Path
import shlex
import subprocess
import sys
import unittest

from task_domain import build_tasks, canonical
from visible_adapter import admit, project, tool_requests

HERE = Path(__file__).resolve().parent
TOOL_SHA = hashlib.sha256((HERE / "task_tool.py").read_bytes()).hexdigest()


def executed_events(tasks):
    requests = [{"task_id": t["task_id"], "action": t["expected_action"], "values": t["values"]}
                for t in tasks]
    argument = canonical(requests).decode()
    result = subprocess.run([sys.executable, str(HERE / "task_tool.py"), argument],
                            capture_output=True, check=True, text=True)
    command = "/usr/bin/python3 task_tool.py " + shlex.quote(argument)
    event = {"type": "item.completed", "item": {"id": "real-local-functional-test",
             "type": "command_execution", "command": command,
             "aggregated_output": result.stdout, "exit_code": result.returncode,
             "status": "completed"}}
    return [project(canonical(event)), {"type": "turn.completed", "usage": {}}]


class VisibleAdapterTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tasks = build_tasks()
        cls.smoke = [t for t in cls.tasks if t["split"] == "smoke"]
        cls.events = executed_events(cls.smoke)

    def test_real_execution_all_actions_and_independent_results(self):
        result = admit(self.events, self.tasks, TOOL_SHA, "smoke")
        self.assertEqual((len(result["admitted"]), result["rejected"], result["missing_task_ids"]),
                         (8, [], []))

    def test_reasoning_and_raw_payloads_are_not_projected(self):
        for kind in ("reasoning", "analysis", "inference", "mcp_tool_call"):
            self.assertIsNone(project(canonical({"type": "item.completed", "item":
                              {"id": "excluded", "type": kind, "text": "private-marker"}})))

    def test_final_message_cannot_replace_tool_execution(self):
        events = [{"type": "item.completed", "item": {"id": "fake", "type": "agent_message",
                  "text": self.events[0]["item"]["aggregated_output"]}}, self.events[1]]
        self.assertEqual(admit(events, self.tasks, TOOL_SHA, "smoke")["admitted"], [])

    def test_each_failed_binding_blocks_the_affected_data(self):
        for field, replacement in (("status", "failed"), ("exit_code", 1),
                                   ("exit_code", False)):
            events = copy.deepcopy(self.events)
            events[0]["item"][field] = replacement
            result = admit(events, self.tasks, TOOL_SHA, "smoke")
            self.assertEqual(result["admitted"], [])
            self.assertEqual(result["rejected"][0]["reason"], "tool_did_not_complete_successfully")
        self.assertEqual(admit(self.events, self.tasks, "0" * 64, "smoke")["admitted"], [])
        self.assertEqual(admit(self.events[:-1], self.tasks, TOOL_SHA, "smoke")["admitted"], [])

    def test_wrong_action_is_rejected_even_with_correct_tool_result(self):
        tasks = copy.deepcopy(self.smoke)
        tasks[0]["expected_action"] = "range"
        events = executed_events(tasks)
        result = admit(events, self.tasks, TOOL_SHA, "smoke")
        self.assertEqual(len(result["admitted"]), 7)
        self.assertEqual(result["rejected"][0]["reason"], "wrong_selected_action")

    def test_boolean_result_and_extra_fields_do_not_pass_numeric_equality(self):
        events = copy.deepcopy(self.events)
        lines = events[0]["item"]["aggregated_output"].splitlines()
        output = json.loads(lines[0].removeprefix("HEPTA_TOOL_RESULT "))
        for mutation in ({**output, "result": True}, {**output, "extra": 1}):
            lines[0] = "HEPTA_TOOL_RESULT " + canonical(mutation).decode()
            events[0]["item"]["aggregated_output"] = "\n".join(lines) + "\n"
            result = admit(events, self.tasks, TOOL_SHA, "smoke")
            self.assertEqual(result["rejected"][0]["reason"], "tool_replay_or_source_mismatch")

    def test_duplicate_event_does_not_double_train(self):
        result = admit([self.events[0], *self.events], self.tasks, TOOL_SHA, "smoke")
        self.assertEqual((len(result["admitted"]), len(result["rejected"])), (8, 8))

    def test_shell_wrapping_is_parsed_without_execution(self):
        command = self.events[0]["item"]["command"]
        self.assertEqual(tool_requests(command), tool_requests("/bin/zsh -lc " + shlex.quote(command)))
        with self.assertRaises(ValueError):
            tool_requests(command + "; echo unexpected")
        with self.assertRaises(ValueError):
            tool_requests(command.replace("task_tool.py", "other.py"))

    def test_source_clusters_and_values_are_disjoint_across_splits(self):
        by_cluster, by_values = {}, {}
        for task in self.tasks:
            cluster, values = task["cluster_id"], tuple(task["values"])
            self.assertEqual(by_cluster.setdefault(cluster, task["split"]), task["split"])
            self.assertNotIn(values, by_values)
            by_values[values] = task["split"]


if __name__ == "__main__":
    unittest.main()
