"""Control-flow fixtures exercise real frozen inference, without a neural forward pass."""
import hashlib
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent), str(HERE.parent/"ascii_mask_decoder")]
from mask_fsa import ConstraintError
from constrained_controller.uncertainty_observation import step_statistics
from online_contract import PRIMARY, canonical_bytes, order
from online_flow import run_policy


class Fixture:
    def __init__(self, directory, refine=False, fail_decision=False, forged_ticket=False):
        self.directory, self.fail_decision, self.forged_ticket = directory, fail_decision, forged_ticket
        self.gate = {"token_budget": 128, "heads": {"stop": {"weights": [-0.5]+[0.0]*9},
                     "refine": {"weights": [-0.75 if refine else -0.5]+[0.0]*9}}}
        self.calls, self.decisions, self.runs, self.events, self.ticks = [], [], [], [], 0

    def clock(self):
        self.ticks += 1
        return self.ticks/10

    def generate(self, packet, policy, position, slot, action, previous, ticket):
        if action == "refine":
            assert previous == "aa b" and ticket is not None
            assert self.events[-1] == ("decision", slot)
            assert hashlib.sha256((self.directory/"DECISIONS.json").read_bytes()).hexdigest() == ticket["decisions_prefix_sha256"]
        else:
            assert previous is ticket is None
        self.calls.append((slot, policy, action))
        self.events.append((action, slot))
        ids = [1, 1, 2, 3, 151645]
        observations = [{"step_index": index, "selected_token_id": token, "support_token_ids": [token],
            "post_warper_scores": [0.0], **step_statistics([token], [0.0], token)} for index, token in enumerate(ids)]
        row = {"packet_index": packet["packet_index"], "experimental_split": "sealed_test", "policy": policy,
            "slot": slot, "record_ordinal": 2*slot+int(action == "refine"), "action": action,
            "seed": (2026122900 if action == "initial" else 2026123900)+packet["packet_index"],
            "raw_text": "aa b", "raw_text_sha256": hashlib.sha256(b"aa b").hexdigest(),
            "output_token_count": len(ids), "output_token_ids": ids, "token_observations": observations,
            "input_token_count": 10, "generation_call_wall_seconds": 0.1, "cuda_event_span_milliseconds": 1.0,
            "score_reduction_wall_seconds": 0.01, "whole_output_validation_wall_seconds": 0.01}
        index = {key: row[key] for key in ("packet_index", "experimental_split", "policy", "slot", "record_ordinal", "action")}
        index["record_artifact"] = {"decoded_sha256": hashlib.sha256(canonical_bytes(row)).hexdigest()}
        return row, index

    def commit_decision(self, decision):
        if self.fail_decision:
            raise OSError("intentional local decision persistence failure")
        self.decisions.append(decision)
        raw = canonical_bytes({"schema": "hepta.ndu.constrained-online-decisions.v1",
                               "decisions": self.decisions, "complete": False})
        with (self.directory/"DECISIONS.json").open("wb") as handle:
            handle.write(raw)
            handle.flush()
            os.fsync(handle.fileno())
        self.events.append(("decision", decision["slot"]))
        return {"slot": decision["slot"], "policy": decision["policy"], "packet_index": decision["packet_index"],
                "decision_index": len(self.decisions)-1,
                "decision_sha256": "0"*64 if self.forged_ticket else hashlib.sha256(canonical_bytes(decision)).hexdigest(),
                "decisions_prefix_sha256": hashlib.sha256(raw).hexdigest(),
                "durable_checkpoint_elapsed_task_seconds": self.clock()}

    def execute(self, index, position):
        packet = {"packet_index": index, "damaged_text": "a_ _"}
        return run_policy(packet, order(index)[position], position, self.gate, "a"*64,
                          self.generate, self.commit_decision, self.runs.append, self.clock)


class OnlineFlowTests(unittest.TestCase):
    def test_full_rotation_fresh_initials_and_exact_actual_dispatch_counts(self):
        for refine, expected in ((False, 128), (True, 160)):
            with self.subTest(refine=refine), tempfile.TemporaryDirectory() as temporary:
                fixture = Fixture(Path(temporary), refine=refine)
                for index in range(64, 96):
                    for position in range(3):
                        fixture.execute(index, position)
                self.assertEqual(len(fixture.calls), expected)
                self.assertEqual(len([row for row in fixture.calls if row[2] == "initial"]), 96)
                self.assertEqual([row["slot"] for row in fixture.decisions], list(range(96)))
                self.assertEqual(len(fixture.runs), 96)
                self.assertEqual(sum(row["actual_model_calls"] for row in fixture.runs), expected)
                self.assertTrue(all(row["output_tokens"] <= 128 for row in fixture.runs))

    def test_failed_decision_persistence_never_dispatches_refinement(self):
        with tempfile.TemporaryDirectory() as temporary:
            fixture = Fixture(Path(temporary), refine=True, fail_decision=True)
            with self.assertRaises(OSError):
                fixture.execute(66, 0)
            self.assertEqual(fixture.calls, [(6, PRIMARY, "initial")])
            self.assertEqual(fixture.runs, [])

    def test_ticket_must_bind_exact_fresh_choice_before_refine(self):
        with tempfile.TemporaryDirectory() as temporary:
            fixture = Fixture(Path(temporary), refine=True, forged_ticket=True)
            with self.assertRaises(ConstraintError):
                fixture.execute(66, 0)
            self.assertEqual(fixture.calls, [(6, PRIMARY, "initial")])
            self.assertEqual(fixture.runs, [])


if __name__ == "__main__":
    unittest.main()
