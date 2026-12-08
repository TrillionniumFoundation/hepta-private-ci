"""PRETEST synthetic boundary cases; never executes a tool or native learner."""
import copy
import itertools
import json
from pathlib import Path
import unittest

from experiments.stateful_tool_loop_v2.common import canonical, sha
from experiments.stateful_tool_loop_v2.exposure import parse
from experiments.stateful_tool_loop_v2.stage_belief import checkpoint
from experiments.stateful_tool_mapping_v1.protocol import (
    OLD_WINDOWS, PROBE_VALUES, continued_readiness, initial_view, next_fixed_probe, probe_request,
)


class FixedMappingProtocol(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # Already recorded public originals, not owner private configuration.
        path = Path(__file__).resolve().parents[2] / "codex-rs/hepta-agentd/tests/fixtures/policy_tool_exposure_v2/public-originals.json"
        capsule = json.loads(path.read_bytes())
        cls.old = [row["body_utf8"].encode() for row in capsule["entries"]]
        cls.windows = [dict(schema="hepta.public-stage-read-window.v1", public_body_sha256=list(pins))
                       for pins in sorted(OLD_WINDOWS)]
        cls.prior = checkpoint(cls.old, cls.windows)
        cls.context = initial_view(cls.prior)[2]
        cls.world, cls.episode, cls.run = sha(b"synthetic new world"), sha(b"synthetic new episode"), "mechanism_only"

    def originals(self, values):
        result = []
        for index, y in enumerate(values):
            value = copy.deepcopy(json.loads(self.old[0]))
            value.update(world_id=self.world, episode_id=self.episode,
                         source_id=sha(f"synthetic public source {index}".encode()),
                         request=probe_request(index, self.run, self.context),
                         observation=dict(resolution="new", outcome=dict(status="OBSERVED", input=11, staged_value=y)))
            result.append((canonical(value)+"\n").encode())
        return result

    def ready(self, raw, updated=None):
        if updated is None:
            updated = checkpoint(self.old+raw, self.windows)
        return continued_readiness(self.prior, raw, updated, self.run, self.world, self.episode)

    def test_all_twenty_four_synthetic_permutations_identify_by_same_fixed_three_probes(self):
        for values in itertools.permutations(PROBE_VALUES):
            raw = self.originals(values[:3])
            for index in range(3):
                request = next_fixed_probe(self.prior, raw[:index], self.run, self.world, self.episode)
                self.assertEqual(request["arguments"], dict(token=f"k{index+4}", input=11))
            result = self.ready(raw)
            expected = {f"k{index+4}": PROBE_VALUES[value] for index, value in enumerate(values)}
            self.assertEqual({k: result["complete_mapping"][k] for k in expected}, expected)
            self.assertEqual(result["square_token"], next(k for k, f in expected.items() if f == "square"))
            self.assertEqual((result["initial_value"], result["goal_value"]), (17, 289))
            self.assertEqual(result["next_required_operation"], "actual_fresh_read")
            self.assertFalse(result["native_authority"])
            with self.assertRaises(ValueError):
                next_fixed_probe(self.prior, raw, self.run, self.world, self.episode)

    def test_unknown_replay_wrong_order_and_old_source_identity_do_not_select_a_mapping(self):
        raw = self.originals((121, 5, 1))
        for changed in (raw[::-1], raw[:2], self.originals((121, 121, 1))):
            with self.assertRaises(ValueError):
                self.ready(changed)
        for field, value in (("resolution", "replayed"), ("resolution", "unresolved")):
            original = json.loads(raw[0])
            original["observation"][field] = value
            if value == "unresolved":
                original["observation"]["outcome"] = dict(status="UNKNOWN", reason="missing_response")
            changed = [(canonical(original)+"\n").encode()]+raw[1:]
            parse(changed[0])  # A valid exposure must still be refused as a function fact.
            with self.assertRaises(ValueError):
                self.ready(changed)
        for field, value in (("source_id", json.loads(self.old[0])["source_id"]),
                             ("world_id", sha(b"different world")), ("episode_id", sha(b"different episode"))):
            original = json.loads(raw[0])
            original[field] = value
            with self.assertRaises(ValueError):
                self.ready([(canonical(original)+"\n").encode()]+raw[1:])

    def test_exact_complete_child_state_is_required_and_private_fields_are_rejected(self):
        raw = self.originals((121, 5, 1))
        with self.assertRaises(ValueError):
            self.ready(raw, self.prior)
        missing = checkpoint(self.old[1:]+raw, self.windows)
        with self.assertRaises(ValueError):
            self.ready(raw, missing)
        changed = checkpoint(self.old+raw, self.windows)
        changed["derived"]["contexts"][0]["possibilities"]["k4"] = ["add_seven"]
        with self.assertRaises(ValueError):
            self.ready(raw, changed)
        original = json.loads(raw[0])
        original["private_mapping"] = dict(k4="square")
        with self.assertRaises(ValueError):
            self.ready([(canonical(original)+"\n").encode()]+raw[1:])


if __name__ == "__main__":
    unittest.main()
