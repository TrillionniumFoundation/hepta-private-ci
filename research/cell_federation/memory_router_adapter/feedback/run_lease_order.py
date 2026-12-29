"""One exact-PID execution of the separately registered zero-model lock control."""
import argparse
import json
from pathlib import Path
import sys
import time

REPOSITORY = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(REPOSITORY))
from research.cell_federation.memory_router_adapter.feedback.live_binding import (
    frozen, load_manifest)
from research.cell_federation.memory_router_adapter.records import require
from research.cell_federation.memory_router_adapter.run_model_controls import (
    CLEANUP_SECONDS, QUALIFICATION_SECONDS, execute, failure, read, sha, write)


def main():
    parser = argparse.ArgumentParser()
    for name in ("out", "sources", "sources-sha256", "compiled-build", "risk-source"):
        parser.add_argument("--"+name, required=True)
    args = parser.parse_args()
    out = Path(args.out)
    require(out.is_absolute() and sys.flags.optimize == 0, "lease_order_outer_paths_and_guards")
    out.mkdir(mode=0o700)
    started, cpu = time.monotonic_ns(), time.process_time_ns()
    manifest = before = None
    try:
        manifest = load_manifest(args.sources, args.sources_sha256)
        before = frozen(REPOSITORY, manifest, args.compiled_build, args.risk_source)
    except BaseException as error:
        write(out/"PRECHECK_FAILURE.json", dict(error=failure(error, "preflight"),
            actual_model_or_Cell_calls=0, qualification_spawned=False, automatic_retry=False))
        return 1
    command = [sys.executable, "-B", "-m",
        "research.cell_federation.memory_router_adapter.feedback.lease_order_control",
        "--out", str(out/"case"), "--sources", args.sources,
        "--sources-sha256", args.sources_sha256, "--compiled-build", args.compiled_build,
        "--risk-source", args.risk_source]
    write(out/"START.json", dict(command=command, source_manifest_sha256=args.sources_sha256,
        source_before=before, qualification_processes=1, python_threads=2,
        expected_rust_children=0, expected_model_calls=0, expected_Cell_calls=0,
        qualification_deadline_seconds=QUALIFICATION_SECONDS, cleanup_seconds=CLEANUP_SECONDS))
    process = execute(command, REPOSITORY, out)
    after = result = raw = None
    errors = []
    try:
        after = frozen(REPOSITORY, manifest, args.compiled_build, args.risk_source)
    except BaseException as error:
        errors.append(failure(error, "source_after"))
    try:
        raw = read(out/"case/RESULT.json")
        result = json.loads(raw)
        require(result["schema"] == "hepta.memory-feedback.lease-order-qualification.v1"
                and result["source_manifest_sha256"] == args.sources_sha256
                and result["actual_model_or_Cell_calls"] == 0
                and result["automatic_retry"] is False, "lease_order_actual_result_identity")
    except BaseException as error:
        errors.append(failure(error, "result_readback"))
    passed = (not errors and not process["errors"] and process["exit_code"] == 0
              and before == after and result is not None and result["status"] == "passed")
    receipt = dict(schema="hepta.memory-feedback.lease-order-process.v1",
        status="passed" if passed else "failed", qualification=process,
        source_before=before, source_after=after, errors=errors,
        result_sha256=None if raw is None else sha(raw),
        actual_model_or_Cell_calls=0, automatic_retry=False,
        guard_completion=None if result is None else result["control"],
        full_outer_wall_ns=time.monotonic_ns()-started, parent_cpu_ns=time.process_time_ns()-cpu,
        timing_scope="full qualification and readback; no addition of nested phase times",
        owner_or_authority_reset=False, original_scientific_controls_replayed=False)
    write(out/"FINISH.json", receipt)
    print(json.dumps(dict(status=receipt["status"], out=str(out), qualification_pid=process["pid"],
                         result_sha256=receipt["result_sha256"]), sort_keys=True), flush=True)
    return int(not passed)


if __name__ == "__main__":
    raise SystemExit(main())
