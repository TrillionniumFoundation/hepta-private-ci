"""Concrete one-shot qualification entry; transport remains Runtime-owned."""
import argparse
import json
from pathlib import Path
import sys
from .q_admission import source_identity, origins, resources, no_children
from .q_clock import Clock
from .q_failure import Failure
from .q_store import Store


def main(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument("--bundle", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args(argv)
    bundle = Path(args.bundle).resolve(strict=True)
    output = Path(args.output).resolve()
    if any(not str(x).isascii() or len(str(x)) > 1024 for x in (bundle, output)):
        raise ValueError("BOUNDED_ASCII_SOURCE_AND_OUTPUT_ROOTS")
    if output == bundle or bundle in output.parents:
        raise ValueError("OUTPUT_MUST_BE_OUTSIDE_SOURCE_BUNDLE")
    clock, failure, store = Clock(), Failure(), None
    source = result = None
    state = dict(fixture_factory_attempts=0, fixture_factory_returns=0,
        candidate_attempts=0, candidate_returns=0, expected_refusals=0,
        optimize_entries=0, evaluate_at_entries=0,
        candidate_completed_ids=[], current_candidate=None,
        reference_attempts=0, reference_returns=0, point_reference_returns=0,
        analytic_relation_calls=0, analytic_relation_work={}, reference_checkpoints=0,
        reference_load_started=False, reference_import_completed=False)
    try:
        clock.arm()
        resource_before = resources(apply=True)
        store = Store(output)
        source = source_identity(bundle, clock.check)
        store.write("SOURCE_BEFORE.json", source)
        store.write("RESOURCE_BEFORE.json", resource_before)
        origins(bundle, source, False)
        if any(name == "fixed_law_multimodal_optimizer_v2"
               or name.startswith("fixed_law_multimodal_optimizer_v2.")
               or name == "categorical256_ndu_interval_v1"
               or name.startswith("categorical256_ndu_interval_v1.") for name in sys.modules):
            raise RuntimeError("CANDIDATE_PRELOADED")
        from .q_run import execute
        result = execute(store, clock, state, bundle, source)
        clock.check()
    except BaseException as error:
        failure.remember("science_phase", error)
    failure.attempt("start_cleanup", clock.cleanup)
    source_after = None
    if store is not None:
        def retain_sources_after():
            nonlocal source_after
            source_after = source_identity(bundle, clock.cleanup_check)
            if source is not None and source_after != source:
                raise ValueError("SOURCE_CHANGED")
            return store.write("SOURCE_AFTER.json", source_after)
        failure.attempt("sources_after", retain_sources_after)
        failure.attempt("resources_after", lambda: store.write(
            "RESOURCE_AFTER.json", resources()))
        if source is not None:
            failure.attempt("imports_final", lambda: store.write("IMPORTS_FINAL.json",
                origins(bundle, source, state["reference_load_started"])))
        failure.attempt("complete_tree", no_children)
        failure.attempt("final_phase_gate", clock.final_check)
        if failure.primary is None and result is not None:
            result["source_before_after_exact"] = source_after == source
            result["state"] = dict(state)
            result["clock_before_final_output"] = clock.record()
            failure.attempt("qualification_result", lambda: store.write("QUALIFICATION.json", result))
        failure.attempt("secondary_journal", lambda: store.write("SECONDARY_ERRORS.json",
            dict(failure=failure.record(), state=dict(state), clock=clock.record(),
                 later_failures_use_failure_or_stderr_notes=True)))
        failure.attempt("after_journal", clock.final_check)
    def preserve_failure():
        if store is not None and failure.primary is not None:
            if not (store.root / "FAILURE.json").exists():
                store.write("FAILURE.json", dict(failure=failure.record(),
                    state=dict(state), clock=clock.record(), science_passed=False))
    failure.attempt("failure_record", preserve_failure)
    if store is not None:
        failure.attempt("artifact_manifest", lambda: store.manifest(
            failure.primary is None and result is not None, clock))
    failure.attempt("stdout_summary", lambda: print(json.dumps(dict(
        event="qualification_finished", passed_before_final_exit=failure.primary is None,
        candidate_attempts=state["candidate_attempts"],
        reference_attempts=state["reference_attempts"], clock=clock.record()),
        sort_keys=True, allow_nan=False), flush=True))
    failure.attempt("after_stdout_flush", clock.final_check)
    failure.attempt("disarm", clock.disarm)
    failure.attempt("after_disarm", clock.final_check)
    failure.attempt("late_failure_record", preserve_failure)
    failure.attempt("final_elapsed", clock.final_check)
    failure.raise_first()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
