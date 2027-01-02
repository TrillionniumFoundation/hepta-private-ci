"""Seven fixed functional groups; the root's frozen once run alone executes them."""
import json
import os
from dataclasses import replace
from fractions import Fraction as F
from pathlib import Path
import unittest

from .heat_contract_types import ContractRefusal
from .heat_contract_decode import decode_update_task
from .heat_independent_budget import OracleBudget, OracleRefusal, budget_for_task
from .heat_gate_reference_codec import decode_gate_reference, encode_gate_reference
from .heat_exact_posterior_oracle import exact_posterior_row, exact_largest_remainder
from .heat_count_independent_reader import verify_count_bytes
from .heat_reference_field_reader import verify_field_bytes
from .heat_reference_log_bounds import log_ratio_bounds
from .heat_independent_fixtures import fixture, candidate_fixture, raw, digest


class HeatIndependentReaderTests(unittest.TestCase):
    def decode(self, data):
        task = decode_update_task(data["task_bytes"], data["parent_bytes"], data["dataset_bytes"])
        return task, decode_gate_reference(data["gate_bytes"], task)

    def test_01_weighted_exact_counts_and_zero_row(self):
        data = fixture()
        review = verify_count_bytes(**data)
        self.assertEqual(review["count_numerators"], ((7, 3), (1, 21)))
        self.assertEqual(review["count_denominator"], 32)
        self.assertEqual(review["positive_weight_examples_verified"], 2)
        self.assertTrue(review["row_checks"][-1]["zero_weight"])
        self.assertEqual(review["row_checks"][0]["groups"][0]["actual_l1"], F(1, 20))
        self.assertEqual(review["reference_count_l1_error_upper"], F(27, 512))
        self.assertTrue(review["actual_count_recomposition_verified"])
        self.assertTrue(review["exact_backend_lr_verified"])
        self.assertFalse(review["ideal_gaussian_source_verified"])
        task, gates = self.decode(data)
        exact = exact_posterior_row(task, gates, 0, budget_for_task(task))
        self.assertEqual(F(exact["token_numerator"], 1 << exact["token_denominator_power"]), F(5, 8))
        self.assertEqual(tuple(F(x, exact["posterior_denominator"]) for row in
                              exact["posterior_numerators"] for x in row),
                         (F(9, 10), F(0), F(1, 10), F(0)))

    def test_02_alias_and_gap(self):
        data = fixture("alias")
        task, gates = self.decode(data)
        exact = exact_posterior_row(task, gates, 0, budget_for_task(task))
        self.assertEqual(exact["aliases"], (0, 3))
        self.assertEqual(F(exact["token_numerator"], 1 << exact["token_denominator_power"]), F(1, 2))
        review = verify_field_bytes(**data)
        self.assertEqual(review["reference_gap"]["lower"], F(1, 4))
        self.assertEqual(review["reference_gap"]["upper"], F(1, 4))
        self.assertFalse(review["reference_stopped_first_order"])
        self.assertFalse(review["reference_gap"]["moving_retention_domain_used"])
        self.assertEqual(review["ideal_scientific_state"], "inconclusive")
        self.assertIsNone(review["ideal_nll_gain_lower"])

    def test_03_downward_output_error_without_recipe_trust(self):
        data = fixture(backend="downward_dyadic")
        review = verify_count_bytes(**data)
        self.assertTrue(review["downward_saved_output_error_verified"])
        self.assertFalse(review["producer_word_recipe_execution_verified"])
        record = json.loads(data["count_bytes"])
        record["saved_posteriors"][0][0] = ["0", "0", "8", "0"]
        with self.assertRaises(OracleRefusal) as error:
            verify_count_bytes(**dict(data, count_bytes=raw(record)))
        self.assertEqual(error.exception.code, "posterior_error_exceeded")
        exact = fixture()
        record = json.loads(exact["count_bytes"])
        record["saved_posteriors"][0][0] = ["8", "0", "0", "0"]
        with self.assertRaises(OracleRefusal) as error:
            verify_count_bytes(**dict(exact, count_bytes=raw(record)))
        self.assertEqual(error.exception.code, "exact_lr_mismatch")

    def test_04_bytes_identity_and_negative_claims(self):
        data = fixture()
        task, gates = self.decode(data)
        self.assertEqual(encode_gate_reference(task, gates), data["gate_bytes"])
        huge_tv = replace(gates, ideal_gate_tv_upper=(F(1, 1 << 300),) * len(gates.example_ids))
        with self.assertRaises(ContractRefusal):
            encode_gate_reference(task, huge_tv)
        with self.assertRaises(OracleRefusal) as error:
            verify_count_bytes(**dict(data, gate_bytes=data["gate_bytes"] + b" "))
        self.assertEqual(error.exception.code, "count_binding")
        for key in ("ideal_gaussian_source_verified", "numeric_precision_plan_verified", "native_execution"):
            record = json.loads(data["count_bytes"]); record[key] = True
            with self.assertRaises(OracleRefusal) as error:
                verify_count_bytes(**dict(data, count_bytes=raw(record)))
            self.assertEqual(error.exception.code, "count_scope_upgrade")
        record = json.loads(data["count_bytes"]); record["count_numerators"][0][0] = "8"
        with self.assertRaises(OracleRefusal) as error:
            verify_count_bytes(**dict(data, count_bytes=raw(record)))
        self.assertEqual(error.exception.code, "count_recomposition_mismatch")
        record = json.loads(data["count_bytes"]); record["covered_example_ids"].reverse()
        with self.assertRaises(OracleRefusal):
            verify_count_bytes(**dict(data, count_bytes=raw(record)))

    def test_05_actual_saved_field_gain_and_retention(self):
        data = fixture("alias")
        candidate = candidate_fixture(data["parent_bytes"], 3)
        root = Path(os.environ["PFT_HEAT_READER_TEST_OUTPUT"])
        self.assertTrue(root.is_absolute() and root.is_dir())
        path = root / "alias_candidate_actual.json"
        with path.open("xb") as handle:
            self.assertEqual(handle.write(candidate), len(candidate))
            handle.flush(); os.fsync(handle.fileno())
        observed = path.read_bytes()
        self.assertEqual(observed, candidate)
        review = verify_field_bytes(**data, candidate_bytes=observed)
        self.assertTrue(review["reference_update_accepted"])
        self.assertGreater(review["reference_nll_gain"]["lower"], F(1, 5))
        self.assertLess(review["reference_nll_gain"]["upper"], F(1, 4))
        self.assertEqual(review["all_domain_retention_lower"], F(1, 4))
        self.assertEqual(review["reference_selected_bytes"], observed)
        self.assertEqual(review["ideal_selected_bytes"], data["parent_bytes"])
        self.assertFalse(review["disk_readback_performed"])
        self.assertEqual(review["ideal_scientific_state"], "inconclusive")
        adverse = verify_field_bytes(**data, candidate_bytes=candidate_fixture(data["parent_bytes"], 1))
        self.assertFalse(adverse["reference_update_accepted"])
        self.assertLess(adverse["reference_nll_gain"]["upper"], F(0))
        invalid = json.loads(candidate); invalid["readout"][1] = ["4", "0"]
        with self.assertRaises(ContractRefusal):
            verify_field_bytes(**data, candidate_bytes=raw(invalid))

    def test_06_log_intervals_and_independent_budget_refusal(self):
        positive = log_ratio_bounds(2, 1, 16, OracleBudget(8192, 2000000))
        negative = log_ratio_bounds(1, 2, 16, OracleBudget(8192, 2000000))
        self.assertEqual((negative["lower"], negative["upper"]),
                         (-positive["upper"], -positive["lower"]))
        self.assertGreater(positive["lower"], F(1, 2))
        self.assertLess(positive["upper"], F(1))
        same = log_ratio_bounds(1, 1, 16, OracleBudget(8192, 2000000))
        self.assertEqual((same["lower"], same["upper"]), (F(0), F(0)))
        low = OracleBudget(8192, 1)
        with self.assertRaises(OracleRefusal) as error:
            verify_count_bytes(**fixture(), budget=low)
        self.assertEqual(error.exception.code, "oracle_work_limit")
        self.assertEqual(low.admitted, 1)
        self.assertEqual(low.attempted, 2)
        with self.assertRaises(OracleRefusal):
            log_ratio_bounds(1 << 64, 1, 32, OracleBudget(64, 10000))

    def test_07_zero_gates_ties_and_zero_total_weight_refusal(self):
        data = fixture("zero_gate")
        review = verify_count_bytes(**data)
        self.assertEqual(review["count_numerators"], ((8, 3), (0, 21)))
        self.assertEqual(review["row_checks"][0]["groups"][0]["actual_l1"], F(0))
        tied = exact_largest_remainder((1, 1, 0, 0), 2, 0, OracleBudget(8192, 10000))
        self.assertEqual(tied, (1, 0, 0, 0))
        gate = json.loads(data["gate_bytes"]); gate["mixture_numerators"][0] = ["3"]
        with self.assertRaises(ContractRefusal):
            verify_count_bytes(**dict(data, gate_bytes=raw(gate)))
        dataset = json.loads(data["dataset_bytes"])
        for row in dataset["examples"]:
            row["weight_num"] = "0"
        new_data = raw(dataset)
        task = json.loads(data["task_bytes"]); task["dataset_sha256"] = digest(new_data)
        with self.assertRaises(ContractRefusal) as error:
            verify_count_bytes(**dict(data, task_bytes=raw(task), dataset_bytes=new_data))
        self.assertEqual(error.exception.code, "zero_total_weight")
