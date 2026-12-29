"""Five preregistered OS controls: six Python children, zero model/Cell/HIA calls."""
import argparse
import os
from pathlib import Path
import signal
import time
import traceback
from unittest import mock

from . import process_runner as runner
from .io_bound import MAX_CONTROL, publish_json, read_bounded
from .process_control_support import Control
from .records import decoded, digest, require


def p01(control):
    unrelated = control.unrelated()
    def spawn(*args, **kwargs):
        target = control.spawn(*args, **kwargs)
        control.external_reap(unrelated, scope="unrelated_exit_inside_target_dispatch")
        return target
    receipt = control.run(control.program(), spawn=spawn)
    target = control.processes[-1]
    require(receipt["returncode"] == 0 and receipt["reason"] is None
            and receipt["confirmed_quiescent"] and receipt["authority_completion_recorded"],
            "normal_owned_child")
    require(target.pid != unrelated.pid and receipt["wait4_rusage"]["pid"] == target.pid
            and control.wait_requests and all(pid == target.pid for pid, _ in control.wait_requests),
            "wait4_must_use_only_owned_pid")
    require(receipt["wait4_rusage"]["user_seconds"] == control.returns[target.pid]["user_seconds"]
            and receipt["wait4_rusage"]["system_seconds"] == control.returns[target.pid]["system_seconds"],
            "per_pid_usage_not_parent_aggregate")
    return dict(target_pid=target.pid, unrelated_pid=unrelated.pid, actual_model_calls=0)


def p02(control):
    actions, descriptors = [], {}
    original_open, original_fsync = Path.open, os.fsync
    class Output:
        def __init__(self, raw, name):
            self.raw, self.name = raw, name
            descriptors[raw.fileno()] = name
        def write(self, raw):
            return self.raw.write(raw)
        def fileno(self):
            return self.raw.fileno()
        def flush(self):
            actions.append(self.name+".flush")
            if self.name == "stdout":
                raise OSError("registered_stdout_flush_failure")
            self.raw.flush()
        def close(self):
            actions.append(self.name+".close")
            descriptors.pop(self.raw.fileno(), None)
            self.raw.close()
            if self.name == "stdout":
                raise OSError("registered_stdout_close_failure_after_real_close")
    class Pipe:
        def __init__(self, raw):
            self.raw, self.failed = raw, False
        def __getattr__(self, name):
            return getattr(self.raw, name)
        def close(self):
            actions.append("child_pipe.close")
            self.raw.close()
            if not self.failed:
                self.failed = True
                raise OSError("registered_child_pipe_close_failure_after_real_close")
    def opened(path, mode="r", *args, **kwargs):
        raw = original_open(path, mode, *args, **kwargs)
        if mode == "xb" and path.parent.name == "attempt" and path.name in ("child.stdout", "child.stderr"):
            return Output(raw, path.suffix[1:])
        return raw
    def fsync(descriptor):
        if descriptor in descriptors:
            actions.append(descriptors[descriptor]+".fsync")
        return original_fsync(descriptor)
    def spawn(*args, **kwargs):
        process = control.spawn(*args, **kwargs)
        process.stdout = Pipe(process.stdout)
        return process
    receipt = control.run(control.program(), spawn=spawn,
        extra=(mock.patch.object(Path, "open", opened), mock.patch.object(runner.os, "fsync", fsync)))
    require(receipt["reason"] is not None and receipt["confirmed_quiescent"]
            and receipt["wait4_rusage"]["pid"] == receipt["pid"], "cleanup_error_cost_or_quiescence")
    errors = "\n".join(item["error"] for item in receipt["errors"])
    for expected in ("registered_child_pipe_close_failure", "registered_stdout_flush_failure",
                     "registered_stdout_close_failure"):
        require(expected in errors, "all_cleanup_errors_retained")
    require(all(name in actions for name in ("stdout.flush", "stdout.fsync", "stdout.close",
            "stderr.flush", "stderr.fsync", "stderr.close")), "cleanup_must_continue")
    require(not control.unresolved(), "known_exit_can_confirm_use_despite_logging_failure")
    publish_json(control.directory/"CLEANUP_ACTIONS.json", dict(actions=actions))
    return dict(error_count=len(receipt["errors"]), actual_model_calls=0)


def p03(control):
    def spawn(*args, **kwargs):
        process = control.spawn(*args, **kwargs)
        control.external_reap(process, scope="registered_foreign_reaper_fault")
        process.returncode = None
        control.event("fault_applied", dict(kind="exit_status_consumed_outside_runner",
            pid=process.pid, original_wait4_record_retained=True))
        return process
    receipt = control.run(control.program(), spawn=spawn)
    require(receipt["wait4_rusage"] is None and not receipt["confirmed_quiescent"]
            and not receipt["authority_completion_recorded"] and control.unresolved(),
            "lost_wait_status_must_remain_unknown")
    require(any(item["error_type"] == "ChildProcessError" for item in receipt["errors"]),
            "original_wait4_error_retained")
    control.deny_revocation()
    return dict(runner_usage_unknown=True, external_observation_not_a_registry_reset=True)


def p04(control):
    receipt = control.run(control.program(blocked=True), deadline_seconds=1)
    require(receipt["reason"] == "child_deadline" and receipt["killed"]
            and receipt["returncode"] == -signal.SIGKILL
            and receipt["confirmed_quiescent"] and receipt["authority_completion_recorded"]
            and receipt["wait4_rusage"]["pid"] == receipt["pid"] and not control.unresolved(),
            "actual_timeout_requires_owned_exit_and_usage")
    return dict(actual_timeout=True, exact_wait_status=receipt["wait_status"], actual_model_calls=0)


def p05(control):
    signals = []
    def denied(pid, signum):
        signals.append((pid, signum))
        raise PermissionError("registered_signal_failure")
    receipt = control.run(control.program(blocked=True), deadline_seconds=1,
        extra=(mock.patch.object(runner.os, "killpg", denied),))
    require(signals and all(pid == receipt["pid"] for pid, _ in signals)
            and receipt["wait4_rusage"] is None and not receipt["confirmed_quiescent"]
            and not receipt["authority_completion_recorded"] and control.unresolved(),
            "failed_signal_and_unconfirmed_wait_must_not_complete_authority")
    require(any("registered_signal_failure" in item["error"] for item in receipt["errors"]),
            "signal_failure_original_preserved")
    control.deny_revocation()
    # Real cleanup is separate evidence. It cannot rewrite the original unknown
    # receipt or reopen the source registry.
    control.external_reap(control.processes[-1], kill=True, scope="after_failed_control_cleanup")
    require(control.unresolved(), "external_cleanup_must_not_silently_reset_registry")
    return dict(signals=signals, original_usage_remains_unknown=True,
                separate_cleanup_recorded=True, actual_model_calls=0)


CASES = (("P01", p01), ("P02", p02), ("P03", p03), ("P04", p04), ("P05", p05))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", required=True)
    parser.add_argument("--sources", required=True)
    parser.add_argument("--sources-sha256", required=True)
    args = parser.parse_args()
    root = Path(args.out)
    require(root.is_absolute(), "absolute_process_control_directory")
    root.mkdir()
    began = time.monotonic_ns()
    base = Path(__file__).resolve().parent
    repository = base.parents[2]
    manifest_raw = read_bounded(Path(args.sources), MAX_CONTROL)
    require(digest(manifest_raw) == args.sources_sha256, "frozen_complete_source_manifest")
    manifest = decoded(manifest_raw)
    require(manifest["schema"] == "hepta.memory-router.zero-model-process-source.v1"
            and not manifest["dynamic_loads_for_review"]
            and 0 < len(manifest["sources"]) <= 128, "complete_project_source_closure")
    expected = {}
    for item in manifest["sources"]:
        name = item["path"]
        path = Path(name)
        require(type(name) is str and not path.is_absolute() and ".." not in path.parts
                and name not in expected, "source_member_path")
        expected[name] = dict(bytes=item["bytes"], sha256=item["sha256"])
    def snapshot():
        observed = {}
        for name in expected:
            try:
                raw = read_bounded(repository/name, MAX_CONTROL)
                observed[name] = dict(bytes=len(raw), sha256=digest(raw))
            except Exception as error:
                observed[name] = dict(error_type=type(error).__name__, error=str(error))
        return observed
    before = snapshot()
    require(before == expected, "source_before_does_not_match_frozen_manifest")
    protocol = decoded((base/"PROCESS_CONTROL_PROTOCOL.json").read_bytes())
    require(protocol["schema"] == "hepta.memory-router.zero-model-process-controls.v1"
            and [row["id"] for row in protocol["cases"]] == [name for name, _ in CASES]
            and protocol["limits"]["maximum_os_children"] == 6, "frozen_process_control_plan")
    publish_json(root/"START.json", dict(cases=[name for name, _ in CASES], sources=before,
        source_manifest_sha256=args.sources_sha256, source_commit=manifest["source_commit"],
        maximum_os_children=6, memory_calls=0, cell_calls=0, hia_calls=0))
    results, failure = [], None
    for index, (name, function) in enumerate(CASES):
        control = Control(root/name)
        result, error, cost = None, None, None
        try:
            result = function(control)
        except BaseException as caught:
            error = dict(error_type=type(caught).__name__, error=str(caught),
                         traceback="".join(traceback.format_exception(caught)))
        finally:
            try:
                cost = control.finish()
            except BaseException as caught:
                cleanup = dict(error_type=type(caught).__name__, error=str(caught),
                               traceback="".join(traceback.format_exception(caught)))
                error = dict(primary=error, cleanup=cleanup)
        item = dict(case=name, passed=error is None, result=result, error=error, cost=cost)
        publish_json(root/(name+".json"), item)
        results.append(item)
        if error is not None:
            failure = name
            break
    after = snapshot()
    source_same = before == after
    if not source_same:
        failure = failure or "source_changed"
    count = sum(item["cost"]["os_children"] for item in results if item["cost"] is not None)
    if failure is None and count != 6:
        failure = "os_child_count_mismatch"
    value = dict(status="failed" if failure else "passed", failure=failure,
        cases=results, not_attempted=[name for name, _ in CASES[len(results):]],
        os_children_observed_in_complete_cost_records=count,
        incomplete_cost_record_count=sum(item["cost"] is None for item in results),
        source_before=before, source_after=after, source_unchanged=source_same,
        source_manifest_sha256=args.sources_sha256,
        full_harness_wall_ns=time.monotonic_ns()-began,
        memory_calls=0, cell_calls=0, hia_calls=0, old_trajectory_replays=0)
    publish_json(root/"RESULT.json", value)
    print("process_controls_"+value["status"], flush=True)
    return int(failure is not None)


if __name__ == "__main__":
    raise SystemExit(main())
