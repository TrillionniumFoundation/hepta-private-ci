"""Exact-state checks over old originals and explicit format mutants, no dispatch."""

from copy import deepcopy
import json
from pathlib import Path
import tarfile
import unittest

from .common import canonical, sha
from .stage_belief import WINDOW, checkpoint, restore, update


ROOT = Path(__file__).resolve().parents[2] / "qualification/cell-continuation-20261208/stateful-tool-loop-v2"


def original():
    raw = (ROOT / "PUBLIC-ORIGINALS-v2.json").read_bytes()
    if sha(raw) != "3441e4771820f3eb1174d2ae0e3c1631840f28d870566f64783a08996e084e88":
        raise ValueError("actual public capsule changed")
    records = [entry["body_utf8"].encode("ascii") for entry in json.loads(raw)["entries"]]
    windows = [dict(schema=WINDOW, public_body_sha256=[sha(records[i]) for i in indices])
        for indices in ((4, 5, 6), (9, 10, 11))]
    archive_path = ROOT / "execution-v1-full.tar.gz"
    if sha(archive_path.read_bytes()) != "9d9396249211f43a241eacab91981c88fd71a5e3517268a638bb78fafb69b01e":
        raise ValueError("actual complete source archive changed")
    with tarfile.open(archive_path, "r:gz") as archive:
        artifact = archive.extractfile("artifacts/ARTIFACT-14.json").read()
    if sha(artifact) != "9b80a6f6eb2e744d7b1294e5875406b13b258df171e1c7bf8d5e319d9602b262":
        raise ValueError("actual prior artifact changed")
    return records, windows, json.loads(artifact)["checkpoint"]


def raw(value):
    return (canonical(value)+"\n").encode("ascii")


class StageBeliefTests(unittest.TestCase):
    def test_actual_old_artifact_updates_two_windows_without_new_mapping_information(self):
        records, windows, prior = original()
        original_prior = canonical(prior)
        state = update(prior, records, windows)
        derived, belief = state["derived"], state["derived"]["contexts"][0]
        self.assertEqual((derived["functional_probe_facts"], derived["functional_stage_facts"],
            derived["functional_facts"], belief["identified_token_mappings"], belief["compatible_bijections"]), (4, 2, 6, 4, 24))
        self.assertEqual((state["sources"], canonical(prior)), (prior["sources"], original_prior))
        self.assertEqual(derived["rejected_stage_windows"], [])
        recovered_sources, recovered_windows = restore(json.loads(canonical(state)))
        self.assertEqual(checkpoint(recovered_sources, recovered_windows), state)
        recovered_windows[0]["public_body_sha256"][0] = "0"*64
        self.assertNotEqual(recovered_windows, state["stage_windows"])

    def test_valid_format_contradiction_is_retained_and_empty_hypotheses_survive_restore(self):
        records, windows, prior = original()
        contradiction = json.loads(records[0])
        contradiction["source_id"] = sha(b"format-contradiction-source")
        contradiction["request"]["request_id"] = "contradiction_probe"
        contradiction["observation"]["outcome"]["staged_value"] = 999
        added = raw(contradiction)
        state = update(update(prior, records, windows), records+[added], windows)
        self.assertIn(added.decode("ascii"), state["sources"])
        belief = state["derived"]["contexts"][0]
        self.assertEqual((state["derived"]["status"], belief["compatible_bijections"], len(belief["support"])),
            ("INCONSISTENT_UNKNOWN", 0, 7))
        self.assertEqual(state["derived"]["failed_contexts"], [dict(context_id=belief["context"]["context_id"],
            revision=belief["context"]["revision"])])
        self.assertEqual(checkpoint(*restore(state)), state)

    def test_new_context_revision_cannot_merge_token_facts_or_relabel_an_existing_context(self):
        records, windows, prior = original()
        other = json.loads(records[0])
        other["source_id"] = sha(b"new-revision-source")
        other["world_id"] = sha(b"new-revision-world")
        other["episode_id"] = sha(b"new-revision-episode")
        other["context"].update(context_id=sha(b"new-context"), revision="next_revision")
        other["request"].update(request_id="new_revision_probe", revision="next_revision")
        other["observation"]["outcome"]["staged_value"] = 22
        state = update(prior, records+[raw(other)], windows)
        beliefs = {b["context"]["revision"]: b for b in state["derived"]["contexts"]}
        self.assertEqual(beliefs["next_revision"]["possibilities"]["k0"], ["double"])
        self.assertEqual(beliefs["loop_revision_v2"]["possibilities"]["k0"], ["increment"])
        other["context"]["context_id"] = json.loads(records[0])["context"]["context_id"]
        with self.assertRaises(ValueError):
            update(prior, records+[raw(other)], windows)

    def test_full_sources_and_windows_are_required_and_append_does_not_hide_withdrawal(self):
        records, windows, prior = original()
        state = update(prior, records, windows)
        with self.assertRaises(ValueError):
            update(state, records[:-1], windows)
        with self.assertRaises(ValueError):
            update(state, records, windows[:1])
        with self.assertRaises(ValueError):
            checkpoint(records[:4]+records[5:], windows)
        tampered = deepcopy(state)
        tampered["derived"]["contexts"][0]["compatible_bijections"] = 1
        with self.assertRaises(ValueError):
            restore(tampered)

    def test_conflicted_source_is_preserved_but_cannot_supply_stage_credit(self):
        records, windows, _ = original()
        conflict = json.loads(records[5])
        conflict["request"]["arguments"]["token"] = "k3"
        state = checkpoint(records+[raw(conflict)], windows)
        self.assertEqual(len(state["sources"]), 15)
        self.assertEqual(state["derived"]["functional_stage_facts"], 1)
        self.assertEqual(state["derived"]["rejected_stage_windows"][0]["reason"], "source_or_request_quarantined")
        self.assertEqual(checkpoint(*restore(state)), state)

    def test_wrong_window_is_recorded_without_intersecting_belief(self):
        records, windows, _ = original()
        wrong = dict(schema=WINDOW, public_body_sha256=[sha(records[i]) for i in (4, 5, 8)])
        state = checkpoint(records, [wrong, windows[1]])
        self.assertEqual((state["derived"]["stage_window_records"], state["derived"]["functional_stage_facts"],
            len(state["derived"]["rejected_stage_windows"])), (2, 1, 1))
        with self.assertRaises(ValueError):
            checkpoint(records, [windows[0], windows[0]])


if __name__ == "__main__":
    unittest.main()
