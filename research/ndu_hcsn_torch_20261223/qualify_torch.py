"""Prospectively frozen CPU Torch qualification; never trains or selects a model."""
import argparse
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import re
import time
import traceback

from qualification_sources import (archive_output, check_archives, check_sources,
    check_vjp_audit, check_dependency_receipt, identity, preserve_sources, write_plain_json)


def utc_now():
    return datetime.now(timezone.utc).isoformat()


def failure(error):
    message = re.sub(r"(?<![A-Za-z0-9])/(?:[^\s'\"]+/)*([^\s'\"]+)",
                     r"<path>/\1", str(error))
    return dict(type=type(error).__name__, message=message,
        frames=[dict(file=Path(item.filename).name, line=item.lineno,
                     function=item.name) for item in traceback.extract_tb(error.__traceback__)])


def runtime_gates(observed):
    requested = observed["requested_threads"]
    pools = observed["observed_threadpools"]
    actual = observed["actual_modules"]
    version_match = all(actual[name]["version"] == observed["package_versions"][name]
                        for name in ("numpy", "scipy", "mpmath", "torch"))
    return dict(actual_import_versions_match_distribution=version_match,torch_threads_one=observed["torch_threads"] == 1,
        torch_interop_threads_one=observed["torch_interop_threads"] == 1,
        deterministic_algorithms=observed["deterministic_algorithms"] is True,
        cpu_autocast_disabled=observed["cpu_autocast_enabled"] is False,
        requested_blas_threads_one=all(value == "1" for value in requested.values()),
        observed_blas_threads_one_or_unavailable=(pools is None or
            all(item.get("num_threads") == 1 for item in pools
                if item.get("user_api") == "blas")))


def run(args):
    output = Path(args.output)
    output.mkdir(parents=True, exist_ok=False)
    started = time.perf_counter()
    status = dict(schema="hepta.ndu.torch-qualification.result.v1",
                  started_utc=utc_now(), completed=False, passed=False,
                  experiment="qualification_only_no_training_or_model_selection")
    context = None
    evidence = None
    writer = write_plain_json
    try:
        manifest, source_before, root = check_sources(
            args.source_manifest, args.source_manifest_sha256)
        preserve_sources(args.source_manifest, root, source_before, output)
        archive_identities = check_archives(args.training_archive, args.original_archive)
        prerequisite = check_vjp_audit(args.vjp_audit, args.vjp_audit_sha256, output)
        dependency = check_dependency_receipt(args.dependency_deployment_receipt,
            args.dependency_deployment_sha256, output)
        writer(output/"EXECUTION_INPUTS.json", dict(
            archives=archive_identities, sources=source_before,
            source_manifest=identity(args.source_manifest), independent_vjp=prerequisite,
            dependency_deployment=dependency,
            requested_artifact_cap_bytes=args.max_artifact_bytes,
            no_dependency_installation_in_qualification=True))
        for name in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS"):
            os.environ[name] = "1"
        os.environ["PYTHONDONTWRITEBYTECODE"] = "1"
        from qualification_context import load, environment, model_identities, unchanged_identity
        from qualification_records import Evidence, write_json
        import qualification_numerical
        import qualification_finite_difference
        import qualification_structure
        import qualification_invalid
        writer = write_json
        context = load(args.training_archive, args.original_archive, output)
        evidence = Evidence(output)
        observed_before = environment(context)
        gates_before = runtime_gates(observed_before)
        writer(output/"ENVIRONMENT_BEFORE.json", observed_before)
        writer(output/"MODEL_INPUT_IDENTITIES.json", model_identities(context))
        writer(output/"SETUP_TIMINGS.json", context.setup_seconds)
        if not all(gates_before.values()):
            raise ValueError("The admitted CPU/thread/determinism runtime differs")
        summaries = {}
        with context.torch.autocast(device_type="cpu", enabled=False):
            for label, operation in (
                ("numerical", qualification_numerical.run),
                ("finite_difference", qualification_finite_difference.run),
                ("structure", qualification_structure.run),
                ("invalid", qualification_invalid.run)):
                summaries[label] = operation(context, evidence)
                writer(output/(label.upper()+"_RESULTS.json"), summaries[label])
        after = unchanged_identity(context)
        source_after = check_sources(args.source_manifest, args.source_manifest_sha256)[1]
        archive_after = check_archives(args.training_archive, args.original_archive)
        observed_after = environment(context)
        gates_after = runtime_gates(observed_after)
        writer(output/"ENVIRONMENT_AFTER.json", observed_after)
        invariants = dict(input_models_physics_unchanged=context.before == after,
                          source_unchanged=source_before == source_after,
                          original_archives_unchanged=archive_identities == archive_after)
        writer(output/"IMMUTABILITY.json", dict(before=context.before, after=after,
                                                gates=invariants))
        evidence_summary = evidence.verify()
        expected_cases = 96+6+336+20+35
        complete_evidence = evidence_summary["logical_cases"] == expected_cases
        status.update(completed=True,
            passed=(all(item["passed"] for item in summaries.values())
                    and all(invariants.values()) and all(gates_after.values())
                    and complete_evidence),
            semantic_groups={key: value["passed"] for key, value in summaries.items()},
            numerical_cases=summaries["numerical"]["cases"],
            finite_difference_directions=summaries["finite_difference"]["directions"],
            finite_difference_stencils=summaries["finite_difference"]["completed_stencils"],
            structure_cases=summaries["structure"]["cases"],
            invalid_cases=summaries["invalid"]["cases"],
            evidence=evidence_summary, expected_evidence_cases=expected_cases,
            complete_evidence=complete_evidence, invariants=invariants,
            runtime_before=gates_before, runtime_after=gates_after,
            scope="First-order initial-state boundary on the exact listed cases; no training-speed claim")
    except BaseException as error:
        status["error"] = failure(error)
        if evidence is not None:
            try:
                status["retained_prefix"] = evidence.verify()
            except Exception as retention_error:
                status["retention_error"] = failure(retention_error)
    finally:
        status.update(ended_utc=utc_now(), wall_seconds=time.perf_counter()-started)
        writer(output/"QUALIFICATION_STATUS.json", status)
    archive = archive_output(output)
    delivery = dict(scientific_passed=status["passed"], completed=status["completed"],
                    archive=archive, artifact_cap_bytes=args.max_artifact_bytes,
                    within_cap=archive["bytes"] <= args.max_artifact_bytes,
                    original_archive_preserved=True)
    write_plain_json(output.parent/(output.name+"_ARCHIVE_RECEIPT.json"), delivery)
    print(json.dumps(delivery, sort_keys=True, allow_nan=False))
    return 0 if delivery["scientific_passed"] and delivery["within_cap"] else 1


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--training-archive", required=True)
    parser.add_argument("--original-archive", required=True)
    parser.add_argument("--source-manifest", required=True)
    parser.add_argument("--source-manifest-sha256", required=True)
    parser.add_argument("--vjp-audit", required=True)
    parser.add_argument("--vjp-audit-sha256", required=True)
    parser.add_argument("--output", required=True)
    parser.add_argument("--dependency-deployment-receipt")
    parser.add_argument("--dependency-deployment-sha256")
    parser.add_argument("--max-artifact-bytes", type=int, default=33554432)
    args = parser.parse_args()
    if args.max_artifact_bytes <= 0:
        parser.error("--max-artifact-bytes must be positive")
    return run(args)


if __name__ == "__main__":
    raise SystemExit(main())
