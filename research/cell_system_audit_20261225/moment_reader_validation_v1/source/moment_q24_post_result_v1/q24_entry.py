"""Explicit new post-result cold verification; no old result or fitted point changes."""
import argparse
import hashlib
import json
import pathlib
import resource
import sys
import time
import traceback

START_WALL, START_CPU = time.monotonic_ns(), time.process_time_ns()
FILES = {"q24_entry.py", "q24_admission.py", "q24_numeric.py", "q24_io.py",
         "METHOD_CONTRACT.json", "VERIFICATION_CONTRACT.json", "SOURCE_BINDINGS.json",
         "GO_TEMPLATE.json", "EXECUTION_INPUTS_TEMPLATE.json", "README.md", "DERIVATION.md"}


def require(ok, message):
    if not ok:
        raise ValueError(message)


class ArtifactWriteFailure(BaseException):
    """A partial write is terminal; never spend an incomplete artifact ledger."""


def write(io, root, name, value, artifacts):
    try:
        remaining = 31 * 1024 ** 2 - sum(pin["bytes"] for pin in artifacts)
        pin = io.write_new(root / name, value, max_bytes=remaining)
        artifacts.append(pin)
        require(sum(pin["bytes"] for pin in artifacts) <= 31 * 1024 ** 2, "hard artifact budget")
        return pin
    except BaseException as error:
        raise ArtifactWriteFailure("artifact write failed; no later artifact is permitted") from error


def admit_source(package, path, expected):
    require(path == package / "SOURCE_MANIFEST.json" and not path.is_symlink(), "literal new source manifest")
    raw = path.read_bytes()
    require(hashlib.sha256(raw).hexdigest() == expected, "new frozen source digest")
    manifest = json.loads(raw)
    require(manifest["schema"] == "hepta.learn.moment-q24-sources.v1"
            and manifest["verification"] == "q24_diagonal_normal_bound_post_result_v1"
            and len(manifest["files"]) == len(FILES)
            and {r["path"] for r in manifest["files"]} == FILES, "complete unique new source closure")
    for row in manifest["files"]:
        target = package / row["path"]
        require(not target.is_symlink() and target.resolve().is_relative_to(package), "contained new source")
        data = target.read_bytes()
        require(len(data) == row["bytes"] and hashlib.sha256(data).hexdigest() == row["sha256"],
                "exact reviewed cold verifier bytes")
    return {"path": str(path), "bytes": len(raw), "sha256": expected}


def main():
    parser = argparse.ArgumentParser()
    for key in ("inputs", "inputs-sha256", "go", "go-sha256", "manifest", "manifest-sha256"):
        parser.add_argument("--" + key, required=True)
    args = parser.parse_args()
    require(sys.platform == "linux" and sys.flags.isolated == 1 and sys.flags.no_site == 1
            and sys.dont_write_bytecode and sys.flags.optimize == 0, "isolated stdlib-only unoptimized cold process")
    package = pathlib.Path(__file__).resolve().parent
    manifest = admit_source(package, pathlib.Path(args.manifest), args.manifest_sha256)
    sys.path.insert(0, str(package))
    import q24_io as io
    from q24_admission import admit, BUDGET, METHOD, SCOPE, VERIFICATION
    from q24_numeric import verify
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    resource.setrlimit(resource.RLIMIT_CPU, (120, 120))
    resource.setrlimit(resource.RLIMIT_AS, (2 * 1024 ** 3, 2 * 1024 ** 3))
    resource.setrlimit(resource.RLIMIT_FSIZE, (8 * 1024 ** 2, 8 * 1024 ** 2))
    for path, digest in ((args.inputs, args.inputs_sha256), (args.go, args.go_sha256)):
        io.read(path, 65536)
        require(io.READS[path]["sha256"] == digest, "exact new control bytes")
    cp, gp = io.READS[args.inputs], io.READS[args.go]
    state = admit(io, package, cp, gp, manifest)
    output, artifacts = state["output"], []
    deadline = START_WALL + BUDGET["wall_seconds"] * 1000000000
    require(time.monotonic_ns() < deadline, "all admission work consumes this new bounded run")
    io.install_boundary(output)
    output.mkdir(mode=0o700)
    start = write(io, output, "Q24_POST_RESULT_START.json", {
        "schema": "hepta.learn.moment-q24-start.v1", "method": METHOD, "verification": VERIFICATION,
        "scope": SCOPE, "execution_inputs": cp, "execution_go": gp, "source_manifest": manifest,
        "verification_contract": state["config"]["verification_contract"], "budget": BUDGET,
        "original_failed_result": state["originals"]["result"],
        "original_solver_input": state["originals"]["actual_solver_inputs"],
        "original_solver_return": state["originals"]["actual_raw_solver_return"],
        "original_terminal": state["config"]["original_terminal"],
        "deadline_monotonic_ns": deadline, "original_fit_status": "FAILED_NO_CANDIDATE",
        "new_science_counts": {"solver": 0, "Reader": 0, "native": 0, "V1_V2_E_payload_reads": 0},
        "old_result_reclassification_authorized": False}, artifacts)
    docs = state["documents"]
    bounds_pin, candidate, error = None, None, None
    status = "COLD_VERIFICATION_REJECTED"
    try:
        bounds = verify(docs["original_T1_inputs"], docs["original_parent"], docs["actual_solver_inputs"],
                        docs["actual_raw_solver_return"], docs["original_fit_result"])
        bounds_pin = write(io, output, "FINAL_Q24_OPTIMALITY_BOUNDS.json", bounds, artifacts)
        for key in ("result", "original_T1_inputs", "original_parent", "original_profile",
                    "actual_solver_inputs", "actual_raw_solver_return", "original_fit_result"):
            io.pinned(state["originals"][key])
        require(time.monotonic_ns() < deadline
                and time.time_ns() // 1000000 < docs["original_profile"]["owner_expires_unix_ms"],
                "same budget and unextended original profile lease")
        if bounds["q24_gap_gate_passed"]:
            theta = bounds["theta_q24"]
            head = dict(docs["original_parent"])
            head.update(value_q24=theta[:12], local_q24=theta[12:24], bias_q24=theta[24])
            candidate = write(io, output, "POST_RESULT_CANDIDATE.head.json", head, artifacts)
            status = "POST_RESULT_NUMERIC_CANDIDATE_ONLY"
    except Exception:
        error = traceback.format_exc()
        write(io, output, "Q24_POST_RESULT_FAILURE.json", {
            "schema": "hepta.learn.moment-q24-failure.v1", "error": error,
            "original_failed_result": state["originals"]["result"], "automatic_retry": False,
            "new_solver_calls": 0, "old_failure_reclassified": False}, artifacts)
    inventory = write(io, output, "ORIGINAL_READ_INVENTORY.json",
                      sorted(io.READS.values(), key=lambda v: v["path"]), artifacts)
    result = write(io, output, "Q24_POST_RESULT.json", {
        "schema": "hepta.learn.moment-q24-result.v1", "status": status, "method": METHOD,
        "verification": VERIFICATION, "scope": SCOPE, "start": start, "source_manifest": manifest,
        "verification_contract": state["config"]["verification_contract"],
        "original_failed_result": state["originals"]["result"],
        "original_fit_status_unchanged": "FAILED_NO_CANDIDATE",
        "original_fit_result": state["originals"]["original_fit_result"],
        "original_solver_inputs": state["originals"]["actual_solver_inputs"],
        "original_solver_return": state["originals"]["actual_raw_solver_return"],
        "original_terminal": state["config"]["original_terminal"],
        "original_parent": state["originals"]["original_parent"],
        "original_profile": state["originals"]["original_profile"],
        "original_T1_inputs": state["originals"]["original_T1_inputs"],
        "optimality_bounds": bounds_pin, "candidate": candidate, "error": error,
        "original_read_inventory": inventory, "budget": BUDGET,
        "new_counts": {"solver": 0, "Reader": 0, "native": 0, "V1_V2_E_payload_reads": 0},
        "observed_cost_before_result_serialization": {
            "wall_ns_after_stdlib_import": time.monotonic_ns() - START_WALL,
            "process_cpu_ns_after_stdlib_import": time.process_time_ns() - START_CPU,
            "linux_peak_rss_bytes": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * 1024,
            "artifact_bytes_before_result": sum(pin["bytes"] for pin in artifacts),
            "excludes_startup_and_final_result_serialization_fsync_exit": True},
        "awaiting_actual_outer_durable_exit_and_full_costs": True,
        "outer_log_hard_cap_enforced": False, "outer_log_cost_mode": "ACTUAL_TERMINAL_OBSERVATION",
        "original_results_or_profile_modified": False, "new_solver_or_training_run": False,
        "V2_evaluation_performed": False, "selection_or_next_use_performed": False,
        "StudyChain_generation_closed": False, "adoption_authority": False}, artifacts)
    require(time.monotonic_ns() < deadline, "final new result remains within declared cold deadline")
    print(json.dumps({"status": status, "result": result, "candidate": candidate}, sort_keys=True))


if __name__ == "__main__":
    main()
