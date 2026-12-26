"""One new isolated profile qualification; refuses missing reviewed identities."""
import argparse
from hashlib import sha256
import json
import os
from pathlib import Path
import resource
import sys
import time

ENTERED = time.monotonic()
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from admission import load_source, runtime_identity, recheck_materialization
from retention import Store, json_write, raw_write, manifest, failure
from runtime_job_identity import observe_job, require_same_job

def run(args):
    job_before = observe_job(os.environ)
    if job_before["job_id"] != args.runtime_job_id:
        raise ValueError("child did not inherit the original outer runtime job")
    source = load_source(HERE, args.source_manifest)
    lock = runtime_identity(args.environment_lock, args.environment_sha256,
                            args.source_manifest, expected_job=job_before)
    record = json.loads(Path(args.materialization).read_bytes())
    if record["source_manifest_sha256"] != args.source_manifest:
        raise ValueError("materialization candidate identity differs")
    recheck_materialization(args.hepta_root, record)
    requested = {"RLIMIT_AS": (4 << 30, 4 << 30), "RLIMIT_CPU": (280, 290),
                 "RLIMIT_FSIZE": (32 << 20, 32 << 20), "RLIMIT_NOFILE": (128, 128),
                 "RLIMIT_CORE": (0, 0)}
    for name, pair in requested.items():
        resource.setrlimit(getattr(resource, name), pair)
    actual = {name: list(resource.getrlimit(getattr(resource, name))) for name in requested}
    if actual != {k: list(v) for k, v in requested.items()}:
        raise ValueError("actual resource limits differ")
    allowed = os.sched_getaffinity(0)
    if not allowed:
        raise ValueError("no owned CPU available")
    os.sched_setaffinity(0, {min(allowed)})
    store = Store(args.output, max(0.0, 290 - (time.monotonic() - ENTERED)))
    errors = []
    caught = None
    outcome = None
    job_after = None
    def retain_final_job():
        nonlocal job_after
        job_after = observe_job(os.environ)
        json_write(store.root / "RUNTIME_JOB_AFTER.json", job_after)
        require_same_job(job_before, job_after)
    try:
        json_write(store.root / "ADMISSION.json", {
            "schema": "hia.isolated-shr.admission.v1", "commit": args.commit,
            "source_manifest_sha256": args.source_manifest,
            "environment_sha256": args.environment_sha256, "environment": lock,
            "runtime_job_before": job_before,
            "requested_limits": requested, "actual_limits": actual,
            "affinity": sorted(os.sched_getaffinity(0)), "nice": os.getpriority(os.PRIO_PROCESS, 0),
            "materialization_sha256": sha256(Path(args.materialization).read_bytes()).hexdigest(),
            "initialization_elapsed_seconds": time.monotonic() - ENTERED})
        if os.getpriority(os.PRIO_PROCESS, 0) != 15:
            raise ValueError("isolated qualification requires nice 15")
        sys.path.insert(1, str(Path(args.hepta_root).resolve()))
        from artifact_checks import build_positives, check_refusals, check_mutants
        from native_checks import run_native, check_host_refusals
        from hepta.hia_safe_core import _checker_source_identity
        before = _checker_source_identity()
        json_write(store.root / "CHECKER_BEFORE.json", before)
        structural = check_refusals(store)
        host = check_host_refusals(store)
        artifacts = build_positives(store, HERE, lock["linker"]["path"])
        negatives = check_mutants(store, artifacts)
        native, kept = run_native(store, artifacts)
        after = _checker_source_identity()
        json_write(store.root / "CHECKER_AFTER.json", after)
        recheck_materialization(args.hepta_root, record)
        if before != after:
            raise ValueError("independent checker source changed")
        job_science_end = observe_job(os.environ)
        json_write(store.root / "RUNTIME_JOB_SCIENCE_END.json", job_science_end)
        require_same_job(job_before, job_science_end)
        expected_counts = {"assemble": 7, "assemble_for_refusal": 8,
                           "profile_refusal": 8, "decoder_refusal": 7, "host_refusal": 24,
                           "integer_reference": 504, "fraction_reference": 504,
                           "emit": 7, "compile_with_reemit": 7,
                           "independent_proof": 10, "sealed_load": 7,
                           "live_binding": 7, "native_call": 1152}
        if store.counts != expected_counts:
            raise ValueError("fixed selected API-call ledger differs")
        outcome = {"schema": "hia.isolated-shr.qualification.v1", "passed": True,
            "commit": args.commit, "source_manifest_sha256": args.source_manifest,
            "environment_sha256": args.environment_sha256,
            "runtime_job_before": job_before, "runtime_job_after": job_science_end,
            "positive_artifacts": len(artifacts), "positive_obligations": 35,
            "semantic_refutations": len(negatives), "structural_refusals": len(structural),
            "host_refusals": len(host), "native_return_count": len(native),
            "general_gate_clean": 504, "general_gate_dirty_high_words": 504,
            "shift_native": 80, "mul_native": 64,
            "counts": store.counts, "counter_scope": "named wrapper invocations, not every internal function/arithmetic step",
            "canonical_emit_api_calls_including_compile": 14,
            "finite_native_not_an_all_input_proof": True,
            "independent_isa_model_is_trusted_python": True,
            "agent_service_profile_issued": False, "production_runtime_changed": False,
            "new_vm_calls": 0, "old_posterior_calls": 0,
            "scientific_elapsed_seconds": time.monotonic() - store.started}
        json_write(store.root / "RESULT.json", outcome)
        store.event("result_persisted", passed=True)
    except BaseException as exc:
        caught = failure(exc)
        try:
            json_write(store.root / "FAILURE.json", caught)
        except BaseException as secondary:
            errors.append({"phase": "failure_write", **failure(secondary)})
    finally:
        for label, action in (
            ("runtime_job", retain_final_job),
            ("close", lambda: store.event("journal_close", error=caught, counts=store.counts)),
            ("process", lambda: json_write(store.root / "PROCESS.json", {
                "status": "PASSED" if caught is None and outcome is not None and not errors else "FAILED",
                "error": caught, "finalization_errors": list(errors),
                "runtime_job_before": job_before, "runtime_job_after": job_after,
                "counts": store.counts, "wall_seconds": time.monotonic() - ENTERED})),
            ("manifest", lambda: json_write(store.root / "FILE_MANIFEST.json", manifest(store.root, errors)))):
            try:
                action()
            except BaseException as exc:
                errors.append({"phase": label, **failure(exc)})
                print(json.dumps(errors[-1]), file=sys.stderr, flush=True)
    return 0 if caught is None and outcome is not None and not errors else 1

if __name__ == "__main__":
    p = argparse.ArgumentParser()
    for name in ("commit", "source-manifest", "environment-lock", "environment-sha256",
                 "materialization", "hepta-root", "output", "runtime-job-id"):
        p.add_argument("--" + name, required=True)
    raise SystemExit(run(p.parse_args()))
