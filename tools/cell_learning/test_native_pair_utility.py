"""Adapter controls use explicit synthetic reports; native integration is separate."""
from copy import deepcopy
from dataclasses import replace
from fractions import Fraction as F
from hashlib import sha256
import json
from pathlib import Path
import tempfile
from types import ModuleType
import unittest
from unittest.mock import patch

import native_pair_utility as adapter
from sequential_utility import Contract, CostAxis, Refusal, replay

PARENT, CANDIDATE = "a" * 64, "b" * 64


def contract(**changes):
    value = Contract(
        trial_id="adapter-wiring-control", parent_sha256=PARENT, candidate_sha256=CANDIDATE,
        population_id="operator-constructed-wiring", cost_protocol_id=adapter.COST_PROTOCOL,
        unit_kind="disjoint-batch", alpha=F(1, 20), minimum_gain=F(0), maximum_units=8,
        costs=(CostAxis("owned-cpu", "ns", F(100), F(1, 100)),
               CostAxis("owned-wall", "ns", F(100), F(1, 100))),
    )
    return replace(value, **changes)


def ratio(numerator, denominator=1):
    value = F(numerator, denominator)
    return dict(numerator=value.numerator, denominator=value.denominator)


def fixture(tag="a", parent=0, candidate=1, aliases=0):
    identities = [
        ["cluster_id", "cluster-" + tag],
        ["source_event_sha256", sha256(("event-" + tag).encode()).hexdigest()],
        ["outcome_receipt_sha256", sha256(("outcome-" + tag).encode()).hexdigest()],
    ]
    component = dict(
        component_sha256=sha256(("component-" + tag).encode()).hexdigest(),
        identities=identities,
        units=[dict(task_ids=["task-" + tag] + [f"alias-{i}" for i in range(aliases)],
                    parent_correct=bool(parent), selected_correct=bool(candidate))],
    )
    return dict(
        schema="trnm-native-head-next-use-pair-readback-v1",
        status="COMPLETED_LOCAL_PAIRED_NEXT_USE_READBACK",
        original_decision="Selection", selected_arm="candidate",
        parent_head_digest=PARENT, selected_head_digest=CANDIDATE,
        batch_costs=dict(
            scope=adapter.COST_SCOPE, unit="nanoseconds",
            component_allocation="NOT_MEASURED", training_storage_network_costs="NOT_MEASURED",
            parent_next_use=dict(cpu_ns=10, wall_ns=20),
            selected_next_use=dict(cpu_ns=40, wall_ns=80)),
        summary=dict(
            components=[component],
            equal_component_parent_correct_rate=ratio(parent),
            equal_component_selected_correct_rate=ratio(candidate),
            equal_component_correct_gain=ratio(candidate-parent)),
        declared_source_pair={"chain": {"commit": "c" * 40, "tree": "d" * 40}},
        **{name: False for name in adapter.FALSE_FLAGS},
    )


def admission():
    return dict(parent=dict(head_digest=PARENT), candidate=dict(head_digest=CANDIDATE))


def adapted(report=None, plan=None, ordinal=1, pin="e" * 64):
    return adapter._adapt_report(plan or contract(), report or fixture(), admission(), pin, ordinal)


def read_reports(reports, plan=None):
    plan = plan or contract()
    bindings = tuple(adapter.ArchiveBinding("/synthetic/" + str(i), "1"*64, "2"*64,
                                            sha256(str(i).encode()).hexdigest())
                     for i in range(len(reports)))
    def read_one(current, binding, ordinal, reader, pins):
        return adapter._adapt_report(current, reports[ordinal-1], admission(), binding.completion_sha256, ordinal)
    with patch.object(adapter, "_check_reader"), patch.object(adapter, "_read_archive", side_effect=read_one):
        return adapter.read_prefix(plan, bindings, reader=None, reader_pins=None)


class NativePairUtilityTests(unittest.TestCase):
    def test_full_batch_is_one_unit_and_aliases_keep_full_cost(self):
        report = fixture(aliases=31)
        report["summary"]["components"].append(deepcopy(fixture("b")["summary"]["components"][0]))
        result = read_reports((report,))
        self.assertEqual(result.diagnostic.unique_units, 1)
        unit = result.observations[0].unit
        self.assertEqual(unit.parent_costs, (F(10), F(20)))
        self.assertEqual(unit.candidate_costs, (F(40), F(80)))
        components = json.loads(result.observations[0].components_json)
        self.assertEqual(len(components), 2)
        self.assertEqual(len(components[0]["units"][0]["task_ids"]), 32)
        self.assertEqual(len(unit.source_components), 6)
        self.assertEqual(json.loads(result.observations[0].batch_costs_json), report["batch_costs"])

    def test_axis_order_maps_names_without_dividing_measured_cost(self):
        plan = contract(costs=tuple(reversed(contract().costs)))
        row = adapted(plan=plan).unit
        self.assertEqual(row.parent_costs, (F(20), F(10)))
        self.assertEqual(row.candidate_costs, (F(80), F(40)))

    def test_measured_cost_can_reverse_positive_quality(self):
        plan = contract(costs=(CostAxis("owned-cpu", "ns", F(100), F(1, 10)),
                               CostAxis("owned-wall", "ns", F(100), F(1, 10))))
        result = read_reports((fixture(),), plan)
        self.assertEqual(result.diagnostic.observed_utility_sum, F(-8))
        self.assertFalse(result.diagnostic.null_rejected)

    def test_repeated_feature_with_disjoint_declared_sources_stays_two_batches(self):
        result = read_reports((fixture("a"), fixture("b")))
        self.assertEqual(result.diagnostic.unique_units, 2)

    def test_same_archive_or_relabelled_source_refuses_whole_prefix(self):
        for other in (fixture(), fixture("b")):
            other["summary"]["components"][0]["identities"][1] = deepcopy(
                fixture()["summary"]["components"][0]["identities"][1])
            with self.subTest(other=other), self.assertRaisesRegex(Refusal, "overlapping original source"):
                read_reports((fixture(), other))

    def test_transitive_component_rename_cannot_hide_shared_outcome(self):
        other = fixture("b")
        other["summary"]["components"][0]["component_sha256"] = "f" * 64
        other["summary"]["components"][0]["identities"][2] = deepcopy(
            fixture()["summary"]["components"][0]["identities"][2])
        with self.assertRaisesRegex(Refusal, "overlapping original source"):
            read_reports((fixture(), other))

    def test_noupdate_is_not_candidate_use_even_with_parent_contract_alias(self):
        report = fixture()
        report.update(original_decision="NoUpdate", selected_arm="parent", selected_head_digest=PARENT)
        with self.assertRaisesRegex(Refusal, "not a frozen-candidate observation"):
            read_reports((report,))
        with self.assertRaisesRegex(Refusal, "distinct frozen candidate"):
            read_reports((report,), contract(candidate_sha256=PARENT))

    def test_changed_candidate_in_report_or_admission_refuses(self):
        for field in ("parent_head_digest", "selected_head_digest"):
            report = fixture()
            report[field] = "c" * 64
            with self.subTest(field=field), self.assertRaisesRegex(Refusal, "measured candidate pair"):
                read_reports((report,))
        for field in ("parent", "candidate"):
            changed = admission()
            changed[field]["head_digest"] = "c" * 64
            with self.subTest(field=field), self.assertRaisesRegex(Refusal, "admission candidate pair"):
                adapter._adapt_report(contract(), fixture(), changed, "e"*64, 1)

    def test_every_authority_flag_must_remain_present_and_false(self):
        for flag in adapter.FALSE_FLAGS:
            for change in ("missing", True, 0):
                report = fixture()
                if change == "missing":
                    del report[flag]
                else:
                    report[flag] = change
                with self.subTest(flag=flag, change=change), self.assertRaisesRegex(Refusal, "authority flag"):
                    read_reports((report,))

    def test_missing_zero_boolean_float_and_extra_cost_axes_refuse(self):
        for arm in ("parent_next_use", "selected_next_use"):
            for changed in ({}, {"cpu_ns": 1}, {"cpu_ns": 0, "wall_ns": 1},
                            {"cpu_ns": True, "wall_ns": 1}, {"cpu_ns": 1.0, "wall_ns": 1},
                            {"cpu_ns": 1, "wall_ns": -1}, {"cpu_ns": 1, "wall_ns": 1, "gpu_ns": 0}):
                report = fixture()
                report["batch_costs"][arm] = changed
                with self.subTest(arm=arm, changed=changed), self.assertRaisesRegex(Refusal, "batch measurements"):
                    read_reports((report,))

    def test_full_cost_claim_or_component_allocation_refuses(self):
        for field, value in (("scope", "all-system-and-training"), ("unit", "milliseconds"),
                             ("component_allocation", "DIVIDED"), ("training_storage_network_costs", "MEASURED")):
            report = fixture()
            report["batch_costs"][field] = value
            with self.subTest(field=field), self.assertRaisesRegex(Refusal, "incomplete-cost scope"):
                read_reports((report,))

    def test_contract_must_predeclare_batch_both_axes_units_and_protocol(self):
        for changes in (
            {"unit_kind": "source-component"}, {"cost_protocol_id": "full-training-cost"},
            {"costs": (contract().costs[0],)},
            {"costs": (replace(contract().costs[0], unit="ms"), contract().costs[1])},
            {"costs": (replace(contract().costs[0], name="gpu"), contract().costs[1])},
        ):
            with self.subTest(changes=changes), self.assertRaises(Refusal):
                read_reports((fixture(),), contract(**changes))

    def test_fixed_cost_bound_is_not_recalibrated_from_observation(self):
        axes = (replace(contract().costs[0], maximum=F(39)), contract().costs[1])
        with self.assertRaisesRegex(Refusal, "prospectively declared bound"):
            read_reports((fixture(),), contract(costs=axes))

    def test_quality_requires_canonical_exact_bounded_fraction(self):
        for value in (0.5, {"numerator": True, "denominator": 1},
                      {"numerator": 1, "denominator": 0}, {"numerator": 2, "denominator": 2},
                      {"numerator": 1, "denominator": 2**129}):
            report = fixture()
            report["summary"]["equal_component_selected_correct_rate"] = value
            with self.subTest(value=value), self.assertRaises(Refusal):
                read_reports((report,))
        report = fixture()
        report["summary"]["equal_component_selected_correct_rate"] = ratio(2)
        report["summary"]["equal_component_correct_gain"] = ratio(2)
        with self.assertRaisesRegex(Refusal, "quality must be"):
            read_reports((report,))

    def test_quality_delta_and_source_bound_cannot_be_silently_coerced(self):
        report = fixture()
        report["summary"]["equal_component_correct_gain"] = ratio(0)
        with self.assertRaisesRegex(Refusal, "quality difference"):
            read_reports((report,))
        report = fixture()
        report["summary"]["components"][0]["identities"] += [
            ["cluster_id", f"alias-{i}"] for i in range(adapter.MAX_COMPONENTS)]
        with self.assertRaisesRegex(Refusal, "source identity closure exceeds"):
            read_reports((report,))

    def test_bad_tail_does_not_return_a_valid_earlier_prefix(self):
        broken = fixture("b")
        del broken["batch_costs"]["selected_next_use"]
        with self.assertRaises(Refusal):
            read_reports((fixture(), broken))

    def test_input_prefix_types_and_horizon_are_fixed(self):
        with patch.object(adapter, "_check_reader"), self.assertRaisesRegex(Refusal, "immutable archive"):
            adapter.read_prefix(contract(), [], reader=None, reader_pins=None)
        with self.assertRaisesRegex(Refusal, "immutable archive"):
            read_reports((fixture(), fixture("b")), contract(maximum_units=1))

    def test_successful_readback_keeps_incomplete_cost_and_authority_false(self):
        result = read_reports((fixture(),))
        self.assertEqual(result.cost_scope, adapter.COST_SCOPE)
        for field, value in vars(result).items():
            if type(value) is bool:
                self.assertIs(value, False, field)
        self.assertFalse(result.diagnostic.production_reward_authorized)


class PinnedArchiveReaderTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name).resolve()
        self.reader = ModuleType("dev_native_head_next_use_pair")
        self.reader.__file__ = str(self.root/adapter.READER)
        self.reader.native = ModuleType("dev_native_head_evaluation")
        self.reader.native.__file__ = str(self.root/"dev_native_head_evaluation.py")
        self.reader.native.owned = ModuleType("dev_owned_evaluation")
        self.reader.native.owned.__file__ = str(self.root/"dev_owned_evaluation.py")
        values = []
        for name in adapter.SOURCE_NAMES:
            raw = ("# Explicit synthetic adapter unit-test reader: " + name + "\n").encode()
            (self.root/name).write_bytes(raw)
            values.append((name, sha256(raw).hexdigest()))
        self.pins = adapter.ReaderPins(tuple(values))

    def test_exact_five_source_pins_and_origins_are_required(self):
        adapter._check_reader(self.reader, self.pins)
        for files in (self.pins.files[:-1], tuple(reversed(self.pins.files)),
                      ((self.pins.files[0][0], "0"*64), *self.pins.files[1:]),
                      ((self.pins.files[0][0], "e"*64), *self.pins.files[1:])):
            with self.subTest(files=files), self.assertRaises(Refusal):
                adapter._check_reader(self.reader, adapter.ReaderPins(files))
        self.reader.native.owned.__file__ = str(self.root/"another.py")
        with self.assertRaisesRegex(Refusal, "mixed reader"):
            adapter._check_reader(self.reader, self.pins)

    def test_changed_source_and_symlink_are_refused(self):
        path = self.root/adapter.READER
        raw = path.read_bytes()
        path.write_bytes(raw+b"# changed\n")
        with self.assertRaisesRegex(Refusal, "source pin"):
            adapter._check_reader(self.reader, self.pins)
        path.unlink()
        target = self.root/"actual.py"
        target.write_bytes(raw)
        path.symlink_to(target)
        with self.assertRaisesRegex(Refusal, "unredirected"):
            adapter._check_reader(self.reader, self.pins)

    def test_completion_json_does_not_replace_original_archive_replay(self):
        raw = adapter._canonical(fixture()) + b"\n"
        path = self.root/"PAIR_COMPLETION.json"
        path.write_bytes(raw)
        called = []
        def original_reader(*args):
            called.append(args)
            raise Refusal("missing original measurement")
        self.reader.review = original_reader
        binding = adapter.ArchiveBinding(str(self.root), "1"*64, "2"*64, sha256(raw).hexdigest())
        with self.assertRaisesRegex(Refusal, "missing original measurement"):
            adapter.read_prefix(contract(), (binding,), reader=self.reader, reader_pins=self.pins)
        self.assertEqual(len(called), 1)
        self.assertEqual(path.read_bytes(), raw)

    def test_wrong_completion_pin_is_rejected_before_reader(self):
        path = self.root/"PAIR_COMPLETION.json"
        path.write_bytes(adapter._canonical(fixture()))
        self.reader.review = lambda *args: self.fail("must refuse before archive replay")
        binding = adapter.ArchiveBinding(str(self.root), "1"*64, "2"*64, "e"*64)
        with self.assertRaisesRegex(Refusal, "completion pin"):
            adapter.read_prefix(contract(), (binding,), reader=self.reader, reader_pins=self.pins)


if __name__ == "__main__":
    unittest.main()
