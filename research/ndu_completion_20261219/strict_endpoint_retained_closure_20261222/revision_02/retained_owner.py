"""Check saved owner evidence and the original failed H without touching any process."""
import hashlib
import math
from retained_io import need, same, parse
from retained_identity import BASE, FROZEN, RUN

EVENTS = ("owner_prepared", "leader_created", "leader_observed_unreaped",
          "group_signal_precondition", "group_signal_attempt", "group_signal_result",
          "leader_reaped", "adopted_final", "collector_finishing")
H_KEYS = {"schema", "host", "job_id", "request_digest", "state", "exit_code", "timed_out",
          "output_complete", "output_durable", "terminal_publication_confirmed",
          "stdout", "stderr", "request"}


def public_h(value, bindings):
    need(type(value) is dict and set(value) == H_KEYS
         and value["schema"] == "hepta.strict-endpoint.retained-H.v1"
         and value["host"] == "rog" and value["job_id"] == "1a2a69c1e46-d253-18aff"
         and value["state"] == "failed" and type(value["exit_code"]) is int and value["exit_code"] == 1
         and value["timed_out"] is False
         and all(value[k] is True for k in
                 ("output_complete", "output_durable", "terminal_publication_confirmed")),
         "original_H_failure_preserved")
    digest = value["request_digest"]
    need(type(digest) is str and len(digest) == 64 and all(c in "0123456789abcdef" for c in digest),
         "actual_original_request_digest")
    for role, size in (("stdout", 0), ("stderr", 811)):
        row = value[role]
        need(set(row) == {"bytes", "sha256", "text", "eof"} and row["eof"] is True
             and type(row["text"]) is str and type(row["bytes"]) is int and row["bytes"] == size,
             "complete_original_H_stream_fields")
        raw = row["text"].encode("utf-8")
        need(len(raw) == size and hashlib.sha256(raw).hexdigest() == row["sha256"],
             "complete_original_H_stream_identity")
    error = value["stderr"]["text"]
    need(error.count("Traceback (most recent call last):") == 1
         and str(FROZEN/"execution/collect_once.py") in error
         and error.rstrip().endswith("ValueError: exact_closed_outer_output_set"),
         "sole_actual_terminal_count_error")
    request = value["request"]
    need(set(request) == {"executable", "args", "cwd", "timeout_seconds",
                         "memory_max_bytes", "cpu_quota_percent", "idempotency_key"},
         "whitelisted_original_H_request")
    need(request["executable"] == bindings["original_executable"]
         and request["cwd"] == "/home/qian-qi/.cache" and request["timeout_seconds"] == 3000
         and request["memory_max_bytes"] == 2147483648 and request["cpu_quota_percent"] == 200
         and type(request["idempotency_key"]) is str and 0 < len(request["idempotency_key"]) <= 128,
         "original_owner_resource_request")
    args = request["args"]
    prefix = ["-I", "-S", "-B", "-X", "pycache_prefix="+str(BASE/"outer_cache_v1"),
              str(FROZEN/"execution/collect_once.py")]
    need(type(args) is list and args[:6] == prefix and len(args[6:]) == 16
         and all(type(x) is str for x in args), "original_collector_argv")
    pairs = dict(zip(args[6::2], args[7::2]))
    wanted = {"--root": str(FROZEN), "--output": str(RUN),
              "--receipt": str(BASE/"source_publication_v1/PUBLICATION.json"),
              "--receipt-sha256": bindings["source_publication_receipt"]["sha256"],
              "--freeze-sha256": bindings["source_freeze"]["sha256"],
              "--publication": bindings["source_publication"], "--cache": str(BASE/"outer_cache_v1"),
              "--phase": "science"}
    need(len(pairs) == 8 and pairs == wanted, "original_exact_argument_bindings")
    return value


def owner(io, outer, manifest, bindings):
    raw = io.read(RUN/"events.jsonl", manifest["events.jsonl"], "owner/events", keep=True)
    need(raw.endswith(b"\n"), "whole_owner_journal_newline")
    rows = [parse(line) for line in raw.splitlines()]
    need(same(rows, outer["events"]) and tuple(r["event"] for r in rows) == EVENTS,
         "whole_saved_owner_journal")
    clocks = [r["clock"] for r in rows]
    need(all(type(x) is float and math.isfinite(x) for x in clocks)
         and clocks == sorted(clocks), "owner_event_time_order")
    ready, created, observed, group, attempt, signal, reaped, adopted, finishing = rows
    pid = created["pid_from_popen"]
    need(type(pid) is int and pid > 0 and ready["subreaper"] is True
         and ready["initial_waitid"] == "ECHILD"
         and ready["namespace"]["pid"] == ready["namespace"]["pid_for_children"]
         and type(ready["pid_from_getpid"]) is int and ready["pid_from_getpid"] > 0,
         "saved_kernel_owner_precondition")
    need(created["pid_coordinate_source"] == "OS child-creation result in this owner's PID namespace"
         and observed["timed_out"] is False
         and observed["info"]["si_pid"] == pid and observed["info"]["si_status"] == 0
         and observed["info"]["si_code"] == 1 and observed["info"]["si_signo"] == 17,
         "saved_terminal_unreaped_original_child")
    need(same(group["info"], observed["info"]) and group["leader_unreaped"] is True
         and group["leader_pid_from_popen"] == group["group_from_getpgid"] == group["session_from_getsid"] == pid
         and same(group["namespace"], ready["namespace"])
         and attempt["signal"] == "SIGKILL" and attempt["pgid"] == pid
         and signal["result"] in {"syscall_success", "ESRCH_after_terminal_leader"}
         and type(reaped["exit_code"]) is int and reaped["exit_code"] == 0,
         "owned_group_and_actual_child_reap")
    cleanup = {k: v for k, v in adopted.items() if k not in {"clock", "event"}}
    need(same(cleanup, outer["descendant_cleanup"]) and cleanup["complete"] is True
         and cleanup["final_waitid"] == "ECHILD" and cleanup["observed"] == []
         and type(cleanup["live_polls"]) is int and cleanup["live_polls"] >= 0
         and type(finishing["actual_child_exit"]) is int and finishing["actual_child_exit"] == 0,
         "original_owner_ECHILD_and_complete_cleanup")
    need(io.read(RUN/"stderr.bin", manifest["stderr.bin"], "owner/child_stderr", keep=True) == b"",
         "complete_empty_original_child_stderr")
    stdout = parse(io.read(RUN/"stdout.bin", manifest["stdout.bin"], "owner/child_stdout", keep=True))
    need(same(stdout, dict(passed=True, science_called=True, first_error=None)), "original_child_stdout")
    request = io.json(RUN/"CHILD_REQUEST.json", manifest["CHILD_REQUEST.json"], "owner/child_request")
    start = io.json(RUN/"science/START.json", manifest["science/START.json"], "owner/child_start")
    args = request["argv"]
    prefix = [bindings["original_executable"], "-I", "-S", "-B", "-X",
              "pycache_prefix="+str(BASE/"child_cache_v1"), str(FROZEN/"execution/run_once.py")]
    need(type(args) is list and args[:7] == prefix and len(args[7:]) == 18
         and all(type(x) is str for x in args), "original_fixed_child_argv")
    pairs = dict(zip(args[7::2], args[8::2]))
    wanted = {"--root": str(FROZEN), "--output": str(RUN/"science"),
              "--receipt": str(BASE/"source_publication_v1/PUBLICATION.json"),
              "--receipt-sha256": bindings["source_publication_receipt"]["sha256"],
              "--freeze-sha256": bindings["source_freeze"]["sha256"],
              "--publication": bindings["source_publication"], "--cache": str(BASE/"child_cache_v1"),
              "--phase": "science", "--deadline": repr(start["deadline"])}
    need(pairs == wanted and len(pairs) == 9 and same(start["argv"], args[6:])
         and type(request["launch_clock"]) is float and math.isfinite(request["launch_clock"])
         and type(start["deadline"]) is float and math.isfinite(start["deadline"])
         and start["deadline"] == request["launch_clock"]+2400
         and same(start["freeze"], bindings["source_freeze"])
         and start["publication"] == bindings["source_publication"],
         "original_child_launch_source_and_deadline_binding")
    return dict(events=9, original_child_pid=pid, child_exit_code=0, original_owner_cleanup=cleanup,
                live_process_observation_attempted=False, original_H_exit_code=1)
