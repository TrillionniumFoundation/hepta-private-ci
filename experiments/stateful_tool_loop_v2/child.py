"""One complete public stdin request, with no disk data or owner path selection."""

import argparse
import json
import sys
import time

from .belief import checkpoint, restore
from .child_identity import identity
from .common import canonical, fields, name, nonce, sha
from .exposure import parse
from .planner import decide


REQUEST = "hepta.public-stage-cas-child-request.v2"
ARTIFACT = "hepta.public-stage-cas-artifact.v2"
MAX_BYTES = 6*1024*1024


def read_entries(entries, limit):
    if type(entries) is not list or not 1 <= len(entries) <= limit:
        raise ValueError("bounded nonempty complete public source set required")
    bodies, manifest = [], []
    for entry in entries:
        fields(entry, ("body_utf8", "body_sha256"))
        if type(entry["body_utf8"]) is not str:
            raise ValueError("complete public body string required")
        raw = entry["body_utf8"].encode("ascii")
        if sha(raw) != entry["body_sha256"] or raw in bodies:
            raise ValueError("source bytes changed or duplicate complete source copy")
        value = parse(raw)
        bodies.append(raw)
        manifest.append(dict(source_id=value["source_id"], body_sha256=sha(raw), bytes=len(raw)))
    return bodies, manifest


def execute(raw, expected_sha256):
    wall, cpu = time.perf_counter(), time.process_time()
    nonce(expected_sha256)
    if type(raw) is not bytes or not 1 <= len(raw) <= MAX_BYTES or sha(raw) != expected_sha256:
        raise ValueError("complete bounded stdin bytes and original SHA required")
    request = json.loads(raw)
    if raw != (canonical(request)+"\n").encode():
        raise ValueError("canonical complete stdin request required")
    fields(request, ("schema", "operation_id", "mode", "expected_identity", "prior_artifact", "sources", "task"))
    name(request["operation_id"])
    mode = request["mode"]
    if request["schema"] != REQUEST or mode not in ("fit", "continue", "restore", "decide"):
        raise ValueError("registered v2 public child mode required")
    sources, source_manifest = read_entries(request["sources"], 256)
    task, steps, task_manifest = request["task"], [], []
    if mode == "decide":
        fields(task, ("goal", "current_steps", "read_intents"))
        steps, task_manifest = read_entries(task["current_steps"], 5)
    elif task is not None:
        raise ValueError("learning and restore cannot receive a task payload")
    actual_identity = identity()
    if canonical(actual_identity) != canonical(request["expected_identity"]):
        raise ValueError("public implementation or declared runtime differs from the frozen epoch")
    prior, old_state, recomputations, arithmetic, nodes = request["prior_artifact"], None, 0, 0, 0
    if mode == "fit":
        if prior is not None:
            raise ValueError("fit requires explicit empty prior")
    else:
        fields(prior, ("schema", "identity", "checkpoint"))
        if prior["schema"] != ARTIFACT or canonical(prior["identity"]) != canonical(actual_identity):
            raise ValueError("complete artifact from this implementation epoch required")
        old_state = prior["checkpoint"]
        fields(old_state, ("schema", "sources", "derived"))
        if type(old_state["sources"]) is not list or any(type(s) is not str for s in old_state["sources"]):
            raise ValueError("prior must carry its full public source bytes")
        previous = [s.encode("ascii") for s in old_state["sources"]]
        if not set(previous) <= set(sources) or mode in ("restore", "decide") and set(previous) != set(sources):
            raise ValueError("prior cannot bypass the complete current source set")
        if mode != "decide":
            restore(old_state)
            recomputations += 1
            arithmetic += old_state["derived"]["arithmetic_function_evaluations"]
            nodes += old_state["derived"]["enumeration_nodes"]
    decision = None
    if mode == "decide":
        decision = decide(old_state, task["goal"], steps, task["read_intents"])
        current = old_state
        recomputations += 1
        arithmetic += current["derived"]["arithmetic_function_evaluations"] + decision["conditional_arithmetic_evaluations"]
        nodes += current["derived"]["enumeration_nodes"]
    elif mode == "restore":
        current = old_state
    else:
        current = checkpoint(sources)
        recomputations += 1
        arithmetic += current["derived"]["arithmetic_function_evaluations"]
        nodes += current["derived"]["enumeration_nodes"]
    artifact = dict(schema=ARTIFACT, identity=actual_identity, checkpoint=current)
    encoded = (canonical(artifact)+"\n").encode()
    if canonical(identity()) != canonical(actual_identity):
        raise ValueError("public source/runtime changed during processing")
    return dict(schema="hepta.public-stage-cas-child-response.v2", status="COMPLETED", mode=mode,
        operation_id=request["operation_id"], request_sha256=expected_sha256, request_bytes=len(raw),
        artifact=artifact if mode != "decide" else None, artifact_sha256=sha(encoded), artifact_bytes=len(encoded),
        decision=decision, actual_source_read_manifest=source_manifest, actual_task_read_manifest=task_manifest,
        prior_source_copies=0 if old_state is None else len(old_state["sources"]), checkpoint_recomputations=recomputations,
        source_set_changed=old_state is None or current["sources"] != old_state["sources"],
        arithmetic_function_evaluations=arithmetic, enumeration_nodes=nodes,
        process_cpu_seconds=time.process_time()-cpu, wall_seconds=time.perf_counter()-wall,
        cost_scope="stdin validation, declared identity reads twice, complete checkpoint derivations, planning and artifact encoding; imports/stdin read/response encoding excluded",
        source_authorization="external owner must authorize every source and current observation before launching",
        native_authority=False, qualified_risk=None, adoption_status="NO_ADOPTION", independent_science_n=0,
        additional_tool_calls=0, neural_forwards=0)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--request-sha256", required=True)
    args = parser.parse_args()
    wall, cpu = time.perf_counter(), time.process_time()
    try:
        result = execute(sys.stdin.buffer.read(MAX_BYTES+1), args.request_sha256)
    except Exception as error:
        result = dict(schema="hepta.public-stage-cas-child-response.v2", status="FAILED", artifact=None, decision=None,
            error_type=type(error).__name__, error=str(error) if type(error) is ValueError else "public request processing failed",
            native_authority=False, adoption_status="NO_ADOPTION", independent_science_n=0,
            process_cpu_seconds=time.process_time()-cpu, wall_seconds=time.perf_counter()-wall)
    sys.stdout.write(canonical(result)+"\n")
    return 0 if result["status"] == "COMPLETED" else 1


if __name__ == "__main__":
    raise SystemExit(main())
