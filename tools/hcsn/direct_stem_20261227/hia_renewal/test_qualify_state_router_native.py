"""Narrow qualifier fixtures; no registered full trajectory or native FFI is executed."""
from dataclasses import replace
from fractions import Fraction as F
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from . import qualify_state_router_native as qualifier
from .native_renewal import durable_json
from .qualify_edit_admission import plain
from .qualify_state_router_native import expected_failure_probe, independent_check, metrics, observed_counts
from .state_router_native_support import (
    SemanticTrace, TimedJournal, VersionBook, admission_probe, bias, finish_checked, open_workers,
)
from .state_router_session import HybridSession


class HybridQualifierTests(unittest.TestCase):
    def setUp(self):
        destination = os.environ.get("HEPTA_HYBRID_QUALIFIER_CASES")
        self.temporary = None
        if destination:
            self.directory = Path(destination)/self._testMethodName
            self.directory.mkdir(parents=True, exist_ok=False)
        else:
            self.temporary = tempfile.TemporaryDirectory()
            self.directory = Path(self.temporary.name)
        self.cases, self.evidence = [], dict(native_FFI_calls=0, registered_main_runs_executed=0)

    def make_case(self, name, scheduler="serial", failure=False):
        directory = self.directory/name
        directory.mkdir()
        journal, trace = TimedJournal(directory), SemanticTrace()
        prefixes, workers = [], []
        open_workers(directory, "integer_reference", 1 if scheduler == "serial" else 2,
                     journal, prefixes, workers, failure_probe=failure)
        owner = HybridSession(tuple(workers), scheduler)
        self.cases.append(dict(directory=directory, journal=journal, trace=trace, owner=owner,
                               workers=workers, initial=owner.snapshot()))
        return owner, workers, journal, trace

    def finish(self):
        for case in self.cases:
            case["semantic"] = case["trace"].finish(case["directory"])
            case["events"] = finish_checked(case["journal"], "scientific_checks_completed")

    def tearDown(self):
        results = []
        for case in self.cases:
            journal = case["journal"]
            if not journal.closed:
                if not journal.failed:
                    finish_checked(journal, "failed")
                else:
                    journal.close()
            results.append(dict(path=case["directory"].name, initial=case["initial"],
                actual_final=case["owner"].snapshot(), histories=case["owner"].histories(),
                workers=[worker.summary() for worker in case["workers"]], events=journal.snapshot(),
                semantics=case.get("semantic"), journal_costs=journal.costs()))
        self.evidence["cases"] = results
        durable_json(self.directory/"CASE.json", plain(self.evidence))
        if self.temporary is not None:
            self.temporary.cleanup()

    def test_old_two_vector_block_oracle_and_postpublication_failure_retention(self):
        owner, workers, journal, trace = self.make_case("two_vectors", "atomic_batch")
        counts = metrics()
        steps = []
        for k in range(3):
            before = owner.snapshot()
            if k % 2 == 0:
                verdict = owner.stage(bias(before.active.parameters, F(1, 1024) if k == 0 else F(0)),
                                      expected=before)
                self.assertTrue(verdict.accepted)
            step = owner.advance(value_ages=tuple(min(k, (k+r) % 3) for r in range(8)),
                feature_ages=tuple(min(k, (k+2*r+1) % 3) for r in range(8)),
                parameter_age=min(k, (2*k+1) % 3), expected=owner.snapshot())
            steps.append(step)
            journal.append("fixture_transition_returned", step)
            for block in step.blocks:
                independent_check(step, block, journal, counts)
        self.assertEqual(steps[-1].parameter_transition, 0)
        self.assertNotEqual(steps[-1].value_state, steps[-1].feature_state)
        published = owner.snapshot()
        block = steps[-1].blocks[0]
        wrong = replace(block, result=(block.result[0]+1, block.result[1]))
        with self.assertRaisesRegex(RuntimeError, "independent hybrid block"):
            independent_check(steps[-1], wrong, journal, counts)
        self.assertIs(owner.snapshot(), published)
        self.assertFalse(published.poisoned)
        self.assertEqual(published.transition, 3)
        self.assertEqual(counts["oracle_block_attempts"], 7)
        self.assertEqual(counts["oracle_blocks_returned"], 7)
        self.assertEqual(counts["independently_checked_blocks"], 6)
        self.assertEqual([worker.backend.calls for worker in workers], [6, 6])
        self.assertEqual(counts["integer_check_attempts"], 7)
        self.assertEqual(counts["integer_checks_returned"], 7)
        with patch.object(qualifier, "exact_integer_step", side_effect=RuntimeError("fixture_integer_interrupted")):
            with self.assertRaisesRegex(RuntimeError, "fixture_integer_interrupted"):
                independent_check(steps[-1], block, journal, counts)
        self.assertEqual(counts["integer_check_attempts"], 8)
        self.assertEqual(counts["integer_checks_returned"], 7)
        self.assertIsNone(observed_counts(counts)["unfinished_integer_check_work"])
        self.assertIs(owner.snapshot(), published)
        self.evidence["observed"] = observed_counts(counts)
        self.finish()

    def test_semantic_trace_keeps_clock_and_values_while_raw_owner_labels_differ(self):
        traces, labels, raw_steps = [], [], []
        for name in ("first", "second"):
            owner, workers, journal, trace = self.make_case(name)
            admission_probe("serial", journal, trace)
            admission_probe("atomic_batch", journal, trace)
            book = VersionBook(journal, trace)
            initial = owner.snapshot()
            labels.append(initial.owner_label)
            journal.append("raw_initial", book.snapshot(initial))
            trace.append("initial", book.snapshot(initial, raw=False))
            step = owner.advance(value_ages=(0,)*8, feature_ages=(0,)*8,
                                 parameter_age=0, expected=initial)
            book.transition(step)
            raw_steps.append(step)
            traces.append(trace.entries)
        self.assertNotEqual(labels[0], labels[1])
        self.assertEqual(traces[0], traces[1])
        self.assertEqual(traces[0][-1]["data"]["next_state"], list(raw_steps[0].next_state))
        self.assertEqual(traces[0][-1]["data"]["value_indices"], [0]*8)
        self.assertNotIn("router_wall_ns", traces[0][-1]["data"]["blocks"][0])
        self.evidence["fresh_owner_correspondence"] = labels
        self.finish()

    def test_qualifier_partial_failure_path_preserves_reference_prefix(self):
        owner, workers, journal, trace = self.make_case("expected_failure", "atomic_batch", failure=True)
        result = expected_failure_probe(owner, workers, journal, trace, "integer_reference")
        self.assertTrue(result["expected_failure"])
        self.assertEqual(result["native_scalar_calls"], 0)
        self.assertEqual(result["publications"], 0)
        self.assertEqual([worker.backend.calls for worker in workers], [2, 0])
        self.assertTrue(owner.snapshot().poisoned)
        self.evidence["expected_failure_result"] = result
        self.finish()


if __name__ == "__main__":
    unittest.main()
