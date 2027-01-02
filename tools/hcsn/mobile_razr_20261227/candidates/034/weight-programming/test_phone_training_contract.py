"""Unit fixtures are synthetic; none count as actual device episodes."""
import copy
import json
import unittest
import phone_training_contract as c

def fixture(name="train", source=None, action="click"):
    source = source or c.sha(name.encode())
    ref = {"sha256": source, "bytes": 100, "archive_member": name + "/receipt.json",
           "json_pointer": "/events/0"}
    key = [name + "-round", name + "-candidate"]
    head = c.ACTION_HEAD[action]
    x = [0.0] * 32
    x[1] = x[31] = 1.0
    features = [0.0] * 71
    features[0] = features[69] = features[70] = 1.0
    candidate = {"kind": "actual_leased_stem_numeric_candidate", "task_id": name,
        "owner_round_id": key[0], "owner_candidate_id": key[1],
        "neutral_input32": x, "features71": features, "phone_heads28": [0.0]*28,
        "state_values": 316, "state_scalar": "f64", "numeric_state_committed": False,
        "grants_input_authority": False, "committed_parent_state_sha256": "a"*64,
        "candidate_state_sha256": "b"*64, "graph_sha256": "c"*64,
        "observation_id": name + "-observation", "stem_sha256": "d"*64,
        "phone_head_sha256": "e"*64, "selected": True, "selected_head_index": head}
    targets, mask = [None]*28, [False]*28
    targets[head], mask[head] = 1.0, True
    row = {"episode_id": name, "candidate_key": key, "event_index": 0,
        "original_candidate": candidate, "source": ref, "targets28": targets,
        "target_mask28": mask, "supervision_status": c.POSITIVE,
        "positive_effect_child_index": 1}
    effect = {"action": action, "supervised_head": head, "supervised_candidate_key": key,
        "supervision_status": c.POSITIVE, "numeric_state_committed": True,
        "candidate_event_index": 0, "child_index": 1,
        "state_commit": {"kind": "verified_effect_commit", "fact": 1,
            "round_id": key[0], "candidate_id": key[1], "state_sha256": "f"*64,
            "parent_state_sha256": "a"*64, "receipt_sha256": "1"*64}}
    for k in ("dispatch", "post_observation", "effect_pointer", "child_pointer",
              "owner_dispatch_pointer", "owner_commit_pointer"):
        effect[k] = copy.deepcopy(ref)
    return {"schema": "hepta.phone.effect-labelled-episode.v1", "episode_id": name,
        "workflow_id": name + "-workflow", "model_run_id": name + "-run",
        "input_feature_abi": c.NEUTRAL_INPUT, "state_abi": c.LEASED_STATE,
        "phone_head_abi": c.PHONE_HEAD, "candidates": [row], "independent_effects": [effect]}

def policy(name="heldout"):
    return [{"episode_id": name, "candidate_key": [name+"-round", name+"-candidate"],
             "candidate_heads": [21, 22, 23], "minimum_score": 0.5,
             "minimum_margin": 0.1, "protected_heads": [0, 27]}]

def compile_pair(train, heldout, **overrides):
    a, b = c.encoded(train), c.encoded(heldout)
    authority = c.SourceAuthority(frozenset((c.sha(a), c.sha(b))), "synthetic-contract-tests-only")
    kwargs = dict(protection=[[False]*28], validation_policy=policy(heldout["episode_id"]),
                  max_stored_update_norm=0.25, authority=authority)
    kwargs.update(overrides)
    return c.compile_readout_request([a], [b], **kwargs)

class ContractTests(unittest.TestCase):
    def test_exact_existing_mapping_drops_only_intent_known(self):
        old = [0.0]*32
        old[0] = old[1] = old[31] = 1.0
        old[21], old[26] = 1.0, 0.75
        mapped = c.adapt_legacy_notally_candidate(c.LEGACY_INPUT, old)
        self.assertEqual(mapped["values"], [0.0]+old[1:])
        self.assertEqual(mapped["dropped_semantics"], ["intent_known"])
        self.assertFalse(mapped["grants_input_authority"])
        self.assertEqual(old[0], 1.0)
        c.validate_runtime_pair(c.LEGACY_INPUT, c.LEGACY_STATE, [0.5]*64)
        c.validate_runtime_pair(c.NEUTRAL_INPUT, c.LEASED_STATE, [0.5]*316)

    def test_width_does_not_make_input_or_state_interchangeable(self):
        v = [0.0]*32
        v[0] = v[1] = v[31] = 1.0
        with self.assertRaisesRegex(c.Refused, "CANDIDATE_IS_NOT_A_FACT"):
            c.validate_input(c.NEUTRAL_INPUT, v)
        with self.assertRaisesRegex(c.Refused, "EXPLICIT_LEGACY_ABI_REQUIRED"):
            c.adapt_legacy_notally_candidate(c.GENERIC_INPUT, v)
        for inputs, state, values in ((c.LEGACY_INPUT, c.LEASED_STATE, [0.5]*316),
                                     (c.NEUTRAL_INPUT, c.LEGACY_STATE, [0.5]*64),
                                     (c.GENERIC_INPUT, c.LEASED_STATE, [0.5]*316)):
            with self.subTest(inputs=inputs, state=state):
                with self.assertRaisesRegex(c.Refused, "STATE_ABI_MISMATCH"):
                    c.validate_runtime_pair(inputs, state, values)

    def test_neutral_positive_zero_and_legacy_f32(self):
        v = [0.0]*32
        v[31] = 1.0
        v[0] = -0.0
        with self.assertRaisesRegex(c.Refused, "CANDIDATE_IS_NOT_A_FACT"):
            c.validate_input(c.NEUTRAL_INPUT, v)
        v[0], v[26] = 1.0, 0.1
        with self.assertRaisesRegex(c.Refused, "LEGACY_INPUT_IS_F32"):
            c.validate_input(c.LEGACY_INPUT, v)

    def test_default_authority_rejects_synthetic_evidence(self):
        with self.assertRaisesRegex(c.Refused, "EXTRACT_NOT_EXTERNALLY_ADMITTED"):
            c.admit_episode(c.encoded(fixture()))

    def test_actual_effect_drives_label_and_expected_head(self):
        raw, report = compile_pair(fixture(), fixture("heldout", action="type"))
        request = json.loads(raw)
        self.assertEqual(request["targets"][0][21], 1.0)
        self.assertEqual(sum(request["mask"][0]), 1)
        self.assertEqual(request["validation"][0]["expected_head"], 22)
        self.assertTrue(all(v is None for i, v in enumerate(request["targets"][0]) if i != 21))
        self.assertEqual(report["authority_scope"], "synthetic-contract-tests-only")
        self.assertFalse(report["deployment_allowed"])
        self.assertFalse(report["full_recurrent_state_available"])
        self.assertEqual(set(request), {"schema", "arithmetic_profile", "original_sha256",
            "features", "targets", "mask", "training_episode_ids", "protection",
            "validation", "max_stored_update_norm"})

    def test_wrong_abi_action_state_or_unknown_labels_rejected(self):
        mutations = [
            (lambda e: e.update(input_feature_abi=c.GENERIC_INPUT), "EPISODE_ABI"),
            (lambda e: e["independent_effects"][0].update(action="type"), "ACTUAL_ACTION_HEAD_MAPPING"),
            (lambda e: e["independent_effects"][0]["state_commit"].update(parent_state_sha256="2"*64),
             "SAME_EXECUTED_STATE_AND_ACTION"),
            (lambda e: e["candidates"][0]["targets28"].__setitem__(0, 0.0), "LABELS_MUST_EQUAL_ACTUAL_EFFECTS"),
            (lambda e: e["candidates"][0]["original_candidate"].pop("committed_parent_state_sha256"),
             "ORIGINAL_PARENT_STATE_SHA"),
            (lambda e: e["candidates"][0]["original_candidate"]["neutral_input32"].__setitem__(0, 1.0),
             "CANDIDATE_IS_NOT_A_FACT"),
            (lambda e: e["independent_effects"][0].update(action="back"), "ACTUAL_ACTION_HEAD_MAPPING"),
            (lambda e: e["candidates"][0]["targets28"].__setitem__(21, True), "LABELS_MUST_EQUAL_ACTUAL_EFFECTS"),
            (lambda e: e["candidates"][0].pop("event_index"), "ORIGINAL_EVENT_INDEX"),
            (lambda e: e["candidates"][0]["original_candidate"]["neutral_input32"].__setitem__(2, 10**400),
             "INPUT32"),
        ]
        for mutate, code in mutations:
            e = fixture()
            mutate(e)
            with self.subTest(code=code):
                with self.assertRaisesRegex(c.Refused, code):
                    c.validate_episode(c.encoded(e))

    def test_no_unexecuted_positive_or_fabricated_negative(self):
        e = fixture()
        e["independent_effects"] = []
        with self.assertRaisesRegex(c.Refused, "UNEXECUTED_IS_UNKNOWN"):
            c.validate_episode(c.encoded(e))
        row = e["candidates"][0]
        row.update(supervision_status="unknown_unexecuted_candidate", positive_effect_child_index=None,
                   targets28=[None]*28, target_mask28=[False]*28)
        out = c.validate_episode(c.encoded(e))
        self.assertEqual(out["positive_coordinates"], 0)
        self.assertEqual(out["unknown_coordinates"], 28)
        row["targets28"][21] = 0.0
        with self.assertRaisesRegex(c.Refused, "LABELS_MUST_EQUAL_ACTUAL_EFFECTS"):
            c.validate_episode(c.encoded(e))

    def test_same_episode_and_relabelled_capture_not_heldout(self):
        with self.assertRaisesRegex(c.Refused, "EPISODE_REUSE_OR_RELABEL"):
            compile_pair(fixture(), fixture())
        with self.assertRaisesRegex(c.Refused, "HELDOUT_SOURCE_REUSED"):
            compile_pair(fixture(), fixture("heldout", source=c.sha(b"train")))

    def test_missing_protection_budget_and_labels_rejected(self):
        for fields, code in (({"protection": None}, "EXPLICIT_PROTECTION_MASK_REQUIRED"),
                             ({"max_stored_update_norm": None}, "EXPLICIT_STORED_F32_UPDATE_BUDGET_REQUIRED"),
                             ({"validation_policy": []}, "HELDOUT_POLICY_REQUIRED")):
            with self.subTest(code=code):
                with self.assertRaisesRegex(c.Refused, code):
                    compile_pair(fixture(), fixture("heldout"), **fields)
        e = fixture("heldout")
        e["independent_effects"] = []
        e["candidates"][0].update(supervision_status="unknown_unexecuted_candidate",
            positive_effect_child_index=None, targets28=[None]*28, target_mask28=[False]*28)
        with self.assertRaisesRegex(c.Refused, "HELDOUT_ACTUAL_EFFECT_REQUIRED"):
            compile_pair(fixture(), e)

    def test_caller_cannot_supply_expected_head(self):
        p = policy()
        p[0]["expected_head"] = 23
        with self.assertRaisesRegex(c.Refused, "EXPLICIT_HELDOUT_POLICY_FIELDS"):
            compile_pair(fixture(), fixture("heldout"), validation_policy=p)

    def test_cross_model_and_duplicate_json_rejected(self):
        e = fixture("heldout")
        e["candidates"][0]["original_candidate"]["stem_sha256"] = "3"*64
        with self.assertRaisesRegex(c.Refused, "CROSS_MODEL_SUPERVISION"):
            compile_pair(fixture(), e)
        with self.assertRaisesRegex(c.Refused, "DUPLICATE_JSON_KEY"):
            c.validate_episode(b'{"schema":1,"schema":2}')

if __name__ == "__main__":
    unittest.main(verbosity=2)

