"""Forensic experiment evidence; this is not transactional model-state recovery."""
from dataclasses import asdict
import hashlib
import json
from pathlib import Path
import time


def bounded_metadata_json(value):
    """Timing metadata is JSON text, never a Python float in the tensor codec."""
    encoded = json.dumps(value,sort_keys=True,separators=(",",":"),allow_nan=False)
    if len(encoded.encode("utf-8")) > 65536:
        raise ValueError("forensic metadata JSON exceeds 65536 bytes")
    return encoded


class RunEvidence:
    def __init__(self, public_directory):
        self.public = Path(public_directory)
        self.attempts = []
        self.journal = self.public/"PROGRESS.jsonl"
        with self.journal.open("x"):
            pass

    def _event(self, event, **fields):
        row = dict(event=event,monotonic_seconds=time.perf_counter(),**fields)
        with self.journal.open("a") as stream:
            stream.write(json.dumps(row,sort_keys=True,allow_nan=False)+"\n")
            stream.flush()

    def begin(self, execution):
        if any(row["execution"].run_id == execution.run_id for row in self.attempts):
            raise ValueError("execution evidence identity reused")
        item = dict(execution=execution,report=None,validation=None,snapshot=None,snapshot_attempted=False)
        self.attempts.append(item)
        self._event("run_registered",run_id=execution.run_id)
        return item

    def preserve(self, item):
        """Exactly one save attempt; an I/O failure is retained, never called success."""
        if item["snapshot_attempted"]:
            return
        item["snapshot_attempted"] = True
        execution = item["execution"]
        target = execution.private/"STATE_AND_OUTPUTS.pt"
        try:
            from qualification_helpers import private_torch_save
            private_torch_save(target,dict(schema="hepta.control-forensic-state.v2",
                resumable_authority=False,run_id=execution.run_id,
                controller_state=execution.control_state,controller_frontier=asdict(execution.frontier),
                controller_pending_ticket=None if execution.pending is None else asdict(execution.pending),
                model_payloads={kind:process.payload for kind,process in execution.processes.items()},
                model_frontiers={kind:asdict(process.frontier) for kind,process in execution.processes.items()},
                model_physical_history_json=bounded_metadata_json(
                    {kind:process.physical_history for kind,process in execution.processes.items()}),
                emissions=execution.emissions))
            raw = target.read_bytes()
            item["snapshot"] = dict(file=target.name,bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest(),
                                    complete_write_returned=True,transactional_crash_recovery=False)
        except Exception as error:
            item["snapshot_error"] = dict(type=type(error).__name__,message=str(error)[:512],
                file_exists=target.exists(),existing_bytes=target.stat().st_size if target.exists() else 0,
                complete_write_returned=False)
            raise
        self._event("private_state_and_emission_saved",run_id=execution.run_id,identity=item["snapshot"])

    def returned(self, item, report):
        item["report"] = report
        # Save before any cost, reference, failure-fixture or quality assertion.
        self.preserve(item)
        self._event("run_returned",run_id=item["execution"].run_id,passed=report["passed"])

    def validated(self, item, validation):
        item["validation"] = validation
        self._event("run_validation_recorded",run_id=item["execution"].run_id,passed=validation["passed"])

    def preserve_pending(self):
        errors = []
        for item in self.attempts:
            if not item["snapshot_attempted"]:
                try:
                    self.preserve(item)
                except Exception as error:
                    errors.append(dict(run_id=item["execution"].run_id,type=type(error).__name__,message=str(error)[:512]))
        return errors

    def summary(self):
        return [dict(run_id=item["execution"].run_id,policy=item["execution"].policy,
            mac_budget=item["execution"].budget,execution_returned=item["report"] is not None,
            execution_passed=None if item["report"] is None else item["report"]["passed"],
            validation=item["validation"],private_snapshot=item["snapshot"],
            snapshot_error=item.get("snapshot_error"),controller_phase=item["execution"].control_state["phase"],
            completed_slots=len(item["execution"].slots),
            known_actual_model_phases={kind:process.payload["phase"] for kind,process in item["execution"].processes.items()})
            for item in self.attempts]
