"""Pre-registered deterministic owner mechanics; no random task panel or weight updates."""
from contextlib import contextmanager
from pathlib import Path
import argparse
import copy
import datetime
import json
import os
import platform
import select
import signal
import subprocess
import sys
import threading
import time

import numpy as np

from ..clock_organ_20261230.model import ClockOrgan
from ..leased_stem_20261230.model import Stem
from .codec import METHODS, canonical, identity, parse, restore, sha, snapshot
from .owner import ClockOwner
from .worker import SESSION, SYMBOLS, inputs, instrument


def utc():
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def write_json(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False)+"\n")


def source_hashes():
    root = Path(__file__).parent
    return {p.name: sha(p.read_bytes()) for p in sorted(root.iterdir())
            if p.is_file() and p.suffix in (".py", ".md")}


class Recorder:
    def __init__(self, directory, commit):
        self.directory, self.commit = directory, commit
        self.processes, self.checks, self.exceptions = [], {}, {}
        self.active = {}

    def check(self, name, condition):
        self.checks[name] = bool(condition)
        write_json(self.directory/"PARTIAL_CHECKS.json", self.checks)
        if not condition:
            raise AssertionError(name)

    def reject(self, name, call, contains=None):
        try:
            call()
        except ValueError as error:
            self.exceptions[name] = str(error)
            self.check(name, contains is None or contains in str(error))
        else:
            self.check(name, False)

    def command(self, db, mode, **options):
        cmd = [sys.executable, "-m", __package__+".worker", "--db", str(db),
               "--protocol-commit", self.commit, "--mode", mode]
        for key, value in options.items():
            cmd.append("--"+key.replace("_", "-"))
            if value is not True:
                cmd.append(str(value))
        return cmd

    def collect(self, label, command, process, started, stdout, stderr, expected, enforce=True):
        out, err = self.directory/(label+".stdout.jsonl"), self.directory/(label+".stderr.log")
        with out.open("xb") as stream:
            stream.write(stdout)
        with err.open("xb") as stream:
            stream.write(stderr)
        records, incomplete = [], []
        for index, line in enumerate(stdout.splitlines(), 1):
            try:
                records.append(parse(line))
            except ValueError as error:
                incomplete.append(dict(line=index, bytes=len(line), error=str(error)))
        work = [r for r in records if r.get("event") == "actual_core_step_returned"]
        result = next((r for r in reversed(records) if r.get("event") == "worker_result"), None)
        report = dict(label=label, command=command, pid=process.pid, started_utc=started,
            ended_utc=utc(), exit_code=process.returncode, expected_exit_code=expected,
            stdout_file=out.name, stdout_sha256=sha(out.read_bytes()),
            stderr_file=err.name, stderr_sha256=sha(err.read_bytes()),
            actual_forward_calls=len(work), result=result, incomplete_stdout_lines=incomplete,
            cleanup_after_failure=not enforce)
        self.processes.append(report)
        self.active.pop(process.pid, None)
        write_json(self.directory/"PROCESS_RUNS.json", self.processes)
        if enforce:
            self.check(label+"_exit", process.returncode == expected)
            self.check(label+"_stdout_complete", not incomplete)
            self.check(label+"_complete_work_telemetry", [r["ordinal"] for r in work] == list(range(1, len(work)+1)))
            if expected == 0:
                self.check(label+"_result_present", result is not None)
            if result is not None:
                self.check(label+"_counter_matches", result["actual_forward_calls"] == len(work))
        return report, records

    def child(self, label, db, mode, expected=0, **options):
        command = self.command(db, mode, **options)
        started = utc()
        process = subprocess.Popen(command, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        self.active[process.pid] = dict(label=label, command=command, process=process, started=started, prefix=b"")
        stdout, stderr = process.communicate(timeout=40)
        return self.collect(label, command, process, started, stdout, stderr, expected)

    def race(self, label, db, sequence, index, variants):
        pending = []
        for i, variant in enumerate(variants):
            cmd = self.command(db, "race", sequence=sequence, index=index, variant=variant)
            started = utc()
            process = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                       stderr=subprocess.PIPE)
            info = dict(label=label+str(i), command=cmd, process=process, started=started, prefix=b"")
            self.active[process.pid] = info
            deadline = time.monotonic()+20
            while b"\n" not in info["prefix"]:
                remaining = deadline-time.monotonic()
                if remaining <= 0 or not select.select([process.stdout], [], [], remaining)[0]:
                    raise TimeoutError("bounded race-ready wait expired")
                block = os.read(process.stdout.fileno(), 4096)
                if not block:
                    raise RuntimeError("worker exited before complete ready line")
                info["prefix"] += block
            line = info["prefix"].split(b"\n", 1)[0]
            self.check(label+str(i)+"_ready", parse(line)["event"] == "ready_for_concurrent_request")
            pending.append((process, cmd, started, info["prefix"]))
        for process, cmd, started, line in pending:
            process.stdin.write(b"go\n")
            process.stdin.flush()
        reports = []
        for i, (process, cmd, started, line) in enumerate(pending):
            stdout, stderr = process.communicate(timeout=40)
            report, records = self.collect(label+str(i), cmd, process, started, line+stdout, stderr, 0)
            reports.append(report)
        return reports

    def cleanup(self):
        for info in list(self.active.values()):
            process = info["process"]
            if process.poll() is None:
                process.kill()
            stdout, stderr = process.communicate(timeout=5)
            self.collect(info["label"]+"_cleanup", info["command"], process, info["started"],
                         info["prefix"]+stdout, stderr, process.returncode, enforce=False)


def create_database(path, commit):
    with ClockOwner(path, create=True, protocol_commit=commit) as owner:
        owner.create_session(SESSION)
        return owner.identity


def direct_reference(values, bound, query=True):
    organ, losses = ClockOrgan(), {method: 0. for method in METHODS}
    payloads, checkpoints = [], []
    for value in values:
        payloads.append(organ.predict())
        checkpoints.append(snapshot(organ, bound, losses))
        record = organ.observe(value)
        losses = {method: losses[method]+record["losses"][method] for method in METHODS}
        payloads.append(record)
        checkpoints.append(snapshot(organ, bound, losses))
    if query:
        payloads.append(organ.terminal_query())
        checkpoints.append(snapshot(organ, bound, losses))
    return payloads, checkpoints


def same(left, right):
    return canonical(left) == canonical(right)


def mechanical_cases(recorder, directory, commit, driver_counter):
    continuous, segmented = directory/"continuous.sqlite", directory/"segmented.sqlite"
    crash, races = directory/"crash.sqlite", directory/"races.sqlite"
    bound = create_database(continuous, commit)
    values = [inputs(i) for i in range(len(SYMBOLS))]
    payloads, checkpoints = direct_reference(values, bound)
    write_json(directory/"DIRECT_REFERENCE.json", dict(identity=bound, payloads=payloads, checkpoints=checkpoints))
    full, _ = recorder.child("continuous", continuous, "chunk", query=True)
    receipts = full["result"]["receipts"]
    recorder.check("continuous_all_payloads_equal_direct", same([r["result"] for r in receipts], payloads))
    recorder.check("continuous_complete_checkpoint_equal_direct", same(full["result"]["snapshot"]["checkpoint"], checkpoints[-1]))
    recorder.check("continuous_26_actual_forwards", full["actual_forward_calls"] == 26)
    create_database(segmented, commit)
    chunks = []
    for label, start, stop, query in (("segment_a", 0, 4, False), ("segment_b", 4, 9, False),
                                      ("segment_c", 9, 12, True)):
        options = dict(start=start, stop=stop)
        if query:
            options["query"] = True
        report, _ = recorder.child(label, segmented, "chunk", **options)
        chunks.extend(report["result"]["receipts"])
    recorder.check("three_process_complete_receipts_equal_continuous", same(chunks, receipts))
    recorder.check("three_process_final_checkpoint_equal", same(report["result"]["snapshot"], full["result"]["snapshot"]))
    create_database(crash, commit)
    recorder.child("crash_prefix", crash, "chunk", start=0, stop=3)
    forecast_crash, forecast_log = recorder.child("forecast_committed_kill", crash,
        "forecast_crash_after", sequence=6, expected=-signal.SIGKILL)
    locked = next(x["receipt"] for x in forecast_log if x["event"] == "forecast_committed_before_crash")
    recorder.check("crashed_forecast_saved_receipt_equal", same(locked, receipts[6]))
    with ClockOwner(crash, protocol_commit=commit) as owner:
        pending = owner.snapshot(SESSION)
        recorder.check("pending_restored_without_prefix_forward", same(pending["checkpoint"], checkpoints[6]))
        recorder.check("pending_forecast_idempotent", same(owner.forecast(SESSION, 6), locked))
    precommit, _ = recorder.child("observe_before_commit_kill", crash,
        "observe_crash_before", sequence=7, index=3, expected=-signal.SIGKILL)
    recorder.check("rollback_attempt_two_actual_forwards_retained", precommit["actual_forward_calls"] == 2)
    with ClockOwner(crash, protocol_commit=commit) as owner:
        recorder.check("sigkill_rolled_back_event_and_full_state", same(owner.snapshot(SESSION), pending))
    retry, _ = recorder.child("observe_retry", crash, "observe", sequence=7, index=3)
    recorder.check("retry_receipt_matches_continuous", same(retry["result"]["receipts"][0], receipts[7]))
    recorder.child("next_forecast", crash, "forecast", sequence=8)
    aftercommit, _ = recorder.child("observe_after_commit_kill", crash,
        "observe_crash_after", sequence=9, index=4, expected=-signal.SIGKILL)
    recorder.check("postcommit_attempt_two_actual_forwards", aftercommit["actual_forward_calls"] == 2)
    replay, _ = recorder.child("lost_receipt_retry", crash, "observe", sequence=9, index=4)
    recorder.check("lost_receipt_replay_zero_forwards", replay["actual_forward_calls"] == 0)
    recorder.check("lost_receipt_replay_matches_continuous", same(replay["result"]["receipts"][0], receipts[9]))
    finish, _ = recorder.child("crash_recovered_tail", crash, "chunk", start=5, stop=12, query=True)
    recorder.check("crash_recovery_full_checkpoint_equal_continuous", same(finish["result"]["snapshot"], full["result"]["snapshot"]))
    query, _ = recorder.child("closed_query_retry", crash, "terminal", sequence=24)
    recorder.check("terminal_retrieval_zero_forwards", query["actual_forward_calls"] == 0)
    recorder.check("terminal_saved_receipt_equal", same(query["result"]["receipts"][0], receipts[24]))
    create_database(races, commit)
    recorder.child("race_forecast_0", races, "forecast", sequence=0)
    duplicate = recorder.race("same_input_race_", races, 1, 0, (0, 0))
    recorder.check("concurrent_same_request_runs_once", sum(r["actual_forward_calls"] for r in duplicate) == 2)
    recorder.check("concurrent_saved_receipts_equal", same(duplicate[0]["result"]["receipts"], duplicate[1]["result"]["receipts"]))
    recorder.child("race_forecast_2", races, "forecast", sequence=2)
    conflict = recorder.race("different_input_race_", races, 3, 1, (0, 1))
    winners = [r for r in conflict if r["result"]["accepted"]]
    recorder.check("concurrent_different_input_one_rejected", len(winners) == 1)
    recorder.check("concurrent_different_input_only_one_update", sum(r["actual_forward_calls"] for r in conflict) == 2)
    winner = winners[0]["result"]["variant"]
    race_payloads, race_states = direct_reference([inputs(0), inputs(1, winner)], bound, query=False)
    with ClockOwner(races, protocol_commit=commit) as owner:
        recorder.check("race_winner_complete_state_matches_its_inputs", same(owner.snapshot(SESSION)["checkpoint"], race_states[-1]))

    alias = directory/"alias.sqlite"
    create_database(alias, commit)
    with ClockOwner(alias, protocol_commit=commit) as owner:
        owner.forecast(SESSION, 0)
    hashed, release, outcome = threading.Event(), threading.Event(), []
    class PausedOwner(ClockOwner):
        @contextmanager
        def transaction(self):
            hashed.set()  # _event has already copied and hashed its input.
            if not release.wait(20):
                raise TimeoutError("alias-control release missing")
            with super().transaction():
                yield
    caller_input = inputs(0)
    def mutate_window():
        try:
            with PausedOwner(alias, protocol_commit=commit) as owner:
                outcome.append(owner.observe(SESSION, 1, caller_input))
        except BaseException as exc:
            outcome.append(exc)
    thread = threading.Thread(target=mutate_window)
    thread.start()
    recorder.check("input_hash_window_reached", hashed.wait(20))
    caller_input[0] = -caller_input[0]
    release.set()
    thread.join(20)
    recorder.check("alias_thread_finished", not thread.is_alive() and len(outcome) == 1 and isinstance(outcome[0], dict))
    recorder.check("caller_mutation_does_not_change_hashed_event", same(outcome[0], receipts[1]))
    with ClockOwner(alias, protocol_commit=commit) as owner:
        recorder.check("caller_mutation_does_not_change_complete_state", same(owner.snapshot(SESSION)["checkpoint"], checkpoints[1]))
    no_work_before = driver_counter[0]
    with ClockOwner(continuous, protocol_commit=commit) as owner:
        recorder.check("old_forecast_retrieval", same(owner.forecast(SESSION, 0), receipts[0]))
        recorder.check("old_observe_retrieval", same(owner.observe(SESSION, 1, inputs(0)), receipts[1]))
        recorder.reject("changed_replay_input_rejected", lambda: owner.observe(SESSION, 1, inputs(0, 1)))
        recorder.reject("changed_replay_kind_rejected", lambda: owner.terminal(SESSION, 1))
        recorder.reject("closed_new_observation_rejected", lambda: owner.observe(SESSION, 25, inputs(0)))
        recorder.check("rejected_events_preserve_full_state", same(owner.snapshot(SESSION), full["result"]["snapshot"]))
    with ClockOwner(alias, protocol_commit=commit) as owner:
        ready = owner.snapshot(SESSION)
        recorder.reject("future_sequence_rejected", lambda: owner.forecast(SESSION, 100),
                        contains="next committed sequence")
        recorder.check("future_sequence_preserves_ready_state", same(ready, owner.snapshot(SESSION)))
        owner.forecast(SESSION, 2)
        pending = owner.snapshot(SESSION)
        bad = inputs(1).astype(complex); bad[2] += .04j
        recorder.reject("complex_input_precast_rejection", lambda: owner.observe(SESSION, 3, bad),
                        contains="real observation required before conversion")
        recorder.check("complex_rejection_preserves_pending_state", same(pending, owner.snapshot(SESSION)))
    invalid_checkpoints(recorder, checkpoints[6], bound)
    corrupt = directory/"corrupt.sqlite"
    create_database(corrupt, commit)
    with ClockOwner(corrupt, protocol_commit=commit) as owner:
        owner.db.execute("UPDATE sessions SET state_sha=? WHERE id=?", ("0"*64, SESSION))
        recorder.reject("database_checksum_failure_rejected", lambda: owner.snapshot(SESSION),
                        contains="checkpoint checksum mismatch")
    recorder.check("all_rejections_and_retrievals_zero_core_forwards", driver_counter[0] == no_work_before)
    return bound, checkpoints[-1]


def invalid_checkpoints(recorder, valid, bound):
    cases = (
        ("wrong_core_identity", ("organ", "states", "fast", "core_id"), bound["models"]["slow"]["core_id"]),
        ("wrong_boundary_shape", ("organ", "states", "fast", "boundary"), [[.5, .5, .5]]),
        ("nonfinite_boundary", ("organ", "states", "fast", "boundary", 0, 0), float("nan")),
        ("out_of_domain_ready", ("organ", "states", "fast", "ready", 0, 0), -.1),
        ("wrong_theta_shape", ("organ", "states", "slow", "memory"), [[.5]]),
        ("wrong_core_clock", ("organ", "states", "fast", "physical_time"), 999.),
        ("wrong_hmm_count", ("organ", "bayes", "observations"), 99),
        ("changed_hmm_grid", ("organ", "bayes", "p", 0), .61),
        ("inconsistent_margin", ("organ", "margins", 0), 1e100),
        ("lost_cumulative_loss", ("cumulative_losses", "hcsn_fast"), 0.),
        ("changed_duplicate_gate_loss", ("organ", "ewma_gate", "expert_loss", 0), 0.),
        ("changed_hmm_loss", ("cumulative_losses", "unknown_bayes"), 0.),
        ("altered_private_pending", ("organ", "pending", "bayes", "log_plus", 0), -.01),
        ("wrong_runtime_identity", ("identity", "models", "fast", "runtime_id"), "0"*64),
    )
    for name, path, value in cases:
        bad = copy.deepcopy(valid)
        target = bad
        for key in path[:-1]:
            target = target[key]
        target[path[-1]] = value
        recorder.reject(name, lambda bad=bad: restore(bad, bound))
    recorder.reject("duplicate_json_key_rejected", lambda: parse('{"a":1,"a":2}'))
    recorder.reject("nonfinite_json_constant_rejected", lambda: parse('{"a":NaN}'))


def run(directory, commit):
    directory = Path(directory).resolve()
    directory.mkdir(parents=True, exist_ok=False)
    before, started, tic = source_hashes(), utc(), time.monotonic()
    recorder = Recorder(directory, commit)
    write_json(directory/"SOURCES_BEFORE.json", before)
    work_path = directory/"DRIVER_CORE_WORK.jsonl"
    error, bound, final = None, None, None
    with work_path.open("x") as work:
        def record_actual_step(event):
            work.write(canonical(event)+"\n")
            work.flush()
            os.fsync(work.fileno())
        original, counter = instrument(record_actual_step)
        try:
            recorder.check("single_thread_environment", all(os.environ.get(key) == "1" for key in
                ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS")))
            bound, final = mechanical_cases(recorder, directory, commit, counter)
            recorder.check("driver_actual_32_forwards", counter[0] == 32)
            recorder.check("subprocess_actual_84_forwards", sum(p["actual_forward_calls"] for p in recorder.processes) == 84)
            recorder.check("all_116_actual_forwards_accounted", counter[0]+sum(p["actual_forward_calls"] for p in recorder.processes) == 116)
            recorder.check("all_sources_unchanged", before == source_hashes())
        except BaseException as exc:
            import traceback
            error = dict(type=type(exc).__name__, message=str(exc), traceback=traceback.format_exc())
        finally:
            try:
                recorder.cleanup()
            except BaseException as cleanup_error:
                detail = dict(type=type(cleanup_error).__name__, message=str(cleanup_error))
                if error is None:
                    error = detail
                else:
                    error["cleanup_error"] = detail
            Stem.step = original
    # A final receipt is written even if an assertion fails; raw logs stay intact.
    result = dict(schema="hepta.hcsn.clock-organ-owner-mechanical.v1", owner_protocol_commit=commit,
        started_utc=started, ended_utc=utc(), elapsed_seconds=time.monotonic()-tic,
        runtime=dict(python=platform.python_version(), numpy=np.__version__, sqlite=__import__("sqlite3").sqlite_version,
                     machine=platform.machine()), source_sha256_before=before, source_sha256_after=source_hashes(),
        owner_identity=bound, checks=recorder.checks, expected_rejections=recorder.exceptions,
        actual_driver_forward_calls=counter[0],
        actual_subprocess_forward_calls=sum(p["actual_forward_calls"] for p in recorder.processes),
        actual_total_forward_calls=counter[0]+sum(p["actual_forward_calls"] for p in recorder.processes),
        planned_total_forward_calls=116, discarded_precommit_forwards=2 if any(p["label"] == "observe_before_commit_kill"
            and p["actual_forward_calls"] == 2 for p in recorder.processes) else None,
        driver_work_sha256=sha(work_path.read_bytes()), processes=recorder.processes,
        final_reference_checkpoint=final, error=error,
        passed=error is None and all(recorder.checks.values()),
        limits=["Fixed mechanical inputs only; no new random task panel or accuracy claim.",
            "Checkpoint forward_calls counts committed semantics; failed-attempt work is counted independently.",
            "Restoration performs validation arithmetic, including a shadow forecast and readout check, but zero Stem.step.",
            "SIGKILL tests process-crash behavior, not power-loss or malicious database rollback.",
            "A 40-hex protocol field alone does not establish remote publication."])
    write_json(directory/"QUALIFICATION.json", result)
    print(json.dumps(dict(output=str(directory/"QUALIFICATION.json"), passed=result["passed"],
                          actual_total_forward_calls=result["actual_total_forward_calls"], error=error), indent=2))
    if not result["passed"]:
        raise SystemExit(1)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-directory", required=True, type=Path)
    parser.add_argument("--protocol-commit", required=True)
    args = parser.parse_args()
    run(args.output_directory, args.protocol_commit)
