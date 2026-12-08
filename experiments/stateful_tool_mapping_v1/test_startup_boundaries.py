"""PRETEST pure data boundaries. No native process, probe, fit or owner call."""
import json
from pathlib import Path
import unittest
from experiments.stateful_tool_loop_v2.common import canonical, sha
from .controller_child import execute
from .controller_identity import identity
from .protocol import OLD_PINS
from .startup import control_request
from .startup_io import remap_continuation

FIXTURE = Path(__file__).resolve().parents[2] / "codex-rs/hepta-agentd/tests/fixtures/policy_tool_state_process/artifact-worker-02.json"


class DataBoundaries(unittest.TestCase):
    def setUp(self):
        self.artifact = json.loads(FIXTURE.read_bytes())
        self.frozen = identity()
        # An explicitly authored parser fixture, not a native original.
        self.artifact["identity"] = self.frozen["producer"]
        self.raw = (canonical(self.artifact)+"\n").encode("ascii")
        self.prepared = dict(run_id="parser_test", frozen=dict(controller=self.frozen), world_id="a"*64, episode_id="b"*64)

    def invoke(self, value):
        raw = (canonical(value)+"\n").encode("ascii")
        return execute(raw, sha(raw))

    def test_empty_first_prefix_returns_only_fixed_public_probe(self):
        request = control_request(self.prepared, self.raw, [], "next_probe")
        returned = self.invoke(request)
        self.assertEqual(returned["actual_probe_read_manifest"], [])
        self.assertEqual(returned["answer"]["arguments"], dict(token="k4", input=11))
        self.assertEqual(returned["answer"]["request_id"], "parser_test_probe_1")
        self.assertFalse(returned["native_authority"])

    def test_private_extra_and_mutated_complete_bytes_refuse(self):
        request = control_request(self.prepared, self.raw, [], "next_probe")
        with self.assertRaises(ValueError):
            self.invoke(dict(request, private_owner_mapping={"k4": "square"}))
        with self.assertRaises(ValueError):
            self.invoke(dict(request, prior_artifact_utf8=request["prior_artifact_utf8"]+" "))
        with self.assertRaises(ValueError):
            self.invoke(dict(request, continued_artifact_utf8=request["prior_artifact_utf8"], continued_artifact_sha256=sha(self.raw)))

    def test_early_ready_cannot_replace_native_continuation(self):
        request = control_request(self.prepared, self.raw, [], "continued_ready", self.raw)
        with self.assertRaises(ValueError):
            self.invoke(request)

    def test_remap_keeps_complete_prior_order_and_original_private_intents(self):
        old = [dict(path=f"/original/{i}.json", sha256=digest) for i, digest in enumerate(OLD_PINS)]
        attempts = [dict(path=f"/original/attempt{i}.json", sha256=str(i)*64) for i in range(3)]
        windows = [dict(sources=list(indices), attempts=attempts, plan_sha256="d"*64) for indices in ((4, 5, 6), (9, 10, 11))]
        base = dict(task=dict(operation_id="old", host_config=dict(path="/host.json", sha256="e"*64), sources=old, windows=windows), batch_sizes=[14])
        added = [dict(path=f"/new/{i}.json", sha256=hex(i+10)[2:]*64) for i in range(3)]
        task = remap_continuation(base, self.artifact, added, "parser_test", "f"*64)
        self.assertEqual([ref["sha256"] for ref in task["task"]["sources"][:14]],
                         [sha(text.encode("ascii")) for text in self.artifact["checkpoint"]["sources"]])
        self.assertEqual(task["task"]["sources"][14:], added)
        for before, after in zip(windows, task["task"]["windows"], strict=True):
            self.assertEqual(after["attempts"], before["attempts"])
            self.assertEqual([task["task"]["sources"][i]["sha256"] for i in after["sources"]],
                             [old[i]["sha256"] for i in before["sources"]])


if __name__ == "__main__":
    unittest.main()
