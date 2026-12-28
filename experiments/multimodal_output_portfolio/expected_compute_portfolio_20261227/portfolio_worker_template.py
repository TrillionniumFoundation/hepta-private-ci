"""One bounded original-training finite-portfolio study; preserve complete partial artifacts."""


import base64


import concurrent.futures


import fcntl


from fractions import Fraction

import hashlib


import io


import json


import math


import os


from pathlib import Path, PurePosixPath


import resource


import selectors


import signal


import subprocess


import sys


import time


import traceback


import urllib.request


import zipfile

import zlib


CONFIG = None


LOG_TRIGGER = 65536


LOG_COLLECTED_BOUND = 163840


PIPE_BOUND = 65536


def artifact_budget():
    terms = {"solutions_and_incremental_solutions": 2 * 156 * 8192,
             "complete_audit_traces": 2496 * 8192,
             "audit_npz_raw_arrays": 2496 * 76 * 8,
             "audit_npz_headers_and_deflate_expansion": 13 * 3072,
             "incremental_image_stream": 2496 * 64 * 8,
             "other_json_sources_provenance_and_exceptions": 2097152,
             "complete_child_logs": 2 * LOG_COLLECTED_BOUND,
             "outer_stored_zip_headers_and_terminal_receipt_reserve": 131072}
    terms["total_bound_bytes"] = sum(terms.values())
    terms["profile_artifact_limit_bytes"] = 32 * 1024 * 1024
    if terms["total_bound_bytes"] >= terms["profile_artifact_limit_bytes"]:
        raise ValueError("Complete-artifact bound exceeds the resource profile")
    return terms


def materialize(work):
    core = base64.b85decode(CONFIG["core_b85"])
    if digest(core) != CONFIG["core_sha256"]:
        raise ValueError("Embedded source archive changed")
    with zipfile.ZipFile(io.BytesIO(core)) as archive:
        if set(archive.namelist()) != set(CONFIG["core_members"]):
            raise ValueError("Embedded source member set changed")
        for name, expected in CONFIG["core_members"].items():
            write_member(work, name, checked(archive.read(name), expected))
    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as executor:
        futures = {name: executor.submit(fetch, entry) for name, entry in CONFIG["candidate_downloads"].items()}
        for name, future in futures.items():
            write_member(work, name, future.result())
    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as executor:
        restored = b"".join(executor.map(fetch, CONFIG["restored_parts"]))
    if digest(restored) != CONFIG["restored_sha256"]:
        raise ValueError("Pinned original training archive changed")
    with zipfile.ZipFile(io.BytesIO(restored)) as archive:
        for name, old_name in (("train.npz", "old_bundle/data/train.npz"),
                               ("numpy_model.py", "source/numpy_model.py")):
            write_member(work, name, checked(archive.read(old_name), CONFIG["input_manifest"][name]))
    for name, expected in CONFIG["input_manifest"].items():
        checked((work / safe_name(name)).read_bytes(), expected)


def qualify_coefficient_domain(work):
    """Only a resource-bound precondition; never change coefficients or retry a model."""
    import numpy as np
    protocol = json.loads((work / "src/PROTOCOL.json").read_text())
    with np.load(work / "train.npz", allow_pickle=False) as train:
        ids = train["id"]
    for item in protocol["candidates"]:
        path = work / ("collections/r3_seed" + str(item["seed"])) / "result" / (item["model"] + "_training_law.npz")
        with np.load(path, allow_pickle=False) as law:
            moment, cost = law["moment"], law["macs"]
            if (not np.array_equal(law["id"], ids) or moment.shape != (1078,) or cost.shape != (1078,)
                    or moment.dtype != np.float64 or cost.dtype != np.float64
                    or not np.isfinite(moment).all() or not np.isfinite(cost).all()
                    or not ((moment >= 0.1) & (moment <= 1.3)).all()
                    or not ((cost >= 5990) & (cost <= 14222)).all()):
                raise ValueError("Frozen-law coefficient range/layout violates declared artifact-size domain")
    return {"law_files": 9, "rows_per_law": 1078, "moment_range_checked": [0.1, 1.3],
            "expected_mac_range_checked": [5990, 14222], "coefficient_values_changed": False}


def digest(blob):
    return hashlib.sha256(blob).hexdigest()


def safe_name(name):
    path = PurePosixPath(name)
    if path.is_absolute() or ".." in path.parts or "\\" in name or not path.parts:
        raise ValueError("Unsafe archive member")
    return path


def checked(blob, expected):
    if len(blob) != expected["bytes"] or digest(blob) != expected["sha256"]:
        raise ValueError("Immutable byte contract mismatch")
    return blob


def fetch(contract):
    request = urllib.request.Request(contract["url"], headers={"User-Agent": "hepta-ndu-finite-portfolio"})
    with urllib.request.urlopen(request, timeout=30) as response:
        return checked(response.read(contract["bytes"] + 1), contract)


def write_member(work, name, blob):
    path = work / safe_name(name)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("xb") as handle:
        handle.write(blob)


def checkpoint(work, state, started):
    artifact, pending = Path("portfolio_artifacts.zip"), Path("portfolio_artifacts.pending.zip")
    with zipfile.ZipFile(pending, "w", zipfile.ZIP_STORED, allowZip64=True) as archive:
        for folder in ("evidence", "src", "logs", "result"):
            location = work / folder
            if location.exists():
                for path in sorted(location.rglob("*")):
                    if path.is_file():
                        archive.write(path, str(path.relative_to(work)))
    if pending.stat().st_size > state["complete_artifact_budget"]["total_bound_bytes"] - 65536:
        raise AssertionError("Frozen artifact-schema bound violated; do not claim completion")
    pending.replace(artifact)
    child = resource.getrusage(resource.RUSAGE_CHILDREN)
    state.update(wall_seconds=time.monotonic() - started,
                 child_cpu_seconds=child.ru_utime + child.ru_stime,
                 child_peak_rss_platform_units=child.ru_maxrss,
                 artifact={"name": artifact.name, "bytes": artifact.stat().st_size,
                           "sha256": digest(artifact.read_bytes())})
    receipt = Path("portfolio_receipt.pending.json")
    payload = json.dumps(state, indent=2, sort_keys=True, allow_nan=False) + "\n"
    if len(payload.encode()) > 65536:
        raise AssertionError("Terminal receipt reserve exceeded")
    receipt.write_text(payload)
    receipt.replace("portfolio_receipt.json")


def run_child(command, log_base, remaining):
    """Preserve all emitted logs; stop the owned process before its pipe budget can grow."""
    log_base.parent.mkdir(parents=True, exist_ok=True)
    pipes = {name: os.pipe() for name in ("stdout", "stderr")}
    for read_fd, _ in pipes.values():
        if fcntl.fcntl(read_fd, fcntl.F_GETPIPE_SZ) > PIPE_BOUND:
            fcntl.fcntl(read_fd, fcntl.F_SETPIPE_SZ, PIPE_BOUND)
        if fcntl.fcntl(read_fd, fcntl.F_GETPIPE_SZ) > PIPE_BOUND:
            raise RuntimeError("Cannot establish predeclared log-pipe bound")
        os.set_blocking(read_fd, False)
    started = time.monotonic()
    process = subprocess.Popen(command, stdout=pipes["stdout"][1], stderr=pipes["stderr"][1],
                               close_fds=True, start_new_session=True)
    for _, write_fd in pipes.values():
        os.close(write_fd)
    selector = selectors.DefaultSelector()
    streams, counts = {}, {"stdout": 0, "stderr": 0}
    reason = None
    for name, (read_fd, _) in pipes.items():
        selector.register(read_fd, selectors.EVENT_READ, name)
        streams[name] = log_base.with_suffix("." + name + ".log").open("xb")
    try:
        while selector.get_map():
            if reason is None and time.monotonic() - started >= remaining:
                reason = "wall_timeout"
                try:
                    os.killpg(process.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
                process.wait()
            for key, _ in selector.select(timeout=0.05):
                try:
                    block = os.read(key.fd, 4096)
                except BlockingIOError:
                    continue
                if not block:
                    selector.unregister(key.fd)
                    os.close(key.fd)
                    continue
                name = key.data
                streams[name].write(block)
                counts[name] += len(block)
                if reason is None and counts[name] > LOG_TRIGGER:
                    reason = "log_budget_stop"
                    try:
                        os.killpg(process.pid, signal.SIGKILL)
                    except ProcessLookupError:
                        pass
                    process.wait()
        status = process.wait()
    finally:
        if process.poll() is None:
            try:
                os.killpg(process.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            process.wait()
        for key in list(selector.get_map().values()):
            os.close(key.fd)
        selector.close()
        for stream in streams.values():
            stream.close()
    if max(counts.values()) > LOG_COLLECTED_BOUND:
        raise AssertionError("Owned process exceeded proved pipe/log allowance")
    return {"exit_code": 124 if reason == "wall_timeout" else 137 if reason else status,
            "termination_reason": reason, "wall_seconds": time.monotonic() - started,
            "log_bytes": counts, "logs_truncated": False,
            "stdout": str(log_base.with_suffix(".stdout.log")),
            "stderr": str(log_base.with_suffix(".stderr.log"))}


def fraction(value):
    result = Fraction(int(value["numerator"]), int(value["denominator"]))
    if not math.isfinite(value["float"]) or float(result) != value["float"]:
        raise ValueError("Invalid exact-rational output pack")
    return result


def verify_output(work):
    """Independent archive, exact-linear-residual and execution-alignment checks."""
    import numpy as np
    result = work / "result"
    manifest = json.loads((result / "FILE_MANIFEST.json").read_text())
    files = {path.name for path in result.iterdir() if path.is_file() and path.name != "FILE_MANIFEST.json"}
    if set(manifest) != files or "FAILED_RUN.json" in files:
        raise ValueError("Scientific result manifest is incomplete or contains failure")
    for name, expected in manifest.items():
        checked((result / safe_name(name)).read_bytes(), expected)
    protocol = json.loads((work / "src/PROTOCOL.json").read_text())
    summary = json.loads((result / "STUDY_SUMMARY.json").read_text())
    sources = {name: CONFIG["input_manifest"]["src/" + name]["sha256"]
               for name in ("portfolio_method.py", "run_training_portfolio.py", "PROTOCOL.json")}
    bindings = {str(work / name): entry["sha256"] for name, entry in CONFIG["input_manifest"].items()
                if not name.startswith("src/")}
    if (summary["source_sha256"] != sources or summary["frozen_input_sha256"] != bindings
            or [summary[key] for key in ("candidate_count", "pool_count", "budget_count", "completed_solutions")] != [9, 4, 39, 156]
            or any(summary[key] is not False for key in
                   ("new_evaluation_data_read", "candidate_weights_changed", "frozen_21_family_changed"))
            or summary["all_finite_coefficient_primal_dual_gaps_zero"] is not True
            or summary["resident_pool"]["raw_parameter_bytes"] != 1311840
            or summary["resident_pool"]["all_candidates_preloaded_before_dispatch"] is not True):
        raise ValueError("Scientific output source/population/scope differs from the fixed design")
    coefficient_doc = json.loads((result / "COEFFICIENTS.json").read_text())
    coefficients = coefficient_doc["coefficients"]
    candidate_names = [entry["id"] for entry in protocol["candidates"]]
    if set(coefficients) != set(candidate_names):
        raise ValueError("All nine archived candidates must be retained")
    for item in protocol["candidates"]:
        path = work / ("collections/r3_seed" + str(item["seed"])) / "result" / (item["model"] + "_training_law.npz")
        with np.load(path, allow_pickle=False) as law:
            for output_key, input_key in (("moment", "moment"), ("expected_compute", "macs")):
                independently_aggregated = sum((Fraction.from_float(float(x)) for x in law[input_key]), Fraction(0)) / 1078
                if fraction(coefficients[item["id"]][output_key]) != independently_aggregated:
                    raise ValueError("Coefficient differs from the exact stored-row mean")
    plans = json.loads((result / "SOLUTIONS.json").read_text())
    progress = [json.loads(line) for line in (result / "solutions.progress.jsonl").read_text().splitlines()]
    if plans != progress or len(plans) != 156:
        raise ValueError("All156 ordered solutions must agree with the incremental journal")
    feasible, expected_audits = [], []
    for index, plan in enumerate(plans):
        group, budget_index = divmod(index, 39)
        pool, budget = protocol["pools"][group], Fraction(protocol["budget_grid"][budget_index])
        if (plan["pool_index"] != group or plan["budget_index"] != budget_index or plan["pool"] != pool["name"]
                or fraction(plan["budget"]) != budget or len(json.dumps(plan, indent=2, sort_keys=True).encode()) + 256 > 8192):
            raise ValueError("Solution grid identity/order/registered size changed")
        costs = {name: fraction(coefficients[name]["expected_compute"]) for name in pool["candidate_ids"]}
        moments = {name: fraction(coefficients[name]["moment"]) for name in pool["candidate_ids"]}
        if plan["status"] == "infeasible":
            if budget >= min(costs.values()) or plan["weights"] or plan["support_size"] != 0:
                raise ValueError("Incorrectly discarded a feasible budget")
            continue
        if plan["status"] != "optimal" or budget < min(costs.values()):
            raise ValueError("Invalid finite-budget solution status")
        weights = {item["name"]: fraction(item["weight"]) for item in plan["weights"]}
        if (len(weights) != plan["support_size"] or not 1 <= len(weights) <= 2 or not set(weights) <= set(costs)
                or min(weights.values()) <= 0 or sum(weights.values(), Fraction(0)) != 1):
            raise ValueError("Invalid whole-policy portfolio weights")
        value = sum((weights[k] * moments[k] for k in weights), Fraction(0))
        cost = sum((weights[k] * costs[k] for k in weights), Fraction(0))
        multiplier = fraction(plan["dual_multiplier"])
        intercept = min(moments[k] + multiplier * costs[k] for k in costs)
        proof = plan["optimality_proof"]
        if (value != fraction(plan["objective_moment"]) or cost != fraction(plan["expected_compute"])
                or cost > budget or multiplier < 0 or value != intercept - multiplier * budget
                or multiplier * (cost - budget) != 0 or fraction(proof["primal_dual_gap"]) != 0
                or fraction(proof["complementarity_residual"]) != 0
                or set(proof["reduced_costs"]) != set(costs)
                or any(fraction(proof["reduced_costs"][k]) != moments[k] + multiplier * costs[k] - intercept for k in costs)
                or any(fraction(proof["reduced_costs"][k]) != 0 for k in weights)
                or abs(plan["root_ce"] + math.log(float(value)) / 2) > 2e-12
                or plan["CE_gain_vs_budget_feasible_pure"] < -2e-12
                or plan["CE_change_vs_best_unconstrained_pure"] > 2e-12):
            raise ValueError("Independent exact primal/dual residual or comparison failed")
        feasible.append(plan)
        expected_audits.extend((group, budget_index, row, weights) for row in range(16))
    if (summary["infeasible_solutions"] != 156 - len(feasible)
            or summary["two_policy_solutions"] != sum(p["support_size"] == 2 for p in feasible)
            or summary["nonbinding_solutions"] != sum(not p["budget_is_active"] for p in feasible)):
        raise ValueError("Summary omitted infeasible/two-policy/nonbinding outcomes")
    lines = (result / "AUDIT_TRACES.jsonl").read_bytes().splitlines()
    traces = [json.loads(line) for line in lines]
    count = len(expected_audits)
    if len(traces) != count or any(len(line) + 1 > 8192 for line in lines):
        raise ValueError("Actual trace coverage or resource bound changed")
    keys = {"input_id", "pool_index", "budget_index", "candidate_index", "token", "macs", "quality", "net", "moment",
            "selector_bits", "selector_rejections", "model_choice_calls", "image"}
    with np.load(result / "AUDIT_OUTPUTS.npz", allow_pickle=False) as archive:
        arrays = {key: archive[key] for key in archive.files}
    if (set(arrays) != keys or arrays["image"].shape != (count, 64)
            or any(arrays[key].shape != (count,) for key in keys - {"image"})
            or any(not np.isfinite(value).all() for value in arrays.values())
            or np.ascontiguousarray(arrays["image"], dtype="<f8").tobytes() != (result / "AUDIT_IMAGES.f64le").read_bytes()):
        raise ValueError("Full sampled-image archive differs from the incremental stream")
    with np.load(work / "train.npz", allow_pickle=False) as train:
        ids, target, labels = train["id"], train["target"], train["label"]
    route_costs = {"STOP": 5992, "T": 9292, "TI": 14220, "I": 11020, "IT": 14220}
    for j, (trace, expected) in enumerate(zip(traces, expected_audits)):
        group, budget_index, row, weights = expected
        selection = trace["selection"]
        selected = selection["selected_policy"]
        if (trace["audit_index"] != j or trace["pool_index"] != group or trace["budget_index"] != budget_index
                or trace["input_id"] != int(ids[row]) or selected not in weights
                or fraction(trace["selected_policy_weight"]) != weights[selected]
                or selection["whole_policy_selected_before_generation"] is not True
                or selection["candidate_forward_calls"] != 1 or selection["selector_dense_linear_macs"] != 0
                or trace["targets_used_only_for_offline_score_after_rollout"] is not True
                or trace["macs"] != route_costs[trace["route"]]):
            raise ValueError("Fixed-input exactly-one-policy dispatch audit is incomplete")
        mapping = {"input_id": int(ids[row]), "pool_index": group, "budget_index": budget_index,
                   "candidate_index": candidate_names.index(selected), "token": trace["token"], "macs": trace["macs"],
                   "quality": trace["quality"], "net": trace["net"], "moment": trace["moment"],
                   "selector_bits": selection["selector_random_bit_requests"],
                   "selector_rejections": selection["selector_integer_rejections"], "model_choice_calls": trace["model_choice_calls"]}
        if any(arrays[key][j] != value for key, value in mapping.items()):
            raise ValueError("Audit arrays disagree with their row trace")
        image = arrays["image"][j]
        header = json.dumps({"shape": [64], "dtype": image.dtype.str}, sort_keys=True).encode()
        if digest(header + b"\0" + np.ascontiguousarray(image).tobytes()) != trace["image_identity"]:
            raise ValueError("Actual image identity differs from its trace")
        truth = target[row].astype(np.float64)
        importance = 1 + 3 * truth
        importance /= importance.sum()
        quality = float((trace["token"] == int(labels[row])) * (1 - np.sum(importance * (image - truth) ** 2)))
        if (abs(quality - trace["quality"]) > 2e-12
                or abs(trace["net"] - (quality - 5e-6 * trace["macs"])) > 2e-12
                or abs(trace["moment"] - math.exp(-2 * trace["net"])) > 2e-12):
            raise ValueError("Offline target-dependent score differs from the retained actual output")
    if summary["execution_audit"]["rows"] != count or summary["selector_and_dispatch_work"]["audit_rows"] != count:
        raise ValueError("Completed audit count differs from the full trace coverage")
    for name, expected in CONFIG["input_manifest"].items():
        checked((work / safe_name(name)).read_bytes(), expected)
    return summary


def main():
    started = time.monotonic()
    work = Path("portfolio_work").resolve()
    work.mkdir(exist_ok=False)
    (work / "evidence").mkdir()
    state = {"schema": "hepta.ndu.finite-portfolio.worker.v1", "status": "started", "exit_code": 1,
             "scientific_execution_started": False, "new_evaluation_data_read": False,
             "r5_source_commit_declared": CONFIG["r5_source_commit_declared"],
             "builder_sha256": CONFIG["builder_sha256"],
             "scientific_qualification_sha256": CONFIG["scientific_qualification_sha256"],
             "worker_qualification_sha256": CONFIG["worker_qualification_sha256"],
             "complete_artifact_budget": artifact_budget()}
    phase = "materialize_and_verify_all_frozen_inputs"
    try:
        (work / "evidence/INPUT_MANIFEST.json").write_text(json.dumps(CONFIG["input_manifest"], indent=2, sort_keys=True) + "\n")
        materialize(work)
        phase = "qualify_coefficient_resource_domain"
        state["coefficient_domain_check"] = qualify_coefficient_domain(work)
        phase = "run_original_training_fixed_portfolio_study"
        command = [sys.executable, str(work / "src/run_training_portfolio.py"),
                   "--collections", str(work / "collections"), "--train", str(work / "train.npz"),
                   "--numpy-model", str(work / "numpy_model.py"), "--output", str(work / "result")]
        state["scientific_execution_started"] = True
        child = run_child(command, work / "logs/child", max(0.01, 540 - (time.monotonic() - started)))
        state["child_run"] = child
        state["scientific_exit_code"] = child["exit_code"]
        if child["exit_code"] != 0 or (work / "result/FAILED_RUN.json").exists():
            raise RuntimeError("Scientific portfolio study did not complete successfully")
        phase = "verify_full_output_and_immutable_inputs"
        summary = verify_output(work)
        state.update(status="complete", exit_code=0, completed_solutions=summary["completed_solutions"],
                     infeasible_solutions=summary["infeasible_solutions"],
                     two_policy_solutions=summary["two_policy_solutions"],
                     audit_rows=summary["execution_audit"]["rows"],
                     study_summary_sha256=digest((work / "result/STUDY_SUMMARY.json").read_bytes()))
    except BaseException as error:
        state.update(status="failed", exit_code=1, failed_phase=phase, error_type=type(error).__name__,
                     error=str(error), partial_files_retained=True)
        (work / "evidence/FAILED_RUN.json").write_text(json.dumps({"phase": phase, "type": type(error).__name__,
            "error": str(error), "traceback": traceback.format_exc(), "partial_files_retained": True,
            "new_evaluation_data_read": False}, indent=2) + "\n")
    checkpoint(work, state, started)
    print(json.dumps({"status": state["status"], "artifact": state["artifact"]}), flush=True)
    return state["exit_code"]


if __name__ == "__main__":
    sys.exit(main())


