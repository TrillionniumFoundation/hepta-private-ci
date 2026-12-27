"""Two fixed keys, original CLI, reviewed v7 validators; no management/replay."""
from pathlib import Path
import time

import column_admission as admission
import column_wire as wire
import qualified_v7_supervise as qualified


class Cloud:
    cli_source = qualified.Supervisor.cli_source
    cloud_call = qualified.Supervisor.cloud_call

    def __init__(self, root, source_root, protocol, freeze_sha, ledger, runner, local_call):
        self.root, self.source_root, self.protocol = root, source_root, protocol
        self.freeze_sha, self.ledger, self.runner, self.local_call = freeze_sha, ledger, runner, local_call
        self.local_python = protocol["local_python"]
        self.current_identity, self.inspections, self.jobs, self.cloud_receipts = {}, {}, [], []

    def sources(self):
        return admission.sources(self.source_root, self.freeze_sha)

    def inspect(self, phase):
        wire.need(phase in ("gram", "update") and phase not in self.inspections, "phase_inspection_replay")
        key = self.protocol["cloud_job_keys"][phase]
        self.current_identity = {"phase": phase, "key": key, "job_id": None,
            "binding": self.protocol["registered_binding"], "state": "before_inspection"}
        self.ledger.event("column_original_cloud_identity", self.current_identity)
        # Reserve the phase before calling: an unknown inspection is never replayed.
        self.inspections[phase] = {"attempted": True, "verified": False}
        observed, receipt = self.cloud_call(phase + "_colab_inspect_key", ["inspect-key", "--key", key])
        binding = qualified.verify_absence(observed, key, self.protocol["registered_binding"])
        record = wire.write_json(self.root / ("ABSENCE_" + phase + ".json"), observed)
        self.inspections[phase] = {"attempted": True, "verified": True, "used": False,
            "binding": binding, "checked_at": time.monotonic(), "record": record,
            "call_id": receipt["call_id"]}
        self.current_identity.update(state="fresh_absence_verified")

    def preserve_submit_observation(self, phase):
        receipt = self.runner.last_receipt
        if receipt and receipt.get("stage") == phase + "_colab_submit":
            try:
                raw = wire.pinned(Path(receipt["stdout"]["path"]), receipt["stdout"])
                observed = wire.parse(raw)
                spec = wire.write_json(self.root / ("UNVALIDATED_SUBMIT_" + phase + ".json"), observed)
                self.current_identity.update(unvalidated_submit=spec, observed_job_id=observed.get("job_id"))
            except Exception as error:
                self.current_identity["submit_observation_error"] = type(error).__name__ + ": " + str(error)

    def run(self, phase, packet, request):
        check = self.inspections[phase]
        wire.need(check["verified"] and not check["used"], "cloud_phase_not_fresh_or_replayed")
        base = self.root / ("CLOUD_BASE_" + phase + ".py")
        built, _ = self.local_call(phase + "_build_cloud", "build_column_task.py",
            ["--packet", packet["path"], "--request", request["path"], "--request-sha256", request["sha256"],
             "--output", str(base)])
        base_raw = wire.pinned(base, built["base_code"], 262144)
        code = qualified.colab_resource_wrapper(base_raw, self.protocol["bounds"]["colab_source_bytes"])
        code_spec = wire.write_new(self.root / ("CLOUD_TASK_" + phase + ".py"), code, 262144)
        wire.need(time.monotonic() - check["checked_at"] <= self.protocol["maximum_absence_age_seconds"],
                  "fresh_absence_expired_no_reinspection")
        check["used"] = True
        key, binding = self.protocol["cloud_job_keys"][phase], check["binding"]
        self.current_identity.update(state="before_single_submit", source=code_spec,
            expected_payload_sha256=qualified.expected_payload(binding, code,
                self.protocol["runtime_source_sha256"]["remote_runner.py"]))
        self.ledger.event("column_submit_once_intent", self.current_identity)
        try:
            observed, submitted_receipt = self.cloud_call(phase + "_colab_submit",
                ["submit", "--key", key, "--code-file", code_spec["path"],
                 "--wall-seconds", "120", "--artifact", "OWNER_RESPONSE.json"])
        except BaseException:
            self.preserve_submit_observation(phase)
            raise
        observed_spec = wire.write_json(self.root / ("SUBMISSION_" + phase + ".json"), observed)
        self.current_identity.update(observed_submission=observed_spec, observed_job_id=observed.get("job_id"))
        submitted = qualified.verify_submit(observed, binding, code,
            self.protocol["runtime_source_sha256"]["remote_runner.py"])
        self.current_identity.update(submitted, state="queued_identity_verified")
        self.jobs.append({"phase": phase, "key": key, **submitted})
        self.ledger.event("column_submitted_identity", self.current_identity)
        observed, run_receipt = self.cloud_call(phase + "_colab_run", ["run", "--job-id", submitted["job_id"]])
        run_spec = wire.write_json(self.root / ("CLOUD_RUN_" + phase + ".json"), observed)
        entry = qualified.verify_success(observed, submitted, self.protocol["bounds"]["owner_response_bytes"])
        self.cloud_receipts.append(observed["cloud_receipt"])
        self.current_identity.update(state="fresh_success_and_remote_stop_verified", cloud_run=run_spec)
        destination = self.root / ("RESPONSE_" + phase + "_1.json")
        fetched, fetch_receipt = self.cloud_call(phase + "_colab_fetch", ["fetch", "--job-id", submitted["job_id"],
            "--artifact", "OWNER_RESPONSE.json", "--destination", str(destination)])
        raw = wire.read(destination, self.protocol["bounds"]["owner_response_bytes"])
        qualified.verify_fetch(fetched, submitted, entry, destination, raw)
        response = wire.record(destination, 16384)
        completion = {"schema": "pft.parameter-column.owner-completion.v1", "owner_id": 1, "phase": phase,
            "physical_origin": self.protocol["physical_origins"][1], "packet": packet, "request": request,
            "response": response, "cloud_key": key, "binding": binding, "submitted_identity": submitted,
            "source": code_spec, "transport_verified": True,
            "qualified_command_calls": [submitted_receipt["call_id"], run_receipt["call_id"], fetch_receipt["call_id"]],
            "absence": check["record"], "cloud_run": run_spec, "fetched": fetched}
        self.current_identity.update(state="response_bytes_verified")
        return wire.write_json(self.root / ("COMPLETION_" + phase + "_1.json"), completion)
