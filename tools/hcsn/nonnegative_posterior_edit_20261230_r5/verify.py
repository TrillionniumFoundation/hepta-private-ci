"""Independent exact checking of saved fields and witnesses; no SciPy or filters."""
import os
for _name in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
    os.environ[_name] = "1"
import resource
os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
resource.setrlimit(resource.RLIMIT_AS, (1006632960, 1006632960))

import argparse
from datetime import datetime, timezone
from fractions import Fraction
import json
import math
from pathlib import Path
import platform
import struct
import sys
import time
import uuid

import numpy as np

from . import contract as C


def updown(value, up):
    result = float(value)
    if (up and Fraction.from_float(result) < value) or (not up and Fraction.from_float(result) > value):
        result = math.nextafter(result, math.inf if up else -math.inf)
    return result


def fractions(field):
    return [[Fraction.from_float(float(x)) for x in row] for row in field]


def verify(training_archive, fit_archive, directory, output_file):
    if sys.flags.optimize:
        raise ValueError("Assertions must remain enabled")
    started = time.perf_counter()
    directory = Path(directory)
    main_raw = (directory/"RESULTS.json").read_bytes()
    main = json.loads(main_raw)
    report = dict(schema="hepta.hcsn.nonnegative-posterior-independent.v1",
        execution_id=str(uuid.uuid4()), utc=datetime.now(timezone.utc).isoformat(),
        science_execution_id=main["execution_id"], result_sha256=C.sha(main_raw),
        source_commit=main["source_commit"], python=platform.python_version(), numpy=np.__version__,
        status="running", lp_calls=0, core_forward_calls=0, floating_filter_calls=0,
        integer_filter_calls=0, new_seeds=0, decoded_validation=False,
        prior_exact_q_reference_reused=True, checks={})
    try:
        assert main["status"] == "completed" and main["lp_call_attempts"] == 2
        assert main["source_unchanged"] and main["input_files_unchanged"]
        assert main["source_sha256"] == C.fingerprint()
        assert all(main[k] == 0 for k in ("core_forward_calls", "floating_filter_calls", "integer_filter_calls", "new_seeds"))
        assert not main["decoded_validation"] and not main["rms_recomputed"]
        data = C.load_inputs(training_archive, fit_archive)
        report["saved_q_reference"] = data["reference_identity"]
        field_raw = (directory/"FIELDS.npz").read_bytes()
        assert C.sha(field_raw) == main["field_archive_sha256"]
        report["field_archive_sha256"] = C.sha(field_raw)
        with np.load(directory/"FIELDS.npz", allow_pickle=False) as archive:
            fields = {name:np.array(archive[name], copy=True) for name in archive.files}
        admitted = []
        for name in C.REPRESENTATIONS:
            problem, p = data["representations"][name], main["probes"][name]
            old = fields[name+"_prior"]
            assert old.dtype == np.dtype("<f4") and old.tobytes() == problem["prior"].tobytes()
            assert p["lp_call_attempts"] == 1 and p["lp_variables"] == 12 and p["lp_inequalities"] == 354
            assert p["constraint_row_indices"] == problem["indices"].tolist()
            assert p["constraint_signs"] == problem["signs"].tolist()
            assert p["required_margins"] == problem["margins"].tolist()
            assert np.asarray(p["rms"], dtype="<f8").tobytes() == problem["rms"].tobytes()
            prior = fractions(old)
            f = Fraction.from_float
            costs = [f(float(problem["rms"][24+2*j]))+f(float(problem["rms"][25+2*j])) for j in range(12)]
            a, rhs = [], []
            for i, sign, mu in zip(problem["indices"], problem["signs"], problem["margins"]):
                a.append([int(sign)*(f(float(data["joint"][i, 2*j]))-f(float(data["joint"][i, 2*j+1]))) for j in range(12)])
                fixed = sum(f(float(problem["h"][i, j]))*(prior[1][j]-prior[0][j]) for j in range(24))
                rhs.append(f(float(mu))-int(sign)*fixed)
            claim = dict(solver_status=p["solver_status"], candidate_present=name+"_candidate" in fields,
                exact_infeasibility_proved=False, stored_field_accepted=False,
                ideal_q_margin_pass=None, combined_accepted=False)
            report["checks"][name] = claim
            witness = p["exact_farkas"]
            if witness is not None:
                k = witness["constraint_index"]
                assert p["solver_status"] == 2 and 0 <= k < 354
                assert witness["training_row_index"] == int(problem["indices"][k])
                assert Fraction(witness["multiplier_exact"]) == 1
                assert [Fraction(v) for v in witness["projections_exact"]] == a[k]
                assert Fraction(witness["positive_rhs_exact"]) == rhs[k]
                assert rhs[k] > 0 and all(v <= 0 for v in a[k])
                claim.update(exact_infeasibility_proved=True, witness_constraint_index=k,
                    infeasibility_scope="Locked old weights, nonnegative residual, saved q and weak margins; independent elementary Farkas check.")
            if not claim["candidate_present"]:
                assert not p["combined_accepted"]
                assert p["solver_status"] != 0 or "materialization_rejection" in p
                if p["solver_status"] == 0:
                    try:
                        proposed = np.asarray(p["solver_coefficients"], dtype=np.float64)
                        with np.errstate(over="ignore", invalid="ignore"):
                            cast = np.asarray(proposed*.5, dtype="<f4")
                        valid = proposed.shape == (12,) and np.isfinite(proposed).all() and np.all(proposed>=0) and np.isfinite(cast).all()
                    except (ValueError, TypeError, OverflowError):
                        valid = False
                    assert not valid
                C.write_json(output_file, report)
                continue
            assert p["solver_status"] == 0 and p["solver_success"] and witness is None
            field = fields[name+"_candidate"]
            assert field.dtype == np.dtype("<f4") and field.shape == (2, 48) and np.isfinite(field).all()
            assert field[:, :24].tobytes() == old[:, :24].tobytes()
            assert C.sha(field.tobytes()) == p["stored_field_sha256"]
            proposed = p["solver_coefficients"]
            assert len(proposed) == 12 and all(math.isfinite(v) and v >= 0 for v in proposed)
            for k, value in enumerate(proposed):
                half = struct.unpack("<f", struct.pack("<f", value*.5))[0]
                assert float(field[1, 24+2*k]) == half and float(field[0, 24+2*k]) == -half
                assert float(field[1, 25+2*k]) == -half and float(field[0, 25+2*k]) == half
            weights = fractions(field)
            delta = [weights[1][j]-weights[0][j] for j in range(48)]
            effective = [delta[24+2*j] for j in range(12)]
            assert all(v >= 0 for v in effective)
            cost = sum(f(float(problem["rms"][j]))*abs(delta[j]-prior[1][j]+prior[0][j]) for j in range(48))
            factored = sum(c*v for c, v in zip(costs, effective))
            assert cost == factored == Fraction(p["stored_check"]["cost_exact"])
            assert [Fraction(v) for v in p["stored_check"]["effective_stored_coefficients"]] == effective
            epsilon_error = data["epsilon"]*sum(abs(v) for v in delta[24:])
            gamma, underflow = Fraction(99, 2**53-99), Fraction(196, 2**1074)
            exacts, errors, predictions, old_predictions = [], [], [], []
            for i, row in enumerate(problem["design"]):
                x = [f(float(v)) for v in row]
                exact = sum(x[j]*delta[j] for j in range(48))
                old_exact = sum(x[j]*(prior[1][j]-prior[0][j]) for j in range(48))
                error = gamma*sum(abs(x[j]*weights[k][j]) for j in range(48) for k in (0, 1))+underflow
                old_error = gamma*sum(abs(x[j]*prior[k][j]) for j in range(48) for k in (0, 1))+underflow
                observed, old_observed = p["stored_scores"]["candidate"][i], p["stored_scores"]["parent"][i]
                assert math.isfinite(observed) and math.isfinite(old_observed)
                assert abs(f(observed)-exact) <= error and abs(f(old_observed)-old_exact) <= old_error
                exacts.append(exact)
                errors.append(error)
                predictions.append(1 if observed > 0 else -1)
                old_predictions.append(1 if old_observed > 0 else -1)
            failed, ideal_failed, ideal_excess = [], [], []
            for k, (i, sign, mu) in enumerate(zip(problem["indices"], problem["signs"], problem["margins"])):
                lower = int(sign)*exacts[i]-errors[i]-f(float(mu))
                if lower < 0: failed.append(k)
                ideal_excess.append(lower-epsilon_error)
                if lower-epsilon_error < 0: ideal_failed.append(k)
            budget_pass, margin_pass, ideal_pass = cost <= 4, not failed, not ideal_failed
            combined = budget_pass and margin_pass and ideal_pass
            stored = p["stored_check"]
            assert stored["old24_bytes_locked"] and stored["centered"] and stored["q_pairs_antisymmetric"]
            assert stored["nonnegative_q_coefficients"] and stored["exact_cost_factor_pass"] and stored["observed_readout_enclosed"]
            assert stored["stored_budget_pass"] == budget_pass and stored["stored_margin_pass"] == margin_pass
            assert stored["ideal_q_margin_pass"] == ideal_pass and stored["combined_accepted"] == combined == p["combined_accepted"]
            assert stored["failed_margin_indices"] == failed and stored["failed_ideal_margin_indices"] == ideal_failed
            assert stored["maximum_q_score_error_upper"] == updown(epsilon_error, True)
            assert stored["minimum_ideal_margin_excess_lower"] == updown(min(ideal_excess), False)
            dual = p["exact_dual"]
            values = [max(0., -float(v)) for v in p["solver_inequality_marginals"]]
            lam0 = [f(v) for v in values]
            projection = [sum(row[j]*v for row, v in zip(a, lam0)) for j in range(12)]
            factor = Fraction(dual["normalization_exact"])
            assert factor >= 1
            lam = [v/factor for v in lam0]
            assert all(v >= 0 for v in lam) and all(v/factor <= c for v, c in zip(projection, costs))
            bound = sum(v*t for v, t in zip(lam, rhs))
            assert bound == Fraction(dual["lower_bound_exact"])
            assert dual["weak_margin_budget_four_infeasible_proved"] == (bound > 4)
            if margin_pass: assert bound <= cost
            labels = [row["label"] for row in data["rows"]]
            metrics = p["training_metrics"]
            for kind, measured in metrics["by_kind"].items():
                indices = [i for i, row in enumerate(data["rows"]) if row["kind"] == kind]
                before = [old_predictions[i] == labels[i] for i in indices]
                after = [predictions[i] == labels[i] for i in indices]
                assert measured == dict(n=len(indices), correct_before=sum(before), correct_after=sum(after),
                    repairs=sum(b and not a for a, b in zip(before, after)),
                    regressions=sum(a and not b for a, b in zip(before, after)))
            claim.update(old24_bytes_locked=True, exact_cost_factor_pass=True,
                effective_coefficients=[str(v) for v in effective], cost_exact=str(cost),
                stored_cost_upper=updown(cost, True), exact_dual_lower_bound=str(bound),
                exact_dual_feasible=True, weak_margin_budget_four_infeasible_proved=bound > 4,
                stored_margin_pass=margin_pass, stored_budget_pass=budget_pass,
                stored_field_accepted=margin_pass and budget_pass, ideal_q_margin_pass=ideal_pass,
                combined_accepted=combined, maximum_q_score_error_upper=updown(epsilon_error, True),
                minimum_ideal_margin_excess_lower=updown(min(ideal_excess), False))
            if combined: admitted.append(name)
            C.write_json(output_file, report)
        assert admitted == main["admitted_fields"]
        report.update(status="completed", mechanical_checks_pass=True, admitted_fields=admitted)
    except Exception as error:
        report.update(status="failed", error=type(error).__name__+": "+str(error))
        raise
    finally:
        report["elapsed_seconds"] = time.perf_counter()-started
        report["scope"] = "Saved TRAIN only. Earlier exact-q qualification is reused, not rerun. No new observation, neural forward, filter or optimization; no unseen-data claim."
        C.write_json(output_file, report)
        print(json.dumps(report, separators=(",", ":"), allow_nan=False))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    for name in ("training-archive", "fit-archive", "directory", "output-file"):
        parser.add_argument("--"+name, required=True)
    args = parser.parse_args()
    verify(args.training_archive, args.fit_archive, args.directory, args.output_file)
