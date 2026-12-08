"""Read-only full-state consumer; all data enters through bounded complete stdin."""

import argparse
import json
import sys
import time

from .child import ARTIFACT, MAX_BYTES, read_entries
from .common import canonical, fields, name, nonce, sha
from .exposure import parse
from .stage_planner import decide
from .stage_planner_identity import check_producer, identity


REQUEST = "hepta.public-stage-memory-consumer-request.v1"
RESPONSE = "hepta.public-stage-memory-consumer-response.v1"


def execute(raw, expected_sha256):
    wall, cpu = time.perf_counter(), time.process_time()
    nonce(expected_sha256)
    if type(raw) is not bytes or not 1 <= len(raw) <= MAX_BYTES or sha(raw) != expected_sha256:
        raise ValueError("complete bounded stdin bytes and original SHA required")
    request = json.loads(raw)
    if raw != (canonical(request)+"\n").encode("ascii"):
        raise ValueError("canonical complete stdin request required")
    fields(request, ("schema", "operation_id", "mode", "expected_identity", "original_artifact_utf8",
        "original_artifact_sha256", "goal", "current_steps", "read_intents"))
    name(request["operation_id"])
    if request["schema"] != REQUEST or request["mode"] != "decide":
        raise ValueError("registered read-only full-state consumer mode required")
    current_identity = identity()
    if canonical(request["expected_identity"]) != canonical(current_identity):
        raise ValueError("actual consumer source or runtime differs from its frozen identity")
    nonce(request["original_artifact_sha256"])
    if type(request["original_artifact_utf8"]) is not str:
        raise ValueError("complete original artifact bytes required")
    original = request["original_artifact_utf8"].encode("ascii")
    if not 1 <= len(original) <= MAX_BYTES or sha(original) != request["original_artifact_sha256"]:
        raise ValueError("original artifact differs from its external complete-byte commitment")
    artifact = json.loads(original)
    fields(artifact, ("schema", "identity", "checkpoint"))
    if artifact["schema"] != ARTIFACT or original != (canonical(artifact)+"\n").encode("ascii"):
        raise ValueError("complete canonical historical artifact required")
    check_producer(artifact["identity"], current_identity)
    steps, task_manifest = read_entries(request["current_steps"], 5)
    decision = decide(artifact["checkpoint"], request["goal"], steps, request["read_intents"])
    state = artifact["checkpoint"]
    source_manifest = [dict(source_id=parse(s.encode("ascii"))["source_id"],
        body_sha256=sha(s.encode("ascii")), bytes=len(s.encode("ascii"))) for s in state["sources"]]
    if canonical(identity()) != canonical(current_identity):
        raise ValueError("public consumer source or runtime changed while processing")
    return dict(schema=RESPONSE, status="COMPLETED", mode="decide", operation_id=request["operation_id"],
        request_sha256=expected_sha256, request_bytes=len(raw), consumer_identity=current_identity,
        retained_artifact_utf8=request["original_artifact_utf8"], retained_artifact_sha256=sha(original),
        retained_artifact_bytes=len(original), producer_identity_preserved=True, decision=decision,
        actual_source_read_manifest=source_manifest, actual_task_read_manifest=task_manifest,
        actual_window_read_manifest=[dict(descriptor=w, descriptor_sha256=sha(canonical(w).encode("ascii"))) for w in state["stage_windows"]],
        checkpoint_recomputations=decision["checkpoint_recomputations"],
        arithmetic_function_evaluations=decision["checkpoint_arithmetic_function_evaluations"]+decision["conditional_arithmetic_evaluations"],
        enumeration_nodes=decision["checkpoint_enumeration_nodes"],
        source_set_changed=False, window_set_changed=False, additional_tool_calls=0, neural_forwards=0,
        process_cpu_seconds=time.process_time()-cpu, wall_seconds=time.perf_counter()-wall,
        cost_scope="complete stdin validation, identity reads twice, full v3 restoration, planning and manifests; imports/stdin read/response encoding excluded",
        source_authorization="external actual owner must authorize every source and current prefix; this consumer grants none",
        native_authority=False, qualified_risk=None, independent_science_n=0, adoption_status="NO_ADOPTION")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--request-sha256", required=True)
    args = parser.parse_args()
    wall, cpu = time.perf_counter(), time.process_time()
    try:
        result = execute(sys.stdin.buffer.read(MAX_BYTES+1), args.request_sha256)
    except Exception as error:
        result = dict(schema=RESPONSE, status="FAILED", decision=None,
            error_type=type(error).__name__, error=str(error) if type(error) is ValueError else "public consumer failed",
            native_authority=False, qualified_risk=None, independent_science_n=0, adoption_status="NO_ADOPTION",
            process_cpu_seconds=time.process_time()-cpu, wall_seconds=time.perf_counter()-wall)
    sys.stdout.write(canonical(result)+"\n")
    return 0 if result["status"] == "COMPLETED" else 1


if __name__ == "__main__":
    raise SystemExit(main())
