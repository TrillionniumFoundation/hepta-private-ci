"""Frozen-source functional checks. The root once supervisor alone runs this suite."""
import os
from dataclasses import replace
from fractions import Fraction as F
from pathlib import Path
import unittest

import finite_exponential as exponential
import finite_producer as producer
import finite_reader as reader
import finite_storage as storage
import finite_training as training
from finite_common import Budget, Field, Task, Interval, FiniteRefusal, MAX_BYTES
from finite_fixtures import (fixture, single_class_fixture, complete_stop_fixture,
                             WORK_LIMIT, PRACTICAL_UPDATE_CAP, COMPLETE_UPDATE_CAP)


class FiniteIntervalTests(unittest.TestCase):
    def budget(self):
        return Budget(WORK_LIMIT)

    def output(self, name):
        root = Path(os.environ["PFT_FINITE_TEST_OUTPUT"])
        self.assertTrue(root.is_absolute() and root.is_dir())
        destination = root / name
        self.assertFalse(destination.exists())
        return str(destination)

    def test_01_plan_and_midpoint_proposal(self):
        field, task = fixture()
        b = self.budget()
        result = producer.propose_candidate(field, field, task, b)
        self.assertEqual(result["status"], "proposal")
        self.assertEqual(result["merit"]["A"], Interval(F(7, 8), F(7, 8)))
        self.assertEqual(result["plan"]["L_star"], F(129, 2))
        self.assertEqual(result["plan"]["eta"], F(1, 3096))
        self.assertEqual(result["plan"]["xi"], F(1, 256))
        self.assertEqual(result["statistics"]["g_beta"],
                         (Interval(F(-1, 4), F(-1, 4)), Interval(F(1, 4), F(1, 4))))
        self.assertEqual(result["statistics"]["g_B"],
                         ((Interval(F(-1), F(-1)), Interval(F(0), F(0))),) * 2)
        candidate = result["candidate"]
        self.assertGreater(candidate.beta[0], field.beta[0])
        self.assertLess(candidate.beta[1], field.beta[1])
        for old, row in zip(field.B, candidate.B):
            self.assertEqual(sum(row), F(1))
            self.assertGreater(row[0], old[0])
            self.assertTrue(all(x >= field.delta and x >= task.c * y for x, y in zip(row, old)))
        self.assertFalse(result["accepted_by_producer"])
        self.assertFalse(result["plan"]["symbolic_bit_bound"]["evaluated_or_allocated"])
        self.assertGreater(b.record()["admitted"], 0)

    def test_02_bytes_and_independent_reader(self):
        field, task = fixture()
        b = self.budget()
        proposed = producer.propose_candidate(field, field, task, b)
        parent_raw = storage.write_field_bytes(field, b)["data"]
        candidate_raw = storage.write_field_bytes(proposed["candidate"], b)["data"]
        decoded = storage.read_field_bytes(candidate_raw, b)
        self.assertEqual(decoded["field"], proposed["candidate"])
        self.assertFalse(decoded["disk_readback_performed"])
        accepted = reader.verify_candidate(parent_raw, parent_raw, candidate_raw, task, b)
        self.assertEqual(accepted["status"], "accepted")
        self.assertGreaterEqual(accepted["gain_lower"], proposed["plan"]["d0"])
        self.assertLessEqual(accepted["Omega"], proposed["plan"]["rho"])
        self.assertEqual(accepted["statistics"]["g_B"], proposed["statistics"]["g_B"])
        self.assertFalse(accepted["producer_imported"])
        self.assertFalse(accepted["external_origin_authenticated"])
        third, _ = fixture("third_beta")
        third_raw = storage.write_field_bytes(third, b)["data"]
        third_decoded = storage.read_field_bytes(third_raw, b)
        self.assertEqual(third_decoded["field"].beta, (F(1, 3), F(1, 3)))
        self.assertFalse(third_decoded["binary64_representation_claimed"])

    def test_03_complete_stop_and_explicit_cap(self):
        field, task = fixture()
        b = self.budget()
        result = training.train_once(field, task, self.output("one_step"),
                                     PRACTICAL_UPDATE_CAP, b)
        self.assertEqual(result["status"], "inconclusive")
        self.assertEqual(result["reason"], "practical_update_cap")
        self.assertEqual(result["accepted_updates"], 1)
        self.assertEqual(result["parent_checks"], 2)
        self.assertTrue(result["history"][0]["accepted"])
        self.assertTrue(result["history"][0]["outer_disk_write_and_readback"])
        self.assertEqual(result["selected"], result["last_reader_or_refusal"]["selected"])
        self.assertIsInstance(result["selected_bytes"], bytes)
        self.assertEqual(sum(x["operation"] == "write" for x in result["io_log"]), 3)
        self.assertEqual(sum(x["operation"] == "read" for x in result["io_log"]), 4)
        self.assertTrue(all(x["status"] == "completed" for x in result["io_log"]))
        self.assertGreater(result["theoretical_Nmax"], PRACTICAL_UPDATE_CAP)
        self.assertFalse(result["global_optimality_claimed"])
        complete_field, complete_task = complete_stop_fixture()
        complete = training.train_once(complete_field, complete_task,
                                       self.output("complete_stop"), COMPLETE_UPDATE_CAP,
                                       self.budget())
        self.assertEqual(complete["status"], "stopped")
        self.assertGreater(complete["accepted_updates"], 0)
        self.assertLessEqual(complete["accepted_updates"], COMPLETE_UPDATE_CAP)
        self.assertEqual(complete["parent_checks"], complete["accepted_updates"] + 1)
        self.assertLessEqual(complete["last_reader_or_refusal"]["merit"]["A"].hi,
                             complete_task.epsilon)
        self.assertGreater(complete["selected"].B[0][0], complete_field.B[0][0])
        self.assertTrue(all(row["accepted"] for row in complete["history"]))

    def test_04_stop_zero_weight_and_single_class(self):
        field, task = fixture("stop")
        stopped = training.train_once(field, task, self.output("initial_stop"), 0, self.budget())
        self.assertEqual(stopped["status"], "stopped")
        self.assertEqual(stopped["accepted_updates"], 0)
        self.assertEqual(stopped["last_reader_or_refusal"]["merit"]["A"].hi, F(7, 8))
        field, task = fixture("zero")
        zero = training.train_once(field, task, self.output("zero_weight"), 1, self.budget())
        self.assertEqual(zero["status"], "zero_weight_noop")
        self.assertEqual(zero["accepted_updates"], 0)
        self.assertIsNone(zero["theoretical_Nmax"])
        self.assertEqual(zero["last_reader_or_refusal"]["statistics"]["W"], F(0))
        single, single_task = single_class_fixture()
        trivial = producer.propose_candidate(single, single, single_task, self.budget())
        self.assertEqual(trivial["status"], "single_class_stop")
        self.assertEqual(trivial["A_upper"], F(0))

    def test_05_exponential_enclosure_and_admission(self):
        b = self.budget()
        exact = exponential.exp_negative_bounds(F(0), F(1, 10000), b)
        self.assertEqual(exact["interval"], Interval(F(1), F(1)))
        enclosed = exponential.exp_negative_bounds(F(1, 3), F(1, 10000), b)
        lo, hi = enclosed["interval"].lo, enclosed["interval"].hi
        self.assertGreaterEqual(lo, F(2, 3))
        self.assertLessEqual(hi, F(3, 4))
        self.assertLessEqual(hi - lo, F(1, 10000))
        self.assertGreater(enclosed["order"], 0)
        low = Budget(1)
        with self.assertRaises(FiniteRefusal) as refusal:
            exponential.exp_negative_bounds(F(1, 3), F(1, 10000), low)
        self.assertEqual(refusal.exception.code, "work_limit")
        self.assertEqual(refusal.exception.receipt["admitted"], 1)
        self.assertEqual(refusal.exception.receipt["attempts"], 2)
        oversized = self.budget()
        with self.assertRaises(FiniteRefusal) as refusal:
            exponential.exp_negative_bounds(F(1000), F(1, 1024), oversized)
        self.assertEqual(refusal.exception.code, "series_order_admission")
        self.assertNotIn("divide", oversized.record()["categories"])
        with self.assertRaises(FiniteRefusal):
            exponential.exp_negative_bounds(True, F(1, 10000), self.budget())
        with self.assertRaises(FiniteRefusal):
            exponential.exp_negative_bounds(0.5, F(1, 10000), self.budget())

    def test_06_strict_bytes_and_input_refusals(self):
        field, task = fixture()
        b = self.budget()
        raw = storage.write_field_bytes(field, b)["data"]
        for malformed in (raw + b" ", b'{"profile":"duplicate",' + raw[1:]):
            with self.assertRaises(FiniteRefusal):
                storage.read_field_bytes(malformed, b)
        with self.assertRaises(FiniteRefusal) as refusal:
            storage.read_field_bytes(b"x" * (MAX_BYTES + 1), b)
        self.assertEqual(refusal.exception.code, "input_bytes_limit")
        bad_B = replace(field, B=((F(1, 3), F(2, 3)), field.B[1]))
        with self.assertRaises(FiniteRefusal) as refusal:
            storage.write_field_bytes(bad_B, b)
        self.assertEqual(refusal.exception.code, "dyadic_B")
        bad_sum = replace(field, B=((F(3, 4), F(1, 8)), field.B[1]))
        with self.assertRaises(FiniteRefusal) as refusal:
            storage.write_field_bytes(bad_sum, b)
        self.assertEqual(refusal.exception.code, "B_row_sum")
        zero_task = replace(task, weights=(F(0),), labels=(2,))
        with self.assertRaises(FiniteRefusal) as refusal:
            producer.propose_candidate(field, field, zero_task, b)
        self.assertEqual(refusal.exception.code, "label")
        high_bits = replace(field, beta=(F(1 << 256), F(0)))
        with self.assertRaises(FiniteRefusal) as refusal:
            producer.propose_candidate(high_bits, high_bits, task, b)
        self.assertEqual(refusal.exception.code, "number_bits")
        self.assertGreater(refusal.exception.receipt["admitted"], 0)
        constant, constant_task = complete_stop_fixture()
        not_retained = replace(constant, B=((F(1, 4), F(3, 4)),))
        constant_raw = storage.write_field_bytes(constant, b)["data"]
        unsafe_raw = storage.write_field_bytes(not_retained, b)["data"]
        rejected = reader.verify_candidate(constant_raw, constant_raw, unsafe_raw,
                                           constant_task, b)
        self.assertFalse(rejected["accepted"])
        self.assertIsNone(rejected["retention_lower"])
        self.assertEqual(rejected["conditional_retention_if_coefficients_retained"], F(3, 4))

    def test_07_reader_uses_current_task_rows(self):
        field, task = fixture()
        b = self.budget()
        proposed = producer.propose_candidate(field, field, task, b)
        parent_raw = storage.write_field_bytes(field, b)["data"]
        candidate_raw = storage.write_field_bytes(proposed["candidate"], b)["data"]
        _, inverse_task = fixture("inverse")
        verdict = reader.verify_candidate(parent_raw, parent_raw, candidate_raw, inverse_task, b)
        self.assertFalse(verdict["accepted"])
        self.assertEqual(verdict["status"], "gain_not_proven")
        self.assertLess(verdict["gain_lower"], F(0))
        self.assertEqual(verdict["selected"], field)
        self.assertEqual(verdict["statistics"]["counts_raw"],
                         ((Interval(F(0), F(0)), Interval(F(1, 4), F(1, 4))),
                          (Interval(F(0), F(0)), Interval(F(3, 4), F(3, 4)))))
        self.assertEqual(verdict["statistics"]["binding"]["task"], inverse_task)
