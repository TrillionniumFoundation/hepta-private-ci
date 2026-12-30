"""Run one bounded native phase continuation in a fresh process."""

import argparse
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import platform
import time

from .state import NativeSession, encoded, digest, parse_json, publish_new, read_regular


REQUEST_SCHEMA = "hepta.hcsn.hia-phase.local-command.v1"
TRACE_SCHEMA = "hepta.hcsn.hia-phase.native-trace.v1"


def run(request_path, output):
    started = time.perf_counter()
    raw = read_regular(request_path, limit=512 * 1024)
    request = parse_json(raw)
    if type(request) is not dict or request.get("schema") != REQUEST_SCHEMA:
        raise ValueError("command schema")
    common = {"schema", "operation", "controls"}
    operation = request.get("operation")
    if operation == "new":
        if set(request) != common | {"session_id", "branch_id", "initial_words"}:
            raise ValueError("new command fields")
        session = NativeSession(session_id=request["session_id"], branch_id=request["branch_id"],
                                initial_words=request["initial_words"])
    elif operation in ("resume", "fork"):
        fields = common | {"checkpoint", "reference"}
        if operation == "fork":
            fields.add("branch_id")
        if set(request) != fields or type(request["checkpoint"]) is not str:
            raise ValueError("resume/fork command fields")
        if operation == "resume":
            session = NativeSession.restore(request["checkpoint"], expected=request["reference"])
        else:
            session = NativeSession.fork(request["checkpoint"], expected=request["reference"],
                                         branch_id=request["branch_id"])
    else:
        raise ValueError("unsupported command operation")
    loaded = time.perf_counter()
    with session:
        before = session.inspect()
        outputs = session.advance(request["controls"],
                                  expected_next_event_index=before["next_event_index"])
        forwarded = time.perf_counter()
        after = session.inspect()
        output = Path(output)
        output.mkdir(exist_ok=False)
        parent = os.open(output.parent, os.O_RDONLY | os.O_DIRECTORY)
        try:
            os.fsync(parent)
        finally:
            os.close(parent)
        reference = session.checkpoint(output / "CHECKPOINT.json",
                                       expected_next_event_index=after["next_event_index"])
        checkpointed = time.perf_counter()
        trace = dict(schema=TRACE_SCHEMA, operation=operation,
                     start_next_event_index=before["next_event_index"],
                     start_state_words=before["state_words"],
                     controls=request["controls"], outputs=outputs,
                     final_checkpoint=reference)
        trace_raw = encoded(trace)
        publish_new(output / "TRACE.json", trace_raw)
        receipt = dict(schema="hepta.hcsn.hia-phase.local-run-receipt.v1",
                       observed_at=datetime.now(timezone.utc).isoformat(),
                       success=True, operation=operation, python=platform.python_version(),
                       platform=platform.platform(), request_sha256=digest(raw),
                       trace_sha256=digest(trace_raw), checkpoint=reference,
                       kernel_binding=after["kernel_binding"], native_calls=session.native_calls,
                       committed_steps=len(outputs),
                       elapsed_seconds=dict(load_and_admit=loaded-started,
                                            native_forward_and_validation=forwarded-loaded,
                                            checkpoint_publish_and_fsync=checkpointed-forwarded,
                                            trace_publish_and_fsync=time.perf_counter()-checkpointed,
                                            before_receipt_publish=time.perf_counter()-started),
                       independent_native_refinement_proved=False,
                       production_owner_authority=False, runtime_slot_changed=False,
                       full_foundation_model_native=False,
                       scope="finite local continuation of the retained bounded Q24 HIA phase")
        # Last publication is the completion marker. Its own fsync latency is
        # measured by the supervising process, not hidden inside the receipt.
        publish_new(output / "RECEIPT.json", encoded(receipt))
    return receipt


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--request", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    receipt = run(args.request, args.output)
    print(json.dumps(receipt, sort_keys=True))


if __name__ == "__main__":
    main()
