"""New explicit GO + retained-T1 one-solve entry; no Reader, HIA, V1 or E."""
import argparse
from fractions import Fraction
import hashlib
import importlib.util
import json
import math
import os
import pathlib
import resource
import stat
import sys
import time

SOURCE_FILES = {
    "moment_entry.py", "moment_admission.py", "moment_fit.py", "moment_numeric.py", "moment_io.py",
    "references/dependency_guard.py", "METHOD_CONTRACT.json", "README.md",
    "EXECUTION_INPUTS_TEMPLATE.json", "GO_TEMPLATE.json", "SOURCE_BINDINGS.json",
}
START_WALL, START_CPU = time.monotonic_ns(), time.process_time_ns()


def require(ok, message):
    if not ok:
        raise ValueError(message)


def source_admission(package, path, expected):
    require(path == package / "SOURCE_MANIFEST.json" and not path.is_symlink(), "literal new source manifest")
    raw = path.read_bytes()
    require(hashlib.sha256(raw).hexdigest() == expected, "new method source manifest digest")
    manifest = json.loads(raw)
    require(manifest["schema"] == "hepta.learn.T1-moment-sources.v1"
            and manifest["method"] == "T1_schur_moment_ridge_v1"
            and len(manifest["files"]) == len(SOURCE_FILES)
            and {row["path"] for row in manifest["files"]} == SOURCE_FILES, "complete unique frozen new source set")
    for row in manifest["files"]:
        p = package / row["path"]
        require(not p.is_symlink() and p.resolve().is_relative_to(package), "contained frozen source")
        data = p.read_bytes()
        require(len(data) == row["bytes"] and hashlib.sha256(data).hexdigest() == row["sha256"],
                "same reviewed new source bytes")
    return {"path": str(path), "bytes": len(raw), "sha256": expected}


def argument_pin(io, path, expected):
    io.read(path, 65536)
    pin = io.READS[str(path)]
    require(pin["sha256"] == expected, "exact root-provided control digest")
    return pin


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--inputs", required=True)
    parser.add_argument("--inputs-sha256", required=True)
    parser.add_argument("--go", required=True)
    parser.add_argument("--go-sha256", required=True)
    parser.add_argument("--manifest", required=True)
    parser.add_argument("--manifest-sha256", required=True)
    args = parser.parse_args()
    require(sys.platform == "linux" and sys.flags.isolated == 1
            and sys.dont_write_bytecode and sys.flags.optimize == 0,
            "actual Linux isolated unoptimized no-bytecode process")
    package = pathlib.Path(__file__).resolve().parent
    manifest_pin = source_admission(package, pathlib.Path(args.manifest), args.manifest_sha256)
    sys.path.insert(0, str(package))
    import moment_io as io
    from moment_admission import admit, BUDGET, METHOD, SCOPE
    from moment_fit import OneShotMomentFit
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    resource.setrlimit(resource.RLIMIT_CPU, (120, 120))
    resource.setrlimit(resource.RLIMIT_AS, (2 * 1024 ** 3, 2 * 1024 ** 3))
    resource.setrlimit(resource.RLIMIT_FSIZE, (8 * 1024 ** 2, 8 * 1024 ** 2))
    config_pin = argument_pin(io, pathlib.Path(args.inputs), args.inputs_sha256)
    go_pin = argument_pin(io, pathlib.Path(args.go), args.go_sha256)
    state = admit(io, package, config_pin, go_pin, manifest_pin)
    output, artifacts = state["output"], []
    deadline = START_WALL + BUDGET["wall_seconds"] * 1_000_000_000
    require(time.monotonic_ns() < deadline, "admission within new budget")
    io.install_boundary(output)
    output.mkdir(mode=0o700)
    beginning = write_artifact(io, output, "MOMENT_RUN_START.json", {
        "schema": "hepta.learn.T1-moment-run-start.v1", "method": METHOD, "scope": SCOPE,
        "status": "ADMITTED_NEW_METHOD_NOT_YET_FITTED",
        "execution_inputs": config_pin, "execution_go": go_pin, "source_manifest": manifest_pin,
        "method_contract": state["method_contract"], "diagnostic_result": state["config"]["diagnostic_result"],
        "diagnostic_terminal": state["config"]["diagnostic_terminal"],
        "original_T1_fit_inputs": state["input_pin"], "original_parent": state["parent_pin"],
        "original_profile": state["profile_pin"], "original_profile_lease_extended": False,
        "budget": BUDGET, "started_monotonic_ns_after_stdlib_import": START_WALL,
        "absolute_monotonic_deadline_ns": deadline, "recorded_unix_ns": time.time_ns(),
        "old_history_reclassified": False, "is_original_fixed_A4_method": False,
        "new_counts_so_far": {"solver": 0, "Reader": 0, "hia_f0": 0, "V1_labels": 0, "E": 0},
        "adoption_authority": False}, artifacts)
    guard = dependency_guard(package)
    deps = guard.activate(state["dependency"]["path"], state["dependency"]["sha256"])
    activation = write_artifact(io, output, "ACTUAL_DEPENDENCIES_BEFORE.json",
                                deps.provenance, artifacts)
    reservation = write_artifact(io, output, "SOLVER_RESERVATION.json", {
        "schema": "hepta.learn.T1-moment-solver-reservation.v1", "method": METHOD,
        "status": "RESERVED_NOT_STARTED", "maximum_calls": 1, "actual_calls_known_here": 0,
        "automatic_retries": 0, "eta_zero_calls": 0, "start": beginning,
        "original_fit_inputs": state["input_pin"], "original_parent": state["parent_pin"],
        "dependency_activation": activation, "absolute_monotonic_deadline_ns": deadline}, artifacts)
    require(time.monotonic_ns() < deadline, "remaining budget before sole fit")
    def input_sink(value):
        value = dict(value)
        value.update(source_manifest=manifest_pin, execution_inputs=config_pin,
                     execution_go=go_pin, solver_reservation=reservation,
                     original_T1_fit_inputs=state["input_pin"], original_parent=state["parent_pin"],
                     actual_dependency_activation=activation)
        return write_artifact(io, output, "ACTUAL_SOLVER_INPUTS.json", value, artifacts)

    def raw_sink(value):
        value = dict(value)
        value.update(source_manifest=manifest_pin, execution_inputs=config_pin,
                     execution_go=go_pin, solver_reservation=reservation)
        return write_artifact(io, output, "ORIGINAL_SOLVER_RETURN.json", value, artifacts)

    runner = OneShotMomentFit()
    fit = runner.fit(deps, state["phi"], state["targets"], state["parent_q24"],
                     input_sink=input_sink, raw_sink=raw_sink)
    original_fit = write_artifact(io, output, "ORIGINAL_MOMENT_FIT_RESULT.json", fit, artifacts)
    require(fit["solver_attempts"] == runner.solver_attempts <= 1
            and fit["solver_returns"] == runner.solver_returns <= runner.solver_attempts,
            "one actual solve accounting reconciles with the original returned report")
    after = write_artifact(io, output, "ACTUAL_DEPENDENCIES_AFTER.json",
                          {"mapped_shared_objects": deps.verify_unchanged()}, artifacts)
    for pin in (state["input_pin"], state["parent_pin"], state["profile_pin"],
                state["config"]["diagnostic_result"]):
        io.pinned(pin)
    require(time.monotonic_ns() < deadline, "new fit and checks completed within fixed budget")
    require(time.time_ns() // 1000000 < state["profile"]["owner_expires_unix_ms"],
            "unchanged original profile lease remains valid")
    candidate = None
    if fit["status"] in ("NEW_METHOD_NUMERIC_CANDIDATE_ONLY", "NOOP_PARENT_ETA_ZERO"):
        expected = state["diagnostic"]["numerical_diagnostics"]["ridge_geometry"][
            "suggested_T1_only_common_feature_scale_eta"]
        require(all(fit["scale"]["eta"][k] == expected[k]
                    for k in ("numerator_hex", "denominator_hex")),
                "new scale equals the exact T1-only value in the actual preceding diagnostic")
        if fit["status"] == "NEW_METHOD_NUMERIC_CANDIDATE_ONLY":
            require(runner.solver_attempts == runner.solver_returns == 1,
                    "new candidate requires one actual returned solve")
            theta = fit["theta_q24"]
            head = dict(state["parent"])
            head.update(value_q24=theta[:12], local_q24=theta[12:24], bias_q24=theta[24])
            candidate = write_artifact(io, output, "NEW_METHOD_CANDIDATE.head.json", head, artifacts)
        else:
            require(runner.solver_attempts == runner.solver_returns == 0
                    and fit["theta_q24"] == state["parent_q24"], "predeclared zero-scale no-op")
    inventory = write_artifact(io, output, "ORIGINAL_READ_INVENTORY.json",
                              sorted(io.READS.values(), key=lambda item: item["path"]), artifacts)
    terminal = {
        "schema": "hepta.learn.T1-moment-run-result.v1", "method": METHOD, "scope": SCOPE,
        "status": fit["status"], "awaiting_actual_outer_durable_exit": True,
        "implementation_revision": 3,
        "start": beginning, "solver_reservation": reservation, "original_fit_result": original_fit,
        "actual_solver_inputs": fit.get("durable_actual_solver_inputs"),
        "actual_raw_solver_return": fit.get("durable_raw_solver_return"),
        "original_parent": state["parent_pin"], "original_T1_inputs": state["input_pin"],
        "original_profile": state["profile_pin"], "candidate": candidate,
        "method_contract": state["method_contract"], "source_manifest": manifest_pin,
        "actual_dependency_activation": activation, "actual_dependencies_after": after,
        "actual_original_read_inventory": inventory,
        "actual_counts": {"solver_attempts": runner.solver_attempts,
                          "solver_returns": runner.solver_returns, "Reader": 0,
                          "hia_f0": 0, "V1_label_reads": 0, "E_reads": 0},
        "new_process_cost_before_terminal_serialization": {
            "wall_ns_after_stdlib_import": time.monotonic_ns() - START_WALL,
            "process_cpu_ns_after_stdlib_import": time.process_time_ns() - START_CPU,
            "process_peak_rss_bytes_linux": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * 1024,
            "artifact_bytes_before_terminal": sum(p["bytes"] for p in artifacts),
            "includes_dependency_activation_and_exact_checks": True,
            "excludes_startup_terminal_serialization_fsync_and_outer_exit": True,
            "outer_full_cost_still_required": True,
            "outer_log_hard_cap_enforced": False,
            "outer_log_cost_mode": "ACTUAL_TERMINAL_OBSERVATION",
            "complete_untruncated_outer_logs_and_terminal_still_required": True,
            "missing_or_truncated_outer_cost_is_not_closed": True},
        "prior_V1_was_seen_before_method_proposal": True,
        "new_generalization_established": False, "V2_evaluation_performed": False,
        "owner_selection_attempted": False, "selected_next_use_performed": False,
        "old_results_or_profile_modified": False, "is_original_fixed_A4_method": False,
        "full_original_study_closed": False, "adoption_authority": False,
    }
    result = write_artifact(io, output, "MOMENT_RUN_RESULT.json", terminal, artifacts)
    print(json.dumps({"status": fit["status"], "result": result, "candidate": candidate}, sort_keys=True))



def dependency_guard(package):
    path = package / "references/dependency_guard.py"
    name = "moment_actual_dependency_guard"
    require(name not in sys.modules, "fresh qualified dependency guard")
    spec = importlib.util.spec_from_file_location(name, path)
    value = importlib.util.module_from_spec(spec)
    sys.modules[name] = value
    spec.loader.exec_module(value)
    return value


class ArtifactWriteFailure(BaseException):
    """A partial file may exist outside the completed-pin ledger; never continue."""


def write_artifact(io, output, name, value, artifacts):
    try:
        remaining = 31 * 1024 ** 2 - sum(p["bytes"] for p in artifacts)
        pin = io.write_new(output / name, value, max_bytes=remaining)
        artifacts.append(pin)
        require(sum(p["bytes"] for p in artifacts) <= 31 * 1024 ** 2,
                "31 MiB artifact hard limit; outer logs separately observed without a hard cap")
        return pin
    except BaseException as error:
        # A flush/fsync/receipt failure can leave an uncounted file. The fatal
        # type bypasses fit's ordinary Exception handler, so no later output
        # can spend a remaining budget that omitted that partial original.
        raise ArtifactWriteFailure("artifact write failed; stop all subsequent artifact writes") from error


if __name__ == "__main__":
    main()

