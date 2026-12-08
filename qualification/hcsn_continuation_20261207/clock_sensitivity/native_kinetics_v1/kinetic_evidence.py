"""Create-only per-stage evidence, including partial numerical returns and costs."""
import contextlib
import hashlib
import json
from pathlib import Path
import time

import numpy as np

from step_journal import StepJournal, encode, sync_directory, write_new


def empty_journal_cost():
    return {k: 0 for k in ("journal_bytes_written", "journal_files_written", "journal_write_seconds",
        "journal_encode_seconds", "journal_raw_array_bytes", "journal_readback_bytes",
        "journal_readback_files", "journal_readback_seconds", "journal_completed_checkpoints")}


def captured(capture):
    arrays, data = {}, {}
    for name, value in capture.items():
        if isinstance(value, np.ndarray):
            arrays[name] = value
        elif type(value) is bytes:
            arrays["raw_bytes__" + name] = np.frombuffer(value, dtype=np.uint8)
        else:
            data[name] = value
    return arrays, data


class Evidence:
    def __init__(self, output, costs):
        self.output, self.costs = Path(output), costs
        self.output.mkdir(parents=True, exist_ok=False)
        self.owned = True
        self.stages = []
        self.active_capture, self.active_record = {}, {}

    @contextlib.contextmanager
    def stage(self, label, intent):
        index = len(self.stages)
        journal = StepJournal(self.output / f"{index:03d}-{label}", intent, self.costs["journal"])
        record = {"index": index, "label": label, "status": "RUNNING", "intent": intent}
        capture = {}
        self.active_capture, self.active_record = capture, record
        began, cpu = time.perf_counter(), time.process_time()
        failure = None
        try:
            yield record, capture, journal.path
            record["status"] = "RETURNED"
        except BaseException as error:
            failure = error
            record.update(status="FAILED", error_type=type(error).__name__, error=str(error))
        finally:
            record["computation_wall_seconds"] = time.perf_counter() - began
            record["computation_cpu_seconds"] = time.process_time() - cpu
            record["costs_before_persistence"] = json.loads(json.dumps(self.costs))
            arrays, extra = captured(capture)
            record["captured_metadata"] = extra
            receipt = journal.seal(record, arrays)
            self.stages.append({"record": record, "receipt": receipt})
            write_new(journal.path / "POST.json", encode({"receipt": receipt, "costs": self.costs}), self.costs["journal"])
            sync_directory(journal.path)
            self.active_capture, self.active_record = {}, {}
        if failure is not None:
            raise failure

    def write(self, name, value):
        raw = encode(value)
        write_new(self.output / name, raw, self.costs["journal"])
        actual = (self.output / name).read_bytes()
        self.costs["journal"]["journal_readback_bytes"] += len(actual)
        self.costs["journal"]["journal_readback_files"] += 1
        if actual != raw:
            raise OSError("create-only result readback differs")
        return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}

    def preserve_failure(self, error):
        # Only an object whose own mkdir succeeded can call this method.
        record = {"schema": "hepta.kinetic-run-failure.v1", "error": repr(error),
            "completed_stages": self.stages, "costs": self.costs,
            "active_record": self.active_record, "status": "HOLD", "retry": False}
        print(encode(record).decode(), flush=True)
        self.write("FAILURE.json", record)
        arrays, extra = captured(self.active_capture)
        if arrays or extra:
            partial = StepJournal(self.output / "PARTIAL-ACTIVE", {"failure": repr(error)}, self.costs["journal"])
            partial.seal({"partial": True, "captured_metadata": extra, "costs": self.costs}, arrays)
