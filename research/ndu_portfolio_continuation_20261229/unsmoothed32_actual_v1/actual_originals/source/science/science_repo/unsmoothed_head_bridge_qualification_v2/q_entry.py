"""One complete qualification; the actual outer execution remains Runtime-owned."""
import argparse
import json
from pathlib import Path
import sys
from .q_admission import source_identity, origins, resources, no_children
from .q_clock import Clock
from .q_failure import Failure
from .q_store import Store
from .q_contract import normal_names


def main(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument("--bundle", required=True)
    parser.add_argument("--freeze-sha256", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args(argv)
    bundle = Path(args.bundle).resolve(strict=True)
    output = Path(args.output).resolve()
    if any(not str(x).isascii() or len(str(x)) > 1024 for x in (bundle, output)):
        raise ValueError("BOUNDED_ASCII_ROOTS")
    if (output == bundle or bundle in output.parents or output in bundle.parents
            or len(args.freeze_sha256) != 64
            or any(c not in "0123456789abcdef" for c in args.freeze_sha256)):
        raise ValueError("SEPARATE_OUTPUT_AND_EXACT_FREEZE_REQUIRED")
    clock, failure, store = Clock(), Failure(), None
    source = result = None
    state = dict(fixture_factory_attempts=0, fixture_factory_returns=0,
        candidate_attempts=0, candidate_returns=0, expected_refusals=0,
        row_entries=0, point_entries=0, batch_entries=0, candidate_completed_ids=[],
        current_candidate=None, current_unretained_work=None,
        reference_attempts=0, reference_returns=0, row_reference_returns=0,
        point_reference_returns=0, row_reference_checkpoints=0, point_reference_checkpoints=0,
        reference_load_started=False, reference_import_completed=False,
        current_reference=None, current_reference_work=None)
    try:
        clock.arm()
        resource_before = resources(apply=True)
        store = Store(output)
        source = source_identity(bundle, clock.check, args.freeze_sha256)
        store.write("SOURCE_BEFORE.json", source)
        store.write("RESOURCE_BEFORE.json", resource_before)
        origins(bundle, source, False)
        roots = ("fixed_law_head_multimodal_optimizer_v1", "categorical256_ndu_interval_v1",
                 "unsmoothed_head_probability_bridge_v1")
        if any(any(n == r or n.startswith(r + ".") for r in roots) for n in sys.modules):
            raise RuntimeError("CANDIDATE_PRELOADED")
        from .q_run import execute
        result = execute(store, clock, state, bundle, source)
        clock.check()
    except BaseException as error:
        failure.remember("science_phase", error)
    failure.attempt("start_cleanup", clock.cleanup)
    source_after = None
    if store is not None:
        def sources_after():
            nonlocal source_after
            source_after = source_identity(bundle, clock.cleanup_check, args.freeze_sha256)
            if source is not None and source_after != source:
                raise ValueError("SOURCE_CHANGED")
            return store.write("SOURCE_AFTER.json", source_after)
        failure.attempt("sources_after", sources_after)
        failure.attempt("resources_after", lambda: store.write("RESOURCE_AFTER.json", resources()))
        if source is not None:
            failure.attempt("imports_final", lambda: store.write("IMPORTS_FINAL.json",
                origins(bundle, source, state["reference_load_started"])))
        failure.attempt("complete_tree", no_children)
        failure.attempt("phase_gate", clock.final_check)
        if failure.primary is None and result is not None:
            result.update(source_before_after_exact=source_after == source,
                          state=dict(state), clock_before_final_output=clock.record())
            failure.attempt("qualification_result", lambda: store.write("QUALIFICATION.json", result))
        failure.attempt("secondary_journal", lambda: store.write("SECONDARY_ERRORS.json",
            dict(failure=failure.record(), state=dict(state), clock=clock.record(),
                 later_failures_use_failure_or_stderr_notes=True)))
        failure.attempt("after_journal", clock.final_check)
    def preserve_failure():
        if store is not None and failure.primary is not None:
            if not (store.root / "FAILURE.json").exists():
                store.write("FAILURE.json", dict(failure=failure.record(), state=dict(state),
                    clock=clock.record(), science_passed=False))
    failure.attempt("failure_record", preserve_failure)
    if store is not None:
        if failure.primary is None and result is not None:
            def exact_normal():
                actual, _ = store.scan()
                if {row["path"] for row in actual} != normal_names() - {"ARTIFACT_MANIFEST.json"}:
                    raise ValueError("NORMAL_OUTPUT_CLOSURE")
            failure.attempt("normal_output_closure", exact_normal)
        failure.attempt("artifact_manifest", lambda: store.manifest(
            failure.primary is None and result is not None, clock))
    failure.attempt("stdout_summary", lambda: print(json.dumps(dict(
        event="head_bridge32_finished", passed_before_final_exit=failure.primary is None,
        candidate_attempts=state["candidate_attempts"], reference_attempts=state["reference_attempts"],
        clock=clock.record()), sort_keys=True, allow_nan=False), flush=True))
    failure.attempt("after_stdout_flush", clock.final_check)
    failure.attempt("disarm", clock.disarm)
    failure.attempt("after_disarm", clock.final_check)
    failure.attempt("late_failure_record", preserve_failure)
    failure.attempt("final_elapsed", clock.final_check)
    failure.raise_first()
    return 0
