"""First explicit new-mechanism qualification after complete source publication."""
import argparse
import hashlib
import json
from pathlib import Path
import time
import traceback

HERE = Path(__file__).resolve().parent


def preimport(expected):
    manifest = HERE / "SOURCE_MANIFEST.json"
    if hashlib.sha256(manifest.read_bytes()).hexdigest() != expected:
        raise ValueError("The complete published exact-reuse source manifest differs")
    rows = json.loads(manifest.read_bytes())["files"]
    for name, binding in rows.items():
        member = HERE / name
        if (Path(name).is_absolute() or ".." in Path(name).parts or member.is_symlink()
                or not member.resolve().is_relative_to(HERE)):
            raise ValueError("Unsafe published source member")
        raw = member.read_bytes()
        if {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()} != binding:
            raise ValueError("Source differs before scientific import: " + name)


def main(args):
    preimport(args.source_manifest_sha256)
    from reuse_execution import admit_execution, checked
    execution = admit_execution(args.source_manifest_sha256, args.source_commit)
    if args.runtime_profile != execution.environment[0]:
        raise ValueError("Only the declared local fallback profile is admitted")
    args.output.mkdir(parents=True, exist_ok=False)
    started = time.perf_counter()
    result = {"schema": "hepta.exact-reuse.qualification.v1", "status": "running",
              "source_manifest_sha256": args.source_manifest_sha256,
              "source_commit": args.source_commit, "execution": execution.key,
              "training": 0, "private_inputs": 0, "old_fourteen_case_suite_runs": 0}
    journal = None
    ref = None
    try:
        from reuse_dependencies import reference
        ref = reference()
        ref.recording.write(args.output / "PREIMPORT_ADMISSION.json", result)
        journal = ref.recording.Trace(args.output / "qualification.jsonl")
        from reuse_source_comparison import compare
        ref.recording.write(args.output / "STATIC_COMPARISON.json", compare())
        from reuse_cases import cases
        from reuse_qualification_compare import run as compare_models
        from reuse_qualification_index import run as check_index
        from reuse_qualification_keys import run as check_keys
        from reuse_qualification_ownership import run as check_ownership
        from reuse_qualification_failures import run as check_failures
        journal.emit("before_new_fixture_factory")
        definitions = cases()
        folders = {name: args.output / name for name in ("models", "queries", "keys", "ownership", "failures")}
        for path in folders.values():
            path.mkdir()
        journal.emit("before_differential_compilation", fixed_models=len(definitions))
        owners, comparisons = compare_models(folders["models"], definitions, execution)
        journal.emit("before_complete_query_grids")
        queries = check_index(folders["queries"], owners)
        journal.emit("before_exact_key_probes")
        keys = check_keys(folders["keys"], owners)
        journal.emit("before_actual_owner_promises")
        ownership = check_ownership(folders["ownership"], owners)
        journal.emit("before_fixed_failure_prefixes")
        failures = check_failures(folders["failures"], definitions, execution)
        totals = {"models": len(comparisons), "root_records": sum(r["root_records"] for r in comparisons),
                  "all_records": sum(r["all_records"] for r in comparisons),
                  "classic_kernels": sum(r["classic_ledger"]["implicit_completed"] for r in comparisons),
                  "reused_kernels": sum(r["reuse_ledger"]["actual_kernel_completed"] for r in comparisons),
                  "cache_hits": sum(r["reuse_ledger"]["cache_hits"] for r in comparisons)}
        ref.recording.write(args.output / "BEFORE_FINAL_ASSERTIONS.json", totals)
        if tuple(totals.values()) != (5, 41, 76, 49, 8, 41) or len(failures) != 5:
            raise AssertionError("The fixed new-mechanism coverage changed")
        checked(execution)
        result.update(status="passed", totals=totals, cases=comparisons, queries=queries,
                      keys=keys, ownership=ownership, failures=failures,
                      all_numeric_words_and_exact_risks_equal=True,
                      timing_scope="Diagnostic wall time only; no speedup or scalability benchmark")
    except Exception as error:
        result.update(status="failed", error=repr(error), traceback=traceback.format_exc())
        if journal is not None:
            journal.emit("qualification_failed", error=repr(error))
    finally:
        result["wall_seconds"] = time.perf_counter() - started
        (args.output / "RESULT.json").write_text(json.dumps(result if ref is None else ref.recording.plain(result), sort_keys=True, indent=2, allow_nan=False) + "\n")
        files = {str(p.relative_to(args.output)): {"bytes": p.stat().st_size,
                 "sha256": hashlib.sha256(p.read_bytes()).hexdigest()}
                 for p in sorted(args.output.rglob("*")) if p.is_file()}
        (args.output / "FILE_MANIFEST.json").write_text(json.dumps({"files": files}, sort_keys=True, indent=2) + "\n")
    print(json.dumps({"status": result["status"], "wall_seconds": result["wall_seconds"]}, sort_keys=True))
    if result["status"] != "passed":
        raise SystemExit(1)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--source-manifest-sha256", required=True)
    parser.add_argument("--source-commit", required=True)
    parser.add_argument("--runtime-profile", choices=("local_cpu_reference_v1",), required=True)
    parser.add_argument("--output", type=Path, required=True)
    main(parser.parse_args())
