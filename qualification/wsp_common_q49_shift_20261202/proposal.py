"""One shared-Q49 outer min-L1 LP and one serialized actual endpoint."""
from fractions import Fraction as F
from pathlib import Path
import copy
import ctypes
import gzip
import importlib
import json
import os
import resource
import sys
import time
import traceback
import warnings

_usage = resource.getrusage(resource.RUSAGE_CHILDREN)
CPU0 = time.process_time() + _usage.ru_utime + _usage.ru_stime
WALL0 = time.monotonic()

import numpy as np
import scipy
from scipy.optimize import linprog
from inputs import checked, head_rows, sha, words, write, prepare_inputs
from bounds_and_lp import primitive_admission, construct, exact_endpoint_diagnostics

_usage = resource.getrusage(resource.RUSAGE_CHILDREN)
IMPORT_CPU = time.process_time() + _usage.ru_utime + _usage.ru_stime - CPU0
IMPORT_WALL = time.monotonic() - WALL0


def cpu():
    child = resource.getrusage(resource.RUSAGE_CHILDREN)
    return time.process_time() + child.ru_utime + child.ru_stime - CPU0


def serialize_endpoint(problem, u, out):
    old_heads = head_rows(problem["original"])
    q = np.add(old_heads[:3], np.asarray(u, dtype=np.float64)[None, :])
    assert q.shape == (3, 49) and np.isfinite(q).all()
    candidate = copy.deepcopy(problem["fixed"])
    candidate["network"]["w2"][:3] = q[:, :48].tolist()
    candidate["network"]["b2"][:3] = q[:, 48].tolist()
    candidate_raw = (json.dumps(candidate, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n").encode()
    path = out / "PROPOSED_COMMON_Q49.MODEL.json.gz"
    with path.open("xb") as stream:
        stream.write(gzip.compress(candidate_raw, mtime=0))
    actual = json.loads(gzip.decompress(path.read_bytes()))
    after, before, fixed = words(actual), words(problem["original"]), words(problem["fixed"])
    assert after.shape == before.shape == fixed.shape == (4324,)
    q_indices = np.r_[np.arange(4128, 4272), np.arange(4320, 4323)]
    frozen_indices = np.setdiff1d(np.arange(4324), q_indices)
    assert after[frozen_indices].tobytes() == fixed[frozen_indices].tobytes()
    assert head_rows(actual)[:3].tobytes() == q.tobytes()
    restore_fixed = copy.deepcopy(actual)
    restore_fixed["network"]["w2"][:3] = problem["fixed"]["network"]["w2"][:3]
    restore_fixed["network"]["b2"][:3] = problem["fixed"]["network"]["b2"][:3]
    assert restore_fixed == problem["fixed"]
    restore_original = copy.deepcopy(restore_fixed)
    restore_original["network"]["w2"][3] = problem["original"]["network"]["w2"][3]
    restore_original["network"]["b2"][3] = problem["original"]["network"]["b2"][3]
    assert restore_original == problem["original"] and words(restore_original).tobytes() == before.tobytes()
    changed = np.flatnonzero(before.view("<u8") != after.view("<u8")).astype(np.uint32)
    patch_before, patch_after = before.view("<u8")[changed].copy(), after.view("<u8")[changed].copy()
    inverse = after.copy()
    inverse.view("<u8")[changed] = patch_before
    assert inverse.tobytes() == before.tobytes()
    np.savez_compressed(out / "PARAMETER_PATCH_AND_INVERSE.private.npz", indices=changed,
                        original_words=patch_before, candidate_words=patch_after,
                        shared_u=np.asarray(u, dtype=np.float64))
    original_raw = problem["original_raw"]
    for name in ("ORIGINAL_BACKUP.MODEL.json.gz", "INVERSE_ORIGINAL.MODEL.json.gz"):
        with (out / name).open("xb") as stream:
            stream.write(gzip.compress(original_raw, mtime=0))
    assert (out / "ORIGINAL_BACKUP.MODEL.json.gz").read_bytes() == (out / "INVERSE_ORIGINAL.MODEL.json.gz").read_bytes()
    actual_heads = head_rows(actual)
    joint2 = sum(((F(float(a))-F(float(b)))**2 for a, b in zip(actual_heads.flat, old_heads.flat)), F(0))
    q2 = sum(((F(float(a))-F(float(b)))**2 for a, b in zip(actual_heads[:3].flat, old_heads[:3].flat)), F(0))
    ideal_q2 = 3 * sum((F(float(v))**2 for v in u), F(0))
    assert joint2 == q2 + problem["bdelta2"]
    record = {"candidate_json_sha256": sha(candidate_raw), "candidate_gzip_sha256": sha(path.read_bytes()),
              "original_json_sha256": sha(original_raw),
              "inverse_original_gzip_sha256": sha((out / "INVERSE_ORIGINAL.MODEL.json.gz").read_bytes()),
              "shared_u_words": 49, "serialized_Q_words": 147,
              "actual_changed_Q_words": int(np.count_nonzero(after[q_indices].view("<u8") != fixed[q_indices].view("<u8"))),
              "actual_changed_joint_words": len(changed),
              "joint_delta2_exact": str(joint2), "joint_radius2_exact": str(problem["total2"]),
              "serialized_Q_delta2_exact": str(q2), "ideal_3u2_exact_for_comparison_only": str(ideal_q2),
              "serialization_norm_correction_exact": str(q2-ideal_q2),
              "exact_joint_L2_pass": joint2 <= problem["total2"],
              "body_physical_B_frozen": True, "inverse_all4324_words_equal_original": True,
              "inverse_complete_original_JSON_bytes_from_verified_retained_backup": True,
              "native_artifact_owner_execution_claimed": False, "original_overwrite": False}
    write(out / "CANDIDATE_SEAL.json", record)
    return actual, record


def run(root):
    out = root / "result"
    out.mkdir(exist_ok=False)
    protocol = json.loads((root / "PROTOCOL.json").read_text())
    calls, solver, final, phase = 0, None, None, "source_admission"
    started_wall = WALL0

    def budget():
        if cpu() > protocol["resources"]["self_and_children_cpu_seconds"] or time.monotonic()-started_wall > protocol["resources"]["wall_seconds"]:
            raise TimeoutError("frozen common-Q49 whole-process budget")

    try:
        assert sys.flags.optimize == 0 and sys.byteorder == "little"
        seal = json.loads((root / "SOURCE_SEAL.json").read_text())
        for name, item in seal["files"].items():
            checked(root / name, item["sha256"])
        env = protocol["runtime"]
        assert sys.version == env["python"] and np.__version__ == env["numpy"] and scipy.__version__ == env["scipy"]
        for name, item in env["modules"].items():
            module = importlib.import_module(name)
            checked(module.__file__, item["file"]["sha256"])
        assert all(os.environ.get(k) == "1" for k in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS"))
        primitives = primitive_admission()
        write(out / "PRIMITIVE_ADMISSION.json", primitives)
        write(out / "EXECUTION_INTENT.json", {"source_commit": seal["commit"],
              "protocol_sha256": sha((root / "PROTOCOL.json").read_bytes()), "maximum_solver_calls": 1,
              "method": protocol["solver_method"], "options": protocol["solver_options"],
              "no_discrete_selectors": True, "new_worlds": 0, "fresh512_accessed": False})
        phase = "authenticated_inputs"
        before_cpu, before_wall, complete = time.process_time(), time.monotonic(), False
        try:
            problem = prepare_inputs(root, out, protocol, budget)
            complete = True
        finally:
            write(out / "INPUT_PREPARATION_RECEIPT.json", {"completed": complete,
                  "cpu_seconds": time.process_time()-before_cpu, "wall_seconds": time.monotonic()-before_wall,
                  "solver_calls": 0, "model_forward_calls": 0})
        phase = "RN_domain_and_possible_top_halfspaces"
        before_cpu, before_wall = time.process_time(), time.monotonic()
        assembled, construction = construct(problem, out, protocol, budget)
        write(out / "CONSTRUCTION_RECEIPT.json", {"construction": construction,
              "cpu_seconds": time.process_time()-before_cpu, "wall_seconds": time.monotonic()-before_wall})
        if assembled is None:
            final = {"status": "ANALYTIC_COMMON_SHIFT_LOCAL_SAFE_FAMILY_EXCLUDED_UNDER_CAPTURE_PREMISES",
                     "candidate_created": False, "analytic_state_witnesses": construction["analytic_impossible_states"],
                     "actual_original_program_replay_executed": False,
                     "full_Q147_or_compensated_family_excluded": False}
        else:
            objective, matrix, rhs, bounds = assembled
            budget()
            phase = "single_outer_minL1_LP"
            before_cpu, before_wall = time.process_time(), time.monotonic()
            calls += 1
            with warnings.catch_warnings(record=True) as captured:
                warnings.simplefilter("always")
                solution = linprog(objective, A_ub=matrix, b_ub=rhs, bounds=bounds,
                                   method=protocol["solver_method"], options=dict(protocol["solver_options"]))
            solver = {"status": int(solution.status), "success": bool(solution.success),
                      "message": str(solution.message), "cpu_seconds": time.process_time()-before_cpu,
                      "wall_seconds": time.monotonic()-before_wall,
                      "warnings": [str(w.message) for w in captured],
                      "objective": None if solution.fun is None else float(solution.fun),
                      "iterations": int(solution.nit),
                      "minimum_L2_value_or_NDU_claimed": False, "exact_Farkas_certificate": False,
                      "numeric_status_is_not_infeasibility_proof": True}
            write(out / "SOLVER_RESULT.json", solver)
            arrays = {}
            for name in ("ineqlin", "eqlin", "lower", "upper"):
                part = solution.get(name)
                if part is not None:
                    for field in ("residual", "marginals"):
                        value = part.get(field)
                        if value is not None:
                            arrays[name + "__" + field] = np.asarray(value)
            np.savez_compressed(out / "SOLVER_RETURNED_DIAGNOSTICS.private.npz", **arrays)
            write(out / "DUAL_CERTIFICATE_STATUS.json", {"returned_arrays": list(arrays),
                  "exact_Farkas_available": False, "second_solver_calls": 0,
                  "infeasible_numeric_status_means": "UNPROVEN unless an independent exact certificate is subsequently supplied."})
            if solution.x is None or len(solution.x) != 98 or not np.isfinite(solution.x).all():
                final = {"status": "NO_FINITE_ENDPOINT_UNPROVEN", "candidate_created": False}
            else:
                endpoint = np.asarray(solution.x, dtype=np.float64)
                np.savez_compressed(out / "SOLVER_ENDPOINT.private.npz", x=endpoint)
                phase = "single_serialized_endpoint"
                actual, candidate = serialize_endpoint(problem, endpoint[:49], out)
                budget()
                diagnostic = exact_endpoint_diagnostics(endpoint, matrix, rhs, bounds, out, budget)
                if not candidate["exact_joint_L2_pass"]:
                    final = {"status": "PROPOSAL_REJECTED_EXACT_JOINT_NORM", "candidate_created": True,
                             "candidate": candidate, "exact_LP_diagnostics": diagnostic,
                             "actual_replay_executed": False}
                else:
                    phase = "actual_whole_checkpoint_two_law_gate"
                    import verify
                    validation = verify.run(root, out, protocol, problem, actual, budget)
                    contradiction = (candidate["exact_joint_L2_pass"] and validation["original_program_identity"]
                                     and validation["safe_actual_winners_everywhere"]
                                     and diagnostic["necessary_outer_conditions_violated"])
                    validation["qualified_before_outer_consistency_gate"] = validation["qualified"]
                    validation["mathematical_consistency_gate_passed"] = not contradiction
                    validation["qualified"] = validation["qualified"] and not contradiction
                    if contradiction:
                        status = "MATHEMATICAL_CONSISTENCY_FAILURE"
                    else:
                        status = "QUALIFIED_OLD_PROGRAM_DISCLOSED_DOMAIN_NATIVE_INTEGRATION_PENDING" if validation["qualified"] else "PROPOSAL_REJECTED_ACTUAL_GATES"
                    final = {"status": status, "candidate_created": True, "candidate": candidate,
                             "exact_LP_diagnostics": diagnostic, "validation": validation,
                             "mathematical_consistency_failure": contradiction,
                             "native_submission_prohibited_by_mathematical_contradiction": contradiction,
                             "native_4324_handler_qualified": False}
            del assembled, objective, matrix, rhs, bounds
    except BaseException:
        final = {"status": "FAILED_OR_INCOMPLETE_PREFIX_PRESERVED", "error": traceback.format_exc(),
                 "candidate_created": (out / "PROPOSED_COMMON_Q49.MODEL.json.gz").exists()}
    finally:
        final.update({"phase": phase, "solver_calls": calls, "solver": solver,
                      "new_worlds": 0, "fresh512_accessed": False, "final1024_accessed": False,
                      "training_steps": 0, "second_endpoint": False, "production_adoption": False,
                      "global_Q147_infeasibility_proven": False,
                      "cpu_seconds": cpu(), "wall_seconds": time.monotonic()-WALL0,
                      "numpy_scipy_import_cpu_seconds": IMPORT_CPU, "numpy_scipy_import_wall_seconds": IMPORT_WALL,
                      "timing_scope": "Before NumPy/SciPy/qualification imports; interpreter startup and prior stdlib imports excluded."})
        write(out / "RESULT.json", final)
        manifest = {str(path.relative_to(out)): {"bytes": path.stat().st_size, "sha256": sha(path.read_bytes())}
                    for path in sorted(out.rglob("*")) if path.is_file()}
        write(out / "MANIFEST.json", manifest)
        print(json.dumps(final, allow_nan=False), flush=True)


if __name__ == "__main__":
    run(Path(sys.argv[1]).resolve())
