"""One durable research operation; new events never inherit the old V1 profile."""
import argparse
import json
import os
from pathlib import Path
import re
import sys
import time

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "typed_backend"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from capsule_types import canonical, file_digest
from capsule_worker import durable_create
from event_backend import EventContinuationBackend, adapter_pins
from event_stream import EventStreamV1


def run(args):
    began = time.perf_counter()
    if file_digest(args.request) != args.request_sha256:
        raise ValueError("event_external_request_integrity")
    request = json.loads(args.request.read_text())
    if (request["schema"] != "hepta.event-backend-request.v1" or
            re.fullmatch(r"[A-Za-z0-9_.:-]{1,128}", request["operation_id"]) is None or
            request["adapter_sources"] != adapter_pins()):
        raise ValueError("event_request_or_source_identity")
    binding = {"request_sha256": args.request_sha256, "request": request}
    try:
        args.output.mkdir(parents=True, exist_ok=False)
    except FileExistsError:
        if json.loads((args.output / "REQUEST.json").read_text()) != binding:
            raise ValueError("event_operation_conflict")
        if not (args.output / "RESULT.json").exists():
            print(canonical({"status": "UNKNOWN", "dispatch": "READBACK_ONLY"}))
            return
        result = json.loads((args.output / "RESULT.json").read_text())
        if result["request_sha256"] != args.request_sha256:
            raise ValueError("event_result_request_identity")
        print(canonical(result))
        return
    durable_create(args.output / "REQUEST.json", binding)
    backend = EventContinuationBackend()
    try:
        cp = request["checkpoint"]
        inputs = request["input"]
        stream = EventStreamV1.from_bytes(Path(inputs["path"]).read_bytes(), inputs["sha256"])
        if cp["kind"] == "origin":
            backend.restore_origin(request["source_root"], cp["folder"], cp["anchor_path"], cp["identity"],
                                   cp["original_events_path"], cp["episode"], tuple(cp["members"]))
        elif cp["kind"] == "event":
            backend.restore_event(request["source_root"], cp["folder"], cp["anchor_path"], cp["identity"])
        else:
            raise ValueError("event_checkpoint_kind")
        if request["from_time_ns"] != backend.backend.time_ns:
            raise ValueError("event_request_start_clock")
        if request["operation"] == "advance":
            backend.advance(stream, request["to_time_ns"])
        elif request["operation"] != "read" or request["to_time_ns"] != backend.backend.time_ns:
            raise ValueError("event_operation_clock")
        next_checkpoint = backend.save(args.output, stream)
        readout = backend.read(args.output)
        result = {"status": "COMPLETED", "checkpoint": next_checkpoint, "readout": readout,
                  "physical_time_ns": backend.backend.time_ns}
    except Exception as error:
        result = {"status": "REJECTED", "error_type": type(error).__name__, "reason": str(error)}
    cost = backend.cost()
    result.update(schema="hepta.event-backend-result.v1", operation_id=request["operation_id"],
                  request_sha256=args.request_sha256, anchor_posture="UNANCHORED", authority="DENY_ALL",
                  cost=cost, pid=os.getpid(), seconds=time.perf_counter() - began,
                  numerical_work_started=cost["kernel_attempts"] > 0)
    durable_create(args.output / "RESULT.json", result)
    print(canonical(result))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--request", required=True, type=Path)
    parser.add_argument("--request-sha256", required=True)
    parser.add_argument("--output", required=True, type=Path)
    run(parser.parse_args())
