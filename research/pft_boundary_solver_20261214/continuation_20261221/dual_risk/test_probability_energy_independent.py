"""Independent original-space checks; no model execution or unseen panel access.

This file does not modify any solver or existing run. Its small convex oracle
uses the original variables and explicitly expanded frozen classes. The saved
candidate checks consume only the already exposed INPUTS.npz and retained runs.
"""
import argparse
import hashlib
import io
import json
import math
from pathlib import Path
import platform
import sys
import time
import unittest
from unittest.mock import patch

import numpy as np
import scipy
from scipy.optimize import minimize
from scipy.special import logsumexp

from probability_dual_risk import zero_risk_probability_candidate
import zero_risk_minimum_energy_v3 as energy_solver


ROOT = Path(__file__).resolve().parent
OBSERVATIONS = {}


def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def independent_loss_gradient(hidden, writable, frozen_classes, targets, update):
    """Direct per-class sums; independent of production CE/reduction routines."""
    q = writable.shape[1]
    full = np.column_stack((writable + hidden @ update, frozen_classes))
    conditional, shift_gradient = [], np.empty((len(full), q))
    for i, row in enumerate(full):
        relative = row - row[targets[i]]
        alternatives = math.fsum(math.exp(float(value)) for j, value in enumerate(relative)
                                 if j != targets[i])
        loss = math.log1p(alternatives)
        conditional.append(loss)
        shift_gradient[i] = np.exp(relative[:q]) / (1. + alternatives)
        shift_gradient[i, targets[i]] -= 1.
    return math.fsum(conditional), hidden.T @ shift_gradient, np.asarray(conditional)


def lower_bound_in_original_space(hidden, writable, frozen_classes, targets,
                                  protected, update, multiplier, alpha):
    loss, grad, _ = independent_loss_gradient(hidden, writable, frozen_classes, targets, update)
    nu = np.linalg.lstsq(protected.T, -(update + multiplier * grad), rcond=1e-12)[0]
    stationarity = update + multiplier * grad + protected.T @ nu
    energy = .5 * float(np.sum(update ** 2))
    equality_term = float(np.sum(nu * (protected @ update)))
    lower = energy + multiplier * (loss - alpha) + equality_term - .5 * float(np.sum(stationarity ** 2))
    return dict(loss=loss, energy=energy, lower=lower, gap=energy-lower,
                stationarity=float(np.linalg.norm(stationarity)), equality_term=equality_term)


class ProbabilityEnergyIndependentTests(unittest.TestCase):
    def test_01_analytic_whole_path_energy(self):
        cases = []
        for n in (1, 7, 33):
            rho, initial_rho = .95, .952
            hidden = np.tile([1., 1.], (n, 1))
            writable = np.zeros((n, 1))
            frozen = np.zeros(n)
            targets = np.zeros(n, dtype=np.int64)
            protection, risk = np.empty((0, 2)), np.array([[1., 0.]])
            log_p, initial_log_p = math.log(rho)/n, math.log(initial_rho)/n
            exact = log_p - math.log(-math.expm1(log_p))
            initial_value = initial_log_p - math.log(-math.expm1(initial_log_p))
            initial = np.array([[0.], [initial_value]])
            update, report = energy_solver.solve_zero_risk_minimum_energy(
                hidden, writable, frozen, targets, protection, risk, initial, rho=rho)
            self.assertTrue(report["accepted"], report)
            self.assertLess(float(np.max(np.abs(update - [[0.], [exact]]))), 2e-9)
            exact_energy = .5 * exact ** 2
            exact_multiplier = exact / (n * -math.expm1(log_p))
            self.assertLess(abs(report["energy"]-exact_energy), 2e-8)
            self.assertLess(abs(report["multiplier"]-exact_multiplier), 2e-6)
            independent = lower_bound_in_original_space(hidden, writable, frozen[:, None],
                targets, risk, update, report["multiplier"], -math.log(rho))
            self.assertLess(abs(independent["lower"]-report["dual_lower_bound"]), 2e-9)
            self.assertLessEqual(independent["lower"], exact_energy+2e-9)
            self.assertGreaterEqual(math.exp(-independent["loss"]), rho-2e-15)
            cases.append(dict(rows=n, exact_energy=exact_energy, measured_energy=report["energy"],
                              multiplier=report["multiplier"], independent=independent))
        OBSERVATIONS["analytic_whole_path"] = cases

    def test_02_writable28_and_real_frozen_class_expansion(self):
        n, q, frozen_count = 33, 28, 17
        hidden = np.tile([1., 0.], (n, 1))
        writable = np.tile(np.linspace(-.2, .2, q), (n, 1))
        frozen_classes = np.tile(np.linspace(-1., 1., frozen_count), (n, 1))
        frozen_mass = logsumexp(frozen_classes, axis=1)
        targets = np.zeros(n, dtype=np.int64)
        update, report = zero_risk_probability_candidate(hidden, writable, frozen_mass,
            targets, np.empty((0, 2)), np.array([[0., 1.]]), rho=.95, design_rho=.951)
        self.assertTrue(report["accepted"], report)
        self.assertEqual(report["margin_constraints"], n*q)
        expected_margin = math.log(q/math.expm1(-math.log(.951)/n))
        self.assertAlmostEqual(report["margin"], expected_margin, places=12)
        loss, _, conditional = independent_loss_gradient(hidden, writable, frozen_classes, targets, update)
        probability = math.exp(-loss)
        self.assertGreaterEqual(probability, .951-2e-12)
        self.assertLess(abs(loss-report["path_loss"]), 2e-12)
        self.assertFalse(report["probability_global_energy_optimum"])
        self.assertFalse(report["general_infeasibility_proven"])
        OBSERVATIONS["margin_count"] = dict(writable=q, target_in_writable=True,
            frozen_original_classes=frozen_count, augmented_groups=q+1, competitors=q,
            rows=n, constraints=report["margin_constraints"], margin=expected_margin,
            direct_45_class_path_probability=probability,
            minimum_conditional_probability=float(np.exp(-conditional).min()))

    def test_03_full_original_space_convex_oracle_and_kkt(self):
        hidden = np.array([[1., .15, .4, -.3], [.2, 1., -.2, .5]])
        writable = np.array([[-.1, .2], [.3, -.2]])
        frozen_classes = np.array([[.2, -.4], [-.1, .3]])
        frozen = logsumexp(frozen_classes, axis=1)
        targets = np.array([0, 1], dtype=np.int64)
        protection = np.array([[0., 0., 1., 0.]])
        risk = np.array([[0., 0., 0., 1.]])
        protected = np.vstack((protection, risk))
        rho, alpha = .9, -math.log(.9)
        initial, lp = zero_risk_probability_candidate(hidden, writable, frozen, targets,
            protection, risk, rho=rho, design_rho=.94)
        self.assertTrue(lp["accepted"])
        cg_records = []
        original_cg = energy_solver.cg

        def checked_cg(operator, rhs, **options):
            result, info = original_cg(operator, rhs, **options)
            eye = np.eye(operator.shape[0])
            dense = np.column_stack([operator @ eye[:, j] for j in range(len(eye))])
            cg_records.append(dict(operator=operator, dense=dense, rhs=np.asarray(rhs).copy(),
                                   solution=result.copy(), info=info))
            return result, info

        with patch.object(energy_solver, "cg", checked_cg):
            update, report = energy_solver.solve_zero_risk_minimum_energy(hidden, writable,
                frozen, targets, protection, risk, initial, rho=rho)
        self.assertTrue(report["accepted"], report)
        shape = initial.shape

        def oracle_loss(flat):
            value, grad, _ = independent_loss_gradient(hidden, writable, frozen_classes,
                                                       targets, flat.reshape(shape))
            return value, grad.ravel()

        equality = np.kron(protected, np.eye(shape[1]))
        oracle = minimize(lambda x: .5*float(x@x), initial.ravel(), jac=lambda x:x,
            method="SLSQP", constraints=[
                dict(type="eq", fun=lambda x:equality@x, jac=lambda x:equality),
                dict(type="ineq", fun=lambda x:alpha-oracle_loss(x)[0],
                     jac=lambda x:-oracle_loss(x)[1])],
            options=dict(ftol=5e-13, maxiter=500, disp=False))
        oracle_update = oracle.x.reshape(shape)
        oracle_energy = .5*float(oracle.x@oracle.x)
        self.assertLessEqual(oracle_loss(oracle.x)[0], alpha+5e-12)
        self.assertLess(float(np.linalg.norm(equality@oracle.x)), 1e-10)
        self.assertLess(abs(oracle_energy-report["energy"]), 3e-8)
        self.assertLess(float(np.linalg.norm(oracle_update-update)), 2e-5)
        independent = lower_bound_in_original_space(hidden, writable, frozen_classes,
            targets, protected, update, report["multiplier"], alpha)
        self.assertLess(abs(independent["lower"]-report["dual_lower_bound"]), 2e-9)
        self.assertLessEqual(independent["lower"], oracle_energy+2e-8)
        self.assertLess(independent["stationarity"], 1e-7)
        self.assertGreater(len(cg_records), 0, "fixture must exercise the actual Newton-CG path")
        linear_checks = []
        for j in range(0, len(cg_records), 2):
            left, right = cg_records[j:j+2]
            matrix = left["dense"]
            self.assertLess(float(np.linalg.norm(matrix-matrix.T)), 1e-11)
            self.assertGreaterEqual(float(np.linalg.eigvalsh(matrix).min()), 1.-1e-11)
            self.assertIs(left["operator"], right["operator"])
            self.assertEqual(left["info"], 0)
            self.assertEqual(right["info"], 0)
            gradient, residual = right["rhs"], left["rhs"]
            boundary = report["kkt_refinement"]["steps"][j//2]["boundary_error"]
            block = np.block([[matrix, gradient[:, None]],
                              [gradient[None, :], np.zeros((1, 1))]])
            dense_step = np.linalg.solve(block, -np.r_[residual, boundary])
            a, b = left["solution"], right["solution"]
            delta_mu = (boundary-float(gradient@a))/float(gradient@b)
            schur_step = np.r_[-a-delta_mu*b, delta_mu]
            discrepancy = float(np.linalg.norm(dense_step-schur_step))
            self.assertLess(discrepancy, 2e-9)
            linear_checks.append(dict(size=len(gradient), dense_schur_discrepancy=discrepancy,
                minimum_hessian_eigenvalue=float(np.linalg.eigvalsh(matrix).min())))
        OBSERVATIONS["full_space_oracle"] = dict(oracle_success=bool(oracle.success),
            oracle_message=str(oracle.message), oracle_energy=oracle_energy,
            solver_energy=report["energy"], update_difference=float(np.linalg.norm(oracle_update-update)),
            independent=independent, newton_linear_checks=linear_checks)

    def test_04_saved_candidates_original_coordinates_and_f32_gate(self):
        with np.load(ROOT/"inputs/INPUTS.npz", allow_pickle=False) as archive:
            data = {key:archive[key].copy() for key in archive.files}
        mapping = {int(token): j for j, token in enumerate(data["writable"])}
        targets = np.array([mapping[int(token)] for token in data["targets"]], dtype=np.int64)
        hidden, writable = data["teacher_hidden"].astype(float), data["teacher_writable_logits"].astype(float)
        frozen = data["teacher_frozen_logsumexp"].astype(float)[:, None]
        raw_risk = np.vstack((data["calibration_hidden"], data["transfer_hidden"])).astype(float)
        factor = raw_risk/np.sqrt(len(raw_risk))
        protection = data["protection_hidden"].astype(float)
        protected = np.vstack((protection, factor))
        parent = data["parent_rows"].astype(float)
        results = {}
        for folder in ("zero_risk_local_v1", "zero_risk_minimum_energy_local_v1",
                       "zero_risk_minimum_energy_local_v2", "zero_risk_minimum_energy_local_v3",
                       "zero_risk_design_energy_local_v1"):
            result = json.loads((ROOT/folder/"RESULTS.json").read_text())
            with np.load(ROOT/folder/"CANDIDATE.npz", allow_pickle=False) as archive:
                ideal, stored = archive["ideal_update"].copy(), archive["fp32_cache_update"].copy()
            expected_stored = (parent+ideal.T).astype(np.float32).astype(float).T-parent.T
            self.assertTrue(np.array_equal(expected_stored, stored))
            ideal_loss, _, _ = independent_loss_gradient(hidden, writable, frozen, targets, ideal)
            stored_loss, _, _ = independent_loss_gradient(hidden, writable, frozen, targets, stored)
            risk = math.fsum(float(np.dot(row@stored, row@stored)) for row in raw_risk)/(2*len(raw_risk))
            protection_max = max(float(np.max(np.abs(row@stored))) for row in protection)
            probability = math.exp(-stored_loss)
            candidate = result["fp32_cache_candidate"]
            self.assertLess(abs(probability-candidate["path_probability"]), 2e-12)
            self.assertLess(abs(risk-candidate["risk96"]), 1e-18)
            self.assertLess(abs(protection_max-candidate["protection"]["max_abs_writable_logit_change"]), 2e-12)
            optimization = result.get("optimization")
            accepted = bool(result["constructor"]["accepted"]) if optimization is None else bool(optimization["accepted"])
            joint = accepted and probability >= .95 and risk <= .000025 and protection_max <= 1e-5
            self.assertEqual(joint, result["fp32_cache_joint_gate"])
            entry = dict(optimizer_accepted=accepted, ideal_path_probability=math.exp(-ideal_loss),
                         fp32_probability=probability, fp32_risk96=risk,
                         fp32_protection_max=protection_max, joint_gate=joint,
                         ideal_energy=.5*float(np.sum(ideal**2)))
            if optimization is not None:
                independent = lower_bound_in_original_space(hidden, writable, frozen, targets,
                    protected, ideal, optimization["multiplier"], -math.log(optimization["rho"]))
                self.assertLess(abs(independent["lower"]-optimization["dual_lower_bound"]), 2e-10)
                self.assertLess(abs(independent["stationarity"]-optimization["original_stationarity_norm"]), 2e-10)
                self.assertFalse(optimization["global_energy_optimum_for_positive_risk_budget"])
                entry["independent_original_space"] = independent
            results[folder] = entry
        self.assertFalse(results["zero_risk_minimum_energy_local_v1"]["optimizer_accepted"])
        self.assertFalse(results["zero_risk_minimum_energy_local_v2"]["optimizer_accepted"])
        self.assertTrue(results["zero_risk_minimum_energy_local_v3"]["optimizer_accepted"])
        self.assertTrue(results["zero_risk_design_energy_local_v1"]["joint_gate"])
        self.assertGreater(results["zero_risk_design_energy_local_v1"]["fp32_probability"]-.95, .0009)
        self.assertLess(results["zero_risk_design_energy_local_v1"]["ideal_energy"],
                        results["zero_risk_local_v1"]["ideal_energy"])
        OBSERVATIONS["retained_candidates"] = results

    def test_05_design_rho_is_not_original_rho_optimum(self):
        original_path = ROOT/"zero_risk_minimum_energy_local_v3/RESULTS.json"
        design_path = ROOT/"zero_risk_design_energy_local_v1/RESULTS.json"
        original = json.loads(original_path.read_text())["optimization"]
        design = json.loads(design_path.read_text())["optimization"]
        bound = json.loads((ROOT/"zero_risk_design_energy_local_v1/ORIGINAL_RHO95_BOUND.json").read_text())
        translated = design["dual_lower_bound"] + design["multiplier"]*(math.log(.95)-math.log(.951))
        best = max(translated, original["dual_lower_bound"])
        gap = design["energy"]-best
        self.assertAlmostEqual(translated, bound["design_candidate_original_problem_dual_lower_bound"], places=11)
        self.assertAlmostEqual(gap, bound["gap_to_best_original_lower_bound"], places=11)
        self.assertAlmostEqual(gap/best, bound["relative_gap_to_best_original_lower_bound"], places=12)
        self.assertGreater(gap, 0.)
        self.assertLess(gap/best, .00471)
        self.assertFalse(bound["exact_original_objective_minimizer_claim"])
        self.assertFalse(bound["strict_interval_bound"])
        self.assertEqual(bound["original_result_sha256"], sha256(original_path))
        self.assertEqual(bound["design_result_sha256"], sha256(design_path))
        OBSERVATIONS["design_vs_original_target"] = dict(design_energy=design["energy"],
            translated_original_lower_bound=translated, retained_original_lower_bound=best,
            design_candidate_gap=gap, relative_gap=gap/best)


def source_and_retained_files():
    files = [Path(__file__).resolve(), ROOT/"probability_dual_risk.py",
             ROOT/"zero_risk_minimum_energy.py", ROOT/"zero_risk_minimum_energy_v2.py",
             ROOT/"zero_risk_minimum_energy_v3.py", ROOT/"run_zero_risk_study.py",
             ROOT/"run_zero_risk_minimum_energy_v3.py", ROOT/"run_zero_risk_design_energy.py",
             ROOT/"inputs/INPUTS.npz", energy_solver.V2/"path_probability_floor.py",
             energy_solver.V2/"newton_cg_refinement.py"]
    for folder in ("zero_risk_local_v1", "zero_risk_minimum_energy_local_v1",
                   "zero_risk_minimum_energy_local_v2", "zero_risk_minimum_energy_local_v3",
                   "zero_risk_design_energy_local_v1"):
        files.extend([ROOT/folder/"RESULTS.json", ROOT/folder/"CANDIDATE.npz", ROOT/folder/"PROTOCOL.json"])
    files.append(ROOT/"zero_risk_design_energy_local_v1/ORIGINAL_RHO95_BOUND.json")
    return files


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", required=True, help="New output directory; existing receipts are not overwritten")
    args = parser.parse_args()
    output = Path(args.output).resolve()
    output.mkdir(parents=True, exist_ok=False)
    started = time.monotonic()
    before = {str(path.relative_to(ROOT)) if path.is_relative_to(ROOT) else str(path):sha256(path)
              for path in source_and_retained_files()}
    stream = io.StringIO()
    suite = unittest.defaultTestLoader.loadTestsFromTestCase(ProbabilityEnergyIndependentTests)
    result = unittest.TextTestRunner(stream=stream, verbosity=2).run(suite)
    after = {str(path.relative_to(ROOT)) if path.is_relative_to(ROOT) else str(path):sha256(path)
             for path in source_and_retained_files()}
    receipt = dict(schema="hepta.pft.independent-probability-energy-review.v1",
        python=sys.version, platform=platform.platform(), numpy=np.__version__, scipy=scipy.__version__,
        tests_run=result.testsRun, failures=len(result.failures), errors=len(result.errors),
        successful=bool(result.wasSuccessful() and before==after),
        source_and_retained_artifacts_unchanged=before==after, source_and_input_sha256=before,
        no_fresh64_access=True, new_model_forward_calls=0, new_network_backprop_calls=0,
        existing_solver_or_study_reruns=0, independent_small_synthetic_solves=True,
        observations=OBSERVATIONS, wall_seconds=time.monotonic()-started)
    (output/"RECEIPT.json").write_text(json.dumps(receipt, indent=2, allow_nan=False)+"\n")
    (output/"TEST_LOG.txt").write_text(stream.getvalue())
    print(stream.getvalue(), end="")
    print(json.dumps({key:receipt[key] for key in ("successful", "tests_run", "failures", "errors",
          "source_and_retained_artifacts_unchanged", "wall_seconds")}, indent=2))
    raise SystemExit(0 if receipt["successful"] else 1)
