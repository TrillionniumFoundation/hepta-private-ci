from fractions import Fraction
from itertools import product
from pathlib import Path
import tempfile
import unittest

from .component_types import Budget, CellError, Partition, digest
from .deterministic import ExactRetriever
from .lifecycle import CellOwner
from .numeric_choice import MeasurementDomain, MeasurementInterval, REQUEST_SCHEMA
from .priced_choice import PricedIntervalChoiceCell, ReadPrice, ValuePrior


class PricedChoiceTests(unittest.TestCase):
    def setUp(self):
        self.domain = MeasurementDomain(
            digest("observations"), "temperature", "tenths_celsius", 10
        )
        self.bundle = digest("price-aware")
        self.input_source = digest("training only")

    def cell(self, points=(), price=(1, 5), stop="map"):
        return PricedIntervalChoiceCell(
            self.domain,
            self.bundle,
            ValuePrior(self.domain, self.input_source, points),
            ReadPrice(*price),
            stop,
        )

    def request(self, a, x, b, lo, hi, direction="higher"):
        return {
            "schema": REQUEST_SCHEMA,
            "direction": direction,
            "observations": [
                MeasurementInterval(a, x, x).record(self.domain),
                MeasurementInterval(b, lo, hi).record(self.domain),
            ],
        }

    def test_expected_utilities_of_all_three_actions(self):
        supports = ((), ((-2, 3), (0, 7), (2, 2)), ((0, 2), (1, 5)))
        for pts, (num, den), direction, (first, second), stop in product(
            supports,
            ((0, 1), (1, 5), (1, 2), (1, 1)),
            ("higher", "lower"),
            (("a", "b"), ("b", "a")),
            ("midpoint", "map"),
        ):
            cell = self.cell(pts, (num, den), stop)
            for lo in range(-2, 2):
                for hi in range(lo + 1, 3):
                    for x in range(-2, 3):
                        req = self.request(first, x, second, lo, hi, direction)
                        dec = cell.decide(req)
                        weighted = [(v, w) for v, w in pts if lo <= v <= hi] or [
                            (v, 1) for v in range(lo, hi + 1)
                        ]

                        def winner(y):
                            if y == x:
                                return min(first, second)
                            return (
                                first if (x > y) == (direction == "higher") else second
                            )

                        total = sum(w for _, w in weighted)
                        mass = {
                            k: sum(w for v, w in weighted if winner(v) == k)
                            for k in (first, second)
                        }
                        canonical = 2 * x == lo + hi
                        mid = (
                            min(first, second)
                            if canonical
                            else (
                                first
                                if (2 * x > lo + hi) == (direction == "higher")
                                else second
                            )
                        )
                        expected_stop = (
                            min(mass, key=lambda k: (-mass[k], k))
                            if stop == "map"
                            else mid
                        )
                        # Certain order over the whole interval always agrees with every supported realization.
                        if dec["support_mode"] == "order_proven":
                            expected_stop = winner(lo)
                        self.assertEqual(dec["stop_object_id"], expected_stop)
                        stop_value = Fraction(mass[expected_stop], total)
                        query_value = 1 - Fraction(num, den)
                        wants_query = query_value > stop_value
                        self.assertEqual(
                            dec["action"], "read_exact" if wants_query else "select"
                        )
                        self.assertEqual(
                            dec["object_id"], second if wants_query else expected_stop
                        )
                        self.assertEqual(
                            Fraction(dec["gain_numerator"], dec["gain_denominator"]),
                            1 - stop_value,
                        )
                        req["observations"].reverse()
                        self.assertEqual(cell.decide(req), dec)

    def test_nonzero_prior_can_change_stopping_object_without_read(self):
        req = self.request("a", 4, "b", 0, 10)
        map_result = self.cell(((0, 9), (10, 1))).decide(req)
        mid_result = self.cell(((0, 9), (10, 1)), stop="midpoint").decide(req)
        self.assertEqual(
            (map_result["action"], map_result["object_id"]), ("select", "a")
        )
        self.assertEqual(
            (mid_result["action"], mid_result["object_id"]), ("read_exact", "b")
        )

    def test_rebuilt_extreme_weight_prior_keeps_legacy_identity_and_cost(self):
        from dataclasses import asdict
        from .numeric_choice import MAX_MAGNITUDE

        m = MAX_MAGNITUDE
        points = ((-m, 10**9), (-m + 1, 10**9 - 1), (m - 1, 1), (m, 10**9))
        original = self.cell(points)
        for _ in range(3):
            rebuilt = self.cell(tuple((tick, weight) for tick, weight in points))
            self.assertEqual(original.identity, rebuilt.identity)
            self.assertEqual(
                rebuilt.prior.identity_digest,
                digest(
                    [self.domain.record(), self.input_source, [list(v) for v in points]]
                ),
            )
            self.assertEqual(
                set(asdict(rebuilt.prior)),
                {"domain", "source_digest", "points", "identity_digest"},
            )
            req = self.request("a", -m + 1, "b", -m, m)
            response = rebuilt.step(req, {"calls": 0}, {})
            self.assertEqual(response.work_units, len(points) + 2)
            self.assertEqual(
                (
                    response.output["gain_numerator"],
                    response.output["gain_denominator"],
                ),
                (1_000_000_001, 3_000_000_000),
            )

    def test_single_read_and_domain_constraint(self):
        req = self.request("a", 4, "b", 0, 10)
        req["observations"][0]["lower"] = 3
        with self.assertRaises(CellError):
            self.cell().decide(req)
        req = self.request("a", 4, "b", 0, 10)
        req["observations"][0]["domain"]["scale"] = 1
        with self.assertRaises(CellError):
            self.cell().decide(req)
        other = MeasurementDomain(
            digest("another"), "temperature", "tenths_celsius", 10
        )
        with self.assertRaises(CellError):
            PricedIntervalChoiceCell(
                self.domain,
                self.bundle,
                ValuePrior(other, self.input_source, ()),
                ReadPrice(1, 5),
            )

    def test_price_prior_and_binding(self):
        for q in ((0, 0), (-1, 5), (6, 5), (2, 10), (True, 5), (1, 1.0)):
            with self.assertRaises(CellError):
                ReadPrice(*q)
        for pts in (
            [(1, 2)],
            ((1, 0),),
            ((2, 1), (1, 1)),
            ((0, 1), (0, 4)),
            ((True, 2),),
        ):
            with self.assertRaises(CellError):
                ValuePrior(self.domain, self.input_source, pts)
        base = self.cell().identity
        self.assertNotEqual(base, self.cell(((0, 1),)).identity)
        self.assertNotEqual(base, self.cell(price=(1, 4)).identity)
        self.assertNotEqual(base, self.cell(stop="midpoint").identity)

    def test_exact_boundary_ties_stop(self):
        req = self.request("a", 4, "b", 0, 10)
        result = self.cell(((0, 4), (10, 1))).decide(req)
        self.assertEqual(
            (result["action"], result["gain_numerator"], result["gain_denominator"]),
            ("select", 1, 5),
        )

    def test_existing_owner_keeps_budget_and_independent_read_view(self):
        cell = self.cell()
        req = self.request("a", 4, "b", 0, 10)
        reader = ExactRetriever({"a": 4, "b": 8}, digest("private view"))
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "owner.sqlite"
            o = CellOwner(path)
            p = Partition("p", "a", "cost", "r")
            limited = Partition("p", "a", "bounded", "r")
            rp = Partition("p", "a", "read", "r")
            try:
                o.create(p, cell)
                o.create(limited, cell, budget=Budget(max_work_units=1))
                o.create(rp, reader, retrieval_view={"keys": ["a"]})
                receipt = o.step(p, cell, "select", req)
                self.assertEqual(
                    (
                        receipt["status"],
                        receipt["state_applied"],
                        receipt["output"]["action"],
                    ),
                    ("committed", True, "read_exact"),
                )
                failed = o.step(limited, cell, "limited", req)
                self.assertEqual(
                    (failed["status"], failed["state_applied"]),
                    ("budget_exceeded", False),
                )
                denied = o.step(
                    rp, reader, "lookup", {"key": receipt["output"]["object_id"]}
                )
                self.assertEqual(denied["output"], {"found": False, "value": None})
            finally:
                o.close()
            o = CellOwner(path)
            try:
                self.assertEqual(o.step(p, self.cell(), "select", req), receipt)
            finally:
                o.close()

    def test_planned_owner_routes_priced_ctrl_into_pinned_read_and_selection(self):
        from .deterministic import NumericAlgorithm
        from .population import CellSpec, PopulationPlan

        cell = self.cell()
        lookup = ExactRetriever({"a": 4, "b": 8}, digest("test observed records"))
        objects = {"decision": cell, "lookup": lookup}
        specs = [
            CellSpec(
                "decision",
                "CTRL",
                "deterministic",
                "numerical",
                cell.identity.digest,
                "fixture",
            ),
            CellSpec(
                "lookup",
                "ACT",
                "deterministic",
                "retrieval",
                lookup.identity.digest,
                "fixture",
            ),
        ]
        for role in ("PERC", "MEM", "PRED", "VERIFY", "LEARN"):
            unused = NumericAlgorithm("dot", digest(["required declaration", role]))
            specs.append(
                CellSpec(
                    role.lower(),
                    role,
                    "deterministic",
                    "numerical",
                    unused.identity.digest,
                    "fixture",
                )
            )
        plan = PopulationPlan("principal", "agent", tuple(specs), max_plastic_cells=0)
        parts = {k: Partition("principal", "agent", k, "demo") for k in objects}
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "planned.sqlite"
            o = CellOwner(path, population=plan)
            req = self.request("a", 4, "b", 0, 10)
            try:
                o.create(parts["decision"], cell)
                o.create(parts["lookup"], lookup, retrieval_view={"keys": ["a", "b"]})
                d = o.step(parts["decision"], cell, "first", req)
                self.assertEqual(
                    (
                        d["status"],
                        d["state_applied"],
                        d["population"]["lineage"],
                        d["output"]["action"],
                    ),
                    ("committed", True, "CTRL", "read_exact"),
                )
                k = d["output"]["object_id"]
                got = o.step(parts["lookup"], lookup, "lookup", {"key": k})
                self.assertEqual(
                    (got["population"]["lineage"], got["output"]),
                    ("ACT", {"found": True, "value": 8}),
                )
                exact = self.request(
                    "a", 4, k, got["output"]["value"], got["output"]["value"]
                )
                fin = o.step(parts["decision"], cell, "resolved", exact)
                self.assertEqual(
                    (fin["output"]["action"], fin["output"]["object_id"]),
                    ("select", "b"),
                )
            finally:
                o.close()
            reopened = CellOwner(path)
            try:
                self.assertEqual(reopened.population_plan, plan)
                self.assertEqual(
                    reopened.step(parts["decision"], self.cell(), "first", req), d
                )
                self.assertEqual(
                    reopened.step(parts["decision"], self.cell(), "resolved", exact),
                    fin,
                )
            finally:
                reopened.close()
