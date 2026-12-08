"""PRETEST fixed eight-call runner. Never execute before the parent's native gate."""
import argparse
import os
from pathlib import Path
import resource
import sys
import time
import traceback
from experiments.stateful_tool_cas_v2 import store
from experiments.stateful_tool_loop_v2.common import canonical, sha
from experiments.stateful_tool_loop_v2.public_process import copy_public as copy_planner, save_raw, write
from experiments.stateful_tool_loop_v2.stage_planner_identity import SCHEMA as PLANNER
from .controller_child import REQUEST as CONTROL
from .controller_process import copy_public as copy_controller, run_public as control
from .archive import freeze_public_archive
from .native_process import call, complete_state
from .startup_io import PREPARED, implementation, original, prepare, remap_continuation, strict
from .startup_task import act, make_plan, probe, require_sources
from .protocol import _observations


def control_request(prepared, prior, probes, mode, current=None):
    return dict(schema=CONTROL, operation_id=f"{prepared['run_id']}_{mode}_{len(probes)}", mode=mode,
        expected_identity=prepared["frozen"]["controller"], prior_artifact_utf8=prior.decode("ascii"),
        prior_artifact_sha256=sha(prior), probe_entries=[dict(body_utf8=raw.decode("ascii"), body_sha256=sha(raw)) for raw in probes],
        continued_artifact_utf8=None if current is None else current.decode("ascii"),
        continued_artifact_sha256=None if current is None else sha(current), run_id=prepared["run_id"],
        world_id=prepared["world_id"], episode_id=prepared["episode_id"])


def native_command(prepared, pin, operation, task):
    schema = "hepta.research-tool-state-batch-initialize-command.v1" if operation == "initialize_tool_state_batches" else "hepta.research-tool-state-continue-command.v1"
    root = Path(prepared["root"])
    return dict(operation=operation, schema=schema, data_directory=str(root / "owner/native-data"),
        custody_directory=str(root / "owner/native-custody"), expected_pin=pin,
        clock_policy=prepared["clock_policy"], task=task)


def execute(root, expected_prepared_sha):
    prepared_raw = original(dict(path=str(root / "PREPARED.json"), sha256=expected_prepared_sha), 8*1024*1024)
    prepared = strict(prepared_raw)
    if prepared["schema"] != PREPARED or prepared["status"] != "PREPARED_NOT_EXECUTED" or prepared["root"] != str(root):
        raise ValueError("one exact original prepared root required")
    # A second call stops here, before any namespace, child or tool is touched.
    write(root / "RUN-INTENT.json", dict(prepared_sha256=expected_prepared_sha, owner_pid=os.getpid(),
        startup_implementation=implementation(), maximum_tool_calls=8, automatic_retry=False))
    wall, child_before = time.perf_counter(), resource.getrusage(resource.RUSAGE_CHILDREN)
    failure, gates, decisions, native_returns = None, {}, [], []
    try:
        require_sources(prepared)
        for key in ("build_receipt", "source_manifest"):
            original(prepared["native"][key], 8*1024*1024)
        controller_identity = copy_controller(root / "controller-code")
        planner_identity = copy_planner(root / "planner-code", PLANNER)
        if controller_identity != prepared["frozen"]["controller"] or planner_identity != prepared["frozen"]["planner"]:
            raise ValueError("actual public copies differ from the pre-outcome frozen source identities")
        create = dict(operation="create", schema="hepta.research-learning-command.v1",
            data_directory=str(root / "owner/native-data"), custody_directory=str(root / "owner/native-custody"),
            namespace="research:fixed-mapping-"+prepared["run_id"],
            purpose_sha256=sha(prepared_raw), objective_sha256=sha(b"hepta.conditional-state-function-constraint.v1"),
            authority_lifetime_ms=300_000, clock_policy=prepared["clock_policy"])
        created, _ = call(root / "native/create", prepared["native"]["binary"], create)
        native_returns.append(created)
        if created["schema"] != "hepta.research-learning-command-receipt.v1" or created["operation"] != "created":
            raise ValueError("original fresh namespace creation did not complete")
        pin = created["external_pin"]
        batch = prepared["initial_batch_task"]
        initialized, _ = call(root / "native/initialize", prepared["native"]["binary"],
                             native_command(prepared, pin, "initialize_tool_state_batches", batch))
        native_returns.append(initialized)
        prior_raw, prior, manifest = complete_state(initialized, pin, 2)
        result = initialized["original"]["original_result"]
        if result["actual_source_body_count"] != 14 or result["actual_replay_grant_count"] != 1 or result["actual_window_count"] != 2:
            raise ValueError("actual initial parent must be one batch-born fourteen-body/two-window state")
        save_raw(root / "handoff/COMPLETE-PARENT.json", prior_raw)
        plan = make_plan(root, prepared, prior, manifest)
        plan["parent_payload_sha256"] = sha(prior_raw)
        plan["original_initialization_return_sha256"] = sha((root / "native/initialize/RETURN.json").read_bytes())
        plan_sha = write(root / "owner/PROBE-PLAN.json", plan)
        write(root / "owner/INITIAL-SNAPSHOT.json", store.owner_snapshot(root / "world.sqlite"))
        probes = []
        for index in range(1, 4):
            value, _ = control(root / "controller" / f"probe-{index}", root / "controller-code",
                               control_request(prepared, prior_raw, probes, "next_probe"))
            probes.append(probe(root, prepared, plan, plan_sha, index, value["answer"]))
        # Admission of the last returned probe also precedes training. This
        # data-only gate receives no private mapping or future observation.
        _observations(probes, prepared["run_id"], plan["context"], prepared["world_id"], prepared["episode_id"],
                      [text.encode("ascii") for text in prior["checkpoint"]["sources"]])
        added = [dict(path=str(root / "public" / f"source-{i:02}.json"), sha256=sha(raw)) for i, raw in enumerate(probes, 1)]
        continuation = remap_continuation(batch, prior, added, prepared["run_id"], manifest)
        require_sources(prepared)
        continued, _ = call(root / "native/continue", prepared["native"]["binary"],
                           native_command(prepared, pin, "continue_tool_state", continuation))
        native_returns.append(continued)
        current_raw, current, current_manifest = complete_state(continued, pin, 3)
        result = continued["original"]["original_result"]
        if result["complete_public_body_count"] != 17 or result["complete_window_count"] != 2 or result["actual_replay_grant_count"] != 2:
            raise ValueError("actual continued state must retain one old and one new complete batch")
        save_raw(root / "handoff/COMPLETE-CONTINUED.json", current_raw)
        value, _ = control(root / "controller/continued-ready", root / "controller-code",
                           control_request(prepared, prior_raw, probes, "continued_ready", current_raw))
        readiness = value["answer"]
        write(root / "handoff/READINESS.json", readiness)
        plan = dict(plan, phase="new continued checkpoint consumed by external real tool owner",
            original_probe_plan_sha256=plan_sha, current_payload_sha256=sha(current_raw), current_manifest_sha256=current_manifest,
            complete_probe_body_sha256=[sha(raw) for raw in probes],
            original_continuation_return_sha256=sha((root / "native/continue/RETURN.json").read_bytes()),
            current_native_act_authorization=False)
        action_plan_sha = write(root / "owner/ACTION-PLAN.json", plan)
        decisions = act(root, prepared, plan, action_plan_sha, current_raw, readiness, planner_identity)
        final = store.owner_snapshot(root / "world.sqlite")
        write(root / "owner/FINAL-SNAPSHOT.json", final)
        audits = [strict((root / "owner" / f"ADMISSION-{i:02}.json").read_bytes()) for i in range(1, 9)]
        gates = dict(actual_eight_distinct_exposures=final["requests"] == final["exposures"] == 8
                and len({a["source_id"] for a in audits}) == 8 and [a["exposure"] for a in audits] == list(range(1, 9)),
            original_complete_journal_joins=all(a["journal_join"] == "exact_complete_record" for a in audits),
            actual_goal_and_clean_stage=final["world"] == [dict(object_key="a", value=289, version=1,
                stage_revision=2, staged_value=None, staged_base=None)],
            observed_fresh_final_stop=decisions[-1]["decision"]["status"] == "OBSERVED_GOAL_STOP",
            complete_continued_mapping=readiness["mapping_hypotheses"] == 1,
            same_original_namespace=initialized["original"]["namespace_pin"] == continued["original"]["namespace_pin"] == pin,
            old_body_and_window_retention=len(current["checkpoint"]["sources"]) == 17 and len(current["checkpoint"]["stage_windows"]) == 2,
            source_runtime_unchanged=implementation() == prepared["frozen"], no_retries=len(list(root.glob("worker/ATTEMPT-*.json"))) == 8)
    except Exception as error:
        failure = dict(error_type=type(error).__name__, error=str(error), traceback=traceback.format_exc())
    child_after = resource.getrusage(resource.RUSAGE_CHILDREN)
    child_cpu = child_after.ru_utime+child_after.ru_stime-child_before.ru_utime-child_before.ru_stime
    report = dict(schema="hepta.fixed-mapping-eight-call-result.v1",
        status="BOUNDARY_PASS" if failure is None and gates and all(gates.values()) else "FAILED_OR_UNKNOWN",
        failure=failure, gates=gates, prepared_sha256=expected_prepared_sha,
        actual_tool_attempt_records=len(list(root.glob("worker/ATTEMPT-*.json"))),
        actual_tool_return_records=len(list(root.glob("worker/TOOL-RETURN-*.json"))),
        actual_public_body_records=len(list(root.glob("public/source-*.json"))),
        actual_controller_launch_records=len(list(root.glob("controller/*/LAUNCH.json"))),
        actual_planner_launch_records=len(list(root.glob("planner/*/LAUNCH.json"))),
        actual_native_launch_records=len(list(root.glob("native/*/LAUNCH.json"))),
        zero_exit_native_command_returns=len(native_returns),
        retained_task_decision_records=len(list(root.glob("worker/DECISION-*.json"))),
        root_process_cpu_seconds_through_accounting=time.process_time(), complete_reaped_child_cpu_seconds=child_cpu,
        run_wall_seconds_through_accounting=time.perf_counter()-wall,
        cost_scope="root CPU includes imports; run wall excludes preparation/imports; reaped subtree CPU counts each actual process once; final RESULT and archive excluded",
        unknown_partial_compute=failure is not None, new_neural_forwards=0, independent_goal_error_labels=0,
        independent_science_n=0, native_act_authority=False, ordinary_adaptive_has_same_algorithm=True,
        system_gain_claim=False, adoption="NO_ADOPTION", retry_authorized=False)
    write(root / "RESULT.json", report)
    return report


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("mode", choices=("prepare", "execute"))
    parser.add_argument("--path", type=Path, required=True)
    parser.add_argument("--sha256", required=True)
    args = parser.parse_args()
    if not (sys.flags.isolated and sys.flags.no_site and sys.dont_write_bytecode):
        raise ValueError("explicit Python -I -S -B launch required")
    if args.mode == "prepare":
        result = prepare(dict(path=str(args.path), sha256=args.sha256))
    else:
        result = execute(args.path, args.sha256)
        try:
            result["original_archive_return"] = freeze_public_archive(args.path)
        except Exception as error:
            failure = dict(error_type=type(error).__name__, error=str(error), traceback=traceback.format_exc())
            write(args.path / "ARCHIVE-FAILURE.json", failure)
            result["original_archive_error"] = failure
        result["wrapper_cpu_seconds_through_return"] = time.process_time()
    sys.stdout.write(canonical(result)+"\n")
    return 0 if result["status"] in ("PREPARED_NOT_EXECUTED", "BOUNDARY_PASS") and "original_archive_error" not in result else 1


if __name__ == "__main__":
    raise SystemExit(main())
