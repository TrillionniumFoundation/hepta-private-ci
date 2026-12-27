"""Independent pure-logic checks; no real model, dataset, calibration or evaluation."""
import copy
import pathlib
import sys
import tempfile
import types
import unittest
from unittest import mock

import numpy as np

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import confirmation_common as common


def grid_rows(method="N"):
    return [dict(id=method + "_rho" + format(rho, ".0e") + "_beta" + str(beta),
                 method=method, rho=rho, beta=beta) for rho, beta in common.GRID]


def diagnostic_pairs():
    d, n = {}, {}
    for key in common.GRID:
        d[key] = {mode + "_diagnostics": {"JD": 1., "JB": 4., "D_suboptimality_bound": 0.}
                  for mode in ("ideal", "installed")}
        n[key] = {mode + "_diagnostics": {"JD": 3., "JB": 2., "B_suboptimality_bound": 0.}
                  for mode in ("ideal", "installed")}
    return d, n


class CommonRiskChecks(unittest.TestCase):
    def test_distinct_profile_and_complete_token_arithmetic(self):
        self.assertNotEqual(common.PROFILE, common.ORIGINAL_PROFILE)
        self.assertNotEqual(common.PROFILE, common.NEWTON_PROFILE)
        arm = (512 + 128) * 128 + 32 * sum(range(128, 140)) + 2 * 16 * 128
        self.assertEqual((arm, common.ARM_TOKEN_MAXIMUM), (137280, 137280))
        self.assertEqual(common.ADDITIONAL_TOKEN_MAXIMUM, 2 * arm)
        self.assertEqual(common.CUMULATIVE_TOKEN_MAXIMUM,
                         common.ORIGINAL_SCIENTIFIC_TOKEN_MAXIMUM + 2 * arm)

    def test_grid_rejects_omission_duplicates_misbound_ids_and_boolean_beta(self):
        rows = grid_rows()
        self.assertEqual(len(common.grid_index(rows)), 9)
        cases = [rows[:-1], rows + [rows[0]]]
        for field, value in (("id", "N_rho1e-06_beta999"), ("beta", True)):
            changed = copy.deepcopy(rows)
            changed[0][field] = value
            cases.append(changed)
        for case in cases:
            with self.assertRaises(ValueError):
                common.grid_index(case)

    def test_reserved_budget_includes_audit_and_rejects_unknown_work(self):
        valid = dict(all_actual_oracle_calls_so_far=9998,
                     original_objective_postchecks_consumed=1,
                     remaining_reserved_installed_objective_postchecks=1,
                     fit={"core_oracle_calls": 9997})
        before = copy.deepcopy(valid)
        self.assertEqual(common.installed_postcheck_budget(valid, 1), 10000)
        self.assertEqual(valid, before)
        cases = [dict(valid, all_actual_oracle_calls_so_far=None),
                 dict(valid, all_actual_oracle_calls_so_far=9997),
                 dict(valid, original_objective_postchecks_consumed=0),
                 dict(valid, remaining_reserved_installed_objective_postchecks=0),
                 dict(valid, all_actual_oracle_calls_so_far=9999, fit={"core_oracle_calls": 9998})]
        for case in cases:
            with self.assertRaises(ValueError):
                common.installed_postcheck_budget(case, 1)
        for bad in (-1, None, True):
            with self.assertRaises(ValueError):
                common.installed_postcheck_budget(valid, bad)

    def test_tie_break_and_installed_gradient_remains_diagnostic(self):
        rows = grid_rows()
        for row in rows:
            row.update(eligible=True, calibration={"adaptation": {"nll": 4.}},
                       installation={"installed_delta_frobenius": 1.},
                       installed_diagnostics={"relative_original_B_gradient": 1e30})
        self.assertEqual(common.choose(rows), "N_rho1e-01_beta256")
        rows[0]["installation"]["installed_delta_frobenius"] = .5
        self.assertEqual(common.choose(rows), rows[0]["id"])
        rows[1]["calibration"]["adaptation"]["nll"] = 3.
        self.assertEqual(common.choose(rows), rows[1]["id"])
        for row in rows:
            row["eligible"] = False
        self.assertEqual(common.choose(rows), "parent")

    def test_crossbounds_both_directions_and_all_eighteen_modes(self):
        d, n = diagnostic_pairs()
        result = common.cross_bounds(d, n)
        self.assertEqual(len(result), 18)
        self.assertTrue(all(row["cross_bounds_pass"] for row in result))
        self.assertTrue(all(row["D_cross_bound_residual"] == -2. for row in result))
        self.assertTrue(all(row["N_cross_bound_residual"] == -2. for row in result))
        key = common.GRID[0]
        d[key]["ideal_diagnostics"].update(JD=5., D_suboptimality_bound=.5)
        n[key]["installed_diagnostics"].update(JB=5., B_suboptimality_bound=.5)
        result = common.cross_bounds(d, n)
        self.assertFalse(result[0]["cross_bounds_pass"])
        self.assertFalse(result[1]["cross_bounds_pass"])
        self.assertTrue(all(row["cross_bounds_pass"] for row in result[2:]))

    def test_crossbounds_tolerance_missing_nonfinite_and_negative_bound(self):
        d, n = diagnostic_pairs()
        key = common.GRID[0]
        d[key]["ideal_diagnostics"]["JD"] = 3. + 3e-10
        n[key]["ideal_diagnostics"]["B_suboptimality_bound"] = 1e9
        result = common.cross_bounds(d, n)
        self.assertAlmostEqual(result[0]["floating_comparison_tolerance"], 4e-10)
        self.assertTrue(result[0]["cross_bounds_pass"])
        d[key]["ideal_diagnostics"]["JD"] = 3. + 5e-10
        self.assertFalse(common.cross_bounds(d, n)[0]["cross_bounds_pass"])
        for update in ({"JD": float("nan")}, {"JD": float("inf")},
                       {"JD": 1., "D_suboptimality_bound": -1.}):
            d, n = diagnostic_pairs()
            d[key]["ideal_diagnostics"].update(update)
            self.assertFalse(common.cross_bounds(d, n)[0]["cross_bounds_pass"])
        d, n = diagnostic_pairs()
        del n[key]["installed_diagnostics"]
        result = common.cross_bounds(d, n)
        self.assertEqual(len(result), 18)
        self.assertFalse(result[1]["available"])
        self.assertFalse(result[1]["cross_bounds_pass"])


    def test_started_fsync_precedes_loader_and_failure_blocks_reentry(self):
        with tempfile.TemporaryDirectory(prefix="pft_marker_logic_") as temporary:
            out = pathlib.Path(temporary) / "evaluation"
            events = []
            actual_fsync = common.os.fsync
            def recorded_fsync(fd):
                events.append("fsync")
                actual_fsync(fd)
            def loader():
                events.append("loader")
                self.assertEqual(common.strict_json(out / "STARTED.json"), {"sealed": True})
                raise RuntimeError("synthetic loader failure; no data opened")
            with mock.patch.object(common.os, "fsync", side_effect=recorded_fsync):
                with self.assertRaises(RuntimeError):
                    common.begin_then_load(out, "STARTED.json", {"sealed": True}, loader)
            self.assertEqual(events, ["fsync", "fsync", "loader"])
            with self.assertRaises(FileExistsError):
                common.begin_then_load(out, "STARTED.json", {"sealed": True}, loader)
            self.assertEqual(events, ["fsync", "fsync", "loader"])

    def test_failed_marker_fsync_never_calls_loader(self):
        with tempfile.TemporaryDirectory(prefix="pft_marker_logic_") as temporary:
            out = pathlib.Path(temporary) / "evaluation"
            calls = []
            with mock.patch.object(common.os, "fsync", side_effect=OSError("synthetic fsync failure")):
                with self.assertRaises(OSError):
                    common.begin_then_load(out, "STARTED.json", {}, lambda: calls.append("loader"))
            self.assertEqual(calls, [])
            with self.assertRaises(FileExistsError):
                common.begin_then_load(out, "STARTED.json", {}, lambda: calls.append("loader"))

    def test_failed_forward_preserves_attempts_separately_from_successes(self):
        class FakeObserver:
            def __init__(self, model):
                self.counts, self.invocations = {}, 0
            def batches(self, contexts, stage, batch_size=16):
                self.invocations += 1
                if self.invocations == 2:
                    raise RuntimeError("synthetic second-chunk failure")
                entry = self.counts.setdefault(stage, {"batches": 0, "prompts": 0, "input_token_visits": 0})
                entry["batches"] += 1
                entry["prompts"] += len(contexts)
                entry["input_token_visits"] += int(contexts.size)
                yield 0, np.zeros((len(contexts), 2)), np.zeros((len(contexts), 3))
        observer = common.attempted_observer(types.SimpleNamespace(Observer=FakeObserver), None)
        with self.assertRaises(RuntimeError):
            list(observer.batches(np.zeros((33, 128), dtype=np.int64), "synthetic"))
        self.assertEqual(observer.counts["synthetic"]["input_token_visits"], 16 * 128)
        self.assertEqual(observer.attempts["synthetic"]["input_token_visits"], 32 * 128)
        self.assertEqual(observer.attempts["synthetic"]["batches"], 2)

    def test_failed_readout_preserves_attempted_rows_and_elapsed_time(self):
        calls, attempts = [], {}
        def readout(model, hidden):
            calls.append(len(hidden))
            if len(calls) == 2:
                raise RuntimeError("synthetic readout failure")
            return np.zeros((len(hidden), 3)), .125
        with mock.patch.object(common.time, "perf_counter", side_effect=[10., 11., 20., 23.]):
            with self.assertRaises(RuntimeError):
                common.counted_readout(types.SimpleNamespace(readout=readout), None,
                                       np.zeros((33, 2)), "synthetic", attempts)
        self.assertEqual(attempts["synthetic"], {
            "attempted_batches": 2, "attempted_rows": 32,
            "completed_batches": 1, "completed_rows": 16, "attempted_seconds": 4.})

    def test_retention_exact_boundaries_and_nan_fail_closed(self):
        passing = {"protection": {"nll_increase": .01,
                                  "mean_kl_parent_to_candidate": .01, "top1_changes": 1}}
        self.assertTrue(common.retained(passing))
        for field, bad in (("nll_increase", .01000000001),
                           ("mean_kl_parent_to_candidate", .01000000001),
                           ("top1_changes", 2), ("nll_increase", float("nan"))):
            changed = copy.deepcopy(passing)
            changed["protection"][field] = bad
            self.assertFalse(common.retained(changed))


if __name__ == "__main__":
    unittest.main(verbosity=2)
