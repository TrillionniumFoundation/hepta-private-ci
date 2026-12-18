"""One frozen NNLS proposal and an independent exact fixed-Q147 dual check.

Reads only four pinned existing files. It never imports an Actor, loads world
fixtures, draws entropy or changes the candidate. Private multipliers/support
remain outside the public result. A distinct attempt directory prevents reruns.
"""
from __future__ import annotations
import os
for _key in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
    os.environ[_key] = "1"
import argparse
import datetime
from fractions import Fraction as F
import gzip
import hashlib
import importlib.metadata
import json
import math
import multiprocessing
from pathlib import Path
import resource
import sys
import time
from exact_dual import (analytic_self_check, binary64, certify, decimal_sqrt_upper,
                        primal_scan, rational, row_terms)

INPUTS = {
    "CONSTRAINTS.json.gz": "981a3755683cee5160b0dc2b52f97f1fa730eca6bea12a7485a24bcc0e853129",
    "QP_OUTPUT.npz": "5d072e8dfbd9b03ca3e639794e14ba63014928e16efc3de0daa56382573b6e15",
    "QP_SOLVER.json": "6611c3e6952d99a7703dd7aae580103739f228255d189906e3ae4ce501578bc7",
    "PRIVATE_CANDIDATE_BEFORE_REPLAY.json.gz": "b7a831c5cf7f0e76c0e4cbe87735ca7af134d35451d1aa9ebf9245cf94656870",
}
SCHEMA = "hepta.fixed-q147.exact-dual-diagnostic.v1"


def canonical(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)+"\n").encode()


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def file_sha(path):
    h = hashlib.sha256()
    with Path(path).open("rb") as source:
        for block in iter(lambda: source.read(1024*1024), b""):
            h.update(block)
    return h.hexdigest()


def publish(path, raw):
    path = Path(path)
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "wb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    fd = os.open(path.parent, os.O_RDONLY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)
    return {"bytes": len(raw), "sha256": digest(raw)}


def unique(items):
    result = {}
    for key, value in items:
        if key in result:
            raise ValueError("DUPLICATE_JSON_FIELD")
        result[key] = value
    return result


def json_bytes(raw):
    return json.loads(raw, object_pairs_hook=unique,
                      parse_constant=lambda _: (_ for _ in ()).throw(ValueError("NONFINITE_JSON")))


def gzip_json(path, cap):
    with gzip.open(path, "rb") as source:
        raw = source.read(cap+1)
    if len(raw) > cap:
        raise ValueError("GZIP_OUTPUT_BOUND")
    return json_bytes(raw)


def versions():
    return {"python": sys.version.split()[0],
            "numpy": importlib.metadata.version("numpy"),
            "scipy": importlib.metadata.version("scipy")}


def source_pins():
    root = Path(__file__).resolve().parent
    return {name: file_sha(root/name) for name in
            ("diagnose_fixed_q147.py", "exact_dual.py", "FIXED_Q147_DUAL_BOUND.md")}


def freeze(input_root, root):
    input_root = Path(input_root).resolve(strict=True)
    root = Path(root).absolute()
    root.mkdir(mode=0o700, parents=False, exist_ok=False)
    observed = {}
    for name, expected in INPUTS.items():
        path = input_root/name
        if file_sha(path) != expected:
            raise ValueError("INPUT_IDENTITY_MISMATCH")
        observed[name] = {"sha256": expected, "bytes": path.stat().st_size}
    protocol = {
        "schema": SCHEMA+".protocol",
        "created_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "input_root": str(input_root), "inputs": observed, "source_sha256": source_pins(),
        "environment_versions": versions(),
        "dimensions": {"q": 147, "belief": 49, "original_constraints": 19801},
        "objective": "min 0.5*||q-center||^2 subject to every original Cq>=rhs",
        "constraint_interpretation": "original exact rational rows; no numerical 2^-32 tightening",
        "coefficient_encoding": "sorted list [[integer column, canonical Fraction string], ...]",
        "active_rule": "all original rows with exact slack<=1/16777216, including constant rows",
        "active_threshold": "1/16777216", "active_cap": 2048,
        "over_cap_policy": "no truncation and no NNLS; zero-multiplier lower bound; nontrivial search unresolved",
        "nnls": {"function": "scipy.optimize.nnls", "attempts_at_most": 1,
                 "maxiter_multiplier": 3, "worker_wall_seconds": 60,
                 "lambda_rule": "clip finite returned binary64 words at zero, then convert exactly",
                 "no_retry_or_regularization": True},
        "bounds": {"decompressed_constraints_bytes": 134217728,
                   "decompressed_candidate_bytes": 2097152,
                   "dense_nnls_entries_at_most": 301056,
                   "soft_total_wall_seconds": 240,
                   "outer_process_timeout_seconds": 300},
        "empty_active_or_primal_failure": "skip NNLS and preserve zero-multiplier bound",
        "proof": "exact all-row primal check and P-D=.5||q-q0-C^Tlambda||^2+lambda^T(Cq-rhs)",
        "optimality_claim": "exact only if feasible and exact gap==0; otherwise quantify gap, no chosen near-optimality tolerance",
        "scope": "fixed B, fixed witness polyhedron only; not joint196 or global NDU",
        "data_scope": "the four existing inputs only; no Actor/world/holdout import or entropy",
        "private_outputs": "raw NNLS multiplier words, clipped words and original active/support row indices",
        "public_outputs": "source, protocol, proof, counts and exact scalar bounds only",
    }
    ref = publish(root/"PROTOCOL_FROZEN.json", canonical(protocol))
    publish(root/"FREEZE_RECEIPT.json", canonical({"schema": SCHEMA+".freeze", "protocol": ref,
            "new_model_calls": 0, "new_seed_draws": 0, "nnls_calls_before_freeze": 0}))
    print(json.dumps({"frozen": True, "protocol": str(root/"PROTOCOL_FROZEN.json"), **ref}), flush=True)


def _nnls_worker(send, matrix, target, maxiter):
    before_wall, before_cpu = time.monotonic(), time.process_time()
    try:
        from scipy.optimize import nnls
        result, residual = nnls(matrix, target, maxiter=maxiter)
        send.send({"status": "returned", "raw_lambda": result, "reported_residual": float(residual),
                   "wall_seconds": time.monotonic()-before_wall,
                   "cpu_seconds": time.process_time()-before_cpu})
    except BaseException as error:
        send.send({"status": "solver_error", "error_type": type(error).__name__,
                   "wall_seconds": time.monotonic()-before_wall,
                   "cpu_seconds": time.process_time()-before_cpu})
    finally:
        send.close()


def bounded_nnls(matrix, target, cap_seconds, maxiter):
    if "fork" not in multiprocessing.get_all_start_methods():
        return {"status": "fork_unavailable", "attempted": False}
    context = multiprocessing.get_context("fork")
    receive, send = context.Pipe(duplex=False)
    process = context.Process(target=_nnls_worker, args=(send, matrix, target, maxiter))
    before = time.monotonic()
    process.start()
    send.close()
    try:
        if receive.poll(cap_seconds):
            try:
                message = receive.recv()
            except EOFError:
                message = {"status": "worker_no_result"}
        else:
            message = {"status": "worker_timeout", "timeout_seconds": cap_seconds}
        process.join(timeout=2)
        if process.is_alive():
            process.terminate()
            process.join(timeout=2)
        if process.is_alive():
            process.kill()
            process.join(timeout=2)
        message.update(attempted=True, process_exit_code=process.exitcode,
                       parent_wall_seconds=time.monotonic()-before)
        return message
    finally:
        receive.close()
        if process.is_alive():
            process.kill()
            process.join(timeout=2)


def approximate(value):
    try:
        number = float(value)
        return number if math.isfinite(number) else None
    except (ValueError, OverflowError):
        return None


def run(protocol_path):
    protocol_path = Path(protocol_path).resolve(strict=True)
    raw_protocol = protocol_path.read_bytes()
    protocol = json_bytes(raw_protocol)
    if protocol["schema"] != SCHEMA+".protocol" or protocol["source_sha256"] != source_pins():
        raise ValueError("FROZEN_SOURCE_BINDING")
    if protocol["environment_versions"] != versions():
        raise ValueError("FROZEN_ENVIRONMENT_BINDING")
    input_root = Path(protocol["input_root"])
    for name, expected in INPUTS.items():
        if protocol["inputs"][name]["sha256"] != expected or file_sha(input_root/name) != expected:
            raise ValueError("FROZEN_INPUT_BINDING")
    attempt = protocol_path.parent/"attempt_v1"
    attempt.mkdir(mode=0o700, exist_ok=False)
    public = attempt/"public"
    private = attempt/"private"
    public.mkdir(mode=0o700); private.mkdir(mode=0o700)
    start_wall, start_cpu = time.monotonic(), time.process_time()
    publish(public/"STARTED.json", canonical({"schema": SCHEMA+".started",
            "protocol_sha256": digest(raw_protocol),
            "utc": datetime.datetime.now(datetime.timezone.utc).isoformat()}))
    def budget():
        if time.monotonic()-start_wall > protocol["bounds"]["soft_total_wall_seconds"]:
            raise TimeoutError("SOFT_TOTAL_DIAGNOSTIC_DEADLINE")
    try:
        if hasattr(os, "sched_setaffinity"):
            os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
        import numpy as np
        self_check = analytic_self_check()
        with np.load(input_root/"QP_OUTPUT.npz", allow_pickle=False) as data:
            if set(data.files) != {"theta", "center", "belief"}:
                raise ValueError("NPZ_FIELDS")
            arrays = {name: data[name] for name in data.files}
        for name, dimension in (("theta", 147), ("center", 147), ("belief", 49)):
            array = arrays[name]
            if array.shape != (dimension,) or array.dtype.kind != "f" or array.dtype.itemsize != 8 or not np.isfinite(array).all():
                raise ValueError("FINITE_BINARY64_VECTOR_SHAPE")
        candidate = gzip_json(input_root/"PRIVATE_CANDIDATE_BEFORE_REPLAY.json.gz",
                              protocol["bounds"]["decompressed_candidate_bytes"])
        network = candidate["network"]
        weights = np.asarray(network["w2"], dtype=np.float64)
        biases = np.asarray(network["b2"], dtype=np.float64)
        if weights.shape != (4, 48) or biases.shape != (4,) or not np.isfinite(weights).all() or not np.isfinite(biases).all():
            raise ValueError("CANDIDATE_OUTPUT_HEAD_SHAPE")
        actual = np.column_stack((weights, biases)).reshape(196)
        for current, stored in ((actual[:147], arrays["theta"]), (actual[147:], arrays["belief"])):
            if current.astype("<f8", copy=False).tobytes() != stored.astype("<f8", copy=False).tobytes():
                raise ValueError("CANDIDATE_NPZ_WORD_MISMATCH")
        q = tuple(binary64(x) for x in arrays["theta"])
        center = tuple(binary64(x) for x in arrays["center"])
        rows = gzip_json(input_root/"CONSTRAINTS.json.gz",
                         protocol["bounds"]["decompressed_constraints_bytes"])
        if not isinstance(rows, list) or len(rows) != protocol["dimensions"]["original_constraints"]:
            raise ValueError("ORIGINAL_CONSTRAINT_COUNT")
        first = primal_scan(rows, q, rational(protocol["active_threshold"]), budget)
        active = first["active"]
        active_ref = publish(private/"ACTIVE_SET.json", canonical({"original_row_indices": active,
                             "threshold": protocol["active_threshold"], "constant_rows_not_removed": True}))
        print(json.dumps({"phase": "exact_primal_scan", "constraints": len(rows),
                          "primal_feasible": first["passed"], "active_count": len(active)}), flush=True)
        raw_lambda = np.empty(0, dtype=np.float64)
        clipped = np.zeros(len(active), dtype=np.float64)
        nnls = {"status": "not_attempted", "attempted": False}
        if not first["passed"]:
            nnls["status"] = "primal_infeasible_skipped"
        elif not active:
            nnls["status"] = "empty_active_set"
        elif len(active) > protocol["active_cap"]:
            nnls["status"] = "active_cap_exceeded_unresolved"
        else:
            matrix = np.zeros((147, len(active)), dtype=np.float64, order="F")
            for column, original in enumerate(active):
                terms, _ = row_terms(rows[original], 147)
                for index, coefficient in terms:
                    matrix[index, column] = float(coefficient)
            target = np.asarray([float(x-y) for x, y in zip(q, center)], dtype=np.float64)
            if not np.isfinite(matrix).all() or not np.isfinite(target).all():
                nnls["status"] = "nonfinite_numerical_proposal_input"
            else:
                publish(public/"NNLS_STARTED.json", canonical({"protocol_sha256": digest(raw_protocol),
                        "active_count": len(active), "active_set_sha256": active_ref["sha256"],
                        "maxiter": 3*len(active), "attempt_number": 1}))
                nnls = bounded_nnls(matrix, target, protocol["nnls"]["worker_wall_seconds"],
                                    protocol["nnls"]["maxiter_multiplier"]*len(active))
                if nnls["status"] == "returned":
                    raw_lambda = np.asarray(nnls.pop("raw_lambda"), dtype=np.float64)
                    if raw_lambda.shape != (len(active),) or not np.isfinite(raw_lambda).all():
                        nnls["status"] = "invalid_multiplier_words"
                    else:
                        clipped = np.maximum(raw_lambda, 0.0)
                        nnls["negative_returned_words_clipped"] = int(np.count_nonzero(raw_lambda < 0))
                    nnls["reported_residual"] = approximate(nnls["reported_residual"])
            del matrix, target
        budget()
        np.savez_compressed(private/"RAW_NNLS_WITNESS.npz",
                            active_rows=np.asarray(active, dtype=np.int32),
                            raw_lambda=raw_lambda, clipped_lambda=clipped)
        exact_lambda = {int(index): binary64(value) for index, value in zip(active, clipped) if value != 0}
        private_witness = {"schema": SCHEMA+".private-witness",
                           "protocol_sha256": digest(raw_protocol),
                           "unlisted_original_rows_have_multiplier_zero": True,
                           "nonzero_multipliers": [[index, str(value)] for index, value in sorted(exact_lambda.items())]}
        witness_ref = publish(private/"EXACT_DUAL_WITNESS.json.gz",
                              gzip.compress(canonical(private_witness), mtime=0))
        exact = certify(rows, q, center, exact_lambda, budget)
        if exact["primal_feasible"] != first["passed"] or exact["minimum_slack"] != first["minimum_slack"]:
            raise AssertionError("INDEPENDENT_SCAN_DISAGREEMENT")
        solver = json_bytes((input_root/"QP_SOLVER.json").read_bytes())
        norm_matches = rational(solver["exact_q_delta_squared"]) == exact["q_delta_norm_squared"]
        unchanged = all(file_sha(input_root/name) == expected for name, expected in INPUTS.items())
        if not unchanged or protocol["source_sha256"] != source_pins():
            raise ValueError("INPUT_OR_SOURCE_CHANGED")
        scalar_names = ("minimum_slack", "q_delta_norm_squared", "primal_objective", "dual_lower_bound",
                        "primal_minus_dual", "half_stationarity_squared", "complementarity",
                        "proximity_squared_upper")
        scalars = {name: (None if exact[name] is None else
                         {"exact": str(exact[name]), "approximate": approximate(exact[name])})
                   for name in scalar_names}
        proximity = (decimal_sqrt_upper(exact["proximity_squared_upper"])
                     if exact["primal_feasible"] else None)
        result = {
            "schema": SCHEMA+".result", "protocol_sha256": digest(raw_protocol),
            "status": ("quantified_exact_fixed_polyhedron_gap" if exact["primal_feasible"] and nnls["status"] == "returned"
                       else "valid_bound_nontrivial_search_unresolved" if exact["primal_feasible"]
                       else "infeasible_primal_no_optimality_gap_claim"),
            "input_sha256": INPUTS, "source_sha256": protocol["source_sha256"],
            "environment_versions": versions(), "dimensions": protocol["dimensions"],
            "active_count": len(active), "nonzero_multiplier_count": len(exact_lambda),
            "nnls": nnls, "exact_primal_feasible": exact["primal_feasible"],
            "violated_original_constraints": len(exact["violated"]),
            "all_original_constraints_checked_twice": True,
            "candidate_q_and_fixed_belief_words_match_npz": True,
            "q_increment_norm_matches_upstream_exact_record": norm_matches,
            "belief_increment_norm_independently_recomputed": False,
            "identity_holds_exactly": exact["identity_exact"],
            "nonnegative_gap_terms_verified": exact["primal_feasible"],
            "exact_optimality_proved": exact["exact_optimality_proved"],
            "near_optimality_tolerance_not_selected": True,
            "scalars": scalars, "optimizer_distance_decimal_upper_24_places": proximity,
            "private_witness": witness_ref, "private_raw_nnls_sha256": file_sha(private/"RAW_NNLS_WITNESS.npz"),
            "analytic_self_check": self_check, "input_and_source_hashes_unchanged": unchanged,
            "model_calls": 0, "new_worlds": 0, "new_seed_draws": 0, "new_holdout_rows_read": 0,
            "wall_seconds": time.monotonic()-start_wall,
            "parent_cpu_seconds": time.process_time()-start_cpu,
            "child_cpu_seconds": resource.getrusage(resource.RUSAGE_CHILDREN).ru_utime+resource.getrusage(resource.RUSAGE_CHILDREN).ru_stime,
            "peak_parent_rss_kib_linux": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
            "scope": "Fixed B/fixed witness Q147 original rational polyhedron only; not joint196, all witness policies or NDU global optimality.",
            "deadline_scope": "NNLS child terminated after fixed wall budget; total budget checked between rows and phases, outer process cap required",
        }
        publish(public/"RESULT.json", canonical(result))
        publish(private/"PRIVATE_RESULT.json", canonical({"public_result_sha256": file_sha(public/"RESULT.json"),
                "violated_original_row_indices": exact["violated"]}))
        print(json.dumps({"completed": True, "status": result["status"], "nnls_status": nnls["status"],
                          "active_count": len(active), "support_count": len(exact_lambda),
                          "P": scalars["primal_objective"], "D": scalars["dual_lower_bound"],
                          "gap": scalars["primal_minus_dual"], "wall_seconds": result["wall_seconds"]}), flush=True)
    except BaseException as error:
        failure = {"schema": SCHEMA+".failure", "error_type": type(error).__name__,
                   "error": str(error)[:256], "protocol_sha256": digest(raw_protocol),
                   "attempt_may_have_started_nnls": (public/"NNLS_STARTED.json").exists(),
                   "no_automatic_retry": True, "wall_seconds": time.monotonic()-start_wall}
        publish(public/"FAILURE.json", canonical(failure))
        raise


def main():
    parser = argparse.ArgumentParser()
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--freeze", type=Path)
    mode.add_argument("--run", type=Path)
    parser.add_argument("--input-root", type=Path)
    args = parser.parse_args()
    if args.freeze:
        if args.input_root is None:
            parser.error("--input-root is required for freeze")
        freeze(args.input_root, args.freeze)
    else:
        run(args.run)


if __name__ == "__main__":
    main()
