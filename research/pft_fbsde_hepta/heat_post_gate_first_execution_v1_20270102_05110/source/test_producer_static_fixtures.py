"""Six fixed synthetic producer groups. Prepared statically; execution is external."""
from dataclasses import replace
import hashlib
import json
import unittest

from .heat_contract_types import ContractRefusal, CandidateBytes
from .heat_contract_decode import decode_update_task, decode_candidate_layout
from .heat_gate_reference_codec import decode_gate_reference, validate_gate_reference
from .heat_word_arithmetic import (
    Word, WordProfile, WordBudget, WordRefusal, normalize, multiply, add, validate_word,
)
from .heat_integer_budget import ArithmeticRefusal, IntegerBudget, largest_remainder
from .heat_word_posterior import produce_raw_counts as word_counts, serialize_counts
from .heat_exact_posterior import produce_raw_counts as exact_counts
from .heat_binary_update import propose_rows, serialize_candidate, saved_count_gap
from .heat_precision_plan import assess_reference_precision
from .heat_producer_pipeline import produce_update, serialize_bundle
from .producer_fixtures import (
    canonical, make_artifacts, EXPECTED_COUNTS, EXPECTED_POSTERIORS,
    EXPECTED_UPDATED_KAPPA_ZERO, EXPECTED_GAP_NUMERATOR_AT_BITS_SIX,
)


def decoded(**kwargs):
    raw = make_artifacts(**kwargs)
    task = decode_update_task(*raw[:3])
    return raw, task, decode_gate_reference(raw[3], task)


def word_budget(limit=10000):
    return WordBudget(WordProfile(4, 16, 4, 4, 2, 4, 4, 2, 64), limit)


class ProducerFixedCases(unittest.TestCase):
    def test_01_strict_bytes_and_scope(self):
        raw, task, gates = decoded()
        self.assertEqual(task.model.vocabulary_size, 3)
        self.assertEqual(task.dataset.total_weight_numerator, 4)
        self.assertEqual(gates.binding.gate_table_sha256, hashlib.sha256(raw[3]).hexdigest())
        flags = validate_gate_reference(task, gates)
        self.assertFalse(flags["ideal_gaussian_source_verified"])
        self.assertFalse(flags["declared_tv_used_as_trusted_error"])
        self.assertFalse(task.numerical_execution_permitted_by_this_parser)
        for bad in (b'{"schema":1,"schema":2}', b'{"x":0.1}', b'{"x":NaN}'):
            with self.subTest(case=bad), self.assertRaises(ContractRefusal):
                decode_update_task(bad, raw[1], raw[2])
        changed = json.loads(raw[0])
        changed["kind"] = "FieldSolve"
        with self.assertRaises(ContractRefusal):
            decode_update_task(canonical(changed), raw[1], raw[2])
        gate = json.loads(raw[3])
        gate["example_ids"].pop()
        with self.assertRaises(ContractRefusal):
            decode_gate_reference(canonical(gate), task)

    def test_02_downward_and_integer_boundary_cases(self):
        b = word_budget()
        self.assertEqual(normalize(31, -6, b), Word(15, -5))
        self.assertEqual(normalize(1, 0, b), Word(8, -3))
        self.assertEqual(normalize(0, 0, b), Word(0, 0))
        self.assertEqual(multiply(Word(11, -4), Word(13, -4), b), Word(8, -4))
        self.assertEqual(add(Word(8, -4), Word(15, -8), b), Word(8, -4))
        self.assertEqual(add(Word(8, -4), Word(15, -7), b), Word(9, -4))
        for value in (Word(0, 1), Word(7, -4), Word(15, -3)):
            with self.subTest(value=value), self.assertRaises(WordRefusal):
                validate_word(value, b)
        for a, e in ((-1, 0), (3, 0), (1, -1000)):
            with self.subTest(a=a, e=e), self.assertRaises(WordRefusal):
                normalize(a, e, b)
        limited = word_budget(1)
        with self.assertRaises(WordRefusal):
            normalize(1, 0, limited)
        self.assertEqual((limited.attempted, limited.charged, limited.refused), (2, 1, 1))
        integers = IntegerBudget(64, 10000)
        self.assertEqual(largest_remainder((1, 1, 1), 3, 2, integers), (2, 1, 1))
        self.assertEqual(largest_remainder((0, 1), 1, 4, integers), (0, 16))
        with self.assertRaises(ArithmeticRefusal):
            largest_remainder((0, 0), 0, 4, integers)
        with self.assertRaises(ArithmeticRefusal):
            IntegerBudget(8, 100).mul(128, 2)

    def test_03_two_backends_alias_and_raw_counts(self):
        for backend, counter in (("exact_common_denominator", exact_counts),
                                 ("downward_dyadic", word_counts)):
            with self.subTest(backend=backend):
                raw, task, gates = decoded(backend=backend)
                result = counter(task, gates)
                self.assertEqual(result.count_numerators, EXPECTED_COUNTS)
                self.assertEqual(result.saved_posteriors, EXPECTED_POSTERIORS)
                self.assertEqual(result.covered_example_ids,
                                 ("alias-zero", "single-one", "weight-zero"))
                self.assertEqual(tuple(sum(row) for row in result.count_numerators), (64, 64))
                wire = json.loads(serialize_counts(result, task.limits.document_bytes))
                self.assertEqual(wire["total_weight_numerator"], "4")
                self.assertEqual(wire["saved_posteriors"][2], None)
                self.assertFalse(wire["native_execution"])
                self.assertFalse(wire["ideal_gaussian_source_verified"])

    def test_04_actual_rows_ties_retention_and_zero_rows(self):
        raw, task, gates = decoded()
        counts = exact_counts(task, gates)
        proposal = propose_rows(task, counts)
        self.assertEqual(proposal.readout, EXPECTED_UPDATED_KAPPA_ZERO)
        candidate = serialize_candidate(task, raw[1], proposal)
        self.assertEqual(decode_candidate_layout(task, candidate).model.readout,
                         EXPECTED_UPDATED_KAPPA_ZERO)
        raw, task, gates = decoded(prox=1)
        proposal = propose_rows(task, exact_counts(task, gates))
        self.assertEqual(proposal.readout, ((4, 12), (8, 8)))
        self.assertEqual(tuple(row["unconstrained_nearest_even_one"] for row in proposal.rows),
                         ("12", "8"))
        raw, task, gates = decoded(c=(15, 16))
        self.assertEqual(propose_rows(task, exact_counts(task, gates)).readout,
                         task.model.readout)
        raw, task, gates = decoded(inactive=True)
        proposal = propose_rows(task, exact_counts(task, gates))
        self.assertEqual(proposal.readout, ((3, 13), (6, 10), (7, 9), (9, 7)))
        self.assertTrue(proposal.rows[1]["zero_count_row_preserved"])
        self.assertTrue(proposal.rows[3]["zero_count_row_preserved"])

    def test_05_gap_plan_and_byte_pipeline(self):
        raw, task, gates = decoded()
        gap = saved_count_gap(task, exact_counts(task, gates))
        self.assertEqual(gap["lower_numerator"], str(EXPECTED_GAP_NUMERATOR_AT_BITS_SIX))
        self.assertEqual(gap["upper_numerator"], str(EXPECTED_GAP_NUMERATOR_AT_BITS_SIX))
        self.assertFalse(gap["reference_count_error_included"])
        plan = assess_reference_precision(task)
        self.assertFalse(plan["sufficient_inequalities_satisfied"])
        self.assertFalse(plan["execution_permitted_by_this_assessment"])
        for backend in ("exact_common_denominator", "downward_dyadic"):
            with self.subTest(backend=backend):
                bundle = produce_update(*make_artifacts(backend=backend))
                readback = json.loads(serialize_bundle(bundle))
                child = readback["candidate_artifact_utf8"].encode("utf-8")
                self.assertEqual(hashlib.sha256(child).hexdigest(), readback["candidate_sha256"])
                self.assertEqual(json.loads(child)["readout"], [["3", "13"], ["7", "9"]])
                self.assertLessEqual(readback["aggregate_charged_core_units"],
                                     readback["aggregate_core_unit_limit"])
                self.assertEqual(readback["reference_nll_acceptance"], "not_evaluated")
                self.assertEqual(readback["useful_work_credit"], 0)
                self.assertFalse(readback["native_execution"])

    def test_06_refusal_and_completed_work_preservation(self):
        raw, task, gates = decoded()
        counts = exact_counts(task, gates)
        with self.assertRaises(ArithmeticRefusal):
            propose_rows(task, replace(counts, parent_sha256="0" * 64))
        with self.assertRaises(ArithmeticRefusal):
            propose_rows(task, replace(counts, count_numerators=((13, 52), (28, 36))))
        # A plausible false statistic is not certified by the writer.
        false_but_normalized = replace(counts, count_numerators=((13, 51), (28, 36)))
        unverified = propose_rows(task, false_but_normalized)
        self.assertFalse(unverified.count_origin_verified)
        changed = json.loads(raw[1])
        changed["readout"][0] = ["1", "15"]
        child = canonical(changed)
        candidate = CandidateBytes(task.artifact_sha256, task.model.artifact_sha256,
                                   hashlib.sha256(child).hexdigest(), child)
        with self.assertRaises(ContractRefusal):
            decode_candidate_layout(task, candidate)
        with self.assertRaises(WordRefusal) as serialized:
            serialize_counts(counts, 1)
        self.assertEqual(serialized.exception.word_accounting, counts.accounting)
        raw_wide, task_wide, gates_wide = decoded(gate_bits=128)
        with self.assertRaises(ArithmeticRefusal) as width:
            exact_counts(task_wide, gates_wide)
        self.assertEqual(width.exception.code, "integer_overflow")
        self.assertIsNotNone(width.exception.integer_accounting)
        with self.assertRaises(ArithmeticRefusal) as exhausted:
            produce_update(*make_artifacts(work=1))
        progress = exhausted.exception.heat_pipeline_progress
        self.assertEqual(progress["stage"], "produce_raw_counts")
        self.assertEqual(progress["completed_stages"], [])
        self.assertGreater(progress["partial_current_accounting"]["attempted_units"], 0)
        self.assertEqual(progress["scientific_acceptance"], "not_granted")


if __name__ == "__main__":
    unittest.main()

