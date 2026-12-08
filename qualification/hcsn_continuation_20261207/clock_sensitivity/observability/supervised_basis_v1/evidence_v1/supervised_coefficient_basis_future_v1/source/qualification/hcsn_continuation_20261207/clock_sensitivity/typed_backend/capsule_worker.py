"""Linux research worker: one request per process, unresolved work is readback-only."""
import argparse
import json
import os
from pathlib import Path
import re
import sys
import time

sys.path.insert(0, str(Path(__file__).resolve().parent))
from capsule_types import Operation, canonical, file_digest


def durable_create(path, value):
    raw = (canonical(value) + "\n").encode()
    path = Path(path)
    temporary = path.with_suffix(path.suffix + ".pending")
    with temporary.open("xb") as stream:
        if stream.write(raw) != len(raw):
            raise OSError("incomplete_record_write")
        stream.flush()
        os.fsync(stream.fileno())
    os.link(temporary, path)
    temporary.unlink()
    descriptor = os.open(path.parent, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(descriptor)
    finally:
        os.close(descriptor)


def run(args):
    began = time.perf_counter()
    if file_digest(args.request) != args.request_sha256:
        raise ValueError("external_request_integrity")
    request = json.loads(args.request.read_text())
    if request["schema"] != "hepta.population-backend-request.v1":
        raise ValueError("request_schema")
    if not re.fullmatch(r"[A-Za-z0-9_.:-]{1,128}", request["operation_id"]):
        raise ValueError("operation_identity")
    # The caller's digest establishes request integrity, never current-source authority.
    own_root = Path(__file__).resolve().parent
    if set(request["adapter_sources"]) != {"capsule_types.py", "capsule_backend.py", "capsule_worker.py"}:
        raise ValueError("complete_adapter_source_pins_required")
    for name, sha in request["adapter_sources"].items():
        if file_digest(own_root / name) != sha:
            raise ValueError("adapter_source_changed:" + name)
    try:
        args.output.mkdir(parents=True, exist_ok=False)
    except FileExistsError:
        prior = json.loads((args.output / "REQUEST.json").read_text())
        if prior != {"request_sha256": args.request_sha256, "request": request}:
            raise ValueError("operation_conflict")
        if not (args.output / "RESULT.json").exists():
            print(canonical({"status": "UNKNOWN", "dispatch": "READBACK_ONLY"}))
            return
        result = json.loads((args.output / "RESULT.json").read_text())
        if result["request_sha256"] != args.request_sha256:
            raise ValueError("result_request_identity")
        print(canonical(result))
        return
    durable_create(args.output / "REQUEST.json", {"request_sha256": args.request_sha256, "request": request})
    from capsule_backend import CapsuleBackend
    backend = CapsuleBackend()
    try:
        operation = Operation(request["operation"])
        checkpoint = request["checkpoint"]
        backend.restore(request["source_root"], checkpoint["folder"], checkpoint["anchor_path"], checkpoint["identity"])
        if backend.time_ns != request["from_time_ns"]:
            raise ValueError("request_start_clock_changed")
        if operation is Operation.ADVANCE:
            backend.advance(request["events_path"], request["to_time_ns"])
        elif request["to_time_ns"] != backend.time_ns:
            raise ValueError("read_or_seal_must_not_advance")
        next_checkpoint = backend.save(args.output)
        readout = backend.read(args.output)
        result = dict(status="COMPLETED", checkpoint=next_checkpoint, readout=readout,
                      physical_time_ns=backend.time_ns)
    except Exception as error:
        result = dict(status="REJECTED", error_type=type(error).__name__, reason=str(error))
    result.update(schema="hepta.population-backend-result.v1", operation_id=request["operation_id"],
                  request_sha256=args.request_sha256, anchor_posture="UNANCHORED",
                  authority="DENY_ALL", cost=backend.cost(), pid=os.getpid(),
                  seconds=time.perf_counter() - began)
    durable_create(args.output / "RESULT.json", result)
    print(canonical(result))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--request", type=Path, required=True)
    parser.add_argument("--request-sha256", required=True)
    parser.add_argument("--output", type=Path, required=True)
    run(parser.parse_args())
