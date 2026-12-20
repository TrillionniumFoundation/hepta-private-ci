"""One original, bounded ROG/Colab transport execution; never retry unknown work."""

import argparse
import hashlib
import json
import math
import os
from pathlib import Path
import re
import resource
import signal
import stat
import subprocess
import sys
import time
import types
import uuid

MODULE_STARTED = time.monotonic()
MODULE_CPU = time.process_time()
PENDING_SIGNAL = None
PENDING_SIGNAL_COUNT = 0
HERE = Path(__file__).resolve().parent
SCIENCE_SHA = "e04bdff8aa4a90dd47d51bbb80c9a4baf142c1040de9b864639772b7e5ebc9cd"
SCIENCE_FILES = {"PROTOCOL.json", "build_colab_task.py", "coordinator.py",
                 "owner_worker.py", "prepare_problem.py", "wire.py"}
TRANSPORT_FILES = {"supervise.py", "verified_entry.py", "PROTOCOL.json"}
IDENTITY_FIELDS = ("job_id", "payload_sha256", "endpoint", "kernel_id", "session_id")
BINDING_FIELDS = ("profile_hash", "endpoint", "kernel_id", "session_id")
THREADS = {k: "1" for k in ("OMP_NUM_THREADS", "MKL_NUM_THREADS", "OPENBLAS_NUM_THREADS")}
BOOTSTRAP = ("import hashlib,pathlib,sys;"
             "p=sys.argv[1];b=pathlib.Path(p).read_bytes();h=sys.argv[2];"
             "\nif hashlib.sha256(b).hexdigest()!=h: raise SystemExit('entry_source_changed')\n"
             "sys.argv=[p,*sys.argv[3:]];"
             "exec(compile(b,p,'exec'),{'__name__':'__main__','__file__':p})")


class Stopped(RuntimeError):
    pass


def need(condition, code):
    if not condition:
        raise Stopped(code)


def request_stop(signum, _frame):
    global PENDING_SIGNAL, PENDING_SIGNAL_COUNT
    if PENDING_SIGNAL is None:
        PENDING_SIGNAL = signum
    PENDING_SIGNAL_COUNT += 1


def require_running():
    need(PENDING_SIGNAL is None, "supervisor_signal_requested_" + str(PENDING_SIGNAL))


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def canonical(value):
    return (json.dumps(value, ensure_ascii=True, sort_keys=True,
                       separators=(",", ":"), allow_nan=False) + "\n").encode()


def runtime_canonical(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True,
                      separators=("…4991 tokens truncated…open("r") as stream:
                    raw = stream.read(8193)
                if len(raw) > 8192:
                    incomplete = True
                    continue
                fields = raw.rsplit(")", 1)[1].split()
                if int(fields[2]) == pid:
                    state = fields[0]
                    if len(members) < 128:
                        members.append({"pid": int(item.name), "state": state})
                    # The retained leader is normally a zombie at this point.
                    # Zombies/dead entries cannot continue owner computation.
                    running = running or state not in ("Z", "X")
            except (FileNotFoundError, ProcessLookupError):
                continue
            except (OSError, ValueError, IndexError):
                incomplete = True
        return {"running": True if running else None if incomplete else False,
                "method": "proc_scan_while_leader_unreaped", "members": members,
                "scan_complete": not incomplete}
    except (OSError, ValueError):
        return {"running": None, "method": "proc_observation_unavailable", "members": []}


def peek_child_exit(pid):
    """WNOWAIT reserves the leader PID until the final wait4 below."""
    observed = os.waitid(os.P_PID, pid, os.WEXITED | os.WNOHANG | os.WNOWAIT)
    return observed is not None and observed.si_pid == pid


def finish_owned_child(proc, leader_held):
    """Clean the original group before reaping; pending signals never raise here."""
    result = {"leader_held": leader_held, "leader_reaped": False, "returncode": None,
              "usage": None, "signals_sent": [], "errors": [],
              "group_before_reap": {"running": None, "method": "not_observed", "members": []},
              "local_process_group_stopped": False}
    exited = False

    def observe():
        nonlocal exited
        if not result["leader_held"]:
            return
        try:
            exited = peek_child_exit(proc.pid)
        except ChildProcessError:
            # Never use this numeric PGID again if another reaper consumed it.
            result["leader_held"] = False
            result["errors"].append("leader_no_longer_waitable")
            return
        except OSError as exc:
            result["errors"].append("waitid_" + type(exc).__name__)
            return
        result["group_before_reap"] = group_observation_while_leader_held(proc.pid)

    observe()
    for sig in (signal.SIGTERM, signal.SIGKILL):
        if not result["leader_held"] or (exited and result["group_before_reap"]["running"] is False):
            break
        # leader_held remains true for every nonzero signal; no wait/poll has
        # reaped it. Its PID cannot have become another process group's ID.
        try:
            os.killpg(proc.pid, sig)
            result["signals_sent"].append(sig)
        except ProcessLookupError:
            pass
        except OSError as exc:
            result["errors"].append("killpg_" + type(exc).__name__)
        grace = time.monotonic() + 2
        while time.monotonic() < grace:
            observe()
            if not result["leader_held"] or (exited and result["group_before_reap"]["running"] is False):
                break
            time.sleep(0.03)
    observe()
    stopped_before_reap = (result["leader_held"] and exited
                           and result["group_before_reap"]["running"] is False)
    if result["leader_held"] and exited:
        try:
            waited, status, usage = os.wait4(proc.pid, os.WNOHANG)
            if waited == proc.pid:
                result.update(leader_held=False, leader_reaped=True,
                              returncode=os.waitstatus_to_exitcode(status), usage=usage)
                proc.returncode = result["returncode"]
            else:
                result["errors"].append("exited_leader_not_reaped")
        except ChildProcessError:
            result["leader_held"] = False
            result["errors"].append("leader_reaped_elsewhere")
        except OSError as exc:
            result["errors"].append("wait4_" + type(exc).__name__)
    # No killpg or numeric-PGID observation is performed after the final wait4.
    result["local_process_group_stopped"] = bool(stopped_before_reap and result["leader_reaped"])
    return result


class CommandRunner:
    def __init__(self, root, ledger, bounds, deadline):
        self.root, self.ledger, self.bounds, self.deadline = root, ledger, bounds, deadline
        self.receipts = []
        self.last_receipt = None
        (root / "commands").mkdir(mode=0o700)

    def run(self, stage, argv, context, wall, memory, cpu):
        require_running()
        need(time.monotonic() + self.bounds["cleanup_reserve_seconds"] < self.deadline,
             "overall_deadline_before_next_command")
        need(argv and Path(argv[0]).is_absolute() and all(isinstance(x, str) for x in argv),
             "absolute_argv_required")
        call_id = "%04d_%s" % (len(self.receipts), stage)
        folder = self.root / "commands" / call_id
        folder.mkdir(mode=0o700)
        limits = {"wall_seconds": wall, "address_space_bytes": memory, "cpu_seconds": cpu,
                  "threads": 1, "file_bytes": self.bounds["local_command_file_bytes"]}
        intent = {"call_id": call_id, "stage": stage, "argv": argv, "shell": False,
                  "cwd": str(folder), "context": context, "limits": limits}
        write_new(folder / "INTENT.json", canonical(intent))
        self.ledger.event("command_intent", intent)
        started = time.monotonic()
        deadline = min(started + wall, self.deadline - self.bounds["cleanup_reserve_seconds"])
        env = {k: v for k, v in os.environ.items() if not k.startswith(("PYTHON", "DYLD_"))
               and k not in {"LD_PRELOAD", "LD_AUDIT", "LD_LIBRARY_PATH", "__PYVENV_LAUNCHER__"}}
        env.update(THREADS)

        def child_limits():
            os.umask(0o077)
            resource.setrlimit(resource.RLIMIT_AS, (memory, memory))
            resource.setrlimit(resource.RLIMIT_CPU, (cpu, cpu))
            extent = self.bounds["local_command_file_bytes"]
            resource.setrlimit(resource.RLIMIT_FSIZE, (extent, extent))
            resource.setrlimit(resource.RLIMIT_CORE, (0, 0))

        proc, usage, returncode, reason, leader_held = None, None, None, None, False
        cleanup = {"leader_reaped": False, "signals_sent": [], "errors": [],
                   "group_before_reap": None, "local_process_group_stopped": True}
        stdout_path, stderr_path = folder / "stdout.bin", folder / "stderr.bin"
        with stdout_path.open("xb", buffering=0) as stdout, stderr_path.open("xb", buffering=0) as stderr:
            try:
                require_running()
                proc = subprocess.Popen(argv, cwd=folder, env=env, stdin=subprocess.DEVNULL,
                    stdout=stdout, stderr=stderr, shell=False, start_new_session=True, preexec_fn=child_limits)
                leader_held = True
                self.ledger.event("command_pid", {"call_id": call_id, "pid": proc.pid,
                    "process_group": proc.pid, "argv": argv, "context": context})
                while True:
                    try:
                        exited = peek_child_exit(proc.pid)
                    except ChildProcessError:
                        leader_held = False
                        raise
                    if exited:
                        group = group_observation_while_leader_held(proc.pid)
                        if group["running"] is not False:
                            reason = "descendant_group_live_or_unobserved"
                        break
                    if PENDING_SIGNAL is not None:
                        reason = "supervisor_signal_" + str(PENDING_SIGNAL)
                        break
                    if time.monotonic() >= deadline:
                        reason = "timeout"
                        break
                    if max(os.fstat(stdout.fileno()).st_size, os.fstat(stderr.fileno()).st_size) > self.bounds["local_command_output_bytes"]:
                        reason = "output_limit"
                        break
                    time.sleep(0.03)
            except BaseException as exc:
                reason = str(exc) if isinstance(exc, Stopped) else "launch_or_wait_" + type(exc).__name__
            finally:
                if proc is not None:
                    cleanup = finish_owned_child(proc, leader_held)
                    usage, returncode = cleanup["usage"], cleanup["returncode"]
                # Signal handlers only set flags, so repeated signals cannot
                # unwind this cleanup, these fsyncs, or the receipt below.
                stdout.flush()
                stderr.flush()
                os.fsync(stdout.fileno())
                os.fsync(stderr.fileno())
        stopped = cleanup["local_process_group_stopped"]
        if cleanup["errors"]:
            reason = reason or "child_cleanup_observation_error"
        if max(stdout_path.stat().st_size, stderr_path.stat().st_size) > self.bounds["local_command_output_bytes"]:
            reason = reason or "output_limit"
        state = ("succeeded" if reason is None and returncode == 0 and stopped
                 else "unknown" if not stopped else "failed")
        cost = {"wall_seconds": time.monotonic() - started,
                "cpu_user_seconds": usage.ru_utime if usage else None,
                "cpu_system_seconds": usage.ru_stime if usage else None,
                "peak_rss_bytes": usage.ru_maxrss * 1024 if usage else None,
                "scope": "fresh local process, including interpreter/import/CLI and its reaped descendants"}
        receipt = {**intent, "pid": proc.pid if proc else None, "returncode": returncode,
            "state": state, "reason": reason, "local_process_group_stopped": stopped, "cost": cost,
            "lifecycle": {k: v for k, v in cleanup.items() if k != "usage"},
            "pending_signal": PENDING_SIGNAL, "signal_handler_observations": PENDING_SIGNAL_COUNT,
            "stdout": file_record(stdout_path, self.bounds["local_command_file_bytes"]),
            "stderr": file_record(stderr_path, self.bounds["local_command_file_bytes"])}
        write_new(folder / "RECEIPT.json", canonical(receipt))
        self.receipts.append(receipt)
        self.last_receipt = receipt
        self.ledger.event("command_result", receipt)
        if PENDING_SIGNAL is not None:
            self.ledger.event("stop_signal_observed", {"call_id": call_id, "pending_signal": PENDING_SIGNAL,
                              "signal_handler_observations": PENDING_SIGNAL_COUNT,
                              "command_receipt_already_persisted": True})
        need(state == "succeeded", "command_" + state)
        require_running()
        value = parse_json(regular_bytes(stdout_path, self.bounds["local_command_output_bytes"]))
        write_new(folder / "PARSED_STDOUT.json", canonical(value))
        self.ledger.event("command_json", {"call_id": call_id, "value": value})
        require_running()
        return value, receipt


class Supervisor:
    def __init__(self, root, science_root, protocol, transport_manifest, freeze_sha, run_id, runner=None):
        self.root, self.science_root, self.protocol = root, science_root, protocol
        self.transport_manifest, self.freeze_sha, self.run_id = transport_manifest, freeze_sha, run_id
        self.started = MODULE_STARTED
        self.deadline = self.started + protocol["bounds"]["overall_wall_seconds"]
        self.ledger = Ledger(root, self.started)
        self.runner = runner or CommandRunner(root, self.ledger, protocol["bounds"], self.deadline)
        self.binding, self.current_identity, self.cloud_receipts = None, {}, []
        self.nonce = uuid.uuid4().hex
        self.original_keys = []
        self.local_python = protocol["local_python"]
        self.science = None
        self.external_deployment = None
        self.ledger.event("supervisor_started", {"run_id": run_id, "key_nonce": self.nonce,
            "transport_freeze_sha256": freeze_sha, "scientific_freeze_sha256": SCIENCE_SHA,
            "initial_deployment_included": False, "initial_deployment_receipt": "root may supply separately"})

    def sources(self):
        verify_manifest(HERE, self.freeze_sha, "TRANSPORT_SOURCE_FREEZE.json", TRANSPORT_FILES,
                        "pft.physical-ce.transport-source-freeze.v1")
        self.science = verify_manifest(self.science_root, SCIENCE_SHA, "SOURCE_FREEZE.json", SCIENCE_FILES,
                                       "pft.physical-ce.source-freeze.v1")
        return self.science

    def science_call(self, stage, script, args, context=None):
        require_running()
        self.sources()
        guard = HERE / "verified_entry.py"
        guard_args = ["--source-root", str(self.science_root), "--source-freeze-sha256", SCIENCE_SHA,
                      "--script", script, "--", *map(str, args)]
        argv = bootstrap_argv(self.local_python, guard, self.transport_manifest["files"]["verified_entry.py"], guard_args)
        bounds = self.protocol["bounds"]
        value, receipt = self.runner.run(stage, argv, context or {}, bounds["owner_wall_seconds"],
                                        bounds["owner_address_space_bytes"], bounds["owner_cpu_seconds"])
        self.sources()
        return value, receipt

    def cli_source(self):
        pins = self.protocol["runtime_bootstrap"]
        need(self.protocol["colab_cli"] == pins["wrapper"]["path"]
             and self.local_python == pins["interpreter"]["path"], "bootstrap_path_identity_mismatch")
        records = {}
        for name in ("wrapper", "interpreter", "dispatcher"):
            spec = pins[name]
            limit = 134217728 if name == "interpreter" else 262144
            record = file_record(Path(spec["path"]), limit)
            need(record["sha256"] == pin(spec["sha256"]), "installed_bootstrap_" + name + "_hash_mismatch")
            if name in ("wrapper", "interpreter"):
                need(os.access(spec["path"], os.X_OK), "bootstrap_" + name + "_not_executable")
            records[name] = record
        need(records["dispatcher"]["sha256"] == self.protocol["runtime_source_sha256"]["release_dispatcher.py"],
             "bootstrap_dispatcher_protocol_mismatch")
        return records

    def cloud_call(self, stage, tail):
        require_running()
        self.sources()
        chain = self.cli_source()
        dispatcher = chain["dispatcher"]
        logical_argv = [self.protocol["colab_cli"], self.protocol["account_alias"], "--provision-key",
                self.protocol["provision_key"], "run", *tail]
        need(tail and tail[0] in {"inspect-key", "submit", "run", "fetch"}
             and not any(str(value).split("=", 1)[0] in
                         {"--private-input-manifest", "--private-input-context"} for value in tail),
             "unregistered_colab_command_branch")
        # Resolve the exact public CLI plan without dispatching it. The fixed
        # dispatcher checks its private allowlist, ledger and every adapter
        # source. Pin the reviewed adapter semantics too, before SDK import.
        plan_started, plan_cpu = time.monotonic(), time.process_time()
        self.ledger.event("adapter_plan_intent", {"logical_cli_argv": logical_argv,
                          "original_identity": self.current_identity})
        module = types.ModuleType("_pft_verified_colab_dispatcher")
        module.__file__ = dispatcher["path"]
        sys.modules[module.__name__] = module
        try:
            raw = regular_bytes(Path(dispatcher["path"]), 262144)
            need(sha(raw) == dispatcher["sha256"], "dispatcher_changed_before_import")
            exec(compile(raw, module.__file__, "exec"), module.__dict__)
            try:
                plan = module.make_plan(logical_argv[1:])
            except module.DispatchError as exc:
                raise Stopped("adapter_plan_" + str(exc)) from None
            argv = list(plan.command)
            need(len(argv) >= 6 and argv[1:5] == ["-I", "-B", "-X", "pycache_prefix=/dev/null"]
                 and Path(argv[5]).name == "account_launcher.py"
                 and argv[6:] == logical_argv[1:], "adapter_plan_command_mismatch")
            need(os.environ.get("HOME") == plan.home, "adapter_plan_home_identity_mismatch")
            release_root = Path(argv[5]).parent
            need(plan.release == self.protocol["runtime_release"]
                 and str(release_root) == self.protocol["runtime_release_root"],
                 "adapter_plan_release_identity_mismatch")
            admitted = {name: file_record(release_root / name, 262144)
                        for name in ("account_launcher.py", "hepta_colab.py", "remote_runner.py",
                                     "resource_profiles.py", "colab_private_protocol.py")}
            need(all(item["sha256"] == self.protocol["runtime_source_sha256"][name]
                     for name, item in admitted.items()), "installed_adapter_differs_from_reviewed_contract")
            self.ledger.event("adapter_plan_verified", {"logical_cli_argv": logical_argv,
                "planned_effective_argv": argv, "executed_argv": logical_argv,
                "release": plan.release, "route_reason": plan.reason,
                "reviewed_contract_sources": admitted, "bootstrap_chain": chain,
                "wall_seconds": time.monotonic() - plan_started,
                "cpu_seconds": time.process_time() - plan_cpu,
                "scope": "read-only local dispatch plan and source admission; no provider execution"})
        finally:
            sys.modules.pop(module.__name__, None)
        bounds = self.protocol["bounds"]
        wall = bounds["cli_run_wall_seconds"] if stage.endswith("_run") else bounds["cli_metadata_wall_seconds"]
        need(self.cli_source() == chain, "bootstrap_changed_before_command")
        value, receipt = self.runner.run(stage, logical_argv,
            {**self.current_identity, "bootstrap_chain": chain, "logical_cli_argv": logical_argv,
             "planned_effective_argv": argv,
             "reviewed_contract_sources": admitted}, wall,
            bounds["cli_address_space_bytes"], int(wall))
        need(self.cli_source() == chain, "bootstrap_changed_during_command")
        need(all(file_record(Path(item["path"]), 262144) == item for item in admitted.values()),
             "adapter_contract_changed_during_command")
        return value, receipt

    def prepare(self):
        require_running()
        self.sources()
        prior = self.protocol["predecessor_failed_preparation_stop"]
        stop_raw = regular_bytes(Path(prior["stop_path"]), 32768)
        ledger_raw = regular_bytes(Path(prior["ledger_path"]), 65536)
        stderr_raw = regular_bytes(Path(prior["stderr_path"]), 32768)
        need(self.run_id != prior["run_id"] and self.root != Path(prior["stop_path"]).parent,
             "predecessor_run_or_output_reuse")
        admission = verify_failed_preparation_predecessor(stop_raw, ledger_raw, stderr_raw, prior)
        write_new(self.root / "PREDECESSOR_STOPPED.json", stop_raw)
        write_new(self.root / "PREDECESSOR_LEDGER.jsonl", ledger_raw)
        write_new(self.root / "PREDECESSOR_PREPARATION_STDERR.bin", stderr_raw)
        self.ledger.event("predecessor_failed_preparation_stop_verified", admission)
        self.ledger.event("source_admission", {"science": self.science, "transport": self.transport_manifest,
            "bootstrap_chain": self.cli_source(), "local_interpreter": file_record(Path(self.local_python), 134217728)})
        training = file_record(Path(self.protocol["training_path"]), 9389444)
        need(training["sha256"] == self.protocol["training_sha256"] and training["bytes"] == 9389444,
             "training_identity_mismatch")
        self.ledger.event("training_admission", training)
        output = self.root / "problem"
        reported, receipt = self.science_call("preparation", "prepare_problem.py",
            ["--problem", "colab_bounded", "--training", self.protocol["training_path"],
             "--source-freeze-sha256", SCIENCE_SHA, "--out", output])
        manifest_raw = regular_bytes(output / "PROBLEM.json", 1048576)
        self.problem = parse_json(manifest_raw)
        self.problem_sha = sha(manifest_raw)
        core = self.problem["context"]
        need(reported.get("problem_sha256") == self.problem_sha
             and reported.get("alpha_solution_computed") is False
             and core.get("profile") == "distinct-prefix-train64-protection32-writable16"
             and [core.get(k) for k in ("training_rows", "protection_rows", "classes", "features", "vocabulary")]
                 == [64, 32, 16, 128, 50304]
             and core.get("source_training_sha256") == self.protocol["training_sha256"]
             and core.get("calibration_loaded") is False and core.get("final_data_loaded") is False,
             "prepared_problem_scope_mismatch")
        packet_records = {}
        for owner in (0, 1):
            item = file_record(output / ("owner_%d.npz" % owner), 16777216)
            need({k: item[k] for k in ("sha256", "bytes")} == self.problem["packets"][str(owner)],
                 "prepared_packet_identity_mismatch")
            packet_records[str(owner)] = item
        preparation = parse_json(regular_bytes(output / "PREPARATION.json", 65536))
        need(preparation.get("alpha_solution_computed") is False
             and preparation.get("problem_sha256") == self.problem_sha, "preparation_receipt_mismatch")
        self.ledger.event("prepared_problem", {"problem_sha256": self.problem_sha, "packets": packet_records,
            "inner_preparation": preparation, "outer_process_cost": receipt["cost"]})
        return self.science_call("controller_init", "coordinator.py",
            ["init", "--root", self.root / "controller", "--problem", output / "PROBLEM.json",
             "--problem-sha256", self.problem_sha, "--run-id", self.run_id, "--owner0", "rog",
             "--owner1", "colab:" + self.protocol["provision_key"], "--source-freeze-sha256", SCIENCE_SHA])[0]

    def transport_records(self, folder, owner, request_raw, response_raw, source_sha, source_bytes,
                          execution_id, evidence, elapsed):
        response = parse_json(response_raw)
        need(response.get("launch_source_sha256") == source_sha
             and response.get("launch_source_bytes") == source_bytes, "owner_launch_source_mismatch")
        receipt = {"schema": "pft.physical-ce.transport.v1", "owner": owner,
            "origin": "rog" if owner == 0 else "colab:" + self.protocol["provision_key"],
            "execution_id": execution_id, "execution_state": "succeeded", "unknown_replayed": False,
            "request_sha256": sha(request_raw), "response_sha256": sha(response_raw),
            "evidence_sha256": sha(canonical(evidence)),
            "submitted_source_sha256": source_sha, "submitted_source_bytes": source_bytes,
            "application_input_bytes": len(canonical(evidence["request_call"])),
            "application_response_bytes": len(response_raw), "roundtrip_wall_seconds": elapsed}
        evidence_path, receipt_path = folder / "EVIDENCE.json", folder / "TRANSPORT.json"
        write_new(evidence_path, canonical(evidence))
        write_new(receipt_path, canonical(receipt))
        self.ledger.event("owner_verified", {"owner": owner, "request_sha256": sha(request_raw),
            "execution_id": execution_id, "response_sha256": sha(response_raw),
            "worker_cost": response["cost"], "runtime": response["runtime"], "transport": receipt})
        return evidence_path, receipt_path

    def ingest(self, index, owner, response, evidence, transport):
        return self.science_call("controller_ingest_%d" % owner, "coordinator.py",
            ["ingest", "--root", self.root / "controller", "--round", index, "--owner", owner,
             "--response", response, "--evidence", evidence, "--transport", transport,
             "--source-freeze-sha256", SCIENCE_SHA], {"round": index, "owner": owner})[0]

    def local_owner(self, folder, request_path, request_raw, index):
        started = time.monotonic()
        owner_folder = folder / "owner_0"
        owner_folder.mkdir(mode=0o700)
        response_path = owner_folder / "OWNER_RESPONSE.json"
        self.current_identity = {"round": index, "owner": 0, "request_sha256": sha(request_raw)}
        result, execution = self.science_call("rog_owner", "owner_worker.py",
            ["--packet", self.root / "problem" / "owner_0.npz", "--request", request_path,
             "--request-sha256", sha(request_raw), "--source-freeze-sha256", SCIENCE_SHA,
             "--out", response_path], self.current_identity)
        raw = regular_bytes(response_path, self.protocol["bounds"]["owner_response_bytes"])
        need(result.get("complete") is True and result.get("owner") == 0 and result.get("round") == index
             and result.get("response_sha256") == sha(raw), "local_owner_completion_mismatch")
        source = file_record(self.science_root / "owner_worker.py", 262144)
        evidence = {"request_call": {"kind": "new_local_subprocess", "argv": execution["argv"],
                     "pid": execution["pid"], "request_sha256": sha(request_raw),
                     "packet": self.problem["packets"]["0"], "source": source,
                     "verified_entry_sha256": self.transport_manifest["files"]["verified_entry.py"]},
                    "status_result": execution,
                    "read_result": {**file_record(response_path, 16384), "parsed_stdout": result}}
        evidence_path, receipt_path = self.transport_records(owner_folder, 0, request_raw, raw,
            source["sha256"], source["bytes"], "rog-pid-%d-call-%s" % (execution["pid"], execution["call_id"]),
            evidence, time.monotonic() - started)
        return self.ingest(index, 0, response_path, evidence_path, receipt_path)

    def cloud_owner(self, folder, request_path, request_raw, index):
        started = time.monotonic()
        owner_folder = folder / "owner_1"
        owner_folder.mkdir(mode=0o700)
        base_path, code_path = owner_folder / "BASE_TASK.py", owner_folder / "COLAB_TASK.py"
        built, build_receipt = self.science_call("colab_source_build", "build_colab_task.py",
            ["--owner", 1, "--packet", self.root / "problem" / "owner_1.npz", "--request", request_path,
             "--request-sha256", sha(request_raw), "--source-freeze-sha256", SCIENCE_SHA, "--out", base_path],
            {"round": index, "owner": 1})
        base = regular_bytes(base_path, 262144)
        need(built.get("source_sha256") == sha(base) and built.get("execution_performed") is False,
             "generated_source_mismatch")
        code = colab_resource_wrapper(base, self.protocol["bounds"]["colab_source_bytes"])
        write_new(code_path, code)
        wrapper = {"base_source": built, "wrapped_source_sha256": sha(code),
                   "wrapped_source_bytes": len(code), "wrapper_prefix_bytes": len(code) - len(base),
                   "address_space_bytes": 1073741824, "cpu_seconds": 120,
                   "source_build_outer_cost": build_receipt["cost"]}
        write_new(owner_folder / "WRAPPER.json", canonical(wrapper))
        key = "pft-ce-" + self.nonce + "-r%03d-o1" % index
        need(key not in self.original_keys, "round_key_reuse")
        self.original_keys.append(key)
        self.current_identity = {"round": index, "owner": 1, "request_sha256": sha(request_raw),
            "idempotency_key": key, "provision_key": self.protocol["provision_key"], "job_id": None}
        self.ledger.event("colab_round_source", {**self.current_identity, **wrapper,
            "packet": self.problem["packets"]["1"], "code_path": str(code_path)})
        absent, inspect_call = self.cloud_call("colab_inspect_key", ["inspect-key", "--key", key])
        binding = verify_absence(absent, key, self.binding)
        if self.binding is None:
            self.binding = binding
            write_new(self.root / "COLAB_BINDING.json", canonical(binding))
        self.ledger.event("colab_key_absent", {"key": key, "binding": binding, "call_id": inspect_call["call_id"]})
        submitted_raw, submit_call = self.cloud_call("colab_submit", ["submit", "--key", key,
            "--code-file", str(code_path), "--wall-seconds", "120", "--artifact", "OWNER_RESPONSE.json"])
        write_new(owner_folder / "SUBMISSION_OBSERVED.json", canonical(submitted_raw))
        # Persist a returned identity even when subsequent validation rejects it.
        self.current_identity["observed_job_id"] = submitted_raw.get("job_id")
        submitted = verify_submit(submitted_raw, binding, code,
                                  self.protocol["runtime_source_sha256"]["remote_runner.py"])
        self.current_identity.update({k: submitted[k] for k in IDENTITY_FIELDS})
        write_new(owner_folder / "ORIGINAL_JOB.json", canonical({**self.current_identity,
                                                               "submission": submitted}))
        self.ledger.event("colab_job_identity", {**self.current_identity, "submission": submitted})
        observed, run_call = self.cloud_call("colab_run", ["run", "--job-id", submitted["job_id"]])
        entry = verify_success(observed, submitted)
        self.cloud_receipts.append(observed)
        self.ledger.event("colab_success_observed", {"job": observed,
            "remote_process_wall_seconds": observed["cloud_receipt"]["finished_at"] - observed["cloud_receipt"]["started_at"],
            "remote_full_process_cpu_seconds": None,
            "cpu_missing_reason": "adapter does not expose remote process rusage"})
        response_path = owner_folder / "OWNER_RESPONSE.json"
        need(not response_path.exists(), "fetch_destination_already_exists")
        fetched, fetch_call = self.cloud_call("colab_fetch", ["fetch", "--job-id", submitted["job_id"],
            "--artifact", "OWNER_RESPONSE.json", "--destination", str(response_path)])
        raw = regular_bytes(response_path, self.protocol["bounds"]["owner_response_bytes"])
        verify_fetch(fetched, submitted, entry, response_path, raw)
        evidence = {"request_call": {"kind": "original_colab_submission", "key": key,
                        "inspect_key": absent, "submit_argv": submit_call["argv"],
                        "submit": submitted_raw, "source": wrapper, "request_sha256": sha(request_raw)},
                    "status_result": {"provider": observed, "cli_execution": run_call},
                    "read_result": {"provider": fetched, "cli_execution": fetch_call,
                                    "local_file": file_record(response_path, 16384)}}
        evidence_path, receipt_path = self.transport_records(owner_folder, 1, request_raw, raw,
            sha(code), len(code), submitted["job_id"], evidence, time.monotonic() - started)
        return self.ingest(index, 1, response_path, evidence_path, receipt_path)

    def drive(self, decision):
        for index in range(67):
            require_running()
            need(isinstance(decision, dict) and type(decision.get("complete")) is bool, "controller_state_malformed")
            if decision["complete"]:
                solution = decision.get("next")
                need(isinstance(solution, dict) and solution.get("numerical_converged") is True,
                     "controller_terminal_without_convergence")
                result = file_record(self.root / "controller" / "RESULT.json", 4194304)
                self.ledger.event("controller_complete", {"solution": solution, "result": result})
                return {"solution": solution, "scientific_result": result}
            pending = decision.get("next")
            need(isinstance(pending, dict) and pending.get("round") == index and pending.get("waiting_owner") == 0,
                 "controller_prefix_not_fresh_round")
            request_path = self.root / "controller" / ("round_%03d_request.json" % index)
            request_raw = regular_bytes(request_path, 32768)
            request = parse_json(request_raw)
            need(sha(request_raw) == pending.get("request_sha256")
                 and request.get("round") == index and request.get("run_id") == self.run_id
                 and request.get("alpha_hex") == pending.get("alpha_hex")
                 and request.get("problem_sha256") == self.problem_sha
                 and request.get("packets") == self.problem["packets"], "controller_request_mismatch")
            folder = self.root / ("round_%03d" % index)
            folder.mkdir(mode=0o700)
            write_new(folder / "REQUEST.json", request_raw)
            self.ledger.event("round_request", {"round": index, "request": request,
                "request_sha256": sha(request_raw), "request_bytes": len(request_raw)})
            local = self.local_owner(folder, request_path, request_raw, index)
            need(local.get("complete") is False and local.get("next", {}).get("round") == index
                 and local["next"].get("waiting_owner") == 1
                 and local["next"].get("request_sha256") == sha(request_raw), "controller_advanced_before_second_owner")
            decision = self.cloud_owner(folder, request_path, request_raw, index)
        raise Stopped("controller_round_bound")

    def totals(self):
        receipts = self.runner.receipts
        return {"supervisor_session_wall_seconds": time.monotonic() - self.started,
            "supervisor_cpu_seconds": time.process_time() - MODULE_CPU,
            "sum_local_command_wall_seconds": sum(r["cost"]["wall_seconds"] for r in receipts),
            "sum_local_command_cpu_seconds": sum((r["cost"]["cpu_user_seconds"] or 0)
                                                  + (r["cost"]["cpu_system_seconds"] or 0) for r in receipts),
            "local_commands": len(receipts),
            "local_command_stdout_bytes": sum(r["stdout"]["bytes"] for r in receipts),
            "local_command_stderr_bytes": sum(r["stderr"]["bytes"] for r in receipts),
            "known_successful_cloud_jobs": len(self.cloud_receipts),
            "sum_known_cloud_process_wall_seconds": sum(r["cloud_receipt"]["finished_at"] - r["cloud_receipt"]["started_at"]
                                                        for r in self.cloud_receipts),
            "full_remote_process_cpu_seconds": None, "initial_deployment_receipt": self.external_deployment,
            "initial_deployment_included": self.external_deployment is not None,
            "cost_scope_complete_for_all_cloud_process_cpu": False,
            "network_wire_bytes_measured": False,
            "scope": "ledger begins in this supervisor; root PTY startup and prior staging remain separate; do not sum overlapping wall intervals"}

    def execute(self):
        try:
            require_running()
            completion = self.drive(self.prepare())
            require_running()
            result = {"schema": "pft.physical-ce.transport-completion.v1", "status": "completed",
                "run_id": self.run_id, **completion, "cost": self.totals(),
                "science_freeze_sha256": SCIENCE_SHA, "transport_freeze_sha256": self.freeze_sha,
                "unknown_replayed": False, "new_runtime_allocated": False,
                "known_alpha_supplied": False, "decentralized_speedup_claim": False}
            self.ledger.event("session_completed", result)
            result["last_ledger_event_sha256"] = self.ledger.previous
            write_new(self.root / "COMPLETED.json", canonical(result))
            return 0
        except BaseException as exc:
            stopped = {"schema": "pft.physical-ce.transport-stop.v1", "status": "stopped",
                "run_id": self.run_id, "error_type": type(exc).__name__,
                "reason": str(exc) if isinstance(exc, Stopped) else "unexpected_exception_retained_without_retry",
                "original_identity": self.current_identity, "original_keys": self.original_keys,
                "pending_signal": PENDING_SIGNAL, "signal_handler_observations": PENDING_SIGNAL_COUNT,
                "last_command_receipt": self.runner.last_receipt,
                "cost": self.totals(), "automatic_retry": False, "automatic_cancellation": False,
                "instruction": "Inspect this original identity read-only. Do not restart this output or invent a replacement job."}
            self.ledger.event("session_stopped", stopped)
            stopped["last_ledger_event_sha256"] = self.ledger.previous
            write_new(self.root / "STOPPED.json", canonical(stopped))
            return 2


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--science-root", required=True)
    parser.add_argument("--out", required=True)
    parser.add_argument("--run-id", required=True)
    parser.add_argument("--transport-freeze-sha256", required=True)
    parser.add_argument("--initial-deployment-receipt")
    parser.add_argument("--initial-deployment-sha256")
    args = parser.parse_args()
    os.umask(0o077)
    for signum in (signal.SIGTERM, signal.SIGINT, signal.SIGHUP):
        signal.signal(signum, request_stop)
    need(re.fullmatch("[A-Za-z0-9_-]{1,80}", args.run_id), "invalid_run_id")
    root = safe_path(args.out)
    # No existing output directory can be reused, including a crashed STARTED.
    root.mkdir(mode=0o700, parents=False, exist_ok=False)
    write_new(root / "STARTED.json", canonical({"schema": "pft.physical-ce.transport-start.v1",
        "run_id": args.run_id, "pid": os.getpid(), "argv": sys.argv,
        "unix_seconds": time.time(), "source_check_complete": False,
        "transport_freeze_sha256": args.transport_freeze_sha256}))
    try:
        manifest = verify_manifest(HERE, args.transport_freeze_sha256, "TRANSPORT_SOURCE_FREEZE.json",
                                   TRANSPORT_FILES, "pft.physical-ce.transport-source-freeze.v1")
        protocol = parse_json(regular_bytes(HERE / "PROTOCOL.json", 32768))
        need(protocol["scientific_freeze_sha256"] == SCIENCE_SHA
             and Path(protocol["task_root"]) in root.parents, "unregistered_transport_output_or_science")
        supervisor = Supervisor(root, safe_path(args.science_root), protocol, manifest,
                                args.transport_freeze_sha256, args.run_id)
        if args.initial_deployment_receipt or args.initial_deployment_sha256:
            need(args.initial_deployment_receipt and args.initial_deployment_sha256, "deployment_pin_pair_required")
            raw = regular_bytes(args.initial_deployment_receipt, 4194304)
            need(sha(raw) == pin(args.initial_deployment_sha256), "deployment_receipt_hash_mismatch")
            parse_json(raw)
            write_new(root / "INITIAL_DEPLOYMENT.json", raw)
            supervisor.external_deployment = {"path": str(root / "INITIAL_DEPLOYMENT.json"), "sha256": sha(raw),
                                              "bytes": len(raw), "totals_not_automatically_combined": True}
            supervisor.ledger.event("initial_deployment_attached", supervisor.external_deployment)
        status = supervisor.execute()
    except BaseException as exc:
        if not (root / "STOPPED.json").exists():
            write_new(root / "STOPPED.json", canonical({"status": "stopped_before_execution",
                "error_type": type(exc).__name__, "reason": str(exc) if isinstance(exc, Stopped) else "startup_exception",
                "automatic_retry": False, "out": str(root)}))
        status = 2
    print(json.dumps({"status": "completed" if status == 0 else "stopped", "out": str(root)}, sort_keys=True))
    return status


if __name__ == "__main__":
    raise SystemExit(main())
