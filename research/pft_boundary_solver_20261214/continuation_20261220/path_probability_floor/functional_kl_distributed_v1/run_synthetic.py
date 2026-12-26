"""One future registered synthetic run. Importing this file runs no experiment."""
import argparse
import copy
import hashlib
import json
import math
import os
from pathlib import Path
import resource
import sys
import time
import traceback

from execute_registered import environment_metadata, json_bytes, verify_freeze, write_json


class RegisteredRejection(RuntimeError):
    pass


class Recorder:
    def __init__(self, output):
        self.output = output
        self.timings = []
        self.packet_files = []
        self.solver_arm_entries = []
        self.solver_returned_invocations = {}
        self.owner_calls = {"main_owner": 0, "geometry_owner": 0}
        self.invalid_controls = []
        self.started_wall, self.started_cpu = time.monotonic(), time.process_time()

    def event(self, value):
        with (self.output / "EVENTS.jsonl").open("ab") as stream:
            stream.write(json.dumps(value, sort_keys=True, allow_nan=False).encode() + b"\n")
            stream.flush()
            os.fsync(stream.fileno())

    def call(self, name, function, *args, category="coordinator", solver_arm=None, **kwargs):
        if solver_arm is not None:
            if solver_arm in self.solver_arm_entries or len(self.solver_arm_entries) >= 2:
                raise RegisteredRejection("fixed solver arm launch policy exceeded")
            self.solver_arm_entries.append(solver_arm)
        if category in self.owner_calls:
            self.owner_calls[category] += 1
        start_wall, start_cpu = time.monotonic(), time.process_time()
        entry = {"name": name, "category": category, "solver_arm": solver_arm,
                 "solver_arm_launch_attempts": len(self.solver_arm_entries)}
        self.event({**entry, "event": "started", "unix_time": time.time()})
        try:
            value = function(*args, **kwargs)
            entry["returned"] = True
            return value
        except BaseException as error:
            entry.update(returned=False, error=repr(error))
            raise
        finally:
            entry.update(wall_seconds=time.monotonic() - start_wall,
                         CPU_seconds=time.process_time() - start_cpu)
            self.timings.append(entry)
            self.event({**entry, "event": "terminal"})

    def confirm_solver_return(self, arm, invocations):
        if (arm not in self.solver_arm_entries or arm in self.solver_returned_invocations
                or type(invocations) is not int or invocations not in (0, 1)):
            raise RegisteredRejection("solver return ledger differs")
        self.solver_returned_invocations[arm] = invocations
        self.event({"event": "solver_return_confirmed", "arm": arm, "invocations": invocations})

    @property
    def solver_calls(self):
        if set(self.solver_arm_entries) != set(self.solver_returned_invocations):
            return None
        return sum(self.solver_returned_invocations.values())

    def save(self, relative, value):
        path = self.output / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        return write_json(path, value)

    def packet(self, relative, value):
        sha = self.save(relative, value)
        def elements(item):
            if isinstance(item, dict):
                if item.get("dtype") == "<f8" and "data_base64" in item and "shape" in item:
                    return math.prod(item["shape"])
                return sum(elements(v) for v in item.values())
            if isinstance(item, (list, tuple)):
                return sum(elements(v) for v in item)
            return 0
        path = self.output / relative
        self.packet_files.append({"path": relative, "bytes": path.stat().st_size, "sha256": sha,
                                  "encoded_F64_elements": elements(value)})
        return sha

    def record(self, relative, value):
        return self.save(relative, {"sha256": value.sha256, "body": value.data})


def run_stages_1_2(fixture, protocol, recorder, prefix, category):
    from contracts import encode
    import coordinator as c
    import owner as o
    shared = fixture.shared
    recorder.save(prefix + "/COMMON_IDENTITY.json",
                  {"sha256": shared.identity_sha256, "identity": shared.identity})
    owners = [recorder.call(prefix + "/admit/" + name, o.admit_owner,
                           shared, name, *fixture.owner_arrays(i), category="input_admission")
              for i, name in enumerate(shared.owner_order)]
    request1 = recorder.call(prefix + "/phase1_requests", c.phase1_requests, shared)
    result1 = []
    for owner in owners:
        name = owner.owner_id
        recorder.packet(prefix + "/phase1/" + name + "/REQUEST.json", request1[name])
        result = recorder.call(prefix + "/phase1/" + name, o.phase1, owner, request1[name], category=category)
        recorder.packet(prefix + "/phase1/" + name + "/RESULT.json", result)
        result1.append(result)
    projected = recorder.call(prefix + "/projection", c.projection, shared, result1, request1,
                              rank_rtol=protocol["geometry"]["gram_rank_rtol"],
                              geometry_rtol=protocol["geometry"]["relative_consistency"])
    recorder.record(prefix + "/PROJECTION.json", projected)
    request2 = recorder.call(prefix + "/phase2_requests", c.phase2_requests, shared, projected)
    result2, residuals = [], []
    for owner, previous in zip(owners, result1):
        name = owner.owner_id
        recorder.packet(prefix + "/phase2/" + name + "/REQUEST.json", request2[name])
        result, residual = recorder.call(prefix + "/phase2/" + name, o.phase2,
                                         owner, request2[name], previous, category=category)
        recorder.packet(prefix + "/phase2/" + name + "/RESULT.json", result)
        recorder.save(prefix + "/phase2/" + name + "/LOCAL_RESIDUAL.json",
                      {"owner_id": name, "phase2_receipt_sha256": residual.phase2_receipt_sha256,
                       "problem_sha256": residual.problem_sha256, "C": encode(residual.residual)})
        result2.append(result)
        residuals.append(residual)
    reduced = recorder.call(prefix + "/reduction", c.reduction, shared, projected, result2, request2)
    recorder.record(prefix + "/REDUCTION.json", reduced)
    return owners, projected, reduced, request1, result1, request2, result2, residuals


def rejection_controls(fixture, protocol, recorder, stages):
    import numpy as np
    import coordinator as c
    import owner as o
    from contracts import make_shared, seal, shard_descriptor
    from fixture import shared_arguments
    owners, projected, _, req1, res1, req2, _, _ = stages
    shared, arguments = fixture.shared, shared_arguments(fixture)

    def expect(name, function, text, types=(ValueError,)):
        entry = {"name": name, "passed": False, "expected_error_text": text,
                 "expected_types": [value.__name__ for value in types]}
        try:
            recorder.call("invalid/" + name, function, category="invalid_control")
            entry["unexpectedly_accepted"] = True
        except Exception as error:
            entry.update(error_type=type(error).__name__, error=repr(error),
                         passed=isinstance(error, types) and text in str(error))
        recorder.invalid_controls.append(entry)
        recorder.save("invalid_controls/" + name + ".json", entry)

    def changed_shared(**updates):
        return make_shared(**{**arguments, **updates})

    expect("negative_kappa", lambda: changed_shared(kappa=-.7), "kappa: invalid scalar")
    expect("rho_one", lambda: changed_shared(rho=1.), "rho must be below one")
    bad_logits = shared.target_logits.copy()
    bad_logits[0, 0] = np.nan
    expect("nonfinite_logits", lambda: changed_shared(target_logits=bad_logits), "finite-value contract")
    registry = copy.deepcopy(arguments["owners"])
    registry[1]["feature_columns"][0] = 2
    expect("overlapping_columns", lambda: changed_shared(owners=registry), "contiguous nonoverlapping")

    def metric_control(metric):
        h, r, p, _ = fixture.owner_arrays(0)
        replacement = copy.deepcopy(arguments["owners"])
        replacement[0] = shard_descriptor("owner-0", 0, h, r, p, metric)
        variant = changed_shared(owners=replacement)
        return o.admit_owner(variant, "owner-0", h, r, p, metric)

    expect("indefinite_metric", lambda: metric_control(np.diag([-1., 1., 1.])),
           "positive definite", (np.linalg.LinAlgError,))
    nonsymmetric = fixture.metric_blocks[0].copy()
    nonsymmetric[0, 1] += .125
    expect("nonsymmetric_metric", lambda: metric_control(nonsymmetric), "exactly symmetric")
    expect("missing_owner", lambda: c.projection(shared, res1[:-1], req1), "exactly one result")
    duplicate = [res1[0], res1[0], res1[2]]
    expect("duplicate_owner", lambda: c.projection(shared, duplicate, req1), "duplicate")
    altered = copy.deepcopy(res1)
    altered[0]["body"]["payload"]["weighted_joint_trace"] += 1.
    expect("altered_result_without_new_digest", lambda: c.projection(shared, altered, req1), "packet digest mismatch")

    def identity_control(**updates):
        variant = changed_shared(**updates)
        return c.projection(variant, res1, c.phase1_requests(variant))

    expect("wrong_parent_identity", lambda: identity_control(parent_model_id="different-parent"), "identity mismatch")
    expect("wrong_row_identity", lambda: identity_control(target_row_ids=["other-target-0", "other-target-1"]),
           "identity mismatch")
    expect("wrong_vocabulary_identity", lambda: identity_control(vocabulary_id="different-vocabulary"),
           "identity mismatch")
    wrong_source = copy.deepcopy(res1)
    body = wrong_source[0]["body"]
    body["source_sha256"] = "0" * 64
    wrong_source[0] = seal(body)
    expect("wrong_owner_source_identity", lambda: c.projection(shared, wrong_source, req1), "identity mismatch")
    stale_body = copy.deepcopy(req2["owner-0"]["body"])
    stale_body["previous_receipt_sha256"] = "f" * 64
    stale = seal(stale_body)
    expect("stale_predecessor", lambda: o.phase2(owners[0], stale, res1[0]), "different predecessor")
    changed_request = copy.deepcopy(req1)
    request_body = changed_request["owner-0"]["body"]
    request_body["payload"] = {"different": True}
    changed_request["owner-0"] = seal(request_body)
    expect("different_deterministic_request", lambda: c.projection(shared, res1, changed_request),
           "deterministic coordinator stage")
    expect("indefinite_Gram", lambda: c.symmetric_spectrum(np.diag([1., -1.]), total_width=9), "indefinite")
    expect("ambiguous_Gram_rank",
           lambda: c.symmetric_spectrum(np.diag([1., 5e-13, 0., 0., 0.]), total_width=9), "ambiguous")
    expect("rank_deficient_global_protection",
           lambda: c.symmetric_spectrum(np.ones((2, 2)), total_width=9, require_full=True),
           "full registered row rank")
    if [r["name"] for r in recorder.invalid_controls] != protocol["pre_solver_invalid_controls"]:
        raise RegisteredRejection("fixed invalid-control list differs")
    if not all(r["passed"] for r in recorder.invalid_controls):
        raise RegisteredRejection("one or more fixed rejection controls failed")


def independent_audit(fixture, owners, residuals, reduced, solution, aggregate, audit, final, protocol, solver):
    import numpy as np
    from scipy.linalg import solve_triangular
    from contracts import decode, encode
    shared = fixture.shared
    n, s, q, rank = shared.joint_rows, shared.protection_rows, shared.columns, reduced.data["payload"]["spectrum"]["rank"]
    rd, ag, ad, fd = (record.data["payload"] for record in (reduced, aggregate, audit, final))
    inverse = decode(rd["inverse_sqrt_lift"], (n, rank), "inverse spectral lift")
    lift_blocks = []
    for owner, residual in zip(owners, residuals):
        value = solve_triangular(owner.cholesky, residual.residual.T @ inverse, lower=True)
        lift_blocks.append(solve_triangular(owner.cholesky.T, value, lower=False))
    lift = np.vstack(lift_blocks)
    update = np.vstack([decode(packet, (owner.hidden.shape[1], q), "received U")
                        for packet, owner in zip(ag["owner_update_blocks"], owners)])
    w = decode(solution.data["payload"]["returned_input_update"], (rank, q), "original reduced input update")
    reduced_m = decode(rd["reduced_joint_features"], (n, rank), "reduced joint features")
    mu, pu = fixture.joint @ update, fixture.protection @ update
    received_mu = decode(ag["MU"], (n, q), "received MU")
    received_pu = decode(ag["PU"], (s, q), "received PU")
    xi = decode(ad["protection_multiplier"], (s, q), "received Xi")
    prepared = solver.prepare_problem(
        fixture.hidden, shared.target_logits, shared.targets, shared.writable,
        fixture.calibration, shared.calibration_logits, fixture.protection, fixture.metric,
        kappa=shared.kappa, rho=shared.rho, rank_rtol=protocol["solver_options"]["rank_rtol"])
    full = solver.full_evaluate(prepared, update)
    lam = ad["multiplier"]
    gradient = full["objective_gradient"] + lam * full["path_gradient"] + fixture.protection.T @ xi
    whitened = solve_triangular(prepared.cholesky, gradient, lower=True)
    tau = float(np.sum(whitened * whitened))
    equality = float(np.sum(xi * pu))
    complementarity = lam * (full["path_loss"] - prepared.alpha)
    lower = full["objective"] + complementarity + equality - .5 * tau
    scale = max(1., abs(full["objective"]), abs(full["energy"]), abs(shared.kappa * full["calibration_kl"]))
    allowance = 64 * np.finfo(float).eps * (shared.width + n + q) * max(scale, abs(equality), abs(complementarity), .5 * tau)
    gap = full["objective"] - max(0., lower)
    tolerance = protocol["independent_audit"]["relative_tolerance"]
    opt = protocol["solver_options"]
    checks, errors = {}, {}

    def close(name, left, right, tolerance_override=None):
        left, right = np.asarray(left), np.asarray(right)
        error = float(np.linalg.norm(left - right))
        bound = (tolerance if tolerance_override is None else tolerance_override) * max(
            1., float(np.linalg.norm(left)), float(np.linalg.norm(right)))
        checks[name] = bool(np.isfinite(error) and error <= bound)
        errors[name] = {"absolute_error": error, "limit": bound}

    close("PF", fixture.protection @ lift, np.zeros((s, rank)))
    close("FQF", lift.T @ fixture.metric @ lift, np.eye(rank))
    close("MF", fixture.joint @ lift, reduced_m)
    close("received_U_equals_pullback", update, lift @ w)
    close("received_MU", received_mu, mu)
    close("received_PU", received_pu, pu)
    close("original_energy", fd["energy"], full["energy"])
    close("full_vocabulary_objective", fd["objective"], full["objective"])
    close("full_vocabulary_KL", fd["calibration_KL"], full["calibration_kl"])
    close("full_vocabulary_loss", fd["path_loss"], full["path_loss"])
    close("summed_Q_inverse_gradient_squared", fd["Q_inverse_gradient_squared_sum"], tau)
    close("retained_equality_term", fd["equality_dual_term_retained"], equality)
    probability = math.exp(-full["path_loss"])
    checks.update(
        strict_full_loss=bool(full["path_loss"] <= prepared.alpha),
        strict_full_probability=bool(probability >= shared.rho),
        full_protection=bool(np.max(np.abs(pu), initial=0.) <= opt["protection_tolerance"]),
        full_Q_inverse_stationarity=bool(math.sqrt(tau) <= opt["stationarity_tolerance"] * max(1., math.sqrt(2 * full["energy"]))),
        full_complementarity=bool(abs(complementarity) <= opt["relative_gap_tolerance"] * scale),
        full_original_gap=bool(-allowance <= gap <= opt["relative_gap_tolerance"] * scale),
        upstream_rank_matches_registered_main=bool(prepared.shape[0] == protocol["fixture"]["expected_main_joint_rank"]))
    report = {"accepted": bool(all(checks.values())), "gates": checks, "identity_errors": errors,
              "full_objective": full["objective"], "full_energy": full["energy"],
              "full_calibration_KL": full["calibration_kl"], "full_path_loss": full["path_loss"],
              "full_path_probability_F64": probability, "full_inverse_metric_gradient_squared": tau,
              "full_equality_dual_term": equality, "full_complementarity": complementarity,
              "selected_original_lower_diagnostic": lower, "ordinary_F64_gap": gap,
              "negative_gap_allowance": allowance, "original_update": encode(update), "global_lift": encode(lift),
              "full_original_evaluation_calls": 1, "central_solver_calls_here": 0,
              "ordinary_F64_diagnostics_only": True}
    return update, report


def compare_updates(fixture, distributed, audit, central, central_report, protocol):
    import numpy as np
    diff = distributed - central
    distance = math.sqrt(max(0., float(np.sum(diff * (fixture.metric @ diff)))))
    d_obj, c_obj = audit["full_objective"], central_report["objective"]
    lower = max(0., audit["selected_original_lower_diagnostic"], central_report["best_dual_lower_diagnostic"])
    allowance = max(audit["negative_gap_allowance"], central_report["negative_gap_roundoff_allowance"])
    d_gap, c_gap = d_obj - lower, c_obj - lower
    scale = max(1., abs(d_obj), abs(c_obj))
    floor = protocol["comparison"]["relative_update_roundoff_floor"] * max(
        1., math.sqrt(2 * audit["full_energy"]), math.sqrt(2 * central_report["energy"]))
    bound = math.sqrt(2 * max(0., d_gap + allowance)) + math.sqrt(2 * max(0., c_gap + allowance)) + floor
    objective_error = abs(d_obj - c_obj)
    gates = {
        "central_original_accepted": bool(central_report["accepted"]),
        "central_counter_identities": bool(all(central_report["counter_identities"].values())),
        "distributed_original_audit_accepted": bool(audit["accepted"]),
        "common_lower_not_above_either_objective": bool(d_gap >= -allowance and c_gap >= -allowance),
        "fixed_relative_objective_agreement": bool(objective_error <= protocol["comparison"]["relative_objective_tolerance"] * scale),
        "Q_distance_consistent_with_original_gaps": bool(distance <= bound)}
    return {"accepted": bool(all(gates.values())), "gates": gates, "objective_error": objective_error,
            "objective_scale": scale, "Q_distance": distance, "Q_distance_limit": bound,
            "common_lower_diagnostic": lower, "distributed_common_gap": d_gap,
            "central_common_gap": c_gap, "negative_gap_allowance": allowance,
            "fixed_Q_distance_floor": floor, "ordinary_F64_diagnostics_only": True,
            "speedup_claim": None, "quality_generalization_claim": None}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--registration", required=True)
    parser.add_argument("--registration-sha256", required=True)
    args = parser.parse_args()
    registration_path = Path(args.registration).resolve()
    raw = registration_path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != args.registration_sha256:
        raise ValueError("immutable run registration hash differs")
    registration = json.loads(raw)
    output, root = Path(registration["output_directory"]).resolve(), Path(__file__).resolve().parent
    if registration_path != output / "RUN_REGISTRATION.json" or Path(registration["source_directory"]).resolve() != root:
        raise ValueError("run registration source/output differs")
    recorder = Recorder(output)
    recorder.save("WORKER_STARTED.json", {"registration_sha256": args.registration_sha256,
                   "unix_time": time.time(), "argv": sys.argv, "python_executable": sys.executable,
                   "scientific_solver_calls_so_far": 0})
    result = {"schema": "pft.functional-kl-distributed.synthetic-result.v1",
              "complete": False, "accepted": False, "all_registered_positive_phases_completed": False,
              "source_commit": registration["source_commit"],
              "source_freeze_sha256": registration["source_freeze_sha256"],
              "run_registration_sha256": args.registration_sha256,
              "physical_owner_jobs": 0, "new_model_forwards": 0, "full_training_speedup": None,
              "quality_generalization_claim": None}
    try:
        _, protocol, before = verify_freeze(root, registration["source_freeze_sha256"])
        if before != registration["sources_before"]:
            raise RegisteredRejection("worker source identity differs from launch registration")
        environment_metadata(protocol)
        if (len(os.sched_getaffinity(0)) != 1
                or resource.getrlimit(resource.RLIMIT_AS)[0] != protocol["resources"]["address_space_bytes"]
                or resource.getrlimit(resource.RLIMIT_CPU)[0] != protocol["resources"]["cpu_seconds"]):
            raise RegisteredRejection("registered child resources not applied")
        imported_at = time.monotonic()
        import numpy as np
        import scipy
        from threadpoolctl import threadpool_info, threadpool_limits
        from contracts import decode, encode, preserve_diagnostics
        import coordinator as c
        import owner as o
        from fixture import build_fixture
        from upstream import load_solver, verify_dependencies
        with threadpool_limits(limits=protocol["environment"]["blas_threads"]):
            info = threadpool_info()
            if any(item.get("num_threads") != 1 for item in info):
                raise RegisteredRejection("registered single BLAS thread not applied")
            recorder.save("ENVIRONMENT.json", {"numpy": np.__version__, "scipy": scipy.__version__,
                          "threadpools": info, "scientific_import_and_threadpool_gate_wall_seconds": time.monotonic() - imported_at,
                          "CPU_affinity": sorted(os.sched_getaffinity(0)), "upstream": verify_dependencies()})
            fixture = recorder.call("fixture/main", build_fixture, protocol, category="input_preparation")
            shared = fixture.shared
            np.savez(output / "FIXTURE.npz", H=fixture.hidden, R=fixture.calibration, P=fixture.protection,
                     Q=fixture.metric, W0=fixture.parent_head, Z_H=shared.target_logits,
                     Z_R=shared.calibration_logits, targets=shared.targets, writable=shared.writable)
            recorder.save("FIXTURE_FILE_IDENTITY.json", {"path": "FIXTURE.npz",
                          "bytes": (output / "FIXTURE.npz").stat().st_size,
                          "sha256": hashlib.sha256((output / "FIXTURE.npz").read_bytes()).hexdigest(),
                          "created_before_first_owner_phase": True})
            stages = run_stages_1_2(fixture, protocol, recorder, "main", "main_owner")
            owners, projected, reduced, req1, res1, req2, res2, residuals = stages
            if (projected.data["payload"]["spectrum"]["rank"] != protocol["fixture"]["expected_protection_rank"]
                    or reduced.data["payload"]["spectrum"]["rank"] != protocol["fixture"]["expected_main_joint_rank"]):
                raise RegisteredRejection("registered main ranks differ")
            rejection_controls(fixture, protocol, recorder, stages)
            geometry_fixture = recorder.call("fixture/fullrank_geometry", build_fixture, protocol,
                                             fullrank_control=True, category="input_preparation")
            geometry = run_stages_1_2(geometry_fixture, protocol, recorder, "fullrank_geometry", "geometry_owner")
            if geometry[2].data["payload"]["spectrum"]["rank"] != protocol["fixture"]["expected_geometry_control_joint_rank"]:
                raise RegisteredRejection("registered geometry-control rank differs")
            probe = np.zeros((shared.width, 1))
            definition = protocol["fixture"]["global_protection_probe"]
            probe[definition["indices"], 0] = definition["values"]
            local_probe = [owner.protection @ probe[row["feature_columns"][0]:row["feature_columns"][1]]
                           for owner, row in zip(owners, shared.identity["owners"])]
            global_probe = fixture.protection @ probe
            probe_passed = (np.array_equal(global_probe, np.array(definition["expected_global_PU"], dtype=float))
                            and all(np.linalg.norm(value) > 0 for value in local_probe))
            recorder.save("GLOBAL_PROTECTION_PROBE.json",
                          {"passed": bool(probe_passed), "probe": encode(probe),
                           "global_PU": encode(global_probe), "owner_PU": [encode(x) for x in local_probe],
                           "local_zero_constraints_would_remove_this_global_feasible_direction": True})
            if not probe_passed:
                raise RegisteredRejection("global/local protection probe failed")
            solution = recorder.call("main/reduced_complete_KL", c.solve_reduced, shared, reduced,
                                      protocol["solver_options"], solver_arm="distributed", category="solver")
            recorder.confirm_solver_return("distributed", solution.data["payload"]["solver_calls"])
            recorder.record("main/SOLUTION.json", solution)
            if not solution.data["payload"]["accepted"]:
                raise RegisteredRejection("registered reduced solver rejected; no owner proposal or central replacement")
            req3 = recorder.call("main/phase3_requests", c.phase3_requests, shared, reduced, solution)
            res3, updates = [], []
            for owner, residual, previous in zip(owners, residuals, res2):
                name = owner.owner_id
                recorder.packet("main/phase3/" + name + "/REQUEST.json", req3[name])
                receipt, update = recorder.call("main/phase3/" + name, o.phase3, owner, residual,
                                                req3[name], previous, category="main_owner")
                recorder.packet("main/phase3/" + name + "/RESULT.json", receipt)
                res3.append(receipt)
                updates.append(update)
            aggregate = recorder.call("main/aggregate", c.aggregate_proposal, shared, reduced, solution, res3, req3)
            recorder.record("main/IMMUTABLE_AGGREGATE.json", aggregate)
            audit = recorder.call("main/actual_shift_audit", c.make_audit, shared, projected, reduced, solution, aggregate)
            recorder.record("main/ACTUAL_SHIFT_AUDIT.json", audit)
            req4 = recorder.call("main/phase4_requests", c.phase4_requests, shared, aggregate, audit)
            res4 = []
            for owner, update, previous in zip(owners, updates, res3):
                name = owner.owner_id
                recorder.packet("main/phase4/" + name + "/REQUEST.json", req4[name])
                receipt = recorder.call("main/phase4/" + name, o.phase4, owner, update, req4[name], previous,
                                         category="main_owner")
                recorder.packet("main/phase4/" + name + "/RESULT.json", receipt)
                res4.append(receipt)
            final = recorder.call("main/final_original", c.verify_original, shared, solution, aggregate, audit, res4, req4)
            recorder.record("main/FINAL_ORIGINAL.json", final)
            if not final.data["payload"]["accepted"]:
                raise RegisteredRejection("distributed original-coordinate gates rejected")
            solver = load_solver()
            distributed, independent = recorder.call(
                "independent_original_audit", independent_audit, fixture, owners, residuals, reduced, solution,
                aggregate, audit, final, protocol, solver, category="independent_audit")
            recorder.save("INDEPENDENT_ORIGINAL_AUDIT.json", independent)
            if not independent["accepted"]:
                raise RegisteredRejection("independent original-coordinate audit rejected")
            central, central_report = recorder.call(
                "central_complete_KL", solver.solve_functional_kl_floor,
                fixture.hidden, shared.target_logits, shared.targets, shared.writable,
                fixture.calibration, shared.calibration_logits, fixture.protection, fixture.metric,
                kappa=shared.kappa, rho=shared.rho, options=solver.SolverOptions(**protocol["solver_options"]),
                solver_arm="central", category="solver")
            recorder.confirm_solver_return("central", 1)
            serialized_central, nonfinite_central = preserve_diagnostics(central_report)
            recorder.save("CENTRAL_SOLVER_REPORT.json", {"source_report": serialized_central,
                          "nonfinite_numeric_paths": nonfinite_central})
            if nonfinite_central or not central_report["accepted"] or central is None:
                raise RegisteredRejection("registered central reference rejected; no retry")
            recorder.save("CENTRAL_RETURNED_INPUT_UPDATE.json", encode(central))
            comparison = compare_updates(fixture, distributed, independent, central, central_report, protocol)
            recorder.save("COMPARISON.json", comparison)
            if not comparison["accepted"]:
                raise RegisteredRejection("fixed equivalence comparison rejected")
            if (recorder.solver_calls != 2 or recorder.owner_calls != {"main_owner": 12, "geometry_owner": 6}
                    or len(recorder.invalid_controls) != 18):
                raise RegisteredRejection("registered positive-stage execution counts differ")
            for owner in owners + geometry[0]:
                owner.recheck()
            _, _, after = verify_freeze(root, registration["source_freeze_sha256"])
            if before != after:
                raise RegisteredRejection("source bytes changed during the study")
            result.update(accepted=True, status="accepted", all_registered_positive_phases_completed=True,
                          distributed_original=final.data["payload"], comparison=comparison,
                          source_identities_after=after)
    except RegisteredRejection as error:
        result.update(status="registered_rejection", error=str(error))
    except BaseException as error:
        result.update(status="unexpected_failure", error=repr(error), traceback=traceback.format_exc())
    finally:
        result.update(complete=True, solver_calls=recorder.solver_calls,
                      solver_arm_launch_attempts=len(recorder.solver_arm_entries),
                      solver_invocations_confirmed_by_return=sum(recorder.solver_returned_invocations.values()),
                      solver_unresolved_arms=[arm for arm in recorder.solver_arm_entries
                                              if arm not in recorder.solver_returned_invocations],
                      unknown_solver_arm_not_assumed_zero_science=True,
                      owner_function_calls=recorder.owner_calls,
                      invalid_controls=recorder.invalid_controls, timings=recorder.timings,
                      worker_timed_wall_including_scientific_imports=time.monotonic() - recorder.started_wall,
                      worker_timed_CPU_including_scientific_imports=time.process_time() - recorder.started_cpu,
                      timed_worker_excludes_stdlib_startup_and_registration_parse=True,
                      packet_JSON_bytes=sum(row["bytes"] for row in recorder.packet_files),
                      logical_encoded_F64_elements=sum(row["encoded_F64_elements"] for row in recorder.packet_files),
                      packet_files=recorder.packet_files, network_wire_bytes=None, physical_hosts=0,
                      imported_source_not_changed=True if result.get("accepted") else None)
        recorder.save("RESULTS.json", result)
        print(json.dumps({"accepted": result["accepted"], "status": result["status"],
                          "solver_calls": recorder.solver_calls, "physical_owner_jobs": 0}, sort_keys=True))
    return 0 if result["accepted"] else 2


if __name__ == "__main__":
    raise SystemExit(main())
