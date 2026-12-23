"""Frozen complete VJP qualification; no optimizer or quality selection."""
import argparse
import importlib.metadata
import importlib.util
import json
import os
from pathlib import Path
import sys
import time
import traceback

from qualify_forward import environment, package, write_json
from records import ArrayStore, sha
from vjp_cases import kernel_and_bridge_cases
from vjp_finite_difference import finite_difference_cases
from vjp_inputs import load_vjp_context, vjp_fingerprints
from vjp_structure import structural_cases


def observed_environment():
    result = environment()
    torch_metadata = dict(import_performed=False, already_loaded="torch" in sys.modules)
    try:
        torch_metadata["distribution_version"] = importlib.metadata.version("torch")
    except Exception as error:
        torch_metadata.update(distribution_version="unavailable", version_error_type=type(error).__name__)
    try:
        specification = importlib.util.find_spec("torch")
        torch_metadata["module_spec_found"] = specification is not None
        if specification is not None and specification.origin:
            torch_metadata["origin_filename"] = Path(specification.origin).name
    except Exception as error:
        torch_metadata.update(module_spec_found="unavailable", spec_error_type=type(error).__name__)
    result["torch_availability_without_import"] = torch_metadata
    return result


def source_snapshots(source, expected_manifest_sha256):
    raw = (source / "VJP_SOURCE_MANIFEST.json").read_bytes()
    if sha(raw) != expected_manifest_sha256:
        raise ValueError("Externally pinned VJP source manifest differs")
    manifest = json.loads(raw)
    snapshots = {"VJP_SOURCE_MANIFEST.json": raw}
    for name, entry in manifest["files"].items():
        if Path(name).name != name:
            raise ValueError("VJP source manifest must contain direct filenames")
        value = (source / name).read_bytes()
        if len(value) != entry["bytes"] or sha(value) != entry["sha256"]:
            raise ValueError("Frozen VJP source differs: " + name)
        snapshots[name] = value
    required = {"VJP_QUALIFICATION_PROTOCOL.json", "backward.py", "vjp_inputs.py", "vjp_records.py",
        "vjp_cases.py", "vjp_structure.py", "vjp_finite_difference.py", "benchmark_vjp.py", "qualify_vjp.py",
        "QUALIFICATION_PROTOCOL.json", "ARCHIVE_PROTOCOL.json", "vectorized.py", "records.py",
        "inputs.py", "qualify_forward.py", "benchmark_forward.py"}
    if set(manifest["files"]) != required:
        raise ValueError("VJP source closure differs")
    return snapshots


def section(context, stores, output, name, operation):
    started = time.perf_counter()
    try:
        result = operation(context, stores, lambda value: print(json.dumps(value), flush=True))
    except Exception as error:
        result = dict(passed=False, error=dict(type=type(error).__name__, message=str(error)))
        (output / (name + "_traceback.txt")).write_text(traceback.format_exc())
    result["section_wall_seconds"] = time.perf_counter() - started
    write_json(output / (name + ".json"), result)
    return result


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--training-archive", required=True)
    parser.add_argument("--original-archive", required=True)
    parser.add_argument("--output", required=True)
    parser.add_argument("--source-manifest-sha256", required=True)
    parser.add_argument("--benchmark", action="store_true")
    args = parser.parse_args()
    output = Path(args.output)
    output.mkdir(parents=True, exist_ok=False)
    source = Path(__file__).parent
    report = dict(schema="hepta.ndu.hcsn-vectorized.vjp-run.v1", completed=False, passed=False,
        benchmark_requested=args.benchmark, source_manifest_sha256=args.source_manifest_sha256)
    context, stores, archive, snapshots = None, None, None, {}
    started = time.perf_counter()
    try:
        sys.dont_write_bytecode = True
        if any(os.environ.get(name) != "1" for name in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS")):
            raise ValueError("Set all three thread limits to 1 before this Python process")
        snapshots = source_snapshots(source, args.source_manifest_sha256)
        preserved = output / "candidate_source"
        preserved.mkdir()
        for name, raw in snapshots.items():
            (preserved / name).write_bytes(raw)
        report["source_sha256"] = {name: sha(raw) for name, raw in snapshots.items()}
        context = load_vjp_context(args.training_archive, args.original_archive, output)
        write_json(output / "INPUT_IDENTITIES.json", context.vjp_identities)
        write_json(output / "SETUP_TIMINGS.json", context.setup_seconds)
        write_json(output / "environment_before.json", observed_environment())
        stores = ArrayStore(output / "ARRAYS.zip")
        stores.pair("fixed_inputs", dict(x=context.x, id=context.ids, target=context.target, label=context.label), {})
        outcomes = {}
        for name, operation in (("KERNEL_BRIDGE_RESULTS", kernel_and_bridge_cases),
                                ("STRUCTURAL_RESULTS", structural_cases),
                                ("FINITE_DIFFERENCE_RESULTS", finite_difference_cases)):
            outcomes[name] = section(context, stores, output, name, operation)
        qualified = all(value["passed"] for value in outcomes.values())
        benchmark_passed = None
        if args.benchmark and qualified:
            from benchmark_vjp import benchmark
            measured = section(context, stores, output, "BENCHMARK_RESULTS", benchmark)
            benchmark_passed = measured["passed"]
        elif args.benchmark:
            benchmark_passed = False
            write_json(output / "BENCHMARK_RESULTS.json", dict(passed=False,
                skipped="The same invocation's complete semantic qualification failed."))
        unchanged = vjp_fingerprints(context) == context.vjp_before
        report.update(completed=True, qualification_passed=qualified, benchmark_passed=benchmark_passed,
            input_identities_unchanged=unchanged,
            passed=qualified and unchanged and (benchmark_passed if args.benchmark else True))
    except Exception as error:
        report.update(error=dict(type=type(error).__name__, message=str(error)), passed=False)
        (output / "failure_traceback.txt").write_text(traceback.format_exc())
    finally:
        if stores is not None:
            try:
                report["array_retention_verification"] = stores.close()
                report["array_archive_bytes"] = (output / "ARRAYS.zip").stat().st_size
            except Exception as error:
                report["retention_error"] = dict(type=type(error).__name__, message=str(error))
                report["passed"] = False
        if context is not None:
            write_json(output / "environment_after.json", observed_environment())
            report["input_identities_unchanged_at_exit"] = vjp_fingerprints(context) == context.vjp_before
            report["physical_configuration_unchanged_at_exit"] = (
                context.candidate.network.signature() == context.vjp.signature
                and context.candidate.signature == context.vjp.signature)
            report["passed"] &= (report["input_identities_unchanged_at_exit"]
                                  and report["physical_configuration_unchanged_at_exit"])
        same_source = bool(snapshots) and all((source / name).read_bytes() == raw for name, raw in snapshots.items())
        report["source_unchanged"] = same_source
        report["passed"] = bool(report["passed"] and same_source)
        report["wall_before_outer_packaging_seconds"] = time.perf_counter() - started
        write_json(output / "RUN_RECEIPT.json", report)
        try:
            archive = package(output)
        except Exception as error:
            report["outer_archive_error"] = dict(type=type(error).__name__, message=str(error))
            report["passed"] = False
        capacity = bool(archive and archive["fits_32MiB"])
        final = dict(completed=report["completed"], science_passed=report["passed"],
            passed=report["passed"] and capacity, artifact_capacity_admissible=capacity,
            archive=archive, total_wall_seconds=time.perf_counter() - started)
        if "outer_archive_error" in report:
            final["outer_archive_error"] = report["outer_archive_error"]
        if archive and not capacity:
            final["capacity_failure"] = "Full original archive retained; no field/case/precision pruning is permitted."
        write_json(output.parent / (output.name + ".archive_receipt.json"), final)
        print(json.dumps(final, allow_nan=False), flush=True)
    if not final["passed"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
