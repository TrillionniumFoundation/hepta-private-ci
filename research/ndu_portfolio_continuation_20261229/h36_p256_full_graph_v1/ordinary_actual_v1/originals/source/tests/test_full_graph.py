"""Eight ordinary low-level tests; no controller, model, owner or new oracle."""
import json
import unittest
from time import monotonic_ns
from dataclasses import replace

from finite_census_interval_v2 import interval_fixed as f
from causal_information_tree_v1 import tree_solver
from four_modal_joint_v1 import four_contract as old
from h36_p256_fixed_family_v1.inherited_work import Work, BudgetStop, OptimizationDeadline
from h36_p256_full_graph_v1 import admission, numeric, policy, records
from h36_p256_full_graph_v1.contract import Edge, Node
from h36_p256_full_graph_v1.meter import Meter, COSTS


def meter(limit=20000000):
    work = Work(limit, monotonic_ns() + 15000000000)
    p = {}
    return Meter(work, p, ())


def diamond():
    progress = ((32, 1, 1, 0), (32, 2, 1, 0),
                (32, 1, 2, 0), (32, 2, 2, 0))
    links = ((("image.readout", 1), ("speech.readout", 2)),
             (("speech.readout", 3),), (("image.readout", 3),), ())
    return tuple(Node(i, sum(p), p, 0 if i == 3 else -4*old.SCALE,
        old.slot_fee(p, "wait"), tuple(Edge(label, child, old.slot_fee(p, label))
                                     for label, child in links[i]))
                 for i, p in enumerate(progress))


def prepared(m):
    admission.profile(m)
    rows = diamond()
    admission.gate_ticks(rows, m)
    return admission.convert(rows, m)


class StopAfter(Work):
    def __init__(self, p, stage):
        super().__init__(20000000, monotonic_ns() + 15000000000)
        self.p, self.stage = p, stage
        self.marker = OptimizationDeadline("ordinary exact late checkpoint")

    def check(self):
        super().check()
        last = self.p.get("last_operation") or {}
        ready = (self.p.get("numeric_provisional") is not None if self.stage == "final"
                 else last.get("kind") == "div" and last.get("returned") is True)
        if ready:
            self.expired = True
            raise self.marker


class FullGraphTests(unittest.TestCase):
    def test_negative_bound_direction_and_shared_work(self):
        work = Work(20000000, monotonic_ns() + 15000000000)
        work.take("earlier.owner.audit", 19)
        m = Meter(work, {}, ())
        admission.profile(m)
        node = Node(0, 35, (32, 2, 1, 0), -old.SCALE, 0, (),
                    f.point(-f.SCALE), f.ZERO)
        t = numeric.tables(m)
        value = numeric.tail(node, 35, t, m).value
        self.assertLessEqual(value.lo*t.a_minus.lo, -f.SCALE*f.SCALE)
        self.assertGreaterEqual(value.hi*t.a_plus.lo, -f.SCALE*f.SCALE)
        self.assertLess(value.lo, value.hi)
        self.assertLess(value.hi, 0)
        self.assertEqual(m.work.by_kind["earlier.owner.audit"], 19)
        self.assertEqual((len(t.minus), len(t.plus)), (37, 37))
        self.assertEqual(t.minus[0], (f.ONE, f.ZERO))

    def test_existing_tail_uses_actual_slot_and_no_extra_zero_step(self):
        m = meter()
        admission.profile(m)
        node = Node(0, 0, (0, 0, 0, 0), -old.SCALE, 0, (),
                    f.point(-f.SCALE), f.ZERO)
        t = numeric.tables(m)
        short, long = numeric.tail(node, 34, t, m), numeric.tail(node, 0, t, m)
        done = numeric.tail(node, 36, t, m)
        self.assertEqual((short.wait_slots, long.wait_slots, done.wait_slots), (2, 36, 0))
        self.assertLess(short.raw_lower.hi, long.raw_lower.lo)
        self.assertIs(done.value, node.terminal)
        with self.assertRaises(ValueError):
            numeric.tail(node, True, t, m)

    def test_shared_dag_keeps_one_child_policy_and_original_order(self):
        m = meter()
        nodes = prepared(m)
        before = dict(tree_solver.WORK)
        values = numeric.sweep(nodes, "1"*64, m)
        self.assertEqual(tree_solver.WORK, before)
        self.assertEqual((m.p["nodes_completed"], m.p["service_actions"], m.p["tail_actions"]),
                         (4, 4, 3))
        self.assertEqual([a.label for a in values[0].actions],
                         ["image.readout", "speech.readout", "TAIL"])
        self.assertEqual(values[1].actions[0].child_version, values[3].policy_version)
        self.assertEqual(values[2].actions[0].child_version, values[3].policy_version)
        self.assertEqual(values[0].value.lo,
                         max(a.value.lo for a in values[0].actions))
        self.assertEqual(values[0].value.hi,
                         max(a.value.hi for a in values[0].actions))
        for value in values:
            if value.selected is not None:
                first = max(range(len(value.actions)), key=lambda i: value.actions[i].value.lo)
                self.assertEqual(value.selected, first)

    def test_complete_lower_path_and_policy_bytes_keep_child_versions(self):
        m = meter()
        nodes = prepared(m)
        values = numeric.sweep(nodes, "2"*64, m)
        raw = policy.whole_policy(values, "2"*64, m)
        saved = json.loads(raw)
        self.assertEqual(len(saved["nodes"]), 4)
        ids = {n.progress:n.index for n in nodes}
        view = dict(slot=34, progress=list(nodes[0].progress), tail_mode=False,
                    run={"objective":"3"*64})
        path, path_raw = policy.current_path(nodes, values, ids, view, "4"*64, "5"*64, m)
        self.assertEqual(len(path.steps), 2)
        self.assertEqual(path.steps[0].action, values[0].actions[values[0].selected].label)
        self.assertEqual(path.steps[-1].after, nodes[3].progress)
        self.assertEqual(path.terminal_ticks, 0)
        self.assertEqual(path.plan_digest, m.p["whole_policy_digest"])
        self.assertEqual(json.loads(path_raw)["policy"]["steps"][0]["slot"], 34)
        row = json.loads(records.node_bytes(nodes[0], values[0]))
        self.assertEqual(row["bound"], [values[0].value.lo, values[0].value.hi])

    def test_all_raw_fee_and_terminal_rejections_precede_numeric_work(self):
        base = diamond()
        invalid = (
            replace(base[0], terminal_ticks=-4*old.SCALE-1),
            replace(base[0], wait_ticks=True),
            replace(base[0], wait_ticks=old.SCALE//32+1),
            replace(base[0], edges=(replace(base[0].edges[0],
                                            fee_ticks=old.SCALE//32+1),)),
        )
        for node in invalid:
            with self.subTest(node=node):
                m = meter()
                admission.profile(m)
                with self.assertRaises(ValueError):
                    admission.gate_ticks((node,), m)
                self.assertFalse(set(m.p["operation_attempts"]).intersection(COSTS))
                self.assertGreater(m.work.units, 0)

    def test_zero_budget_keeps_original_exception_and_no_node_success(self):
        p = {}
        work = Work(0, monotonic_ns() + 15000000000)
        with self.assertRaises(BudgetStop) as caught:
            Meter(work, p, ())
        self.assertIs(p["primary"], caught.exception)
        self.assertNotIn("nodes_completed", p)
        self.assertFalse(p["numeric_returned"])
        self.assertEqual(work.units, 0)
        self.assertGreater(work.attempted_units, 0)

    def test_primitive_return_before_deadline_is_retained_without_delivery(self):
        p = {}
        work = StopAfter(p, "primitive")
        m = Meter(work, p, ())
        with self.assertRaises(OptimizationDeadline) as caught:
            numeric.sweep(diamond(), "7"*64, m)
        self.assertIs(caught.exception, work.marker)
        self.assertIs(p["primary"], work.marker)
        self.assertEqual(p["last_operation"]["kind"], "div")
        self.assertTrue(p["last_operation"]["returned"])
        self.assertIs(type(p["last_operation"]["value"]), f.Interval)
        self.assertFalse(p["numeric_returned"])
        self.assertGreater(work.units, 0)

    def test_final_check_keeps_full_provisional_graph_and_policy(self):
        p = {}
        work = StopAfter(p, "final")
        m = Meter(work, p, ())
        nodes = prepared(m)
        with self.assertRaises(OptimizationDeadline) as caught:
            numeric.sweep(nodes, "8"*64, m)
        self.assertIs(caught.exception, work.marker)
        self.assertIs(p["primary"], work.marker)
        self.assertEqual(p["nodes_completed"], 4)
        self.assertEqual(len(p["numeric_provisional"]), 4)
        self.assertTrue(all(v.policy_raw for v in p["numeric_provisional"]))
        self.assertFalse(p["numeric_returned"])
