"""Synthetic record tests only; no test creates or operates a durable owner."""
import unittest
from dataclasses import replace
from four_modal_joint_v1 import four_contract as c
from four_modal_selection_increment_v2.selection import (
    VERSION, SCALE, Snapshot, ActionValue, Target, select, replay, encode, sha)


class Work:
    def __init__(self, fail_final=False):
        self.last, self.calls, self.fail_final = None, 0, fail_final

    def take(self, kind):
        self.check()
        self.last, self.calls = kind, self.calls + 1

    def check(self):
        if self.fail_final and self.last == "four_selection.final":
            raise TimeoutError("declared final checkpoint")


def snapshot(tail=False):
    p, slot = ((1, 0, 0, 0), 2) if tail else ((0, 0, 0, 0), 0)
    h = "1"*64
    names = ("controller", *c.KINDS)
    run = dict(run_id="synthetic", objective=h,
        initial=dict(zip(c.AXES, c.FULL_PHYSICAL_COST)),
        remaining=dict(zip(c.AXES, c.remaining(p, c.FULL_PHYSICAL_COST))),
        maximum_operations=80, used_operations=1+slot+sum(p))
    frontiers = {name: dict(run_id="synthetic", process_id=name, epoch=3,
        revision=1+slot if name == "controller" else p[c.KINDS.index(name)],
        state_digest=h) for name in names}
    binding = dict(model_generation=h, objective_digest=h,
        legal_actions_digest=h, support_digest=h, resource_profile_digest=h)
    legal = []
    for label, after in c.ndu_legal_actions(slot, p, c.FULL_PHYSICAL_COST, tail):
        legal.append(dict(action="TAIL" if label == "wait" else label,
            progress_after=list(after), quote=dict(zip(c.AXES, c.NEXT_COST[label])),
            slot_fee_ticks=c.slot_fee(p, label), tail_after=label == "wait",
            tail_remaining=35-slot if label == "wait" else 0))
    body = dict(schema=VERSION, source_profile="hepta.four-modal-ndu-joint.v1",
        run=run, frontiers=frontiers, bindings={name:dict(binding) for name in names},
        storage=dict(maximum_bytes=64*1024*1024, retained_bytes=10, snapshot_bytes=10,
            unacknowledged_emission_bytes=0, physical_database_size_is_not_retained_payload_bytes=True),
        slot=slot, progress=list(p), tail_mode=tail, model_generation=h,
        resource_digest=h, request_support_digest=h, owner_input_digest=h,
        owner_plan_digest=h, owner_readback_digest=h, legal_actions=legal)
    raw = encode(body, 65_536)
    return Snapshot(raw, sha(raw)), tuple(x["action"] for x in legal)


def target():
    return Target("1"*64, *("2"*64 for _ in range(5)), 36)


def values(labels, lower=-SCALE):
    return tuple(ActionValue(name, lower, 0, ("synthetic:"+name).encode(), "3"*64)
                 for name in labels)


class SelectionTests(unittest.TestCase):
    def test_complete_family_upper_and_stable_tie(self):
        snap, labels = snapshot()
        out = select(snap, target(), values(labels), b"synthetic evidence",
                     work=Work(), trace={})
        import json
        row = json.loads(out.raw)
        self.assertEqual(row["selected_action"], labels[0])
        self.assertEqual(row["conditional_frozen_family_gap"], SCALE)
        self.assertIsNone(row["global_policy_gap"])
        self.assertIsNone(row["physical_regret_bound"])
        self.assertTrue(row["target_matches_owner_objective"])
        self.assertEqual(row["execution_permission"], "DENY_ALL")

    def test_missing_or_reordered_action_rejected(self):
        snap, labels = snapshot()
        for rows in (values(labels[:-1]), tuple(reversed(values(labels)))):
            with self.assertRaisesRegex(ValueError, "ACTION|INTERVAL"):
                select(snap, target(), rows, b"synthetic", work=Work(), trace={})

    def test_binary64_and_boolean_are_not_p256(self):
        snap, labels = snapshot()
        for wrong in (-1.0, False):
            rows = list(values(labels))
            rows[0] = replace(rows[0], lower=wrong)
            with self.assertRaisesRegex(ValueError, "P256_LOWER"):
                select(snap, target(), tuple(rows), b"synthetic", work=Work(), trace={})

    def test_tail_is_only_frozen_wait_suffix(self):
        snap, labels = snapshot(True)
        self.assertEqual(labels, ("TAIL",))
        out = select(snap, target(), values(labels), b"synthetic", work=Work(), trace={})
        self.assertEqual(replay(out, work=Work(), trace={}), out)

    def test_final_failure_keeps_same_primary_and_provisional(self):
        snap, labels = snapshot()
        trace = {}
        with self.assertRaises(TimeoutError) as caught:
            select(snap, target(), values(labels), b"synthetic",
                   work=Work(True), trace=trace)
        self.assertIs(trace["primary"], caught.exception)
        self.assertIsNotNone(trace["provisional"])
        self.assertFalse(trace["returned"])

    def test_new_objective_requires_versioned_owner_rebinding(self):
        snap, labels = snapshot()
        with self.assertRaisesRegex(ValueError, "OBJECTIVE_REBIND_REQUIRED"):
            select(snap, replace(target(), objective_digest="4"*64), values(labels),
                   b"synthetic", work=Work(), trace={})
