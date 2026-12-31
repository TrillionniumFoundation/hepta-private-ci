"""Audit existing Owner records with stdlib only; never import a project model.

All databases are opened immutable/read-only after rejecting a nonempty WAL.
Only the separate output JSON is written. Fixed inputs are reconstructed solely
to compare the original request bytes; no model or new task sample is executed.
"""
import argparse
import ast
import hashlib
import json
from pathlib import Path
import sqlite3
import struct
import subprocess
import zipfile

COMMIT = "221562eb2de129fc513cae91e96b9c840f1ee4aa"
SESSION = "fixed-mechanical-sequence"
SYMBOLS = (1, -1, -1, 1, 1, 1, -1, 1, -1, -1, 1, 1)
SOURCES = {
    "PRE_RUN_REVIEW_ZH.md": "0a3b36ab303fa0eccb84411a5b4054e5cbcc229006c9ce97c53adce652eeca52",
    "PROTOCOL_ZH.md": "c796e4923b05664a8f3e924ceaa3abe2decfc642f6e2678f6488654772fab6d2",
    "STATE_REVIEW_ZH.md": "25b5434a9ff0c154cc53d56507179f1895958732101b2265cfa99cfdd807b990",
    "codec.py": "65515a971bd563464dc7f8d6d67802c736d56cc4c0ba58b38bb87dfe4e3502d4",
    "owner.py": "f061127118793cd254640d148f9043218a48f548630502dfcdf6f24c0caaa79f",
    "qualify.py": "9bf418fbd1b6ca8856815c4b4dfd03a979923551bf7530df384476ba317d1f8c",
    "worker.py": "532131394688c00873ec32e0136fce91129cf41f0f9dc57eabf2adb31ac5bc2c",
}
WORK = dict(continuous=26, segment_a=8, segment_b=10, segment_c=8, crash_prefix=6,
    forecast_committed_kill=0, observe_before_commit_kill=2, observe_retry=2,
    next_forecast=0, observe_after_commit_kill=2, lost_receipt_retry=0,
    crash_recovered_tail=16, closed_query_retry=0, race_forecast_0=0,
    same_input_race_0=0, same_input_race_1=2, race_forecast_2=0,
    different_input_race_0=0, different_input_race_1=2)
KILLED = {"forecast_committed_kill", "observe_before_commit_kill", "observe_after_commit_kill"}


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def canon(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)


def parse(raw):
    def pairs(items):
        result = {}
        for k, v in items:
            if k in result:
                raise ValueError("duplicate JSON key")
            result[k] = v
        return result
    def constant(value):
        raise ValueError("nonfinite JSON: "+value)
    return json.loads(raw, object_pairs_hook=pairs, parse_constant=constant)


def fixed_input(index, variant=0):
    values = [float(SYMBOLS[index])]+[((index+1)*(j+3) % 17-8)/8 for j in range(1, 32)]
    values[0] *= -1 if variant else 1
    return struct.pack("<32d", *values)


def metadata(path):
    with zipfile.ZipFile(path) as archive:
        raw = archive.read("metadata.npy")
    if raw[:6] != b"\x93NUMPY":
        raise ValueError("NPY magic mismatch")
    offset = 10 if raw[6:8] == b"\x01\x00" else 12
    size = struct.unpack("<H" if offset == 10 else "<I", raw[8:offset])[0]
    header = ast.literal_eval(raw[offset:offset+size].decode("latin1"))
    body = raw[offset+size:]
    if header["descr"] != "|u1" or header["fortran_order"] or header["shape"] != (len(body),):
        raise ValueError("unexpected metadata layout")
    return parse(body)


def run(directory, checkout, output):
    root, checkout, output = Path(directory).resolve(), Path(checkout).resolve(), Path(output).resolve()
    checks, files = {}, {}
    def check(name, condition):
        checks[name] = bool(condition)
        if not condition:
            raise AssertionError(name)
    def read(path):
        raw = path.read_bytes()
        files[str(path)] = dict(bytes=len(raw), sha256=sha(raw))
        return raw
    def doc(path):
        return parse(read(path))
    def lines(path):
        raw = read(path)
        check(path.name+"_complete_lines", not raw or raw.endswith(b"\n"))
        return [parse(s) for s in raw.splitlines()]
    def same(a, b):
        return canon(a) == canon(b)
    q, direct = doc(root/"QUALIFICATION.json"), doc(root/"DIRECT_REFERENCE.json")
    wrapper = lines(root.with_name(root.name+".execution.jsonl"))
    check("wrapper_lifecycle", [e["event"] for e in wrapper] == ["started", "finished"])
    start, end = wrapper
    check("wrapper_command", start["protocol_commit"] == COMMIT and Path(start["cwd"]) == checkout and
        start["command"] == ["python3", "-m", "tools.hcsn.clock_organ_owner_20261230.qualify",
                             "--protocol-commit", COMMIT, "--output-directory", str(root)])
    check("wrapper_exit_environment", end["exit_code"] == 0 and end["timed_out"] is False and
          set(start["single_thread_environment"].values()) == {"1"})
    for channel in ("stdout", "stderr"):
        raw = read(root.with_name(root.name+"."+channel+".log"))
        check("wrapper_"+channel+"_sha", sha(raw) == end[channel+"_sha256"])
        if channel == "stderr":
            check("wrapper_stderr_empty", raw == b"")
        else:
            outer = parse(raw)
            check("wrapper_summary", outer["passed"] is True and outer["error"] is None and
                  outer["actual_total_forward_calls"] == 116 and outer["output"] == str(root/"QUALIFICATION.json"))
    check("checkout_head", subprocess.check_output(["git", "-C", str(checkout), "rev-parse", "HEAD"], text=True).strip() == COMMIT)
    check("seven_source_records", doc(root/"SOURCES_BEFORE.json") == SOURCES == q["source_sha256_before"] == q["source_sha256_after"])
    module = checkout/"tools/hcsn/clock_organ_owner_20261230"
    for name, digest in SOURCES.items():
        check("source_"+name, sha(read(module/name)) == digest)
    bound = q["owner_identity"]
    check("protocol_identity", q["owner_protocol_commit"] == COMMIT == bound["owner_protocol_commit"])
    check("direct_identity", same(direct["identity"], bound))
    check("source_identity", bound["owner_source_sha256"] == {n: SOURCES[n] for n in ("codec.py", "owner.py")})
    check("clock_source", sha(read(module.parent/"clock_organ_20261230/model.py")) == bound["clock_source_sha256"])
    for role, digest in bound["artifacts"].items():
        path = module.parent/"evidence_cell_20261230/results"/("evidence_"+role+".npz")
        check("npz_"+role+"_sha", sha(read(path)) == digest)
        m, b = metadata(path), bound["models"][role]
        check("npz_"+role+"_identity", m["identity"] == b["model_id"] and m["core_id"] == b["core_id"] and
              m["runtime"] == b["runtime_id"] and m["backend"] == "numpy")
    core_ids = [bound["models"][n]["core_id"] for n in ("fast", "slow")]
    driver = lines(root/"DRIVER_CORE_WORK.jsonl")
    check("driver_sha", files[str(root/"DRIVER_CORE_WORK.jsonl")]["sha256"] == q["driver_work_sha256"])
    check("driver_ordinals_pid", [r["ordinal"] for r in driver] == list(range(1, 33)) and
          all(r["pid"] == start["pid"] and r["event"] == "actual_core_step_returned" for r in driver))
    check("driver_segments", [r["cursor"] for r in driver] == [c for c in range(1, 14) for _ in range(2)]+[1,1,2,2,1,1] and
          [r["core_id"] for r in driver] == core_ids*16)
    check("process_report_match", doc(root/"PROCESS_RUNS.json") == q["processes"])
    check("saved_152_checks", doc(root/"PARTIAL_CHECKS.json") == q["checks"] and len(q["checks"]) == 152 and
          all(v is True for v in q["checks"].values()))
    check("19_processes", len(q["processes"]) == 19 and {r["label"] for r in q["processes"]} == set(WORK))
    processes, summary = {}, []
    for report in q["processes"]:
        name = report["label"]
        records = lines(root/report["stdout_file"])
        errors = read(root/report["stderr_file"])
        check(name+"_raw_sha", files[str(root/report["stdout_file"])]["sha256"] == report["stdout_sha256"] and
              sha(errors) == report["stderr_sha256"] and errors == b"")
        check(name+"_exit", report["exit_code"] == report["expected_exit_code"] == (-9 if name in KILLED else 0))
        check(name+"_complete", not report["cleanup_after_failure"] and not report["incomplete_stdout_lines"])
        work = [r for r in records if r["event"] == "actual_core_step_returned"]
        check(name+"_calls", len(work) == WORK[name] == report["actual_forward_calls"])
        check(name+"_telemetry", [r["ordinal"] for r in work] == list(range(1, len(work)+1)) and
              all(r["pid"] == report["pid"] for r in work) and [r["core_id"] for r in work] == core_ids*(len(work)//2) and
              all(work[j]["cursor"] == work[j+1]["cursor"] for j in range(0, len(work), 2)))
        results = [r for r in records if r["event"] == "worker_result"]
        check(name+"_result_presence", len(results) == (0 if name in KILLED else 1))
        result = results[0] if results else None
        check(name+"_result_record", result == report["result"])
        if result:
            check(name+"_result_identity_count", result["actual_forward_calls"] == len(work) and
                  same(result["snapshot"]["checkpoint"]["identity"], bound))
        processes[name] = dict(records=records, work=work, result=result)
        summary.append(dict(label=name, pid=report["pid"], exit_code=report["exit_code"], calls=len(work),
                            cursor_pairs=[r["cursor"] for r in work[::2]], stdout_sha256=report["stdout_sha256"]))
    check("116_physical_calls", len(driver) == q["actual_driver_forward_calls"] == 32 and
          sum(len(p["work"]) for p in processes.values()) == q["actual_subprocess_forward_calls"] == 84 and
          q["actual_total_forward_calls"] == q["planned_total_forward_calls"] == 116)
    def result(name):
        return processes[name]["result"]
    receipts = result("continuous")["receipts"]
    check("25_direct_outputs", len(receipts) == len(direct["payloads"]) == len(direct["checkpoints"]) == 25 and
          same([r["result"] for r in receipts], direct["payloads"]))
    check("direct_final_state", same(result("continuous")["snapshot"]["checkpoint"], direct["checkpoints"][-1]) and
          same(q["final_reference_checkpoint"], direct["checkpoints"][-1]))
    check("25_segment_receipts", same(sum([result(n)["receipts"] for n in ("segment_a","segment_b","segment_c")], []), receipts))
    for label, frontier in (("segment_a",7),("segment_b",17),("segment_c",24),("crash_prefix",5),
                           ("observe_retry",7),("next_forecast",8),("lost_receipt_retry",9),("crash_recovered_tail",24),("closed_query_retry",24)):
        check(label+"_full_checkpoint", same(result(label)["snapshot"]["checkpoint"], direct["checkpoints"][frontier]))
    locked = processes["forecast_committed_kill"]["records"]
    check("forecast_commit_kill", len(locked) == 1 and locked[0]["event"] == "forecast_committed_before_crash" and
          same(locked[0]["receipt"], receipts[6]))
    pre = processes["observe_before_commit_kill"]
    check("two_discarded_precommit", [r["event"] for r in pre["records"]] == ["actual_core_step_returned"]*2+["fault_before_commit"] and
          pre["records"][-1]["sequence"] == 7 and [r["cursor"] for r in pre["work"]] == [4,4] and q["discarded_precommit_forwards"] == 2)
    check("retry_recomputed", [r["cursor"] for r in processes["observe_retry"]["work"]] == [4,4] and same(result("observe_retry")["receipts"], [receipts[7]]))
    after = processes["observe_after_commit_kill"]["records"]
    check("observe_postcommit_kill", [r["event"] for r in after] == ["actual_core_step_returned"]*2+["observe_committed_before_receipt_loss"] and
          after[-1]["sequence"] == 9 and after[-1]["state_sha256"] == receipts[9]["state_sha256"])
    check("lost_receipt_zero_work", not processes["lost_receipt_retry"]["work"] and same(result("lost_receipt_retry")["receipts"], [receipts[9]]))
    check("query_zero_work", not processes["closed_query_retry"]["work"] and same(result("closed_query_retry")["receipts"], [receipts[24]]))
    a, b = result("same_input_race_0"), result("same_input_race_1")
    check("same_input_race", a["accepted"] and b["accepted"] and same(a["receipts"], b["receipts"]) and same(a["receipts"], [receipts[1]]))
    a, b = result("different_input_race_0"), result("different_input_race_1")
    check("different_input_race", a["accepted"] is False and b["accepted"] is True and b["variant"] == 1 and
          a["receipts"] == [] and "another kind or input" in a["error"] and same(a["snapshot"], b["snapshot"]))
    databases, database_records = {}, {}
    revisions = {"continuous.sqlite":25, "segmented.sqlite":25, "crash.sqlite":25,
                 "races.sqlite":4, "alias.sqlite":3, "corrupt.sqlite":0}
    for filename, revision in revisions.items():
        path = root/filename
        before = read(path)
        wal = path.with_name(path.name+"-wal")
        check(filename+"_no_active_wal", not wal.exists() or wal.stat().st_size == 0)
        with sqlite3.connect(path.as_uri()+"?mode=ro&immutable=1", uri=True) as connection:
            check(filename+"_quick_check", connection.execute("PRAGMA quick_check").fetchall() == [("ok",)])
            meta = connection.execute("SELECT identity,identity_sha FROM metadata WHERE id=1").fetchone()
            check(filename+"_metadata", sha(meta[0].encode()) == meta[1] and same(parse(meta[0]), bound))
            rows = connection.execute("SELECT id,revision,state,state_sha FROM sessions").fetchall()
            check(filename+"_single_session", len(rows) == 1 and rows[0][:2] == (SESSION, revision))
            _, rev, raw_state, state_sha = rows[0]
            state = parse(raw_state)
            check(filename+"_checksum_contract", (sha(raw_state.encode()) == state_sha) == (filename != "corrupt.sqlite"))
            event_rows = connection.execute("SELECT seq,kind,request_sha,input,receipt,receipt_sha,state_sha FROM events WHERE session=? ORDER BY seq", (SESSION,)).fetchall()
        check(filename+"_unchanged", path.read_bytes() == before)
        check(filename+"_frontier", [r[0] for r in event_rows] == list(range(rev)) and
              rev == 2*state["organ"]["observations"]+int(state["organ"]["pending"] is not None)+int(state["organ"]["closed"]))
        events = {}
        for seq, kind, request_sha, stored_input, raw_receipt, receipt_sha, event_state_sha in event_rows:
            prefix = filename+"_event_"+str(seq)
            expected_kind = "terminal" if seq == 24 else ("forecast" if seq % 2 == 0 else "observe")
            check(prefix+"_kind", kind == expected_kind)
            is_observe = kind == "observe"
            input_value = fixed_input(seq//2, int(filename == "races.sqlite" and seq == 3)) if is_observe else b""
            check(prefix+"_input_bytes", stored_input == input_value)
            request = dict(kind=kind, sequence=seq, shape=[32] if is_observe else None, dtype="<f8" if is_observe else None)
            check(prefix+"_request_hash", sha(canon(request).encode()+b"\x00"+input_value) == request_sha)
            receipt = parse(raw_receipt)
            check(prefix+"_receipt_hash", sha(raw_receipt.encode()) == receipt_sha)
            check(prefix+"_receipt_identity", receipt["session"] == SESSION and receipt["sequence"] == seq and
                  receipt["kind"] == kind and receipt["revision"] == seq+1 and receipt["request_sha256"] == request_sha and
                  receipt["state_sha256"] == event_state_sha and receipt["owner_identity_sha256"] == sha(canon(bound).encode()))
            if filename in ("continuous.sqlite", "segmented.sqlite", "crash.sqlite", "alias.sqlite") or seq < 3:
                check(prefix+"_complete_reference_receipt", same(receipt, receipts[seq]))
                check(prefix+"_reference_checkpoint_hash", event_state_sha == sha(canon(direct["checkpoints"][seq]).encode()))
            if seq == rev-1:
                check(prefix+"_last_snapshot_binding", event_state_sha == state_sha)
            events[seq] = receipt
        if filename in ("continuous.sqlite", "segmented.sqlite", "crash.sqlite"):
            check(filename+"_full_final_state", same(state, direct["checkpoints"][-1]))
        elif filename == "alias.sqlite":
            check("alias_full_pending_state", same(state, direct["checkpoints"][2]))
        elif filename == "races.sqlite":
            check("race_full_saved_state", same(state, result("different_input_race_1")["snapshot"]["checkpoint"]))
            check("race_winner_saved_input", events[3]["result"]["observation"] == 1)
        else:
            check("checksum_fixture_only_sha_changed", state_sha == "0"*64 and state["organ"]["observations"] == 0 and
                  state["organ"]["pending"] is None and not state["organ"]["closed"] and same(state["identity"], bound))
        databases[filename] = dict(sha256=sha(before), bytes=len(before), revision=rev, event_count=len(events),
            state_sha256=state_sha, recomputed_state_sha256=sha(raw_state.encode()),
            observations=state["organ"]["observations"], closed=state["organ"]["closed"], pending=state["organ"]["pending"] is not None)
        database_records[filename] = events
    for report in q["processes"]:
        name = report["label"]
        command = report["command"]
        database = Path(command[command.index("--db")+1]).name
        value = result(name)
        if value:
            for r in value["receipts"]:
                check(name+"_receipt_"+str(r["sequence"])+"_equals_db", same(r, database_records[database][r["sequence"]]))
    expected_errors = {
        "changed_replay_input_rejected":"event sequence already used with another kind or input",
        "changed_replay_kind_rejected":"event sequence already used with another kind or input",
        "closed_new_observation_rejected":"predict() must commit a forecast before observe()",
        "future_sequence_rejected":"event must use the next committed sequence number",
        "complex_input_precast_rejection":"real observation required before conversion",
        "wrong_core_identity":"state core/encoder/clock/runtime identity mismatch",
        "wrong_boundary_shape":"checkpoint array shape or finite-domain mismatch",
        "nonfinite_boundary":"finite numeric JSON array required",
        "out_of_domain_ready":"invalid dynamic state",
        "wrong_theta_shape":"checkpoint array shape or finite-domain mismatch",
        "wrong_core_clock":"two-core cursor/time frontier mismatch",
        "wrong_hmm_count":"HMM count or loss mismatch",
        "changed_hmm_grid":"fixed HMM hypotheses changed",
        "inconsistent_margin":"stored margins disagree with the complete core state and frozen readout",
        "lost_cumulative_loss":"duplicated cumulative expert losses disagree",
        "changed_duplicate_gate_loss":"duplicated cumulative expert losses disagree",
        "changed_hmm_loss":"HMM cumulative loss consistency diagnostic failed",
        "altered_private_pending":"private pending forecast does not match the stored full frontier",
        "wrong_runtime_identity":"checkpoint owner/model/runtime identity mismatch",
        "duplicate_json_key_rejected":"duplicate JSON key",
        "nonfinite_json_constant_rejected":"nonfinite JSON constant: NaN",
        "database_checksum_failure_rejected":"checkpoint checksum mismatch",
    }
    check("22_expected_rejection_receipts", q["expected_rejections"] == expected_errors and
          all(q["checks"][name] is True for name in expected_errors))
    check("valid_pending_fixture", direct["checkpoints"][6]["organ"]["pending"] is not None and
          direct["checkpoints"][6]["organ"]["observations"] == 3 and
          direct["checkpoints"][6]["cumulative_losses"]["hcsn_fast"] > 0 and
          direct["checkpoints"][6]["cumulative_losses"]["unknown_bayes"] > 0)
    original_names = sorted(p.name for p in root.iterdir() if p.is_file() and not p.name.endswith(("-wal", "-shm")))
    check("50_original_files", len(original_names) == 50)
    for name in original_names:
        if str(root/name) not in files:
            read(root/name)
    check("original_run_success_record", q["passed"] is True and q["error"] is None)
    result_json = dict(schema="hepta.hcsn.owner-independent-record-review.v1", protocol_commit=COMMIT,
        source_sha256=SOURCES, reviewer_script_sha256=sha(Path(__file__).read_bytes()),
        raw_directory=str(root), checkout=str(checkout), wrapper=wrapper, owner_identity=bound,
        original_qualification_sha256=files[str(root/"QUALIFICATION.json")]["sha256"],
        no_project_imports=True, new_model_forwards=0, new_task_samples=0,
        readonly_sqlite_uri="mode=ro&immutable=1; nonempty WAL rejected",
        original_file_count=50, wrapper_file_count=3, process_count=19, observed_sigkill_count=3,
        actual_driver_calls=32, actual_child_calls=84, actual_total_calls=116, discarded_precommit_calls=2,
        saved_harness_check_count=152, independent_record_check_count=len(checks), checks=checks,
        process_summary=summary, database_summary=databases, expected_rejections=q["expected_rejections"],
        conflict_winner_variant=1, input_bytes_reconstructed_only_for_existing_record_comparison=True,
        reviewer_development_notes=["An initial read-only reviewer attempt stopped at a mistaken expected backend label numpy-f64; stored metadata uses numpy. The reviewer was corrected without changing or rerunning the experiment."],
        all_original_file_hashes={n: files[str(root/n)] for n in original_names}, read_files=files,
        limitations=[
            "This audit rechecks existing logs and data, not a second model or mechanical run.",
            "Negative-call outcomes are source-bound harness receipts; restore was not invoked independently.",
            "Immediate post-rollback snapshot and direct race-reference checkpoint were compared inside the harness but not separately serialized.",
            "Three controlled SIGKILL windows are not power-loss, arbitrary scheduling, or hostile database tests.",
            "An earlier independent mode=ro probe may have created empty WAL/SHM sidecars; they are excluded from the original 50-file set.",
            "Passed persistence mechanics do not establish task improvement, model-weight editing, or persistent RSI."],
        passed=all(checks.values()))
    with output.open("x", encoding="utf-8") as stream:
        json.dump(result_json, stream, ensure_ascii=False, indent=2, allow_nan=False)
        stream.write("\n")
    print(json.dumps(dict(output=str(output), passed=result_json["passed"], checks=len(checks),
                         files_read=len(files), new_model_forwards=0), ensure_ascii=False))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--raw-directory", required=True)
    parser.add_argument("--checkout", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    run(args.raw_directory, args.checkout, args.output)
