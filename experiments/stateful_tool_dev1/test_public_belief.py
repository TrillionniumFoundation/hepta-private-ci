import copy
import json
from pathlib import Path
import unittest

from .public_belief import checkpoint, restore, update
from .store import canonical


ROOT = Path(__file__).resolve().parents[2]
PUBLIC = ROOT / "qualification/cell-continuation-20261208/stateful-tool-learning-v1/admission-v1/public"


def encode(value):
    return (canonical(value)+"\n").encode()


def probe(source=1, request="fresh", token="k0", result=12, world="1", context="2", resolution="new"):
    value = json.loads((PUBLIC / "source-01.json").read_bytes())
    value.update(source_id=f"{source:064x}", world_id=world*64)
    value["context"]["context_id"] = context*64
    value["request"].update(request_id=request, arguments=dict(token=token, input=11))
    value["observation"].update(resolution=resolution, outcome=dict(status="OBSERVED", input=11, staged_value=result))
    return value


class PublicBeliefTests(unittest.TestCase):
    def test_actual_public_bodies_only_retain_all_twenty_exposures(self):
        state = checkpoint([p.read_bytes() for p in sorted(PUBLIC.glob("source-*.json"))])
        derived, context = state["derived"], state["derived"]["contexts"][0]
        self.assertEqual((derived["public_source_identities"], derived["public_body_variants"],
            derived["functional_facts"], derived["arithmetic_function_evaluations"]), (20, 20, 4, 32))
        self.assertEqual(context["compatible_bijections"], 24)
        self.assertEqual({k: context["possibilities"][k] for k in ("k0", "k1", "k2", "k3")},
            dict(k0=["increment"], k1=["decrement"], k2=["double"], k3=["negate"]))
        self.assertEqual(context["resolution_counts"], dict(new=17, replayed=1, conflicted=1, quarantined=1))
        self.assertEqual(len(derived["quarantined_requests"]), 1)

    def test_exact_copy_idempotent_but_changed_source_preserves_both_variants(self):
        a, b = probe(), probe(token="k1", request="another", result=10)
        prior = checkpoint([encode(a)])
        self.assertEqual(update(prior, [encode(a)]), prior)
        changed = update(prior, [encode(b)])
        self.assertEqual((len(changed["sources"]), changed["derived"]["public_source_identities"],
            changed["derived"]["functional_facts"]), (2, 1, 0))
        self.assertEqual(len(changed["derived"]["quarantined_requests"]), 2)

    def test_request_id_is_world_scoped_and_context_beliefs_are_separate(self):
        a, b, c = probe(), probe(source=2, world="3"), probe(source=3, context="4", result=10)
        state = checkpoint([encode(v) for v in (a, b, c)])["derived"]
        self.assertEqual((state["functional_facts"], state["quarantined_requests"]), (3, []))
        self.assertEqual([b["possibilities"]["k0"] for b in state["contexts"]], [["increment"], ["decrement"]])
        b["context"]["revision"] = "inconsistent_alias"
        b["request"]["revision"] = "inconsistent_alias"
        with self.assertRaisesRegex(ValueError, "incompatible public metadata"):
            checkpoint([encode(a), encode(b)])

    def test_replays_unknowns_and_rejected_calls_remain_exposures_without_new_facts(self):
        original, replay, unknown = probe(), probe(source=2, resolution="replayed"), probe(source=3, request="unknown")
        unknown["observation"] = dict(resolution="unresolved", outcome=dict(status="UNKNOWN", reason="missing_response"))
        state = checkpoint([encode(v) for v in (original, replay, unknown)])["derived"]
        self.assertEqual((state["public_source_identities"], state["functional_facts"]), (3, 1))
        self.assertEqual(checkpoint([encode(replay)])["derived"]["functional_facts"], 0)
        replay["observation"]["outcome"]["staged_value"] = 10
        self.assertEqual(checkpoint([encode(original), encode(replay)])["derived"]["functional_facts"], 0)

    def test_same_request_different_semantics_quarantines_all_affected_facts(self):
        a, b = probe(), probe(source=2, token="k1", result=10)
        state = checkpoint([encode(a), encode(b)])["derived"]
        self.assertEqual(state["functional_facts"], 0)
        self.assertIn("request_identity_has_different_semantics", state["quarantined_requests"][0]["reasons"])
        b["request"]["request_id"] = "different_actual_request"
        self.assertEqual(checkpoint([encode(a), encode(b)])["derived"]["functional_facts"], 2)

    def test_episode_change_does_not_evade_world_request_identity(self):
        a, b = probe(), probe(source=2)
        b["episode_id"] = "a"*64
        state = checkpoint([encode(a), encode(b)])["derived"]
        self.assertEqual(state["functional_facts"], 0)
        self.assertIn("multiple_new_resolutions_for_one_request", state["quarantined_requests"][0]["reasons"])

    def test_joint_bijection_can_be_inconsistent_with_individually_possible_facts(self):
        a, b = probe(), probe(source=2, request="different", token="k1", result=12)
        state = checkpoint([encode(a), encode(b)])["derived"]["contexts"][0]
        self.assertEqual((state["status"], state["compatible_bijections"]), ("INCONSISTENT_UNKNOWN", 0))
        self.assertTrue(all(not possible for possible in state["possibilities"].values()))

    def test_complete_restore_recomputes_and_removing_support_widens_belief(self):
        raw = [p.read_bytes() for p in sorted(PUBLIC.glob("source-*.json"))]
        state = checkpoint(raw)
        self.assertEqual(checkpoint(restore(json.loads(canonical(state)))), state)
        self.assertEqual(checkpoint(raw[1:])["derived"]["contexts"][0]["compatible_bijections"], 120)
        tampered = copy.deepcopy(state)
        tampered["derived"]["contexts"][0]["compatible_bijections"] = 1
        with self.assertRaisesRegex(ValueError, "derived state changed"):
            restore(tampered)
        tampered = copy.deepcopy(state)
        tampered["derived"]["native_authority"] = 0
        with self.assertRaises(ValueError):
            restore(tampered)
        state["private_owner_plan"] = "must never enter a checkpoint"
        with self.assertRaises(ValueError):
            restore(state)


if __name__ == "__main__":
    unittest.main()
