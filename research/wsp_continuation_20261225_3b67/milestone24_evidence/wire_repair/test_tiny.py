"""Fixed hand fixtures; no real inputs or automatic execution."""
from collections import Counter
from copy import deepcopy
from fractions import Fraction as F
import gzip
import json
import struct
import unittest
import adapter
import adapter_io as aio
import adapter_join as aj
import antichain_exact as ae
import events as ev

API = Counter()
WORK = Counter()
DIRECT = Counter()


def call(function, *args, refuse=False, **kwargs):
    API["attempts"] += 1
    try:
        value = function(*args, **kwargs)
    except ValueError:
        if not refuse:
            raise
        API["expected_refusals"] += 1
        return None
    if refuse:
        raise AssertionError("EXPECTED_REFUSAL")
    API["returns"] += 1
    return value


def fwire(value):
    value = F(value)
    return {"numerator": str(value.numerator), "denominator": str(value.denominator)}


def mask(*actions):
    return tuple(a in actions for a in range(6))


def simple(posterior=0, extra_q=False):
    legal = (mask(0, 1, 2) if extra_q else mask(0, 1), mask(0, 4))
    menu = tuple(((F(1), 1),) if a == 1 or (extra_q and a == 2) else None for a in range(6))
    return {"n": 2, "ticks": (0, 1), "actions": bytes((1, 4)),
        "keys": ((0, F()), (1, F())), "masks": legal,
        "posterior": (F(), F(posterior)), "aug_edges": (menu, (None,) * 6)}


def rank_record(old, legal_q, maximum, proved=True):
    comparisons = []
    for other in legal_q:
        if other == old:
            continue
        strict = other < old
        margin = F(3) if proved else F()
        comparisons.append({"other": other, "strict_required": strict,
            "exact_center_margin": fwire(margin), "pair_error_bound": fwire(2),
            "uniform_margin_pass": proved, "componentwise_dominance_pass": False,
            "proof_basis": "uniform_rounding_margin" if proved else "not_proved", "proved": proved})
    return {"whole_domain_continuation_order_proved": proved,
        "parameter_first_word": 0, "parameter_last_word": maximum, "old_action": old,
        "legal_q": list(legal_q), "component_error_bound": fwire(1), "comparisons": comparisons,
        "RN_operations_executed": 0, "model_calls": 0, "parameter_writes": 0, "quality_evaluated": False,
        "scope": "specified two-RN program on supplied fixed u and bias words"}


def rows_for(graph, occupancy, maximum=3, rank_proved=True):
    by_physical = {}
    for k, mass in enumerate(occupancy):
        if mass:
            by_physical.setdefault(graph["keys"][k][0], []).append(k)
    rows = []
    for i, keys in sorted(by_physical.items()):
        old = graph["actions"][i]
        terminal = 0 if old in (1, 2, 3) else old
        threshold = 2 if old in (1, 2, 3) else 0
        legal_q = [a for a in (1, 2, 3) if graph["masks"][i][a]]
        components = [{"threshold_word": threshold, "last_parameter_word": maximum,
                       "threshold_predicate": True, "strict": terminal != 0,
                       "prior_predicate_false": True if threshold else None} for _a in legal_q]
        lock = rank_record(old, legal_q, maximum, rank_proved) if old in (1, 2, 3) else {
            "whole_domain_continuation_order_proved": True,
            "proof_basis": "already_terminal_and_all_Q_nonincreasing"}
        rows.append({"world": "0000", "physical_id": i, "tick": graph["ticks"][i],
            "legal": [a for a, enabled in enumerate(graph["masks"][i]) if enabled], "legal_q": legal_q, "parent_action": old,
            "terminal_action": terminal, "terminal_word": 0 if terminal == 0 else 0x3ff0000000000000,
            "fee_aliases": [{"augmented_id": k, "exact_fee": str(graph["keys"][k][1]),
                            "original_occupancy": str(occupancy[k])} for k in keys],
            "canonical_u4_record": aio.pin(b"synthetic derived U4 record"),
            "hidden_word_identity": aio.pin(bytes(392)),
            "threshold_word": threshold, "threshold_word_hex": f"{threshold:016x}",
            "components": components, "whole_domain_rank_lock": lock})
    return rows


def curve_row(left, right, mean=F(1, 100), risk=F(), calls=F(1)):
    return {"word_start": left, "word_end_exclusive": right, "mean": mean, "risk": risk, "calls": calls,
            "J": mean - risk / 4 - calls / 100, "atoms": 1}


def encode_npy(actions):
    header = repr({"descr": "|u1", "fortran_order": False, "shape": (len(actions),)}).encode("ascii")
    header += b" " * ((-(10 + len(header) + 1)) % 16) + b"\n"
    return b"\x93NUMPY\x01\x00" + struct.pack("<H", len(header)) + header + actions


class Tiny(unittest.TestCase):
    def test_three_source_graph_restoration(self):
        world = {"public": {}, "states": [{"tick": 0, "charges": 0.0}, {"tick": 1, "charges": 0.0}],
            "masks": [list(mask(0, 1)), list(mask(0, 4))],
            "raw_learned_law": {"posterior": [0.0, 0.0], "terminal_rewards": [[0.0] * 6, [0.0] * 6],
            "edges": [[[[1.0, 1, 0.0]], [], []], [[], [], []]], "probability_sum_error_max": 0.0}}
        result = call(aio.graph_from_three, gzip.compress(json.dumps(world).encode(), mtime=0),
                      b'[[0,"0"],[1,"0"]]', encode_npy(bytes((1, 4))), WORK)
        expected = simple()
        self.assertEqual({k: result[k] for k in expected}, expected)
        self.assertEqual(result["index"], {(0, F()): 0, (1, F()): 1})

    def test_fraction_and_row_wire(self):
        self.assertEqual(call(aio.rational_object, {"numerator": "3", "denominator": "4"}), F(3, 4))
        self.assertEqual(call(aio.rational_text, "3/4"), F(3, 4))
        row = rows_for(simple(), (F(1), F(1)))[0]
        raw = (json.dumps(row, sort_keys=True) + "\n").encode()
        zipped = gzip.compress(raw, mtime=0)
        manifest = {**aio.pin(zipped), "row_count": 1, "decoded_identity": aio.pin(raw)}
        self.assertEqual(call(aio.row_records, zipped, manifest, WORK), [row])
        for value in ({"numerator": "01", "denominator": "1"},
                      {"numerator": "1", "denominator": "-1"},
                      {"numerator": "2", "denominator": "4"},
                      {"numerator": 1, "denominator": "1"}):
            call(aio.rational_object, value, refuse=True)
        call(aio.rational_text, "0.5", refuse=True)
        call(aio.row_records, zipped, dict(manifest, row_count=True), WORK, refuse=True)

    def test_two_world_join_and_complete_pool(self):
        world_events = []
        for posterior in (0, 1):
            graph = simple(posterior)
            base = {(F(1 if posterior == 0 else -1), 2): F(1)}
            mu = (F(1), F(1))
            joined = call(aj.join_world, graph, mu, rows_for(graph, mu), "0000", 3, WORK)
            self.assertEqual(joined["thresholds"], {0: 2})
            out = call(ev.build_events, graph, base, mu, joined["thresholds"], joined["terminals"], 3, WORK)
            world_events.append(out)
            for word in (0, 2):
                direct, _occupancy = ae.forward(graph, {} if word == 0 else {0: 0}, DIRECT, "tiny_independent")
                self.assertEqual(direct, base if word == 0 else {(F(), 1): F(1)})
        pooled = call(ev.pool_events, tuple(world_events), 2, 3, WORK)
        baseline = {(F(-1), 2): F(1, 2), (F(1), 2): F(1, 2)}
        curve = call(ev.scan_events, pooled, 3, baseline, WORK, bits=ae.POOL_BITS)
        old = {**curve_row(0, 2, F(), F(1), F(2)), "atoms": 2}
        self.assertEqual(curve, (old, curve_row(2, 4, F(), F(), F(1))))
        selected = call(aj.select_research_interval, curve, 3, True, WORK)
        self.assertEqual(selected["parameter_word"], 2)
        self.assertEqual(selected["metrics"]["J"], F(-1, 100))
        self.assertEqual(selected["scope"], "SPECIFIED_TWO_RN_FAMILY")
        self.assertIsNone(selected["executable_candidate"])
        self.assertIsNone(selected["decision"])

    def test_all_positive_fee_aliases(self):
        graph = simple()
        graph["keys"] = ((0, F()), (1, F(1, 4)), (1, F(1, 2)))
        graph["aug_edges"] = ((None, ((F(1, 2), 1), (F(1, 2), 2)), None, None, None, None),
                              (None,) * 6, (None,) * 6)
        mu = (F(1), F(1, 2), F(1, 2))
        rows = rows_for(graph, mu)
        out = call(aj.join_world, graph, mu, rows, "0000", 3, WORK)
        self.assertEqual(out["positive_augmented_nodes"], 3)
        for kind in range(3):
            bad = deepcopy(rows)
            if kind == 0:
                bad[1]["fee_aliases"].pop()
            elif kind == 1:
                bad[1]["fee_aliases"][0]["original_occupancy"] = "1"
            else:
                bad[1]["fee_aliases"][1]["exact_fee"] = "3/4"
            call(aj.join_world, graph, mu, bad, "0000", 3, WORK, refuse=True)

    def test_zero_mass_fee_is_not_required(self):
        graph = simple()
        graph["keys"] = ((0, F()), (1, F()), (1, F(1, 2)))
        graph["aug_edges"] = ((None, ((F(1), 1), (F(), 2)), None, None, None, None),
                              (None,) * 6, (None,) * 6)
        mu = (F(1), F(1), F())
        rows = rows_for(graph, mu)
        out = call(aj.join_world, graph, mu, rows, "0000", 3, WORK)
        self.assertEqual(out["positive_augmented_nodes"], 2)
        bad = deepcopy(rows)
        bad[1]["fee_aliases"].append({"augmented_id": 2, "exact_fee": "1/2", "original_occupancy": "0"})
        call(aj.join_world, graph, mu, bad, "0000", 3, WORK, refuse=True)

    def test_legal_action_wire_refusals(self):
        graph, mu = simple(), (F(1), F(1))
        invalid = ((0, 1), [0, 1, 1], [1, 0], [-1, 0, 1],
                   [0, 1, 6], [0.0, 1], [True, True, False, False, False, False], [0, 2])
        for legal in invalid:
            rows = rows_for(graph, mu)
            rows[0]["legal"] = legal
            call(aj.join_world, graph, mu, rows, "0000", 3, WORK, refuse=True)

    def test_row_scope_refusals(self):
        graph, mu = simple(), (F(1), F(1))
        original = rows_for(graph, mu)
        for kind in range(14):
            rows = deepcopy(original)
            row = rows[0]
            if kind == 0: row["world"] = "0001"
            elif kind == 1: row["physical_id"] = True
            elif kind == 2: row["tick"] = 1
            elif kind == 3: row["legal"].append(4)
            elif kind == 4: row["legal"][0] = False
            elif kind == 5: row["legal_q"] = [True]
            elif kind == 6: row["parent_action"] = 4
            elif kind == 7: row["terminal_action"] = 5
            elif kind == 8: row["terminal_word"] = True
            elif kind == 9: row["threshold_word"] = True
            elif kind == 10: row["threshold_word_hex"] = "bad"
            elif kind == 11:
                row["threshold_word"] = 0
                row["threshold_word_hex"] = "0000000000000000"
            elif kind == 12: row["hidden_word_identity"]["bytes"] = 391
            else: row["fee_aliases"][0]["augmented_id"] = True
            call(aj.join_world, graph, mu, rows, "0000", 3, WORK, refuse=True)

    def test_threshold_component_refusals(self):
        graph, mu = simple(), (F(1), F(1))
        for kind in range(4):
            rows = rows_for(graph, mu)
            if kind == 0: rows[0]["components"] = []
            elif kind == 1: rows[0]["components"][0]["threshold_word"] = 1
            elif kind == 2: rows[0]["components"][0]["strict"] = True
            else: rows[0]["components"][0]["last_parameter_word"] = 4
            call(aj.join_world, graph, mu, rows, "0000", 3, WORK, refuse=True)

    def test_rank_record_refusals(self):
        for kind in range(5):
            old = 2 if kind == 4 else 1
            row = {"whole_domain_rank_lock": rank_record(old, [1, 2], 3, proved=kind != 4)}
            lock = row["whole_domain_rank_lock"]
            if kind == 0: lock["parameter_last_word"] = 4
            elif kind == 1: lock["comparisons"][0]["strict_required"] = 1
            elif kind == 2: lock["whole_domain_continuation_order_proved"] = False
            elif kind == 3: lock["comparisons"][0]["pair_error_bound"] = fwire(3)
            else:
                lock["whole_domain_continuation_order_proved"] = True
                lock["comparisons"][0].update(componentwise_dominance_pass=True, proved=True,
                                              proof_basis="componentwise_monotonicity")
            call(aj.inherited_rank, row, old, [1, 2], 3, WORK, refuse=True)

    def test_unproved_is_projection_only(self):
        graph, mu = simple(extra_q=True), (F(1), F(1))
        joined = call(aj.join_world, graph, mu, rows_for(graph, mu, rank_proved=False), "0000", 3, WORK)
        self.assertEqual(joined["unproved"], [{"world": "0000", "physical_id": 0}])
        selected = call(aj.select_research_interval, (curve_row(0, 4),), 3, False, WORK)
        self.assertEqual(selected["scope"], "PROJECTED_ONLY")
        self.assertFalse(selected["adoption_authorized"])
        self.assertFalse(selected["production_eligible"])
        self.assertIsNone(selected["parameter_bytes"])
        self.assertIsNone(selected["executable_candidate"])
        self.assertIsNone(selected["decision"])

    def test_tied_maximum_chooses_first_word(self):
        curve = (curve_row(0, 1), curve_row(1, 2), curve_row(2, 4))
        selected = call(aj.select_research_interval, curve, 3, True, WORK)
        self.assertEqual(selected["parameter_word"], 0)
        self.assertEqual(selected["interval_end_exclusive"], 1)
        self.assertFalse(selected["radius_constrained"])

    def test_curve_scope_refusals(self):
        for kind in range(7):
            curve, rank = [curve_row(0, 2), curve_row(2, 4)], True
            if kind == 0: curve[1]["word_start"] = 3
            elif kind == 1: curve[-1]["word_end_exclusive"] = 3
            elif kind == 2: curve[1]["word_start"] = 0
            elif kind == 3: curve[0]["word_start"] = False
            elif kind == 4: curve[0]["mean"] = 0.01
            elif kind == 5: curve[0]["J"] = F(1)
            else: rank = 1
            call(aj.select_research_interval, tuple(curve), 3, rank, WORK, refuse=True)

    def test_unbound_or_extra_input_refusals(self):
        call(aio.verify_inputs, {}, b"{}", b"{}", WORK, refuse=True)
        call(aio.verify_inputs, {"TEST.npy": b""}, b"{}", b"{}", WORK, refuse=True)
        call(aio.verify_inputs, {name: b"" for name in aio.INPUT_NAMES}, b"{}", b"not-origins", WORK, refuse=True)

    def test_incomplete_global_support_refusals(self):
        call(adapter.validate_global_join, {}, 1, 1, Counter(), Counter(), 0, set(), [], refuse=True)
        call(adapter.validate_global_join, {}, 1386, 1385, Counter(), Counter(), 0, set(), [], refuse=True)

    def test_saved_baseline_metric_wire(self):
        record = {"joint_pmf": [["1", 2, "1"]], "eta_fixed_before_any_local_selection": True,
            "metrics": {"mean": "1", "calls": "2", "hinge": "0", "eta": "-1", "risk": "-1",
                        "J": "123/100", "tail_mass_strict": "0", "tail_mass_weak": "1"}}
        value = call(adapter.decode_pooled_baseline, json.dumps(record).encode(), WORK)
        self.assertEqual(value[0], {(F(1), 2): F(1)})
        self.assertEqual(value[1]["J"], F(123, 100))
        for key, replacement in (("mean", "1.0"), ("risk", "0")):
            bad = deepcopy(record)
            bad["metrics"][key] = replacement
            call(adapter.decode_pooled_baseline, json.dumps(bad).encode(), WORK, refuse=True)


def run():
    if API or WORK or DIRECT:
        raise RuntimeError("one synthetic invocation in a fresh process")
    import io
    stream = io.StringIO()
    result = unittest.TextTestRunner(stream=stream, verbosity=2).run(
        unittest.defaultTestLoader.loadTestsFromTestCase(Tiny))
    expected = {"attempts": 72, "returns": 17, "expected_refusals": 55}
    counts_ok = dict(API) == expected and DIRECT["tiny_independent_root_pmfs"] == 4
    return {"schema": "hepta.e6.event-adapter.synthetic.v1",
        "passed": result.wasSuccessful() and result.testsRun == 15 and counts_ok,
        "methods": result.testsRun, "api": dict(API), "expected_api": expected,
        "independent_synthetic_root_forwards": DIRECT["tiny_independent_root_pmfs"],
        "work": dict(WORK), "direct_work": dict(DIRECT),
        "failures": len(result.failures), "errors": len(result.errors), "log": stream.getvalue(),
        "new_real_TRAIN_or_TEST_reads": 0, "new_models": 0, "new_RN": 0,
        "new_Core": 0, "new_native": 0, "parameter_writes": 0, "decision": None}

