#!/usr/bin/env python3
"""One shared continuation deadline and exact predecessor terminals; no retry."""
import fcntl
import os
from pathlib import Path
import signal
import time

from validation_common_v3 import check, dump, pin, read_json, require


def epoch():
    return {"clock": "CLOCK_MONOTONIC",
            "boot_id": Path("/proc/sys/kernel/random/boot_id").read_text().strip(),
            "time_namespace": os.readlink("/proc/self/ns/time")}


def check_cancelled_attempts(request):
    records = request["phased_ordinary"]["cancelled_attempts"]
    require(len(records) == 2, "two original cancelled attempts are required")
    charged = 0
    for item in records:
        check(item["diagnosis"]["path"], item["diagnosis"])
        diagnosis = read_json(item["diagnosis"]["path"])
        require(diagnosis["status"] == "PASS_READ_ONLY" and
                diagnosis["no_observed_residual"] is True and
                diagnosis["job_id"] == item["job_id"], "cancelled-task diagnosis differs")
        prior = Path(item["evidence"])
        require(not (prior / "RESULT.json").exists(), "interrupted result was rewritten")
        require(sorted(p.name for p in prior.iterdir()) == sorted(item["files"]),
                "original interrupted file roster differs")
        for name, expected in item["files"].items():
            check(prior / name, expected)
        jobdir = Path(item["diagnosis"]["path"]).parent
        for name, expected in item["job_records"].items():
            check(jobdir / ("job-" + name), expected)
        terminal = read_json(jobdir / "job-exit.json")
        witness = read_json(jobdir / "job-exit.witness.json")
        cancel = read_json(jobdir / "job-cancel-request.json")
        require(terminal["exit_code"] == -15 and terminal["cancelled"] is True and
                terminal["timed_out"] is False and terminal["job_id"] == item["job_id"] and
                terminal["job_id"] == witness["job_id"] == cancel["job_id"] and
                terminal["launch_nonce"] == witness["launch_nonce"] == cancel["launch_nonce"] and
                witness["exit_sha256"] == item["job_records"]["exit.json"]["sha256"],
                "original cancelled terminal binding differs")
        check(item["launch_source"]["path"], item["launch_source"])
        launch = read_json(item["launch_source"]["path"])
        if item["launch_source"]["container"] == "observation":
            launch = launch["launch"]
        if "content" in launch:
            launch = __import__("json").loads(launch["content"][0]["text"])
        require(launch["job"]["id"] == item["job_id"] and
                launch["job"]["created_unix_ms"] == item["created_unix_ms"],
                "original launch/created-time binding differs")
        charge = item["terminal_unix_ms"] - item["created_unix_ms"]
        require(charge > 0 and charge == item["charged_wall_ms"] and
                terminal["at_unix_ms"] == item["terminal_unix_ms"],
                "original occupied-interval charge differs")
        charged += charge
    require(charged == request["phased_ordinary"]["prior_charged_wall_ms"],
            "prior cancellation costs were erased")
    return charged


def prior_stage(stage, args, request, go, session_pin):
    order = request["phased_ordinary"]["phases"]
    index = [row["stage"] for row in order].index(stage)
    if index == 0:
        require(go.get("predecessor") is None, "first stage cannot inherit a new execution")
        return None
    binding = go.get("predecessor")
    require(isinstance(binding, dict), "later stage requires root-pinned predecessor")
    previous = order[index - 1]
    result_path = Path(request["evidence"]) / previous["stage"] / "RESULT.json"
    require(binding["result"]["path"] == str(result_path), "wrong predecessor result path")
    check(result_path, binding["result"])
    result = read_json(result_path)
    require(result["status"] == "PASS" and result["stage"] == previous["stage"] and
            result["request_sha256"] == args.request_sha256 and
            result["session"] == session_pin and result["shared_deadline_passed"] is True,
            "previous stage did not complete this same continuation")
    require(isinstance(binding["job_id"], str) and len(binding["job_id"]) >= 10 and
            all(c in "0123456789abcdef-" for c in binding["job_id"]), "invalid original job id")
    jobdir = Path("/home/qian-qi/.local/state/hepta-runtime-mac-worker/jobs") / binding["job_id"]
    originals = {}
    for name in ("request.json", "started.json", "exit.json", "exit.witness.json"):
        expected = binding["runtime"][name]
        require(expected["path"] == str(jobdir / name), "wrong predecessor runtime path")
        check(jobdir / name, expected)
        originals[name] = read_json(jobdir / name)
    terminal, witness = originals["exit.json"], originals["exit.witness.json"]
    started, runtime = originals["started.json"], originals["request.json"]
    require(terminal["job_id"] == started["job_id"] == runtime["job_id"] ==
            witness["job_id"] == binding["job_id"] and
            terminal["launch_nonce"] == started["launch_nonce"] == runtime["launch_nonce"] ==
            witness["launch_nonce"] and witness["exit_sha256"] == binding["runtime"]["exit.json"]["sha256"],
            "predecessor runtime identities differ")
    require(terminal["exit_code"] == 0 and terminal["cancelled"] is False and
            terminal["timed_out"] is False and terminal["output_complete"] is True and
            terminal["output_durable"] is True and
            runtime["request_digest"] == binding["runtime_request_digest"] and
            runtime["executable"] == "/usr/bin/python3" and
            runtime["args"] == result["actual_argv"] and
            runtime["cwd"] == request["task_root"] and
            started["invocation_id"] == result["invocation_id"],
            "predecessor outer execution is not a confirmed matching success")
    artifacts_path = result_path.parent / "STAGE_ARTIFACTS.json"
    check(artifacts_path, result["stage_artifacts"])
    for name, expected in read_json(artifacts_path).items():
        check(result_path.parent / name, expected)
    return {"stage": previous["stage"], "result": binding["result"],
            "job_id": binding["job_id"], "runtime_request_digest": binding["runtime_request_digest"],
            "runtime": binding["runtime"], "chain": result.get("completed_stage_chain", [])}


class SharedDeadline:
    def __init__(self, folder, stage, args, request, origin_ns):
        self.folder, self.stage, self.request = Path(folder), stage, request
        self.plan = request["phased_ordinary"]
        self.lock = None
        self.session = self.session_pin = None
        self.origin_ns, self.args = origin_ns, args

    def __enter__(self):
        self.owner_pid, self.owner_pgid = os.getpid(), os.getpgrp()
        require(self.owner_pid == self.owner_pgid and
                signal.getsignal(signal.SIGTERM) == signal.SIG_DFL,
                "deadline requires the original managed child process group")
        self.lock = open(self.plan["lock_path"], "a+b")
        fcntl.flock(self.lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        old_charge = check_cancelled_attempts(self.request)
        require(self.plan["total_wall_budget_ms"] == 7200000 and
                self.plan["remaining_wall_budget_ms"] == 7200000 - old_charge > 0,
                "continuation budget changed")
        path = Path(self.plan["session_path"])
        first = self.plan["phases"][0]["stage"]
        if self.stage == first:
            require(not path.exists(), "first continuation is single-use")
            dump(path, {"request_sha256": self.args.request_sha256,
                "composition_manifest": self.request["composition_manifest"],
                "clock_epoch": epoch(), "start_monotonic_ns": self.origin_ns,
                "deadline_monotonic_ns": self.origin_ns + self.plan["remaining_wall_budget_ms"] * 1000000,
                "original_cancelled_charge_ms": old_charge,
                "remaining_wall_budget_ms": self.plan["remaining_wall_budget_ms"],
                "total_wall_budget_ms": 7200000, "includes_interstage_waiting": True,
                "start_observed_unix_ns": time.time_ns(), "first_stage": first})
        self.session, self.session_pin = read_json(path), pin(path)
        require(self.session["request_sha256"] == self.args.request_sha256 and
                self.session["composition_manifest"] == self.request["composition_manifest"] and
                self.session["clock_epoch"] == epoch() and
                self.session["original_cancelled_charge_ms"] == old_charge and
                self.session["deadline_monotonic_ns"] == self.session["start_monotonic_ns"] +
                    self.plan["remaining_wall_budget_ms"] * 1000000,
                "shared deadline/session differs")
        self.check()
        self.previous_handler = signal.signal(signal.SIGALRM, self.expired)
        self.arm()
        return self

    def arm(self):
        remaining = self.session["deadline_monotonic_ns"] - time.monotonic_ns()
        signal.setitimer(signal.ITIMER_REAL, max(0.000001, (remaining // 1000) / 1000000))

    def check(self):
        now = time.monotonic_ns()
        require(self.session["clock_epoch"] == epoch() and
                self.session["start_monotonic_ns"] <= now < self.session["deadline_monotonic_ns"],
                "original shared continuation deadline expired")
        return {"observed_monotonic_ns": now,
                "charged_total_ns": self.session["original_cancelled_charge_ms"] * 1000000 +
                    now - self.session["start_monotonic_ns"],
                "deadline_monotonic_ns": self.session["deadline_monotonic_ns"]}

    def expired(self, signum, frame):
        if time.monotonic_ns() < self.session["deadline_monotonic_ns"]:
            self.arm()
            return
        try:
            dump(self.folder / "SHARED_DEADLINE_EXPIRED.json", {
                "status": "EXPIRED", "stage": self.stage, "session": self.session_pin,
                "original_deadline_monotonic_ns": self.session["deadline_monotonic_ns"],
                "observed_monotonic_ns": time.monotonic_ns(),
                "outcome": "stop work; any unfinished command remains unconfirmed",
                "automatic_retry": False})
        finally:
            # Only the current process's own managed group, never a saved foreign PID.
            os.killpg(self.owner_pgid, signal.SIGTERM)

    def __exit__(self, typ, value, tb):
        signal.setitimer(signal.ITIMER_REAL, 0)
        if hasattr(self, "previous_handler"):
            signal.signal(signal.SIGALRM, self.previous_handler)
        if self.lock is not None:
            self.lock.close()
        return False
