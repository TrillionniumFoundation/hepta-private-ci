"""One attempt on the existing v3 binding; never provision, replay, or run a model."""
import argparse
import os
from pathlib import Path
import resource
import signal
import sys
import time

import column_admission as admission
from column_cloud import Cloud
import column_wire as wire
import qualified_v7_supervise as qualified


class Supervisor:
    def __init__(self, context, protocol):
        self.context, self.protocol = context, protocol
        self.source_root, self.root = Path(context["source_root"]), Path(protocol["output"])
        self.freeze_sha = context["freeze_sha256"]
        self.started, self.cpu_started = context["started"], context["cpu_started"]
        self.deadline = self.started + protocol["bounds"]["overall_wall_seconds"]
        self.ledger = qualified.Ledger(self.root, self.started, self.cpu_started)
        core = qualified.CommandRunner(self.root, self.ledger, protocol["bounds"], self.deadline)
        self.runner = admission.BudgetedRunner(core, self.root, protocol["bounds"]["new_local_output_bytes"])
        self.cloud = Cloud(self.root, self.source_root, protocol, self.freeze_sha,
                           self.ledger, self.runner, self.local_call)
        self.completed_owners, self.result = [], None

    def sources(self):
        return admission.sources(self.source_root, self.freeze_sha)

    def local_call(self, stage, script, args):
        qualified.require_running()
        manifest = self.sources()
        interpreter = self.protocol["runtime_bootstrap"]["interpreter"]
        observed = qualified.file_record(Path(interpreter["path"]), 134217728)
        wire.need(observed["sha256"] == interpreter["sha256"], "local_interpreter_changed")
        guard = self.source_root / "verified_column_entry.py"
        argv = qualified.bootstrap_argv(self.protocol["local_python"], guard,
            manifest["files"]["verified_column_entry.py"], ["--source-root", str(self.source_root),
            "--source-freeze-sha256", self.freeze_sha, "--script", script, "--", *args])
        bounds = self.protocol["bounds"]
        value, receipt = self.runner.run(stage, argv,
            {"source_freeze_sha256": self.freeze_sha, "script": script, "interpreter": observed},
            bounds["owner_wall_seconds"], bounds["owner_address_space_bytes"], bounds["owner_cpu_seconds"])
        self.sources()
        wire.need(qualified.file_record(Path(interpreter["path"]), 134217728) == observed,
                  "interpreter_changed_during_command")
        return value, receipt

    def coordinate(self, operation, **payload):
        request = wire.write_json(self.root / ("COORDINATOR_REQUEST_" + operation + ".json"),
            {"run_id": self.protocol["run_id"], "operation": operation, **payload})
        value, _ = self.local_call("coordinate_" + operation, "column_coordinate.py",
            ["--request", request["path"], "--request-sha256", request["sha256"]])
        wire.need(value.get("complete") is True and value.get("operation") == operation,
                  "coordinator_receipt_identity")
        wire.pinned(Path(value["result"]["path"]), value["result"])
        self.ledger.event("column_coordinator_completed", value)
        return value

    def local_owner(self, phase, packet, request):
        response_path = self.root / ("RESPONSE_" + phase + "_0.json")
        packet_value = wire.parse(wire.pinned(Path(packet["path"]), packet))
        request_value = wire.parse(wire.pinned(Path(request["path"]), request))
        wire.need(request_value["phase"] == phase and request_value["owner_id"] == 0,
                  "local_owner_phase_identity")
        value, receipt = self.local_call(phase + "_owner_rog", "column_worker.py",
            ["--packet", packet["path"], "--request", request["path"], "--request-sha256", request["sha256"],
             "--output", str(response_path)])
        wire.need(value.get("complete") is True and value["response"]["path"] == str(response_path),
                  "local_owner_artifact_identity")
        response = wire.parse(wire.pinned(response_path, value["response"], 16384))
        wire.response_identity(response, request_value, packet_value, self.freeze_sha)
        completion = {"schema": "pft.parameter-column.owner-completion.v1", "owner_id": 0, "phase": phase,
            "physical_origin": self.protocol["physical_origins"][0], "packet": packet, "request": request,
            "response": value["response"], "transport_verified": True,
            "qualified_command_call": receipt["call_id"], "process_stopped": receipt["local_process_group_stopped"]}
        self.completed_owners.append({"owner_id": 0, "phase": phase})
        return wire.write_json(self.root / ("COMPLETION_" + phase + "_0.json"), completion)

    def pipeline(self):
        self.ledger.event("column_supervisor_started", {"schema": "pft.parameter-column.start.v1",
            "run_id": self.protocol["run_id"], "source_freeze_sha256": self.freeze_sha,
            "qualified_runner_source_sha256": self.protocol["qualified_runner_sha256"],
            "existing_resource_only": True, "provider_management_allowed": False})
        verified = admission.predecessor(self.protocol)
        wire.write_json(self.root / "PREDECESSOR_ADMISSION.json", verified)
        self.ledger.event("column_predecessor_verified", verified)
        self.cloud.cli_source()
        self.cloud.inspect("gram")
        prepared_receipt = self.coordinate("prepare")
        prepared_spec = prepared_receipt["result"]
        prepared = wire.parse(wire.pinned(Path(prepared_spec["path"]), prepared_spec))
        gram = []
        for owner in (0, 1):
            entry = prepared["owners"][owner]
            if owner == 0:
                gram.append(self.local_owner("gram", entry["packet"], entry["gram_request"]))
            else:
                gram.append(self.cloud.run("gram", entry["packet"], entry["gram_request"]))
                self.completed_owners.append({"owner_id": 1, "phase": "gram"})
        solved_receipt = self.coordinate("solve", prepared=prepared_spec, owners=gram)
        wire.need(solved_receipt["numerical_accepted"] is True, "registered_Gram_gate_or_single_solve_failed")
        solved_spec = solved_receipt["result"]
        solved = wire.parse(wire.pinned(Path(solved_spec["path"]), solved_spec))
        updates = [self.local_owner("update", prepared["owners"][0]["packet"], solved["update_requests"][0])]
        self.cloud.inspect("update")
        updates.append(self.cloud.run("update", prepared["owners"][1]["packet"], solved["update_requests"][1]))
        self.completed_owners.append({"owner_id": 1, "phase": "update"})
        final = self.coordinate("finalize", prepared=prepared_spec, solved=solved_spec, owners=updates)
        self.result = final["result"]
        self.sources()
        qualified.require_running()
        return wire.parse(wire.pinned(Path(self.result["path"]), self.result))

    def cost(self):
        receipts = self.runner.receipts
        return {"supervisor_session_wall_seconds": time.monotonic() - self.started,
            "supervisor_cpu_seconds": time.process_time() - self.cpu_started,
            "local_commands": len(receipts),
            "sum_local_command_wall_seconds": sum(r["cost"]["wall_seconds"] for r in receipts),
            "sum_known_local_command_cpu_seconds": sum(
                (r["cost"]["cpu_user_seconds"] or 0) + (r["cost"]["cpu_system_seconds"] or 0) for r in receipts),
            "local_command_stdout_bytes": sum(r["stdout"]["bytes"] for r in receipts),
            "local_command_stderr_bytes": sum(r["stderr"]["bytes"] for r in receipts),
            "verified_successful_cloud_jobs": len(self.cloud.cloud_receipts),
            "sum_known_cloud_process_wall_seconds": sum(r["finished_at"] - r["started_at"] for r in self.cloud.cloud_receipts),
            "full_cloud_process_cpu_seconds": None, "all_cloud_cpu_cost_known": False,
            "built_cloud_task_bytes": sum(p.stat().st_size for p in self.root.glob("CLOUD_TASK_*.py")),
            "output_bytes_before_terminal": admission.tree_bytes(self.root),
            "source_admission_and_import_in_session": True, "nested_wall_times_must_not_be_added": True,
            "tcp_bytes_measured": False, "prior_feature_generation_billed_in_protected_run": True,
            "prior_resource_create_bind_and_root_staging_cost_are_separate": True}

    def execute(self):
        try:
            value = self.pipeline()
            terminal = {"schema": "pft.parameter-column.completion.v1", "status": "completed",
                "protocol_completed": True, "interop_passed": value["interop_passed"], "result": self.result}
            name, code = "COMPLETED.json", 0 if value["interop_passed"] else 2
        except BaseException as error:
            terminal = {"schema": "pft.parameter-column.stop.v1", "status": "stopped",
                "protocol_completed": False, "interop_passed": False,
                "error_type": type(error).__name__, "reason": str(error)}
            name, code = "STOPPED.json", 2
        terminal.update(run_id=self.protocol["run_id"], source_freeze_sha256=self.freeze_sha,
            current_original_identity=self.cloud.current_identity, verified_submitted_jobs=self.cloud.jobs,
            completed_owner_phases=self.completed_owners, cost=self.cost(),
            pending_signal=qualified.PENDING_SIGNAL, signal_observations=qualified.PENDING_SIGNAL_COUNT,
            automatic_replay=False, resource_management_performed=False,
            new_model_forward_calls=0, new_model_mutations=0, speedup_claim=False,
            last_ledger_event_sha256=self.ledger.previous)
        wire.write_json(self.root / name, terminal)
        self.ledger.event("column_terminal", terminal)
        wire.need(admission.tree_bytes(self.root) <= self.protocol["bounds"]["new_local_output_bytes"],
                  "terminal_output_budget")
        print(wire.canonical(terminal).decode(), end="")
        return code


def main(argv=None):
    parser = argparse.ArgumentParser()
    parser.parse_args(argv)
    context = sys._pft_column_source_admission
    source_root = Path(context["source_root"])
    protocol = context["execution_protocol"]
    wire.need(context["manifest"]["files"]["PROTOCOL.json"] == protocol["design_protocol_sha256"]
              and context["manifest"]["files"]["qualified_v7_supervise.py"] == protocol["qualified_runner_sha256"],
              "registered_design_or_qualified_runner_identity")
    wire.need(str(source_root) == protocol["source_root"], "registered_bundle_path")
    root = wire.safe(protocol["output"])
    wire.need(not root.exists(), "one_attempt_output_already_exists")
    for key in qualified.THREADS:
        os.environ[key] = "1"
    resource.setrlimit(resource.RLIMIT_AS, (2147483648, 2147483648))
    resource.setrlimit(resource.RLIMIT_CPU, (900, 900))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    os.umask(0o077)
    for sig in (signal.SIGTERM, signal.SIGINT, signal.SIGHUP):
        signal.signal(sig, qualified.request_stop)
    root.mkdir(mode=0o700)
    wire.fsync_directory(root.parent)
    return Supervisor(context, protocol).execute()
