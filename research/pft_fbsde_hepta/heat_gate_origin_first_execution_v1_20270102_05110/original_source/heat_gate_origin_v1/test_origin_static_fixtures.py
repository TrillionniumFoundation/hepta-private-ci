"""Fixed source-origin tests. The root's separately frozen once run executes them."""
import json
import unittest
from fractions import Fraction as F

from common_dyadic_heat_v1.heat_contract_types import ContractRefusal
from common_dyadic_heat_v1.heat_independent_budget import OracleBudget, OracleRefusal
from .origin_rational_exp import stable_exp_bounds
from .origin_reconstruct import verify_gate_origin_bytes
from .origin_ideal_reader import verify_ideal_field_bytes
from .origin_fixtures import fixture, origin_arguments, anchor_candidate, raw, digest, rat


class GateOriginTests(unittest.TestCase):
    def test_01_anchor_origin_and_ideal_gain(self):
        data = fixture("anchor")
        candidate = anchor_candidate(data["parent_bytes"])
        result = verify_ideal_field_bytes(**data, candidate_bytes=candidate)
        origin = result["origin_review"]
        self.assertEqual(origin["mean_joint_tv_upper"], F(0))
        self.assertEqual(origin["points"][0]["exponential_branch_counts"],
                         {"zero_anchor": 2, "proved_tail": 0, "finite_taylor": 0})
        self.assertTrue(origin["source_precision_sufficient"])
        self.assertTrue(result["ideal_update_accepted"])
        self.assertEqual(result["ideal_selected_bytes"], candidate)
        self.assertEqual(result["ideal_nll_gain"]["reference_to_ideal_fee"], F(0))
        self.assertGreater(result["ideal_nll_gain"]["lower"], F(1, 3))
        self.assertLess(result["ideal_nll_gain"]["upper"], F(1, 2))
        self.assertEqual(result["all_domain_retention_lower"], F(1, 2))
        self.assertEqual(result["reference_review"]["ideal_scientific_state"], "inconclusive")
        self.assertFalse(result["external_encoder_execution_verified"])
        self.assertFalse(result["disk_readback_performed"])
        self.assertEqual(result["ideal_count_l1_error_upper"], F(0))

    def test_02_repeated_centers_real_grid_error(self):
        data = fixture("repeat")
        result = verify_gate_origin_bytes(**origin_arguments(data))
        self.assertEqual(result["mean_joint_tv_upper"], F(1, 24))
        self.assertTrue(result["source_precision_sufficient"])
        self.assertFalse(result["points"][0]["declared_tv_supported_by_this_bound"])
        self.assertFalse(result["declared_tv_used_as_trusted_error"])
        smaller = json.loads(data["reader_plan_bytes"]); smaller["max_joint_tv"] = rat(1, 32)
        result_small = verify_gate_origin_bytes(**dict(origin_arguments(data),
                                                       reader_plan_bytes=raw(smaller)))
        self.assertEqual(result_small["mean_joint_tv_upper"], F(1, 24))
        self.assertFalse(result_small["source_precision_sufficient"])
        self.assertEqual(result_small["status"], "inconclusive_precision")
        self.assertFalse(result_small["producer_plan_digest_matches_reader_plan"])
        changed = json.loads(data["gate_bytes"]); changed["ideal_gate_tv_upper"] = [rat(1, 8)]
        claimed = verify_gate_origin_bytes(**dict(origin_arguments(data), gate_bytes=raw(changed)))
        self.assertEqual(claimed["mean_joint_tv_upper"], F(1, 24))
        self.assertTrue(claimed["points"][0]["declared_tv_supported_by_this_bound"])

    def test_03_outer_scale_must_not_disappear(self):
        data = fixture("outer_scale")
        result = verify_gate_origin_bytes(**origin_arguments(data))
        self.assertEqual(result["points"][0]["heat_width"], F(1))
        self.assertEqual(result["points"][0]["mixture_denominator_anchor"], F(1, 2))
        self.assertGreater(result["mean_joint_tv_upper"], F(3, 10))
        self.assertFalse(result["source_precision_sufficient"])
        self.assertEqual(result["status"], "inconclusive_precision")
        self.assertEqual(result["points"][0]["exponential_branch_counts"],
                         {"zero_anchor": 3, "proved_tail": 0, "finite_taylor": 1})

    def test_04_finite_exp_branches_and_refusals(self):
        zero = stable_exp_bounds(F(0), 8, OracleBudget(8192, 2000000))
        self.assertEqual((zero["lower"], zero["upper"], zero["taylor_terms"]), (F(1), F(1), 0))
        tail = stable_exp_bounds(F(8), 8, OracleBudget(8192, 2000000))
        self.assertEqual((tail["lower"], tail["upper"]), (F(0), F(1, 256)))
        half = stable_exp_bounds(F(1, 2), 8, OracleBudget(8192, 2000000))
        self.assertEqual(half["branch"], "finite_taylor")
        self.assertEqual(half["taylor_terms"], 48)
        self.assertGreater(half["lower"], F(1, 2))
        self.assertLess(half["upper"], F(1))
        self.assertLessEqual(half["width"], F(1, 256))
        for invalid in (F(-1), 0, False, 0.5):
            with self.assertRaises(OracleRefusal):
                stable_exp_bounds(invalid, 8, OracleBudget(8192, 2000000))
        with self.assertRaises(OracleRefusal):
            stable_exp_bounds(F(1), 129, OracleBudget(8192, 2000000))
        with self.assertRaises(OracleRefusal):
            stable_exp_bounds(F(1 << 64), 8, OracleBudget(64, 10000))

    def test_05_original_bytes_and_plan_binding(self):
        data = fixture("anchor")
        changed_data = json.loads(data["dataset_bytes"])
        changed_data["examples"][0]["x"] = [rat(1)]
        with self.assertRaises(ContractRefusal):
            verify_gate_origin_bytes(**dict(origin_arguments(data), dataset_bytes=raw(changed_data)))
        new_bytes = raw(changed_data)
        task = json.loads(data["task_bytes"]); task["dataset_sha256"] = digest(new_bytes)
        with self.assertRaises(ContractRefusal) as error:
            verify_gate_origin_bytes(**dict(origin_arguments(data),
                                            task_bytes=raw(task), dataset_bytes=new_bytes))
        self.assertEqual(error.exception.code, "gate_binding")
        time_task = json.loads(data["task_bytes"]); time_task["training_time"] = rat(1)
        with self.assertRaises(ContractRefusal):
            verify_gate_origin_bytes(**dict(origin_arguments(data), task_bytes=raw(time_task)))
        with self.assertRaises(OracleRefusal) as error:
            verify_ideal_field_bytes(**dict(data, gate_bytes=data["gate_bytes"] + b" "),
                                     candidate_bytes=anchor_candidate(data["parent_bytes"]))
        self.assertEqual(error.exception.code, "count_binding")
        self.assertGreater(error.exception.origin_accounting_at_raise["admitted"], 0)
        nonunit = verify_gate_origin_bytes(**origin_arguments(fixture("nonunit_ell")))
        self.assertEqual(nonunit["points"][0]["heat_width"], F(5))

    def test_06_zero_weight_rows_and_spent_refusal_budget(self):
        data = fixture("zero_weight")
        result = verify_gate_origin_bytes(**origin_arguments(data))
        self.assertEqual(result["all_example_ids"], ("origin0", "zero1"))
        self.assertTrue(result["all_original_query_rows_recomputed"])
        self.assertEqual(len(result["points"]), 2)
        self.assertTrue(result["points"][1]["zero_weight"])
        self.assertEqual(result["points"][1]["exponential_branch_counts"]["zero_anchor"], 2)
        low = OracleBudget(8192, 1)
        with self.assertRaises(OracleRefusal) as error:
            verify_gate_origin_bytes(**origin_arguments(data), budget=low)
        self.assertEqual(error.exception.code, "oracle_work_limit")
        self.assertEqual((low.attempted, low.admitted), (2, 1))
        self.assertEqual(error.exception.origin_accounting_at_raise["attempted"], 2)
        with self.assertRaises(ContractRefusal) as error:
            verify_gate_origin_bytes(**dict(origin_arguments(data), reader_plan_bytes=b" " * 4097))
        self.assertGreaterEqual(error.exception.origin_accounting_at_raise["admitted"], 2)
        plan = json.loads(data["reader_plan_bytes"]); plan["exp_bits"] = 4
        with self.assertRaises(OracleRefusal) as error:
            verify_gate_origin_bytes(**dict(origin_arguments(data), reader_plan_bytes=raw(plan)))
        self.assertEqual(error.exception.code, "origin_plan_precision")
        zero_data = json.loads(data["dataset_bytes"])
        for row in zero_data["examples"]:
            row["weight_num"] = "0"
        zero_bytes = raw(zero_data)
        task = json.loads(data["task_bytes"]); task["dataset_sha256"] = digest(zero_bytes)
        with self.assertRaises(ContractRefusal) as error:
            verify_gate_origin_bytes(**dict(origin_arguments(data), task_bytes=raw(task),
                                            dataset_bytes=zero_bytes))
        self.assertEqual(error.exception.code, "zero_total_weight")
