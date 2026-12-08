"""Literal public-contract fixtures; no tools, workers, private worlds or new outcomes."""

from copy import deepcopy
import unittest

from .belief import checkpoint, restore
from .common import I64_MAX, PROFILE, TOOL_PROFILE, canonical
from .exposure import SCHEMA, parse


def body(index=1, token="k0", actual=12):
    return dict(schema=SCHEMA, source_id=f"{index:064x}", world_id="b"*64, episode_id="c"*64,
        context=dict(deployment_id="fixture", revision="r2", context_id="a"*64,
            tokens=[f"k{i}" for i in range(8)], profile=PROFILE),
        request=dict(profile=TOOL_PROFILE, request_id=f"probe{index}", deployment_id="fixture", revision="r2",
            operation="probe", arguments=dict(token=token, input=11)),
        observation=dict(resolution="new", outcome=dict(status="OBSERVED", input=11, staged_value=actual)),
        origin="content-bound-external-unanchored")


def raw(value):
    return (canonical(value)+"\n").encode()


class PublicV2Tests(unittest.TestCase):
    def test_stage_revision_is_required_and_exact(self):
        value = body()
        value["request"].update(operation="read", arguments=dict(object_key="a"))
        value["observation"]["outcome"] = dict(status="OBSERVED", value=13, version=0,
            stage_revision=I64_MAX, staged_value=0, staged_base=0)
        self.assertEqual(parse(raw(value)), value)
        for replacement in (True, 1.0, -1, I64_MAX+1):
            invalid = deepcopy(value)
            invalid["observation"]["outcome"]["stage_revision"] = replacement
            with self.assertRaises(ValueError):
                parse(raw(invalid))
        del value["observation"]["outcome"]["stage_revision"]
        with self.assertRaises(ValueError):
            parse(raw(value))

    def test_private_and_old_profile_rejected_at_ingress(self):
        for key in ("environment_commitment", "before_world_sha256", "native_authority", "owner_mapping", "PLAN"):
            value = body()
            value[key] = "private"
            with self.assertRaises(ValueError):
                parse(raw(value))
        value = body()
        value["schema"] = "hepta.policy-eligible-tool-exposure.v1"
        with self.assertRaises(ValueError):
            parse(raw(value))

    def test_wrong_scope_same_id_does_not_quarantine_original(self):
        original, wrong = body(), body(2)
        wrong["request"] = deepcopy(original["request"])
        wrong["request"]["revision"] = "other"
        wrong["observation"] = dict(resolution="scope_rejected", outcome=dict(
            status="REJECTED", reason="environment_identity_mismatch"))
        state = checkpoint([raw(original), raw(wrong)])["derived"]
        self.assertEqual((state["functional_facts"], state["exposure_body_variants"], state["quarantined_requests"]), (1, 2, []))
        self.assertEqual(state["contexts"][0]["resolution_counts"], dict(new=1, scope_rejected=1))

    def test_real_quarantine_and_source_collision_remove_support(self):
        original, later = body(), body(2)
        later["request"] = deepcopy(original["request"])
        later["observation"] = dict(resolution="quarantined", outcome=dict(status="REJECTED", reason="request_id_quarantined"))
        isolated = checkpoint([raw(original), raw(later)])["derived"]
        self.assertEqual((isolated["functional_facts"], len(isolated["quarantined_requests"])), (0, 1))
        later = body(actual=10)
        isolated = checkpoint([raw(original), raw(later)])["derived"]
        self.assertEqual((isolated["functional_facts"], isolated["ambiguous_source_ids"]), (0, [original["source_id"]]))

    def test_probe_replay_and_unknown_preserve_full_denominator(self):
        original, replay, unknown = body(), body(2), body(3)
        replay["request"] = deepcopy(original["request"])
        replay["observation"]["resolution"] = "replayed"
        unknown["observation"] = dict(resolution="unresolved", outcome=dict(status="UNKNOWN", reason="missing_response"))
        state = checkpoint([raw(original), raw(replay), raw(unknown)])["derived"]
        self.assertEqual((state["functional_facts"], state["exposure_body_variants"]), (1, 3))
        self.assertEqual(state["contexts"][0]["status_counts"], dict(OBSERVED=2, UNKNOWN=1))

    def test_four_facts_and_restore_are_exact(self):
        sources = [raw(body(i+1, f"k{i}", value)) for i, value in enumerate((12, 10, 22, -11))]
        saved = checkpoint(sources)
        self.assertEqual(restore(saved), sources)
        belief = saved["derived"]["contexts"][0]
        self.assertEqual((belief["compatible_bijections"], saved["derived"]["functional_facts"]), (24, 4))
        self.assertEqual(belief["possibilities"]["k2"], ["double"])
        self.assertEqual(checkpoint(sources+sources), saved)
        altered = deepcopy(saved)
        altered["derived"]["native_authority"] = 0
        with self.assertRaises(ValueError):
            restore(altered)

    def test_commit_requires_both_expected_counters(self):
        value = body()
        value["request"].update(operation="commit", arguments=dict(object_key="a", expected_version=3, expected_stage_revision=8))
        value["observation"]["outcome"] = dict(status="ACCEPTED", version=4, stage_revision=9)
        self.assertEqual(parse(raw(value)), value)
        del value["request"]["arguments"]["expected_stage_revision"]
        with self.assertRaises(ValueError):
            parse(raw(value))


if __name__ == "__main__":
    unittest.main()
