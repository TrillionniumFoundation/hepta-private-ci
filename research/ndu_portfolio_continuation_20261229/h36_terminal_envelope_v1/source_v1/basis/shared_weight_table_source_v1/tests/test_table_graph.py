"""Eight ordinary methods. One paid N1 fixture; no public owner/model entry."""
import json
import unittest
from dataclasses import asdict, replace
from time import monotonic_ns

from finite_census_interval_v2 import interval_fixed as f
from four_modal_joint_v1 import four_contract as old
from h36_p256_fixed_family_v1.inherited_work import Work, BudgetStop, OptimizationDeadline
from h36_p256_full_graph_v1 import admission, policy
from h36_p256_full_graph_v1.contract import Edge, Node
from h36_p256_table_graph_v1 import grid, query, numeric, policy_records, records
from h36_p256_table_graph_v1.meter import Meter


def fresh(work=None, p=None):
    p = {} if p is None else p
    work = Work(3000000, monotonic_ns()+15000000000) if work is None else work
    return Meter(work, p, ())


def diamond(m):
    progress = ((32, 1, 1, 0), (32, 2, 1, 0),
                (32, 1, 2, 0), (32, 2, 2, 0))
    links = ((("image.readout", 1), ("speech.readout", 2)),
             (("speech.readout", 3),), (("image.readout", 3),), ())
    nodes = tuple(Node(i, sum(p), p, 0 if i == 3 else -4*old.SCALE,
        old.slot_fee(p, "wait"), tuple(Edge(label, child, old.slot_fee(p, label))
                                    for label, child in links[i]))
                  for i, p in enumerate(progress))
    admission.gate_ticks(nodes, m)
    return admission.convert(nodes, m)


def observe(label, m):
    pending = m.p.get("query_pending")
    local = None if pending is None else dict(
        rhs=asdict(pending["rhs"]) if type(pending["rhs"]) is f.Interval else None,
        endpoints=pending["endpoints"],
        value=asdict(pending["value"]) if pending["value"] is not None else None,
        local_returned=pending["local_returned"],
        outer_completed=pending["outer_completed"])
    values = m.p.get("numeric_provisional")
    saved = dict(label=label, work=m.work.snapshot(), query_pending=local,
        queries=[[v.lo, v.hi] for v in m.p["query_values"]],
        provisional=None if values is None else [
            dict(node=v.index, bound=[v.value.lo, v.value.hi],
                 policy_raw=v.policy_raw.decode("ascii")) for v in values],
        originals=[dict(name=name, raw_hex=raw.hex())
                   for name, raw in m.p.get("originals", [])],
        primary_type=None if m.p["primary"] is None else type(m.p["primary"]).__name__)
    print("TABLE_ORDINARY_ORIGINAL "+json.dumps(saved, sort_keys=True, separators=(",", ":")),
          flush=True)


class StopAfter(Work):
    def __init__(self, p, stage):
        super().__init__(3000000, monotonic_ns()+15000000000)
        self.p, self.stage = p, stage
        self.marker = OptimizationDeadline("ordinary table late checkpoint")

    def check(self):
        super().check()
        last = self.p.get("last_operation") or {}
        ready = (self.p.get("numeric_provisional") is not None if self.stage == "graph"
                 else last.get("kind") == "table_query" and last.get("returned") is True)
        if ready:
            self.expired = True
            raise self.marker


class SharedTableTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        work = Work(3000000, monotonic_ns()+15000000000)
        work.take("earlier.offline.audit", 19)
        cls.fixture = fresh(work)
        admission.profile(cls.fixture)
        try:
            cls.table = grid.build_grid(1, "1"*64, cls.fixture)
        finally:
            build = cls.fixture.p.get("grid_build", {})
            calls = []
            for row in build.get("calls", []):
                calls.append(dict(grid_index=row["grid_index"], rhs_raw=row["rhs_raw"],
                    input=None if row["input"] is None else asdict(row["input"]),
                    solution=None if row["solution"] is None else asdict(row["solution"]),
                    before=row["before"], after=row["after"], delta=row["delta"],
                    local_returned=row["local_returned"], outer_completed=row["outer_completed"],
                    primary=None if row["primary"] is None else dict(
                        type=type(row["primary"]).__name__, text=str(row["primary"])),
                    secondary=[dict(type=type(e).__name__, text=str(e)) for e, _ in row["secondary"]]))
            print("TABLE_N1_H1_ORIGINALS "+json.dumps(dict(calls=calls,
                calls_raw_hex=None if build.get("calls_raw") is None else build["calls_raw"].hex(),
                table=None if build.get("provisional") is None else
                    json.loads(build["provisional"].raw),
                work=cls.fixture.work.snapshot()), sort_keys=True, separators=(",", ":")),
                flush=True)

    def attach(self, m):
        m.p["grid"], m.p["scope_digest"] = self.table, "2"*64
        return m

    def test_original_h1_nodes_are_retained_and_charged(self):
        build = self.fixture.p["grid_build"]
        self.assertEqual((build["solve_attempts"], build["solve_returns"]), (2, 2))
        self.assertEqual(self.fixture.work.by_kind["h36_p256.original_tree_slot"], 2*200064)
        self.assertEqual(self.fixture.work.by_kind["h36_p256.slot_record"], 2*256)
        self.assertEqual(self.fixture.work.by_kind["earlier.offline.audit"], 19)
        self.assertEqual(len(json.loads(build["calls_raw"])["calls"]), 2)
        for row in build["calls"]:
            self.assertIsNone(row["primary"])
            self.assertTrue(row["local_returned"] and row["outer_completed"])
            self.assertEqual(row["solution"].policy, (0, None))
            self.assertEqual(row["delta"]["tree.solves"], 1)
            self.assertEqual(row["delta"]["tree.risk_point_calls"], 2)
            self.assertLessEqual(len(row["raw"]), 6144)

    def test_exact_endpoints_and_both_shift_remainders(self):
        m = self.attach(fresh())
        left = query.enclose(f.point(-129*f.SCALE//32), self.table, m)
        right = query.enclose(f.ZERO, self.table, m)
        self.assertEqual(left.lo, self.table.lower[0])
        self.assertGreaterEqual(left.hi, self.table.upper[0])
        self.assertEqual(right.lo, self.table.lower[-1])
        self.assertEqual(right.hi, 0)
        k = self.table.shift
        for z, expected in ((0, (0, False)), (129 << k, (1, False)),
            ((129 << k)+1, (1, True)), (1 << k, (0, True)), ((1 << k)-1, (0, True))):
            self.assertEqual(query.divide129(z, k), expected)
        observe("endpoints-and-two-remainders", m)

    def test_real_tail_slots_and_zero_remaining(self):
        m = self.attach(fresh())
        admission.profile(m)
        t = numeric.affine.tables(m)
        node = Node(0, 0, (0, 0, 0, 0), -old.SCALE, 0, (),
                    f.point(-f.SCALE), f.ZERO)
        short = numeric.tail(node, 34, t, self.table, m)
        self.assertEqual((short.wait_slots, len(m.p["query_values"])), (2, 2))
        self.assertGreater(short.value.lo, node.terminal.lo)
        done = numeric.tail(node, 36, t, self.table, m)
        self.assertIs(done.value, node.terminal)
        self.assertEqual(len(m.p["query_values"]), 2)
        with self.assertRaises(ValueError):
            numeric.tail(node, True, t, self.table, m)
        observe("real-two-waits-and-zero-remaining", m)

    def test_shared_dag_policy_and_complete_query_originals(self):
        m = self.attach(fresh())
        admission.profile(m)
        nodes = diamond(m)
        values = numeric.sweep(nodes, "2"*64, self.table, m)
        self.assertEqual((m.p["nodes_completed"], m.p["service_actions"],
                          m.p["tail_actions"], len(m.p["query_values"])), (4, 4, 3, 8))
        self.assertEqual(values[1].actions[0].child_version, values[3].policy_version)
        self.assertEqual(values[2].actions[0].child_version, values[3].policy_version)
        for value in values:
            if value.selected is not None:
                chosen = max(range(len(value.actions)), key=lambda i:value.actions[i].value.lo)
                self.assertEqual(value.selected, chosen)
                self.assertEqual(value.value.lo, value.actions[chosen].value.lo)
        m.p.update(originals=[], original_bytes=0, pending_original=None)
        m.step("retention_metadata", 4096, lambda: None)
        records.numeric_originals(nodes, values, m)
        records.query_originals(m)
        saved = dict(m.p["originals"])
        binary = saved["query_bounds.bin"]
        actual = [(int.from_bytes(binary[i:i+33], "big", signed=True),
                   int.from_bytes(binary[i+33:i+66], "big", signed=True))
                  for i in range(0, len(binary), 66)]
        self.assertEqual(actual, [(v.lo, v.hi) for v in m.p["query_values"]])
        self.assertEqual(json.loads(saved["query_index.json"])["pair_count"], 8)
        self.assertTrue(all(row["complete"] for row in m.p["query_indices"]))
        self.assertEqual(len(records.manifest(m)), 4)
        observe("shared-dag-and-complete-raw-queries", m)

    def test_current_complete_lower_path(self):
        m = self.attach(fresh())
        admission.profile(m)
        nodes = diamond(m)
        values = numeric.sweep(nodes, "2"*64, self.table, m)
        raw = policy_records.whole_policy(values, "2"*64, m)
        self.assertEqual(len(raw), m.p["whole_policy_size"])
        ids = {n.progress:n.index for n in nodes}
        view = dict(slot=34, progress=list(nodes[0].progress), tail_mode=False,
                    run={"objective":"3"*64})
        path, path_raw = policy.current_path(nodes, values, ids, view, "4"*64, "5"*64, m)
        self.assertEqual(len(path.steps), 2)
        self.assertEqual(path.steps[0].action, values[0].actions[values[0].selected].label)
        self.assertEqual(path.steps[-1].after, nodes[3].progress)
        self.assertEqual(path.plan_digest, m.p["whole_policy_digest"])
        self.assertEqual(json.loads(path_raw)["policy"]["steps"][0]["slot"], 34)
        observe("complete-child-policy-path", m)

    def test_rejections_preserve_charges_and_no_clipped_rhs(self):
        rejected = (True, f.Interval(-129*f.SCALE//32-1, 0),
                    f.Interval(0, 1), f.Interval(-(1 << 4095), 0))
        for rhs in rejected:
            m = self.attach(fresh())
            before = m.work.units
            with self.assertRaises(ValueError):
                query.enclose(rhs, self.table, m)
            self.assertGreater(m.work.units, before)
            self.assertEqual(m.p["query_values"], [])
            self.assertFalse(m.p["query_pending"]["local_returned"])
        for n in (True, 3, 64):
            m = fresh()
            with self.assertRaises(ValueError):
                grid.build_grid(n, "1"*64, m)
            self.assertEqual(m.p["grid_build"]["calls"], [])
            self.assertEqual(m.p["grid_build"]["solve_attempts"], 0)
        with self.assertRaises(ValueError):
            query.divide129(1 << 517, self.table.shift)
        p = {}
        w = Work(0, monotonic_ns()+15000000000)
        with self.assertRaises(BudgetStop) as caught:
            fresh(w, p)
        self.assertIs(p["primary"], caught.exception)
        self.assertEqual(w.units, 0)
        self.assertGreater(w.attempted_units, 0)

    def test_query_late_check_retains_rhs_and_local_value(self):
        p = {}
        w = StopAfter(p, "query")
        m = self.attach(fresh(w, p))
        rhs = f.point(-f.SCALE)
        with self.assertRaises(OptimizationDeadline) as caught:
            query.enclose(rhs, self.table, m)
        self.assertIs(caught.exception, w.marker)
        self.assertIs(p["primary"], w.marker)
        self.assertIs(p["query_pending"]["rhs"], rhs)
        self.assertTrue(p["query_pending"]["local_returned"])
        self.assertFalse(p["query_pending"]["outer_completed"])
        self.assertEqual(p["query_values"], [p["query_pending"]["value"]])
        self.assertEqual((p["query_attempts"], p["query_returns"]), (1, 1))
        self.assertTrue(p["last_operation"]["returned"])
        observe("late-query-local-return", m)

    def test_graph_late_check_retains_full_provisional(self):
        p = {}
        w = StopAfter(p, "graph")
        m = self.attach(fresh(w, p))
        nodes = diamond(m)
        with self.assertRaises(OptimizationDeadline) as caught:
            numeric.sweep(nodes, "2"*64, self.table, m)
        self.assertIs(caught.exception, w.marker)
        self.assertIs(p["primary"], w.marker)
        self.assertEqual(p["nodes_completed"], 4)
        self.assertEqual(len(p["numeric_provisional"]), 4)
        self.assertEqual(len(p["query_values"]), 8)
        self.assertTrue(all(v.policy_raw for v in p["numeric_provisional"]))
        self.assertFalse(p["numeric_returned"])
        observe("late-full-dag-provisional", m)
