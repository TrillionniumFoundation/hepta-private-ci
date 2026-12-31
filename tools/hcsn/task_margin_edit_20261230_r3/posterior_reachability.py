"""Two frozen 48-feature TRAIN probes sharing one posterior-bank replay."""
import argparse
from datetime import datetime, timezone
from fractions import Fraction
import gzip
import hashlib
import io
import json
import os
from pathlib import Path
import platform
import time
import uuid
import zipfile

import numpy as np
import scipy
from scipy.optimize import linprog

from . import posterior_bank
from .posterior_guard import certify, materialize, outward, score

TRAIN_ARCHIVE_SHA = "7d03df964ae56ff132114e5fba45355f45c3fed0d90791f373cd9bb21486f5c9"
OLD_REACH_ARCHIVE_SHA = "e7a002482412bcfe0174d25d32dae52f4523d4a99126ca61a990e9f13a1d8680"
OLD_REACH_RESULT_SHA = "9298b6233fffa46069e07d7472144e0fb31ed06711acde3805318e3cd9a8fcc4"
SOLVER_OPTIONS = dict(presolve=True, maxiter=10000, time_limit=10.,
    primal_feasibility_tolerance=1e-9, dual_feasibility_tolerance=1e-9,
    simplex_dual_edge_weight_strategy="steepest-devex")
BUDGET, MARGIN_BUFFER, SCORE_TOLERANCE = 4., 1.1, 1e-12
LP_CALLS = 0


def exact_dual_bound(signed_features, required, prior, rms, multipliers):
    """Construct an exact feasible dual lower bound in raw stored-feature units.

    min sum_j rms_j |delta_w_j| with A delta_w >= required-A w0
    has dual lambda>=0, |A.T lambda|<=rms. Nonnegative candidate
    multipliers are divided by a rigorously computed common scale.
    """
    f = Fraction.from_float
    a = [[f(float(v)) for v in row] for row in signed_features]
    mu = [f(float(v)) for v in required]
    weights = [f(float(prior[1, j])) - f(float(prior[0, j])) for j in range(48)]
    scales = [f(float(v)) for v in rms]
    unscaled = np.maximum(np.asarray(multipliers, dtype=np.float64), 0.)
    if unscaled.shape != (len(a),) or not np.isfinite(unscaled).all():
        raise ValueError("Finite multiplier per named constraint required")
    lam = [f(float(v)) for v in unscaled]
    projection = [sum(row[j] * value for row, value in zip(a, lam)) for j in range(48)]
    factor = max([Fraction(1)] + [abs(v) / s for v, s in zip(projection, scales)])
    normalized = [v / factor for v in lam]
    bound = sum(value * (target - sum(x * w for x, w in zip(row, weights)))
                for value, target, row in zip(normalized, mu, a))
    valid = (all(value >= 0 for value in normalized)
             and all(abs(v / factor) <= s for v, s in zip(projection, scales)))
    if not valid:
        raise AssertionError("Constructed dual inequalities did not hold exactly")
    return dict(
        unscaled_nonnegative_multipliers=unscaled.tolist(),
        normalization_exact=str(factor), lower_bound_exact=str(bound),
        lower_bound_rounded_down=outward(bound, -1),
        exact_dual_inequalities_verified=valid,
        required_margin_budget_four_infeasible_proved=bound > Fraction(4),
        proof_scope="Exact real dot products on these stored F64 feature rows, stored F32 prior and named F64 RMS metric. Not an unrounded-state or population impossibility theorem.")



def probe(name, rows, prior24, old_plan, joint, new_rms, result_tree, fields, save, save_fields):
    global LP_CALLS
    started = time.perf_counter()
    info = dict(representation=name+"_plus_joint_posterior", phase="preparing", lp_call_attempts=0)
    result_tree["probes"][name] = info
    save()
    h24 = np.asarray([r["features"][name] for r in rows], dtype=np.float64)
    old_rms = np.asarray(old_plan["rms"], dtype=np.float64)
    assert np.array_equal(old_rms, np.sqrt(np.maximum(np.mean(h24*h24, axis=0), 1e-12)))
    h, rms = np.column_stack((h24, joint)), np.r_[old_rms, new_rms]
    prior = np.zeros((2, 48), dtype="<f4")
    prior[:, :24] = prior24
    ids = np.asarray(old_plan["constraint_row_indices"], dtype=np.int64)
    signs = np.asarray(old_plan["constraint_signs"], dtype=np.int64)
    required = np.asarray(old_plan["required_margins"], dtype=np.float64)
    assert len(ids) == 354 and not np.any(prior[:, 24:])
    belief = np.asarray([r["scores"]["unknown_bayes"] for r in rows])
    assert int(np.sum(signs*belief[ids] < required)) == 16
    x, beta0 = h/rms, rms*(prior[1].astype(float)-prior[0].astype(float))
    a, rhs = np.zeros((len(ids)+96, 96)), np.empty(len(ids)+96)
    a[:len(ids), :48] = -signs[:, None]*x[ids]
    rhs[:len(ids)] = -MARGIN_BUFFER*required
    a[len(ids):len(ids)+48, :48], a[len(ids):len(ids)+48, 48:] = np.eye(48), -np.eye(48)
    rhs[len(ids):len(ids)+48] = beta0
    a[len(ids)+48:, :48], a[len(ids)+48:, 48:] = -np.eye(48), -np.eye(48)
    rhs[len(ids)+48:] = -beta0
    info.update(representation=name+"_plus_joint_posterior",
        selected_seeds=old_plan["selected_seeds"],
        old_constraint_row_indices=old_plan["constraint_row_indices"],
        old_constraint_row_ids=old_plan["constraint_row_ids"],
        constraint_signs=old_plan["constraint_signs"], constraint_roles=old_plan["constraint_roles"],
        required_margins=old_plan["required_margins"], rms=rms.tolist(),
        selected_target_row_indices=old_plan["selected_target_row_indices"],
        old_rows_and_margins_unchanged=True, old_rms_unchanged=True,
        belief_alone_failed_constraints=16, lp_variables=96, lp_inequalities=len(a),
        internal_norm_cap=None, margin_buffer=MARGIN_BUFFER, admission_budget=BUDGET,
        solver_options=SOLVER_OPTIONS, lp_call_attempts=1)
    fields[name+"_prior"] = prior
    save_fields()
    LP_CALLS += 1
    info["phase"] = "solver_running"
    save()
    solver_start = time.perf_counter()
    try:
        result = linprog(np.r_[np.zeros(48), np.ones(48)], A_ub=a, b_ub=rhs,
            bounds=[(None, None)]*48+[(0., None)]*48, method="highs-ds", options=SOLVER_OPTIONS)
    except Exception as error:
        info.update(solver_seconds=time.perf_counter()-solver_start,
                    solver_error=type(error).__name__+": "+str(error), phase="solver_exception")
        save()
        raise
    info.update(solver_status=int(result.status), solver_success=bool(result.success),
        solver_message=str(result.message), simplex_iterations=int(result.nit),
        solver_seconds=time.perf_counter()-solver_start, phase="solver_returned")
    save()
    candidate = None
    if result.success and result.status == 0:
        beta = np.asarray(result.x[:48], dtype=np.float64)
        info.update(reported_minimum_buffered_lp_cost=float(result.fun),
            normalized_coefficients=beta.tolist(), absolute_update_epigraph=result.x[48:].tolist(),
            maximum_buffered_lp_violation=max(0., float(np.max(a@result.x-rhs))))
        info["solver_inequality_marginals"] = np.asarray(result.ineqlin.marginals).tolist()
        save()
        info["exact_required_margin_dual"] = exact_dual_bound(signs[:, None]*h[ids], required,
            prior, rms, -np.asarray(info["solver_inequality_marginals"][:len(ids)]))
        save()
        try:
            candidate = materialize(beta, rms)
            fields[name+"_posterior_probe"] = candidate
            info.update(stored_field_sha256=hashlib.sha256(candidate.tobytes()).hexdigest(),
                        phase="candidate_stored")
            save_fields()
            save()
            check = certify(candidate, prior, h[ids], signs, required, rms, BUDGET)
            labels = np.asarray([r["label"] for r in rows])
            static = np.asarray([r["kind"] == "static" for r in rows])
            old_pred, new_pred = np.where(score(prior, h)>0, 1, -1), np.where(score(candidate, h)>0, 1, -1)
            correct_static = static & (old_pred == labels)
            targets = np.asarray(old_plan["selected_target_row_indices"])
            info.update(stored_check=check,
                static_accuracy_before=float(np.mean(old_pred[static] == labels[static])),
                static_accuracy_after=float(np.mean(new_pred[static] == labels[static])),
                selected_target_errors=int(np.sum(new_pred[targets] != labels[targets])),
                lost_original_correct_static=int(np.sum(new_pred[correct_static] != labels[correct_static])),
                changed_dynamic_old_predictions=int(np.sum(new_pred[~static] != old_pred[~static])),
                stored_field_sha256=hashlib.sha256(candidate.tobytes()).hexdigest())
        except ValueError as error:
            info["materialization_error"] = str(error)
    else:
        info["status_scope"] = "Floating solver status only; no infeasibility theorem."
    info.update(total_seconds=time.perf_counter()-started, phase="completed")
    save()
    return prior, candidate, info



def main(training_archive, old_archive, output_directory, source_commit):
    global LP_CALLS
    LP_CALLS = 0
    if len(source_commit) != 40 or any(c not in "0123456789abcdef" for c in source_commit):
        raise ValueError("A full frozen source commit is required")
    started = time.perf_counter()
    output = Path(output_directory)
    output.mkdir(parents=True, exist_ok=False)
    train_raw, old_raw = Path(training_archive).read_bytes(), Path(old_archive).read_bytes()
    assert hashlib.sha256(train_raw).hexdigest() == TRAIN_ARCHIVE_SHA
    assert hashlib.sha256(old_raw).hexdigest() == OLD_REACH_ARCHIVE_SHA
    with zipfile.ZipFile(io.BytesIO(train_raw)) as z:
        train, priors = z.read("results/TRAIN_EPISODES.jsonl.gz"), z.read("results/FIELDS.npz")
    with zipfile.ZipFile(io.BytesIO(old_raw)) as z:
        old_result_raw, old_fields = z.read("results/RESULTS.json"), z.read("results/FIELDS.npz")
    assert hashlib.sha256(old_result_raw).hexdigest() == OLD_REACH_RESULT_SHA
    old = json.loads(old_result_raw)
    assert hashlib.sha256(old_fields).hexdigest() == old["field_archive_sha256"]
    rows = [json.loads(line) for line in gzip.decompress(train).splitlines()]
    assert len(rows) == 384 and all(r["split"] == "train" for r in rows)
    histories = [r["observations"] for r in rows]
    here = Path(__file__).resolve().parent
    names = ("posterior_bank.py", "posterior_guard.py", "posterior_reachability.py",
             "verify_posterior_reachability.py", "POSTERIOR_REACHABILITY_PROTOCOL_ZH.md",
             "POSTERIOR_SOURCE_BINDING.json")
    counters = dict(episodes_started=0, bank_update_attempts=0, bank_updates_completed=0,
                    hypothesis_updates_completed=0)
    result = dict(schema="hepta.hcsn.joint-posterior-two-reachability-probes.v1",
        execution_id=str(uuid.uuid4()), utc=datetime.now(timezone.utc).isoformat(),
        provider=os.environ.get("HCSN_EXECUTION_PROVIDER", "unspecified CPU"),
        versions=dict(python=platform.python_version(), numpy=np.__version__, scipy=scipy.__version__),
        source_commit=source_commit,
        source_sha256={p:hashlib.sha256((here/p).read_bytes()).hexdigest() for p in names},
        input_archive_sha256=TRAIN_ARCHIVE_SHA, old_reachability_archive_sha256=OLD_REACH_ARCHIVE_SHA,
        training_member_sha256=hashlib.sha256(train).hexdigest(),
        observation_strings_sha256=hashlib.sha256("\n".join(histories).encode("ascii")).hexdigest(),
        bank_source_commit=posterior_bank.SOURCE_CLOCK_COMMIT,
        bank_source_sha256=posterior_bank.SOURCE_CLOCK_SHA256,
        core_forward_calls=0, new_seeds=0, decoded_calibration_or_heldout=False,
        old_test_is_observed_design_context=True, float_bank_counters=counters,
        shared_replays=0, stored_dimension=48, additional_columns=24,
        posterior_coordinate_order="p outer (.6,.75,.9), h inner (0,.02,.1,.3), then plus,minus",
        chart_notes="Raw q has sum one and a constant direction; this is not an isometric extension of the earlier 25D L1 dictionary.",
        inference_state_notes="24 F64 predictive log floats (23 continuous DOF), plus counter, constants, diagnostic losses and temporary arrays; no HCSN-exclusive advantage.",
        scope="Fixed TRAIN and stored rows only. No unseen-task or full-chain guarantee.",
        status="running", probes={})
    fields = {}
    def save_fields():
        stream = io.BytesIO()
        np.savez(stream, **fields)
        raw = stream.getvalue()
        pending = output/"FIELDS.npz.pending"
        pending.write_bytes(raw)
        pending.replace(output/"FIELDS.npz")
        result.update(field_archive_sha256=hashlib.sha256(raw).hexdigest(),
            field_archive_bytes=len(raw), field_array_payload_bytes=sum(int(v.nbytes) for v in fields.values()))
    def save():
        result.update(actual_lp_call_attempts=LP_CALLS, elapsed_seconds=time.perf_counter()-started)
        pending = output/"RESULTS.json.pending"
        pending.write_text(json.dumps(result, indent=2, allow_nan=False)+"\n")
        pending.replace(output/"RESULTS.json")
    save()
    try:
        result["shared_replays"] = 1
        replay_start = time.perf_counter()
        posterior = posterior_bank.replay_observations(histories, counters)
        result["float_replay_seconds"] = time.perf_counter()-replay_start
        assert counters == dict(episodes_started=384, bank_update_attempts=24576,
                                bank_updates_completed=24576, hypothesis_updates_completed=294912)
        archived_b = np.asarray([r["scores"]["unknown_bayes"] for r in rows])
        difference = float(np.max(abs(posterior["legacy_scores"]-archived_b)))
        result.update(maximum_archived_b_difference=difference, archived_b_tolerance=SCORE_TOLERANCE,
                      array_payload_bytes={key:int(value.nbytes) for key,value in posterior.items()})
        with (output/"POSTERIOR.npz").open("xb") as handle: np.savez(handle, **posterior)
        result["posterior_archive_sha256"] = hashlib.sha256((output/"POSTERIOR.npz").read_bytes()).hexdigest()
        result["posterior_archive_bytes"] = (output/"POSTERIOR.npz").stat().st_size
        save()
        if difference > SCORE_TOLERANCE:
            raise ValueError("Frozen bank compatibility gate failed; no LP may start")
        joint = posterior["joint"]
        new_rms = np.sqrt(np.maximum(np.mean(joint*joint, axis=0), 1e-12))
        with np.load(io.BytesIO(priors), allow_pickle=False) as base, np.load(io.BytesIO(old_fields), allow_pickle=False) as previous:
            for name in ("hcsn", "ewma"):
                prior24 = np.array(base[name+"_prior"], copy=True)
                assert np.array_equal(prior24, previous[name+"_prior"])
                result["active_probe"] = name
                save()
                prior, candidate, info = probe(name, rows, prior24, old["probes"][name], joint, new_rms,
                                              result, fields, save, save_fields)
                fields[name+"_prior"] = prior
                if candidate is not None: fields[name+"_posterior_probe"] = candidate
                result["probes"][name] = info
                save()
        result.update(status="completed", active_probe=None)
    except Exception as error:
        result.update(status="failed", error=type(error).__name__+": "+str(error))
        raise
    finally:
        save_fields()
        save()
    print(json.dumps(result, separators=(",", ":"), allow_nan=False), flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--training-archive", required=True)
    parser.add_argument("--old-reachability-archive", required=True)
    parser.add_argument("--output-directory", required=True)
    parser.add_argument("--source-commit", required=True)
    args = parser.parse_args()
    main(args.training_archive, args.old_reachability_archive, args.output_directory, args.source_commit)
